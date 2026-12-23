#!/usr/bin/env python3
"""Tests of check_pt_terms.py (O1037): python3 -I tools/ci/check_pt_terms_test.py"""
import contextlib
import io
import os
import sys
import tempfile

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

BAD_NOTE = '''# Beta aberto
Date: 2027-01-29
Kind: news

Use System > Report a Bug no jogo.
<!-- fenda comentada fora do texto -->
- **Campanha.** Novas missões e masmorras até o level 100.
- **Fim de jogo.** Abra uma fenda para enfrentar um Presságio e ganhar gold coins no passe de temporada.
- **Magias.** Seus magias agora escalam melhor.
'''
pn_probs = C.patchnote_problems('2027-01-29.pt-br.md', BAD_NOTE)
pn_text = '\n'.join(pn_probs)
for why in ('menu path', 'missão', 'masmorra', '"level"', 'fenda', 'Presságio', 'gold coins', 'passe de temporada', 'Seus magias'):
    ok(why in pn_text, 'patchnote found: ' + why)
ok(not any(':6:' in p for p in pn_probs), 'HTML comment in patchnote ignored')
ok(len(pn_probs) == 9, 'patchnote problem count (%d)' % len(pn_probs))

CLEAN_NOTE = '''# Beta aberto
Date: 2027-01-29
Kind: news

Use Sistema > Reportar um bug no jogo.
- **Campanha.** Novas quests e dungeons até o nível 100.
- **Fim de jogo.** Abra um Rift para enfrentar Omens e ganhar moedas de ouro no Season Pass.
- **Magias.** Suas magias agora escalam melhor.
'''
ok(C.patchnote_problems('2027-01-29.pt-br.md', CLEAN_NOTE) == [], 'clean patchnote passes')
PLACE = '# Mapa\n- A Fenda\n  das Brasas abriu.\n- A fenda fechou.\n'
ok([p.split(':')[1] for p in C.patchnote_problems('x.md', PLACE, ['Fenda das Brasas'])] == ['4'], 'an approved place name is no replaced word, the line numbers stay')
ok('Fenda das Brasas' in C.place_names(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')), 'the place names are read')


def make_fake_repo(root, notes):
    for rel in C.LOCALE_FILES:
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as fh:
            fh.write('Locale = { ["Ok"] = "Certo" }\n')
    pn_dir = os.path.join(root, 'server', 'data', 'patchnotes')
    os.makedirs(pn_dir, exist_ok=True)
    for name, body in notes.items():
        with open(os.path.join(pn_dir, name), 'w', encoding='utf-8') as fh:
            fh.write(body)


with tempfile.TemporaryDirectory() as tmp:
    make_fake_repo(tmp, {
        '2026-12-09.pt-br.md': 'Use System > Report a Bug no jogo.\n',
        '_2027-01-29.pt-br.md': CLEAN_NOTE,
    })
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = C.main(tmp)
    ok(rc == 0, 'main passes on clean post-glossary patchnote + legacy note')

with tempfile.TemporaryDirectory() as tmp:
    make_fake_repo(tmp, {
        '_2027-01-29.pt-br.md': BAD_NOTE,
    })
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = C.main(tmp)
    out = buf.getvalue()
    ok(rc == 1 and 'server/data/patchnotes/_2027-01-29.pt-br.md' in out,
       'main fails on post-glossary patchnote with banned terms')

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
for name in sorted(C.LEGACY_PATCHNOTES):
    ok(os.path.isfile(os.path.join(REPO, 'server', 'data', 'patchnotes', name)),
       'legacy patchnote exists: ' + name)

ok(C.main(REPO) == 0, 'the repository passes')

print('check_pt_terms_test: %s' % ('OK' if not FAILS else '%d failures' % len(FAILS)))
for f in FAILS:
    print('FAIL ' + f)
sys.exit(1 if FAILS else 0)
