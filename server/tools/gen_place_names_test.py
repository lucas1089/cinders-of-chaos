"""Tests of gen_place_names.py (O1064): every city, zone and act label of campaign_world.json needs an English name. Each
case takes the real world and table, breaks one thing and expects the check to fail: a row less, a new city, zone or
chapter without a row, a stale Lua table, a name left in Portuguese, two places alike. The approved list of the owner
(2026-12-22) is held word for word; the committed files pass."""
import contextlib
import copy
import csv
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_place_names as G  # noqa: E402

APPROVED = {
    'Acampamento de Brenmoor': 'Brenmoor Camp', 'O Mirante': 'The Overlook',
    'Bastião dos Irredentos': 'Bastion of the Unredeemed', 'Marco das Cinzas': 'Ashen Waymark',
    'Brenmoor em chamas': 'Burning Brenmoor', 'Estrada das Cinzas': 'Ash Road', 'Poço de Brenmoor': 'Brenmoor Well',
    'Campos de Varn': "Varn's Fields", 'Vilas Dizimadas': 'Tithed Villages', 'Fortaleza do Dízimo': 'Tithe Fortress',
    'Subúrbios de Ostenvale': 'Ostenvale Suburbs', 'Catacumbas da Brasa Negra': 'Blackember Catacombs',
    'Catedral de Ostenvale': 'Ostenvale Cathedral', 'Escadaria Partida': 'Broken Stair',
    'Jardins do Firmamento': 'Gardens of the Firmament', 'Casas dos Servos': "Servants' Halls",
    'Muralhas da Cidadela': 'Citadel Walls', 'Salões do Coro': 'Choir Halls', 'Salão do Coro': 'Hall of the Choir',
    'A Ferida': 'The Wound', 'Rios de Lava': 'Rivers of Fire', 'Fundo das Fornalhas': 'Furnace Depths',
    'Lago de Fogo': 'Lake of Fire', 'Catedral Invertida': 'Inverted Cathedral', 'Trono sem Rosto': 'Faceless Throne',
    'Costa do Sal': 'Brinescar Strand', 'Covas da Engrenagem': 'Rustcog Warrens', 'Emaranhado de Musgo': 'Mossgrave Tangle',
    'Bosque Afundado': 'Sunken Mirewood', 'Galerias da Serpe': 'Wyrmspine Hollows', 'Viúvamar': 'Widowmere',
    'Ossuário Cinzento': 'Sablemourn Ossuary', 'Fenda das Brasas': 'Embergut Rift', 'Ostenvale': 'Ostenvale',
}


class PlaceNamesTest(unittest.TestCase):
    def setUp(self):
        self.world = G.read_world()
        self.rows = G.read_rows()

    def errs(self, rows=None, world=None):
        return G.problems(self.rows if rows is None else rows, G.collect(world or self.world))

    def fails(self, text, **kw):
        errs = self.errs(**kw)
        self.assertTrue(any(text in e for e in errs), (text, errs))

    def acts(self, world):
        return [a for c in world['campaign']['continents'] for a in c['acts']]

    def test_committed_files_pass(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(G.main(['--check']), 0, out.getvalue())

    def test_the_approved_list(self):
        have = {r['name']: r['en'] for r in self.rows}
        for name, en in APPROVED.items():
            self.assertEqual(have.get(name), en)

    def test_cities_zones_and_acts_are_read(self):
        places = G.collect(self.world)
        self.assertEqual(places['O Mirante'].split()[0], 'city')
        self.assertEqual(places['Campos de Varn'].split()[0], 'zone')
        self.assertEqual(places['Ato VI'].split()[0], 'act')
        self.assertIn('Capítulo I: Costa Partida', places)

    def test_each_row_taken_out_fails(self):
        for r in self.rows:
            self.fails(r['name'] + ' (', rows=[x for x in self.rows if x is not r])

    def test_a_row_taken_out_fails_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            table, lua = os.path.join(d, 'names.csv'), os.path.join(d, 'names.lua')
            rows = [r for r in self.rows if r['name'] != 'Campos de Varn']
            with open(table, 'w', encoding='utf-8', newline='') as fh:
                w = csv.DictWriter(fh, ['name', 'en', 'why'])
                w.writeheader()
                w.writerows(rows)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(G.main(['--write'], table=table, lua=lua), 1)
            self.assertIn('FAIL Campos de Varn (zone campos_de_varn) has no English name', out.getvalue())

    def test_a_new_place_fails(self):
        w = copy.deepcopy(self.world)
        self.acts(w)[0]['zones'].append({'id': 'nova', 'name': 'Vale Novo'})
        self.fails('Vale Novo (zone nova) has no English name', world=w)
        w = copy.deepcopy(self.world)
        self.acts(w)[1]['city'] = {'id': 'porto', 'name': 'Porto Novo'}
        self.fails('Porto Novo (city porto) has no English name', world=w)
        w = copy.deepcopy(self.world)
        w['campaign']['continents'][-1]['acts'].append({'id': 'confins2', 'name': 'Capítulo II: Terra Nova', 'zones': []})
        self.fails('Capítulo II: Terra Nova (act confins2) has no English name', world=w)

    def test_a_renamed_place_fails_both_ways(self):
        w = copy.deepcopy(self.world)
        self.acts(w)[1]['zones'][0]['name'] = 'Campos de Varna'
        self.fails('Campos de Varna (zone', world=w)
        self.fails('Campos de Varn is no city, zone or act', world=w)

    def changed(self, name, **kw):
        return [dict(r, **kw) if r['name'] == name else r for r in self.rows]

    def test_bad_rows(self):
        self.fails('has no English name (a name kept', rows=self.changed('Lago de Fogo', en='Lago de Fogo'))
        self.fails('two places would read the same', rows=self.changed('Lago de Fogo', en='The Wound'))
        self.fails('all needed', rows=self.changed('Lago de Fogo', en=''))
        self.fails('dash, quote', rows=self.changed('Lago de Fogo', en='Lake \u2014 of Fire'))
        self.fails('would change again', rows=self.changed('Lago de Fogo', en='Shore of A Ferida'))
        self.fails('has two rows', rows=self.rows + [self.rows[-1]])
        self.fails('not sorted', rows=self.rows[::-1])

    def test_stale_table(self):
        with tempfile.TemporaryDirectory() as d:
            lua = os.path.join(d, 'names.lua')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(G.main(['--check'], lua=lua), 1)
            self.assertIn('stale', out.getvalue())

    def test_a_file_that_reads_a_place_name_needs_a_row(self):
        self.assertEqual(G.reader_problems(), [])
        # the buff bar of Golden Hour and Chaos Storm, as the check would have met it: the text made in one file, sent by another
        left = {k: v for k, v in G.READERS.items() if k != 'lib/chaos_buffs.lua'}
        errs = G.reader_problems(readers=left)
        self.assertEqual(len(errs), 1, errs)
        self.assertRegex(errs[0], r'^lib/chaos_buffs\.lua:\d+ reads the name of a place')

    def test_readers_on_a_small_tree(self):
        with tempfile.TemporaryDirectory() as d:
            def put(rel, text):
                path = os.path.join(d, *rel.split('/'))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write(text)
            put('lib/maker.lua', 'local x = 1 -- area.name\nit.desc = "in " .. a.area.name\n')
            put('scripts/sender.lua', 'Chaos.send(player, 1, "full", list) -- Chaos.placeNames(\n')
            put('scripts/chaos/admin/staff.lua', 'reply(zone.name)\n')
            put('lib/other.lua', '-- town.name\nlocal areaNamed = true\n')
            self.assertEqual([e.split(' ')[0] for e in G.reader_problems(d, {})], ['lib/maker.lua:2'])
            row = {'lib/maker.lua': ('scripts/sender.lua', 'the description')}
            self.assertEqual(G.reader_problems(d, row), ['READERS: lib/maker.lua: scripts/sender.lua does not call Chaos.placeNames'])
            put('scripts/sender.lua', 'Chaos.send(player, 1, "full", Chaos.placeNames(player, list, {d = true}))\n')
            self.assertEqual(G.reader_problems(d, row), [])
            self.assertEqual(G.reader_problems(d, dict(row, **{'lib/other.lua': (None, 'x')})),
                             ['READERS: lib/other.lua reads no place name any more'])

    def test_the_form_without_accents(self):
        text = G.render(self.rows)
        self.assertIn('\t["Bastião dos Irredentos"] = "Bastion of the Unredeemed",\n', text)
        self.assertIn('\t["Bastiao dos Irredentos"] = "Bastion of the Unredeemed",\n', text)


if __name__ == '__main__':
    unittest.main()
