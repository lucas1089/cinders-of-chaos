"""Tests for onehit_model.py (O831): the parsers on synthetic data, the hit chain and the player's layers, the cap, the
tester round 3 case (Frost Larva), the shipped config passing --check and the state before the cap failing it, and no drift
of the survival model's hunts.

Run: python3 -I server/tools/onehit_model_test.py
"""
import os
import subprocess
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import onehit_model as M  # noqa: E402

fails = 0


def ok(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


# ---- parsers
poi = '''		{k = "hunt", x = 1, y = 1, z = 7, n = "Hunting: Frost Hydra, Frost Larva (level 220-440)", r = 1},
		{k = "hunt", x = 1, y = 2, z = 7, n = "Hunting: Frosted Dragon, Frost Larva (level 220-370)", r = 1},
		{k = "hunt", x = 1, y = 3, z = 7, n = "Hunting: Frost Hydra (level 300-500)", r = 1},
		{k = "temple", x = 1, y = 4, z = 7, n = "Hunting: Nobody (level 1-2)", r = 1},'''
lows = M.hunt_lows(poi)
ok(lows['frost larva'] == 220 and lows['frost hydra'] == 220 and lows['frosted dragon'] == 220,
   'the lowest band start of the hunts that name a monster: %s' % lows)
pool = ('\t\t{name = "Frost Larva", level = 225, exp = 10000, health = 13500, spawns = 143, look = 1317},\n'
        '\tbosses = {\n\t\t{name = "Big Boss", level = 300, exp = 1, health = 1, spawns = 1, look = 1},')
ok(M.pool_hunt(pool) == [('Frost Larva', 225)], 'the pool hunt list stops at the bosses')
rk = M.ranks()
ok(rk['normal'] == 1.0 and rk['magic'] == 1.30 and rk['rare'] == 1.50 and rk['legendary'] == 1.70,
   'the rank damage of monster_tiers.lua: %s' % rk)

# ---- the chain and the layers
d, nums = M.numbers([220])
ok(nums['balance']['limit'] == 0.70 and nums['balance']['rank'] == 'magic', 'onehit_balance_config.lua read')
ok(nums['cap']['enabled'] is True and nums['cap']['share'] == 0.60, 'hunt_hitcap_config.lua read')
ok(nums['defence']['armourHitFactor'] == 0.07 and nums['defence']['physicalReductionCap'] == 90, 'defence_config.lua read')
stock = {'melee': 1000.0, 'elem': 500.0, 'mlevel': 0, 'level': 225, 'melee_mean': 600.0, 'elem_mean': 300.0}
base = M.S.lin(nums['pace']['baseDamage'], 225)
boost = 1 + M.S.boost_percent(d['boost']['points'], 225) / 100.0
ok(abs(base - 0.65 + 75 * 0.10 / 150) < 1e-9, 'a stock monster of pool level 225 hits at the base pace curve (%.4f)' % base)
ok(abs(M.at_player(stock, 'melee', nums, d, 'normal') - 1000 * base * boost) < 1e-6, 'melee: pace x late boost')
ok(abs(M.at_player(stock, 'elem', nums, d, 'normal') - 500 * base) < 1e-6, 'element: no late boost')
ok(abs(M.at_player(stock, 'melee', nums, d) - 1.3 * M.at_player(stock, 'melee', nums, d, 'normal')) < 1e-6,
   'the config rank (magic) x1.30')
scaled = dict(stock, mlevel=700)
v = M.at_player(scaled, 'elem', nums, d, 'normal')
ok(abs(v - 500 * (1 + nums['engineBonus'] * 700) * M.S.lin(nums['pace']['damage'], 700)) < 1e-6,
   'a level-scaled monster: the engine bonus once and the scaled pace curve by its level')
ok(abs(M.armour_share(nums['defence'], 70, 1000) - 0.5) < 1e-12, 'armour by hit size: A / (A + 0.07 H)')
row = {'armour': 10 ** 6, 'absorbPhys': 0.5, 'absorbElem': 0.25, 'toughness': 1.0, 'guard': 0.0, 'health': 1000.0}
ok(abs(M.landed(row, 1000, 'melee', nums['defence']) - 100) < 1e-9, 'armour and absorb together stop at 90%')
ok(abs(M.landed(row, 1000, 'elem', nums['defence']) - 750) < 1e-9, 'an element hit takes the element absorb only')
sh = M.shares({'warrior': [row]}, {'melee': 0, 'elem': 2000}, nums['defence'], 0.6)
ok(abs(sh['warrior'][0] - 0.6) < 1e-12 and abs(sh['warrior'][3] - 1.5) < 1e-12, 'the cap: 150% before, 60% after')
sh = M.shares({'warrior': [row]}, {'melee': 0, 'elem': 400}, nums['defence'], 0.6)
ok(abs(sh['warrior'][0] - 0.3) < 1e-12, 'a hit under the cap is untouched')

# ---- the shipped config: the tester round 3 case, the check, the state before
res = M.compute()
by = {r['name']: r for r in res['rows']}
larva = by['Frost Larva']
ok(larva['low'] == 220 and larva['named'], 'Frost Larva: hunts from level 220')
ok(larva['before'] > 1.0, 'Frost Larva before the cap: one hit kills the frailest class (%.2f)' % larva['before'])
ok(abs(larva['share'] - 0.60) < 1e-9, 'Frost Larva with the cap: 60%')
ok(larva['median'] < 0.6, 'the median class is not cut by it (%.2f)' % larva['median'])
ok(M.check(res) == [], 'the shipped config passes --check: %s' % M.check(res)[:3])
before = M.compute(nocap=True)
errs = M.check(before)
ok(len(errs) >= 50 and any(e.startswith('Frost Larva ') for e in errs), 'without the cap --check fails (%d), Frost Larva '
   'among them' % len(errs))
ok(len(M.check(M.compute(cap_override={'share': 0.75}))) > 0, 'a cap above the limit fails --check')
ok(M.check(M.compute(cap_override={'enabled': False})) == errs, 'enabled = false is the state before')
ok(len(res['rows']) > 700 and all(r['name'] != 'Big Boss' for r in res['rows']), 'every common pool monster with hits')

# ---- O970: the elite ranks at their own share
cap = nums['cap']
ok(cap['eliteShare'] == 0.70 and cap['eliteRanks'] == {'rare': True, 'legendary': True}, 'the elite share read: %s' % cap)
ok(M.cap_share(cap, 'magic') == 0.60 and M.cap_share(cap, 'legendary') == 0.70 and M.cap_share(cap, 'nemesis') is None
   and M.cap_share(cap, 'boss') is None, 'the share by rank mirrors hunt_hitcap_core.lua K.share')
ok(M.cap_share(dict(cap, enabled=False), 'rare') is None, 'the off switch')
ok(M.elite_rank(nums) == 'legendary', 'the elite run models the strongest elite rank')
elite = M.compute(elite=True)
ok(elite['rank'] == 'legendary' and elite['cap'] == 0.70 and elite['limit'] == 0.70, 'the elite run: legendary, cap 70%')
ok(M.check(elite) == [], 'the shipped config holds the elite rule: %s' % M.check(elite)[:3])
ok(sum(1 for r in elite['rows'] if r['before'] > 1.0) >= 50, 'before the cap a legendary one kills from full for many monsters')
old_rule = M.compute(elite=True, cap_override={'eliteRanks': {}})
ok(old_rule['cap'] is None and len(M.check(old_rule)) >= 100, 'the rule before O970 (no elite share) fails the elite check (%d)'
   % len(M.check(old_rule)))
ok(all(e.startswith(tuple(r['name'] + ' (legendary rank)' for r in old_rule['rows'])) for e in M.check(old_rule)[:5]),
   'an elite failure names its rank')

# ---- no drift: the hunts of survival_model.py are not touched by the cap
dr = M.drift()
ok(dr and all(x['worstKept'] > 0.999 for x in dr.values()), 'the cap leaves the survival hunts as they were: %s' % {
    k: round(x['worstKept'], 4) for k, x in dr.items()})

# ---- the dump under both interpreters
outs = []
for exe in ('luajit', 'lua5.3'):
    if testskip.which(exe):
        outs.append(subprocess.run([exe, 'tools/survival_numbers.lua', '220'], cwd=M.SERVER, check=True,
                                   capture_output=True, text=True).stdout)
ok(len(outs) < 2 or outs[0] == outs[1], 'survival_numbers.lua prints the same under luajit and lua5.3')

print('onehit_model_test: %s' % ('%d failure(s)' % fails if fails else 'OK'))
sys.exit(1 if fails else 0)
