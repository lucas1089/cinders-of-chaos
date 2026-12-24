#!/usr/bin/env python3
"""Tests of patch_world_base_scripts.py (O988, raids O1059) and patch_base_spawns.py --registry-only (O988) on a synthetic data folder."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_world_base_scripts as P  # noqa: E402
import patch_base_spawns as S  # noqa: E402

XML = '''<?xml version="1.0" encoding="UTF-8"?>
<globalevents>
\t<globalevent name="save" interval="3600000" script="save.lua" />
\t<globalevent name="WotESpyHoles" interval="5000" script="wrath of the emperor quest/spyHoles.lua" />
\t<!-- <globalevent name="Old" type="startup" script="old.lua" /> -->
\t<globalevent name="Grimgan" type="startup" script="worldchanges/yasir.lua" />
\t<globalevent name="Boss" interval="10" script="boss.lua" />
</globalevents>
'''
SCRIPTS = {
    'save.lua': 'function onThink() saveServer() return true end\n',
    'wrath of the emperor quest/spyHoles.lua': 'local p = {Position(33385, 31139, 8)}\n',
    'worldchanges/yasir.lua': 'local c = {fromPosition = {x = 32300, y = 32100, z = 7}}\n',
    'old.lua': 'Position(32000, 32000, 7)\n',
    'boss.lua': 'Game.createMonster("x", Position(40100, 40100, 7))\n',   # a generated world position: stays on
}


def run(argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = P.main(argv)
    return code, out.getvalue()


class WorldScripts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name
        for rel, text in SCRIPTS.items():
            path = os.path.join(self.data, 'globalevents', 'scripts', rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w') as f:
                f.write(text)
        self.xml = os.path.join(self.data, 'globalevents', 'globalevents.xml')
        with open(self.xml, 'w') as f:
            f.write(XML)

    def tearDown(self):
        self.tmp.cleanup()

    def text(self):
        with open(self.xml) as f:
            return f.read()

    def test_off_marks_only_base_position_events(self):
        code, out = run([self.data, '--off'])
        self.assertEqual(code, 0)
        t = self.text()
        self.assertIn('<!-- chaosworldoff: <globalevent name="WotESpyHoles"', t)
        self.assertIn('<!-- chaosworldoff: <globalevent name="Grimgan"', t)
        self.assertIn('\t<globalevent name="save"', t)
        self.assertIn('\t<globalevent name="Boss"', t)
        self.assertIn('<!-- <globalevent name="Old"', t)   # a stock comment is left alone
        self.assertNotIn('chaosworldoff: <globalevent name="Old"', t)
        self.assertIn('2 base map event(s) off', out)

    def test_idempotent_and_on_restores(self):
        run([self.data, '--off'])
        once = self.text()
        code, out = run([self.data, '--off'])
        self.assertEqual(self.text(), once)
        self.assertIn('unchanged', out)
        run([self.data, '--on'])
        self.assertEqual(self.text(), XML)

    def test_dry_run_writes_nothing(self):
        code, out = run([self.data, '--off', '--dry-run'])
        self.assertEqual(self.text(), XML)
        self.assertIn('would change', out)

    def test_usage(self):
        self.assertEqual(run([self.data])[0], 2)
        self.assertEqual(run([self.data, '--off', '--on'])[0], 2)
        self.assertEqual(run([os.path.join(self.data, 'none'), '--off'])[0], 1)


RAIDS = ('<?xml version="1.0" encoding="UTF-8"?>\r\n<raids>\r\n'
         '\t<raid name="Mad Mage" file="edron/mad_mage.xml" interval2="360" margin="1080" />\r\n'
         '\t<!-- <raid name="Old" file="edron/mad_mage.xml" interval2="10" /> -->\r\n'
         '\t<raid name="Orcs" file="thais/orcs.xml" interval2="120" margin="0" enabled="1"/>\r\n'
         '\t<raid name="Scripted" file="script.xml" interval2="60" />\r\n'
         '\t<raid name="Ashen" file="chaos/ashen.xml" interval2="60" />\r\n'
         '\t<raid name="Talk" file="talk.xml" interval2="60" />\r\n'
         '\t<raid name="Gone" file="none.xml" interval2="60" />\r\n'
         '</raids>\r\n')
RAID_FILES = {
    'edron/mad_mage.xml': '<raid>\n\t<singlespawn delay="0" name="Mad Mage" x="33360" y="31873" z="9" />\n</raid>\n',
    'thais/orcs.xml': '<raid>\n\t<areaspawn delay="0" fromx="32300" fromy="32200" fromz="7" tox="32310" toy="32210" '
                      'toz="7">\n\t\t<monster name="Orc" amount="5" />\n\t</areaspawn>\n</raid>\n',
    'script.xml': '<raid>\n\t<script delay="0" script="spawn.lua" />\n</raid>\n',
    'scripts/spawn.lua': 'Game.createMonster("Orc", Position(32100, 32200, 7))\n',
    # a generated world position and a commented base one: stays on
    'chaos/ashen.xml': '<raid>\n\t<!-- <singlespawn name="X" x="32000" y="1" z="7" /> -->\n'
                       '\t<areaspawn delay="0" centerx="40100" centery="40100" centerz="7" radius="5" />\n</raid>\n',
    'talk.xml': '<raid>\n\t<announce delay="0" type="event" message="Beware!" />\n</raid>\n',
}


class WorldRaids(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name
        os.makedirs(os.path.join(self.data, 'globalevents'))
        with open(os.path.join(self.data, 'globalevents', 'globalevents.xml'), 'w') as f:
            f.write('<globalevents>\n</globalevents>\n')
        for rel, text in RAID_FILES.items():
            path = os.path.join(self.data, 'raids', rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w') as f:
                f.write(text)
        self.xml = os.path.join(self.data, 'raids', 'raids.xml')
        with open(self.xml, 'w', newline='') as f:
            f.write(RAIDS)

    def tearDown(self):
        self.tmp.cleanup()

    def text(self):
        with open(self.xml, newline='') as f:
            return f.read()

    def test_off_marks_base_position_raids_keeps_crlf_and_comments(self):
        code, out = run([self.data, '--off'])
        self.assertEqual(code, 0)
        t = self.text()
        self.assertIn('\t<!-- chaosworldoff: <raid name="Mad Mage" file="edron/mad_mage.xml" interval2="360" '
                      'margin="1080" /> -->\r\n', t)
        self.assertIn('<!-- chaosworldoff: <raid name="Orcs"', t)        # areaspawn fromx/tox
        self.assertIn('<!-- chaosworldoff: <raid name="Scripted"', t)    # raid script with a base Position
        self.assertIn('\t<raid name="Ashen"', t)                         # generated world position, comment skipped
        self.assertIn('\t<raid name="Talk"', t)                          # no position
        self.assertIn('\t<raid name="Gone"', t)                          # missing raid file
        self.assertIn('\t<!-- <raid name="Old"', t)                      # a stock comment is left alone
        self.assertNotIn('chaosworldoff: <raid name="Old"', t)
        self.assertNotIn('\n', t.replace('\r\n', ''))
        self.assertIn('raids.xml: 3 base map raid(s) off (written)', out)
        self.assertIn('  off on the generated world: Mad Mage', out)

    def test_idempotent_and_on_restores(self):
        run([self.data, '--off'])
        once = self.text()
        code, out = run([self.data, '--off'])
        self.assertEqual(self.text(), once)
        self.assertIn('raids.xml: 3 base map raid(s) off (unchanged)', out)
        run([self.data, '--on'])
        self.assertEqual(self.text(), RAIDS)
        code, out = run([self.data, '--on'])
        self.assertIn('raids.xml: 0 base map raid(s) off (unchanged)', out)

    def test_dry_run_writes_nothing(self):
        code, out = run([self.data, '--off', '--dry-run'])
        self.assertEqual(self.text(), RAIDS)
        self.assertIn('raids.xml: 3 base map raid(s) off (would change)', out)

    def test_missing_raids_xml_is_skipped(self):
        os.remove(self.xml)
        code, out = run([self.data, '--off'])
        self.assertEqual(code, 0)
        self.assertIn('raids.xml: not found (skipped)', out)

    def test_chaos_raid_list_reads_no_marked_raid(self):
        # bossspawns_core.parseRaidList drops XML comments: a marked raid is gone from the boss timers too
        run([self.data, '--off'])
        live = P.COMMENT_RE.sub('', self.text())
        self.assertEqual(sorted(P.attr(m.group(0), 'name') for m in P.RAID_RE.finditer(live)), ['Ashen', 'Gone', 'Talk'])


class SpawnChance(unittest.TestCase):
    LUA = ('local a = CreatureEvent("giantSpiderTheOldWidow")\r\na:register()\r\n'
           'local loginSpawnChance = CreatureEvent("LoginEvents")\r\n\r\nloginSpawnChance:register()')   # no last line end, as the base file

    def test_off_on_dry_run_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'globalevents'))
            with open(os.path.join(d, 'globalevents', 'globalevents.xml'), 'w') as f:
                f.write('<globalevents>\n</globalevents>\n')
            self.assertIn('spawn_monsters_chance.lua: not found (skipped)', run([d, '--off'])[1])
            path = os.path.join(d, P.SPAWN_CHANCE)
            os.makedirs(os.path.dirname(path))
            with open(path, 'w', newline='') as f:
                f.write(self.LUA)
            self.assertIn('1 base map kill spawn script(s) off (would change)', run([d, '--off', '--dry-run'])[1])
            self.assertEqual(P.read(path), self.LUA)
            run([d, '--off'])
            off = self.LUA.replace('loginSpawnChance:register()', '-- chaosworldoff: loginSpawnChance:register()')
            self.assertEqual(P.read(path), off)
            self.assertIn('(unchanged)', run([d, '--off'])[1].splitlines()[-1])
            self.assertEqual(P.read(path), off)
            run([d, '--on'])
            self.assertEqual(P.read(path), self.LUA)


class RegistryOnly(unittest.TestCase):
    def test_dead_line_fixed_spawn_file_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            mon = os.path.join(d, 'monster')
            os.makedirs(os.path.join(mon, 'monsters'))
            with open(os.path.join(mon, 'monsters', 'charger.xml'), 'w') as f:
                f.write('<monster name="Charger"/>\n')
            reg = ('<monsters>\n\t<monster name="Charger" file="monsters/Charger.xml" />\n'
                   '\t<monster name="Charger" file="monsters/charger.xml" />\n</monsters>\n')
            with open(os.path.join(mon, 'monsters.xml'), 'w') as f:
                f.write(reg)
            os.makedirs(os.path.join(d, 'world'))
            spawn = os.path.join(d, 'world', 'w-spawn.xml')
            with open(spawn, 'w') as f:
                f.write('<spawns>keep</spawns>\n')
            cfg = os.path.join(d, 'config.lua')
            with open(cfg, 'w') as f:
                f.write('mapName = "w"\n')
            with redirect_stdout(io.StringIO()):
                self.assertEqual(S.main([d, '--config', cfg, '--registry-only']), 0)
            with open(os.path.join(mon, 'monsters.xml')) as f:
                self.assertIn('<!-- chaosdeadreg: <monster name="Charger" file="monsters/Charger.xml" /> -->', f.read())
            with open(spawn) as f:
                self.assertEqual(f.read(), '<spawns>keep</spawns>\n')


if __name__ == '__main__':
    unittest.main()
