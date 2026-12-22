#!/usr/bin/env python3
"""The live login queue test in CI (S4; .github/workflows/login-queue-live.yml, server/README.md "Live login queue run in CI").

  inputs   check the workflow inputs before anything is downloaded (exit 1 and an ::error:: line)
             login_queue_live.py inputs --tag TAG --holders N --waiters N --open N
  engine   prove that a CindersOfChaos-Server-Linux.tar.gz was built with the src-patches the test needs; called by
           tools/ci/unity_live_check.sh (UL_ENGINE_PATCHES) before the server is set up (exit 1: a patch is missing)
             login_queue_live.py engine --tar FILE --source winpkg-N --repo OWNER/NAME --patches 0105,0106 --out FILE.json
  run      loadtest.py setup and queue on the server that unity_live_check.sh --serve-only left running
             login_queue_live.py run --work UL_WORK --out DIR --holders N --waiters N --open N
  report   the verdict and its cause: DIR/login-queue-live.md / .json, the job summary, exit 1 unless the queue passed
             login_queue_live.py report --work UL_WORK --out DIR --holders N --waiters N --open N

The proof of `engine`. Src-patch 0106 changes one assignment and leaves no text in the binary, and a release name says
nothing of what was compiled. The archive itself does: the job that packs tfs writes BUILD_INFO.txt with `chaos commit:`,
the commit it checked out, and that build applies every file of server/src-patches of that commit or stops
(tools/windows/apply_engine_patches.sh; the cache of the compiled engine is keyed by the sha256 of the patched source).
So a patch is in the engine when server/src-patches at that commit holds the file, byte for byte (git blob id) the one
of this checkout. 0105 also changes a text of the engine: that text must be inside server/tfs, which ties the binary
to the commit the archive names. The queue run is the last proof: without 0106 a place goes back at the second retry.

Standard library only; no shell is started, so the tests run on Windows too (login_queue_live_test.py).
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import boss_video_report as BV  # noqa: E402

PATCH_DIR = 'server/src-patches'
BINARY_TEXT = {'0105': b'You are at place {:d} of {:d} on the waiting list.'}   # what a patch leaves in server/tfs
MAX_HOLDERS = 20
MAX_WAITERS = 19     # from place 20 on the engine's retry time is 60 s, over loadtest.py's --hop-timeout
QUEUE_SECONDS = 1200
SETUP_SECONDS = 300
CHECK_FILE = 'engine-check.json'
RUN_FILE = 'queue-run.json'


class CheckError(Exception):
    """the check could not be made (not: a patch is missing)"""


def read(path, default=None):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        if default is None:
            raise
        return default


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def error_line(text):
    """a workflow command is one line: % and line breaks are escaped"""
    return '::error::' + text.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')


# ------------------------------------------------------------------------------------------------ inputs
def input_problems(tag, holders, waiters, opened):
    out = []
    if tag and not re.fullmatch(r'winpkg-[0-9]{1,6}', tag):
        out.append('release_tag must be winpkg-N (empty: the newest one)')
    numbers = {}
    for name, value, top in (('holders', holders, MAX_HOLDERS), ('waiters', waiters, MAX_WAITERS), ('open', opened, MAX_HOLDERS)):
        if not re.fullmatch(r'[0-9]{1,3}', value) or not 1 <= int(value) <= top:
            out.append('%s must be a number from 1 to %d' % (name, top))
        else:
            numbers[name] = int(value)
    if 'open' in numbers and 'holders' in numbers and numbers['open'] > numbers['holders']:
        out.append('open must not be above holders')
    return out


# ------------------------------------------------------------------------------------------------ engine
def blob_id(data):
    """the git blob id of a file's bytes"""
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def local_patches(repo=REPO):
    out = {}
    folder = os.path.join(repo, *PATCH_DIR.split('/'))
    for name in sorted(os.listdir(folder)):
        if name.endswith('.patch'):
            with open(os.path.join(folder, name), 'rb') as f:
                out[name] = blob_id(f.read())
    return out


def read_engine(path):
    """(BUILD_INFO.txt, the bytes of server/tfs) of the archive; nothing is extracted"""
    info = tfs = None
    try:
        with tarfile.open(path, 'r:gz') as tar:
            for m in tar:
                parts = [p for p in m.name.split('/') if p not in ('', '.')]
                if not m.isfile():
                    continue
                if len(parts) == 2 and parts[1] == 'BUILD_INFO.txt':
                    info = tar.extractfile(m).read().decode('utf-8', 'replace')
                elif len(parts) == 3 and parts[1:] == ['server', 'tfs']:
                    tfs = tar.extractfile(m).read()
                if info is not None and tfs is not None:
                    break
    except (OSError, EOFError, tarfile.TarError) as e:
        raise CheckError('o arquivo da engine não abre: %s' % e)
    if tfs is None:
        raise CheckError('o arquivo da engine não tem server/tfs')
    return info or '', tfs


def build_commit(info):
    m = re.search(r'^chaos commit: ([0-9a-f]{40})\s*$', info, re.M)
    return m.group(1) if m else None


def patches_at(repo, commit, call=subprocess.run):
    """{file name: git blob id} of server/src-patches at a commit (GitHub API, read only)"""
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo or ''):
        raise CheckError('sem repositório para ler os patches do commit %s' % commit)
    p = call(['gh', 'api', 'repos/%s/contents/%s?ref=%s' % (repo, PATCH_DIR, commit)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    try:
        if p.returncode:
            raise ValueError(p.stderr.decode('utf-8', 'replace').strip()[-300:])
        return {row['name']: row['sha'] for row in json.loads(p.stdout.decode('utf-8')) if row['type'] == 'file'}
    except (ValueError, KeyError, TypeError) as e:
        raise CheckError('não deu para ler %s do commit %s: %s' % (PATCH_DIR, commit[:12], e))


def check_patches(source, commit, at_commit, here, tfs, required):
    """the verdict on one engine: {'ok', 'message', 'source', 'commit', 'patches': [{'number', 'name', 'ok', 'proof'}]}"""
    rows = []
    for number in required:
        name = next((n for n in here if n.startswith(number + '-')), None)
        if name is None:
            raise CheckError('este checkout não tem o src-patch %s' % number)
        text = BINARY_TEXT.get(number)
        if name not in at_commit:
            ok, proof = False, 'o commit do build não tem %s' % name
        elif at_commit[name] != here[name]:
            ok, proof = False, 'o commit do build tem outra versão de %s' % name
        elif text and text not in tfs:
            ok, proof = False, 'o binário tfs não tem o texto do patch, mesmo com o patch no commit do build'
        else:
            ok, proof = True, 'o commit do build tem o mesmo arquivo' + (' e o binário tfs tem o texto do patch' if text else '')
        rows.append({'number': number, 'name': name, 'ok': ok, 'proof': proof})
    bad = [r for r in rows if not r['ok']]
    if bad:
        message = 'a engine do %s não tem o src-patch %s (%s; commit %s); gere um winpkg novo com windows-package.yml' % (
            source, ' nem o '.join(r['number'] for r in bad), '; '.join(r['proof'] for r in bad), commit[:12])
    else:
        message = 'a engine do %s tem os src-patches %s (commit %s)' % (source, ', '.join(required), commit[:12])
    return {'ok': not bad, 'message': message, 'source': source, 'commit': commit, 'patches': rows}


def check_engine(tar, source, repo, required, call=subprocess.run, here=None):
    commit = None
    try:
        info, tfs = read_engine(tar)
        commit = build_commit(info)
        if commit is None:
            raise CheckError('o BUILD_INFO.txt do pacote não diz o commit do build')
        return check_patches(source, commit, patches_at(repo, commit, call), here or local_patches(), tfs, required)
    except (CheckError, OSError, subprocess.TimeoutExpired) as e:
        return {'ok': False, 'source': source, 'commit': commit, 'patches': [],
                'message': 'não deu para provar os src-patches %s na engine do %s: %s' % (', '.join(required), source, e)}


# ------------------------------------------------------------------------------------------------ run
def config_value(text, key):
    m = re.search(r'^%s\s*=\s*("([^"]*)"|[0-9]+)' % re.escape(key), text, re.M)
    if not m:
        raise CheckError('config.lua sem %s' % key)
    return m.group(2) if m.group(2) is not None else m.group(1)


def server_facts(work):
    """what loadtest.py needs of the running server: its login port, maxPlayers, key.pem and the environment (database, guard key)"""
    server = os.path.join(work, 'server')
    config = read(os.path.join(server, 'config.lua'))
    guard = re.search(r'^export CHAOS_CLIENT_KEY=([0-9a-fA-F]{64})$', read(os.path.join(work, 'client-chaos.env')), re.M)
    if not guard:
        raise CheckError('client-chaos.env sem a chave do guard')
    env = {'CHAOS_CLIENT_KEY': guard.group(1)}
    for name, key in (('HOST', 'mysqlHost'), ('PORT', 'mysqlPort'), ('USER', 'mysqlUser'), ('PASS', 'mysqlPass'), ('NAME', 'mysqlDatabase')):
        env['CHAOS_DB_' + name] = config_value(config, key)
    return {'port': config_value(config, 'loginProtocolPort'), 'max_players': int(config_value(config, 'maxPlayers')),
            'key': os.path.join(server, 'key.pem'), 'env': env}


def execute(argv, env, seconds):
    """(exit code, output) of one command; 124 at the time limit"""
    try:
        p = subprocess.run(argv, env=dict(os.environ, **env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds)
        return p.returncode, p.stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or b'').decode('utf-8', 'replace') + '\n(parado no limite de %d s)\n' % seconds


def run_queue(work, holders, waiters, opened, runner=execute):
    """setup, then queue: {'setup': {...}, 'queue': {...}, 'error'}; the secrets are cut from every output"""
    out = {}
    try:
        facts = server_facts(work)
    except (CheckError, OSError) as e:
        return {'error': 'o servidor do teste não está pronto: %s' % e}
    if facts['max_players'] != holders:
        return {'error': 'maxPlayers do servidor é %d, o teste precisa de %d' % (facts['max_players'], holders)}
    secrets = [facts['env']['CHAOS_CLIENT_KEY'], facts['env']['CHAOS_DB_PASS']]
    tool = [sys.executable, '-I', os.path.join(REPO, 'server', 'tools', 'loadtest.py')]
    steps = (('setup', ['setup', '--count', str(holders + waiters)], SETUP_SECONDS),
             ('queue', ['queue', '--holders', str(holders), '--waiters', str(waiters), '--open', str(opened),
                        '--port', facts['port'], '--key', facts['key']], QUEUE_SECONDS))
    for name, args, seconds in steps:
        code, text = runner(tool + args, facts['env'], seconds)
        out[name] = {'exit': code, 'output': BV.redact(text, secrets)}
        if code:
            break
    return out


# ------------------------------------------------------------------------------------------------ report
def verdict(check, run):
    """(passed, the cause) from engine-check.json and queue-run.json, either one None when it was never written"""
    if check is None:
        return False, 'a engine não chegou a ser checada: a preparação parou antes (veja o log do passo "Start the server")'
    if not check.get('ok'):
        return False, check.get('message') or 'a checagem da engine falhou'
    if run is None:
        return False, 'o servidor não subiu: a fila não rodou (veja o log do passo "Start the server")'
    if run.get('error'):
        return False, run['error']
    setup, queue = run.get('setup'), run.get('queue')
    if not setup or setup['exit'] != 0:
        return False, 'loadtest.py setup falhou (exit %s)' % (setup or {}).get('exit')
    if not queue:
        return False, 'loadtest.py queue não rodou'
    text = queue['output']
    if queue['exit'] == 0:
        if re.search(r'^queue OK:', text, re.M):
            return True, 'a fila se comportou como os src-patches 0105 e 0106 mandam'
        return False, 'loadtest.py queue saiu com 0 sem a linha "queue OK"'
    if queue['exit'] == 1:
        # the problems follow the verdict line, one "  - " line each
        problems = re.findall(r'^  - (.+)$', text.split('queue FAIL:', 1)[-1], re.M)
        return False, 'a fila falhou: ' + ('; '.join(problems) if problems else 'veja a saída do queue')
    if queue['exit'] == 124:
        return False, 'loadtest.py queue passou do limite de %d s' % QUEUE_SECONDS
    abort = re.search(r'^queue ABORT: (.+)$', text, re.M)
    return False, 'a fila não pôde rodar (exit %s): %s' % (queue['exit'], abort.group(1) if abort else 'veja a saída do queue')


def fence(text):
    """a code block no line of the text can close"""
    ticks = '`' * max([3] + [len(m) + 1 for m in re.findall(r'`+', text)])
    return [ticks + 'text', text.rstrip('\n'), ticks]


def build_report(check, run, engine_from, sizes, commit=''):
    ok, cause = verdict(check, run)
    source = (check or {}).get('source') or engine_from.strip() or 'nenhum'
    md = ['# Fila de login ao vivo (S4)', '', '**%s**: %s' % ('PASSOU' if ok else 'FALHOU', cause), '',
          '- Pacote da engine: %s' % source,
          '- Commit do build da engine: %s' % ((check or {}).get('commit') or 'não lido'),
          '- Commit do teste: %s' % (commit or 'não informado'),
          '- Servidor cheio com %d, fila de %d, vagas abertas: %d' % sizes, '', '## Patches da engine', '']
    if check and check['patches']:
        md += ['| Patch | Está na engine | Prova |', '|---|---|---|']
        md += ['| %s | %s | %s |' % (r['name'], 'sim' if r['ok'] else 'NÃO', r['proof']) for r in check['patches']]
    else:
        md.append(check['message'] if check else 'Não checados.')
    for name in ('setup', 'queue'):
        step = (run or {}).get(name)
        md += ['', '## Saída do `loadtest.py %s`' % name, '']
        md += (['Exit %d.' % step['exit'], ''] + fence(step['output'])) if step else ['Não rodou.']
    if 'client view: SKIPPED' in ((run or {}).get('queue') or {}).get('output', ''):
        md += ['', 'A leitura do módulo do cliente não foi testada: sem Lua no runner.']
    data = {'ok': ok, 'cause': cause, 'engine': source, 'check': check, 'run': run, 'commit': commit,
            'holders': sizes[0], 'waiters': sizes[1], 'open': sizes[2]}
    return ok, cause, '\n'.join(md) + '\n', data


def load_json(path):
    try:
        return json.loads(read(path))
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------ main
def sizes_args(p):
    for name in ('--holders', '--waiters', '--open'):
        p.add_argument(name, type=int, required=True)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('inputs')
    for name in ('--tag', '--holders', '--waiters', '--open'):
        q.add_argument(name, default='')
    q = sub.add_parser('engine')
    for name in ('--tar', '--source', '--patches', '--out'):
        q.add_argument(name, required=True)
    q.add_argument('--repo', default='')
    for cmd in ('run', 'report'):
        q = sub.add_parser(cmd)
        q.add_argument('--work', required=True)
        q.add_argument('--out', required=True)
        sizes_args(q)
    a = p.parse_args(argv)

    if a.cmd == 'inputs':
        problems = input_problems(a.tag, a.holders, a.waiters, a.open)
        for text in problems:
            print(error_line(text))
        if problems and os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8', newline='\n') as f:
                f.write('# Fila de login ao vivo (S4)\n\n**FALHOU**: ' + '; '.join(problems) + '\n')
        return 1 if problems else 0

    if a.cmd == 'engine':
        required = a.patches.split(',')
        if not all(re.fullmatch(r'[0-9]{4}', n) for n in required):
            p.error('--patches NNNN,NNNN')
        res = check_engine(a.tar, a.source, a.repo, required)
        write(a.out, json.dumps(res, indent=1, ensure_ascii=False) + '\n')
        for r in res['patches']:
            print('   %s: %s (%s)' % (r['name'], 'ok' if r['ok'] else 'MISSING', r['proof']))
        print('   ' + res['message'] if res['ok'] else error_line(res['message']))
        return 0 if res['ok'] else 1

    os.makedirs(a.out, exist_ok=True)
    run_path = os.path.join(a.out, RUN_FILE)
    if a.cmd == 'run':
        res = run_queue(a.work, a.holders, a.waiters, a.open)
        write(run_path, json.dumps(res, indent=1, ensure_ascii=False) + '\n')
        for name in ('setup', 'queue'):
            if name in res:
                print('== loadtest.py %s (exit %d)\n%s' % (name, res[name]['exit'], res[name]['output']))
        if res.get('error'):
            print(res['error'])
        return 0 if res.get('queue', {}).get('exit') == 0 else 1

    ok, cause, md, data = build_report(load_json(os.path.join(a.work, CHECK_FILE)), load_json(run_path),
                                       read(os.path.join(a.work, 'engine.txt'), ''), (a.holders, a.waiters, a.open), os.environ.get('GITHUB_SHA', ''))
    write(os.path.join(a.out, 'login-queue-live.md'), md)
    write(os.path.join(a.out, 'login-queue-live.json'), json.dumps(data, indent=1, ensure_ascii=False) + '\n')
    config = read(os.path.join(a.work, 'server', 'config.lua'), '')
    log = read(os.path.join(a.work, 'tfs.log'), '')
    if log:   # every line that could carry a login is dropped, the database password cut
        password = re.search(r'^mysqlPass\s*=\s*"([^"]+)"', config, re.M)
        write(os.path.join(a.out, 'server-console-tail.txt'), BV.scrub_console(log, [password.group(1)] if password else []))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8', newline='\n') as f:
            f.write(md)
    print(cause if ok else error_line(cause))
    return 0 if ok else 1


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
