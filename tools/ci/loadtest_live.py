#!/usr/bin/env python3
"""The 30-bot check of the B5 load rehearsal in CI, on the campaign map (.github/workflows/loadtest-live.yml, docs/BETA_READINESS.md B5, server/README.md
"Load rehearsal check in CI (B5)").

  inputs   check the workflow inputs before anything is downloaded (exit 1 and an ::error:: line)
             loadtest_live.py inputs --tag TAG
  run      loadtest.py setup, run and cleanup on the server that unity_live_check.sh --serve-only left running (UL_WORLD=campaign, UL_LOADTEST=1);
           cleanup runs whatever happened before it
             loadtest_live.py run --work UL_WORK --out DIR
  report   the verdict and its causes: DIR/loadtest-live.md / .json, the job summary, exit 1 unless the check passed. After --stop: tfs writes its last
           console lines then
             loadtest_live.py report --work UL_WORK --out DIR

Red when the bots were not placed on the campaign map, a bot did not enter, a [loadtest-hunt] line with a bot has armed other than bots or faced or
mana_used at 0, a level has no active bot (one that turned to a target and spent mana during the run: the [loadtest-hunt-bots] lines), the attack or
support casts per bot per minute are under 90% of the reference of the B5 script, or a loadbot account is left.
The hunt script counts a minute at a time, so `run` starts right after one of its lines: the first line with bots then comes when all are in game, and no
line judges a bot that logged in a second before it.
The delay numbers of the probe are in the report as they are and decide nothing: a CI runner does not measure the beta host.

The casts are counted as the script says: casts / bots / minutes of --duration. The bots also cast while the others still log in, so the ramp is part of
that number: 300 bots 0.5 s apart add 75 s to the 600 s of the reference (12.5%). RAMP gives the 30 bots of 180 s the same share (12.1%). With the
default 0.5 s it would be 4%, and a healthy run would land about 1% over the limit.

Standard library only; no shell is started, so the tests run on Windows too (loadtest_live_test.py).
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

import boss_video_report as BV  # noqa: E402
import loadtest  # noqa: E402
import login_queue_live as LQ  # noqa: E402

# the check of docs/BETA_READINESS.md B5 (loadtest_live_test.py holds these to its text)
BOTS = 30
DURATION = 180
RAMP = 1.5
CLASSES = ('Elementalist:5,Berserker:4,Mystic:3,Beastmaster:3,Inquisitor:2,Bone Lord:2,Lich:1,Illusionist:1,Warrior:1,Deadeye:1,Thief:1,Monk:1,'
           'Samurai:1')
LEVELS = '100,300,600,1000'
REFERENCE = {'casts': 15.8, 'support_casts': 3.8}   # per bot per minute
SHARE = 0.9
SECONDS = {'setup': 300, 'run': 900, 'cleanup': 120}
LINE_WAIT = 150   # s: the hunt script prints a line each 60 s
RUN_FILE = 'loadtest-run.json'
NAMES = {'casts': 'ataques', 'support_casts': 'suportes'}


# ------------------------------------------------------------------------------------------------ run
def commands(facts, work):
    """[(step, arguments of loadtest.py)]"""
    server = os.path.join(work, 'server')
    plan = ['--count', str(BOTS), '--server-data', server, '--levels', LEVELS, '--classes', CLASSES]
    return [('setup', ['setup'] + plan + ['--power', '1.6', '--town-share', '0.1']),
            ('run', ['run'] + plan + ['--hunt', '--pull', '8,6', '--duration', str(DURATION), '--ramp', str(RAMP), '--port', facts['port'],
                                      '--key', facts['key'], '--server-pid', facts['pid'], '--server-log', os.path.join(work, 'tfs.log')]),
            ('cleanup', ['cleanup'])]


def wait_line(work, sleep=time.sleep):
    """True right after the hunt script printed its next minute line, False when none came in LINE_WAIT s"""
    def count():
        return len(re.findall(r'\[loadtest-hunt\] t=\d+ .*\n', LQ.read(os.path.join(work, 'tfs.log'), '')))
    before = count()
    for _ in range(LINE_WAIT):
        sleep(1)
        if count() > before:
            return True
    return False


def run_check(work, runner=LQ.execute, clock=time.time, wait=wait_line):
    """{'setup' / 'run' / 'cleanup': {'exit', 'output'}, 'from', 'to' (unix times of the run), 'error'}; the secrets are cut from every output"""
    try:
        facts = LQ.server_facts(work)
        facts['pid'] = LQ.read(os.path.join(work, 'run', 'tfs.pid')).strip()
    except (LQ.CheckError, OSError) as e:
        return {'error': 'o servidor do teste não está pronto: %s' % e}
    secrets = [facts['env']['CHAOS_CLIENT_KEY'], facts['env']['CHAOS_DB_PASS']]
    tool = [sys.executable, '-I', os.path.join(REPO, 'server', 'tools', 'loadtest.py')]
    out, failed = {}, False
    for name, args in commands(facts, work):
        if failed and name != 'cleanup':
            continue
        if name == 'run':
            if not wait(work):
                out['no_line'] = failed = True
                continue
            out['from'] = int(clock())
        code, text = runner(tool + args, facts['env'], SECONDS[name])
        if name == 'run':
            out['to'] = int(clock()) + 1
        out[name] = {'exit': code, 'output': BV.redact(text, secrets)}
        failed = failed or code != 0
    return out


# ------------------------------------------------------------------------------------------------ report
def hunt_lines(log, start, end):
    """the [loadtest-hunt] minute lines of the run with a bot in game: [{'t', 'bots', 'fighting', 'armed', 'faced', 'mana_used'}]"""
    out = []
    for m in re.finditer(r'\[loadtest-hunt\] (t=\d+ bots=\d+ fighting=\d+ armed=\d+ faced=\d+ mana_used=\d+)', log):
        row = {k: int(v) for k, v in (pair.split('=') for pair in m.group(1).split())}
        if start <= row['t'] <= end and row['bots']:
            out.append(row)
    return out


def activity(log, start, end):
    """{level: (active bots, bots)} of the plan: active is a bot with turns to a target and mana spent in the [loadtest-hunt-bots] lines of the run"""
    sums = {}
    for m in re.finditer(r'\[loadtest-hunt-bots\] t=(\d+)((?: \w+=\d+/\d+)+)', log):
        if start <= int(m.group(1)) <= end:
            for name, faced, mana in re.findall(r' (\w+)=(\d+)/(\d+)', m.group(2)):
                old = sums.get(name, (0, 0))
                sums[name] = (old[0] + int(faced), old[1] + int(mana))
    classes, levels = loadtest.parse_weights(CLASSES), [int(v) for v in LEVELS.split(',')]
    out = {lv: (0, 0) for lv in levels}
    for i in range(BOTS):
        level = loadtest.assign(i, classes, levels)[1]
        active, bots = out[level]
        out[level] = (active + all(sums.get(loadtest.bot_name(i).split()[1], (0, 0))), bots + 1)
    return out


def cast_rates(text):
    """{'casts', 'support_casts'} per bot per minute of a loadtest.py run report (0.0 when the report does not name them)"""
    out = {}
    for key in REFERENCE:
        m = re.search(r'(?<![\w])%s (\d+)' % key, text)
        out[key] = int(m.group(1)) / BOTS / (DURATION / 60.0) if m else 0.0
    return out


def number(value):
    return ('%.2f' % value).replace('.', ',')


def problems(run, rows, active):
    """the causes of a red run, in the order of the steps; [] when the check passed. active: activity()"""
    if run is None:
        return ['o servidor não subiu: o ensaio não rodou (veja o log do passo "Start the server")']
    if run.get('error'):
        return [run['error']]
    out = []
    setup, load, clean = (run.get(k) for k in ('setup', 'run', 'cleanup'))
    if not setup or setup['exit']:
        out.append('loadtest.py setup falhou (exit %s): %s' % ((setup or {}).get('exit'), last_line(setup)))
    elif not re.search(r'^campaign map \S+: hunting places by level:', setup['output'], re.M):
        out.append('o setup não usou o mapa da campanha')
    if run.get('no_line'):
        out.append('o script de caça não escreveu a linha do minuto em %d s: o ensaio não rodou' % LINE_WAIT)
    if load:
        if load['exit']:
            out.append('loadtest.py run falhou (exit %s): %s' % (load['exit'], last_line(load)))
        else:
            out += load_problems(load['output'], rows, active)
    if not clean or clean['exit'] or not re.search(r'loadbot accounts left: 0$', clean['output'], re.M):
        out.append('sobraram contas loadbot ou a limpeza falhou: %s' % last_line(clean))
    return out


def load_problems(text, rows, active):
    out = []
    entered = re.search(r'entered the game (\d+) / (\d+)', text)
    if not entered or entered.group(1) != str(BOTS) or entered.group(2) != str(BOTS):
        out.append('entraram %s de %d bots' % (entered.group(1) if entered else 'nenhum', BOTS))
    if '(stopped early)' in text:
        out.append('o ensaio parou antes do fim')
    for row in rows:
        if row['armed'] != row['bots']:
            out.append('armed=%d com bots=%d na linha t=%d' % (row['armed'], row['bots'], row['t']))
    full = [r for r in rows if r['bots'] == BOTS]
    if not full:
        out.append('nenhuma linha [loadtest-hunt] com os %d bots' % BOTS)
    for key, why in (('faced', 'os bots não viram para um alvo: sem monstro por perto'), ('mana_used', 'o servidor não cobrou mana: as magias falham')):
        zero = [r for r in rows if not r[key]]
        if zero:
            out.append('%s=0 com bots=%d na linha t=%d (%s)' % (key, zero[0]['bots'], zero[0]['t'], why))
    idle = [str(lv) for lv, (n, _) in active.items() if not n]
    if idle:
        out.append('nenhum bot ativo (virado para um alvo e gastando mana) no nível %s' % ', '.join(idle))
    rates = cast_rates(text)
    for key, want in REFERENCE.items():
        if rates[key] < SHARE * want:
            out.append('%s %s por bot por minuto, abaixo de %s (90%% de %s)' % (number(rates[key]), NAMES[key], number(SHARE * want), number(want)))
    return out


def last_line(step):
    lines = [ln.strip() for ln in (step or {}).get('output', '').splitlines() if ln.strip()]
    return lines[-1][:300] if lines else 'sem saída'


def build_report(run, rows, active, engine, world, commit=''):
    bad = problems(run, rows, active)
    md = ['# Ensaio de carga B5: conferência com %d bots no mapa da campanha' % BOTS, '',
          '**PASSOU**: os bots caçam, armados e virados para o alvo, e a conta de magias bate com a referência' if not bad
          else '**FALHOU**: ' + '; '.join(bad), '',
          '- Pacote da engine: %s' % (engine.strip() or 'nenhum'), '- Mapa: %s' % (world or 'não instalado'),
          '- Commit do teste: %s' % (commit or 'não informado'),
          '- %d bots, %d s, rampa de %s s, níveis %s' % (BOTS, DURATION, number(RAMP), LEVELS), '', '## Caça (linhas do minuto)', '']
    if rows:
        keys = ('t', 'bots', 'fighting', 'armed', 'faced', 'mana_used')
        md += ['| ' + ' | '.join(keys) + ' |', '|' + '---|' * len(keys)]
        md += ['| ' + ' | '.join(str(r[k]) for k in keys) + ' |' for r in rows]
    else:
        md.append('Nenhuma linha durante o ensaio.')
    md += ['', '## Bots ativos por nível', '', 'Ativo: virou para um alvo e gastou mana durante o ensaio. Um em cada dez bots fica na cidade e não caça.', '',
           '| Nível | Ativos | Bots |', '|---|---|---|'] + ['| %d | %d | %d |' % (lv, n, bots) for lv, (n, bots) in active.items()]
    load = (run or {}).get('run')
    rates = cast_rates(load['output']) if load else None
    md += ['', '## Magias por bot por minuto', '']
    if rates:
        md += ['| Tipo | Medido | Referência | Mínimo (90%) |', '|---|---|---|---|']
        md += ['| %s | %s | %s | %s |' % (NAMES[k], number(rates[k]), number(w), number(SHARE * w)) for k, w in REFERENCE.items()]
    else:
        md.append('Não medidas.')
    for name in SECONDS:
        step = (run or {}).get(name)
        md += ['', '## Saída do `loadtest.py %s`' % name, '']
        if name == 'run':
            md += ['Atraso, CPU e tempo de login são da máquina da CI. Não medem o host do beta e não entram no resultado.', '']
        md += (['Exit %d.' % step['exit'], ''] + LQ.fence(step['output'])) if step else ['Não rodou.']
    data = {'ok': not bad, 'problems': bad, 'engine': engine.strip(), 'world': world, 'commit': commit, 'bots': BOTS, 'duration': DURATION,
            'ramp': RAMP, 'hunt': rows, 'active': active, 'rates': rates, 'reference': REFERENCE, 'run': run}
    return bad, '\n'.join(md) + '\n', data


def add_summary(text):
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8', newline='\n') as f:
            f.write(text)


# ------------------------------------------------------------------------------------------------ main
def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('inputs').add_argument('--tag', default='')
    for cmd in ('run', 'report'):
        q = sub.add_parser(cmd)
        q.add_argument('--work', required=True)
        q.add_argument('--out', required=True)
    a = p.parse_args(argv)

    if a.cmd == 'inputs':
        if a.tag and not re.fullmatch(r'winpkg-[0-9]{1,6}', a.tag):
            why = 'release_tag must be winpkg-N (empty: the newest one)'
            print(LQ.error_line(why))
            add_summary('# Ensaio de carga B5\n\n**FALHOU**: %s\n' % why)
            return 1
        return 0

    os.makedirs(a.out, exist_ok=True)
    run_path = os.path.join(a.out, RUN_FILE)
    if a.cmd == 'run':
        res = run_check(a.work)
        LQ.write(run_path, json.dumps(res, indent=1, ensure_ascii=False) + '\n')
        for name in SECONDS:
            if name in res:
                print('== loadtest.py %s (exit %d)\n%s' % (name, res[name]['exit'], res[name]['output']))
        if res.get('error'):
            print(res['error'])
        return 0 if all(res.get(n, {}).get('exit') == 0 for n in SECONDS) else 1

    run = LQ.load_json(run_path)
    log = LQ.read(os.path.join(a.work, 'tfs.log'), '')
    rows = hunt_lines(log, run['from'], run['to']) if run and 'to' in run else []
    active = activity(log, run['from'], run['to']) if run and 'to' in run else activity('', 0, 0)
    world = re.search(r'^world=(\S+)$', LQ.read(os.path.join(a.work, 'world.env'), ''), re.M)
    bad, md, data = build_report(run, rows, active, LQ.read(os.path.join(a.work, 'engine.txt'), ''), world.group(1) if world else '',
                                 os.environ.get('GITHUB_SHA', ''))
    LQ.write(os.path.join(a.out, 'loadtest-live.md'), md)
    LQ.write(os.path.join(a.out, 'loadtest-live.json'), json.dumps(data, indent=1, ensure_ascii=False) + '\n')
    if log:   # every line that could carry a login is dropped, the database password cut
        password = re.search(r'^mysqlPass\s*=\s*"([^"]+)"', LQ.read(os.path.join(a.work, 'server', 'config.lua'), ''), re.M)
        LQ.write(os.path.join(a.out, 'server-console-tail.txt'), BV.scrub_console(log, [password.group(1)] if password else []))
    add_summary(md)
    print(LQ.error_line('; '.join(bad)) if bad else 'a conferência do B5 passou')
    return 1 if bad else 0


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
