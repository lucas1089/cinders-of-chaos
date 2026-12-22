#!/usr/bin/env python3
"""Tests of spell_upgrade_model.py (O686 phase 3): the rank curve against the design's table, the power and the health curve, the
switch (off = today, on = the gain and H), the PvP half rule, the parts, the check on the committed files and on broken ones, and that
every balance model answers the --upgrades flag."""
import json
import os
import subprocess
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spell_upgrade_model as SU  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print('FAIL ' + msg)


def near(a, b, tol, msg):
    check(abs(a - b) <= tol, '%s: %s vs %s (tolerance %s)' % (msg, a, b, tol))


# A broken listing must reach the caller, even when a second interpreter is installed.
for result, expected in (
    (subprocess.CompletedProcess([], 1, '', 'failed to list plans'), 'failed to list plans'),
    (subprocess.CompletedProcess([], 0, '{"levels":{"1":0.1}}', ''), 'expected levels'),
):
    with patch.object(subprocess, 'run', return_value=result) as run:
        try:
            SU.minutes_per_level()
        except RuntimeError as exc:
            check(expected in str(exc), str(exc))
        else:
            check(False, 'broken progression input accepted')
        check(run.call_count == 1 and 'minutes' not in SU._CACHE, 'no retry or cache on broken input')


# Exercise the Windows executable name and the full curve without launching Lua.
with patch.dict(SU._CACHE, clear=True), patch.object(SU, 'LUA_BINARIES', ('luajit', 'lua5.3', 'lua53')):
    payload = json.dumps({'levels': {lv: lv / 10 for lv in range(1, 2251)}})
    with patch.object(subprocess, 'run', side_effect=[
        FileNotFoundError(), FileNotFoundError(), subprocess.CompletedProcess([], 0, payload, ''),
    ]) as run:
        check(SU.minutes(2250) == 225 and SU.minutes(1) == 0.1, 'complete progression curve')
        check(run.call_args.args[0] == ['lua53', SU.PROGRESSION, '--today', '--sp-pace', '--curve-json', '2250'],
              'Lua 5.3 on Windows reads the same SP curve')

if sys.argv[1:] == ['--inputs-only']:
    print('spell_upgrade_model_test inputs: %s' % ('FAILED' if failures else 'ok'))
    sys.exit(1 if failures else 0)


# ---- the rank curve: the design's cost table (docs/SPELL_UPGRADES.md 1.4) and the hours of 5.3
design_costs = [0.06, 0.16, 0.29, 0.44, 0.62, 0.81, 1.02, 1.25, 1.49, 1.75, 2.01, 2.29, 2.59, 2.89, 3.21, 3.53, 3.87, 4.22, 4.57, 4.94]
costs = SU.rank_costs()
check(len(costs) == 20, '20 ranks')
for r, (a, b) in enumerate(zip(costs, design_costs), 1):
    near(a, b, 0.011, 'cost of rank %d' % r)
near(sum(costs), 42.0, 1e-9, 'ranks 1 to 20 cost 42 SP')
near(SU.rank_of_sp(0.0), 0.0, 1e-12, 'no SP, rank 0')
near(SU.rank_of_sp(costs[0]), 1.0, 1e-9, 'the cost of rank 1 is rank 1')
near(SU.rank_of_sp(costs[0] + costs[1] / 2), 1.5, 1e-9, 'half of rank 2')
near(SU.rank_of_sp(1000), 20.0, 1e-12, 'capped at 20')
# the design's table of 5.3: hunting hours in, rank of the main spell
for lv, hours, rank in ((100, 1.1, 1.8), (200, 3.8, 3.2), (300, 9, 4.8), (500, 24.7, 7.4), (1000, 117, 14.3), (1600, 239, 19.2), (2000, 307, 20)):
    near(SU.hours_in(lv), hours, max(0.5, hours * 0.01), 'hunting hours at level %d' % lv)
    near(SU.main_rank(lv), rank, 0.45, 'main rank at level %d' % lv)
last = -1
for lv in range(8, 2600, 25):
    check(SU.main_rank(lv) >= last - 1e-9, 'the main rank never falls at level %d' % lv)
    last = SU.main_rank(lv)
first20 = next(L for L in range(8, 2600) if SU.main_rank(L) >= 19.999)
check(1500 <= first20 <= 2000, 'rank 20 at level %d, inside the owner\'s window 1500 to 2000' % first20)

# ---- the power P: the design's first table (combos 5%) is reproduced within 2% (the old script was never committed)
b = SU.balance_config()
saved = b['combos']['total']
b['combos']['total'] = 0.05
for lv, p in ((100, 1.019), (200, 1.035), (300, 1.071), (400, 1.095), (500, 1.119), (600, 1.147), (700, 1.189), (800, 1.211), (1000, 1.252),
              (1300, 1.284), (1600, 1.330), (2000, 1.365), (2500, 1.469)):
    near(SU.power(lv), p, 0.02, 'P at level %d with the combos of the first design' % lv)
b['combos']['total'] = saved
near(SU.power(2500) / SU.power(2500, {'rank': True, 'forms': True, 'combos': True, 'awakening': False}), 1.06, 0.001, 'awakening at 2500 is 6%')
near(SU.parts_at(2500)['rank'], 1.246, 0.005, 'rank part at the cap is +24.6%')
near(SU.parts_at(2500)['forms'], 1.06, 1e-9, 'Forms part at the cap is +6%')

# ---- the combos are counted from spell_combos_config.lua (phase 6)
cb = SU.combos_config()
check(len(cb['rows']) == 13, '13 combo rows are read')
check(all(cb['band'][0] - 1e-9 <= bonus <= cb['band'][1] + 1e-9 for _, bonus, _ in cb['rows']), 'every row is 10% to 20%')
near(SU.combos_bonus_only(), 0.06, 0.002, 'the owner\'s bonuses alone count +6% for the typical rotation (design 5.1)')
near(SU.combos_total(), 0.064, 0.001, 'with the riders (phase 6b) the rows count +6.4%')
check(SU.combos_total() > SU.combos_bonus_only() and SU.combos_total() - SU.combos_bonus_only() < 0.0045, 'the riders add under 0.45 points')
check(SU.combos_total() <= cb['model']['typicalMax'] + 1e-9, 'the typical gain with the riders is inside its limit')
n = SU.combos_numbers()
check(len(n['rows']) == 13 and len(n['masteries']) == 7, 'the numbers tool reads 13 rows and 7 combo masteries')
check(all(g <= n['cfg']['masteryMax'] + 1e-9 for _, _, g, _ in n['masteries']), 'every combo mastery counts under its limit')
near(SU.combos_best(), 0.08, 1e-9, 'the best legal rotation gains +8% (design 4.1)')
near(SU.parts_at(2500)['combos'], 1 + SU.combos_total(), 1e-9, 'the combos part at the cap is the counted total')
near(SU.parts_at(100)['combos'], 1.0, 1e-9, 'no combos at the first levels (average rank under 3)')
check(SU.combos_problems() == [], 'the committed combo rows pass: %s' % SU.combos_problems())
import tempfile  # noqa: E402
text = open(SU.COMBOS, encoding='utf-8').read()
with tempfile.TemporaryDirectory() as tmp:
    def broken(name, old, new):
        path = os.path.join(tmp, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text.replace(old, new, 1))
        return SU.combos_problems(path)
    check(any('steam_burst' in x and 'outside' in x for x in broken('a.lua', 'bonus = 0.10, weight = 3', 'bonus = 0.25, weight = 3')),
          'a 25% row fails --check')
    check(any('steam_burst' in x and 'outside' in x for x in broken('b.lua', 'bonus = 0.10, weight = 3', 'bonus = 0.05, weight = 3')),
          'a 5% row fails --check')
    check(any('typical rotation' in x for x in broken('c.lua', 'triggerShare = 0.40', 'triggerShare = 0.50')),
          'a trigger share of 50% makes the typical gain too big')
    check(any('best legal' in x for x in broken('d.lua', 'triggerShare = 0.40', 'triggerShare = 0.50')),
          'and the best rotation too')
    check(any('rows count' in x for x in broken('f.lua', 'weight = 3,', 'weight = 30,')),
          'weights that move the counted gain away from the committed one fail')
for lv in (100, 500, 1000, 2500):
    check(SU.power(lv, {'rank': True, 'forms': False, 'combos': False, 'awakening': False}) <= SU.power(lv), 'parts only add at level %d' % lv)
    check(SU.derived_health(lv, {'rank': True, 'forms': True, 'combos': False, 'awakening': False}) <= SU.derived_health(lv), 'fewer parts, not more H')
last = 0
for lv in range(100, 2600, 50):
    check(SU.power(lv) >= last - 1e-6, 'P does not fall at level %d' % lv)
    last = SU.power(lv)

# ---- the health curve H
for lv, h in ((100, 1.02), (200, 1.03), (300, 1.06), (500, 1.10), (1000, 1.20), (2000, 1.29), (2500, 1.38)):
    near(SU.committed_health()[[int(x) for x, _ in SU.committed_health()].index(lv)][1], h, 0.035, 'H at %d against the first design' % lv)
near(SU.health_committed(50), 1.0, 1e-12, 'below level 100 x1')
near(SU.health_committed(150), 1.025, 1e-9, 'between points')
near(SU.health_committed(9999), SU.health_committed(2500), 1e-12, 'flat above the last point')
check(SU.problems() == [], 'the committed files pass --check: %s' % SU.problems())

# ---- the switch
SU.set_mode(False)
check(not SU.active(), 'off')
check(SU.gain('Warrior', 1000) == 1.0 and SU.health(1000) == 1.0 and SU.heal_gain(1000) == 1.0 and SU.pvp_gain(1000) == 1.0, 'off: everything is 1')
check(SU.median_gain(1000) == 1.0 and SU.slack(1000) == 0.0 and SU.widen('pvpBurst', 'burstMax') == 0.0, 'off: no gain, no slack, no widening')
SU.set_mode(True)
check(SU.active(), 'on')
check(SU.gain('Warrior', 1000) > 1.1, 'on: a Warrior at level 1000 has a gain')
check(SU.gain('Lich', 1000) > SU.gain('Shadowfist', 1000), 'on: the class with more spell share gains more')
check(SU.gain('Warrior', 1000, 5) > SU.gain('Warrior', 1000, 1), 'on: five targets are more spell')
near(SU.health(1000), 1.22, 1e-9, 'on: H at 1000')
check(SU.health(50) == 1.0, 'on: below 100 x1')
check(SU.heal_gain(1000) > 1.1, 'on: a heal gain')
check(SU.heal_gain(1000) < SU.gain('Warrior', 1000, 5) + 0.05, 'on: heals gain less than damage')
check(SU.widen('pvpBurst', 'burstMax') > 0, 'on: the named widening')
check(SU.widen('nothing', 'burstMax') == 0.0, 'on: an unknown row widens nothing')
# the half rule
full = SU.gain('Warrior', 1000)
with SU.pvp():
    half = SU.gain('Warrior', 1000)
    half_heal = SU.heal_gain(1000)
    check(SU.pvp_on(), 'pvp context on')
    near(SU.gain('Warrior', 2500), 1 + SU.spell_share('Warrior', 2500, 1) * (SU.rank_power(SU.avg_rank(2500), pvp=True) * SU.forms_power(SU.avg_rank(2500), pvp=True) - 1),
         1e-12, 'pvp: rank and Forms only, no awakening, no combos at 2500')
check(not SU.pvp_on(), 'pvp context restored')
check(1.0 < half < full, 'pvp gain is between 1 and the full gain')
near((half - 1) / (full - 1), 0.5, 0.2, 'pvp gain is about half of the full one at 1000 (no combos)')
check(1.0 < half_heal < SU.heal_gain(1000), 'pvp heal gain is between 1 and the full one')
check(SU.pvp_gain(1000) < SU.median_gain(1000), 'pvp factor below the typical gain')
# forced() and from_argv
with SU.forced(False):
    check(not SU.active() and SU.health(1000) == 1.0, 'forced(False) is today inside an upgrades run')
check(SU.active(), 'forced() restores')
SU.set_mode(None)
rest = SU.from_argv(['--check', '--upgrades', '--levels', '1'])
check(rest == ['--check', '--levels', '1'] and SU.active(), '--upgrades is taken out of the arguments and sets the mode')
rest = SU.from_argv(['--today'])
check(rest == [] and not SU.active(), '--today sets it off')
SU.set_mode(None)
check(SU.main(['--check', '--today']) == 0 and not SU.active(), '--check --today checks the switch-off model')
SU.set_mode(None)
check('ON' in SU.banner() or 'off' in SU.banner(), 'the banner')

# ---- kill times of the typical character, the design's promise (3%)
lim = SU.balance_config()['limits']
for lv in SU.CHECK_LEVELS:
    check(abs(SU.kill_time_ratio(lv, 0) - 1) <= lim['killTime'], 'kill time at level %d within %.0f%%' % (lv, lim['killTime'] * 100))
    check(abs(SU.kill_time_ratio(lv, 1) - 1) <= lim['killTimeOneTarget'], 'boss kill time at level %d' % lv)
    check(abs(SU.kill_time_ratio(lv, 5) - 1) <= lim['killTimeFiveTargets'], 'pack kill time at level %d' % lv)

# ---- the character with no upgrades (design 5.6)
near(SU.no_upgrades_xp(1000), 17, 1.2, 'no upgrades: experience an hour at level 1000')
near(SU.no_upgrades_xp(2500), 27, 1.2, 'no upgrades: experience an hour at the cap')
check(SU.no_upgrades_hours(500) < SU.no_upgrades_hours(1000) < SU.no_upgrades_hours(2000), 'no upgrades: the hours climb')

# ---- a broken curve is refused
real = SU.committed_health
SU.committed_health = lambda: [(100, 1.02), (1000, 1.35), (2500, 1.38)]
bad = SU.problems()
check(any('level 1000' in x for x in bad), 'a health curve off the derivation is refused')
SU.committed_health = lambda: [(100, 1.02), (500, 1.10), (1000, 1.05), (2500, 1.38)]
check(any('falls' in x for x in SU.problems()), 'a falling health curve is refused')
SU.committed_health = real
real_typ = SU.committed_typical
SU.committed_typical = lambda: [(lv, 1.5) for lv in SU.CHECK_LEVELS]
check(any('typical gain' in x for x in SU.problems()), 'a typical gain table off the derivation is refused')
SU.committed_typical = real_typ
b['classShare'] = 0.5
check(any('class share' in x or 'health at level' in x for x in SU.problems()), 'a class share far from the measured one is refused')
b['classShare'] = 0.80
check(SU.problems() == [], 'restored')

# ---- the derivation prints what the config holds
out = SU.derive()
check(all(('{%d, %.2f}' % (int(lv), v)) in out for lv, v in SU.committed_health()), '--derive prints the committed health curve')
check(SU.derive({'rank': True, 'forms': True, 'combos': False, 'awakening': False}) != out, 'a release with fewer parts gets another curve')

# ---- every balance model answers --upgrades
MODELS = ('class_dps_model', 'pack_model', 'boss_model', 'boss_length_model', 'tower_model', 'guardian_model', 'survival_model', 'pvp_model',
          'descent_model', 'waystone_endgame_model', 'pinnacle_model', 'greater_rift_model', 'minion_model', 'companion_model',
          'card_set_model', 'spell_mastery_model', 'weapon_family_model', 'mainquest_boss_model')
for m in MODELS:
    text = open(os.path.join(HERE, m + '.py'), encoding='utf-8').read()
    check('SU.from_argv(argv)' in text, '%s.py reads the --upgrades flag (SU.from_argv)' % m)
    check('--upgrades' in text, '%s.py documents --upgrades' % m)
for m in ('rift_layout_model.lua', 'progression_model.lua'):
    text = open(os.path.join(HERE, m), encoding='utf-8').read()
    check('--upgrades' in text, '%s reads the --upgrades flag' % m)
check('--no-upgrades' in open(os.path.join(HERE, 'progression_model.lua'), encoding='utf-8').read(), 'progression_model.lua has --no-upgrades')

# ---- a model run in a process of its own, both modes (the caches of the models are per process)
for flags in (['--today'], [], ['--upgrades']):   # O709: no flag follows the switch, which is on
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'boss_model.py'), '--check'] + flags, capture_output=True, text=True, timeout=600)
    check(r.returncode == 0 and 'boss check: ok' in r.stdout, 'boss_model.py --check %s: %s' % (' '.join(flags), (r.stdout + r.stderr)[-300:]))
    check(('spell upgrades: ON' in r.stdout) == (flags != ['--today']), 'the banner follows the flag and the switch')

# ---- the Form band (O686 phase 4, design 2.1)
band = SU.form_band_config()
check(band['one'] == (-0.05, 0.08) and band['five'] == (-0.05, 0.12) and band['best'] == 0.08, 'the band of the design: %s' % (band,))
rows = SU.form_rows()
old = [r for r in rows if r['id'] < 256 or r['id'] > 444]  # O982: the new spell blocks (ids 256-444) come on top
check(len(old) == 729, '729 Form rows from the real planner (596 and the 133 element Forms of O873): %d' % len(old))
check(SU.form_problems() == [], 'the committed Forms are in the band: %s' % SU.form_problems()[:3])
by_kind = {}
for r in rows:
    by_kind.setdefault(r['kind'], []).append(r)
check(all(0.95 - 1e-9 <= r['g1'] <= 1.08 + 1e-9 and 0.95 - 1e-9 <= r['g5'] <= 1.12 + 1e-9 for r in rows), 'every row: one enemy -5..+8%, five -5..+12%')
check(max(SU.form_in_situation(r) for r in rows) <= 1.08 + 1e-9, 'the best Form is at most +8% in its situation')
check(all(r['utility'] for r in rows if r['g1'] < 0.97 and r['g5'] < 0.97), 'a Form under -3% on both names a utility')
near(sum((r['g1'] + r['g5']) / 2 for r in rows if r['tier'] == 1) / sum(1 for r in rows if r['tier'] == 1), 1.03, 0.015, 'Form I counted +3%')
near(sum((r['g1'] + r['g5']) / 2 for r in rows if r['tier'] == 2) / sum(1 for r in rows if r['tier'] == 2), 1.03, 0.015, 'Form II counted +3%')
check('PULL' in by_kind and by_kind['PULL'][0]['utility'], 'the pull names its utility')
check('| I | SPLIT |' in SU.form_table(), 'the table has a row for each kind')


def fake(kind, g1, g5, tier=1, pick=1, sid=1, situation='both', utility=False):
    return {'id': sid, 'name': 'Fake', 'tier': tier, 'pick': pick, 'kind': kind, 'g1': g1, 'g5': g5, 'situation': situation, 'utility': utility}


ok_rows = [fake('A', 1.05, 1.05, pick=1), fake('B', 0.98, 1.08, pick=2)]
check(SU.form_problems(ok_rows, band) == [] or all('counted power' in b for b in SU.form_problems(ok_rows, band)), 'two good Forms pass the band rules')
bad = SU.form_problems([fake('A', 1.20, 1.05, pick=1), fake('B', 1.00, 1.00, pick=2)], band)
check(any('on one enemy' in b for b in bad), 'a Form +20 percent on one enemy fails: %s' % bad)
bad = SU.form_problems([fake('A', 1.00, 1.30, pick=1), fake('B', 1.00, 1.00, pick=2)], band)
check(any('on five' in b for b in bad), 'a Form +30% on five fails')
bad = SU.form_problems([fake('A', 1.00, 1.10, pick=1, situation='pack'), fake('B', 1.00, 1.00, pick=2)], band)
check(any('in the situation' in b for b in bad), 'a pack Form +10% on five is over the best-Form cap')
bad = SU.form_problems([fake('A', 0.96, 0.96, pick=1), fake('B', 1.04, 1.04, pick=2)], band)
check(any('no utility named' in b for b in bad), 'a Form under -3% on both with no utility fails')
bad = SU.form_problems([fake('A', 0.96, 0.96, pick=1, utility=True), fake('B', 1.00, 1.00, pick=2)], band)
check(not any('no utility named' in b for b in bad), 'the same Form with a named utility passes')
bad = SU.form_problems([fake('A', 1.06, 1.06, pick=1), fake('B', 1.00, 1.00, pick=2)], band)
check(any('beats its twin' in b for b in bad), 'a Form better than its twin on both counts fails')
bad = SU.form_problems([fake('A', 1.06, 1.06, pick=1), fake('B', 1.00, 1.00, pick=2, utility=True)], band)
check(not any('beats its twin' in b for b in bad), 'a twin that names a utility is not beaten')
bad = SU.form_problems([fake('A', 1.06, 1.00, pick=1), fake('B', 1.00, 1.06, pick=2)], band)
check(not any('beats its twin' in b for b in bad), 'a trade-off is no domination')
bad = SU.form_problems([fake('A', 1.12, 1.12, pick=1)], dict(band, one=(-0.05, 0.20), five=(-0.05, 0.20), best=0.20))
check(any('counted power' in b for b in bad), 'a mean gain far from +3% fails the counted power')

# ---- the awakening (O686 phase 7, design 3.1 to 3.3): the Seal rates against the models (the 20% rule), the signatures
nums = SU.awakening_numbers()
good = {'waystoneMinutes': 15.0, 'waystoneIdeal': 11.25, 'riftSeconds': 1200.0, 'pinnacleHours': 2.77}
check(SU.awakening_check(nums, good) == [], 'the committed awakening passes against the design rates: %s' % SU.awakening_check(nums, good))
check(len([i for i in nums[1] if i < 256 or i > 444]) == 149, '149 awakened rows are counted (O982 rows on top)')
for name, key, value, word in (('a waystone clear 25% longer', 'waystoneMinutes', 18.8, 'pinnacle_model.py minutes.waystone'),
                               ('a deep waystone clear 25% longer', 'waystoneIdeal', 14.1, 'waystone_endgame_model.py'),
                               ('a Greater run 25% longer', 'riftSeconds', 1500.0, 'greater_rift_model.py'),
                               ('a set of fragments 30% faster', 'pinnacleHours', 1.9, 'pinnacle_model.py')):
    bad = SU.awakening_check(nums, dict(good, **{key: value}))
    check(any(word in b for b in bad), '%s fails the 20%% rule: %s' % (name, bad))
for name, key, value in (('a waystone clear 15% longer', 'waystoneMinutes', 17.2), ('a Greater run 15% shorter', 'riftSeconds', 1020.0),
                         ('a set 15% slower', 'pinnacleHours', 3.19)):
    bad = SU.awakening_check(nums, dict(good, **{key: value}))
    check(bad == [], '%s is inside the 20%%: %s' % (name, bad))
# O871 phase 2: one Seal counter; a slot costs round(design hours x the mixed rate), the pure routes stay inside the 20%
cfg_, rows_ = nums
check([int(float(cfg_['slot%d' % i])) for i in (1, 2, 3)] == [92, 156, 229], 'the slots cost 92 / 156 / 229 Seals: %s' % [cfg_.get('slot%d' % i) for i in (1, 2, 3)])
check(abs(float(cfg_['sealsPerHour']) - 4.17) < 1e-9, 'an hour of the mix gives 4.17 Seals (0.45 x 4 + 0.55 x 3 + 0.72)')
for i, hours in ((1, 22.0), (2, 37.5), (3, 55.0)):
    check(abs(int(float(cfg_['slot%d' % i])) / 4.17 - hours) < 0.5 / 4.17 + 1e-9, 'slot %d keeps its %.1f hours' % (i, hours))
bad = SU.awakening_check((dict(cfg_, slot2='170'), rows_), good)
check(any('slot 2 costs 170' in b for b in bad), 'a slot cost off its hours fails: %s' % bad)
bad = SU.awakening_check((dict(cfg_, slot2='60', hours2='14'), rows_), good)
check(any('does not cost more' in b for b in bad), 'a second slot cheaper than the first fails')
bad = SU.awakening_check((dict(cfg_, **{'sealsPerHour.rift': '2.0'}), rows_), good)
check(any('on rift alone' in b for b in bad), 'a route far slower than the mix fails: %s' % bad)
bad = SU.awakening_check((dict(cfg_, sealsPerHour='5.0'), rows_), good)
check(any('not the mix of the rates' in b for b in bad), 'the Lua rate and the Python mix are one number')
# a signature out of its band, and the +3% of a class's damage each
low = dict(rows_)
low[206] = (0.01, 0.0, 0.0, 'PULSE')
check(any('spell 206' in b for b in SU.awakening_check((cfg_, low), good)), 'a signature worth 1% fails the band')
high = {k: (v[0] + 0.01,) + v[1:] for k, v in rows_.items()}
check(any('mean signature' in b for b in SU.awakening_check((cfg_, high), good)), 'a mean signature 1 point over the target fails')
check(any('of the class damage' in b for b in SU.awakening_check((dict(cfg_, classShare='0.40'), rows_), good)), 'a class share that makes +6% a spell fails')
check(any('perSpell' in b for b in SU.awakening_check((dict(cfg_, perSpell='0.04'), rows_), good)), 'the balance config keeps its 3% a spell')
check(SU.awakening_check((cfg_, {}), good) != [], 'no rows is a problem')
# the awakening part of P is unchanged: 3% a spell, the step table of the balance config
check(abs(SU.balance_config()['awakening']['perSpell'] - 0.03) < 1e-12, 'the awakening part of P is still 3% a spell')
# the real models, once (the three of them run: about 7 seconds)
real = SU.awakening_problems()
check(real == [], 'the committed Seal rates hold against waystone_endgame_model, greater_rift_model and pinnacle_model: %s' % real)

print('spell_upgrade_model_test: %s' % ('FAILED %d' % failures if failures else 'ok'))
sys.exit(1 if failures else 0)
