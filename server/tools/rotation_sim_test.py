#!/usr/bin/env python3
"""Rotations of at most 5 spells (server/tools/rotation_sim.py; server/data/spells/README.md "Rotations").

usage: python3 -I server/tools/rotation_sim_test.py

- every class and ascension at the level bands 15 / 30 / 60 / 100 / 300 / 600 / 1000 and at every level where its
  preset changes: a best set of at most 5 attack spells (the 2.0 s rule was removed, owner 2026-10-17: the order is area
  spells first, then single target, longest cooldown first);
- the snares (utility) are in no set and no preset;
- the simulator: a lone 2 s filler casts every 2 s, a 4 s spell alone leaves 4 s, a 4 s group cooldown or a shared
  secondary group leaves a window, a cast time inside the group cooldown does not;
- the data: rotation_model.csv has a row for every attack spell, stock_spells.csv carries every row of
  spell_timings.csv (patch_spell_timings.py) and patch_spell_timings.py does what the csv says (synthetic spells.xml);
- Radiant Smite's class scale is read from templar_aura_core.lua, Shuriken Toss's from shuriken_toss.lua;
- the mana runway: every class has an attack spell at level 8 and its best set runs 15 s on a full mana pool (vocation
  regeneration only) at every band and preset level up to 1000 (rotation_sim.py --mana; fixed spell costs, 2026-10-21),
  and no spell's fixed cost is above a class's pool at the spell's level (cost_fits); the mana flow curve is read;
- the client's autorotation_data.lua is up to date (--check).
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rotation_sim as R
import patch_spell_timings as P

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)


def spell(words, cd, gcd=2000, sec='', seccd=0, cast=0, dmg='100', t5=1, flags=''):
    return ({'id': 1, 'name': words, 'words': words, 'group': 'attack', 'level': 1, 'mana': 0, 'cooldown': cd,
             'groupcooldown': gcd, 'secondarygroup': sec, 'secondarygroupcooldown': seccd, 'params': False,
             'vocations': ['Mystic'], 'chaos': True, 'cast': cast},
            {'dmg': dmg, 't5': t5, 'flags': set(f for f in flags.split(';') if f)})


def gap_of(*defs):
    spells = [d[0] for d in defs]
    model = {d[0]['words']: d[1] for d in defs}
    return R.simulate(R.prepare(spells, model, 'Mystic', 300))[1]


# the simulator
check(gap_of(spell('a', 2000)) == 2.0, 'a 2 s filler: 2 s')
check(gap_of(spell('a', 4000)) == 4.0, 'a 4 s spell alone: 4 s')
check(gap_of(spell('a', 4000), spell('b', 2000)) == 2.0, 'the filler covers the 4 s spell')
check(gap_of(spell('a', 30000, gcd=4000, dmg='999'), spell('b', 2000)) == 4.0, 'a 4 s group lock: 4 s')
check(gap_of(spell('a', 12000, gcd=12000, dmg='999'), spell('b', 2000)) == 12.0, 'the old Sunder Guard: 12 s')
check(gap_of(spell('a', 8000, sec='special', seccd=8000), spell('b', 8000, sec='special', seccd=8000)) == 8.0,
      'one secondary group: 8 s')
check(gap_of(spell('a', 20000, cast=1500, dmg='999'), spell('b', 2000)) == 2.0, 'a 1.5 s cast fits in 2 s')
check(gap_of(spell('a', 20000, cast=2500, dmg='999'), spell('b', 2000)) == 2.5, 'a 2.5 s cast holds the next')

# the data
spells, model = R.load_all()
check(all(s['words'] in model for s in spells if s['group'] == 'attack'), 'a model row for every attack spell')
stock = {s['name']: s for s in spells if not s['chaos']}
import patch_spell_cap as C  # the cap retires some stock spells: a timings row of a retired spell has no stock_spells.csv row (O455: Radiant Shard)
retired = {name for _, name, keep in C.CAP.values() if not keep}
for row in P.load():
    s = stock.get(row['name'])
    check(s is not None or row['name'] in retired, 'stock_spells.csv has %s' % row['name'])
    for a in ('cooldown', 'groupcooldown', 'secondarygroupcooldown', 'level', 'mana'):
        if s and (row.get(a) or '').strip():
            check(s[a] == int(row[a]), 'stock_spells.csv %s %s = spell_timings.csv' % (row['name'], a))
check(R.smite_scale() == {23: 0.56, 24: 0.69, 25: 0.56}, 'Radiant Smite scales from templar_aura_core.lua')
smite = [s for s in spells if s['words'] == 'kah sol dyr'][0]
check(smite['cooldown'] == 2000, 'Radiant Smite cooldown 2 s')
check(R.toss_scales() == ({11: 1.33, 12: 1.62, 13: 1.5}, {12: (180, 1.33), 13: (120, 1.33)}, 1.33),
      'Shuriken Toss scales from shuriken_toss.lua')
check(R.toss_for('Ninja', 179) == 1.33 and R.toss_for('Ninja', 180) == 1.62 and R.toss_for('Samurai', 120) == 1.5,
      'Shuriken Toss early scales')
toss = [s for s in spells if s['words'] == 'kah shur'][0]
check(toss['cooldown'] == 2000, 'Shuriken Toss cooldown 2 s')
utility = {w for w, m in model.items() if 'utility' in m['flags']}
check(utility == {'drai snar', 'kah snar'}, 'the snares are utility spells')

# patch_spell_timings.py on a synthetic spells.xml: the attributes change once, the Chaos block never
xml = ('<spells>\n<instant group="attack" name="Sunder Guard" words="kah gro" cooldown="12000" groupcooldown="12000" '
       'script="attack/expose_weakness.lua"></instant>\n'
       '<!-- BEGIN chaos spells -->\n<instant group="attack" name="X" groupcooldown="12000" '
       'script="attack/expose_weakness.lua"></instant>\n<!-- END chaos spells -->\n</spells>\n')
rows = [{'script': 'attack/expose_weakness.lua', 'name': 'Sunder Guard', 'cooldown': '', 'groupcooldown': '2000',
         'secondarygroup': '', 'secondarygroupcooldown': ''}]
new, changes, missing = P.patch_text(xml, rows)
check('groupcooldown="2000"' in new.split('BEGIN')[0], 'patched outside the Chaos block')
check('name="X" groupcooldown="12000"' in new, 'the Chaos block untouched')
check(len(changes) == 1 and not missing, 'one change')
check(P.patch_text(new, rows)[1] == [], 'idempotent')
check(P.patch_text(xml.replace('expose_weakness', 'other'), rows)[2] == ['attack/expose_weakness.lua'],
      'a missing script is reported')

# the mana runway (owner debug items 44 and 45): every class has an attack spell at the start level 8, and every class's best
# set runs MANA_RUNWAY seconds from a full pool at every band and preset level up to MANA_MAX_LEVEL
for cls, _, _ in R.CLASSES:
    first = min(s['level'] for s in spells if s['group'] == 'attack' and cls in s['vocations'] and
                not model[s['words']]['flags'] & set(R.NO_PRESET))
    check(first <= 8, '%s has an attack spell at level 8 (first at %d)' % (cls, first))
    for lv in R.mana_levels(spells, model, cls):
        r = R.mana_runway(spells, model, cls, lv)
        check(r is not None, '%s %d: a mana runway' % (cls, lv))
        if r:
            check(r[0] >= R.MANA_RUNWAY, '%s %d: the best set runs %.1f s on a full pool, under %.0f s (%s)' % (
                cls, lv, r[0], R.MANA_RUNWAY, ' > '.join('%s %d' % c for c in r[4])))
# synthetic pool: 100 mana, 10 regeneration a second is not asserted here; the pool and regeneration come from the data
check(R.mana_pool('Warrior', 8) == 70 and R.mana_pool('Mystic', 8) == 300, 'mana pool at level 8 = start_stats.lua')
check(abs(R.mana_stats()['Warrior'][2] - 5 / 6.0) < 1e-9 and R.mana_stats()['Elementalist'][2] == 5.0,
      'regeneration = gainmanaamount / gainmanaticks')
check(R.MANA_MAX_LEVEL >= 1000 and 1000 in R.mana_levels(spells, model, 'Warrior'), 'the runway is checked up to 1000')
check(not R.cost_fits(), 'every fixed cost fits its classes\' pools: %s' % R.cost_fits()[:3])
check(R.cost_fits([{'name': 'X', 'vocations': ['Warrior'], 'level': 8, 'mana': 71}]) == [('X', 'Warrior', 8, 71, 70)],
      'cost_fits: a cost above the pool is caught')
check(R.flow_regen(99) == 0 and R.flow_regen(100) == 4 and R.flow_regen(1000) == 60 and R.flow_regen(200) == 14,
      'the level regeneration of mana_flow_config.lua')
check(R.shadow_mend_cfg()['mana'] > 0 and R.shadow_mend_rate(300, 30)[2] == R.shadow_mend_rate(1000, 40)[2],
      'Shadow Mend costs the same fixed mana at every level')

# every class and ascension at every band and every preset level: at most 5 spells, never a snare
for cls, _, _ in R.CLASSES:
    for lv in sorted(set(R.BANDS) | set(R.breakpoints(spells, model, cls))):
        best = R.analyse(spells, model, cls, lv)['best']
        check(best is not None or lv < 100, '%s %d has attack spells' % (cls, lv))
        if best:
            check(len(best['spells']) <= R.MAX_SPELLS, '%s %d: at most 5 spells' % (cls, lv))
            check(not {s.words for s in best['spells']} & utility, '%s %d: no snare in the set' % (cls, lv))

# the cooldown ladder (owner 2026-10-20; O176, owner 2026-10-24: the strongest rungs one second apart instead of two): every
# attack spell's cooldown is the cooldown of its rung (2, 4, 6, 8, 8, 10, 10, 12, 12, 14 s; even numbers
# since O1198, so a cooldown ends with the group cooldown), the group cooldown 2 s, and every class's
# first (level 8) spell is 2 s; a class's cooldowns rise with the rung and none is under the 2 s attack group cooldown
check(R.LADDER_COOLDOWNS == (2000, 4000, 6000, 8000, 8000, 10000, 10000, 12000, 12000, 14000), 'the ladder: 2, 4, 6, 8, 8 ... 14 s')
check(all(c % 2000 == 0 for c in R.LADDER_COOLDOWNS + (R.QUEST_COOLDOWN,)), 'every rung is a whole number of group cooldowns (O1198)')
check(all(a <= b for a, b in zip(R.LADDER_COOLDOWNS, R.LADDER_COOLDOWNS[1:])) and R.LADDER_COOLDOWNS[0] >= int(R.GCD * 1000),
      'the ladder never falls and starts at the attack group cooldown')
final, per_class, _ = R.ladder(spells, model)
ULT = {s['name'] for s in spells if s.get('ultimate') and not s.get('new')}
check(len(ULT) == 7, 'seven ultimates (one per class line)')
for s in spells:
    if s['group'] == 'attack' and s.get('new'):
        # O982: a new spell of the class blocks sits on its slot's fixed rung (A5: the 45 s ultimate, no rung)
        check(s['ultimate'] == (s['new'] == 'A5'), '%s: only the A5 is an ultimate' % s['name'])
        check(s['cooldown'] == R.NEW_RUNGS[s['new']], '%s: the fixed rung of %s' % (s['name'], s['new']))
        check((s['name'] in final) == (s['new'] != 'A5'), '%s: A1-A4 in the ladder result, the A5 not' % s['name'])
        check(s['groupcooldown'] == 2000, '%s: group cooldown 2 s' % s['name'])
    elif s['group'] == 'attack' and s['name'] in ULT:
        # an ultimate has no rung: a fixed cooldown of 35 to 50 s, at level 1200, taught by its quest
        check(s['name'] not in final, '%s: no ladder rung' % s['name'])
        check(R.ULT_COOLDOWN[0] <= s['cooldown'] <= R.ULT_COOLDOWN[1], '%s: cooldown 35 to 50 s' % s['name'])
        check(s['level'] == R.ULT_LEVEL and s['quest'], '%s: level 1200 and a quest spell' % s['name'])
        check(s['groupcooldown'] == 2000, '%s: group cooldown 2 s' % s['name'])
    elif s['group'] == 'attack':
        check(s['cooldown'] == final[s['name']], '%s: cooldown %d, the ladder %d' % (s['name'], s['cooldown'],
                                                                                    final[s['name']]))
        check(s['groupcooldown'] == 2000, '%s: group cooldown 2 s' % s['name'])
# O982: the fixed rungs of the new spells (new_spells_config.lua RUNGS) and their place: no new spell is ranked, so a
# synthetic block moves no old cooldown
check(R.NEW_RUNGS == {'A1': 4000, 'A2': 8000, 'A3': 10000, 'A4': 12000, 'A5': 45000}, 'the fixed rungs 4, 8, 10, 12 and 45 s')
check(R.ULT_COOLDOWN[0] <= R.NEW_RUNGS['A5'] <= R.ULT_COOLDOWN[1], 'the A5 rung is an ultimate cooldown')
_syn = [dict(s) for s in spells]
for _i, _slot in enumerate(('A1', 'A2', 'A3', 'A4', 'A5')):
    _syn.append({'id': 256 + _i, 'name': 'Synthetic %s' % _slot, 'words': _syn[0]['words'], 'group': 'attack', 'level': 12,
                 'cooldown': R.NEW_RUNGS[_slot], 'groupcooldown': 2000, 'vocations': ['Warrior', 'Juggernaut', 'Berserker'],
                 'quest': False, 'new': _slot, 'ultimate': _slot == 'A5', 'chaos': True})
_final2, _per2, _ = R.ladder(_syn, model)
check(all(_final2[n] == c for n, c in final.items()), 'a synthetic Warrior block moves no old cooldown')
check(_per2 == per_class, 'and no old rung')
check(_final2['Synthetic A3'] == 10000 and 'Synthetic A5' not in _final2, 'the block on its fixed rungs, the A5 out')
for cls, rows in per_class.items():
    check(final[rows[0][0]] == 2000, '%s: the first spell %s is 2 s' % (cls, rows[0][0]))
    # the line spell quest attacks come last whatever they deal, all at QUEST_COOLDOWN
    ranked = [r for r in rows if final[r[0]] != R.QUEST_COOLDOWN or r[0] not in {s['name'] for s in spells if s.get('quest')}]
    check(all(ranked[i][2] <= ranked[i + 1][2] for i in range(1, len(ranked) - 1)), '%s: weakest to strongest' % cls)
    check(all(final[r[0]] == R.QUEST_COOLDOWN for r in rows if r[0] in {s['name'] for s in spells if s.get('quest')} - ULT),
          '%s: its quest spell is at %d ms' % (cls, R.QUEST_COOLDOWN))

# the ultimates (owner 2026-10-28: exempt from the 5-spell cap): in no set, no preset, on top of the best set of a character with
# the quests; the baseline (quest 0, what every balance model measures) has no quest spell at all
QUEST = {s['name'] for s in spells if s.get('quest')}
NEW_A5 = {s['name'] for s in spells if s.get('new') == 'A5'}
check(len(QUEST) == 14, 'fourteen quest spells (7 attacks, 7 ultimates)')
for cls, _, _ in R.CLASSES:
    pool = R.prepare(R.class_spells(spells, cls, 1200), model, cls, 1200)
    check(not any(p.name in ULT for p in pool), '%s: the ultimate is not in the pool of the sets' % cls)
    ults = R.prepare(R.class_spells(spells, cls, 1200), model, cls, 1200, True)
    # O982: a class with a new A5 has more than one ultimate: the line quest one and the A5s of the blocks 256-444
    check(sum(1 for p in ults if p.name in ULT) == 1 and all(p.name in ULT or 256 <= p.id <= 444 for p in ults),
          '%s: one line quest ultimate, any other is a new A5' % cls)
    base = R.analyse(spells, model, cls, 1200)['best']
    check(not any(p.name in QUEST for p in base['spells']) and base['ult1'] == 0 and base['dps1'] == base['base1'],
          '%s: the baseline set has no quest spell' % cls)
    full = R.analyse(spells, model, cls, 1200, 3)['best']
    check(len(full['spells']) <= R.MAX_SPELLS and not any(p.name in ULT for p in full['spells']), '%s: 5 spells and no ultimate among them' % cls)
    check(full['ult1'] > 0 and full['dps1'] == full['base1'] + full['ult1'], '%s: the ultimate adds to the damage per second' % cls)
    low = R.analyse(spells, model, cls, 1199, 3)['best']
    check(low['ult1'] == 0 and low['dps1'] == low['base1'], '%s: no ultimate at level 1199' % cls)
    one = R.analyse(spells, model, cls, 1200, 1)['best']
    check(one['ult1'] == 0 and R.score(one['dps1'], one['dps5']) >= R.score(base['dps1'], base['dps5']) - 1e-9,
          '%s: the level 500 attack never lowers the set' % cls)
    check(R.score(full['dps1'], full['dps5']) >= R.score(one['dps1'], one['dps5']) - 1e-9, '%s: the ultimate never lowers it either' % cls)
    q1, q3 = R.quest_gain(spells, model, cls, 1200)
    check(R.Q3_GAIN[0] <= q3 <= R.Q3_GAIN[1], '%s: the ultimate adds %.1f%% at level 1200' % (cls, 100 * q3))
check(R.quest_bad(spells, model) == [], 'the quest gains are in bounds: %s' % R.quest_bad(spells, model)[:3])
sc = R.quest_scales()
check(set(sc) == QUEST, 'quest_spell_scale_config.lua lists exactly the 14 quest spells')
def _vals(f):
    return [v for _, v in f] if isinstance(f, list) else [f]
check(all(0.1 <= v <= 2.0 for row in sc.values() for f in row.values() for v in _vals(f)) and all(len(row) == 3 for row in sc.values()),
      'every quest spell has a factor (0.1 to 2) for its three classes (a number or a curve)')
check(isinstance(sc['Soulflay Wave']['Bone Lord'], list) and isinstance(sc['Moonshard Rain']['Beastmaster'], list),
      'the Bone Lord and the Beastmaster have a factor curve (class identity pass 2026-10-28)')
curve = sc['Soulflay Wave']['Necromancer']
check(R.quest_factor('Soulflay Wave', 'Necromancer', curve[0][0] - 100) == curve[0][1] and
      R.quest_factor('Soulflay Wave', 'Necromancer', curve[-1][0] + 500) == curve[-1][1] and
      abs(R.quest_factor('Soulflay Wave', 'Necromancer', (curve[0][0] + curve[1][0]) / 2) - (curve[0][1] + curve[1][1]) / 2) < 1e-9,
      'a factor curve is flat outside its points and linear between them')
check(R.quest_factor('Funeral of Kings', 'Lich', 900) == sc['Funeral of Kings']['Lich'] and R.quest_factor('Keepfall', 'Mystic', 900) == 1.0,
      'a number is the factor at every level, a class that lacks the spell has 1')
for cls, _, _ in R.CLASSES:
    q1, q3 = R.quest_gain(spells, model, cls, 1200)
    check(R.Q_BOTH[0] <= q1 + q3 <= R.Q_BOTH[1] and R.Q1_EDGE[0] <= q1 <= R.Q1_EDGE[1],
          '%s: both quests add %.1f%% at level 1200, the attack %.1f%%' % (cls, 100 * (q1 + q3), 100 * q1))
# the net gain: the cast takes one attack group cooldown from the set
u = R.with_ultimates({'dps1': 100.0, 'dps5': 100.0}, [type('U', (), {'dmg': 1000.0, 'dmg5': 1000.0, 'cd': 40.0, 'chi': False})()])
check(abs(u['ult1'] - (1000 - 2 * 100) / 40.0) < 1e-9, 'the ultimate adds (hit - 2 s of the set) / cooldown')
check(R.with_ultimates(None, []) is None, 'no set, no ultimate')

# the class spell factor (spell_factor_config.lua): read from the server's table, applied to every spell of the class
check(R.spell_factors() == {1: 0.99, 3: 0.692, 4: 0.99, 5: 0.665, 7: 0.642, 8: 1.05, 10: 0.734, 11: 0.762, 12: 0.841, 13: 0.83, 14: 0.99,
                            15: 1.079, 17: 0.786, 18: 0.781, 19: 0.896, 20: 0.67, 21: 0.76, 22: 0.656, 23: 0.589, 24: 0.732, 25: 0.598},
      'the class spell factors (the end of each curve) of spell_factor_config.lua')
check(R.spell_factor('Mystic') == 0.99 and R.spell_factor('Templar') == 0.589, 'every class has a factor since O176 (the Mystic and the Elementalist got a curve)')
check(R.spell_factor('Thief', 300) == 0.796 and R.spell_factor('Ninja', 300) == 0.661 and R.spell_factor('Samurai', 1000) == 0.83,
      'the Thief line has a curve since C2 (2026-10-24; refitted in O982 with the Thief line spells)')
check(R.spell_factor('Templar', 300) == 0.528 and R.spell_factor('Templar', 5000) == 0.589, 'the level curve (O136)')
check(abs(R.spell_factor('Templar', 35) - (0.533 + 5 / 9.0 * (0.862 - 0.533))) < 1e-9 and R.spell_factor('Templar', 1) == 0.532,
      'the curve is linear between points')
smite = [s for s in spells if s['name'] == 'Radiant Smite']
t = R.prepare(smite, model, 'Templar', 300)[0].dmg
w = R.evaluate(model[smite[0]['words']]['dmg'], R.stats('Templar', 300))
own = 0.528 * R.interp(R.cooldown_curves()[R.VOC['Templar']], 300)   # O1198: and the class's curve of the even cooldowns
check(abs(t - own * w) < 1e-6, 'Templar 300: Radiant Smite x%.3f in the simulation (%.1f, %.1f)' % (own, t, w))

# the rotation variants (O446): single, pack and mines next to the default, which never moves
check(R.mine_classes(spells) == ['Ranger', 'Deadeye', 'Beastmaster', 'Thief', 'Ninja', 'Samurai'],
      'Seeker Mine: the Ranger line and the Thief line hold it, nobody else')
mc = R.mine_cfg()
check(mc['armMs'] == 800 and mc['fuseMs'] == 8000 and mc['cap'] == 5 and mc['maxTargets'] == 8 and mc['damageFactor'] == 1.15,
      'the mine numbers are read from snares_config.lua: %s' % mc)
mine_row = [s for s in spells if s['words'] == R.MINE_WORDS][0]
live, life = R.mine_rhythm(mine_row['cooldown'] / 1000.0)
check(abs(life - 8.8) < 1e-9 and live == 2 and live <= mc['cap'], 'a mine lives 8.8 s, two are out at a 6 s throw rate, the cap is 5')
check(model[R.MINE_WORDS]['t5'] <= mc['maxTargets'], 'a pack of the model fits a mine burst')
check(R.default_digest(spells, model) == R.read_digest(), 'the default block is what rotation_default_digest.txt holds')
saved_digest = R.read_digest
R.read_digest = lambda: '0' * 64
check(any('default rows' in b for b in R.variants_check(spells, model)), 'a moved default block is caught')
R.read_digest = saved_digest
bad = R.variants_check(spells, model)
check(bad == [], 'the variants keep their rules: %s' % bad[:3])
# the rules of the choice on synthetic sets: the cap, the price, the gain, the mine, the ties
def fake(ids, d1, d5, mine=False):
    return {'rot': [type('S', (), {'id': i, 'words': R.MINE_WORDS if mine and i == 100 else 'w%d' % i})() for i in ids],
            'gap': 2.0, 'd1': d1, 'd5': d5, 'run': 99.0, 'mine5': 0.0, 'mine': mine}
sets = [fake([1], 100, 100), fake([1, 2], 135, 80), fake([3], 160, 50), fake([4], 102, 50), fake([5], 120, 99),
        fake([6, 7], 80, 138), fake([6], 80, 138), fake([8], 80, 180), fake([100, 9], 90, 130, True), fake([100], 200, 150, True),
        fake([100, 10], 120, 104, True)]
found, both = R.choose_variants(sets, 100.0, 100.0, True)
check([s.id for s in found['single']['rot']] == [1, 2], 'single: +35% with a price (the +60% set is over the cap, +2% is no gain, a -1% price is none)')
check([s.id for s in found['pack']['rot']] == [6, 7], 'pack: +38%, a tie takes the bigger set')
check([s.id for s in found['mines']['rot']] == [100, 10], 'mines: the best score under the cap on both counts')
check(both is not None and [s.id for s in both['rot']] == [100], 'a set better on both counts is a finding (the one furthest above on its weaker count)')
found, both = R.choose_variants(sets[:1], 100.0, 100.0, False)
check(found == {'single': None, 'pack': None} and both is None, 'the default alone: no variant, no finding')
check(R.VAR_MAX_GAIN == 0.40 and R.VAR_FLAG_GAIN == 0.25, 'the owner rule: +40% at most, flag above +25%')
pool4 = [p for p in R.prepare(R.class_spells(spells, 'Mystic', 300), model, 'Mystic', 300) if not p.keep][:4]
rows = list(R.all_sets(pool4))
check(len(rows) == 4 + 6 + 4 + 1 and all(len(r) <= R.MAX_SPELLS for r in rows), 'all_sets: every combination of 1 to 4 of 4 spells')
for cls, _, _ in R.CLASSES:
    for name, ents in R.variant_entries(spells, model, cls).items():
        for e in ents:
            check(R.variant_level(spells, model, cls, e['level'])['default'] is not None, '%s %s: a default at its level' % (cls, name))
            check(e['one'] <= 100 * R.VAR_MAX_GAIN + 1e-9 and e['five'] <= 100 * R.VAR_MAX_GAIN + 1e-9,
                  '%s %s %d: never above +40%%' % (cls, name, e['level']))

# the client data is up to date
text = R.client_data(spells, model)
check(open(R.CLIENT_DATA, encoding='utf-8').read() == text,
      'autorotation_data.lua up to date (python3 -I server/tools/rotation_sim.py --write)')

# O475: the typical character after the weapon growth is a switch, the default is the character before it
base_all = R.analyse(spells, model, 'Warrior', 1000)['all']['dps1']
with R.grown_stats():
    grown_all = R.analyse(spells, model, 'Warrior', 1000)['all']['dps1']
    caster = R.analyse(spells, model, 'Necromancer', 1000)['all']['dps1']
check(1.8 < grown_all / base_all < 2.3, 'a Warrior at 1000 deals x1.8 to x2.3 with the grown attack (%.2f)' % (grown_all / base_all))
check(R.analyse(spells, model, 'Warrior', 1000)['all']['dps1'] == base_all, 'the switch is off again after the block')
base_nec = R.analyse(spells, model, 'Necromancer', 1000)['all']['dps1']
check(abs(caster / base_nec - 2.20) < 0.01, 'a caster line gets W on its Chaos spells (x2.20 at 1000): %.3f' % (caster / base_nec))

# ---------------------------------------------------------------- O873: build diversity
# the class factors pinned to the ones before O873, bySpell off inside, both back after
now_mystic, now_by = R.spell_factor('Elementalist'), R.BY_SPELL
with R.pinned_class_factors():
    check(R.BY_SPELL is False, 'the pin turns bySpell off')
    check(R.spell_factor('Mystic') == 0.99 and R.spell_factor('Elementalist') == 0.64,
          'the pin reads spell_factor_before_o873.lua (Mystic 0.99, Elementalist 0.64)')
check(R.spell_factor('Elementalist') == now_mystic and now_mystic == 0.665 and R.BY_SPELL == now_by, 'the factors and bySpell are back after the pin')


class _S:
    def __init__(self, i):
        self.id = i


def _set(ids, d1, d5, element='fire', mine=False):
    return {'rot': [_S(i) for i in ids], 'd1': d1, 'd5': d5, 'element': element, 'mine': mine}


dflt = _set((1, 2, 3, 4, 5), 100.0, 100.0)
sets = [dflt,
        _set((1, 2, 3, 4, 6), 115.0, 80.0),               # single: +15% one target, -20% groups
        _set((1, 2, 3, 4, 7), 80.0, 115.0),               # pack
        _set((1, 2, 8, 9, 10), 95.0, 92.0, 'ice'),        # alt: another element, 0.94 of the score
        _set((1, 2, 3, 9, 10), 99.0, 99.0, 'fire'),       # same element, shares 3 spells
        _set((11, 12, 13, 14, 15), 70.0, 60.0, 'earth')]  # under ALT_MIN_SHARE
found, both = R.choose_variants(sets, 100.0, 100.0, False, default=dflt)
check([x.id for x in found['single']['rot']] == [1, 2, 3, 4, 6], 'single: the best one target set with its price')
check([x.id for x in found['pack']['rot']] == [1, 2, 3, 4, 7], 'pack: the best groups set with its price')
check(found['alt'] is not None and found['alt']['element'] == 'ice' and found['alt']['kind'] == 'element',
      'alt: another element first, kind element')
check('alt2' not in found or found['alt2'] is None, 'no alt2 when single, pack and alt make 4 rotations')
check(both is None, 'no set better on both counts')
# with no single and no pack the alt2 fills the third rotation
found2, _ = R.choose_variants([dflt, sets[3], sets[4]], 100.0, 100.0, False, default=dflt)
check(found2['alt']['element'] == 'ice', 'alt: the ice set')
check(found2.get('alt2') is not None and [x.id for x in found2['alt2']['rot']] == [1, 2, 3, 9, 10] and found2['alt2']['kind'] == 'anchor',
      'alt2: the set on other anchors, kind anchor')
# the band caps hold a variant under the class band
found3, _ = R.choose_variants(sets, 100.0, 100.0, False, default=dflt, caps=(1.10, 1.10, 0.0, 0.0))
check(found3['single'] is None and found3['pack'] is None, 'a cap of +10% keeps out the +15% sets')
found4, _ = R.choose_variants(sets, 100.0, 100.0, False, default=dflt, caps=(9, 9, 0.96, 0.0))
check(found4['alt'] is None or found4['alt']['d1'] >= 96.0, 'the low cap keeps an alt over its floor on one target')
caps = R.band_caps('Warrior', 500)
check(len(caps) == 4 and caps[0] > 1.0 and caps[1] > 1.0 and caps[2] < 1.0 and caps[3] < 1.0,
      'band caps of the Warrior at 500: above and below the default (%s)' % (caps,))
check(R.band_caps('Warrior', 500) is caps, 'the caps are kept')
# the named rotations of the csv: 3+ a class at 500 and 1000, the best and the before rows
named = R.read_named()
check(named and list(named[0].keys()) == R.NAMED_HEADER, 'rotation_named.csv has its header')
for cls, _, _ in R.CLASSES:
    for lv in R.ROTATION_COUNT_LEVELS:
        rows = [r for r in named if r['class'] == cls and int(r['level']) == lv]
        n = len([r for r in rows if r['rotation'] in R.NAMED])
        check(n >= R.ROTATION_COUNT, '%s %d: %d named rotations in the csv' % (cls, lv, n))
        check(len([r for r in rows if r['rotation'] == 'best']) == 1 and len([r for r in rows if r['rotation'] == 'before']) == 1,
              '%s %d: one best and one before row' % (cls, lv))
check(R.named_text(named) == open(R.NAMED_CSV, encoding='utf-8').read(), 'named_text writes the file back byte for byte')

# O873 item 6: the rotation rites (rotation_rites_config.lua)
nums = R.rite_numbers()
check(nums['narrow'].get('cooldown') == 0.60 and nums['echo'].get('cooldown', 0) >= 1, 'rite numbers read from the config')
picks = R.config_picks()
check(len(picks) == len(R.CLASSES), 'a rites row for every class (%d)' % len(picks))
spells_r, model_r = R.load_all()
for cls, _, _ in R.CLASSES[:3]:
    triad, echo = R.rite_picks(spells_r, model_r, cls)
    check(len(triad) == 3 and echo is not None, '%s: a triad of 3 and an echo spell' % cls)
    check(picks[R.class_key(cls)]['triad'] == triad, '%s: the config triad is the rule\'s' % cls)
pool = R.analyse(spells_r, model_r, 'Warrior', 500)['pool']
pick = dict(picks['warrior'])
nar = R.rite_pool(pool, 'narrow', pick, nums['narrow'])
for p, q in zip(pool, nar):
    if p.id in pick['triad']:
        check(abs(q.cd - p.cd * 0.60) < 1e-9 and q.keep, 'Narrow: %s cooldown x0.60 and kept' % p.name)
    check(abs(q.dmg - p.dmg * pick['other']) < 1e-6, 'Narrow: %s x other' % p.name)
ech = R.rite_pool(pool, 'echo', pick, nums['echo'])
for p, q in zip(pool, ech):
    if p.id == pick['echo']:
        check(abs(q.dmg - p.dmg * (1 + pick['share'])) < 1e-6, 'Echoing: the echo spell hits harder')
    else:
        check(q.dmg == p.dmg and q.cd == p.cd, 'Echoing: %s untouched' % p.name)
check(pool[0].dmg == R.analyse(spells_r, model_r, 'Warrior', 500)['pool'][0].dmg, 'rite_pool leaves the analysed pool alone')
check(R.rites_problems(spells_r, model_r) == [], 'rotation_sim.py --rites --check passes')

# the batch sums (simulate_many, set_stats_many: numpy rows, cached timelines) give simulate() / set_stats() bit for bit
for cls in ('Monk', R.mine_classes(spells_r)[0]):
    bpool = R.variant_pool(spells_r, model_r, cls, 500, cls in R.mine_classes(spells_r))
    rots = list(R.all_sets(bpool))
    cost = {s['words']: s['mana'] for s in spells_r if cls in s['vocations'] and s['group'] == 'attack'}
    many, sims = R.set_stats_many(rots, bpool, cost, cls, 500), R.simulate_many(rots, bpool)
    R._TIMELINES.clear()
    one = []
    for rot in rots:
        el = {}
        one.append(R.set_stats(rot, cost, cls, 500, el) + (R.main_element(el),))
    check(many == one, '%s: set_stats_many is set_stats of every set (%d sets)' % (cls, len(rots)))
    check(sims == [R.simulate(rot)[1:] for rot in rots], '%s: simulate_many is simulate of every set' % cls)
    keep_np, R._np = R._np, None  # the path without numpy
    try:
        check(R.set_stats_many(rots, bpool, cost, cls, 500) == one, '%s: set_stats_many without numpy' % cls)
    finally:
        R._np = keep_np

if fails:
    for f in fails:
        print('FAIL ' + f)
    sys.exit(1)
print('rotation_sim_test: OK (%d classes x %d bands)' % (len(R.CLASSES), len(R.BANDS)))
