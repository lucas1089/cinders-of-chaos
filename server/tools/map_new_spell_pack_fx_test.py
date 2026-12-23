#!/usr/bin/env python3
"""map_new_spell_pack_fx.py: the figures the owner asked to swap (2026-12-22): two projectiles, then five figures more.

The steel star (sc3_steel_lob, 333) did not read as a heavy throw and the ringed ball (sc3_sand_lob, 308) did not read as bone.
Holds the committed table and the ids file the server loads: the new figure of both spells, a real projectile of the pack with a
one-byte fallback, sent by no other name, the impact effects untouched. Then the five of the decision sheet of the same day, each at the
place the sheet shows it.

    python3 -I server/tools/map_new_spell_pack_fx_test.py
"""
import csv
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import map_new_spell_pack_fx as M  # noqa: E402

# name -> (spell key, spell id, pack art, missile id)
SWAPS = {
    'nsf_warrior_anvil': ('anvil_toss', 265, 'sc3_stone_lob', 338),
    'nsf_necromancer_bone_throw': ('skeletal_volley', 382, 'sc3_grave_swarm', 299),
}
# the impact effect of each spell stays: name -> effect id
IMPACTS = {'nsf_warrior_anvilring': 8215, 'nsf_necromancer_bone_splinters': 8978}

# the decision sheet of 2026-12-22 ("Sim, seguir todas"): name -> (field, spell key, spell id, art, id, (dx, dy), the id before)
SHEET = {
    'nsf_templar_spear': ('nsshot', 'hallowedspear', 420, 'stock_ethereal_spear', 28, (0, 0), 304),
    'nsf_thief_focus': ('nsfx', 'unwaveringfocus', 361, 'mv_status_riposte_gold', 8303, (0, 0), 9006),
    'nsf_monk_still_mind': ('nsfx', 'still_mind', 396, 'mv_circle_prayer_circle_spirit', 8012, (1, 1), 8478),
    'nsf_monk_flowing_mantra': ('nsfx', 'mantra_of_flowing_chi', 414, 'mv_aura_verdant_spiral_wind', 7991, (1, 1), 8486),
    'nsf_thief_bind': ('nsfx', 'shadowbind', 353, 'mv_aura_frozen_mist_shadow', 7944, (1, 1), 9007),
}


def lua_ids(block):
    text = open(M.OUT_LUA, encoding='utf-8').read()
    body = re.search(r'\n\t%s = \{\n(.*?)\n\t\},' % block, text, re.S).group(1)
    return {n: (int(i), rest) for n, i, rest in re.findall(r'^\t\t(nsf_\w+) = \{id = (\d+), (.*)\},$', body, re.M)}


class SwappedProjectiles(unittest.TestCase):
    def setUp(self):
        self.table = {r['name']: r for r in csv.DictReader(open(M.TABLE, encoding='utf-8'))}
        self.missiles = lua_ids('missiles')

    def test_the_server_sends_the_new_figure(self):
        for name, (_, _, art, mid) in SWAPS.items():
            with self.subTest(name):
                self.assertEqual((self.table[name]['art'], int(self.table[name]['id'])), (art, mid))
                self.assertEqual(self.missiles[name][0], mid)
                self.assertIn('src = "%s"' % art, self.missiles[name][1])

    def test_the_name_is_the_projectile_of_that_spell_only(self):
        uses = M.spell_uses()
        for name, (key, sid, _, _) in SWAPS.items():
            self.assertEqual([(u[1], u[2], u[3]) for u in uses if u[0] == name], [('nsshot', key, sid)])

    def test_a_pack_projectile_with_a_fallback_no_other_name_sends(self):
        cat, taken = M.catalogs(), M.taken_elsewhere()
        ids = [i for i, _ in self.missiles.values()]
        for name, (_, _, art, mid) in SWAPS.items():
            self.assertEqual((cat[art]['kind'], cat[art]['id']), ('missile', mid))
            self.assertTrue(1 <= cat[art]['fb'] <= 255)
            self.assertEqual(ids.count(mid), 1, name)
            self.assertNotIn(art, taken)

    def test_only_the_swapped_wide_projectile_carries_its_send_offset(self):
        e = M.catalogs()['sc3_grave_swarm']
        self.assertEqual((e['dx'], e['dy']), (1, 1))            # a 3 x 3 art: one tile up and left of its line without it
        self.assertEqual({n: rest.split(' fb')[0] for n, (_, rest) in self.missiles.items() if 'dx' in rest},
                         {'nsf_necromancer_bone_throw': 'dx = 1, dy = 1,'})
        stone = M.catalogs()['sc3_stone_lob']
        self.assertEqual((stone['dx'], stone['dy']), (0, 0))    # flies on its line as it is

    def test_the_impact_effects_stay(self):
        effects = lua_ids('effects')
        for name, eid in IMPACTS.items():
            self.assertEqual(effects[name][0], eid)


class DecisionSheet(unittest.TestCase):
    def setUp(self):
        self.table = {r['name']: r for r in csv.DictReader(open(M.TABLE, encoding='utf-8'))}
        self.sent = {'nsshot': lua_ids('missiles'), 'nsfx': lua_ids('effects')}

    def test_the_server_sends_the_figure_of_the_sheet_at_its_place(self):
        for name, (field, _, _, art, i, at, _) in SHEET.items():
            with self.subTest(name):
                self.assertEqual((self.table[name]['art'], int(self.table[name]['id'])), (art, i))
                got, rest = self.sent[field][name]
                self.assertEqual(got, i)
                self.assertIn('src = "%s"' % art, rest)
                m = re.match(r'dx = (-?\d+), dy = (-?\d+),', rest)
                self.assertEqual(tuple(map(int, m.groups())) if m else (0, 0), at)

    def test_the_name_is_the_figure_of_that_spell_only(self):
        uses = M.spell_uses()
        for name, (field, key, sid, _, _, _, _) in SHEET.items():
            self.assertEqual([(u[1], u[2], u[3]) for u in uses if u[0] == name], [(field, key, sid)])

    def test_no_other_name_sends_the_new_figure_and_none_the_old_one(self):
        text = open(M.OUT_LUA, encoding='utf-8').read()
        effects, missiles = text.split('\n\tmissiles = {', 1)
        for name, (field, _, _, _, i, _, old) in SHEET.items():
            ids = re.findall(r'\bid = (\d+)', missiles if field == 'nsshot' else effects)
            self.assertEqual((ids.count(str(i)), ids.count(str(old))), (1, 0), name)

    def test_pair_122_sends_the_same_five(self):
        for lib in ('chaos_spellcraft4_spell_ids.lua', 'chaos_mega5_fx_ids.lua', 'chaos_mega5_fx.lua'):
            text = open(os.path.join(M.SRV, 'lib', lib), encoding='utf-8').read()
            for name in SHEET:
                self.assertNotRegex(text, r'\b%s\b' % name, lib)

    def test_a_replaced_figure_goes_to_no_other_name(self):
        rows = [dict(r) for r in self.table.values()]
        next(r for r in rows if r['name'] == 'nsf_necromancer_calcify')['art'] = 'sc3_gale_skin'     # the rule's pick without REPLACED
        self.assertEqual(M.problems(rows, M.catalogs(), M.nsf_rows(), M.tags(), set()),
                         ['nsf_necromancer_calcify: the owner had sc3_gale_skin replaced'])

    def test_the_spear_is_one_byte_and_never_a_pick_of_the_rule(self):
        e = M.catalogs()['stock_ethereal_spear']
        self.assertEqual((e['kind'], e['id'], e['fb'], e['size']), ('missile', 28, None, (2, 2)))
        self.assertNotIn('fb', self.sent['nsshot']['nsf_templar_spear'][1])
        self.assertNotIn('stock_ethereal_spear', [n for n, _ in M.candidates(M.catalogs(), 'missile', set())])


if __name__ == '__main__':
    unittest.main()
