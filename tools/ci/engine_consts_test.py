#!/usr/bin/env python3
"""Tests of tools/ci/gen_engine_consts.py and the probe's use of tools/ci/engine_consts.lua (O1033): the enum reader on synthetic C++,
the committed table against effects_catalog.csv and the probe, the ids the audit found wrong, the base engine's src/ when
ENGINE_SRC=DIR is set, and real probe runs (needs lua5.3): the ids, a name the engine does not register, the send offset, a missile
above 255 below and at the pair of chaos_wide_missiles.lua."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_engine_consts as g  # noqa: E402
import check_spell_fx as c  # noqa: E402

CONST_H = '''
enum MagicEffectClasses : uint16_t {
	CONST_ME_NONE,

	CONST_ME_DRAWBLOOD = 1,
	CONST_ME_LOSEENERGY,
	// 3-9 are empty
	CONST_ME_REDSMOKE = 10, /* a note */
	CONST_ME_HIDDEN = 0x0C,
};
enum ShootType_t : uint8_t {
	CONST_ANI_NONE,
	CONST_ANI_SPEAR = 1,
	CONST_ANI_WATER = 96,
	CONST_ANI_WEAPONTYPE = 0xFE, // 254
};
'''
LUA_CPP = '''
	registerEnum(CONST_ME_NONE)
	registerEnum(CONST_ME_DRAWBLOOD)
	registerEnum(CONST_ME_LOSEENERGY)
	registerEnum(CONST_ME_REDSMOKE)
	registerEnum(CONST_ANI_NONE)
	registerEnum(CONST_ANI_SPEAR)
	registerEnum(CONST_ANI_WATER)
	registerEnum(CONST_ANI_WEAPONTYPE)
'''


class Reader(unittest.TestCase):
    def src(self, const_h=CONST_H, lua_cpp=LUA_CPP):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        with open(os.path.join(d, 'const.h'), 'w') as f:
            f.write(const_h)
        with open(os.path.join(d, 'luascript.cpp'), 'w') as f:
            f.write(lua_cpp)
        return d

    def test_enum_values(self):
        self.assertEqual(g.parse_enum(CONST_H, 'MagicEffectClasses', 'CONST_ME_'),
                         [('NONE', 0), ('DRAWBLOOD', 1), ('LOSEENERGY', 2), ('REDSMOKE', 10), ('HIDDEN', 12)])

    def test_registered_split(self):
        t = g.derive(self.src())
        self.assertEqual(t['ME'], {'NONE': 0, 'DRAWBLOOD': 1, 'LOSEENERGY': 2, 'REDSMOKE': 10})
        self.assertEqual(t['ME_UNREGISTERED'], {'HIDDEN': 12})
        self.assertEqual(t['ANI']['WEAPONTYPE'], 254)
        self.assertEqual(t['ANI_UNREGISTERED'], {})

    def test_registered_unknown_name_refused(self):
        with self.assertRaises(ValueError):
            g.derive(self.src(lua_cpp=LUA_CPP + '\tregisterEnum(CONST_ME_GHOST)\n'))

    def test_render_reads_back(self):
        t = g.derive(self.src())
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, 'x.lua')
        with open(p, 'w') as f:
            f.write(g.render(t))
        self.assertEqual(g.read_committed(p), t)


class Committed(unittest.TestCase):
    def test_audit_ids(self):
        """the ids the audit found wrong in the old probe table, and the names it missed"""
        t = g.read_committed()
        self.assertEqual(t['ME']['REDSMOKE'], 167)
        self.assertEqual(t['ME']['BLACKSMOKE'], 158)
        self.assertEqual(t['ME']['CRITICAL_DAMAGE'], 173)
        self.assertEqual(t['ANI']['SIMPLEARROW'], 54)
        self.assertEqual(t['ANI']['WATER'], 96)
        self.assertEqual(t['ANI']['ARCANE'], 85)
        self.assertEqual(t['ANI']['WEAPONTYPE'], 254)
        # in the engine's enum, not handed to Lua: nil in a script
        self.assertEqual(t['ME_UNREGISTERED']['BEWITCHED'], 187)
        self.assertNotIn('BEWITCHED', t['ME'])
        self.assertEqual(t['ANI_UNREGISTERED']['SPECTRALBOLT'], 89)

    def test_catalog_and_probe(self):
        self.assertEqual(g.catalog_problems(g.read_committed()), [])
        self.assertEqual(g.probe_problems(), [])

    def test_catalog_drift_found(self):
        t = g.read_committed()
        t['ME'] = dict(t['ME'], REDSMOKE=78)
        self.assertTrue(any('REDSMOKE' in p for p in g.catalog_problems(t)))

    def test_probe_own_table_found(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, 'probe.lua')
        with open(p, 'w') as f:
            f.write('local CONST_ME = {NONE=0,REDSMOKE=78}\n')
        got = g.probe_problems(p)
        self.assertEqual(len(got), 2)

    @unittest.skipUnless(testskip.given('ENGINE_SRC', 'the constants against the engine source'), 'ENGINE_SRC=DIR (the base engine src/) not set')
    def test_engine_source(self):
        with open(g.OUT, encoding='utf-8') as f:
            self.assertEqual(g.render(g.derive(os.environ['ENGINE_SRC'])), f.read())


class Compat(unittest.TestCase):
    """server/data/lib/chaos_effect_compat.lua defines every name the engine leaves nil, with the engine's id (O1033)"""

    def test_compat_and_uses(self):
        t = g.read_committed()
        self.assertEqual(g.compat_problems(t), [])
        self.assertEqual(g.nil_uses(t), [])

    def test_nil_use_found(self):
        t = g.read_committed()
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        with open(os.path.join(d, 'x.lua'), 'w') as f:
            f.write('local a = CONST_ME_POFF\nlocal b = CONST_ME_NOSUCH\nlocal c = CONST_ANI_SPECTRALBOLT\n')
        got = g.nil_uses(t, scan=d)
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0].endswith(':2 CONST_ME_NOSUCH'))

    @unittest.skipUnless(testskip.which('lua5.3', 'luajit'), 'no lua')
    def test_compat_runs(self):
        lua = testskip.which('lua5.3', 'luajit')
        consts = os.path.join(HERE, 'engine_consts.lua')
        code = ('local E = dofile(%r) for k, v in pairs(E.ME) do _G["CONST_ME_" .. k] = v end '
                'for k, v in pairs(E.ANI) do _G["CONST_ANI_" .. k] = v end CONST_ME_STORM = 5 dofile(%r) '
                'print(CONST_ME_BEWITCHED, CONST_ANI_SPECTRALBOLT, CONST_ANI_ARCANE_BOLT, CONST_ME_BONE_CAPSULE, CONST_ME_BLACKSPARK, '
                'CONST_ME_STORM)') % (consts, g.COMPAT)
        p = subprocess.run([lua, '-e', code], capture_output=True, text=True, timeout=30)
        # a name already set (here CONST_ME_STORM) is kept
        self.assertEqual(p.stdout.split(), ['187', '89', '95', '172', '10', '5'])


SCRIPT = '''
function onCastSpell(creature, variant)
	local p = creature:getPosition()
	local t = Position(p.x + 5, p.y, p.z)
	t:sendMagicEffect(CONST_ME_REDSMOKE)
	t:sendMagicEffect(415)
	p:sendDistanceEffect(t, CONST_ANI_SIMPLEARROW)
	p:sendDistanceEffect(t, 300)
	p:sendDistanceEffect(t, 65000)
	t:sendMagicEffect(CONST_ME_BEWITCHED)
	if CONST_ME_NOSUCH == nil then t:sendMagicEffect(CONST_ME_POFF) end
	local f = io.open("config.lua", "r")
	if f then
		local pair = tonumber(f:read("*a"):match("chaosClientPair = (%d+)"))
		f:close()
		t:sendMagicEffect(pair)
	end
	return true
end
'''


@unittest.skipUnless(testskip.which('lua5.3'), 'lua5.3 not found')
class ProbeRun(unittest.TestCase):
    def setUp(self):
        self.root = c.make_root()
        self.addCleanup(shutil.rmtree, self.root, True)
        with open(os.path.join(self.root, 'data/spells/scripts/o1033_probe.lua'), 'w') as f:
            f.write(SCRIPT)

    def run_probe(self, pair):
        cmd = ['lua5.3', c.PROBE, '3', '1', 'o1033_probe.lua', '300', '5', '0', '']
        if pair is not None:
            cmd.append(str(pair))
        p = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, timeout=60)
        return [l.split('\t') for l in p.stdout.strip().split('\n')]

    def test_ids_offset_missiles(self):
        low = self.run_probe(None)
        me = [l for l in low if l[0] == 'ME']
        # BEWITCHED from chaos_effect_compat.lua; an unknown name is nil; no config.lua without a pair
        self.assertEqual([l[1] for l in me], ['167', '415', '187', '3'])
        # 415 has the send offset {0, 1} of chaos_fx_send_offsets.lua
        self.assertEqual(me[1][2:4], ['0', '1'])
        self.assertEqual(me[0][2:4], ['0', '0'])
        ani = [l[1] for l in low if l[0] == 'ANI']
        # below pair 83 a missile above 255 goes out as its fallback, or not at all
        self.assertEqual(ani, ['54', '36'])
        self.assertTrue(any(l[0] == 'NOTE' and '65000' in l[1] for l in low))
        high = self.run_probe(83)
        self.assertEqual([l[1] for l in high if l[0] == 'ANI'], ['54', '300', '65000'])
        # the libraries read the run's pair from config.lua (the probe's io.open)
        self.assertEqual([l[1] for l in high if l[0] == 'ME'][-1], '83')


if __name__ == '__main__':
    unittest.main()
