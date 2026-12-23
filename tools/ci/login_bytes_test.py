"""Offline checks. No database, game, network or workflow dispatch."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import login_bytes as probe


class LoginTest(unittest.TestCase):
    def test_failure_report(self):
        secret = 'SENTINEL'
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder, 'tfs.log')
            log.write_text('Server Online ' + secret)
            calls = []

            def simulate(case, trace):
                calls.append(case)
                if len(calls) == 1:
                    return True
                if len(calls) == 2:
                    raise RuntimeError(secret)
                with log.open('a') as output:
                    output.write('[ClientGuard] kicked account=SENTINEL character=SENTINEL\n')
                trace.read(BytesIO(
                    b'login-bytes: opened\nlogin-bytes: connected-7171\n'
                    b'login-bytes: visible-connecting\nlogin-bytes: visible-SENTINEL\n'
                    b'login-bytes: list SENTINEL\n> Character Name: SENTINEL\n'
                    b'ERROR: protected lua call failed SENTINEL\n'
                    b'chaos-sso1:SENTINEL\n::warning::SENTINEL\nlogin-bytes: timeout\n'))
                return False

            env = dict(GITHUB_ACTIONS='true', UT_ONLY='login_bytes', RUNNER_TEMP=folder, UL_WORK=folder)
            stdout = StringIO()
            with patch.dict(os.environ, env), patch.object(probe, 'prepare'), \
                    patch.object(probe, 'run', simulate), redirect_stdout(stdout):
                self.assertEqual(probe.main(), 1)
            self.assertEqual(calls, list(probe.CASES))
            report = Path(folder, 'login-bytes.txt').read_text()
            self.assertEqual(report, stdout.getvalue())
            self.assertNotIn(secret, report)
            self.assertNotIn('chaos-sso1:', report)
            self.assertIn('last: connected-7171 | visible: Connecting to login server...', report)
            self.assertIn('server: kicked', report)
            self.assertIn('client: timeout', report)
            self.assertIn('Summary', report)

    def test_only_first_failure_stops(self):
        for index in range(7):
            out = []
            with patch.object(probe, 'run', side_effect=lambda case, _: case != probe.CASES[index]) as run:
                self.assertEqual(probe.matrix(out.append, Path(__file__)), 1)
            self.assertEqual(run.call_count, 1 if index == 0 else 7)
            self.assertEqual(len(out[out.index('Summary') + 1:]), 7)

    def test_process_timeout(self):
        out = []
        trace = probe.Trace(out.append)
        with patch.object(subprocess, 'Popen') as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stdout = BytesIO(b'login-bytes: opened\nSENTINEL\n')
            proc.wait.side_effect = [subprocess.TimeoutExpired('SENTINEL', 150), -9]
            proc.returncode = -9
            self.assertFalse(probe.client({}, trace))
            proc.kill.assert_called_once()
        self.assertEqual(trace.last, 'opened')
        self.assertCountEqual(out, ['client: opened', 'client: process timeout'])

    def test_strict_dialog(self):
        case = probe.CASES[2]
        def simulate(env, trace):
            trace.steps = probe.expected(case)
            return True
        with patch.object(probe, 'seed', return_value=('a', 'b', 'c')), patch.object(probe, 'client', simulate):
            trace = probe.Trace(lambda _: None)
            self.assertFalse(probe.run(case, trace))
            trace.read(BytesIO(b'login-bytes: visible-capacity\n'))
            self.assertTrue(probe.run(case, trace))
            self.assertNotEqual(probe.expected(case), probe.expected(probe.CASES[0]))


if __name__ == '__main__':
    unittest.main()
