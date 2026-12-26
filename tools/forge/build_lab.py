#!/usr/bin/env python3
"""One character on the balance models of server/tools, for the Forge's build lab (O1155): damage on one and on five targets, health,
healing, how long it lives in a pack and how long each boss takes. Reads only.

usage: python3 -I tools/forge/build_lab.py open|run|best < JSON   -> JSON
  open  {"class", "level"}: what the character can pick (tree builds, named rotations, attack spells, keystones, cards, jewels)
  run   {"builds": [{...}, ...], "bosses": {key: ref}}: the numbers of each build
  best  {"class", "level"}: every tree build x rotation x keystone, the best first
A program of its own: a config changed in the Forge is read again on every run.

The typical character is the anchor: class_dps_model.py for its damage, survival_model.py for its life. A pick moves it by a factor:
  tree      tree_jewels_model.damage of the build's stats over the same of the class's middle Auto build; jewels add their stats
  rotation  rotation_sim.py: the set's damage over the set the class model stands on, on the spell part of the damage only
  gear      the points above or under the piece a character of that level is expected to wear (install_gear_sets.py curves)
  cards     card_set_model.value on the spells of the chosen rotation, set bonus included
  keystone  keystone_model.py (measured, modelled or assumed, as its table says)
"""
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..', '..', 'server')
CHAOS = os.path.join(SERVER, 'data', 'scripts', 'chaos')
sys.path.insert(0, os.path.join(SERVER, 'tools'))
import card_set_model as CS  # noqa: E402
import class_dps_model as DPS  # noqa: E402
import install_gear_sets as GEAR  # noqa: E402
import keystone_model as KS  # noqa: E402
import rotation_sim as R  # noqa: E402
import survival_model as SURV  # noqa: E402
import tree_jewels_model as TREE  # noqa: E402

LABEL = {v: k for k, v in DPS.KEY.items()}
MAX_KEYSTONES, MAX_CARDS, MAX_JEWELS = 3, CS.SLOTS, 3
WEAPONS = {'melee': 'attack', 'fist': 'attack', 'distance': 'bow'}
SKILL_OF = {'melee': ('skillSword', 'skillAxe', 'skillClub'), 'distance': ('skillDist',), 'fist': ('skillFist',), 'caster': ('magicPoints', 'magiclevelpoints')}
# the mods of an item the models have a place for; every other one is named in `left`
COUNTED = {'attackspeed', 'bossdamage', 'dodge', 'monsterreduction'}


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def tree_names():
    """{class_build: name} of passive_builds_config.lua, by the build's own id"""
    return dict(re.findall(r'\{id = "(\w+)", name = "([^"]+)"', read(os.path.join(CHAOS, 'passive_builds_config.lua'))))


def keystone_names():
    return dict(re.findall(r'\b((?:ks|ar|ct)\w+) = \{name = "([^"]+)"', read(os.path.join(CHAOS, 'keystone_labels_config.lua'))))


def spaced(flag):
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', re.sub(r'^(?:ks|ar|ct)', '', flag))


class Lab(object):
    """everything one class needs at one level"""

    def __init__(self, cls, level):
        if cls not in DPS.KEY:
            raise SystemExit('unknown class')
        self.cls, self.key, self.level = cls, DPS.KEY[cls], max(8, min(2500, int(level)))
        self.kind = R.CLASS_KIND[cls]
        self.tree = TREE.numbers([self.level])
        self.rows = {r['id']: r['full'] for r in self.tree['builds'][self.key][str(self.level)]}
        self.points = {r['id']: r['points'] for r in self.tree['builds'][self.key][str(self.level)]}
        self.spells, self.model = R.load_all()
        self.dps = DPS.dps(cls, self.level)
        ends = [KS.measured_parts()[(self.key, lv)] for lv in DPS.LEVELS]
        self.weapon = tuple(SURV.lin([(lv, e[i]) for lv, e in zip(DPS.LEVELS, ends)], self.level) for i in (0, 1))
        self.sets = {}
        self.surv = self._survival()
        dmg = {k: self.tree_damage(s) for k, s in self.rows.items()}
        self.middle = statistics.median(dmg.values()) if dmg else 1.0

    # ------------------------------------------------------------------ life
    def _survival(self):
        d = SURV.dump([1000, self.level])
        bal = d['balance']
        hunting = max(1, self.level - int(bal['gap']))
        mons_all, pool = SURV.scaled_monsters(), SURV.read(SURV.POOL)
        pack = None
        for wide in (1, 3, 10, 30, 90):   # the scaled monsters of the pool begin at about level 600: below that a wider band is read
            mons = SURV.hunt(hunting, bal['band'] * wide, pool, mons_all)
            if mons:
                pack = SURV.pack_dps(d, bal, hunting, mons)
                if sum(pack[k] for k in ('melee', 'physical', 'element')) > 0:
                    break
        if not pack:
            raise SystemExit('no hunt monsters near this level')
        rows = {b['id']: b for b in d['builds'][self.key][str(self.level)]}
        return {'known': wide <= 3, 'd': d, 'bal': bal, 'pack': pack, 'rows': rows, 'gear': SURV.gear_curves(), 'varm': SURV.vocation_armour()}

    def live(self, tree, stats=None, armour=0.0, absorb=(0.0, 0.0)):
        """survival_model.survive of one tree build, with stats on top and armour points above the expected gear"""
        s = self.surv
        build = dict(s['rows'].get(tree) or next(iter(s['rows'].values())))
        for k, v in (stats or {}).items():
            if k in ('vitality', 'spirit', 'absorbPhysical', 'absorbAllElements'):
                build[k] = build.get(k, 0) + v
        build['absorbPhysical'] += absorb[0]
        build['absorbAllElements'] += absorb[1]
        curves, fit = s['gear']
        if armour:
            curves = dict(curves, boots=[(lv, v + armour) for lv, v in curves['boots']])
        return SURV.survive(s['d'], s['bal'], self.key, self.level, build, s['pack'], (curves, fit), s['varm'])

    def tree_damage(self, stats):
        return TREE.damage(self.tree['effects'], self.tree['classes'][self.key], stats)

    # ------------------------------------------------------------------ spells
    def pool(self, skill=0.0, attack=1.0):
        """{name: Spell} of the attack spells, for a character with `skill` points and `attack` x the weapon above the expected"""
        key = (round(skill, 3), round(attack, 4))
        if key not in self.sets:
            saved = R.stats

            def bumped(cls, level):
                env = dict(saved(cls, level))
                if self.kind == 'caster':
                    env['ML'] += skill
                else:
                    env['SK'] += skill
                    env['ATK'] *= attack
                    env['FIST'] *= attack
                    env['P'] = env['SK'] * (env['FIST'] if self.kind == 'fist' else env['ATK'])
                return env
            R.stats = bumped
            try:
                self.sets[key] = {s.name: s for s in R.variant_pool(self.spells, self.model, self.cls, self.level)}
            finally:
                R.stats = saved
        return self.sets[key]

    def named(self):
        if not hasattr(self, '_named'):
            self._named = {k: [s.name for s in v['rot']] for k, v in R.named_sets(self.spells, self.model, self.cls, self.level).items()}
        return self._named

    def cost(self):
        return {s['words']: s['mana'] for s in self.spells if self.cls in s['vocations'] and s['group'] == 'attack'}

    def rotate(self, names, skill=0.0, attack=1.0):
        pool = self.pool(skill, attack)
        rot = R.order([pool[n] for n in names if n in pool])
        if not rot:
            return {'d': (0.0, 0.0), 'gap': 0.0, 'mana': None, 'shares': {}}
        hits = []
        gap, one, five, runway, _ = R.set_stats(rot, self.cost(), self.cls, self.level)
        R.simulate(rot, hits=hits)
        name = {s.words: s.name for s in rot}
        t = [sum(h[i] for h in hits) or 1.0 for i in (1, 2)]
        shares = {}
        for _, h1, h5, words in hits:
            a = shares.setdefault(name[words], [0.0, 0.0])
            a[0] += h1 / t[0]
            a[1] += h5 / t[1]
        return {'d': (one, five), 'gap': gap, 'mana': None if runway == float('inf') else round(runway), 'shares': {k: tuple(v) for k, v in shares.items()},
                'order': [s.name for s in rot]}

    # ------------------------------------------------------------------ gear
    def expected(self, slot):
        """what a character of this level is expected to wear in a slot"""
        c = lambda k: GEAR.curve(k, self.level)  # noqa: E731
        fit = SURV.gear_curves()[1]
        weight = next(w for w, lst in self.surv['bal']['weight'].items() if self.key in lst)
        f = fit[{'heavy': 'H', 'medium': 'M', 'cloth': 'C'}[weight]]
        steps = lambda k: sum(1 for x in GEAR.STEPS[k] if self.level >= x)  # noqa: E731
        magic = self.kind == 'caster'
        out = {'armor': 0.0, 'skill': 0.0, 'attack': 0.0, 'elem': 0.0, 'phys': 0.0}
        if slot not in ('weapon', 'shield'):   # a set piece resists its element, in full on the body and the amulet: one of the six
            out['elem'] = c('absorb') * (1.0 if slot in ('armor', 'amulet') else 0.5) / 6.0
        if slot in ('helmet', 'armor', 'legs'):
            out['armor'] = c(slot) * f
            out['skill'] = steps('robe' if slot == 'armor' else 'cloth') if magic else steps('armorskill') if slot == 'armor' else 0
        elif slot == 'boots':
            out['armor'] = c('boots')
        elif slot in ('amulet', 'ring'):
            out['armor'] = max(0.0, c('jewel') - (slot == 'ring'))
            out['phys'] = max(0.0, c('jewel') - 1) if slot == 'ring' else 0.0
        elif slot == 'weapon':
            out['attack'] = c(WEAPONS.get(self.kind, 'attack')) if not magic else 0.0
            out['skill'] = steps('wandml' if magic else 'skill')
        elif slot == 'shield':
            out['skill'] = steps('magic') if magic else 0
        return out

    def wear(self, gear):
        """the sum of the chosen pieces against the expected ones: {skill, attack x, armour, absorb, crit, speed, boss, pool, taken}"""
        t = {'skill': 0.0, 'attack': 1.0, 'armour': 0.0, 'phys': 0.0, 'elem': 0.0, 'crit': 1.0, 'speed': 0.0, 'boss': 0.0, 'health': 0.0, 'mana': 0.0, 'taken': 1.0}
        left = set()
        for slot, a in (gear or {}).items():
            exp = self.expected(slot)
            n = lambda k: float(a.get(k) or 0)  # noqa: E731
            t['skill'] += max(n(k) for k in SKILL_OF[self.kind]) - exp['skill']
            t['armour'] += n('armor') - exp['armor']
            if slot == 'weapon' and exp['attack']:
                t['attack'] = max(0.05, (n('attack') + sum(n(k) for k in a if k.startswith('element'))) / exp['attack'])
            t['phys'] += n('absorbPercentPhysical') - exp['phys']
            t['elem'] += sum(n('absorbPercent' + e) for e in ('Fire', 'Ice', 'Earth', 'Energy', 'Holy', 'Death')) / 6.0 + n('absorbPercentPoison') / 6.0 - exp['elem']
            t['crit'] += min(100.0, n('criticalHitChance')) * n('criticalHitAmount') / 1e4
            t['health'] += n('maxHitPoints')
            t['mana'] += n('maxManaPoints')
            for part in str(a.get('mods') or '').split(','):
                k, _, v = part.strip().partition(':')
                if not k:
                    continue
                if k not in COUNTED:
                    left.add(k)
                elif k == 'attackspeed':
                    t['speed'] += float(v)
                elif k == 'bossdamage':
                    t['boss'] += float(v)
                else:
                    t['taken'] *= 1 - float(v) / 100.0
            left |= {k for k in ('lifeLeechAmount', 'manaLeechAmount') if n(k)}
        return t, sorted(left)

    # ------------------------------------------------------------------ one build
    def card_lines(self):
        cfg = self._cards()
        return [{'spell': f['spell'], 'spells': f['spells'], 'elements': f['elements']} for f in CS.class_cards(self.cls, cfg)]

    def _cards(self):
        if not hasattr(self, '_cfg'):
            self._cfg = CS.load_config()
            CS.SPELLS_NAT.clear()
            CS.SPELLS_NAT.update({n: e for n, (e, _) in CS.spell_data().items()})
            self._mult = CS.resistances()[0]
        return self._cfg

    def keystones(self):
        holds, _ = KS.numbers()
        return sorted(holds.get(self.key, ()))

    def stone(self, flag):
        if not hasattr(self, '_stones'):
            cfg = KS.load_config()
            near = min((int(x) for x in cfg['levels']), key=lambda x: abs(x - self.level))   # the model and its measured rows stand at 500 and 1000
            at = self if near == self.level else Lab(self.cls, near)
            minion = cfg['minionShare'].get(self.key, {}).get(str(near), 0.0)
            self._body = KS.Build(self.key, near, at.weapon[0], at.weapon[1], minion, at.dps[0], at.dps[1], at.live(at._default_tree()), at.surv['pack'])
            self._stones = (cfg, KS.numbers()[1], near)
        cfg, nums, near = self._stones
        return KS.evaluate(flag, self.key, near, self._body, cfg, nums)

    def _default_tree(self):
        order = sorted(self.rows, key=lambda k: self.tree_damage(self.rows[k]))
        return order[len(order) // 2]

    def run(self, b, bosses=None):
        tree = b.get('tree') if b.get('tree') in self.rows else self._default_tree()
        stats = dict(self.rows[tree])
        kinds = {k['key']: k['stats'][-1] for k in self.tree['jewels']['kinds']}
        jewels = [kinds[j] for j in (b.get('jewels') or [])[:MAX_JEWELS] if j in kinds]
        extra = TREE.add({}, jewels)
        t, left = self.wear(b.get('gear'))
        f_tree = self.tree_damage(TREE.add(stats, jewels)) / self.middle
        spells = [n for n in (b.get('spells') or []) if n in self.pool()][:R.MAX_SPELLS] or self.named().get(b.get('rotation')) or self.named().get('default') or []
        rot = self.rotate(spells, t['skill'], t['attack'])
        ref = self.rotate(self.named().get('default') or spells)
        sk = R.stats(self.cls, self.level)
        blow = 1.0 if self.kind == 'caster' else (sk['SK'] + t['skill']) / sk['SK'] * t['attack']
        # cards: at most five on; a line holds one element
        cfg = self._cards()
        lines = {f['spell']: f for f in CS.class_cards(self.cls, cfg)}
        choice = {}
        for k, el in list((b.get('cards') or {}).items())[:MAX_CARDS]:
            if k in lines and el in lines[k]['elements']:
                choice[k] = el
        counts = {}
        for el in choice.values():
            counts[el] = counts.get(el, 0) + 1
        made = next((el for el, n in counts.items() if n >= cfg['need'] and el in cfg['sets']), None)
        cards = CS.value(self.cls, cfg, self._mult, rot['shares'], choice, [0.0, 0.0], made) if choice else [0.0, 0.0]
        stones = [(f, self.stone(f)) for f in dict.fromkeys(b.get('keystones') or []) if f in self.keystones()][:MAX_KEYSTONES]
        d = []
        for i in (0, 1):
            w = self.weapon[i]
            part = rot['d'][i] / ref['d'][i] if ref['d'][i] else 0.0
            v = self.dps[i] * f_tree * t['crit'] * (w * blow * (1 + t['speed'] / 100.0) + (1 - w) * part * (1 + cards[i]))
            for _, s in stones:
                v *= s['d%d' % (1 if i == 0 else 5)]
            d.append(v)
        life = self.live(tree, extra, t['armour'], (t['phys'], t['elem']))
        plain = self.live(self._default_tree())
        body = KS.Build(self.key, self.level, self.weapon[0], self.weapon[1], 0.0, d[0], d[1], life, self.surv['pack'])
        s_stone = 1.0
        for _, s in stones:
            s_stone *= s['s']
        if made:
            s_stone *= CS.bonus_survival(body, cfg['sets'][made])
        pool = life['pool'] + t['health'] + (t['mana'] if life['pool'] > life['health'] else 0.0)
        taken = life['damage'] * t['taken']
        burst, sustain = pool / taken, life['heal'] / taken
        s = ((burst / plain['burst']) * (sustain / plain['sustain'])) ** 0.5 * s_stone
        value = (d[0] / self.dps[0] + d[1] / self.dps[1]) / 2 * s ** 0.5
        out = {'class': self.cls, 'level': self.level, 'tree': tree, 'spells': rot.get('order', []), 'gap': round(rot['gap'], 1), 'mana': rot['mana'],
               'shares': {k: [round(100 * x, 1) for x in v] for k, v in rot['shares'].items()}, 'one': round(d[0]), 'five': round(d[1]), 'typical': [round(x) for x in self.dps],
               'median': [round(x) for x in DPS.median_dps(self.level)], 'health': round(life['health'] + t['health']), 'mana_pool': round(life['mana'] + t['mana']), 'pool': round(pool),
               'armour': round(life['armour']), 'heal': round(life['heal']), 'taken': round(taken), 'known': self.surv['known'], 'burst': round(burst, 1), 'sustain': round(sustain, 2),
               'life': round(s, 3), 'value': round(value, 3), 'set': made, 'cards': [round(x, 4) for x in cards], 'left': left,
               'factors': {'tree': round(f_tree, 3), 'rotation': [round(rot['d'][i] / ref['d'][i], 3) if ref['d'][i] else 0 for i in (0, 1)], 'crit': round(t['crit'], 3)},
               'stones': [{'key': f, 'kind': q['kind'], 'd1': round(q['d1'], 3), 'd5': round(q['d5'], 3), 's': round(q['s'], 3)} for f, q in stones], 'bosses': {}}
        for key, r in (bosses or {}).items():
            # the reference holds the health and the damage of the whole party the fight was sized for, both before the spell upgrades
            mine = r['dps'] / r['players'] * d[0] * (1 + t['boss'] / 100.0) / DPS.median_dps(r['level'])[0]
            net = mine * r['uptime'] - r['heal'] / r['players']
            alone = r['health'] / r['players']
            out['bosses'][key] = round(alone / net) if net > 0 and alone / net < 36000 else None
        return out

    def options(self):
        names, stones = tree_names(), keystone_names()
        pool = sorted(self.pool().values(), key=lambda s: -s.dmg / max(s.cd, 0.1))
        el = R.spell_elements()
        return {'class': self.cls, 'level': self.level, 'kind': self.kind,
                'trees': [{'key': k, 'name': names.get(k.split('_', 1)[1], k), 'points': self.points[k], 'stats': {a: b for a, b in self.rows[k].items() if b}} for k in self.rows],
                'rotations': self.named(), 'spells': [{'name': s.name, 'cd': s.cd, 'area': s.dmg5 > s.dmg * 1.01, 'element': el.get(s.words, 'physical')} for s in pool],
                'keystones': [{'key': f, 'name': stones.get(f) or spaced(f)} for f in self.keystones()], 'cards': self.card_lines(),
                'sets': {k: v for k, v in self._cards()['sets'].items()}, 'need': self._cards()['need'],
                'jewels': [{'key': k['key'], 'name': k['name'], 'stats': k['stats'][-1]} for k in self.tree['jewels']['kinds']],
                'expected': {s: {k: round(v, 1) for k, v in self.expected(s).items() if v} for s in ('weapon', 'shield', 'helmet', 'armor', 'legs', 'boots', 'amulet', 'ring')},
                'most': {'spells': R.MAX_SPELLS, 'cards': MAX_CARDS, 'jewels': MAX_JEWELS, 'keystones': MAX_KEYSTONES}}

    def best(self):
        rows = []
        for tree in self.rows:
            for rot in self.named():
                base = self.run({'tree': tree, 'rotation': rot})
                rows.append((base['value'], tree, rot, None, base['one'], base['five'], base['life']))
                for f in self.keystones():
                    q = self.stone(f)
                    d = (base['one'] * q['d1'], base['five'] * q['d5'])
                    s = base['life'] * q['s']
                    rows.append(((d[0] / self.dps[0] + d[1] / self.dps[1]) / 2 * s ** 0.5, tree, rot, f, round(d[0]), round(d[1]), s))
        rows.sort(key=lambda r: -r[0])
        return {'tried': len(rows), 'rows': [{'value': round(v, 3), 'tree': t, 'rotation': r, 'keystone': k, 'one': a, 'five': b, 'life': round(s, 3)} for v, t, r, k, a, b, s in rows[:12]],
                'last': round(rows[-1][0], 3)}


def main(argv):
    given = json.load(sys.stdin)
    if argv[0] == 'open':
        out = Lab(given['class'], given['level']).options()
    elif argv[0] == 'best':
        out = Lab(given['class'], given['level']).best()
    else:
        labs, out = {}, []
        for b in given['builds']:
            key = (b['class'], int(b['level']))
            labs.setdefault(key, None)
            labs[key] = labs[key] or Lab(*key)
            out.append(labs[key].run(b, given.get('bosses')))
        out = {'builds': out}
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
