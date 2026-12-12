#!/usr/bin/env python3
"""python3 -I tools/ci/check_attack_counts_test.py: check_attack_counts.py on synthetic spell lists (a class short of
spells, a line out of step, a duplicate, an unknown vocation, healing not counted) and on the repository (passes)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_attack_counts as C  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        print('FAIL', what)
        fails += 1


CLASSES = [c for c, _, _ in C.R.CLASSES]


def full(n=2):
    """n attack spells per class, each spell listed for one class only"""
    return [{'name': '%s %d' % (c, i), 'group': 'attack', 'vocations': [c]} for c in CLASSES for i in range(n)]


ok(C.problems(full(2), 2) == [], 'an even list passes')
ok(len(CLASSES) == 21, 'twenty-one classes')

short = full(2)[:-1]
bad = C.problems(short, 2)
ok(len(bad) >= 2 and any('Sentinel has 1' in b for b in bad), 'a class one spell short is named: %s' % bad)
ok(any('templar line' in b.lower() for b in bad), 'and its line is named as out of step: %s' % bad)

extra = full(2) + [{'name': 'Extra', 'group': 'attack', 'vocations': ['Monk']}]
bad = C.problems(extra, 2)
ok(any('Monk has 3' in b for b in bad), 'a class with one spell too many fails')

heal = full(2) + [{'name': 'Mend', 'group': 'healing', 'vocations': CLASSES}]
ok(C.problems(heal, 2) == [], 'healing spells are not counted')

support = full(2) + [{'name': 'Haste', 'group': 'support', 'vocations': CLASSES}]
ok(C.problems(support, 2) == [], 'supports are not counted')

dup = full(2) + [{'name': 'Warrior 0', 'group': 'attack', 'vocations': ['Warrior']}]
ok(any('twice' in b for b in C.problems(dup, 2)), 'a spell listed twice for a class fails')

shared = [{'name': 'S%d' % i, 'group': 'attack', 'vocations': list(CLASSES)} for i in range(3)]
ok(C.problems(shared, 3) == [], 'a spell shared by every class counts once for each')

unknown = full(2) + [{'name': 'Odd', 'group': 'attack', 'vocations': ['Bard']}]
ok(any('unknown vocation Bard' in b for b in C.problems(unknown, 2)), 'an unknown vocation fails')

none = full(2) + [{'name': 'Orphan', 'group': 'attack', 'vocations': []}]
ok(any('no vocation' in b for b in C.problems(none, 2)), 'an attack spell with no class fails')

# the one named exception: the Beastmaster has one more; a second exception or a missing one fails
ok(set(C.EXCEPTIONS) == {'Beastmaster'} and C.EXCEPTIONS['Beastmaster'][0] == 14 and C.EXCEPTIONS['Beastmaster'][1],
   'exactly one named exception, the Beastmaster with 14 and a reason')
bm = [{'name': 'Mine', 'group': 'attack', 'vocations': ['Beastmaster']}]
ok(C.problems(full(13) + bm) == [], 'the Beastmaster with 14 passes')
ok(any('Beastmaster has 13' in b for b in C.problems(full(13))), 'the Beastmaster with 13 fails')
ok(any('Monk has 14' in b for b in C.problems(full(13) + bm + [{'name': 'X', 'group': 'attack', 'vocations': ['Monk']}])),
   'another class with 14 fails')
# O982: the new spell blocks (ids 256-444); a block is empty or holds its five attacks, the line follows
N = C.N
bm13 = full(13) + bm


def block(cls, kinds=('A1', 'A2', 'A3', 'A4', 'A5'), group='attack', vocs=None):
    meant = vocs if vocs is not None else [cls] + (
        [c for c, r in N.CFG['classes'].items() if r['line'] == cls and c != cls] if N.CFG['classes'][cls]['tier'] == 'start' else [])
    return [{'name': '%s %s' % (cls, k), 'id': N.id_of(cls, k), 'group': group, 'vocations': list(meant)} for k in kinds]


ok(C.problems(bm13 + block('Warrior')) == [], 'the Warrior block of five, listed for the line, passes (18 / 18 / 18)')
ok(C.problems(bm13 + block('Warrior') + block('Juggernaut')) == [], 'and the Juggernaut block on top (23)')
ok(C.problems(bm13 + block('Juggernaut')) == [], 'an ascension block before its line: 18 for that class only')
ok(any('Warrior block holds 4' in b for b in C.problems(bm13 + block('Warrior', ('A1', 'A2', 'A3', 'A4')))),
   'a partial block fails')
ok(any('not listed for Berserker' in b for b in C.problems(bm13 + block('Warrior', vocs=['Warrior', 'Juggernaut']))),
   'a starting block not listed for an ascension fails')
ok(any('listed for Berserker' in b for b in C.problems(bm13 + block('Juggernaut', vocs=['Juggernaut', 'Berserker']))),
   'an ascension block listed for its sibling fails')
ok(any('slot aura' in b for b in C.problems(bm13 + block('Warrior') + block('Warrior', ('aura',)))),
   'an attack spell in the aura slot fails')
ok(any('is an attack spell, not support' in b for b in C.problems(bm13 + block('Warrior', group='support'))),
   'a support in an attack slot fails')
ok(C.problems(bm13 + block('Warrior') + block('Warrior', ('aura', 'buff', 'debuff'), 'support') +
              block('Warrior', ('heal',), 'healing')) == [], 'the aura, buff, debuff and heal slots are not counted')
ok(any('needs 5' in b for b in C.problems(bm13 + block('Warrior'), complete=True)),
   'with --complete an empty block fails')
everything = list(bm13)
for cls in N.CFG['classes']:
    everything += block(cls)
ok(C.problems(everything, complete=True) == [], 'all 21 blocks full pass --complete (18 / 23)')
ok(len(C.counts(everything)['Berserker']) == 23 and len(C.counts(everything)['Ranger']) == 18 and
   len(C.counts(everything)['Beastmaster']) == 24, 'the counts are 18, 23 and the Beastmaster 24')
ok(C.main([]) == 0, 'the repository passes')

if fails:
    sys.exit(1)
print('check_attack_counts_test: ok')
