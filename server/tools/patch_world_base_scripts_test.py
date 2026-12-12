#!/usr/bin/env python3
"""Tests of patch_world_base_scripts.py and patch_base_spawns.py --registry-only (O988) on a synthetic data folder."""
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
