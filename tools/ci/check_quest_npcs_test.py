#!/usr/bin/env python3
"""Tests of check_quest_npcs.py (O1031): a missing NPC file, an unnamed NPC, an unknown or lost mark source and a
campaign without a quest giver kind are refused; the real repository passes."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_quest_npcs as C  # noqa: E402

failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print('FAIL ' + msg)


ALL = {name: [f] for name, f in C.SOURCES.items()}
ROWS = [('tales giver', 'Archivist Maelis'), ('mainquest keeper', 'Warden Ysolde'), ('campaign kinds', 'quest')]
NAMES = {'archivist maelis', 'warden ysolde'}

check(C.problems(ROWS, NAMES, ALL) == [], 'a sound set passes')
p = C.problems(ROWS + [('tales x step 2', 'Nobody Here')], NAMES, ALL)
check(len(p) == 1 and 'Nobody Here' in p[0], 'an NPC without a file is refused')
check(len(C.problems(ROWS + [('spellquest giver', 'nil')], NAMES, ALL)) == 1, 'no NPC named is refused')
check(C.problems([('tales giver', 'ARCHIVIST maelis')], NAMES, ALL) == [], 'names match without case')
p = C.problems(ROWS[:2] + [('campaign kinds', 'none')], NAMES, ALL)
check(len(p) == 1 and 'quest' in p[0], 'a campaign without a quest NPC kind is refused')
extra = dict(ALL)
extra['bounties'] = ['bounty.lua']
p = C.problems(ROWS, NAMES, extra)
check(len(p) == 1 and 'bounties' in p[0], 'an unknown mark source is refused')
lost = dict(ALL)
del lost['campaign']
p = C.problems(ROWS, NAMES, lost)
check(len(p) == 1 and 'campaign' in p[0], 'a lost mark source is refused')
moved = dict(ALL)
moved['tales'] = ['other.lua']
check(len(C.problems(ROWS, NAMES, moved)) == 1, 'a source registered by another file is refused')

with tempfile.TemporaryDirectory() as d:
    npc = os.path.join(d, 'npc')
    os.makedirs(npc)
    with open(os.path.join(npc, 'A.xml'), 'w', encoding='utf-8') as fh:
        fh.write('<?xml version="1.0"?>\n<!-- a comment -->\n<npc name="Archivist Maelis" script="a.lua">\n</npc>\n')
    with open(os.path.join(npc, 'B.txt'), 'w', encoding='utf-8') as fh:
        fh.write('<npc name="Not An Npc File">')
    check(C.npc_names(npc) == {'archivist maelis'}, 'NPC names from the xml files only')
    scripts = os.path.join(d, 'scripts', 'chaos')
    os.makedirs(scripts)
    with open(os.path.join(scripts, 'x.lua'), 'w', encoding='utf-8') as fh:
        fh.write('ChaosPoi.markSources = ChaosPoi.markSources or {}\nChaosPoi.markSources.tales = T.npcMarks\n'
                 '-- ChaosPoi.markSources.nope = in a comment\n')
    check(C.registered(os.path.join(d, 'scripts')) == {'tales': ['x.lua']}, 'registrations read, comments skipped')

check(C.main() == 0, 'the repository passes')
if failures:
    print('check_quest_npcs_test: %d failed' % failures)
    sys.exit(1)
print('check_quest_npcs_test: OK')
