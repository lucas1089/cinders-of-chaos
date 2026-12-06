#!/usr/bin/env python3
"""Tests of keystone_model.py (O873 item 3): the numbers reader, the formulas on a synthetic build, the check on synthetic
rows, and the real table (every held keystone has a row, the check passes in both upgrade modes).
usage: python3 -I server/tools/keystone_model_test.py"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import keystone_model as M  # noqa: E402
import spell_upgrade_model as SU  # noqa: E402

fails = 0


def ok(cond, msg):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + msg)


def near(a, b, tol=1e-6):
    return abs(a - b) <= tol


# ---- the numbers reader
holds, nums = M.parse_numbers('hold\twarrior\tksCleavingArc\nhold\twarrior\tarRampage\nnum\tksCleavingArc\tpercent\t0.4\n'
                              'num\tksGraveCovenant\tclassMinionHit.bonelord\t0.2\nother line\n')
ok(holds == {'warrior': {'ksCleavingArc', 'arRampage'}}, 'hold lines: %s' % holds)
ok(nums['ksCleavingArc']['percent'] == 0.4 and nums['ksGraveCovenant']['classMinionHit.bonelord'] == 0.2, 'num lines')

cfg = M.load_config()
ok(cfg['levels'] == [500, 1000], 'levels 500 and 1000')
ok(near(cfg['band']['low'], -0.15) and near(cfg['band']['high'], 0.10), 'the band -15%..+10%')
ok(near(cfg['specialtyCap'], 0.40) and near(cfg['topRule'], 0.25), 'the owner cap +40%, the top rule +25%')

H, N = M.numbers()
ok(len(H) == 21, '21 classes hold keystones (%d)' % len(H))
ok({'ksCleavingArc', 'ksBulwark'} <= H['warrior'] and 'ksImmovable' not in H['warrior'], 'the Warrior holds the knight variants')
ok('ksImmovable' in H['juggernaut'] and 'ksArcaneEcho' in H['mystic'] and 'ksArcaneEcho' in H['elementalist'],
   'the variant keys: Juggernaut, sorcerer for Mystic and Elementalist')
ok('arOpenHand' not in H['monk'] and 'arStormstring' in H['ranger'] and 'arStormstring' not in H['thief'],
   'class lists of the archetypes')
ok(N['ksCleavingArc']['percent'] == 0.4 and N['ksRicochet']['bounces'] == 2, 'the cfg block of passivetree_keystones.lua')
ok(N['arCinderSigil']['otherDamage'] == 0.85, 'O873: Sigil of Cinders price 0.85')
ok(N['ksGraveCovenant']['classMinionHit.bonelord'] == 0.2, 'a nested number of class_tree.lua fx')
ok(N['arSnarewright']['otherDamage'] == 0.85 and N['arIronTithe']['self'] == 1.5, 'snares and vigils keystones')

# ---- the formulas on a synthetic build
surv = {'health': 10000.0, 'pool': 10000.0, 'damage': 1000.0, 'heal': 1500.0, 'dodge': 0.1}
pack = {'melee': 1500.0, 'meleeHits': 4.0}
b = M.Build('warrior', 500, 0.3, 0.1, 0.0, 3000.0, 8000.0, surv, pack)
a = dict(cfg['assume'])
ok(near(b.s1, 0.7) and near(b.s5, 0.9), 'spell share is the rest')
ok(near(b.d(True, fw=2.0), 1.1), 'a factor on the weapon part')
ok(near(b.surv(), 1.0), 'no change, survival 1')
ok(near(b.surv(taken=0.5), 2.0), 'half the damage taken: twice the burst and the sustain')
ok(near(b.surv(pool=1.21), 1.1), 'pool +21%: burst x1.21, survival x1.1')
ok(b.surv(heal_taken=0.7) < 1.0 < b.surv(heal=300.0), 'a healing price lowers it, own healing raises it')
d1, d5, s = M.formula('ksCleavingArc', N['ksCleavingArc'], b, a, {})
ok(d1 == 1.0 and near(d5, 0.1 * 2.2 + 0.9) and s == 1.0, 'Cleaving Arc: three more at 40% on the weapon part of a pack')
d1, d5, s = M.formula('ksReapersToll', N['ksReapersToll'], b, a, {})
ok(near(d1, 1 / (0.6 / 0.92 + 0.4 / 2.0)) and near(d1, d5), 'Reaper\'s Toll by time: x0.92 above 40%, x2 below')
d1, d5, s = M.formula('arExecutioner', N['arExecutioner'], b, a, {})
ok(near(d1, 1 / (0.4 / 0.9 + 0.45)), 'Executioner: x0.9 above 60%, death at 15%')
d1, d5, s = M.formula('ksSeventhPalm', N['ksSeventhPalm'], b, a, {})
ok(near(d1, 0.7 + 0.3 * (4 * 0.9 + 2.2) / 5) and d5 > d1, 'Seventh Palm: every 5th x2.2, a shockwave in a pack')
d1, d5, s = M.formula('ksImmovable', N['ksImmovable'], b, a, {})
ok(d1 == d5 == 1.0 and s > 1.08, 'Immovable is survival only')
d1, d5, s = M.formula('arCinderSigil', N['arCinderSigil'], b, a, {'fireHoly': 0.0})
ok(near(d1, 0.85), 'Sigil of Cinders on no fire or holy: the price alone')
d1, d5, s = M.formula('arCinderSigil', N['arCinderSigil'], b, a, {'fireHoly': 1.0})
ok(d1 > 1.0, 'Sigil of Cinders on all fire and holy: a gain')
ok(near(M.bleed_kept({'ticks': 4, 'tickMs': 1000}, a), 0.5), 'a 4 s bleed replaced every 2 s delivers half')
ok(near(M.ramp(0.04, 0.2, 4), 0.06) and near(M.ramp(0.04, 0.2, 1), 0.0), 'the stacking ramp')
ok(near(M.pack_deaths(0.05, a), 1 / 0.9), 'a 5% shatter on a dying pack of five: 10% of its health')
ok(M.formula('noSuchFlag', {}, b, a, {}) is None, 'an unknown flag has no formula')
ok(M.formula('arOpenHand', N['arOpenHand'], M.Build('sentinel', 500, 0.3, 0.1, 0.0, 1, 1, surv, pack), a, {}) is None,
   'Open Hand: only the classes of the ratio table (the rest is measured)')

# ---- evaluate and the check on synthetic rows
r = M.evaluate('ksSharedPhantasm', 'illusionist', 500, b, cfg, N)
ok(r['kind'] == 'party' and r['value'] == 1.0, 'a party keystone costs the holder nothing')
r = M.evaluate('arVigils', 'mystic', 500, b, cfg, N)
ok(r['kind'] == 'party' and near(r['value'], 0.9), 'Covenant of Vigils: the holder pays x0.90')
r = M.evaluate('arAetherEdge', 'templar', 1000, b, cfg, N)
ok(r['kind'] == 'measured' and r['d1'] == 1.08, 'a measured row wins over the formula')
r = M.evaluate('arAetherEdge', 'monk', 1000, b, cfg, N)
ok(r['kind'] == 'assumed', 'an assumption where nothing was measured')
r = M.evaluate('noSuchFlag', 'monk', 500, b, cfg, N)
ok(r['kind'] == 'missing', 'a flag with nothing is missing')


def row(flag, cls, value, spec=None, kind='model', level=500):
    return {'flag': flag, 'cls': cls, 'level': level, 'kind': kind, 'value': value, 'spec': spec or value,
            'd1': value, 'd5': value, 's': 1.0}


c2 = copy.deepcopy(cfg)
c2['exceptions'] = {'ksX/warrior': 'reason'}
ok(M.problems([row('ksX', 'warrior', 1.15), row('ksY', 'warrior', 0.9)], c2) == [], 'an exception holds a build over the band')
ok(len(M.problems([row('ksY', 'warrior', 1.11), row('ksX', 'warrior', 1.15)], c2)) == 1, 'over +10% fails')
ok(len(M.problems([row('ksY', 'warrior', 0.84), row('ksX', 'warrior', 1.15)], c2)) == 1, 'under -15% fails')
ok(any('top rule' in e for e in M.problems([row('ksX', 'warrior', 1.26)], c2)), 'no exception past +25%')
ok(any('specialty' in e for e in M.problems([row('ksX', 'warrior', 1.15, spec=1.41)], c2)), 'no exception past the +40% rule')
ok(any('drop it' in e for e in M.problems([row('ksX', 'warrior', 1.05)], c2)), 'a stale exception fails')
ok(any('no class holds' in e for e in M.problems([row('ksY', 'warrior', 1.0)], c2)), 'an exception of nothing fails')
ok(any('no formula' in e for e in M.problems([row('ksZ', 'warrior', 1.0, kind='missing')], c2)), 'a missing flag fails')

# ---- the real table, both modes
for on in (True, False):
    SU.set_mode(on)
    rows = M.table()
    ok(len(rows) == 2 * sum(len(v) for v in H.values()), 'one row per held keystone and level (%s)' % on)
    ok(not [x for x in rows if x['kind'] == 'missing'], 'every held keystone is covered (%s)' % on)
    errs = M.problems(rows)
    ok(errs == [], 'the check passes (upgrades %s): %s' % (on, errs[:3]))
    sig = {x['cls']: x['value'] for x in rows if x['flag'] == 'arCinderSigil' and x['level'] == 500}
    ok(all(v >= 0.85 for v in sig.values()), 'O873: Sigil of Cinders is no trap for a caster any more: %s' % sig)
SU.set_mode(True)

print('keystone_model_test: %s' % ('%d failure(s)' % fails if fails else 'ok'))
sys.exit(1 if fails else 0)
