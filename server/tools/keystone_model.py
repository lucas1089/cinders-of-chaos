#!/usr/bin/env python3
"""Keystone viability model (O873 item 3), computed not measured.

Every keystone a class may hold (passivetree_data.lua, read by tools/keystone_numbers.lua) is held against the class's
build without it at levels 500 and 1000. The build is the class's own parts: the weapon share of its damage on one and
five targets (class_dps_measured.csv auto_share_1t / _5t), the minion share (keystone_balance_config.lua minionShare),
the spells the rest; its damage per second (class_dps_model.py dps) and its health, damage taken and healing in a hunt
pack (survival_model.py, the median build). A keystone moves those parts by its own numbers (the configs of the
keystones), or by the rows O452 measured in game (`measured`), or by a named assumption (`assumed`).

  d1, d5   the damage factor on one target and on a pack of five (a dying pack for the keystones that work on deaths)
  s        the survival factor: pool over the damage taken net of the keystone's own healing, against the build without it
  value    mean(d1, d5) x s ^ survivalWeight; specialty max(d1, d5, s)

--check: every build has its value inside the band (-15%..+10%) or a named exception with its reason, no build (exception
or not) over the top rule (+25%) nor its specialty over +40% (the owner's rule); every flag a class holds is modelled,
measured, assumed or a party keystone; every exception names a build that exists.

usage: python3 -I server/tools/keystone_model.py [--check] [--write] [--today] [--detail] [--class KEY]
       --write: data/spells/keystone_model.csv, the table season_balance_report.py reads (held by --check)
       (spell upgrades on by default, --today the switch-off numbers, as every balance model; O686 phase 3)
"""
import csv
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import class_dps_model as CD  # noqa: E402
import spell_upgrade_model as SU  # noqa: E402
import survival_model as SV  # noqa: E402

CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'keystone_balance_config.lua')
MEASURED_CSV = os.path.join(SERVER, 'data', 'spells', 'class_dps_measured.csv')
# the table the season balance report reads on the VPS (no Lua there): written by --write in the default mode
TABLE_CSV = os.path.join(SERVER, 'data', 'spells', 'keystone_model.csv')
CSV_COLUMNS = ['class', 'keystone', 'level', 'kind', 'd1', 'd5', 'survival', 'value', 'config']
ORDER = SV.ORDER

DUMP_LUA = r'''
local function enc(v)
	local t = type(v)
	if t == "number" then return string.format("%.10g", v) end
	if t == "string" then return string.format("%q", v):gsub("\\\n", "\\n") end
	if t == "boolean" then return tostring(v) end
	if t == "table" and #v > 0 then
		local parts = {}
		for _, x in ipairs(v) do parts[#parts + 1] = enc(x) end
		return "[" .. table.concat(parts, ",") .. "]"
	end
	if t == "table" then
		local parts = {}
		for k, x in pairs(v) do parts[#parts + 1] = string.format("%q", tostring(k)) .. ":" .. enc(x) end
		table.sort(parts)
		return "{" .. table.concat(parts, ",") .. "}"
	end
	return "null"
end
dofile(arg[1])
print(enc(ChaosKeystoneBalanceConfig))
'''


def lua_bin():
    return os.environ.get('LUAJIT', 'luajit')


_cache = {}


def load_config(path=CONFIG):
    if path not in _cache:
        out = subprocess.run([lua_bin(), '-e', DUMP_LUA.replace('arg[1]', repr(path).replace("'", '"'))],
                             cwd=SERVER, check=True, capture_output=True, text=True).stdout
        _cache[path] = json.loads(out)
    return _cache[path]


SOURCES = {}


def parse_numbers(text):
    """(holds {class: set(flags)}, nums {flag: {key: value}}) from the lines of keystone_numbers.lua; the src lines go to
    SOURCES {flag: config file}"""
    holds, nums = {}, {}
    for line in text.splitlines():
        f = line.split('\t')
        if f[0] == 'hold':
            holds.setdefault(f[1], set()).add(f[2])
        elif f[0] == 'num':
            nums.setdefault(f[1], {})[f[2]] = float(f[3])
        elif f[0] == 'src':
            SOURCES[f[1]] = f[2]
    return holds, nums


def numbers():
    if 'numbers' not in _cache:
        out = subprocess.run([lua_bin(), 'tools/keystone_numbers.lua'], cwd=SERVER, check=True, capture_output=True,
                             text=True).stdout
        _cache['numbers'] = parse_numbers(out)
    return _cache['numbers']


def measured_parts(path=MEASURED_CSV):
    """{(class key, level): (weapon share 1t, weapon share 5t)}"""
    out = {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            out[(r['class'].lower().replace(' ', ''), int(r['level']))] = (float(r['auto_share_1t']), float(r['auto_share_5t']))
    return out


# ------------------------------------------------------------------------------------------------ the build
class Build(object):
    """the class's build without the keystone at one level: parts, damage, survival numbers"""

    def __init__(self, cls, level, w1, w5, minion, dps1, dps5, surv, pack):
        self.cls, self.level = cls, level
        self.m = minion
        self.w1, self.w5 = min(w1, 1 - minion), min(w5, 1 - minion)
        self.s1, self.s5 = 1 - minion - self.w1, 1 - minion - self.w5
        self.dps1, self.dps5 = dps1, dps5
        self.health, self.pool = surv['health'], surv['pool']
        self.taken, self.heal, self.dodge = surv['damage'], surv['heal'], surv['dodge']
        self.melee, self.melee_hits = pack['melee'], pack['meleeHits']

    def d(self, five, fw=1.0, fs=1.0, fm=1.0):
        if five:
            return self.w5 * fw + self.s5 * fs + self.m * fm
        return self.w1 * fw + self.s1 * fs + self.m * fm

    def surv(self, taken=1.0, pool=1.0, heal=0.0, heal_taken=1.0, extra_taken=0.0):
        """the survival factor: the geometric mean of the burst (pool over the damage taken, no healing: a spike) and
        the sustain (healing over the damage taken: potions and the class's own heals x the keystone's price on healing
        received, plus the keystone's own healing), each against the build's"""
        dmg = self.taken * taken + extra_taken
        burst = (self.pool * pool / dmg) / (self.pool / self.taken)
        sustain = ((self.heal * heal_taken + heal) / dmg) / (self.heal / self.taken)
        return (burst * sustain) ** 0.5

    def landed(self):
        """weapon damage that lands on the player per second (what a reflect reads): the physical share of the damage taken"""
        return self.taken * PHYSICAL[0]


PHYSICAL = [0.7]


def bleed_kept(n, a):
    """share of a bleed of ticks x tickMs delivered before the next weapon hit replaces it"""
    return min(1.0, a['weaponIntervalMs'] / (n['ticks'] * n['tickMs']))


def ramp(per, cap, hits):
    """mean bonus of a stacking bonus over `hits` hits on one target (the first hit has none)"""
    hits = max(1, int(hits))
    return sum(min(per * k, cap) for k in range(hits)) / float(hits)


def pack_deaths(share, a):
    """the speed factor of a dying pack of five when each death takes share x one monster's health off the others"""
    return 1.0 / (1.0 - share * a['deathsInPack'] / 5.0)


def formula(flag, n, b, a, el):
    """(d1, d5, s) of one keystone on build b by its numbers n; None when this flag has no formula"""
    f = {}
    phys = a['physicalTaken']
    if flag == 'ksCleavingArc':
        return 1.0, b.d(True, fw=1 + n['percent'] * n['maxTargets']), 1.0
    if flag == 'ksBulwark':
        block = n['blockChance'] / 100.0
        refl = n['reflectPercent'] * b.landed() * (1 - block)
        return 1 + refl / 5 / b.dps1, 1 + refl / b.dps5, b.surv(taken=1 - block * phys)
    if flag == 'ksRicochet':
        return 1.0, b.d(True, fw=1 + n['percent'] + n['percent'] * n['falloff']), 1.0
    if flag == 'ksDeadeye':
        fw = 1 + n['chance'] / 100.0 * (n['multiplier'] - 1)
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'ksArcaneEcho':
        return 1.0, b.d(True, fs=1 + n['chance'] / 100.0 * n['percent'] * a['echoFree']), 1.0
    if flag == 'ksOverload':
        fs = 1 + n['bonus'] * a['overloadShare']
        return b.d(False, fs=fs), b.d(True, fs=fs), 1.0
    if flag == 'ksThorns':
        refl = n['percent'] * b.landed()
        return 1 + refl / 5 / b.dps1, 1 + refl / b.dps5, 1.0
    if flag == 'ksImmovable':
        lo = a['lowHealthTime']
        return 1.0, 1.0, b.surv(taken=1 - (n['reduction'] * (1 - lo) + n['lowReduction'] * lo))
    if flag == 'ksUndyingRage':
        lo = a['lowHealthTime']
        heal = (n['heal'] * (1 - lo) + n['lowHeal'] * lo) * b.w5 * b.dps5
        return 1.0, 1.0, b.surv(heal=heal)
    if flag == 'ksHuntersFocus':
        return (b.d(False, fw=1 + ramp(n['perHit'], n['maxBonus'], a['hitsPerTarget1'])),
                b.d(True, fw=1 + ramp(n['perHit'], n['maxBonus'], a['hitsPerTarget5'])), 1.0)
    if flag == 'ksPackAlpha':
        return b.d(False, fm=1 + n['bonus']), b.d(True, fm=1 + n['bonus']), 1.0
    if flag == 'ksWolfbond':
        return b.d(False, fw=n['price'], fm=1 + n['bonus']), b.d(True, fw=n['price'], fm=1 + n['bonus']), 1.0
    if flag == 'ksLivingShadow':
        g = 1 + n['bonus'] * a['shadowUptime']
        return b.d(False, fw=g, fs=g), b.d(True, fw=g, fs=g), 1.0
    if flag == 'ksBoneColossus':
        fm = 1 + n['hit'] * a['golemShare']
        return b.d(False, fm=fm), b.d(True, fm=fm), 1.0
    if flag == 'ksBastion':
        return 1.0, 1.0, b.surv(taken=1 - n['reduction'])
    if flag == 'ksBlackbloodCreed':
        g = 1 + a['poisonShare'] * n['poisonBonus']
        dodge = min(b.dodge, 0.9)
        return g, g, b.surv(taken=(1 - dodge * n['evasionScale']) / (1 - dodge))
    if flag == 'ksGraveCovenant':
        hit = n.get('classMinionHit.' + b.cls, n['minionHit'])
        return (b.d(False, fs=1 - n['ownSpell'], fm=1 + hit), b.d(True, fs=1 - n['ownSpell'], fm=1 + hit), 1.0)
    if flag == 'ksScarredDiscipline':
        dodge = min(b.dodge, 0.9)
        return 1.0, 1.0, b.surv(taken=(1 - n['reduction'] * a['chiUptime']) / (1 - dodge))
    if flag == 'ksPenitentWrath':
        refl = n['share'] * b.landed()
        aura = a['templarAura']
        return 1 + refl / 5 / b.dps1, 1 + refl / b.dps5, b.surv(taken=(1 - aura * n['auraScale']) / (1 - aura))
    if flag == 'ksUnbrokenLine':
        cut = n['perEnemy'] * min(n['maxEnemies'], 4)
        return b.d(False, fw=n['price']), b.d(True, fw=n['price']), b.surv(taken=1 - cut * phys)
    if flag in ('ksOpenVeins', 'arBarbed', 'arOpenWounds'):
        price = n.get('price', n.get('mainDamage'))
        fw = price * (1 + n['share'] * bleed_kept(n, a))
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'ksLoneMark':
        return b.d(False, fw=n['alone']), b.d(True, fw=n['crowd']), 1.0
    if flag == 'ksConvergence':
        e = el.get('elemental', 1.0)
        return b.d(False, fs=1 - e + e * n['alone']), b.d(True, fs=1 - e + e * n['bonus']), 1.0
    if flag == 'ksPhantomDouble':
        fs = n['price'] * (1 + n['chance'] / 100.0 * n['percent'])
        return b.d(False, fs=fs), b.d(True, fs=n['price'] * (1 + n['percent'] * min(1.0, 5 * n['chance'] / 100.0) / 5)), 1.0
    if flag == 'ksShadowTwin':
        fw = 1 + n['chance'] / 100.0 * n['percent']
        return b.d(False, fw=fw), b.d(True, fw=fw), b.surv(taken=1 + n['taken'])
    if flag == 'ksViperVerdict':
        u = a['poisonedHits']
        fw = u * (1 + n['chance'] / 100.0 * (n['multiplier'] - 1)) + (1 - u) * n['price']
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'ksCorpseBlast':
        return n['price'], n['price'] * pack_deaths(n['percent'], a), 1.0
    if flag == 'ksReapersToll':
        g = 1.0 / ((1 - n['below']) / n['price'] + n['below'] / (1 + n['bonus']))
        return g, g, 1.0
    if flag == 'ksSeventhPalm':
        k = n['every']
        main = ((k - 1) * n['price'] + n['finisher']) / k
        return b.d(False, fw=main), b.d(True, fw=main + n['shockShare'] * n['finisher'] * n['maxTargets'] / k), 1.0
    if flag == 'ksPiercingPalm':
        return b.d(False, fw=n['price']), b.d(True, fw=n['price'] * (1 + n['first'] + n['second'])), 1.0
    if flag == 'ksRadiantRebuke':
        # the nova answers a blocked hit of the pack (5 attackers, all within 2 sqm) or of the one target; once a second
        block = n['blockChance'] / 100.0
        hit = b.melee / b.melee_hits if b.melee_hits else 0.0

        def nova(hits, targets):
            return min(1.0, block * hits) * hit * n['share'] * targets
        return (b.d(False, fw=n['price']) + nova(b.melee_hits / 5.0, 1) / b.dps1,
                b.d(True, fw=n['price']) + nova(b.melee_hits, 5) / b.dps5, b.surv(taken=1 - block * phys))
    if flag == 'ksDawnchain':
        p = n['percent']
        return b.d(False, fs=n['spellPrice']), b.d(True, fw=1 + p + p * n['falloff'], fs=n['spellPrice']), 1.0
    if flag == 'arPyreOath':
        aura = n['auraShare'] * b.health
        burn = (n['selfBurn'] - n['regen']) * b.health
        return (n['ownDamage'] + aura / b.dps1, n['ownDamage'] + 5 * aura / b.dps5, b.surv(extra_taken=burn))
    if flag == 'arSanguine':
        heal = min(n['share'] * b.dps5, n['capPerSecond'] * b.health)
        return 1.0, 1.0, b.surv(heal=heal, heal_taken=n['healingTaken'])
    if flag == 'arThornbound':
        refl = n['share'] * b.taken
        return n['ownDamage'] + refl / 5 / b.dps1, n['ownDamage'] + refl / b.dps5, 1.0
    if flag == 'arContagion':
        return (b.d(False, fw=n['weaponDamage']),
                b.d(True, fw=n['weaponDamage']) + a['poisonShare'] * a['contagionGain'] * n['share'], 1.0)
    if flag == 'arCascade':
        c = a['critChance']
        base = (1 - c) * n['nonCrit'] + c
        single = b.w5 + b.s5 * a['singleSpell5']
        burst = c * a['critMulti'] * n['share'] * a['adjacent'] * a['cascadeIcd'] * single / 5.0
        return base, base + burst, 1.0
    if flag == 'arStormstring':
        return (b.d(False, fw=n['mainDamage']),
                b.d(True, fw=n['mainDamage'] * (1 + n['arcs'] * n['share'])), 1.0)
    if flag == 'arWinterLattice':
        price = 1 - el.get('fireEnergy', 0.0) * (1 - n['otherElements'])
        gain = pack_deaths(n['share'], a) if el.get('ice', 0.0) >= 0.1 else 1.0
        return price, price * gain, 1.0
    if flag == 'arEffigy':
        fs5 = n['ownSpell'] * (1 + n['max'] * n['share'])
        return b.d(False, fs=n['ownSpell']), b.d(True, fs=fs5), 1.0
    if flag == 'arCinderSigil':
        fh = el.get('fireHoly', 0.0)
        ign = n['igniteShare'] * min(1.0, a['weaponIntervalMs'] / (n['igniteTicks'] * n['igniteTickMs']))
        g = fh * (1 + ign + n['pulseShare']) + (1 - fh) * n['otherDamage']
        return g, g, 1.0
    if flag == 'arReliquary':
        ml = a['magicLevel%d' % b.level] if ('magicLevel%d' % b.level) in a else a['magicLevel1000']
        dmg = (n['damagePerLevel'] * b.level + n['damagePerMagicLevel'] * ml) / (n['pulseMs'] / 1000.0)
        heal = (n['healShare'] * b.health + n['healPerMagicLevel'] * ml) / (n['pulseMs'] / 1000.0)
        return n['ownDamage'] + dmg / b.dps1, n['ownDamage'] + 5 * dmg / b.dps5, b.surv(heal=heal)
    if flag == 'arExecutioner':
        t = (1 - n['priceAbove']) / n['price'] + (n['priceAbove'] - n['threshold'])
        g = 1.0 / t
        return b.d(False, fw=g, fs=g), b.d(True, fw=g, fs=g), 1.0
    if flag == 'arEarthbreaker':
        k = n['every']
        main = ((k - 1) * n['price'] + 1 + n['mainBonus']) / k
        slam = n['slamShare'] * (1 + n['mainBonus']) * min(4, n['maxTargets']) / k
        return b.d(False, fw=main), b.d(True, fw=main + slam), 1.0
    if flag == 'arRampage':
        g1 = 1 + n['maxStacks'] * n['damagePerStack'] * a['rampageUptime1']
        g5 = 1 + n['maxStacks'] * n['damagePerStack'] * a['rampageUptime5']
        return g1, g5, b.surv(taken=1 + n['maxStacks'] * n['takenPerStack'] * a['rampageUptime5'])
    if flag == 'arLastStand':
        cut = n['reduction'] * n['durationMs'] / n['cooldownMs']
        return 1.0, 1.0, b.surv(taken=1 - cut, heal_taken=n['healingTaken'])
    if flag == 'arLongshot':
        fw = 1 + min(n['cap'], n['perSqm'] * max(0, a['longshotSqm'] - n['minRange']))
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'arOpeningShot':
        def fw(hits):
            return (1 + n['bonus'] + (hits - 1) * n['price']) / hits
        return b.d(False, fw=fw(a['hitsPerTarget1'])), b.d(True, fw=fw(a['hitsPerTarget5'])), 1.0
    if flag == 'arHobble':
        fw = n['price'] * (1 - a['hobbled']) + (1 + n['bonus']) * a['hobbled']
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'arMomentum':
        g = 1 + min(n['cap'], n['bonusPer'] * int(a['speedAbove'] // n['per'])) / 100.0
        return b.d(False, fw=g, fs=g), b.d(True, fw=g, fs=g), b.surv(taken=n['taken'])
    if flag == 'arAttunement':
        e, lk = el.get('elemental', 0.0), el.get('locked', 0.0)
        g = (1 - e) + e * (lk * n['locked'] + (1 - lk) * n['others'])
        return b.d(False, fw=g, fs=g), b.d(True, fw=g, fs=g), 1.0
    if flag == 'arOpenHand':
        # fists of the Monk's attack instead of the weapon: the weapon part x the class's assumed ratio (O452 measured the
        # Templar line, the Berserker and the Thief: `measured`)
        fw = a['openHand'].get(b.cls)
        if fw is None:
            return None
        return b.d(False, fw=fw), b.d(True, fw=fw), 1.0
    if flag == 'arSnarewright':
        sn = a['snareShare']
        g = sn * (1 + n['damage']) * (1 + n['traps'] / 4.0) + (1 - sn) * n['otherDamage']
        return g, g, 1.0
    del f
    return None


# ------------------------------------------------------------------------------------------------ the table
def builds(levels):
    """{(class, level): Build} of the class builds without a keystone"""
    cfg = load_config()
    parts = measured_parts()
    gap = SV.dump([1000])['balance']['gap']
    res = SV.table([lv - int(gap) for lv in levels])
    out = {}
    for lv in levels:
        hunt = res[lv - int(gap)]
        for cls in ORDER:
            ms = cfg['minionShare'].get(cls, {}).get(str(lv), 0.0)
            w1, w5 = parts[(cls, lv)]
            d1, d5 = CD.dps(SV.name(cls), lv)
            out[(cls, lv)] = Build(cls, lv, w1, w5, ms, d1, d5, hunt['rows'][cls], hunt['pack'])
    return out


def evaluate(flag, cls, lv, b, cfg, nums):
    """{'kind', 'd1', 'd5', 's', 'value', 'spec', 'why'}"""
    a = cfg['assume']
    PHYSICAL[0] = a['physicalTaken']
    el = cfg['elements'].get(cls, {})
    meas = cfg['measured'].get(flag, {}).get(cls, {}).get(str(lv))
    if flag in cfg['party']:
        kind, why = 'party', cfg['party'][flag]
        price = nums.get(flag, {}).get('ownDamage', 1.0)
        d1 = d5 = price
        s = 1.0
    elif meas:
        kind, why = 'measured', 'O452'
        d1, d5, s = meas['d1'], meas['d5'], meas['s']
    else:
        row = formula(flag, nums.get(flag, {}), b, a, el)
        if row is not None:
            kind, why = 'model', ''
            d1, d5, s = row
        elif flag in cfg['assumed']:
            r = cfg['assumed'][flag]
            kind, why = 'assumed', r['why']
            d1, d5, s = r['d1'], r['d5'], r['s']
        else:
            return {'kind': 'missing', 'd1': 1.0, 'd5': 1.0, 's': 1.0, 'value': 1.0, 'spec': 1.0, 'why': 'no formula'}
    value = (d1 + d5) / 2.0 * s ** cfg['survivalWeight']
    return {'kind': kind, 'd1': d1, 'd5': d5, 's': s, 'value': value, 'spec': max(d1, d5, s), 'why': why}


def table(levels=None):
    cfg = load_config()
    levels = levels or [int(x) for x in cfg['levels']]
    holds, nums = numbers()
    bs = builds(levels)
    rows = []
    for cls in ORDER:
        for flag in sorted(holds.get(cls, ())):
            for lv in levels:
                r = evaluate(flag, cls, lv, bs[(cls, lv)], cfg, nums)
                r.update(flag=flag, cls=cls, level=lv)
                rows.append(r)
    return rows


def problems(rows, cfg=None):
    cfg = cfg or load_config()
    lo, hi = 1 + cfg['band']['low'], 1 + cfg['band']['high']
    cap = 1 + cfg['specialtyCap']
    exc = cfg['exceptions']
    out = []
    for r in rows:
        key = '%s/%s' % (r['flag'], r['cls'])
        if r['kind'] == 'missing':
            out.append('%s: held by the class but has no formula, measured row, assumption or party reason' % key)
            continue
        if r['value'] > 1 + cfg['topRule'] + 1e-9:
            out.append('%s at %d: value %+.1f%% over the top rule +%d%% (no exception reaches past it)' % (
                key, r['level'], 100 * (r['value'] - 1), round(100 * cfg['topRule'])))
        if r['spec'] > cap + 1e-9:
            out.append('%s at %d: specialty %+.1f%% over the +%d%% rule' % (key, r['level'], 100 * (r['spec'] - 1),
                                                                         round(100 * cfg['specialtyCap'])))
        if key in exc:
            continue
        if not (lo - 1e-9 <= r['value'] <= hi + 1e-9):
            out.append('%s at %d: value %+.1f%% outside %+d%%..%+d%%' % (key, r['level'], 100 * (r['value'] - 1),
                                                                        round(100 * cfg['band']['low']), round(100 * cfg['band']['high'])))
    held = {'%s/%s' % (r['flag'], r['cls']) for r in rows}
    outside = {'%s/%s' % (r['flag'], r['cls']) for r in rows if not (lo - 1e-9 <= r['value'] <= hi + 1e-9)}
    for key in exc:
        if key not in held:
            out.append('exception %s: no class holds that keystone' % key)
        elif key not in outside:
            out.append('exception %s: inside the band at every level now, drop it' % key)
    return out


def pct(x):
    return '%+.0f%%' % (100 * (x - 1))


def report(rows, detail=False, only=None):
    lines = ['| Class | Keystone | Kind | Level | 1 target | 5 targets | Survival | Value | Specialty |',
             '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        if only and r['cls'] != only:
            continue
        if not detail and r['kind'] == 'party':
            continue
        lines.append('| %s | %s | %s | %d | %s | %s | %s | %s | %s |' % (
            SV.name(r['cls']), r['flag'], r['kind'], r['level'], pct(r['d1']), pct(r['d5']), pct(r['s']), pct(r['value']),
            pct(r['spec'])))
    return '\n'.join(lines)


def summary(rows, cfg=None):
    cfg = cfg or load_config()
    lo, hi = 1 + cfg['band']['low'], 1 + cfg['band']['high']
    kinds = {}
    for r in rows:
        kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
    vals = [r['value'] for r in rows if r['kind'] != 'party']
    inside = sum(1 for v in vals if lo - 1e-9 <= v <= hi + 1e-9)
    return ('%d builds (%s); value inside the band: %d of %d; median %s, lowest %s, highest %s' % (
        len(rows), ', '.join('%s %d' % kv for kv in sorted(kinds.items())), inside, len(vals),
        pct(statistics.median(vals)), pct(min(vals)), pct(max(vals))))


def csv_text(rows):
    """the committed table (data/spells/keystone_model.csv): one row per class, keystone and level, rounded"""
    lines = [','.join(CSV_COLUMNS)]
    for r in rows:
        lines.append('%s,%s,%d,%s,%.3f,%.3f,%.3f,%.3f,%s' % (r['cls'], r['flag'], r['level'], r['kind'], r['d1'], r['d5'],
                                                             r['s'], r['value'], SOURCES.get(r['flag'], '')))
    return '\n'.join(lines) + '\n'


def main(argv):
    argv = SU.from_argv(argv)
    if SU.active():
        print(SU.banner())
    rows = table()
    only = argv[argv.index('--class') + 1] if '--class' in argv else None
    print(report(rows, '--detail' in argv, only))
    print(summary(rows))
    text = csv_text(rows)
    if '--write' in argv:
        if not SU.active():
            print('--write takes the default mode (spell upgrades on), not --today')
            return 2
        with open(TABLE_CSV, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('wrote %s (%d rows)' % (os.path.relpath(TABLE_CSV, SERVER), len(rows)))
    if '--check' in argv:
        errs = problems(rows)
        if SU.active():
            try:
                with open(TABLE_CSV, encoding='utf-8') as f:
                    held = f.read()
            except OSError:
                held = ''
            if held != text:
                errs.append('data/spells/keystone_model.csv is stale: run python3 -I server/tools/keystone_model.py --write')
        for e in errs:
            print('FAIL ' + e)
        print('keystone check: %s' % ('%d failure(s)' % len(errs) if errs else 'ok'))
        return 1 if errs else 0
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
