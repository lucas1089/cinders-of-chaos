#!/usr/bin/env python3
"""hardened_client.py (O1142): the folder swap on made-up files, the verdict of a start, and the rules of its workflow."""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import hardened_client as H  # noqa: E402
from clean_install_test import starts  # noqa: E402

LOCKED = 'Runtime guard: clean (release build)\nProcess lock: dacl+,nodebugpriv+,imageload+,extpoints+\n'
OPEN = 'Runtime guard: clean (development build)\nProcess lock: off (development build)\n'


def folder(tmp, **protections):
    for n in ('Chaos.exe', 'CindersLauncher.exe', 'chaos.pack', 'launcher.json'):
        with open(os.path.join(tmp, n), 'w') as f:
            f.write('old ' + n)
    doc = H.hardening_manifest.build(55)
    doc['protections'].update(protections)
    with open(os.path.join(tmp, 'chaos_hardening.json'), 'w') as f:
        json.dump(doc, f)
    exe = os.path.join(tmp, 'new.exe')
    with open(exe, 'w') as f:
        f.write('protected')
    return exe


def job_files(text):
    """the scripts of client/tools and tools/ci a workflow runs, and what those import from the same two places"""
    body = re.sub(r'(?m)^ *#.*$', '', text.split('\njobs:')[1])
    todo = set(re.findall(r'(?:client/tools|tools/ci)/[\w/]+\.(?:py|sh|cmake|lua)', body))
    out = set()
    while todo:
        f = todo.pop()
        out.add(f)
        if f.endswith('.py'):
            with open(os.path.join(ROOT, f), encoding='utf-8') as fh:
                names = re.findall(r'(?m)^\s*(?:import|from) (\w+)', fh.read())
            for d in (os.path.dirname(f), 'client/tools', 'client/tools/sprites', 'tools/ci'):
                todo |= {p for p in ('%s/%s.py' % (d, n) for n in names) if os.path.isfile(os.path.join(ROOT, p))} - out
    return out


class Trigger(unittest.TestCase):
    """a pull request that changes what a job runs starts the job; each run takes about an hour, so a file left out has its reason"""
    PATCHES = {  # no run block names a patch: the ones each job is there for
        'pair-key-live': ('0223', '0225', '0226', '0227', '0228', '0240', '0248', '0272'),
        'client-hardened-test': ('0225', '0226'),
    }
    LEFT_OUT = {
        'pair-key-live': {'tools/ci/unity_live_check.sh': 'the server side of every live run; it changes often and says nothing about the key'},
        'client-hardened-test': {
            'client/tools/assemble_client.sh': 'pair-key-live.yml runs on it',
            'client/tools/check_client_leaks.py': 'pair-key-live.yml runs on it',
        },
    }

    def test_every_file_starts_its_job(self):
        patches = os.listdir(os.path.join(ROOT, 'client', 'base-patches'))
        for name, numbers in self.PATCHES.items():
            with open(os.path.join(ROOT, '.github', 'workflows', name + '.yml'), encoding='utf-8') as f:
                text = f.read()
            paths = re.findall(r'(?m)^      - "([^"]+)"$', text.split('\npermissions:')[0])
            files = job_files(text)
            self.assertGreater(len(files), 4, name)
            files |= {'client/base-patches/' + next(p for p in patches if p.startswith(n)) for n in numbers}
            silent = {f for f in files if not starts(f, paths)}
            self.assertEqual(silent, set(self.LEFT_OUT[name]), name)


class Swap(unittest.TestCase):
    def test_swap(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = folder(tmp)
            self.assertEqual(H.swap(tmp, exe), 55)

            def read(n):
                with open(os.path.join(tmp, n), 'rb') as f:
                    return f.read()
            self.assertEqual(read('Chaos.exe'), b'protected')
            self.assertEqual(read('chaos.pack'), b'old chaos.pack')
            self.assertEqual(read('chaos_build.txt').strip(), b'55')
            self.assertFalse(os.path.exists(os.path.join(tmp, 'launcher.json')), 'an update would put the old exe back')
            p = json.loads(read('chaos_hardening.json'))['protections']
            self.assertTrue(p['anti_debug'] and p['process_lock'] and not p['pair_key'])
            bat = read('jogar-teste.bat')
            self.assertIn(b'set CHAOS_UPDATE_OFF=1\r\n', bat)
            self.assertIn(b'CindersLauncher.exe" --play-local --dir "%~dp0."\r\n', bat)
            self.assertTrue(read('LEIA-ME.txt').startswith(b'\xef\xbb\xbf'))

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = folder(tmp, process_lock=True)
            with self.assertRaisesRegex(ValueError, 'already'):
                H.swap(tmp, exe)
            os.remove(os.path.join(tmp, 'chaos.pack'))
            with self.assertRaisesRegex(ValueError, 'chaos.pack'):
                H.swap(tmp, exe)


class Log(unittest.TestCase):
    def test_in_the_folder_the_game_runs_in(self):
        """the engine opens its log by a bare name, so it is in the folder the launcher runs it in, not in the user's data"""
        with tempfile.TemporaryDirectory() as tmp:
            folder(tmp)
            self.assertEqual(H.read_log(tmp), '')
            with open(os.path.join(tmp, 'Cinders.log'), 'w') as f:
                f.write(LOCKED)
            self.assertEqual(H.read_log(tmp), LOCKED)
            self.assertEqual(H.logs(tmp), [os.path.join(tmp, 'Cinders.log')])
        with open(os.path.join(ROOT, 'launcher', 'src', 'launch.rs'), encoding='utf-8') as f:
            self.assertIn('.current_dir(&cfg.dir)', f.read())


class Judge(unittest.TestCase):
    def test_good(self):
        self.assertEqual(H.judge('locked', LOCKED, [(False, 0), (True, 5), (True, 5)]), [])
        self.assertEqual(H.judge('open', OPEN, [(True, 0)]), [])

    def test_bad(self):
        def one(word, *a):
            got = H.judge(*a)
            self.assertTrue(any(word in g for g in got), (word, got))
        one('could open', 'locked', LOCKED, [(True, 5), (True, 0)])
        one('unexpected', 'locked', LOCKED, [(True, 6)])
        one('ended before', 'locked', LOCKED, [(False, 0)])
        one('did not log', 'locked', '', [(True, 5)])
        one('not a protected', 'locked', OPEN, [(True, 5)])
        one('extpoints', 'locked', LOCKED.replace('extpoints+', 'extpoints-'), [(True, 5)])
        one('debugger', 'locked', LOCKED.replace('clean', 'debugger:peb'), [(True, 5)])
        one('says nothing', 'open', OPEN, [(True, 5)])
        one('protected build', 'open', LOCKED, [(True, 0)])

    def test_steps_are_the_engines(self):
        with open(os.path.join(ROOT, 'client', 'base-patches', '0226-process-lock.patch'), encoding='utf-8') as f:
            text = f.read()
        windows = re.search(r'case Platform::Windows:\n(.*?)break;', text, re.S).group(1)
        self.assertEqual(set(re.findall(r'out\.(\w+) = true', windows)), H.STEPS)


class Workflow(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, '.github', 'workflows', 'client-hardened-test.yml'), encoding='utf-8') as f:
            self.text = f.read()

    def test_never_a_player_release(self):
        """the VPS takes the newest winpkg-N: a test client must never carry that name nor touch one"""
        self.assertIn('TAG=clienttest-$GITHUB_RUN_NUMBER', self.text)
        for line in self.text.splitlines():
            if re.search(r'gh release (create|upload|edit|delete)', line):
                self.assertNotIn('winpkg', line)
                self.assertNotIn('$BASE', line)
        self.assertIn('startswith("clienttest-")', self.text)

    def test_same_flags_as_the_package(self):
        """the protected exe differs from the players' exe in one flag"""
        def flags(name):
            with open(os.path.join(ROOT, '.github', 'workflows', name), encoding='utf-8') as f:
                line = next(ln for ln in f if 'cmake -B build -G Ninja' in ln and 'CHAOS_REQUIRE_LAUNCHER=ON' in ln)
            return {re.sub(r'%\w+%\\chaos', 'chaos', x) for x in line.split() if x.startswith('-D')}
        a, b = flags('windows-package.yml'), flags('client-hardened-test.yml')
        self.assertEqual(a - b, {'-DCHAOS_HARDEN_RUNTIME=%HARDEN_RUNTIME%'})
        self.assertEqual(b - a, {'-DCHAOS_HARDEN_RUNTIME=ON'})


if __name__ == '__main__':
    unittest.main()
