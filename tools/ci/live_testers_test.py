#!/usr/bin/env python3
"""Tests of the live tester run in CI (server/README.md "Live tester run in CI"): tools/ci/live_switches.py (every config that ships off is named, the
switch on a run copy, the refusal inside a git checkout), tools/ci/live_testers_report.py (error groups, the report from a fake state, the secrets cut),
tools/ci/live_testers.sh run with a fake testers.py, and the rules of .github/workflows/live-testers.yml. Standard library only.

  python3 -I tools/ci/live_testers_test.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import live_switches as LS  # noqa: E402
import live_testers_report as LR  # noqa: E402

KEY = 'ab' * 32
DBPASS = 'dbpass0123456789'
ACCOUNT = 'tstbot0123456789'
# a made-up bot login word the report must scrub (named so the code scanner does not take a test constant for a real one)
BOT_WORD = 'bot-word-of-the-test'


class Switches(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def server(self):
        folder = os.path.join(self.tmp, 'server', LS.CHAOS)
        os.makedirs(folder)
        for name, _ in LS.SWITCHES.values():
            shutil.copy(os.path.join(REPO, 'server', LS.CHAOS, name), folder)
        return os.path.join(self.tmp, 'server')

    def test_repository_is_named_whole(self):
        self.assertEqual(LS.check(REPO), [])

    def test_every_switch_ships_off_in_the_repository(self):
        off = set(LS.configs_off(REPO))
        for key, (name, _) in LS.SWITCHES.items():
            self.assertIn(name, off, '%s: %s is not off in the repository (move it out of SWITCHES)' % (key, name))

    def test_a_new_off_config_must_be_named(self):
        fake = os.path.join(self.tmp, 'repo')
        folder = os.path.join(fake, 'server', LS.CHAOS)
        os.makedirs(folder)
        for name, _ in list(LS.SWITCHES.values()) + list(LS.KEEP_OFF.values()):
            shutil.copy(os.path.join(REPO, 'server', LS.CHAOS, name), folder)
        with open(os.path.join(folder, 'brandnew_config.lua'), 'w') as f:
            f.write('return {\n\tenabled = false,\n\tx = 1,\n}\n')
        with open(os.path.join(folder, 'nested_config.lua'), 'w') as f:
            f.write('return {\n\tpart = {\n\t\tenabled = false,\n\t},\n}\n')
        problems = LS.check(fake)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn('brandnew_config.lua', problems[0])

    def test_apply_on_a_run_copy(self):
        server = self.server()
        res = LS.apply(server, LS.chosen('all'))
        self.assertEqual({s for _, s, _ in res}, {'on'})
        realm = read(os.path.join(server, LS.CHAOS, 'realmwar_config.lua'))
        self.assertIn('\tenabled = true, -- OWNER', realm)
        again = LS.apply(server, ['realmwar', 'trophies'])
        self.assertEqual([s for _, s, _ in again], ['already', 'already'])
        # only the switch line changed
        before = read(os.path.join(REPO, 'server', LS.CHAOS, 'trophies_config.lua'))
        after = read(os.path.join(server, LS.CHAOS, 'trophies_config.lua'))
        self.assertEqual(after, before.replace('\tenabled = false,', '\tenabled = true,', 1))
        self.assertEqual(sum(1 for a, b in zip(before.splitlines(), after.splitlines()) if a != b), 1)

    def test_cli(self):
        server = self.server()
        os.remove(os.path.join(server, LS.CHAOS, 'altar_config.lua'))
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'live_switches.py'), 'apply', server, '--only', 'altar,bargain'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn('MISSING altar altar_config.lua', p.stdout)
        self.assertIn('on bargain bargain_config.lua', p.stdout)
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'live_switches.py'), 'apply', server, '--only', 'bazaar'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('kept-off', p.stderr)

    def test_refuses_the_repository(self):
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'live_switches.py'), 'apply', os.path.join(REPO, 'server')],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('git checkout', p.stderr)
        self.assertEqual(LS.check(REPO), [])   # nothing switched

    def test_chosen(self):
        self.assertEqual(LS.chosen(''), sorted(LS.SWITCHES))
        self.assertEqual(LS.chosen(' realmwar , soulalbum'), ['realmwar', 'soulalbum'])
        with self.assertRaises(ValueError):
            LS.chosen('realmwar,nosuch')


CONSOLE = """[2026-12-10 10:00:00] Server online
Lua Script Error: [Scripts Interface]
data/scripts/chaos/realmwar.lua:callback
data/scripts/chaos/realmwar.lua:120: attempt to index a nil value (local 'zone')
stack traceback:
	[C]: in function '__index'
	data/scripts/chaos/realmwar.lua:120: in function <data/scripts/chaos/realmwar.lua:110>
player 1234 at 31672,32233,7
Lua Script Error: [Scripts Interface]
data/scripts/chaos/realmwar.lua:callback
data/scripts/chaos/realmwar.lua:120: attempt to index a nil value (local 'zone')
stack traceback:
	[C]: in function '__index'
	data/scripts/chaos/realmwar.lua:120: in function <data/scripts/chaos/realmwar.lua:110>
mysql login chaos / %s from 127.0.0.1
guard key %s
[Error - Soulalbum] page 7 has no family
done
""" % (DBPASS, KEY)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def fake_state(root, guided=True):
    state = os.path.join(root, 'state')
    os.makedirs(os.path.join(state, 'runs'))
    with open(os.path.join(state, 'state.json'), 'w') as f:
        json.dump({'bots': [{'account': ACCOUNT, 'password': BOT_WORD, 'name': 'Tester Aka'}]}, f)
    run = {'started': '2026-12-10 10:00:00', 'ended': '2026-12-10 11:00:00', 'logins': 4, 'deaths': 1}
    if guided:
        run['guided'] = {'plan': {'Tester Aka': ['a', 'b', 'c']}, 'notest': [{'area': 'economy', 'key': 'bazaar', 'reason': 'website only'}],
                         'rows': [{'area': 'combat', 'key': 'a', 'bot': 'Tester Aka', 'result': 'ok', 'seconds': 10, 'reason': 'hit', 'tries': 1},
                                  {'area': 'endgame', 'key': 'b', 'bot': 'Tester Aka', 'result': 'fail', 'seconds': 40,
                                   'reason': 'no answer from %s' % ACCOUNT, 'tries': 2},
                                  {'area': 'social', 'key': 'c', 'bot': 'Tester Aka', 'result': 'skip', 'seconds': 0, 'reason': 'closed mode off', 'tries': 0}]}
    else:
        run['checks'] = [{'check': 'pets', 'bot': 'Tester Aka', 'class': 'Mystic', 'status': 'PASS', 'detail': 'ok'},
                         {'check': 'rift', 'bot': 'Tester Aka', 'class': 'Mystic', 'status': 'FAIL', 'detail': 'no key'}]
    with open(os.path.join(state, 'run.json'), 'w') as f:
        json.dump(run, f)
    with open(os.path.join(state, 'runs', 'run-20261210-100000.log'), 'w') as f:
        f.write('10:00:01 Tester Aka (L150 Mystic) LOGIN    account %s password %s\n' % (ACCOUNT, BOT_WORD))
    with open(os.path.join(state, 'runs', 'run-20261210-100000-report.txt'), 'w') as f:
        f.write('== Guided run (O820)\n  key %s\n' % KEY)
    return state


class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.secrets = os.path.join(self.tmp, 'secrets.txt')
        with open(self.secrets, 'w') as f:
            f.write('%s\n%s\n' % (KEY, DBPASS))

    def test_error_groups(self):
        groups = LR.error_groups(CONSOLE)
        self.assertEqual(len(groups), 2, groups)
        self.assertEqual(groups[0]['count'], 2)
        self.assertTrue(any('stack traceback:' in l for l in groups[0]['lines']))
        self.assertTrue(any("in function '__index'" in l for l in groups[0]['lines']))
        self.assertFalse(any('player 1234' in l for l in groups[0]['lines']))
        self.assertIn('[Error - Soulalbum]', groups[1]['lines'][0])
        self.assertEqual(LR.error_groups('all quiet\n'), [])

    def build(self, guided=True, switches=True):
        state = fake_state(self.tmp, guided)
        log = os.path.join(self.tmp, 'tfs.log')
        with open(log, 'w') as f:
            f.write(CONSOLE)
        snap = os.path.join(self.tmp, 'snap')
        os.makedirs(snap)
        with open(os.path.join(snap, 'Tester Aka.json'), 'w') as f:
            json.dump({'name': 'Tester Aka', 'log': ['logged in as %s' % ACCOUNT]}, f)
        sw = os.path.join(self.tmp, 'switches.txt')
        with open(sw, 'w') as f:
            f.write('on realmwar realmwar_config.lua\nalready on trophies trophies_config.lua\n' if switches else '')
        out = os.path.join(self.tmp, 'out')
        rc = LR.build(state, 'guided' if guided else 'checks', self.secrets, out, log, snap, sw, '60')
        return rc, out

    def all_text(self, out):
        text = ''
        for base, _, files in os.walk(out):
            for n in files:
                text += read(os.path.join(base, n))
        return text

    def test_guided_report(self):
        rc, out = self.build()
        self.assertEqual(rc, 0)
        for n in ('live-testers-report.md', 'live-testers-report.json', 'server-errors.txt', 'server-console-tail.txt', 'testers-report.txt',
                  'activity-log.txt', os.path.join('botlive', 'Tester Aka.json')):
            self.assertTrue(os.path.isfile(os.path.join(out, n)), n)
        md = read(os.path.join(out, 'live-testers-report.md'))
        self.assertIn('OK 1, FAIL 1, SKIP 1, no test yet 1', md)
        self.assertLess(md.index('| FAIL | endgame | b |'), md.index('| SKIP | social | c |'))
        self.assertLess(md.index('| SKIP | social | c |'), md.index('| OK | combat | a |'))
        self.assertIn('realmwar, trophies', md)
        self.assertIn('2 different error(s), 3 in all', md)
        data = json.loads(read(os.path.join(out, 'live-testers-report.json')))
        self.assertEqual(data['guided']['totals']['fail'], 1)
        self.assertEqual(data['switched_on'], ['realmwar', 'trophies'])
        self.assertEqual(len(data['server_errors']), 2)
        json.loads(read(os.path.join(out, 'botlive', 'Tester Aka.json')))
        text = self.all_text(out)
        for secret in (KEY, DBPASS, ACCOUNT, BOT_WORD):
            self.assertNotIn(secret, text)
        self.assertNotIn('127.0.0.1', read(os.path.join(out, 'server-errors.txt')) + read(os.path.join(out, 'server-console-tail.txt')))

    def test_checks_report(self):
        rc, out = self.build(guided=False, switches=False)
        self.assertEqual(rc, 0)
        md = read(os.path.join(out, 'live-testers-report.md'))
        self.assertIn('FAIL 1, PASS 1', md)
        self.assertLess(md.index('| FAIL | rift |'), md.index('| PASS | pets |'))
        self.assertIn('none (the shipped switches)', md)

    def test_check_summary_names_bots_once_per_status(self):
        facts = LR.checks_facts([{'bot': name, 'status': status} for name, status in
                                 [('Aad', 'fail'), ('Aad', 'FAIL'), ('Aap', 'skip'), ('Aaq', 'pass')]])
        md = LR.markdown('checks', {'checks': facts}, [], [])
        summary = md.split('| status |')[0]
        self.assertIn('**FAIL bots (1)** Aad', summary)
        self.assertIn('**SKIP bots (1)** Aap', summary)
        self.assertNotIn('Aaq', summary)

    def test_a_long_fail_reason_is_whole(self):
        # run 50925580758: the new spells FAIL lines were cut at 300 characters and hid the later spells of a class
        tail = '; '.join('%d (A1) hit nothing with its id' % i for i in range(300, 340))
        facts = {'checks': LR.checks_facts([{'status': 'fail', 'check': 'new_spells', 'bot': 'Tester Aaa', 'class': 'Mystic', 'detail': tail}])}
        md = LR.markdown('checks', facts, [], [])
        self.assertIn('339 (A1) hit nothing with its id |', md)
        guided = {'totals': {'fail': 1}, 'rows': [{'result': 'fail', 'area': 'a', 'key': 'k', 'bot': 'b', 'reason': tail}], 'notest': [], 'bots': ['b']}
        self.assertIn('339 (A1) hit nothing with its id |', LR.markdown('guided', {'guided': guided}, [], []))
        self.assertEqual(len(LR.cell('x' * 400)), 300, 'the short cells keep their cut')

    def test_worldwalk_report(self):
        # O985: the whole-world walk: the verdict (the server's Lua errors make it FAIL), every target row FAIL first, the split
        state = os.path.join(self.tmp, 'ws')
        os.makedirs(state)
        ww = {'world': 'campaign_world', 'planned': 3, 'not_reached': 0, 'teleports': 1, 'deaths': 0, 'split': {'Tester Aka': ['city:a']},
              'explore': {'findings': {'an NPC did not answer hi': {'n': 1},
                                       'stuck': {'n': 3, 'first': {'pos': [1, 2, 7]}, 'examples': [{'pos': [2, 4, 7]}, {'pos': None}]}
                                      }},
              'rows': [{'key': 'city:a:temple', 'kind': 'temple', 'region': 'city:a', 'name': 'Temple of A', 'at': [1, 2, 7], 'result': 'ok',
                        'reason': '', 'bot': 'Tester Aka', 'secs': 3, 'tries': 1},
                       {'key': 'city:a:npc:Orsa', 'kind': 'npc', 'region': 'city:a', 'name': 'Orsa', 'at': [3, 2, 7], 'result': 'fail',
                        'reason': 'stood at Orsa and it did not answer hi twice', 'bot': 'Tester Aka', 'secs': 9, 'tries': 1},
                       {'key': 'city:a:npc:Guia', 'kind': 'npc', 'region': 'city:a', 'name': 'Guia das Sendas', 'at': [4, 2, 7], 'result': 'skip',
                        'reason': 'off', 'bot': 'Tester Aka', 'secs': 1, 'tries': 1}]}
        with open(os.path.join(state, 'run.json'), 'w') as f:
            json.dump({'started': 'now', 'worldwalk': ww}, f)
        out = os.path.join(self.tmp, 'wout')
        self.assertEqual(LR.build(state, 'worldwalk', self.secrets, out), 0)
        md = read(os.path.join(out, 'live-testers-report.md'))
        self.assertIn('**FAIL**: 1 target(s) failed', md)
        self.assertLess(md.index('| FAIL | city:a | npc | Orsa |'), md.index('| SKIP | city:a | npc | Guia das Sendas |'))
        self.assertLess(md.index('| SKIP |'), md.index('| OK | city:a | temple |'))
        self.assertIn('an NPC did not answer hi 1', md)
        self.assertIn('stuck at 1,2,7 / 2,4,7', md)
        self.assertIn('Tester Aka: city:a', md)
        data = json.loads(read(os.path.join(out, 'live-testers-report.json')))
        self.assertEqual((data['worldwalk']['verdict'], data['worldwalk']['totals']['fail']), ('FAIL', 1))
        ww.update(deaths=162, step_refused=25)
        movement = LR.worldwalk_facts(ww)
        self.assertEqual(movement['blocked_spots'], ['1:2:7', '2:4:7'])
        text = LR.markdown('worldwalk', {'worldwalk': movement, 'infrastructure': 'ok'}, [], [])
        for line in ('Infrastructure: ok', 'Coverage: 1/3', '162 deaths', '25 step refused', '2 observed blockage'):
            self.assertIn(line, text)
        ww['again_counts'] = {'ok': 90, 'fail': 2, 'skip': 1}
        ww['changed'] = {'ladder': {'first': 'ok', 'result': 'fail', 'round': 3, 'reason': 'stuck'}}
        facts = LR.worldwalk_facts(ww)
        self.assertEqual(facts['changed'], ww['changed'])
        self.assertIn('ladder changed from ok to fail in round 3', LR.markdown('worldwalk', {'worldwalk': facts}, [], []))
        ww['recheck'] = {'city:a:npc:Guia': {'result': None, 'walks': 0}}
        self.assertIn('0 confirmed, 0 failed, 1 not confirmed', LR.markdown('worldwalk', {'worldwalk': LR.worldwalk_facts(ww)}, [], []))
        ww['rows'][1]['result'] = 'ok'
        with open(os.path.join(state, 'run.json'), 'w') as f:
            json.dump({'worldwalk': ww}, f)
        LR.build(state, 'worldwalk', self.secrets, out)
        self.assertIn('**PASS**', read(os.path.join(out, 'live-testers-report.md')))
        log = os.path.join(self.tmp, 'tfs2.log')
        with open(log, 'w') as f:
            f.write(CONSOLE)
        LR.build(state, 'worldwalk', self.secrets, out, log)
        self.assertIn('Lua error group(s) in the server console', read(os.path.join(out, 'live-testers-report.md')))

    def test_story_gold_and_deaths(self):
        # matrix 51116573334: the test gold and what each bot wore, held and faced when it died, in the job report and in the merged one
        gold = {'setup': 61725, 'helper': 19990, 'kit': 10, 'total': 81725}
        death = {'bot': 'Tester Aka', 'level': 37, 'target': 'act:b:kill', 'pos': [1, 2, 7], 'health': 5, 'maxHealth': 400, 'mana': 0,
                 'maxMana': 900, 'worn': [{'slot': 'armor', 'id': 3, 'name': 'Robe'}], 'potions': [{'id': 1, 'name': 'mana potion', 'n': 4}],
                 'near': 4, 'onMe': 3, 'foes': 6, 'by': [['Ghoul', 3, 210]], 'source': 'server'}
        bot = {'class': 'Ranger', 'acts': [1, 1], 'planned': 2, 'ok': 1, 'fail': 1, 'deaths': 1, 'retries': 0, 'stuck': 0, 'outcome': 'failed', 'level': 37,
               'done': False, 'last': {'key': 'act:b:kill', 'result': 'fail', 'reason': 'died in combat'}, 'test_gold': gold,
               'weapon': {'result': 'none', 'looks': 2, 'line': 'level 114: none better found (3 weapon(s) seen, 0 for the class)'}}
        state, job, out = (os.path.join(self.tmp, n) for n in ('s-gold', 'act-1', 'matrix-gold'))
        os.makedirs(state)
        with open(os.path.join(state, 'run.json'), 'w') as f:
            json.dump({'logins': 1, 'worldwalk': {'world': 'w', 'planned': 2, 'not_reached': 0, 'teleports': 0, 'deaths': 1, 'split': {},
                                                  'rows': [], 'story': {'Tester Aka': bot}, 'death_log': [death]}}, f)
        self.assertEqual(LR.build(state, 'worldwalk', self.secrets, job, None), 0)
        # the merge runs in a process of its own, where nothing imported the server tools yet
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'live_testers_report.py'), 'merge', '--out', out, job],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        for path, who in ((os.path.join(job, 'live-testers-report.md'), 'Tester Aka'),
                          (os.path.join(out, 'campaign-matrix-report.md'), 'act-1 Tester Aka')):
            text = read(path)
            self.assertIn('| %s | 81725 (61725 setup, 19990 helper, 10 kit) |' % who, text)
            self.assertIn('1 **found none for the class**; 0 never looked.', text)
            self.assertIn('| %s | none | 2 | level 114: none better found (3 weapon(s) seen, 0 for the class) |' % who, text)
            self.assertIn('| %s | 37 | act:b:kill | at 1,2,7; health 5/400, mana 0/900; wore armor Robe; potions 4 mana potion; 4 monsters near, '
                          '3 on it, 6 in view; hit by Ghoul 3x 210 (server) |' % who, text)
        text = read(os.path.join(out, 'campaign-matrix-report.md'))
        self.assertIn('## Campaign matrix (Ranger story by act)', text)
        self.assertIn('| act-1 | Tester Aka | Ranger | 1-1 | 1/2 |', text)
        m = json.loads(read(os.path.join(out, 'campaign-matrix-report.json')))
        self.assertEqual((m['death_log'][0]['job'], m['bots'][0]['test_gold']['total']), ('act-1', 81725))

    def test_own_gold_is_no_test_gold(self):
        # QA of #1073: what the prologue and the kit give a player is not told as gold given for the test
        story = lambda gold: [('Tester Aka', {'test_gold': gold})]
        own = '\n'.join(LR.story_extra(story({'start': {'prologue': 4800, 'kit': 500}, 'setup': 0, 'helper': 0, 'kit': 0, 'total': 0}), []))
        self.assertIn("| Tester Aka | player's starting gold: 4,800 of the prologue + 500 of the kit; test gold: 0 |", own)
        self.assertNotIn('not earned', own)
        old = '\n'.join(LR.story_extra(story({'setup': 61725, 'helper': 19990, 'kit': 10, 'total': 81725}), []))
        self.assertIn('Test gold: given to the bot, not earned in the campaign.', old)
        self.assertNotIn('starting gold', old)

    def test_story_matrix_merge(self):
        # Item 16: per-bot story numbers in the job report, then the matrix's aggregate: errors once across jobs, completion by act and bot
        def job(name, act, story, log=None, **more):
            state = os.path.join(self.tmp, 's-' + name)
            os.makedirs(state)
            ww = {'world': 'w', 'planned': 4, 'not_reached': 0, 'teleports': 0, 'deaths': 1, 'split': {}, 'rows': [], 'story': story, **more}
            with open(os.path.join(state, 'run.json'), 'w') as f:
                json.dump({'logins': 2, 'worldwalk': ww}, f)
            out = os.path.join(self.tmp, name)
            self.assertEqual(LR.build(state, 'worldwalk', self.secrets, out, log), 0)
            return out
        log = os.path.join(self.tmp, 'tfs3.log')
        with open(log, 'w') as f:
            f.write(CONSOLE)
        done = {'acts': [2, 2], 'planned': 2, 'ok': 2, 'fail': 0, 'deaths': 0, 'retries': 1, 'stuck': 0, 'outcome': 'done', 'level': 90,
                'done': True, 'last': {'key': 'act:b:boss', 'result': 'ok', 'reason': ''}}
        stuck = dict(done, ok=1, fail=1, stuck=1, deaths=1, deaths_session=3, room_fails=7, potions={'used': [12, 40], 'open': True},
                     potions_sent=[15, 44], flask_sent=[7, 9], outcome='stuck', done=False,
                     last={'key': 'act:b:kill:z', 'result': 'fail', 'reason': 'stuck: no progress in 15 min at 1,2,7'})
        a2 = job('act-2', 2, {'Tester Aka': done, 'Tester Bel': stuck}, log)
        a3 = job('act-3', 3, {'Tester Cor': dict(done, acts=[3, 3], deaths_session=None)}, log, deaths_session=4)
        self.assertIn('**1 deaths** in the walk (4 in all sessions).', read(os.path.join(a3, 'live-testers-report.md')))
        md = read(os.path.join(a2, 'live-testers-report.md'))
        self.assertIn('Story walkers: 1 of 2 through every target.', md)
        self.assertIn('| Tester Bel | 2-2 | 1/2 | 1 |', md)
        out = os.path.join(self.tmp, 'matrix')
        missing = os.path.join(self.tmp, 'act-4')
        os.makedirs(missing)
        self.assertEqual(LR.main(['merge', '--out', out, a2, a3, missing]), 0)
        m = json.loads(read(os.path.join(out, 'campaign-matrix-report.json')))
        self.assertEqual(m['totals'], {'bots': 3, 'done': 2, 'deaths': 1, 'deaths_session': 3, 'stuck': 1, 'jobs': 3})
        self.assertIn('| 3 | 7 | at least 12 health, 40 mana; 15 / 44 sent; Everfull 7 / 9 sent |', md)   # run 50965396987: the session's deaths, the bag refusals, the net potions
        by = {a['act']: a for a in m['acts']}
        self.assertEqual((by[2]['bots'], by[2]['done'], by[2]['rate'], by[3]['rate']), (2, 1, 0.5, 1.0))
        self.assertEqual(by['act-4']['missing'], 'no report')
        single = json.loads(read(os.path.join(a2, 'live-testers-report.json')))['server_errors']
        self.assertEqual(len(m['errors']), len(single))
        self.assertEqual([e['count'] for e in m['errors']], [2 * e['count'] for e in single])
        self.assertEqual(m['errors'][0]['jobs'], ['act-2', 'act-3'])
        text = read(os.path.join(out, 'campaign-matrix-report.md'))
        self.assertIn('| Act II | 2 | 1 | 50 % |', text)
        self.assertIn('1 deaths in the story (3 in the whole session)', text)
        self.assertIn('**1 deaths** in the walk.', md)   # the job's run.json has no deaths_session: no session count invented
        self.assertIn('stuck: no progress in 15 min', text)
        self.assertIn('in all jobs', read(os.path.join(out, 'server-errors.txt')))
        self.assertEqual(LR.main(['merge', '--out', out]), 2)
        # run 50917783128: the matrix may not close green with no bot through its act or a set-up error
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', a2, a3]), 0)
        self.assertIn('| Act II | 2 | 1 | 50 % |', buf.getvalue())   # run 51402979877: the act and bot tables are in the job log too
        self.assertIn('| act-2 | Tester Bel |', buf.getvalue())
        zero = job('act-6', 6, {'Tester Dun': dict(stuck, acts=[6, 6])})
        start = job('act-1', 1, {'Tester Eva': dict(stuck, acts=[1, 1], last={'key': 'act:a:talk', 'result': 'fail',
                                                                              'reason': 'unexpected start at [1, 2, 7]'})})
        with contextlib.redirect_stdout(buf):
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', zero]), 3)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', a3, start]), 3)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', missing]), 3)
            # review of #826: a short smoke run (--gate-setup) fails only on a set-up error, not on 0 bots through
            self.assertEqual(LR.main(['merge', '--out', out, '--gate-setup', zero]), 0)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate-setup', a3, start]), 3)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate-setup', missing]), 3)
            # run 50965396987: the prologue through and Act VI at 0 % failed nothing; every planned act needs one bot through
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', a2, zero]), 3)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', a2, a3, missing]), 3)
            self.assertEqual(LR.main(['merge', '--out', out, '--gate-setup', a2, zero]), 0)
        self.assertIn('Act VI: 0 of 1 bots through their act', buf.getvalue())
        self.assertIn('act-4: 0 of 0 bots through their act (no report)', buf.getvalue())
        self.assertIn('0 of 1 bots through their act', buf.getvalue())
        self.assertIn('unexpected start', buf.getvalue())
        self.assertIn('no story walker', buf.getvalue())
        # review of #820: valid JSON that is not a report object is "no report", not a crash
        odd = os.path.join(self.tmp, 'act-5')
        os.makedirs(odd)
        with open(os.path.join(odd, 'live-testers-report.json'), 'w') as f:
            f.write('[]')
        self.assertEqual(LR.main(['merge', '--out', out, a2, odd]), 0)
        m = json.loads(read(os.path.join(out, 'campaign-matrix-report.json')))
        self.assertEqual({a['act']: a for a in m['acts']}['act-5']['missing'], 'no report')
        with open(os.path.join(odd, 'run.json'), 'w') as f:
            f.write('"half"')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(LR.main(['progress', '--state', odd]), 0)
        self.assertIn('no story walker has started yet', buf.getvalue())
        self.assertEqual(LR.progress_lines({}), ['no story walker has started yet'])
        self.assertEqual(LR.progress_lines({'worldwalk': {'story_progress': {'Tester Aka': {
            'ok': 3, 'planned': 40, 'current': 'act:p:kill:z2', 'level': 14, 'at': [1, 2, 7], 'since': 61}}}}),
            ['Tester Aka: 3/40 targets ok, on act:p:kill:z2, level 14 at 1,2,7, 61 s since progress'])

    def test_flees_and_experience(self):
        # O1190: a story through only after a flee, and the experience it played under, are named in the job report and in the merged one
        xp = {'events': {'Blood Moon': 1.5}, 'stage': [180, 90], 'from': 80, 'to': 140, 'secs': 7200, 'kills': 900, 'mult': 1.6, 'per_kill': 50,
              'kills_hour': 450, 'levels_hour': 30.0, 'gates': [['act:b:reach', 110, 140, 31.4]]}
        clean = {'acts': [2, 2], 'planned': 2, 'ok': 2, 'fail': 0, 'deaths': 0, 'retries': 0, 'stuck': 0, 'outcome': 'done', 'level': 140,
                 'done': True, 'last': {'key': 'act:b:boss', 'result': 'ok', 'reason': ''}, 'flees': 0, 'flee_retries': 0,
                 'death_retries': 0, 'attempts': 2, 'xp': xp}
        fled = dict(clean, flees=2, flee_retries=2, attempts=4, xp=dict(xp, levels_hour=20.0))
        state, job, out = (os.path.join(self.tmp, n) for n in ('s-flee', 'act-2', 'matrix-flee'))
        os.makedirs(state)
        with open(os.path.join(state, 'run.json'), 'w') as f:
            json.dump({'logins': 1, 'worldwalk': {'world': 'w', 'planned': 4, 'deaths': 0, 'split': {}, 'rows': [],
                                                  'story': {'Tester Aka': clean, 'Tester Bel': fled}}}, f)
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'live_testers_report.py'), 'build', '--state', state, '--mode', 'worldwalk',
                            '--secrets-file', self.secrets, '--out', job, '--xp-rate', '3'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        md = read(os.path.join(job, 'live-testers-report.md'))
        self.assertIn('Experience rate of this test server: x3 (**faster than the game**).', md)
        self.assertIn('Story walkers: 2 of 2 through every target, 1 of them only after a flee.', md)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(LR.main(['merge', '--out', out, '--gate', job]), 0)
        text = read(os.path.join(out, 'campaign-matrix-report.md'))
        self.assertIn('1 of those through came through only after a last-resort flee. Experience: x3 in Act II, x1 elsewhere.', text)
        self.assertIn('| Act II | 2 | 2 | 100 % | 1 | 2 | x3 | 30.0 |', text)
        for t in (md, text):
            self.assertIn('THROUGH ONLY AFTER A FLEE: 2 last-resort flee(s), 2 walk(s) back after one, 0 after a death; 4 attempt(s) at 2 target(s)', t)
            self.assertIn('bonuses of the day: Blood Moon x1.5; engine rate x180 to x90; level 80 to 140, 30.0 levels an hour', t)
            self.assertIn('| reach 110 to 140: 31.4 |', t)

    def test_no_run(self):
        state = os.path.join(self.tmp, 'empty')
        os.makedirs(state)
        out = os.path.join(self.tmp, 'out')
        self.assertEqual(LR.build(state, 'guided', self.secrets, out), 1)
        self.assertIn('No guided section', read(os.path.join(out, 'live-testers-report.md')))


FAKE_TESTERS = r'''
import json, os, sys, time
args = sys.argv[1:]
def opt(k):
    return args[args.index(k) + 1] if k in args else ''
if os.environ.get('FAKE_RC'):
    print('refused: no key file')
    sys.exit(int(os.environ['FAKE_RC']))
state, live = opt('--state'), opt('--live-dir')
assert '--closed' in args and opt('--count') == '2' and opt('--minutes') == '5', args
# the login server of the run, never the default 7171 (2026-12-10: every login refused)
assert opt('--host') == '127.0.0.1' and opt('--port') == '17171', args
mode = 'guided' if '--guided' in args else 'worldwalk' if '--worldwalk' in args else 'checks'
assert opt('--only') == os.environ.get('WANT_ONLY', ''), args
assert opt('--boss') == os.environ.get('WANT_BOSS', ''), args
assert ('--need-unique' in args) == (os.environ.get('WANT_UNIQUE') == '1'), args
assert ('--need-kit' in args) == (os.environ.get('WANT_KIT') == '1'), args
assert ('--own-gold' in args) == (os.environ.get('LT_OWN_GOLD') == '1'), args
assert ('--own-loot' in args) == (os.environ.get('LT_OWN_GOLD') == os.environ.get('LT_OWN_LOOT') == '1'), args
assert opt('--own-flee') == (os.environ.get('LT_OWN_FLEE', '') if os.environ.get('LT_OWN_GOLD') == '1' else ''), args
assert opt('--own-boss') == (os.environ.get('LT_OWN_BOSS', '') if os.environ.get('LT_OWN_GOLD') == '1' else ''), args
assert opt('--real-cap') == os.environ.get('LT_REAL_CAP', ''), args
if os.environ.get('FAKE_LOGIN'):
    print('guard key and other console text')
    print(os.environ['FAKE_LOGIN'], flush=True)
    if os.environ.get('FAKE_GATE'):   # the walk goes on until the test saw the line in the job log
        for _ in range(600):
            if os.path.exists(os.environ['FAKE_GATE']):
                break
            time.sleep(0.1)
        else:
            sys.exit(9)
os.makedirs(os.path.join(state, 'runs'), exist_ok=True)
os.makedirs(live, exist_ok=True)
json.dump({'name': 'Tester Aka', 'goal': 'guided'}, open(os.path.join(live, 'Tester Aka.json'), 'w'))
run = {'started': 'now', 'logins': 2}
if mode == 'guided':
    run['guided'] = {'plan': {'Tester Aka': ['a']}, 'notest': [], 'rows': [{'area': 'combat', 'key': 'a', 'bot': 'Tester Aka', 'result': 'fail', 'reason': 'x'}]}
elif mode == 'worldwalk':
    run['worldwalk'] = {'world': 'w', 'planned': 1, 'split': {'Tester Aka': ['act:a']}, 'rows': [{'key': 'act:a:zone:z', 'kind': 'zone',
                        'region': 'act:a', 'name': 'Z', 'at': [1, 1, 7], 'result': 'fail', 'reason': 'not reached', 'bot': 'Tester Aka'}]}
else:
    run['checks'] = [{'check': 'pets', 'bot': 'Tester Aka', 'class': 'Mystic', 'status': 'FAIL', 'detail': 'y'}]
json.dump(run, open(os.path.join(state, 'run.json'), 'w'))
open(os.path.join(state, 'runs', 'run-1.log'), 'w').write('db %s\n' % os.environ.get('CHAOS_DB_PASS'))
print('run over')
if 'FAIL' in os.environ.get('FAKE_LOGIN', ''):
    sys.exit(7)
'''


def bash_runs():
    """bash that starts: Windows may have only the WSL stub on PATH"""
    runs = testskip.which('bash') and subprocess.run(['bash', '-c', 'true'], capture_output=True).returncode == 0
    return testskip.have(runs, 'bash', 'the steps of the workflows')


class Script(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        if not testskip.which('timeout'):
            self.skipTest('testskip.which found no timeout command')
        self.fake = os.path.join(self.tmp, 'fake_testers.py')
        with open(self.fake, 'w') as f:
            f.write(FAKE_TESTERS)
        server = os.path.join(self.tmp, 'server')
        os.makedirs(os.path.join(server, 'data'))
        state = os.path.join(self.tmp, 'state')
        os.makedirs(state)
        with open(os.path.join(state, 'state.json'), 'w') as f:
            json.dump({'bots': []}, f)
        key = os.path.join(self.tmp, 'key')
        with open(key, 'w') as f:
            f.write(KEY + '\n')
        with open(os.path.join(self.tmp, 'tfs.log'), 'w') as f:
            f.write('Lua Script Error: x\ndata/scripts/chaos/a.lua:1: attempt to call a nil value\n')
        self.env = os.path.join(self.tmp, 'testers.env')
        with open(self.env, 'w') as f:
            for k, v in (('TESTERS_COUNT', '2'), ('TESTERS_STATE', state), ('TESTERS_KEY_FILE', key), ('TESTERS_SERVER_DIR', server),
                         ('TESTERS_TFS_LOG', os.path.join(self.tmp, 'tfs.log')), ('TESTERS_SWITCHES', os.path.join(self.tmp, 'none.txt')),
                         ('TESTERS_HOST', '127.0.0.1'), ('TESTERS_PORT', '17171'), ('CHAOS_DB_PASS', DBPASS)):
                f.write("export %s='%s'\n" % (k, v))

    def run_script(self, **env):
        e = dict(os.environ, LT_TESTERS=self.fake, LT_MINUTES='5')
        e.pop('GITHUB_STEP_SUMMARY', None)
        e.update(env)
        out = os.path.join(self.tmp, 'out')
        p = subprocess.run(['bash', os.path.join(HERE, 'live_testers.sh'), self.env, out], capture_output=True, text=True, env=e, timeout=300)
        return p, out

    def test_guided_run(self):
        p, out = self.run_script(LT_ONLY='combat,economy', WANT_ONLY='combat,economy')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        md = read(os.path.join(out, 'live-testers-report.md'))
        self.assertIn('FAIL 1', md)
        self.assertIn('1 different error(s)', md)
        self.assertNotIn(DBPASS, read(os.path.join(out, 'activity-log.txt')))
        self.assertTrue(os.path.isfile(os.path.join(out, 'testers-console.txt')))

    def test_checks_run(self):
        p, out = self.run_script(LT_MODE='checks')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('| FAIL | pets |', read(os.path.join(out, 'live-testers-report.md')))
        self.assertIn('| FAIL | pets |', p.stdout, 'the check rows are in the job log')

    def test_worldwalk_run(self):
        p, out = self.run_script(LT_MODE='worldwalk', LT_ONLY='act:a,city', WANT_ONLY='act:a,city')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        md = read(os.path.join(out, 'live-testers-report.md'))
        self.assertIn('| FAIL | act:a | zone | Z |', md)
        self.assertIn('## Live tester run (worldwalk)', md)

    def test_login_line_in_real_time(self):
        """O1303: the line is in the job log while the bots still walk, and nothing else of the console is"""
        gate, out = os.path.join(self.tmp, 'gate'), os.path.join(self.tmp, 'out')
        line = 'bot login: Tester Aka, Warrior, level 15, hand: Hatchet (item 8601), expected unique: yes'
        env = dict(os.environ, LT_TESTERS=self.fake, LT_MINUTES='5', LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='1',
                   WANT_UNIQUE='1', FAKE_LOGIN=line, FAKE_GATE=gate)
        env.pop('GITHUB_STEP_SUMMARY', None)
        p = subprocess.Popen(['bash', os.path.join(HERE, 'live_testers.sh'), self.env, out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        before = []
        for row in p.stdout:
            before.append(row.rstrip('\n'))
            if row.startswith('bot login'):
                break
        self.assertEqual(before[-1], line)
        self.assertFalse([r for r in before if 'console text' in r], 'only the login line')
        open(gate, 'w').close()   # the fake bots end only now (exit 9 without it)
        rest = p.communicate(timeout=120)[0]
        self.assertEqual(p.returncode, 0, rest)

    def test_no_unique_stops_the_job(self):
        line = 'bot login FAIL: Tester Aka, Warrior, level 15, hand: jagged sword (item 8602), expected unique: NO, it should be Hatchet (item 8601)'
        p, out = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='1', WANT_UNIQUE='1', FAKE_LOGIN=line)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn('::error::Act I: a bot does not hold its first unique, so the run stopped early. ' + line, p.stdout)
        self.assertTrue(os.path.isfile(os.path.join(out, 'live-testers-report.md')), 'the report is still written')
        line = 'bot unique FAIL: Tester Aka, Warrior, NO first unique after 150 of 150 kills: no list'   # O1308
        p, _ = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='1', WANT_UNIQUE='1', LT_OWN_GOLD='1', FAKE_LOGIN=line)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn('so the run stopped early. ' + line, p.stdout)

    def test_own_gold(self):
        """O1308: off by default, Act I only, and the same switch for the set-up, the helper and the bots"""
        p, _ = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='1', WANT_UNIQUE='1', LT_OWN_GOLD='1')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        wf = read(os.path.join(REPO, '.github', 'workflows', 'campaign-matrix.yml'))
        for gold, loot in (('1', '1'), ('', '1')):   # the loot filter of its own option, never without the gold's
            p, _ = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='1', WANT_UNIQUE='1', LT_OWN_GOLD=gold, LT_OWN_LOOT=loot, LT_OWN_FLEE='note', LT_OWN_BOSS='150')
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn('LT_OWN_BOSS', wf)   # O1326: not measured yet, so the official run does not send it
        # O1311: the official run says note itself: GitHub's `a && b || c` gives '' without own_gold, and an empty input is note too, never the scripts' act
        self.assertIn("LT_OWN_FLEE: ${{ matrix.act == 1 && inputs.own_gold && (inputs.own_flee || 'note') || '' }}", wf)
        self.assertIn('options: ["note", "act"]\n        default: "note"', wf.split('      own_flee:', 1)[1].split('\n\n', 1)[0])
        self.assertIn('type: boolean\n        default: false', wf.split('      own_loot:', 1)[1].split('\n\n', 1)[0])
        self.assertIn("LT_OWN_LOOT: ${{ matrix.act == 1 && inputs.own_gold && inputs.own_loot && '1' || '' }}", wf)
        self.assertIn('type: boolean\n        default: false', wf.split('      own_gold:', 1)[1].split('\n\n', 1)[0])
        self.assertIn("LT_OWN_GOLD: ${{ matrix.act == 1 && inputs.own_gold && '1' || '' }}", wf)
        self.assertLessEqual(wf.split('permissions:', 1)[0].count('description:'), 25, 'a workflow_dispatch has at most 25 inputs')
        self.assertIn('if [ "${LT_OWN_GOLD:-}" = 1 ]; then placement+=(--own-gold); fi', read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh')))

    def test_staged(self):
        """O1343: a staged scenario goes to the set-up and the bots alike, no workflow knows it, and the report says it is no Act I"""
        sh = {n: read(os.path.join(REPO, 'tools', 'ci', n)) for n in ('unity_live_check.sh', 'live_testers.sh')}
        self.assertIn('if [ -n "${LT_STAGED:-}" ]; then placement+=(--staged "$LT_STAGED"); fi', sh['unity_live_check.sh'])
        self.assertIn('if [ -n "${LT_STAGED:-}" ]; then args+=(--staged "$LT_STAGED"); fi', sh['live_testers.sh'])
        flows = os.path.join(REPO, '.github', 'workflows')
        for name in os.listdir(flows):
            self.assertNotRegex(read(os.path.join(flows, name)), 'LT_STAGED|--staged ', name)
        given = {'level': 76, 'gold': 43, 'health': 96, 'mana': 20, 'worn': ['wand']}
        text = '\n'.join(LR.story_extra([('Tester Aa', {'staged': {'name': 'poor', 'given': given, 'tree': [], 'floor': None, 'boss': 'fail', 'reason': 'died', 'fights': []}})], []))
        self.assertIn('**CENÁRIO MONTADO, não vale como Ato I**', text)
        self.assertIn('did NOT reach the floor of the boss', text)
        # the merge refuses it with either gate, alone or beside a real run, and whatever its report says of the act
        walker = {'acts': [1], 'planned': 1, 'ok': 1, 'fail': 0, 'deaths': 0, 'outcome': 'done', 'done': True, 'class': 'Mystic'}
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as said:
            dirs = {}
            for name, extra in (('real', {}), ('staged', {'staged': {'name': 'poor', 'given': given, 'tree': [], 'floor': None, 'boss': 'ok', 'fights': []}})):
                dirs[name] = os.path.join(d, name)
                os.makedirs(dirs[name])
                with open(os.path.join(dirs[name], 'live-testers-report.json'), 'w', encoding='utf-8') as f:
                    json.dump({'worldwalk': {'story': {'Tester Aa': dict(walker, **extra)}}}, f)
            dirs['bare'] = os.path.join(d, 'bare')   # its bot never began: only the run says it was staged
            os.makedirs(dirs['bare'])
            with open(os.path.join(dirs['bare'], 'live-testers-report.json'), 'w', encoding='utf-8') as f:
                json.dump({'worldwalk': LR.worldwalk_facts({'staged': 'poor', 'done': {}, 'rows': [], 'planned': 1})}, f)
            out = os.path.join(d, 'out')
            for gate in ([], ['--gate'], ['--gate-setup']):
                self.assertEqual([LR.main(['merge', '--out', out] + gate + [dirs[n] for n in names]) for names in (['real'], ['staged'], ['real', 'staged'], ['real', 'bare'])], [0, 3, 3, 3], gate)
            self.assertIn('CENÁRIO MONTADO, não vale como Ato I: staged', said.getvalue())
            LR.main(['merge', '--out', out, dirs['real'], dirs['staged']])
            self.assertIn('CENÁRIO MONTADO, não vale como Ato I: staged', read(os.path.join(out, 'campaign-matrix-report.md')))
            with open(os.path.join(out, 'campaign-matrix-report.json'), encoding='utf-8') as f:
                self.assertEqual(json.load(f)['totals']['done'], 1, 'only the real one is through')

    def test_gear_at_the_end(self):
        """O1344: the official report names the gear of a bot on its own gold"""
        gold = {'setup': 4800, 'helper': 0, 'kit': 500, 'total': 5300, 'start': True}
        text = '\n'.join(LR.story_extra([('Tester Aa', {'test_gold': gold, 'own_gold': {'worn': {'worn': ['robe', 'wand'], 'start': True}}})], []))
        self.assertIn('| Tester Aa | robe, wand (roupa inicial; mais fraco que um jogador comum) |', text)
        # a staged run has no test gold: its gear is told by its own books all the same, in the report and in the merge
        for name in ('poor', 'stocked', 'geared'):
            v = {'test_gold': None, 'staged': {'name': name, 'given': None, 'fights': []}, 'own_gold': {'worn': {'worn': ['fur armor', 'last piece'], 'start': False}}, 'acts': [1]}
            for text in ('\n'.join(LR.story_extra([('Tester Aa', v)], [])), LR.merge_markdown(LR.merge_facts([('act-1', {'worldwalk': {'story': {'Tester Aa': v}}})]))):
                self.assertRegex(text, r'Gear at the end\.\n\n\| bot \| worn \|\n\|---\|---\|\n\| (act-1 )?Tester Aa \| fur armor, last piece \|', name)
        for own in (None, {}):
            self.assertNotIn('Gear at the end', '\n'.join(LR.story_extra([('Tester Aa', {'test_gold': dict(gold, start=False), 'own_gold': own})], [])), 'a run on test gold')

    def test_real_cap(self):
        """O1340: off by default, Acts II to VI only, the same number for the set-up and the bots, and the report says which it was"""
        for cap in ('30', '0', ''):
            p, _ = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='4', WANT_KIT='1', LT_REAL_CAP=cap)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        wf = read(os.path.join(REPO, '.github', 'workflows', 'campaign-matrix.yml'))
        self.assertIn('required: false\n        default: ""', wf.split('      real_cap:', 1)[1].split('\n\n', 1)[0])
        self.assertIn('CM_OWN_GOLD: ${{ inputs.own_gold }}', wf)
        self.assertIn("LT_REAL_CAP: ${{ matrix.act >= 2 && inputs.real_cap || '' }}", wf)
        self.assertIn('if [ -n "${LT_REAL_CAP:-}" ]; then placement+=(--real-cap "$LT_REAL_CAP"); fi', read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh')))
        gold = {'setup': 61725, 'helper': 0, 'kit': 0, 'total': 61725}
        on = {'free': 30, 'fit': [50, 180], 'cap': {'now': [70000, 242000], 'least': 900, 'full': 12.0, 'cuts': 0, 'refused': 0, 'marks': []}, 'loot_left': 2}
        text = '\n'.join(LR.story_extra([('Tester Aka', {'test_gold': gold, 'real_cap': on})], []))
        self.assertIn('Capacity: option real_cap ON.', text)
        self.assertIn("a player's capacity, 30% kept free at a refill; the gold is TEST gold. Last refill's goal: 50 health, 180 mana; refills the weight did not allow: 0. Capacity: at the end 700 of 2420 oz free; least free 9 oz", text)
        text = '\n'.join(LR.story_extra([('Tester Aka', {'test_gold': gold, 'test_potions': {'kit': [100, 100], 'refill': True}})], []))
        self.assertIn('| Tester Aka | starter kit: 100 health + 100 mana, TEST potions, given once; the helper also tops them up for nothing', text)
        text = '\n'.join(LR.story_extra([('Tester Aka', {'test_gold': gold, 'real_cap': None})], []))
        self.assertIn('Capacity: option real_cap off.', text)
        self.assertNotIn("a player's capacity", text)

    def test_a_missing_piece_of_the_set_stops_the_job(self):
        line = 'bot login FAIL: Tester Aka, Mystic, level 240, hand: venom rod (item 26757), set of act 4: nothing worn, complete: NO, missing boots terra boots'
        p, _ = self.run_script(LT_MODE='worldwalk', LT_ONLY='story', WANT_ONLY='story', LT_STORY_ACT='4', WANT_KIT='1', FAKE_LOGIN=line)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn('::error::Act 4: a bot does not wear the whole set of its act, so the run stopped early. ' + line, p.stdout)

    def test_only_act_one_asks_for_the_unique(self):
        for env in ({'LT_STORY_ACT': '2', 'WANT_KIT': '1'}, {'LT_STORY_ACT': '6', 'WANT_KIT': '1'}, {'LT_STORY_ACT': '4', 'LT_ONLY': 'act:a', 'WANT_ONLY': 'act:a'}, {'LT_STORY_ACT': '0'}, {'LT_STORY_ACT': '1', 'LT_ONLY': 'act:a', 'WANT_ONLY': 'act:a'}):
            p, _ = self.run_script(**dict({'LT_MODE': 'worldwalk', 'LT_ONLY': 'story', 'WANT_ONLY': 'story'}, **env))
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)   # the fake refuses an unasked --need-unique

    def test_a_boss_by_name(self):
        p, out = self.run_script(LT_MODE='checks', LT_ONLY='boss_copy_walk', WANT_ONLY='boss_copy_walk', LT_BOSS='caelith', WANT_BOSS='caelith')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('boss caelith', p.stdout)
        p, _ = self.run_script(LT_BOSS="Guardião do Poço")
        self.assertEqual(p.returncode, 2, 'ASCII only: the helper takes a part of the name, so a name with accents is refused')

    def test_bots_could_not_run(self):
        p, _ = self.run_script(FAKE_RC='3')
        self.assertEqual(p.returncode, 1)
        self.assertIn('exit 3', p.stdout)

    def test_refusals(self):
        for env in ({'LT_MODE': 'free'}, {'LT_MINUTES': '2'}, {'LT_ONLY': 'a;rm -rf /'}, {'LT_BOSS': 'a;b'}, {'LT_BOSS': 'x' * 41}):
            p, _ = self.run_script(**env)
            self.assertEqual(p.returncode, 2, env)


class Workflow(unittest.TestCase):
    def test_manual_and_secret_free(self):
        text = read(os.path.join(REPO, '.github', 'workflows', 'live-testers.yml'))
        on = text.split('\non:', 1)[1].split('\npermissions:', 1)[0]
        self.assertIn('workflow_dispatch:', on)
        for trigger in ('push:', 'pull_request', 'schedule:', 'workflow_run'):
            self.assertNotIn(trigger, on)
        self.assertNotIn('secrets.', text)
        self.assertIn('unity_live_check.sh --serve-only', text)
        self.assertIn('live_testers.sh', text)
        self.assertIn('unity_live_check.sh --stop', text)
        self.assertIn('::add-mask::$key', text)
        for word in ('state.json', 'key.pem'):
            upload = text.split('Upload the report', 1)[1]
            self.assertNotIn('/' + word, upload)

    def test_server_script_wiring(self):
        text = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        self.assertIn('setup_tester_run()', text)
        self.assertIn('install_switches\nstart_tfs', text)
        self.assertIn('[ -n "${UL_TESTER_RUN:-}" ] || return 0', text)

    def test_bot_cap_is_one_number(self):
        # bots=21 (every class once) passed the workflow and died in the server set-up's own cap of 20 (PR #835 review)
        flow = read(os.path.join(REPO, '.github', 'workflows', 'live-testers.yml'))
        setup = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        cap = re.search(r'"\$LT_BOTS" -gt (\d+) \]', flow)
        run = re.search(r'\[ "\$n" -gt (\d+) \]; then die "UL_TESTER_RUN', setup)
        self.assertTrue(cap and run, 'both caps found')
        self.assertEqual(cap.group(1), run.group(1), 'the workflow and the server set-up take the same number of bots')
        self.assertEqual(int(run.group(1)), 21, '21 classes: a run of every class once')

    def test_wide_spell_ids_wiring(self):
        # O998: the new spells (ids 256-444) are registered only with chaosWideSpellIds true, which register_spells.py reads during install_all.py
        text = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        self.assertIn('record_client_pair\n  record_wide_spell_ids\n', text, 'set before install_all.py')
        self.assertLess(text.index('record_wide_spell_ids\n  build_world'), text.index('install_all.py" "$SERVER"'))
        self.assertIn('patch_wide_spell_ids.py" "$SERVER" --on', text)
        self.assertIn('on widespellids config.lua', text)
        self.assertIn('cat "$WORK/widespellids.txt" >> "$WORK/switches.txt"', text)
        wf = read(os.path.join(REPO, '.github', 'workflows', 'live-testers.yml'))
        block = wf.split('wide_spell_ids:', 1)[1].split('\n\n', 1)[0]
        self.assertIn('default: true', block)
        self.assertIn('LT_WIDE: ${{ inputs.wide_spell_ids }}', wf)
        self.assertIn('export UL_WIDE_SPELL_IDS=1', wf)
        self.assertLessEqual(wf.split('permissions:', 1)[0].count('description:'), 10, 'a workflow_dispatch has at most 10 inputs')

    def test_xp_rate(self):
        # O1190: x3 is asked for, reaches Acts II to VI only, and only the run's own copy of config.lua
        wf = read(os.path.join(REPO, '.github', 'workflows', 'campaign-matrix.yml'))
        block = wf.split('      xp_rate:', 1)[1].split('\n\n', 1)[0]
        self.assertIn('options: ["1", "3"]\n        default: "1"', block)
        self.assertIn("UL_XP_RATE: ${{ matrix.act >= 2 && inputs.xp_rate || '1' }}", wf)
        self.assertNotIn('UL_XP_RATE', read(os.path.join(REPO, '.github', 'workflows', 'live-testers.yml')))
        path = os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh')
        text = read(path)
        self.assertIn('set_xp_rate\ninstall_switches\nstart_tfs', text, 'before the server reads config.lua')
        self.assertIn('--xp-rate "${XP_RATE:-1}"', read(os.path.join(REPO, 'tools', 'ci', 'live_testers.sh')))
        if not bash_runs() or os.name == 'nt':
            return
        sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
        import late_game
        fn = 'set_xp_rate() {' + text.split('\nset_xp_rate() {', 1)[1].split('\n}\n', 1)[0] + '\n}\n'
        stock = late_game.stages_lua(late_game.STAGES, late_game.STAGES_MARK) + '\n'

        def run(rate, act, testers='15', kept=None):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, 'config.lua'), 'w') as f:
                    f.write('rateExp = 1\n' + stock)
                if kept:
                    with open(os.path.join(d, 'xp-rate.txt'), 'w') as f:
                        f.write(kept)
                script = 'set -euo pipefail\nlog() { echo "$*"; }\ndie() { echo "$*"; exit 9; }\n%s\nset_xp_rate\n' % fn
                env = dict(os.environ, XP_RATE=rate, LT_STORY_ACT=act, UL_TESTER_RUN=testers, SERVER=d, WORK=d, REPO=REPO)
                p = subprocess.run(['bash', '-c', script], env=env, capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                return read(os.path.join(d, 'xp-rate.txt')).strip(), read(os.path.join(d, 'config.lua')).count(
                    'multiplier = %g' % (late_game.STAGES[0][2] * 3)) > 0, stock in read(os.path.join(d, 'config.lua'))
        for act in '23456':
            self.assertEqual(run('3', act), ('3', True, False), act)
        for act in ('0', '1', ''):
            self.assertEqual(run('3', act), ('1', False, True), 'the prologue, Act I and any other run stay at 1')
        self.assertEqual(run('3', '2', testers=''), ('1', False, True))
        self.assertEqual(run('1', '4'), ('1', False, True), 'the default changes nothing')
        self.assertEqual(run('1', '4', kept='3'), ('1', False, True))

    def test_xmas_off(self):
        # O1301: the matrix plays without the Christmas event, in the run's own copy only, and stops when the switch did not take
        name = os.path.join('data', 'scripts', 'chaos', 'xmas_decor_config.lua')
        stock = read(os.path.join(REPO, 'server', name))
        self.assertIn('C.mode = "auto"', stock, 'the game keeps the date')
        self.assertIn('          UL_XMAS: "off"', read(os.path.join(REPO, '.github', 'workflows', 'campaign-matrix.yml')))
        text = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        fn = 'install_switches() {' + text.split('\ninstall_switches() {', 1)[1].split('\n}\n', 1)[0] + '\n}\n'

        def run(config, xmas='off'):
            """(exit code of install_switches, the config afterwards, what it printed)"""
            with tempfile.TemporaryDirectory() as d:
                os.makedirs(os.path.join(d, os.path.dirname(name)))
                if config is not None:
                    with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
                        f.write(config)
                script = 'set -euo pipefail\ndie() { echo "$*"; exit 9; }\n%s\ninstall_switches\n' % fn
                env = dict(os.environ, SERVER=d, WORK=d, REPO=REPO, UL_XMAS=xmas, UL_SWITCH_ON='')
                p = subprocess.run(['bash', '-c', script], env=env, capture_output=True, text=True)
                return p.returncode, read(os.path.join(d, name)) if config is not None else None, p.stdout
        if bash_runs() and os.name != 'nt':
            code, after, out = run(stock)
            self.assertEqual((code, after), (0, stock.replace('C.mode = "auto"', 'C.mode = "off"')), out)
            self.assertIn('off christmas xmas_decor_config.lua', out)
            self.assertEqual(run(stock, '')[:2], (0, stock), 'unset: nothing changes')
            self.assertEqual(run(stock, 'on')[:2], (9, stock), 'only off')
            for broken in (None, 'C.mod = "auto"\n', 'C.mode = "auto"\nC.mode = "on"\n'):
                code, after, out = run(broken)
                self.assertEqual((code, after), (9, broken), 'the run stops: ' + out)
                self.assertIn('the Christmas event is not off', out)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(LS.main(['xmas', os.path.join(REPO, 'server'), 'off']), 2, 'never the repository')
            self.assertEqual([LS.main(a) for a in (['xmas'], ['xmas', 'x'], ['xmas', 'x', 'on'])], [2, 2, 2])

    def test_campaign_matrix(self):
        # Item 16: one job per story act, 15 Mystic bots each, the report job merges the acts
        wf = read(os.path.join(REPO, '.github', 'workflows', 'campaign-matrix.yml'))
        for line in ('act: ${{ fromJSON(needs.plan.outputs.acts) }}', 'LT_STORY_ACT: ${{ matrix.act }}', 'LT_STORY_END: ${{ matrix.act }}',
                     'UL_TESTER_CLASSES: ${{ inputs.classes }}', 'default: "Mystic"', 'LT_ONLY: story', 'UL_WORLD: campaign', 'default: "0,1,2,3,4,5,6"', 'default: "15"',
                     'timeout-minutes: 360', 'live_testers_report.py merge --out out', 'pattern: act-*', 'fail-fast: false'):
            self.assertIn(line, wf)
        self.assertIn('--story-act "$LT_STORY_ACT"', read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh')))
        # review of #820: the report waits for a good plan and gives every planned act a folder (a job with no artifact: "no report")
        for line in ('needs: [plan, act]', "if: always() && needs.plan.result == 'success'", 'CM_ACTS: ${{ needs.plan.outputs.acts }}',
                     'mkdir -p "acts/act-$a"', 'default: "240"'):
            self.assertIn(line, wf)
        # minutes leave the 360 minute job room for set-up (about 45), the timeout's +10, the report and the upload
        self.assertIn('-gt 270 ]', wf)
        if bash_runs():
            plan = wf.split('Check the inputs\n        id: acts', 1)[1].split('run: |', 1)[1].split('\n  act:', 1)[0]
            with tempfile.TemporaryDirectory() as folder:
                def check(acts, minutes='240', rate='1', classes='Mystic', bots='15', more=None):
                    env = dict(os.environ, CM_ACTS=acts, CM_BOTS=bots, CM_MINUTES=minutes, CM_XP_RATE=rate, CM_CLASSES=classes, GITHUB_OUTPUT=os.path.join(folder, 'o'), **(more or {}))
                    return subprocess.run(['bash', '-c', plan], env=env, capture_output=True, text=True).returncode
                self.assertEqual(check('0,1,2,3,4,5,6'), 0)
                self.assertEqual(check('2,2'), 1, 'an act twice: two artifacts of one name')
                self.assertEqual(check('0,1', '270'), 0)
                self.assertEqual(check('0,1', '271'), 1)
                self.assertEqual([check('2', rate=r) for r in ('3', '2', '30', '')], [0, 1, 1, 1])
                self.assertEqual([check('1', classes=c) for c in ('Warrior', 'Ranger,Warrior', 'Mystic,Warrior,Ranger')], [0, 0, 0])
                self.assertEqual([check('1', classes=c) for c in ('', 'Monk', 'Warrior,', 'Warrior, Ranger', 'Ranger,Ranger')], [1] * 5)
                self.assertEqual([check('1', classes='Mystic,Warrior,Ranger', bots=b) for b in ('2', '3')], [1, 0])
                real = lambda acts, cap, gold='false': check(acts, more={'CM_REAL_CAP': cap, 'CM_OWN_GOLD': gold})   # O1340: refused before any job starts
                self.assertEqual([real(a, '30') for a in ('2', '2,6', '2,3,4,5,6')], [0, 0, 0])
                self.assertEqual([real(a, '30') for a in ('1', '1,2', '0', '0,1,2,3,4,5,6')], [1] * 4)
                self.assertEqual([real(a, '30', 'true') for a in ('1', '2', '1,2')], [1] * 3)
                self.assertEqual([real('2', c) for c in ('0', '90', '91', '-1', 'x')], [0, 0, 1, 1, 1])
                self.assertEqual([real('1', '', g) for g in ('true', 'false')], [0, 0])
                check('0,1')
                self.assertIn('acts=[0,1]', read(os.path.join(folder, 'o')))
        e2e = read(os.path.join(REPO, 'tools', 'ci', 'story_e2e.sh'))
        self.assertIn('-gt 1440 ]', e2e)   # testers.py --minutes stops at 1440
        self.assertIn("sys.exit('--minutes 1..1440')", read(os.path.join(REPO, 'server', 'tools', 'testers.py')))
        self.assertNotIn('4320', e2e)
        self.assertIn('args+=(--story-end "$STORY_END")', read(os.path.join(REPO, 'tools', 'ci', 'live_testers.sh')))

    def test_world_wiring(self):
        # O985: world=campaign builds the campaign world and installs it; mode worldwalk runs the whole-world walk
        wf = read(os.path.join(REPO, '.github', 'workflows', 'live-testers.yml'))
        self.assertIn('- worldwalk', wf)
        script = wf.split('Check the inputs', 1)[1].split('run: |', 1)[1].split('      - name:', 1)[0]
        # a job env LT_ONLY would beat the step's GITHUB_ENV line in every later step
        job_env = wf.split('\n    env:\n', 1)[1].split('\n    steps:', 1)[0]
        self.assertNotIn('LT_ONLY', job_env)
        # Windows may have only the WSL stub on PATH; Linux CI always runs this.
        if bash_runs():
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, 'env')
                env = dict(os.environ, LT_MODE='worldwalk', LT_WORLD='campaign', LT_BOTS='1', LT_MINUTES='60',
                           LT_LEVELS='8', LT_ONLY='story:Ranger', LT_BOSS='', LT_SWITCHES='', GITHUB_ENV=path)
                subprocess.run(['bash', '-c', script], env=env, check=True)
                self.assertEqual(read(path).splitlines(), ['LT_ONLY=story', 'UL_TESTER_CLASSES=Ranger'])
                env.update(LT_ONLY='act:a,city', GITHUB_ENV=os.path.join(folder, 'plain'))
                subprocess.run(['bash', '-c', script], env=env, check=True)
                self.assertEqual(read(env['GITHUB_ENV']).splitlines(), ['LT_ONLY=act:a,city'])
                env.update(LT_ONLY='story:Mystic', LT_BOTS='15', GITHUB_ENV=os.path.join(folder, 'env2'))
                subprocess.run(['bash', '-c', script], env=env, check=True)   # Item 16: many story walkers, each its own state
                self.assertEqual(read(env['GITHUB_ENV']).splitlines(), ['LT_ONLY=story', 'UL_TESTER_CLASSES=Mystic'])
        self.assertIn('UL_WORLD: ${{ inputs.world }}', wf)
        text = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        self.assertIn('build_world', text)
        self.assertIn('CHAOS_WORLD_DIR="$WORLD_DIR"', text)
        self.assertIn('tools/ci/live_world.py" facts', text)


    def test_config_respawn_is_production(self):
        # the live check left the base rateSpawn = 1 while production writes 3 (prod_config.py): a hunt with many bots ran short
        tools = os.path.join(REPO, 'server', 'tools')
        sys.path.insert(0, tools)
        try:
            import prod_config as PC
        finally:
            sys.path.remove(tools)
        want = dict(PC.settings({'--public-host': 'x'}))['rateSpawn']
        self.assertEqual(want, '3')
        text = read(os.path.join(REPO, 'tools', 'ci', 'unity_live_check.sh'))
        code = text.split('write_config() {', 1)[1].split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        keys = ('ip', 'loginProtocolPort', 'gameProtocolPort', 'statusProtocolPort', 'mysqlHost', 'mysqlUser', 'mysqlPass',
                'mysqlDatabase', 'mysqlPort', 'mysqlSock')
        base = ''.join('%s = ""\n' % k for k in keys)
        with tempfile.TemporaryDirectory() as folder:
            cfg = os.path.join(folder, 'config.lua')
            for start in (base + 'rateSpawn = 1\n', base):    # the base line replaced; no line: one added
                with open(cfg, 'w', encoding='latin-1', newline='') as f:
                    f.write(start)
                for _ in range(2):    # idempotent
                    subprocess.run([sys.executable, '-I', '-', cfg, '7171', '7172', '3306', DBPASS, tools],
                                   input=code.encode(), check=True)
                body = read(cfg)
                self.assertIn('\nrateSpawn = %s\n' % want, body)
                self.assertEqual(body.count('rateSpawn'), 1)

if __name__ == '__main__':
    unittest.main()
