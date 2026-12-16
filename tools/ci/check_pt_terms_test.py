#!/usr/bin/env python3
"""Tests of check_pt_terms.py (O1037): python3 -I tools/ci/check_pt_terms_test.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_pt_terms as C  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)


LOCALE = '''Locale = {
  ["Reach level %d."] = "Alcance o nível %d.",
  ["Gold"] = "Ouro",
  ["Long"] =
    "Uma linha " ..
    "de gold coins.",
  ["Rift"] = "Abra uma fenda.",
  ["Spells"] = "Seus magias causam dano.",
  ["Menu"] = "Abra Economy > Supply Stash.",
  ["Fine"] = "Abra Comércio > Supply Stash. Social > Mentores.",
  ["Omen"] = "Um Presságio.",
  ["Quest"] = "Uma missão.",
  ["Pass"] = "O passe de temporada.",
  ["English level"] = "Uma level.",
}
'''

vals = [v for _, v in C.pt_values(LOCALE)]
ok('Alcance o nível %d.' in vals, 'a one-line value')
ok('de gold coins.' in vals and 'Uma linha ' in vals, 'a value joined over lines')
ok('Reach level %d.' not in vals, 'keys are not values')
probs = C.term_problems('x.lua', LOCALE)
text = '\n'.join(probs)
for why in ('gold coins', 'fenda', 'Seus magias', 'menu path', 'Presságio', 'missão', 'passe de temporada', '"level"'):
    ok(why in text, 'found: ' + why)
ok(not any('Comércio' in p or 'Mentores' in p for p in probs), 'pt menu paths and Social pass')
ok(len(probs) == 8, 'one problem per bad value (%d)' % len(probs))

keys = C.known_keys([LOCALE, '["You have %d gold."] = "Você tem %d de ouro."'])
src = [('a.lua', '''player:sendTextMessage(1, Chaos.t(player, "You have %d gold.", n))
player:sendTextMessage(1, Chaos.t(player, "No entry here.", n))
-- Chaos.t(player, "A comment.")
return t(cid, "An NPC line with no entry.")
local x = format(cid, "Not a sender.")
''')]
miss = [k for _, k in C.missing_keys(src, keys)]
ok(miss == ['No entry here.', 'An NPC line with no entry.'], 'live texts with no entry: %r' % miss)

ok(C.main(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) == 0, 'the repository passes')

print('check_pt_terms_test: %s' % ('OK' if not FAILS else '%d failures' % len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
