#!/usr/bin/env python3
"""Tests of the live login queue test (S4; server/README.md "Live login queue run in CI"): tools/ci/login_queue_live.py on synthetic engine archives and
fake runs, and the rules of .github/workflows/login-queue-live.yml and of the options it uses in tools/ci/unity_live_check.sh. No server and no
network. The class EngineScript runs the engine step of the script in bash with a fake gh: CI only, skipped on Windows. Standard library only.

  python3 -I tools/ci/login_queue_live_test.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import login_queue_live as Q  # noqa: E402

COMMIT = '7dedf274029370b550afd1dd0534f21028132e47'
P105 = '0105-login-queue-place-of-total.patch'
P106 = '0106-login-queue-renew-timeout.patch'
TFS = b'\x7fELF..' + Q.BINARY_TEXT['0105'] + b'\0..'
KEY = 'ab' * 32
DB_WORD = 'dbword0123456789'
QUEUE_OK = '2 holders in game\n  Loadbot Aac: 1/1 1/3\nqueue OK: 3 waiters, 2 seats opened, entered Loadbot Aac, Loadbot Aad\n'
SIZES = (2, 3, 2)


def answer(rows=None, code=0, err=b''):
    """a fake `gh api` that lists the files of a commit"""
    def call(argv, **_):
        call.argv = argv
        body = json.dumps([{'name': n, 'sha': s, 'type': 'file'} for n, s in (rows or {}).items()]).encode()
        return subprocess.CompletedProcess(argv, code, body, err)
    return call


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def archive(self, info='chaos commit: %s\nassets: windows-assets\n' % COMMIT, tfs=TFS):
        path = os.path.join(self.tmp, 'engine.tar.gz')
        with tarfile.open(path, 'w:gz') as tar:
            for name, data in (('server/data/BUILD_INFO.txt', b'chaos commit: ' + b'0' * 40), ('server/tfs', tfs), ('BUILD_INFO.txt', info and info.encode())):
                if data is not None:
                    m = tarfile.TarInfo('CindersOfChaos-Server-Linux/' + name)
                    m.size = len(data)
                    tar.addfile(m, io.BytesIO(data))
        return path

    def check(self, rows, call=None, **kw):
        return Q.check_engine(self.archive(**kw), 'winpkg-171', 'o/r', ['0105', '0106'], call or answer(rows))


class Engine(Base):
    def setUp(self):
        super().setUp()
        self.here = Q.local_patches()

    def test_this_checkout_has_the_patches_and_their_text(self):
        self.assertIn(P105, self.here)
        self.assertIn(P106, self.here)
        patch = Q.read(os.path.join(REPO, 'server', 'src-patches', P105))
        added = ''.join(line for line in patch.splitlines() if line.startswith('+'))
        self.assertIn(Q.BINARY_TEXT['0105'].decode(), added)

    def test_blob_id_is_the_one_of_git(self):
        self.assertEqual(Q.blob_id(b''), 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')

    def test_a_new_engine_passes(self):
        call = answer(self.here)
        res = self.check(None, call)
        self.assertTrue(res['ok'], res['message'])
        self.assertEqual(call.argv[:2], ['gh', 'api'])
        self.assertTrue(call.argv[2].endswith('src-patches?ref=' + COMMIT), 'the commit of the top BUILD_INFO.txt')

    def test_an_engine_without_0106(self):
        rows = {k: v for k, v in self.here.items() if k != P106}
        res = self.check(rows)
        self.assertFalse(res['ok'])
        self.assertIn('a engine do winpkg-171 não tem o src-patch 0106', res['message'])
        self.assertIn('gere um winpkg novo com windows-package.yml', res['message'])
        self.assertEqual([r['ok'] for r in res['patches']], [True, False])

    def test_another_version_of_the_patch(self):
        res = self.check(dict(self.here, **{P106: '0' * 40}))
        self.assertFalse(res['ok'])
        self.assertIn('outra versão', res['message'])

    def test_a_binary_that_is_not_of_the_commit(self):
        res = self.check(self.here, tfs=b'You are at place {:d} on the waiting list.')
        self.assertFalse(res['ok'])
        self.assertIn('0105', res['message'])
        self.assertIn('binário', res['message'])

    def test_no_proof_is_a_failure(self):
        for res in (self.check(self.here, info='assets: x\n'), self.check(self.here, info=None), self.check(self.here, tfs=None),
                    self.check(None, answer({}, 1, b'HTTP 502')),
                    self.check(None, lambda argv, **_: subprocess.CompletedProcess(argv, 0, b'{"message": "x"}', b'')),
                    Q.check_engine(__file__, 'winpkg-1', 'o/r', ['0106'], answer(self.here)),
                    Q.check_engine(self.archive(), 'winpkg-1', '', ['0106'], answer(self.here)),
                    Q.check_engine(self.archive(), 'winpkg-1', 'o/r', ['9999'], answer(self.here))):
            self.assertFalse(res['ok'])
            self.assertIn('não deu para provar', res['message'])

    def test_command_writes_the_result(self):
        out = os.path.join(self.tmp, 'check.json')
        old, Q.patches_at = Q.patches_at, lambda repo, commit, call=None: {P105: self.here[P105]}
        try:
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                code = Q.main(['engine', '--tar', self.archive(), '--source', 'winpkg-171', '--repo', 'o/r', '--patches', '0105,0106', '--out', out])
        finally:
            Q.patches_at = old
        self.assertEqual(code, 1)
        self.assertIn('::error::a engine do winpkg-171 não tem o src-patch 0106', text.getvalue())
        self.assertFalse(Q.load_json(out)['ok'])


class Inputs(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(Q.input_problems('', '2', '3', '2'), [])
        self.assertEqual(Q.input_problems('winpkg-172', '20', '19', '20'), [])

    def test_refused(self):
        for bad in (('172', '2', '3', '2'), ('winpkg-1;x', '2', '3', '2'), ('winpkg-1\n', '2', '3', '2'), ('', '0', '3', '1'), ('', '2', '20', '2'),
                    ('', '2', '3', '3'), ('', '', '3', '2'), ('', '2', 'x', '2'), ('', '-1', '3', '1')):
            self.assertTrue(Q.input_problems(*bad), bad)


class Run(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.tmp, 'server'))
        Q.write(os.path.join(self.tmp, 'server', 'config.lua'),
                'mysqlHost = "127.0.0.1"\nmysqlUser = "chaos"\nmysqlPass = "%s"\nmysqlDatabase = "chaos"\nmysqlPort = 13306\n'
                'loginProtocolPort = 17171\nmaxPlayers = 2 -- x\n' % DB_WORD)
        Q.write(os.path.join(self.tmp, 'client-chaos.env'), 'export CHAOS_LIVE_PORT=17171\nexport CHAOS_CLIENT_KEY=%s\n' % KEY)

    def runner(self, codes):
        self.calls = []

        def go(argv, env, seconds):
            self.calls.append((argv, env))
            return codes[len(self.calls) - 1], 'says %s and %s\n' % (KEY, DB_WORD)
        return go

    def test_the_commands(self):
        res = Q.run_queue(self.tmp, 2, 3, 2, self.runner([0, 0]))
        setup, queue = (argv[3:] for argv, _ in self.calls)
        self.assertEqual(setup, ['setup', '--count', '5'])
        self.assertEqual(queue[:7], ['queue', '--holders', '2', '--waiters', '3', '--open', '2'])
        self.assertEqual(queue[7:], ['--port', '17171', '--key', os.path.join(self.tmp, 'server', 'key.pem')])
        env = self.calls[0][1]
        self.assertEqual((env['CHAOS_DB_PASS'], env['CHAOS_DB_PORT'], env['CHAOS_CLIENT_KEY']), (DB_WORD, '13306', KEY))
        for argv, _ in self.calls:
            self.assertNotIn(DB_WORD, ' '.join(argv))
            self.assertNotIn(KEY, ' '.join(argv))
        self.assertNotIn(KEY, json.dumps(res))
        self.assertNotIn(DB_WORD, json.dumps(res))

    def test_loadtest_takes_the_commands(self):
        sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
        import loadtest
        Q.run_queue(self.tmp, 2, 3, 2, self.runner([0, 0]))
        old = os.environ.pop('CHAOS_CLIENT_KEY', None)
        try:
            parsed = [loadtest.parse(argv[3:]) for argv, _ in self.calls]
        finally:
            if old is not None:
                os.environ['CHAOS_CLIENT_KEY'] = old
        self.assertEqual((parsed[0].count, parsed[0].classes), (5, ''))
        self.assertEqual((parsed[1].holders, parsed[1].waiters, parsed[1].open, parsed[1].port), (2, 3, 2, 17171))

    def test_a_failed_setup_stops(self):
        res = Q.run_queue(self.tmp, 2, 3, 2, self.runner([1]))
        self.assertNotIn('queue', res)

    def test_not_ready(self):
        self.assertIn('maxPlayers', Q.run_queue(self.tmp, 3, 3, 2, self.runner([]))['error'])
        os.remove(os.path.join(self.tmp, 'client-chaos.env'))
        self.assertIn('não está pronto', Q.run_queue(self.tmp, 2, 3, 2, self.runner([]))['error'])

    def test_execute(self):
        self.assertEqual(Q.execute([sys.executable, '-c', 'import os; print(os.environ["LQ_X"]); raise SystemExit(3)'], {'LQ_X': 'y'}, 60)[0], 3)
        code, text = Q.execute([sys.executable, '-c', 'import time; print("a", flush=True); time.sleep(60)'], {}, 3)
        self.assertEqual(code, 124)
        self.assertIn('limite', text)


class Verdict(Base):
    GOOD = {'ok': True, 'message': 'm', 'source': 'winpkg-172', 'commit': COMMIT, 'patches': [{'number': '0106', 'name': P106, 'ok': True, 'proof': 'p'}]}

    def result(self, code, text):
        return {'setup': {'exit': 0, 'output': 'bot characters in the database: 5'}, 'queue': {'exit': code, 'output': text}}

    def test_pass(self):
        self.assertTrue(Q.verdict(self.GOOD, self.result(0, QUEUE_OK))[0])

    def test_every_failure_names_its_cause(self):
        missing = dict(self.GOOD, ok=False, message='a engine do winpkg-171 não tem o src-patch 0106')
        cases = [
            (None, None, 'não chegou a ser checada'),
            (missing, None, 'não tem o src-patch 0106'),
            (missing, self.result(0, QUEUE_OK), 'não tem o src-patch 0106'),
            (self.GOOD, None, 'servidor não subiu'),
            (self.GOOD, {'error': 'maxPlayers do servidor é 400'}, 'maxPlayers'),
            (self.GOOD, {'setup': {'exit': 1, 'output': ''}}, 'setup falhou'),
            (self.GOOD, self.result(1, 'queue FAIL: 3 waiters, 2 seats opened, entered none\n  - Loadbot Aad: the place went back: 2 3\n  - x\n'),
             'the place went back: 2 3; x'),
            (self.GOOD, self.result(2, 'queue ABORT: holder Loadbot Aaa did not get in: timeout\n'), 'holder Loadbot Aaa did not get in'),
            (self.GOOD, self.result(1, 'Traceback'), 'veja a saída'),
            (self.GOOD, self.result(124, ''), 'limite'),
            (self.GOOD, self.result(0, ''), 'sem a linha'),
        ]
        for check, run, words in cases:
            ok, cause = Q.verdict(check, run)
            self.assertFalse(ok, words)
            self.assertIn(words, cause)

    def report(self, check, run):
        work, out, summary = (os.path.join(self.tmp, n) for n in ('ul', 'out', 'summary.md'))
        os.makedirs(os.path.join(work, 'server'), exist_ok=True)
        os.makedirs(out, exist_ok=True)
        if check:
            Q.write(os.path.join(work, Q.CHECK_FILE), json.dumps(check))
        if run:
            Q.write(os.path.join(out, Q.RUN_FILE), json.dumps(run))
        Q.write(os.path.join(work, 'engine.txt'), 'release winpkg-170\n')
        Q.write(os.path.join(work, 'server', 'config.lua'), 'mysqlPass = "%s"\n' % DB_WORD)
        Q.write(os.path.join(work, 'tfs.log'), 'Server Online %s\n' % DB_WORD)
        old = os.environ.get('GITHUB_STEP_SUMMARY')
        os.environ['GITHUB_STEP_SUMMARY'] = summary
        text = io.StringIO()
        try:
            with contextlib.redirect_stdout(text):
                code = Q.main(['report', '--work', work, '--out', out, '--holders', '2', '--waiters', '3', '--open', '2'])
        finally:
            if old is None:
                del os.environ['GITHUB_STEP_SUMMARY']
            else:
                os.environ['GITHUB_STEP_SUMMARY'] = old
        self.assertEqual(Q.read(summary), Q.read(os.path.join(out, 'login-queue-live.md')))
        self.assertNotIn(DB_WORD, Q.read(os.path.join(out, 'server-console-tail.txt')))
        return code, Q.read(summary), text.getvalue()

    def test_report_of_a_pass(self):
        code, md, _ = self.report(self.GOOD, self.result(0, QUEUE_OK))
        self.assertEqual(code, 0)
        for words in ('**PASSOU**', 'winpkg-172', P106, 'queue OK: 3 waiters', COMMIT):
            self.assertIn(words, md)

    def test_report_of_a_failure(self):
        code, md, text = self.report(None, None)
        self.assertEqual(code, 1)
        self.assertIn('**FALHOU**', md.split('\n')[2])
        self.assertIn('winpkg-170', md, 'the engine it had downloaded')
        self.assertTrue(text.startswith('::error::'))

    def test_error_line_is_one_line(self):
        self.assertEqual(Q.error_line('a\n::x 5%'), '::error::a%0A::x 5%25')

    def test_output_cannot_close_the_block(self):
        _, _, md, _ = Q.build_report(self.GOOD, self.result(0, QUEUE_OK + '```\n# x\n'), '', SIZES)
        self.assertIn('````text', md)


class Wiring(unittest.TestCase):
    def setUp(self):
        self.flow = Q.read(os.path.join(REPO, '.github', 'workflows', 'login-queue-live.yml'))
        self.script = Q.read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))

    def test_manual_and_secret_free(self):
        on = self.flow.split('\non:', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('workflow_dispatch:', on)
        for trigger in ('push:', 'pull_request', 'schedule:', 'workflow_run'):
            self.assertNotIn(trigger, on)
        self.assertNotIn('secrets.', self.flow)
        self.assertIn('permissions:\n  contents: read\n', self.flow)
        self.assertIn('::add-mask::$key', self.flow)
        for body in re.findall(r'run: [|>]-?\n((?: {10}.*\n|\n)+)', self.flow) + re.findall(r'run: ([^|>\n].*)', self.flow):
            self.assertNotIn('${{', body, 'an input reaches a script through its environment only')

    def test_defaults_and_order(self):
        for name, value in (('release_tag', ''), ('holders', '2'), ('waiters', '3'), ('open', '2')):
            block = re.search(r'\n      %s:\n((?:        .*\n)+)' % name, self.flow).group(1)
            self.assertIn('default: "%s"\n' % value, block)
        steps = ['login_queue_live.py inputs', '--serve-only', 'login_queue_live.py run', '--stop', 'login_queue_live.py report', 'upload-artifact']
        at = [self.flow.rindex(s) for s in steps]
        self.assertEqual(at, sorted(at))
        for line in ('UL_ENGINE_PATCHES: "0105,0106"', 'UL_MAX_PLAYERS: ${{ inputs.holders }}', 'UL_ENGINE_TAG: ${{ inputs.release_tag }}'):
            self.assertIn(line, self.flow)

    def test_the_upload_names_its_files(self):
        upload = self.flow.split('Upload the report', 1)[1].split('path: |', 1)[1]
        files = re.findall(r'login-queue-live/(\S+)', upload)
        self.assertEqual(files, ['login-queue-live.md', 'login-queue-live.json', 'server-console-tail.txt'])

    def test_server_script_options_are_off_by_default(self):
        for name in ('UL_ENGINE_TAG', 'UL_ENGINE_PATCHES', 'UL_MAX_PLAYERS'):
            code = [line for line in self.script.splitlines() if not line.lstrip().startswith('#') and name in line]
            self.assertTrue(any('${%s:-' % name in line for line in code), name)
        self.assertIn("*([('maxPlayers', max_players)] if max_players else [])", self.script)
        self.assertIn('WORK/engine-check.json'.replace('WORK', '"$WORK') + '"', self.script)

    def test_the_patch_check_comes_before_the_set_up(self):
        main = self.script.split('- main\n', 1)[1]
        self.assertLess(main.index('get_engine; mark "engine check"'), main.index('prepare_base; mark'))

    def test_max_players_in_the_run_config(self):
        """write_config's own Python, on a small config.lua: UL_MAX_PLAYERS sets maxPlayers, empty leaves the file as before"""
        code = self.script.split('write_config() {', 1)[1].split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        keys = ('ip', 'loginProtocolPort', 'gameProtocolPort', 'statusProtocolPort', 'mysqlHost', 'mysqlUser', 'mysqlPass', 'mysqlDatabase', 'mysqlPort', 'mysqlSock')
        with tempfile.TemporaryDirectory() as d:
            for value, want in (('2', 'maxPlayers = 2'), ('', 'maxPlayers = 0')):
                path = os.path.join(d, 'config.lua')
                Q.write(path, ''.join('%s = 1\n' % k for k in keys) + 'maxPlayers = 0\n')
                p = subprocess.run([sys.executable, '-I', '-', path, '1', '2', '3', 'x', os.path.join(REPO, 'server', 'tools'), value],
                                   input=code.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertEqual(p.returncode, 0, p.stdout)
                self.assertEqual(re.findall(r'^maxPlayers.*$', Q.read(path), re.M), [want])


GH = r"""#!/usr/bin/env bash
# a fake gh: the releases, the files of a commit and the download, from $FIX
set -euo pipefail
echo "$*" >> "$FIX/calls"
case "$1 $2" in
  "api repos/o/r/releases?per_page=30") jq -r "$4" "$FIX/releases.json" ;;
  "api repos/o/r/releases/tags/"*) jq -r --arg t "${2##*/}" '.[] | select(.tag_name == $t)' "$FIX/releases.json" | jq -r "$4" ;;
  "api repos/o/r/contents/"*) cat "$FIX/contents.json" ;;
  "release download") cp "$FIX/engine.tar.gz" "$9/CindersOfChaos-Server-Linux.tar.gz" ;;
  *) echo "fake gh: $*" >&2; exit 1 ;;
esac
"""


@unittest.skipUnless(testskip.have(os.name != 'nt', 'POSIX', 'get_engine and fetch_engine in bash'), 'bash is for CI')
class EngineScript(Base):
    """get_engine and fetch_engine of unity_live_check.sh as they stand in the script"""

    def go(self, listed, **env):
        fix = os.path.join(self.tmp, 'fix')
        for name in ('fix', 'bin', 'work', 'server'):
            shutil.rmtree(os.path.join(self.tmp, name), ignore_errors=True)
            os.makedirs(os.path.join(self.tmp, name))
        with tarfile.open(os.path.join(fix, 'engine.tar.gz'), 'w:gz') as tar:
            for name, data in (('server/tfs', TFS), ('server/lib/libx.so', b'x'), ('BUILD_INFO.txt', b'chaos commit: %s\n' % COMMIT.encode())):
                m = tarfile.TarInfo('CindersOfChaos-Server-Linux/' + name)
                m.size = len(data)
                tar.addfile(m, io.BytesIO(data))
        asset = [{'name': 'CindersOfChaos-Server-Linux.tar.gz', 'id': 7}]
        Q.write(os.path.join(fix, 'releases.json'), json.dumps([
            {'tag_name': 'adminapp-9', 'assets': asset}, {'tag_name': 'winpkg-173', 'assets': []},
            {'tag_name': 'winpkg-172', 'assets': asset}, {'tag_name': 'winpkg-170', 'assets': asset}]))
        Q.write(os.path.join(fix, 'contents.json'), json.dumps([{'name': n, 'sha': s, 'type': 'file'} for n, s in listed.items()]))
        gh = os.path.join(self.tmp, 'bin', 'gh')
        Q.write(gh, GH)
        os.chmod(gh, 0o755)
        script = Q.read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        part = script.split('- 4. engine\n', 1)[1].split('\n# ------', 1)[0]
        head = "set -euo pipefail\nlog() { echo \"== $*\"; }\ndie() { echo \"::error::$*\" >&2; exit 1; }\n"
        tail = '\nif [ -n "${UL_ENGINE_PATCHES:-}" ]; then get_engine; echo CHECKED; fi\nfetch_engine\necho DONE\n'
        clean = {k: v for k, v in os.environ.items() if not k.startswith('UL_') and k != 'GITHUB_REPOSITORY'}
        clean.update(env, FIX=fix, REPO=REPO, WORK=os.path.join(self.tmp, 'work'), SERVER=os.path.join(self.tmp, 'server'), UL_ENGINE_REPO='o/r',
                     PATH=os.path.join(self.tmp, 'bin') + os.pathsep + os.environ['PATH'])
        p = subprocess.run(['bash', '-c', head + part + tail], env=clean, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        text = p.stdout.decode('utf-8', 'replace')
        calls = Q.read(os.path.join(fix, 'calls'), '')
        self.assertLessEqual(calls.count('release download'), 1, 'the archive is downloaded once')
        return p.returncode, text, calls

    def test_the_default_is_the_newest_package_unchecked(self):
        code, text, calls = self.go({})
        self.assertEqual(code, 0, text)
        self.assertIn('engine (tfs of the newest winpkg release with a Linux server)', text)
        self.assertIn('release winpkg-172, tfs', text)
        self.assertNotIn('contents', calls)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'work', Q.CHECK_FILE)))
        self.assertTrue(os.access(os.path.join(self.tmp, 'server', 'tfs'), os.X_OK))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, 'server', 'lib', 'libx.so')))

    def test_a_named_package(self):
        code, text, _ = self.go({}, UL_ENGINE_TAG='winpkg-170')
        self.assertEqual(code, 0, text)
        self.assertEqual(Q.read(os.path.join(self.tmp, 'work', 'engine.txt')), 'release winpkg-170\n')
        code, text, _ = self.go({}, UL_ENGINE_TAG='winpkg-999')
        self.assertEqual(code, 1)
        self.assertIn('no winpkg-999 release', text)

    def test_the_patch_check(self):
        here = Q.local_patches()
        code, text, _ = self.go(here, UL_ENGINE_PATCHES='0105,0106')
        self.assertEqual(code, 0, text)
        self.assertIn('CHECKED', text)
        code, text, _ = self.go({P105: here[P105]}, UL_ENGINE_PATCHES='0105,0106')
        self.assertEqual(code, 1, text)
        self.assertNotIn('CHECKED', text)
        self.assertIn('a engine do winpkg-172 não tem o src-patch 0106', text)
        self.assertFalse(Q.load_json(os.path.join(self.tmp, 'work', Q.CHECK_FILE))['ok'])


if __name__ == '__main__':
    unittest.main()
