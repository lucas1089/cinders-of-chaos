#!/usr/bin/env python3
"""Tests of the load rehearsal check of B5 (server/README.md "Load rehearsal check in CI (B5)"): tools/ci/loadtest_live.py on fake runs, its numbers
against docs/BETA_READINESS.md, and the rules of .github/workflows/loadtest-live.yml and of UL_LOADTEST in tools/ci/unity_live_check.sh.
No server, no network, no shell. Standard library only.

  python3 -I tools/ci/loadtest_live_test.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))

import loadtest  # noqa: E402
import loadtest_live as L  # noqa: E402

KEY = 'ab' * 32
DB_WORD = 'dbword0123456789'
SETUP = 'campaign map campaign_world: hunting places by level: 100: 460, 300: 1338\nbot characters in the database (vocation, level, count):\n'
CLEAN = 'loadbot accounts and characters deleted; loadbot accounts left: 0\n'


def load_text(casts=1404, support=342, entered='30 / 30', head=''):
    return ('Load test: 30 bots, 180s at full load, walk every 1.0s, say every 20.0s%s\n  entered the game %s; failed 0; kicked within 10 s of entering 0\n'
            '  casts %d, support_casts %d\n  game loop lag at 30+ players (probe, 36 reports): avg 900.0 ms, worst 5 s avg 2000.0 ms, max 9000 ms\n'
            % (head, entered, casts, support))


def good(**kw):
    run = {'setup': {'exit': 0, 'output': SETUP}, 'from': 1000, 'to': 1240, 'run': {'exit': 0, 'output': load_text()}, 'cleanup': {'exit': 0, 'output': CLEAN}}
    run.update(kw)
    return run


def line(t=1100, bots=30, fighting=20, armed=30, faced=300, mana=9000):
    return '[loadtest-hunt] t=%d bots=%d fighting=%d armed=%d faced=%d mana_used=%d\n' % (t, bots, fighting, armed, faced, mana)


ROWS = L.hunt_lines(line(1020, bots=6, armed=6, faced=9, mana=400) + line(1080) + line(1140), 1000, 1240)


def bots_line(t=1100, idle=(), faced=3, mana=500):
    """the line of each bot; the bots of the levels `idle` do nothing"""
    plan = [loadtest.assign(i, loadtest.parse_weights(L.CLASSES), [100, 300, 600, 1000])[1] for i in range(30)]
    return '[loadtest-hunt-bots] t=%d %s\n' % (t, ' '.join(
        '%s=%s' % (loadtest.bot_name(i)[8:], '0/0' if lv in idle else '%d/%d' % (faced, mana)) for i, lv in enumerate(plan)))


ACTIVE = L.activity(bots_line(), 1000, 1240)


def check(run, rows, active=ACTIVE):
    return L.problems(run, rows, active)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        for name in ('server', 'run'):
            os.makedirs(os.path.join(self.tmp, name))
        L.LQ.write(os.path.join(self.tmp, 'server', 'config.lua'),
                   'mysqlHost = "127.0.0.1"\nmysqlUser = "chaos"\nmysqlPass = "%s"\nmysqlDatabase = "chaos"\nmysqlPort = 13306\n'
                   'loginProtocolPort = 17171\nmaxPlayers = 400\n' % DB_WORD)
        L.LQ.write(os.path.join(self.tmp, 'client-chaos.env'), 'export CHAOS_CLIENT_KEY=%s\n' % KEY)
        L.LQ.write(os.path.join(self.tmp, 'run', 'tfs.pid'), '4321\n')

    def go(self, codes, line_comes=True):
        self.calls = []

        def wait(work):
            self.calls.append([None, None, None, 'wait'])
            return line_comes

        def runner(argv, env, seconds):
            self.calls.append(argv)
            self.assertEqual((env['CHAOS_DB_PASS'], env['CHAOS_CLIENT_KEY']), (DB_WORD, KEY))
            return codes[argv[3]], 'says %s and %s\n' % (KEY, DB_WORD)
        res = L.run_check(self.tmp, runner, iter((1000.4, 1240.2)).__next__, wait)
        self.order = [c[3] for c in self.calls]
        self.calls = [c for c in self.calls if c[0]]
        return res

    def test_the_run_starts_right_after_a_minute_line(self):
        self.go({'setup': 0, 'run': 0, 'cleanup': 0})
        self.assertEqual(self.order, ['setup', 'wait', 'run', 'cleanup'])
        self.assertLess(L.BOTS * L.RAMP, 60 - 10, 'every bot is in game before the first line of the run')
        res = self.go({'setup': 0, 'cleanup': 0}, line_comes=False)
        self.assertEqual(self.order, ['setup', 'wait', 'cleanup'])
        self.assertTrue(any('não escreveu a linha do minuto' in p for p in check(res, [])))
        log, naps = os.path.join(self.tmp, 'tfs.log'), []

        def nap(seconds):
            naps.append(seconds)
            if len(naps) == 3:
                L.LQ.write(log, line(900, bots=0) + '[loadtest-hunt] t=960 bots')   # half a line does not count
            if len(naps) == 5:
                L.LQ.write(log, line(900, bots=0) + line(960, bots=0))
        L.LQ.write(log, '[loadtest-hunt] running (TEST ONLY)\n' + line(900, bots=0))
        self.assertTrue(L.wait_line(self.tmp, nap))
        self.assertEqual(len(naps), 5)
        self.assertFalse(L.wait_line(self.tmp, lambda s: None))

    def test_thirty_bots_hunt_at_every_level(self):
        a = loadtest.parse(L.commands({'port': '1', 'key': 'k', 'pid': '2'}, self.tmp)[0][1])
        plan = loadtest.class_plan(a)
        world = {'temples': [(1, 1, 7)], 'spots': [(lv // 2, lv, lv * 10 + k, 5000, 8) for lv in a.level_list for k in range(9)]}
        places = loadtest.world_positions(world, [lv for _, lv in plan], a.town_share)
        hunting = {}
        for (_, level), (x, y, z) in zip(plan, places):
            if y == 5000:
                self.assertIn((x, y, z), [s[2:] for s in loadtest.world_fit(world['spots'], level)])
                hunting[level] = hunting.get(level, 0) + 1
        self.assertEqual(sorted(hunting), [100, 300, 600, 1000])
        self.assertEqual((sum(hunting.values()), min(hunting.values())), (27, 6))
        self.assertEqual({c for c, _ in plan}, {c for c, _ in a.class_weights}, 'and every class is there')

    def test_the_commands_are_the_ones_of_the_script(self):
        res = self.go({'setup': 0, 'run': 0, 'cleanup': 0})
        self.assertEqual([c[3] for c in self.calls], ['setup', 'run', 'cleanup'])
        self.assertEqual((res['from'], res['to']), (1000, 1241))
        text = json.dumps([res, self.calls])
        self.assertNotIn(DB_WORD, text)
        self.assertNotIn(KEY, text)
        setup, run, _ = (loadtest.parse(c[3:]) for c in self.calls)
        for a in (setup, run):
            self.assertEqual((a.count, a.level_list, a.server_data), (30, [100, 300, 600, 1000], os.path.join(self.tmp, 'server')))
        self.assertEqual((setup.power, setup.town_share), (1.6, 0.1))
        self.assertEqual((run.hunt, run.pull, run.duration, run.ramp, run.port, run.server_pid), (True, (8, 6.0), 180, 1.5, 17171, 4321))
        self.assertEqual(run.server_log, os.path.join(self.tmp, 'tfs.log'))
        doc = L.LQ.read(os.path.join(REPO, 'docs', 'BETA_READINESS.md'))
        for words in ('"%s"' % L.CLASSES, '--levels %s' % L.LEVELS, '--power 1.6 --town-share 0.1', '--hunt --pull 8,6', '--count %d' % L.BOTS,
                      '--duration %d --ramp %s' % (L.DURATION, L.RAMP), '15,8 ataques e 3,8 suportes por bot por minuto', '90% da referência'):
            self.assertIn(words, doc)
        self.assertEqual((L.REFERENCE, L.SHARE), ({'casts': 15.8, 'support_casts': 3.8}, 0.9))

    def test_the_ramp_has_the_share_of_the_reference_run(self):
        """300 bots 0.5 s apart over 600 s: the bots cast while the others log in, the same share of the time as here"""
        reference = loadtest.parse(['run']).ramp * 299 / 2 / 600
        self.assertAlmostEqual(L.RAMP * (L.BOTS - 1) / 2 / L.DURATION, reference, delta=0.01)

    def test_cleanup_always_runs(self):
        res = self.go({'setup': 1, 'cleanup': 0})
        self.assertEqual([c[3] for c in self.calls], ['setup', 'cleanup'])
        self.assertNotIn('run', res)
        self.go({'setup': 0, 'run': 124, 'cleanup': 0})
        self.assertEqual([c[3] for c in self.calls], ['setup', 'run', 'cleanup'])

    def test_not_ready(self):
        os.remove(os.path.join(self.tmp, 'run', 'tfs.pid'))
        self.assertIn('não está pronto', self.go({})['error'])

    def report(self, run, log):
        out, summary = os.path.join(self.tmp, 'out'), os.path.join(self.tmp, 'summary.md')
        os.makedirs(out, exist_ok=True)
        if run:
            L.LQ.write(os.path.join(out, L.RUN_FILE), json.dumps(run))
        L.LQ.write(os.path.join(self.tmp, 'tfs.log'), log + 'x %s\n' % DB_WORD)
        L.LQ.write(os.path.join(self.tmp, 'world.env'), 'world=campaign_world\nmap=campaign_world\n')
        old = os.environ.get('GITHUB_STEP_SUMMARY')
        os.environ['GITHUB_STEP_SUMMARY'] = summary
        text = io.StringIO()
        try:
            with contextlib.redirect_stdout(text):
                code = L.main(['report', '--work', self.tmp, '--out', out])
        finally:
            if old is None:
                del os.environ['GITHUB_STEP_SUMMARY']
            else:
                os.environ['GITHUB_STEP_SUMMARY'] = old
        md = L.LQ.read(summary)
        self.assertEqual(md, L.LQ.read(os.path.join(out, 'loadtest-live.md')))
        self.assertNotIn(DB_WORD, L.LQ.read(os.path.join(out, 'server-console-tail.txt')))
        return code, md, text.getvalue()

    def test_report(self):
        code, md, _ = self.report(good(), bots_line(1080) + line(1080) + bots_line(1140, idle=(600,)) + line(1140))
        self.assertEqual(code, 0)
        for words in ('**PASSOU**', '- Mapa: campaign_world', '| 1080 | 30 | 20 | 30 | 300 | 9000 |', '| ataques | 15,60 | 15,80 | 14,22 |', '| 100 | 8 | 8 |\n| 300 | 8 | 8 |\n| 600 | 7 | 7 |\n| 1000 | 7 | 7 |', 'loadbot accounts left: 0'):
            self.assertIn(words, md)

    def test_report_of_no_run(self):
        code, md, text = self.report(None, '')
        self.assertEqual(code, 1)
        self.assertIn('**FALHOU**: o servidor não subiu', md)
        self.assertTrue(text.startswith('::error::'))


class Verdict(unittest.TestCase):
    def test_pass_whatever_the_delay(self):
        self.assertEqual(check(good(), ROWS), [], 'the 9 s of lag in the report decide nothing')

    def test_the_casts_as_the_script_counts_them(self):
        self.assertEqual({k: round(v, 2) for k, v in L.cast_rates(load_text(1404, 342)).items()}, {'casts': 15.6, 'support_casts': 3.8})
        self.assertEqual(check(good(run={'exit': 0, 'output': load_text(1280, 308)}), ROWS), [], 'just over 90%')

    def test_each_red_condition_alone(self):
        """one thing wrong in a good run: exactly that cause"""
        early = {'bots': 6, 'armed': 6, 'faced': 9, 'mana': 400}
        ok = line(1020, **early) + line(1080) + line(1140)
        self.assertEqual(check(good(), L.hunt_lines(ok, 1000, 1240)), [])
        for bad, words in (({'armed': 5}, 'armed=5 com bots=6'), ({'faced': 0}, 'faced=0 com bots=6'), ({'mana': 0}, 'mana_used=0 com bots=6')):
            got = check(good(), L.hunt_lines(line(1020, **dict(early, **bad)) + line(1080) + line(1140), 1000, 1240))
            self.assertEqual((len(got), words in got[0]), (1, True), got)
        for bad, words in (({'armed': 29}, 'armed=29 com bots=30'), ({'faced': 0}, 'faced=0 com bots=30'), ({'mana': 0}, 'mana_used=0 com bots=30')):
            got = check(good(), L.hunt_lines(line(1020, **early) + line(1080) + line(1140, **bad), 1000, 1240))
            self.assertEqual((len(got), words in got[0]), (1, True), got)
        got = check(good(), L.hunt_lines(line(1020, bots=6, armed=6, faced=0, mana=0) + line(1080) + line(1140), 1000, 1240))
        self.assertEqual([p.split('=0')[0] for p in got], ['faced', 'mana_used'], 'the six bots of the review')
        for kw, words in (({'casts': 1279}, 'ataques'), ({'support': 307}, 'suportes')):
            got = check(good(run={'exit': 0, 'output': load_text(**kw)}), ROWS)
            self.assertEqual((len(got), words in got[0]), (1, True), got)
        for left in ('1', '30', 'unknown'):
            got = check(good(cleanup={'exit': 0, 'output': CLEAN.replace(': 0', ': ' + left)}), ROWS)
            self.assertEqual((len(got), 'sobraram contas loadbot' in got[0]), (1, True), got)

    def test_a_level_without_an_active_bot(self):
        def active(*lines):
            return L.activity(''.join(lines), 1000, 1240)
        self.assertEqual(ACTIVE, {100: (8, 8), 300: (8, 8), 600: (7, 7), 1000: (7, 7)})
        got = check(good(), ROWS, active(bots_line(idle=(600, 1000))))
        self.assertEqual((len(got), 'no nível 600, 1000' in got[0]), (1, True), got)
        one = bots_line(idle=(1000,)).replace(' Aad=0/0', ' Aad=1/20')
        self.assertEqual(active(one)[1000], (1, 7))
        self.assertEqual(check(good(), ROWS, active(one)), [], 'one active bot of the level is enough')
        self.assertEqual(active(bots_line(1080, faced=0), bots_line(1140, mana=0)), ACTIVE, 'turns in one minute, mana in another')
        for lines in ((bots_line(mana=0),), (bots_line(faced=0),), (bots_line(999), bots_line(1241)), ()):
            got = check(good(), ROWS, active(*lines))
            self.assertEqual((len(got), 'no nível 100, 300, 600, 1000' in got[0]), (1, True), got)
        self.assertEqual(L.hunt_lines(bots_line(), 1000, 1240), [], 'not taken for a minute line')

    def test_every_failure_names_its_cause(self):
        def load(**kw):
            return {'run': {'exit': 0, 'output': load_text(**kw)}}

        def rows(**kw):
            return L.hunt_lines(line(1080) + line(1140, **kw), 1000, 1240)
        cases = [
            (None, [], 'não subiu'),
            ({'error': 'x não está pronto'}, [], 'não está pronto'),
            (good(setup={'exit': 1, 'output': 'campaign map w: no hunting place for level 600\n'}, run=None), [], 'no hunting place for level 600'),
            (good(setup={'exit': 0, 'output': 'bot characters\n'}), ROWS, 'não usou o mapa da campanha'),
            (good(run={'exit': 124, 'output': 'x\n(parado no limite de 900 s)\n'}), ROWS, 'parado no limite'),
            (good(**load(entered='29 / 30')), ROWS, 'entraram 29 de 30'),
            (good(**load(head=' (stopped early)')), ROWS, 'parou antes do fim'),
            (good(**load(casts=1279)), ROWS, '14,21 ataques por bot por minuto, abaixo de 14,22'),
            (good(**load(support=307)), ROWS, 'suportes por bot por minuto, abaixo de 3,42'),
            (good(run={'exit': 0, 'output': 'entered the game 30 / 30'}), ROWS, '0,00 ataques'),
            (good(), rows(armed=29), 'armed=29 com bots=30'),
            (good(), L.hunt_lines(line(1020, bots=5, armed=4) + line(1080), 1000, 1240), 'armed=4 com bots=5'),
            (good(), rows(faced=0), 'faced=0'),
            (good(), rows(mana=0), 'mana_used=0'),
            (good(), [], 'nenhuma linha'),
            (good(), L.hunt_lines(line(1080, bots=29, armed=29), 1000, 1240), 'nenhuma linha'),
            (good(cleanup={'exit': 1, 'output': 'loadbot accounts and characters deleted; loadbot accounts left: 2\n'}), ROWS, 'sobraram contas loadbot'),
            (good(cleanup={'exit': 0, 'output': 'loadbot accounts left: 10\n'}), ROWS, 'sobraram contas loadbot'),
            (good(cleanup=None), ROWS, 'sobraram contas loadbot'),
        ]
        for run, lines, words in cases:
            got = check(run, lines)
            self.assertTrue(any(words in p for p in got), '%s: %s' % (words, got))

    def test_lines_outside_the_run(self):
        log = line(999, armed=1) + line(1241, armed=1) + line(1100, bots=0, armed=0) + 'noise\n' + line(1101)
        self.assertEqual([r['t'] for r in L.hunt_lines(log, 1000, 1240)], [1101])

    def test_the_line_is_the_one_of_the_hunt_script(self):
        lua = L.LQ.read(os.path.join(REPO, 'server', 'tools', 'loadtest_hunt.lua'))
        self.assertIn('"[loadtest-hunt] t=%d bots=%d fighting=%d armed=%d faced=%d mana_used=%d"', lua)
        self.assertIn('"[loadtest-hunt-bots] t=%d %s"', lua)
        self.assertIn('"%s=%d/%d"', lua)

    def test_inputs(self):
        for tag, code in (('', 0), ('winpkg-172', 0), ('172', 1), ('winpkg-1;x', 1), ('winpkg-1\n', 1)):
            old = os.environ.pop('GITHUB_STEP_SUMMARY', None)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(L.main(['inputs', '--tag', tag]), code, tag)
            finally:
                if old is not None:
                    os.environ['GITHUB_STEP_SUMMARY'] = old


class Wiring(unittest.TestCase):
    def setUp(self):
        self.flow = L.LQ.read(os.path.join(REPO, '.github', 'workflows', 'loadtest-live.yml'))
        self.script = L.LQ.read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))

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

    def test_order_and_server(self):
        steps = ['loadtest_live.py inputs', '--serve-only\n', 'loadtest_live.py run', '--stop', 'loadtest_live.py report', 'upload-artifact']
        at = [self.flow.rindex(s) for s in steps]
        self.assertEqual(at, sorted(at))
        for text in ('UL_WORLD: campaign\n', 'UL_LOADTEST: "1"\n', 'UL_CLIENT_PAIR: assets\n', 'UL_ENGINE_TAG: ${{ inputs.release_tag }}\n'):
            self.assertIn(text, self.flow)
        files = re.findall(r'loadtest-live/(\S+)', self.flow.split('Upload the report', 1)[1].split('path: |', 1)[1])
        self.assertEqual(files, ['loadtest-live.md', 'loadtest-live.json', 'server-console-tail.txt'])

    def test_the_scripts_are_off_by_default(self):
        body = self.script.split('install_loadtest_scripts() {\n', 1)[1].split('\n}', 1)[0]
        self.assertEqual(body.splitlines()[0].strip(), '[ "${UL_LOADTEST:-0}" = 1 ] || return 0')
        for name in ('hunt', 'probe'):
            self.assertIn('cp "$REPO/server/tools/loadtest_%s.lua" "$SERVER/data/scripts/zz_loadtest_%s.lua"' % (name, name), body)
        main = self.script.split('- main\n', 1)[1]
        self.assertLess(main.index('\ninstall_loadtest_scripts\n'), main.index('\nstart_tfs;'))
        for other in ('live-testers.yml', 'login-queue-live.yml', 'campaign-matrix.yml'):
            self.assertNotIn('UL_LOADTEST', L.LQ.read(os.path.join(REPO, '.github', 'workflows', other)))


if __name__ == '__main__':
    unittest.main()
