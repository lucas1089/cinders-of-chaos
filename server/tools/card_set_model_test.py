#!/usr/bin/env python3
"""Tests of card_set_model.py (O453): the parsers, the value of a build on synthetic shares, the check on synthetic changes.
usage: python3 -I server/tools/card_set_model_test.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_set_model as M  # noqa: E402

fails = 0


def ok(cond, msg):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + msg)


cfg = M.load_config()
ok(len(cfg['families']) == 11, '11 convert lines (%d)' % len(cfg['families']))
# O473 (2026-11-10): the cap is 4 raw percent of the one additive damage pool (damage_pool_config.lua sources.cardSets), was 6
ok(cfg['need'] == 3 and cfg['cap'] == 4, 'a set is 3 cards, the damage part cap is 4 (a raw pool percent)')
ok(set(cfg['sets']) == {'fire', 'earth', 'death', 'holy', 'energy'}, 'five sets: %s' % sorted(cfg['sets']))
ok({r['kind'] for r in cfg['sets'].values()} == {'damage', 'poison', 'leech', 'heal', 'slow'}, 'five kinds, one each')
for el, row in cfg['sets'].items():
    if row['kind'] in ('damage', 'poison'):
        ok(0 < row['pct'] <= cfg['cap'], '%s: the damage part is in (0, cap]' % el)
for fam in cfg['families']:
    ok(len(fam['elements']) == 4 and fam['spell'] in cfg['lines'] and fam['spells'][0] == fam['spell'],
       '%s: four elements, a class list, its own name first' % fam['spell'])
ok(cfg['lines']['Reaping Gyre'] == ['Warrior', 'Juggernaut', 'Berserker'], 'the lines of Reaping Gyre')
ok(len(cfg['lines']['Frostfall Rune']) == 21, 'every class casts the Frostfall Rune')
ok(cfg['families'][1]['spells'] == ['Rime Bloom', 'Marrow Bolt', 'Soulrend Beam', 'Phantom Needles'], 'a line with three more spells (O691: Phantom Needles)')
ok('Razor Rain' in [f for f in cfg['families'] if f['spell'] == 'Frozen Crypt'][0]['spells'], 'O691: the Thief line spell on Frozen Crypt')
ok('Illusionist' in cfg['lines']['Rime Bloom'] and 'Samurai' in cfg['lines']['Frozen Crypt'], 'O691: the class lists follow')

data = M.spell_data()
ok(data['Doomtide'][0] == 'fire' and data['Reaping Gyre'][0] == 'physical' and 5 in data['Doomtide'][1], 'spell elements and vocations')
mult, n = M.resistances()
ok(n > 50 and set(mult) == set((M.PHYS,) + M.ELEMENTS), 'the resistance table covers every element (%d files)' % n)
ok(all(0.5 < v <= 1.2 for v in mult.values()), 'the multipliers are plausible')

# the value of a build on made-up shares: a physical spell with half of the damage moved to Fire loses what Fire resists more
M.SPELLS_NAT.clear()
M.SPELLS_NAT.update({'Reaping Gyre': 'physical', 'Earthbreaker': 'physical'})
shares = {'Reaping Gyre': (0.5, 0.4), 'Earthbreaker': (0.5, 0.6)}
fake = {e: 1.0 for e in (M.PHYS,) + M.ELEMENTS}
fake['fire'] = 0.9
zero = [0.0, 0.0]
v = M.value('Warrior', cfg, fake, shares, {}, zero)
ok(v == [0.0, 0.0], 'no card: no change')
v = M.value('Warrior', cfg, fake, shares, {'Reaping Gyre': 'fire'}, zero)
ok(abs(v[0] - 0.5 * (0.9 - 1)) < 1e-9 and abs(v[1] - 0.4 * (0.9 - 1)) < 1e-9, 'a line to Fire: the share x the change of the multiplier')
v = M.value('Warrior', cfg, fake, shares, {'Reaping Gyre': 'fire', 'Earthbreaker': 'fire'}, zero, 'fire')
ok(abs(v[0] - (-0.1 + 0.014 * 1.0)) < 1e-9, 'a Fire set: the whole damage is Fire, +1.4%% of it (O982: 3.5 before, O475: 4) on top of the loss: %s' % (v,))
v = M.value('Warrior', cfg, fake, shares, {'Reaping Gyre': 'fire', 'Earthbreaker': 'fire'}, zero, 'death')
ok(abs(v[0] - (-0.1)) < 1e-9, 'a Death set has no damage part: only the loss')
v = M.value('Warrior', cfg, fake, shares, {}, [0.1, 0.2])
ok(v == [0.1, 0.2], 'the extras (legendary, utility) are added')

# the shipped state passes; the check fires on synthetic changes
rows, mult, n = M.class_rows()
ok(len(rows) == 21, '21 classes')
ok(M.problems(rows, mult) == [], 'the shipped state passes: %s' % M.problems(rows, mult)[:3])
for r in rows:
    ok(r['mixed'] is not None and r['set'] is not None, '%s: both builds found' % r['class'])
    ok(r['legendary'][0] > 0.02 and r['legendary'][1] > 0.02, '%s: a legendary card is worth over 2%%' % r['class'])
    ok(abs(r['cap'][0] - 0.04 * r['dps'][0]) < 1e-6, '%s: the worst case is 4%% of the damage per second' % r['class'])
    for i in (0, 1):
        ok(abs((1 + r['set']['v'][i]) / (1 + r['mixed']['v'][i]) - 1) <= M.TOLERANCE, '%s: the set is within 10%% of the mixed build' % r['class'])
    ok(r['set']['cards'] >= 3 or r['set']['element'] is None, '%s: a set takes 3 cards or more' % r['class'])
# O691: every class reaches the set of two elements or more, and none of them leads the best mixed build by 0.5 points
for r in rows:
    ok(len(r['sets']) >= M.MIN_SET_ELEMENTS, '%s reaches %d sets (%s)' % (r['class'], len(r['sets']), ', '.join(sorted(r['sets']))))
    for el, b in r['sets'].items():
        for i in (0, 1):
            ok((1 + b['v'][i]) / (1 + r['mixed']['v'][i]) - 1 <= M.AHEAD, '%s: the %s set does not lead (%d)' % (r['class'], el, i))
reached = {r['class']: set(r['sets']) for r in rows}
ok(reached['Illusionist'] == {'fire', 'holy', 'death', 'energy'}, 'Illusionist: four sets (%s)' % sorted(reached['Illusionist']))
ok(reached['Thief'] == reached['Ninja'] == reached['Samurai'] == {'fire', 'holy', 'death', 'energy'}, 'the Thief line: four sets')
ok(reached['Warrior'] == {'earth', 'death'} and reached['Monk'] == {'fire', 'death'}, 'the Warrior and Monk lines: two sets each')
ok(M.MAX_PART == 4.0 and cfg['cap'] <= M.MAX_PART, 'damagePartMax at most 4')
ok(rows[0]['class'] == 'Warrior' and rows[0]['line'] == 'Warrior', 'the order of the classes')
# every class line has a class whose set is no better than the best mixed build
ok(len({r['line'] for r in rows if r['set']['v'][0] <= r['mixed']['v'][0] + 1e-9}) >= 3, 'three class lines have a set that costs something or nothing')

orig = M.load_config


def with_pct(fire, earth):
    def patched(path=M.CONFIG):
        c = orig(path)
        c['sets']['fire']['pct'] = fire
        c['sets']['earth']['pct'] = earth
        return c
    return patched


M.load_config = with_pct(12, 12)
rows2, mult2, _ = M.class_rows()
bad = M.problems(rows2, mult2)
ok(any('above the cap' in b for b in bad), 'a damage part of 12% is above the cap')
ok(any('strictly better' in b or 'lower it' in b for b in bad), 'a damage part of 12% puts a set ahead: lower it')
M.load_config = with_pct(1.2, 1.2)  # O982: the Mystic's fire set leads its mixed build by 0.47 points at 1.5
rows3, mult3, _ = M.class_rows()
ok(M.problems(rows3, mult3) == [], 'a smaller damage part passes')
M.load_config = orig


def without_class(spell_names, cls):
    def patched(path=M.CONFIG):
        c = orig(path)
        for n in spell_names:
            c['lines'][n] = [x for x in c['lines'][n] if x != cls]
        return c
    return patched


# O691: take the Illusionist's 4th line away again (Rime Bloom): it reaches Death only, the check names it
M.load_config = without_class(['Rime Bloom'], 'Illusionist')
rows4, mult4, _ = M.class_rows()
bad4 = M.problems(rows4, mult4)
ok(any(b.startswith('Illusionist reaches') for b in bad4), 'a class with one set is a problem: %s' % bad4[:2])
M.load_config = orig


def with_cap(cap):
    def patched(path=M.CONFIG):
        c = orig(path)
        c['cap'] = cap
        return c
    return patched


M.load_config = with_cap(6.0)
rows5, mult5, _ = M.class_rows()
ok(any('damagePartMax' in b for b in M.problems(rows5, mult5)), 'a damage part cap above 4 is a problem')
M.load_config = orig
ok('| Illusionist | 4 | 4 |' in M.sets_table(rows), 'the table of every reachable set')

# O873 item 11: the sets of the elements within 10% of each other in value (damage x survival^0.5)


class FakeBuild(object):
    dps5, health, pool, taken, heal = 1000.0, 5000.0, 5000.0, 400.0, 400.0

    def surv(self, taken=1.0, pool=1.0, heal=0.0, heal_taken=1.0, extra_taken=0.0):
        dmg = self.taken * taken + extra_taken
        burst = (self.pool * pool / dmg) / (self.pool / self.taken)
        sustain = ((self.heal * heal_taken + heal) / dmg) / (self.heal / self.taken)
        return (burst * sustain) ** 0.5


fb = FakeBuild()
ok(M.bonus_survival(fb, {'kind': 'damage', 'pct': 3.5}) == 1.0, 'a damage set gives no survival')
ok(abs(M.bonus_survival(fb, {'kind': 'leech', 'pct': 1.5}) - (1 + 15 / 400.0) ** 0.5) < 1e-9, 'the leech heals pct of the pack damage')
ok(abs(M.bonus_survival(fb, {'kind': 'heal', 'pct': 0.5, 'cooldownMs': 3000}) - (1 + 25 / 3.0 / 400) ** 0.5) < 1e-9,
   'the heal: pct of the health once a cooldown')
slow = 1 - 0.15 * M.SLOW_CHASE
ok(abs(M.bonus_survival(fb, {'kind': 'slow', 'percent': 15}) - 1 / slow) < 1e-9, 'the slow cuts the chase share of the damage taken')
worth = M.set_worth(rows)
ok(len(worth) == 21 and all(set(worth[r['class']]) == set(r['sets']) for r in rows), 'every reachable set is valued')
ok(M.element_problems(worth) == [], 'the shipped sets are within 10%% of each other: %s' % M.element_problems(worth)[:2])
means = M.element_means(worth)
ok(set(means) == {'fire', 'earth', 'death', 'holy', 'energy'}, 'a mean for every element: %s' % sorted(means))
ok(max(means.values()) / min(means.values()) - 1 <= M.ELEMENT_BAND, 'the element means within the band')
skew = {'Warrior': {'earth': {'d': 1.0, 's': 1.0, 'value': 1.0}, 'death': {'d': 1.0, 's': 1.3, 'value': 1.3 ** 0.5}}}
ok(any('Warrior: the death set' in b for b in M.element_problems(skew)), 'a class whose sets are 14% apart fails')
ok(any('mean value' in b for b in M.element_problems(skew)), 'elements whose means are 14% apart fail')
ok('Mean value per element' in M.elements_table(worth), 'the --elements table')

print('card_set_model_test: %s' % ('ok' if not fails else '%d failures' % fails))
sys.exit(1 if fails else 0)
