#!/usr/bin/env python3
"""The hits of the act bosses of the campaign against the median class (O989, owner 2026-12-12 "Sim"; computed, not measured).

usage: python3 -I server/tools/campaign_boss_model.py [--check] [--hits] [--nocap] [--level N] [--sustain] [--upgrades | --today]

The trigger: the live run O981 c. Caelith (the act 6 boss, level 400, planned for one player of level 400) killed a level 500 Mystic tester
in about 20 s, one hit taking 57% of its health. The kill time of every act boss is held by boss_length_model.py CAMPAIGN_BOSSES (150 s for
the median class alone at the zone level); nothing held its hits. This model does, at the boss's planned level (refLevel = the file's
<level>, one player):

  hit       the biggest roll of every attack of the boss file through what the game does to a boss's hit: the engine's level bonus
            (1 + monsterBonusDamage x the boss level, chaos_constants.lua MONSTER_BONUS_DAMAGE), the late-game physical boost of
            monster_damage.lua on melee and physical, the boss's own multipliers at their worst (boss_mechanics_config.lua: the soft
            enrage at its maximum, every add of an empower phase alive, the debuff at its full stack), then each class's layers
            (survival_model.py: armour, absorbs, toughness) against its pool. NOT the pack pace (pace.lua never paces a boss) and NOT
            the monster tier (a boss keeps its stats): survival_model.monster_dps applies both and gave the act bosses 0.6 of their
            real hit at level 400, which is how the 57% hit got past the models.
  marked    the biggest share of the boss's telegraphs and timed mechanics (the scripted hit of a share of the maximum health,
            boss_mechanics.lua: no level bonus, no boss multiplier) against the class's pool
  cap       campaign_bosses_config.lua hitCap (O989): one plain hit at most `share` (0.40) of the pool, a marked one `telegraph` (0.60),
            the rule of the pinnacle bosses (O690); the damage it leaves is E[min(roll, cap)] / E[roll] per attack and class (rolls even
            between the XML's min and max)
  alive     the median class under the boss's sustained damage (the plain attacks at the typical multiplier: the debuff at half its
            stack, no enrage, no add; the marked attacks at bal.marksTaken of their cadence): seconds to die with no heal (burst) and
            damage over healing (pressure), survival_model.survive with the median build of each class
  length    the solo kill seconds of the median class: boss_length_model.py (the file health x the level factor x H against the typical
            damage x the uptime)

  sustain   (owner 2026-12-18, live runs AC4 / AC6) the mana a shield class of the Mystic line pays a second for the boss's sustained
            damage at the levels a player reaches the boss at, against the zone's mana potion at the measured drinking pace plus its mana
            spread over the fight x a margin, the drain and the kill scaled by a live run where there is one (Grael: AC7):
            campaign_boss_balance_config.lua `sustain`; --sustain prints it (the bosses without a live run as a report)

The limits and their reasons are data/scripts/chaos/campaign_boss_balance_config.lua. --hits prints the table before and after the cap,
--nocap the model without it, --level N every boss against a player of level N (the live tester's 500 for Caelith: --level 500).
Numbers from Lua: tools/campaign_boss_numbers.lua (luajit, or LUAJIT=lua5.3).
"""
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import boss_length_model as BL  # noqa: E402
import guardian_model as GM  # noqa: E402
import survival_model as S  # noqa: E402
import spell_upgrade_model as SU  # noqa: E402  the spell upgrades switch (O686 phase 3): the heal spells' gain, the boss health x H

SERVER = os.path.normpath(os.path.join(HERE, '..'))
FOLDER = os.path.join(SERVER, 'data', 'monster', 'monsters', 'chaos', 'campaign_bosses')
CONSTANTS = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'chaos_constants.lua')

_nums = []


def lua_bin():
    return os.environ.get('LUAJIT', 'luajit')


def numbers():
    if not _nums:
        out = subprocess.run([lua_bin(), os.path.join('tools', 'campaign_boss_numbers.lua')], cwd=SERVER, check=True,
                             capture_output=True, text=True).stdout
        _nums.append(json.loads(out))
    return _nums[0]


def engine_bonus():
    """config.lua monsterBonusDamage as chaos_constants.lua keeps it (MONSTER_BONUS_DAMAGE)"""
    m = re.search(r'local MONSTER_BONUS_DAMAGE = ([0-9.]+)', S.read(CONSTANTS))
    return float(m.group(1))


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def cap_settings(nums=None, nocap=False):
    """(on, share, telegraph) of campaign_bosses_config.lua hitCap; (False, 0, 0) with --nocap"""
    nums = nums or numbers()
    c = nums['cfg'].get('hitCap') or {}
    if nocap:
        return False, 0.0, 0.0
    share, tel = num(c.get('share')), num(c.get('telegraph'))
    return bool(c.get('enabled')) and share > 0 and tel > 0, share, tel


def xml_text(boss):
    return S.read(os.path.join(FOLDER, boss['file']))


def rolls(text):
    """the plain attacks of the file: GM-style {name, kind, lo, hi, weight} (pinnacle_model.xml_rolls)"""
    block = re.search(r'<attacks>(.*?)</attacks>', text, re.S)
    out = []
    for tag in re.findall(r'<attack\s[^>]*>', block.group(1) if block else ''):
        nm = (S.attr(tag, 'name') or '').lower()
        lo, hi = abs(int(S.attr(tag, 'min', '0'))), abs(int(S.attr(tag, 'max', '0')))
        if hi <= 0 and lo <= 0:
            continue
        lo, hi = min(lo, hi), max(lo, hi)
        kind = 'melee' if nm == 'melee' else 'physical' if nm in ('physical', 'bleed') else 'element'
        chance = 100 if kind == 'melee' else int(S.attr(tag, 'chance', '100'))
        interval = int(S.attr(tag, 'interval', '2000'))
        out.append({'name': nm, 'kind': kind, 'lo': float(lo), 'hi': float(hi),
                    'rate': chance / 100.0 / (interval / 1000.0)})
    return out


def soft_enrage(spec, seconds):
    """boss_mechanics_core G.softEnrage: +perMin a minute past `at`, at most maxMult"""
    if not spec or seconds < spec.get('at', 0):
        return 1.0
    return min(spec.get('maxMult', 2.0), 1 + spec.get('perMin', 0.1) * (seconds - spec['at']) / 60.0)


def boss_mult(profile, typical=False, slow=None):
    """the boss's own multiplier of a plain hit (boss_mechanics_core G.damageDealtMult x G.stackMult): at its worst in a fight of `slow`
    seconds (the soft enrage reached by then, every add of an empower phase alive, the full debuff stack), or the typical one"""
    m = 1.0
    d = profile.get('debuff')
    if typical:
        if d:
            m *= 1 + d.get('perStack', 0) * d.get('max', 0) / 2.0
        return m
    se = profile.get('softEnrage')
    if se:
        m *= soft_enrage(se, slow if slow is not None else float('inf'))
    for a in profile.get('adds') or []:
        if a.get('mode') == 'empower':
            m *= 1 + a.get('perAdd', 0.1) * a.get('count', 1)
    if d:
        m *= 1 + d.get('perStack', 0) * d.get('max', 0)
    return m


def hit_base(d, boss_level, kind):
    """XML roll -> the hit before the player's layers: the engine's level bonus, the physical boost; no pace, no tier (a boss)"""
    f = 1 + engine_bonus() * boss_level
    if d['boost'].get('enabled', True) and (kind != 'element' or d['boost'].get('elemental')):
        f *= 1 + S.boost_percent(d['boost']['points'], boss_level) / 100.0
    return f


def layer(row, kind):
    if kind == 'element':
        return (1 - row['absorbElem']) * row['toughness']
    return (1 - row['armourRed']) * (1 - row['absorbPhys']) * row['toughness']


def warn_seconds(difficulty):
    """boss_mechanics_core G.warnMs: 3.0 s at difficulty 0 down to 1.5 s at 1"""
    return max(1.5, 3.0 - 1.5 * min(1.0, difficulty))


def marked_shares(profile):
    """[share] of every marked hit one player can take alone (a soak alone: its total; nobody in it: missShare)"""
    out = [t['share'] for t in profile.get('telegraphs') or []]
    for m in profile.get('timed') or []:
        if m.get('groupOnly'):
            continue
        if m['kind'] == 'soak':
            out.append(max(num(m.get('total')), num(m.get('missShare'))))
        else:
            out.append(num(m.get('share')))
    return out


def marks_rate(profile, taken, kept):
    """the marked attacks as a share of the max health a second (pinnacle_model.marks_share, one player)"""
    diff = profile.get('difficulty', 0.2)
    every = max(warn_seconds(diff) + profile.get('gapMs', 1500) / 1000.0, profile.get('every', 9000) * (1 - 0.25 * diff) / 1000.0)
    tel = profile.get('telegraphs') or []
    out = 0.0
    if tel:
        # one phase's telegraphs run at a time; their mean stands for the fight
        out += statistics.mean(t['share'] * kept(t['share']) for t in tel) * taken / every
    for m in profile.get('timed') or []:
        if m.get('groupOnly'):
            continue
        share = num(m.get('missShare')) if m['kind'] == 'soak' else num(m.get('share'))
        out += share * kept(share) * taken / (m.get('every', 40000) / 1000.0)
    return out


def kill_seconds(boss, uptime):
    """the median class alone: the fight health (file x the level factor x H) over the typical damage x uptime (boss_length_model.py)"""
    health = BL.committed_health(FOLDER).get(boss['file'], 0) * BL.level_factor(boss['level']) * SU.health(boss['level'])
    return health / (BL.one_target(boss['level']) * uptime)


def boss_row(boss, profile, player_level=None, nocap=False):
    """one act boss against the 21 classes at its level (or `player_level`)"""
    nums = numbers()
    bal = nums['bal']
    on, share, tshare = cap_settings(nums, nocap)
    pl = int(player_level or boss['level'])
    d = S.dump([pl])
    sb = d['balance']
    gear, varm = S.gear_curves(), S.vocation_armour()
    text = xml_text(boss)
    atks = rolls(text)
    worst = boss_mult(profile, slow=bal['limits']['slowKill'] * BL.CAMPAIGN_SECONDS[1])
    typ = boss_mult(profile, typical=True)
    base = {k: hit_base(d, boss['level'], k) for k in ('melee', 'physical', 'element')}
    marks = marked_shares(profile)
    tmax = max(marks) if marks else 0.0

    def pack(ret):
        p = {'melee': 0.0, 'physical': 0.0, 'element': 0.0, 'meleeHits': 0.0}
        for i, a in enumerate(atks):
            p[a['kind']] += (a['lo'] + a['hi']) / 2.0 * a['rate'] * base[a['kind']] * typ * ret[i]
            if a['kind'] == 'melee':
                p['meleeHits'] += a['rate']
        return p
    rows = []
    for cls in S.ORDER:
        full = pack([1.0] * len(atks))
        cands = [(S.survive(d, sb, cls, pl, b, full, gear, varm), b) for b in d['builds'][cls][str(pl)]]
        cands.sort(key=lambda c: c[0]['burst'])
        r0, build = cands[len(cands) // 2]
        # the biggest plain roll at the worst multiplier, as a share of the pool and of the health (O983: the cap holds both)
        hits = [a['hi'] * base[a['kind']] * worst * layer(r0, a['kind']) for a in atks]
        top = max(hits) if hits else 0.0
        ret = [1.0] * len(atks)
        if on:
            ret = [GM.uniform_retention(a['lo'] * base[a['kind']] * typ * layer(r0, a['kind']),
                                        a['hi'] * base[a['kind']] * typ * layer(r0, a['kind']),
                                        share * min(r0['pool'], r0['health'])) for a in atks]
        r = dict(S.survive(d, sb, cls, pl, build, pack(ret), gear, varm))
        plain = r['damage']

        def kept(s, r=r):
            hit = s * r['health'] / r['pool']
            return min(1.0, tshare / hit) if (on and hit > 0) else 1.0
        r['damage'] += marks_rate(profile, bal['marksTaken'], kept) * r['health']
        r['plainDamage'] = plain
        r['burst'] = r['pool'] / r['damage'] if r['damage'] > 0 else float('inf')
        r['pressure'] = r['damage'] / r['heal'] if r['heal'] > 0 else float('inf')
        r['top'] = top
        r['topPool'] = top / r['pool']
        r['topHealth'] = top / r['health']
        capped_hit = min(top, share * r['pool'], share * r['health']) if on else top
        r['topCapped'] = capped_hit / r['pool']
        r['topCappedHealth'] = capped_hit / r['health']
        r['mark'] = tmax * r['health'] / r['pool']
        r['markCapped'] = min(r['mark'], tshare) if on else r['mark']
        tot = sum((a['lo'] + a['hi']) / 2.0 * a['rate'] * base[a['kind']] for a in atks)
        r['retention'] = sum((a['lo'] + a['hi']) / 2.0 * a['rate'] * base[a['kind']] * ret[i] for i, a in enumerate(atks)) / tot if tot else 1.0
        rows.append(r)
    med = {k: statistics.median(r[k] for r in rows) for k in ('topPool', 'topHealth', 'topCapped', 'topCappedHealth', 'burst', 'pressure',
                                                              'mark', 'markCapped', 'retention')}
    weakest = min(rows, key=lambda r: r['burst'])
    hardest = max(rows, key=lambda r: r['topHealth'])
    return {'boss': boss, 'profile': profile, 'level': pl, 'rows': rows, 'med': med, 'weakest': weakest, 'hardest': hardest,
            'worstMult': worst, 'typMult': typ, 'markMax': tmax, 'cut': sum(1 for r in rows if on and r['topHealth'] > share),
            'retMean': statistics.mean(r['retention'] for r in rows), 'retWorst': min(r['retention'] for r in rows),
            'kill': kill_seconds(boss, 0.85)}


def sustain_rows(nums=None):
    """campaign_boss_balance_config.lua `sustain`: per boss, player level and class of the Mystic line the mana a second the shield pays
    (the model's sustained damage, plain and marked) against the zone's mana potions and the class's mana spread over the kill x margin"""
    nums = nums or numbers()
    out = []
    by = {b['name'].lower(): b for b in nums['cfg']['bosses']}
    for key, s in sorted((nums['bal'].get('sustain') or {}).items()):
        boss = by.get(key)
        if not boss:
            out.append({'boss': key, 'missing': True})
            continue
        health = BL.committed_health(FOLDER).get(boss['file'], 0) * BL.level_factor(boss['level']) * SU.health(boss['level'])
        potion = (s['potion'][0] + s['potion'][1]) / 2.0 * s['drinksPerMinute'] / 60.0
        for level in s['levels']:
            r = boss_row(boss, nums['profiles'].get(key, {}), level)
            kill = health / (BL.one_target(level) * 0.85) * s.get('killScale', 1.0) + s.get('phaseSeconds', 0)
            for cls in s['classes']:
                row = next((x for x in r['rows'] if x['class'] == cls), None)
                if row is None:
                    out.append({'boss': boss['name'], 'level': level, 'class': cls, 'missing': True})
                    continue
                drain = row['damage'] * s.get('liveScale', 1.0)
                net = drain - potion
                out.append({'boss': boss['name'], 'level': level, 'class': cls, 'drain': drain, 'model': row['damage'],
                            'report': bool(s.get('report')), 'potion': potion,
                            'budget': potion + row['mana'] / (kill * s['margin']), 'mana': row['mana'], 'kill': kill,
                            'lasts': row['mana'] / net if net > 0 else float('inf')})
    return out


def print_sustain(rows):
    print('mana shield against the potions of the zone (campaign_boss_balance_config.lua sustain)')
    print('boss        level class          model/s  drain/s  potions/s  budget/s   mana   lasts s   kill s')
    for x in rows:
        if x.get('missing'):
            print('%-11s %s: not in the model' % (x['boss'], x.get('class', '')))
            continue
        lasts = 'never' if x['lasts'] == float('inf') else '%.0f' % x['lasts']
        state = 'report' if x['report'] else ('ok' if x['drain'] <= x['budget'] + 1e-9 else 'FAIL')
        print('%-11s %5d %-13s %8.1f %8.1f %10.1f %9.1f %6.0f %9s %8.0f  %s' % (x['boss'], x['level'], x['class'], x['model'], x['drain'],
                                                                              x['potion'], x['budget'], x['mana'], lasts, x['kill'],
                                                                              state if x['drain'] <= x['budget'] + 1e-9 or x['report']
                                                                              else 'FAIL'))
        if x['report'] and x['drain'] > x['budget'] + 1e-9:
            print('%-11s       %s over the budget (report only)' % ('', x['class']))


def table(player_level=None, nocap=False):
    nums = numbers()
    out = []
    for b in nums['cfg']['bosses']:
        out.append(boss_row(b, nums['profiles'].get(b['name'].lower(), {}), player_level, nocap))
    return out


def print_table(rs, nocap=False):
    on, share, tshare = cap_settings(numbers(), nocap)
    print('act bosses of the campaign (O989): cap %s (plain %.0f%%, marked %.0f%% of the pool)' % (
        'on' if on else 'OFF', 100 * share, 100 * tshare))
    print('%-20s %5s %5s | %-26s %-15s %-10s | %6s %6s %6s | %5s %4s %9s' % (
        'boss', 'level', 'vs', 'biggest plain hit (hp)', 'after the cap', 'marked', 'die s', 'weak s', 'press', 'kill', 'cut', 'kept'))
    for r in rs:
        m, h = r['med'], r['hardest']
        print('%-20s %5d %5d | %4.0f%% (%-12s %4.0f%%) | %4.0f%% (%4.0f%%)   | %3.0f->%3.0f%% | %6.1f %6.1f %6.2f | %5.0f %4d %4.2f/%4.2f' % (
            r['boss']['name'][:20], r['boss']['level'], r['level'], 100 * m['topHealth'], h['class'], 100 * h['topHealth'],
            100 * m['topCappedHealth'], 100 * h['topCappedHealth'], 100 * r['markMax'], 100 * min(r['markMax'], tshare) if on else 100 * r['markMax'],
            m['burst'], r['weakest']['burst'], m['pressure'], r['kill'], r['cut'], r['retMean'], r['retWorst']))
    print('hp: the median class (the class it hits hardest) as a share of the maximum health; marked: the biggest share of the health its')
    print('fight marks; die s: seconds the median class lives with no heal, weak s: the class that dies first; press: damage over healing;')
    print('kill: seconds of the median class alone (boss_length_model.py); cut: classes whose biggest roll the plain cap cuts; kept: the')
    print('damage the cap leaves, the mean class / the hardest hit one')


def problems(nums=None):
    nums = nums or numbers()
    bal = nums['bal']
    lim = bal['limits']
    hc = bal['hitCap']
    bad = []
    c = nums['cfg'].get('hitCap')
    if not isinstance(c, dict):
        return ['campaign_bosses_config.lua has no hitCap block']
    for key in ('share', 'telegraph'):
        v = c.get(key)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0 < v <= 1):
            bad.append('hitCap.%s is %r, not a share of the pool in (0, 1]' % (key, v))
    if c.get('enabled') is not True:
        bad.append('hitCap.enabled is %r: the model, the README and the bots assume the cap' % (c.get('enabled'),))
    if bad:
        return bad
    if abs(c['share'] - hc['share']) > 1e-9 or abs(c['telegraph'] - hc['telegraph']) > 1e-9:
        bad.append('hitCap %s / %s is not campaign_boss_balance_config.lua hitCap %s / %s (the reasoned numbers)' % (
            c['share'], c['telegraph'], hc['share'], hc['telegraph']))
    if c['share'] * hc['survives'] > 1 - hc['left'] + 1e-9:
        bad.append('hitCap.share %s: %d plain hits in a row leave less than %.0f%% of a full pool' % (c['share'], hc['survives'], 100 * hc['left']))
    if not (c['share'] < c['telegraph'] <= hc['telegraphMax']):
        bad.append('hitCap.telegraph %s is not above the plain share %s and at most %s' % (c['telegraph'], c['share'], hc['telegraphMax']))
    for r in table():
        name = r['boss']['name']
        m = r['med']
        if m['topHealth'] > lim['medianHit']:
            bad.append('%s: the median class\'s biggest plain hit is %.0f%% of its health, the limit %.0f%% (lighten the file\'s attacks)' % (
                name, 100 * m['topHealth'], 100 * lim['medianHit']))
        if r['hardest']['topCappedHealth'] > c['share'] + 1e-9:
            bad.append('%s: a plain hit takes %.0f%% of the %s\'s health after the cap' % (name, 100 * r['hardest']['topCappedHealth'],
                                                                                          r['hardest']['class']))
        if r['markMax'] > c['telegraph'] + 1e-9:
            bad.append('%s: a marked attack is %.0f%% of the health, above the marked cap %.0f%%' % (name, 100 * r['markMax'], 100 * c['telegraph']))
        if m['topHealth'] + r['markMax'] > lim['medianPair'] + 1e-9:
            bad.append('%s: the median class\'s biggest plain hit and the biggest marked one take %.0f%% of its health, the limit %.0f%%' % (
                name, 100 * (m['topHealth'] + r['markMax']), 100 * lim['medianPair']))
        if m['burst'] < lim['medianSeconds']:
            bad.append('%s: the median class lives %.1f s with no heal, the limit %d s' % (name, m['burst'], lim['medianSeconds']))
        if r['weakest']['burst'] < lim['weakestSeconds']:
            bad.append('%s: the %s lives %.1f s with no heal, the limit %d s' % (name, r['weakest']['class'], r['weakest']['burst'], lim['weakestSeconds']))
        if not (lim['pressure'][0] <= m['pressure'] <= lim['pressure'][1]):
            bad.append('%s: the median class\'s pressure %.2f is outside %.2f-%.2f' % (name, m['pressure'], lim['pressure'][0], lim['pressure'][1]))
        if r['retMean'] < lim['retention']['mean'] or r['retWorst'] < lim['retention']['worst']:
            bad.append('%s: the cap leaves %.2f of the damage on the mean class, %.2f on the worst (limits %.2f / %.2f): the file hits too hard' % (
                name, r['retMean'], r['retWorst'], lim['retention']['mean'], lim['retention']['worst']))
        lo, hi = BL.CAMPAIGN_SECONDS
        if not (lo * (1 - lim['killTol']) <= r['kill'] <= hi * (1 + lim['killTol'])):
            bad.append('%s: the median class kills it in %.0f s, outside %d-%d s' % (name, r['kill'], lo, hi))
    for x in sustain_rows(nums):
        if x.get('missing'):
            bad.append('sustain %s %s: no such act boss or class' % (x['boss'], x.get('class', '')))
        elif not x['report'] and x['drain'] > x['budget'] + 1e-9:
            bad.append('%s at level %d: the %s\'s shield pays %.1f mana a second, the potions of the zone and its mana give %.1f (the mana '
                       'lasts %.0f s of a %.0f s kill)' % (x['boss'], x['level'], x['class'], x['drain'], x['budget'], x['lasts'], x['kill']))
    return bad


def main(argv):
    argv = SU.from_argv(argv)
    if SU.active():
        print(SU.banner())
    nocap = '--nocap' in argv
    level = None
    if '--level' in argv:
        level = int(argv[argv.index('--level') + 1])
    if '--check' in argv:
        bad = problems()
        for b in bad:
            print('FAIL ' + b)
        if not bad:
            lim = numbers()['bal']['limits']
            print('campaign boss check: ok (7 act bosses at their level: the median class\'s biggest hit at most %.0f%% of its health, '
                  'every hit under the cap %.0f%% / marked %.0f%%, the median class lives %d s and more with no heal, the length of '
                  'boss_length_model.py)' % (100 * lim['medianHit'], 100 * numbers()['cfg']['hitCap']['share'],
                                             100 * numbers()['cfg']['hitCap']['telegraph'], lim['medianSeconds']))
        return 1 if bad else 0
    if '--sustain' in argv:
        print_sustain(sustain_rows())
        return 0
    print_table(table(level, nocap), nocap)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
