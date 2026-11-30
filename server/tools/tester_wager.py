#!/usr/bin/env python3
"""Tester bots use the roulettes and the Gambler like players who bet (O816, server/README.md "Bots use the roulettes and the Gambler (O816)";
tests: tester_wager_test.py).

Before this a bot met the Gambler only as one step of its craft visits (tester_craft.py, O810: the cheapest piece inside a small budget) and
the system checks (chore_gamble, gamble_reroll); no bot ever pulled a roulette lever. In the walking run (O803) a bot now bets as a person does:

  * Roulettes (boss_roulette_config.lua, roulette_{exercise,premium,crystal}_config.lua): a bot that carries the token of a roulette walks to
    its lever and pulls it (the use packet 0x82, as a click on the lever), the number of spins set by its personality (a hunter spends every
    token, a trader keeps most of them). Each spin is read back from the helper's record (`!tester wager`, helper v53: the item the winning
    tile showed, what ChaosPrizes gave, the gold and the items before and after) and the token count. Over the run the prizes of each
    roulette are counted and set against the configured weights (the base draw of ChaosPrizesCore.odds, ported in odds()).
  * The Gambler (gamble.lua, gamble_config.lua, Mordecai Ashwager): a gold budget per visit by personality and level, the slot to buy (a slot
    with no worn piece first, then the slot whose worn piece scores worst), an early refresh when the window offers one, the budget holds and
    the bot likes to bet, the stock compared with the one it saw before in the same window (also after a relog), the rarity of each purchase
    counted against the odds the window shows, the item level the window showed against the item it received (`!tester wager piece ID`).

The statistics rule (fit()): a chi-square goodness of fit of the counts against the configured shares. Categories whose expected count is under
MIN_EXPECTED (5) are pooled, rarest first, into one bucket; a test needs at least MIN_SPINS (30) observations and two buckets, else the verdict is
"too few" (never a finding). A share is a finding when the p-value is under ALPHA (0.001: a run tests a handful of roulettes, so a fair one is
flagged about once in a thousand runs); the report names the category farthest from its share. need() is the sample size the rule asks.

Findings: a token taken and no prize, a prize shown different from the prize given, a prize not in the roulette's pool, a prize share outside
its band with enough spins, a spin allowed without a token (one try per roulette per run after the bot's last token, never after a spin the server
keeps free), gold taken without a piece, a piece or item level other than the one shown, a stock that changes inside a window (after a relog too),
a refresh priced different from the config, rarity shares outside their band, text with nil / %s / {name} or an English text without pt-BR.

Every spin and purchase changes the tester's own items and gold: the need runs only while closed test mode is on (data/chaos_testers_closed), as
the market of O805. Nothing is given to a bot: the tokens are the ones its own kills dropped, the gold is its own.

Standard library only.
"""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')
ROULETTE_FILES = (('boss', 'boss_roulette_config.lua'), ('exercise', 'roulette_exercise_config.lua'),
                  ('premium', 'roulette_premium_config.lua'), ('crystal', 'roulette_crystal_config.lua'))
GAMBLE_FILE = 'gamble_config.lua'
HUNT_FILE = 'hunt_gold_config.lua'
PT_FILE = 'i18n_strings.lua'
TEXT_FILES = ('prizes_core.lua', 'prizes.lua', 'gamble.lua', 'gamble_core.lua')

# ------------------------------------------------------------------------------------------------ numbers
WAGER_GAP = 600.0        # seconds between two wager visits of one bot at least (a person bets now and then)
SPIN_MAX = 8             # spins in one visit at most
SPIN_WAIT = 25.0         # seconds the bot waits for the record of a spin (the roulette's turn on the tiles)
SPIN_GAP = 2.0           # seconds between two pulls of the lever (after the record came)
PIECES_MAX = 2           # Gambler pieces bought in one visit at most
GAMBLE_GAP = 1800.0      # seconds between two Gambler visits of one bot at least
REFRESH_SHARE = 0.5      # an early refresh only when its price is at most this share of the visit's budget left
REFRESH_BET = 0.5        # and the bot likes to bet at least this much (bet())
BUDGET_SHARE = 0.12      # of the gold carried and in the bank: a Gambler visit's budget at full taste for betting ...
BUDGET_HOURS = 0.6       # ... and at most this share of an hour of hunting gold at the bot's level
# the share of its tokens a persona keeps (the rest it spins), and how much it likes to bet (the visit's score, the budget, the refresh)
KEEP = {'hunter': 0.0, 'explorer': 0.3, 'social': 0.15, 'trader': 0.65}
BET = {'hunter': 0.6, 'explorer': 0.4, 'social': 1.0, 'trader': 0.3}
# statistics
ALPHA = 0.001
MIN_SPINS = 30
MIN_EXPECTED = 5.0
FINDING_EXAMPLES = 3
# the worn slots of `!tester found` (CONST_SLOT_*) -> the Gambler's slot; the weapon comes from the hands report
SLOT_OF_CONST = {1: 'helmet', 2: 'amulet', 4: 'armor', 7: 'legs', 8: 'boots', 9: 'ring'}
GAMBLE_ORDER = ('weapon', 'helmet', 'armor', 'legs', 'boots', 'amulet', 'ring')   # the slots a bot buys (shield and quiver follow its weapon)
COIN_VALUE = {2148: 1, 2152: 100, 2160: 10000}
TEXT_BAD = re.compile(r'(?<![A-Za-z])nil(?![A-Za-z])|%[sdif]|\{[a-z_]+\}')
STOCK = {'min_level': 40, 'reroll': {'max': 3, 'mult': 0.5, 'growth': 2.0}, 'round': 100, 'hours': 4,
         'curve': [(1, 1500), (150, 347400)], 'slot': {'armor': 1.15}}


# ------------------------------------------------------------------------------------------------ the server's numbers
def _read(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


ENTRY = re.compile(r'\{id = (\d+), name = "([^"]*)", count = \{(\d+), (\d+)\}, chance = (\d+), kind = "(\w+)"\}')


def read_roulettes(chaos=CHAOS):
    """{title: {title, aids, token, need, pool [{id, name, cmin, cmax, chance, kind}], chests [{kind: id}], file}} of the four roulette configs;
    a missing file is left out (the report names the files it read)"""
    out = {}
    per_unit = 0.2
    for key, name in ROULETTE_FILES:
        s = _read(os.path.join(chaos, name))
        if s is None:
            continue
        m = re.search(r'perUnit\s*=\s*([\d.]+)', s)
        if m:
            per_unit = float(m.group(1))
        title = (re.search(r'title\s*=\s*"(\w+)"', s) or [None, key])[1]
        aids = [int(x) for x in re.findall(r'\d+', (re.search(r'actionIds\s*=\s*\{([^}]*)\}', s) or [None, ''])[1])]
        token = re.search(r'\btoken\s*=\s*(\d+)', s)
        need = re.search(r'\btokenCount\s*=\s*(\d+)', s)
        pool = [{'id': int(i), 'name': n, 'cmin': int(a), 'cmax': int(b), 'chance': int(c), 'kind': k}
                for i, n, a, b, c, k in ENTRY.findall(s)]
        chests = []
        m = re.search(r'tiers\s*=\s*\{(.*?)\n\t\t\}', s, re.S)
        if m:
            for row in re.findall(r'\{([^{}]*)\}', m.group(1)):
                chests.append({k: int(v) for k, v in re.findall(r'(\w+) = (\d+)', row)})
        out[title] = {'title': title, 'aids': aids, 'token': int(token.group(1)) if token else None, 'need': int(need.group(1)) if need else 1,
                      'pool': pool, 'chests': chests, 'file': name}
    for r in out.values():
        r['per_unit'] = per_unit
    return out


def read_hunting(chaos=CHAOS):
    """the one hunting gold curve [(level, gold an hour)] (hunt_gold_config.lua); a flat stand-in when the file is missing"""
    s = _read(os.path.join(chaos, HUNT_FILE)) or ''
    pts = [(int(a), int(b)) for a, b in re.findall(r'\{(\d+), (\d+)\}', s)]
    return pts or [(8, 19000), (2500, 1970000)]


def read_gamble(chaos=CHAOS):
    """{min_level, reroll {max, mult, growth}, curve [(item level, gold)], slot {slot: multiplier}, round, hours, source} of gamble_config.lua"""
    s = _read(os.path.join(chaos, GAMBLE_FILE))
    if s is None:
        out = dict(STOCK)
        out['source'] = 'the stock numbers (gamble_config.lua not found)'
        return out
    out = {'source': GAMBLE_FILE}
    m = re.search(r'C\.minLevel\s*=\s*(\d+)', s)
    out['min_level'] = int(m.group(1)) if m else STOCK['min_level']
    m = re.search(r'C\.reroll\s*=\s*\{max = (\d+), mult = ([\d.]+), growth = ([\d.]+)\}', s)
    out['reroll'] = {'max': int(m.group(1)), 'mult': float(m.group(2)), 'growth': float(m.group(3))} if m else dict(STOCK['reroll'])
    m = re.search(r'C\.price\s*=\s*\{\s*curve\s*=\s*\{(.*?)\},\s*slot\s*=\s*\{(.*?)\},\s*round\s*=\s*(\d+)', s, re.S)
    if m:
        out['curve'] = [(int(a), int(b)) for a, b in re.findall(r'\{(\d+), (\d+)\}', m.group(1))]
        out['slot'] = {k: float(v) for k, v in re.findall(r'(\w+) = ([\d.]+)', m.group(2))}
        out['round'] = int(m.group(3))
    else:
        out['curve'], out['slot'], out['round'] = list(STOCK['curve']), dict(STOCK['slot']), STOCK['round']
    m = re.search(r'C\.refresh\s*=\s*\{hours = (\d+)', s)
    out['hours'] = int(m.group(1)) if m else STOCK['hours']
    return out


def curve(points, x):
    """piecewise linear on [(x, y)], flat beyond the ends (ChaosPrizesCore.curve, ChaosGambleCore.interp)"""
    if not points:
        return 0.0
    x = float(x or 0)
    if x <= points[0][0]:
        return float(points[0][1])
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        if x <= bx:
            return ay + (by - ay) * (x - ax) / float(bx - ax)
    return float(points[-1][1])


def gold_for(units, level, hunting, per_unit=0.2):
    """the gold of a gold prize (ChaosPrizesCore.goldFor): units x per_unit of an hour of hunting at the level, whole crystal coins, 10000 at least"""
    gold = float(units or 1) * per_unit * curve(hunting, level)
    return max(10000, int(math.floor(gold / 10000 + 0.5)) * 10000)


def piece_price(cfg, ilvl, slot):
    """ChaosGambleCore.price"""
    r = int(cfg.get('round') or 1)
    raw = curve(cfg['curve'], ilvl) * float((cfg.get('slot') or {}).get(slot, 1))
    return max(r, int(math.floor(raw / r + 1e-9)) * r)


def reroll_price(cfg, gate, done):
    """ChaosGambleCore.rerollPrice: the price of the next early refresh after `done` of them in the window (None: none left)"""
    rr = cfg.get('reroll') or {}
    done = int(done or 0)
    if int(rr.get('max') or 0) <= 0 or done >= int(rr['max']):
        return None
    r = int(cfg.get('round') or 1)
    first = max(r, int(math.floor(piece_price(cfg, gate, 'armor') * float(rr.get('mult', 0.5)) / r + 1e-9)) * r)
    return int(math.floor(first * float(rr.get('growth', 2)) ** done + 1e-9))


# ------------------------------------------------------------------------------------------------ the roulettes' odds
def odds(pool):
    """ChaosPrizesCore.odds: every entry rolls its chance in 10000, one of the hits is picked at random, no hit rolls again -> [probability]"""
    n = len(pool)
    p = [min(1.0, max(0.0, float(e.get('chance') or 0) / 10000.0)) for e in pool]
    none = 1.0
    for x in p:
        none *= 1.0 - x
    out = []
    for i in range(n):
        dist = [1.0] + [0.0] * n
        for j in range(n):
            if j == i:
                continue
            nd = [0.0] * (n + 1)
            for k in range(n + 1):
                nd[k] = dist[k] * (1.0 - p[j]) + (dist[k - 1] * p[j] if k > 0 else 0.0)
            dist = nd
        s = sum(dist[k] / (k + 1) for k in range(n))
        out.append(p[i] * s / (1.0 - none) if none < 1.0 else 0.0)
    return out


def prize_key(pool, item_id, count=1):
    """the pool entry a prize on the tile is (by its id; an id that is in the pool more than once, as the coin purses, by its count): the entry's
    name, or None when the prize is not in the pool"""
    rows = [e for e in pool if e['id'] == int(item_id or 0)]
    if not rows:
        return None
    if len(rows) == 1:
        return rows[0]['name']
    c = int(count or 1)
    for e in rows:
        if e['cmin'] <= c <= e['cmax']:
            return e['name']
    return None


def shares(pool):
    """{entry name: probability} of a pool (entries of one name add up)"""
    out = {}
    for e, p in zip(pool, odds(pool)):
        out[e['name']] = out.get(e['name'], 0.0) + p
    return out


# ------------------------------------------------------------------------------------------------ the statistics rule
def _gser(a, x):
    s = term = 1.0 / a
    ap = a
    for _ in range(1000):
        ap += 1.0
        term *= x / ap
        s += term
        if abs(term) < abs(s) * 1e-14:
            break
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gcf(a, x):
    b = x + 1.0 - a
    c = 1.0 / 1e-300
    d = 1.0 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def chi2_p(stat, df):
    """P(X >= stat) for a chi-square of df degrees of freedom (the regularized upper incomplete gamma Q(df/2, stat/2))"""
    if stat <= 0:
        return 1.0
    a, x = df / 2.0, stat / 2.0
    if x < a + 1.0:
        return max(0.0, 1.0 - _gser(a, x))
    return min(1.0, _gcf(a, x))


def need(probs):
    """the observations the rule needs for these shares: MIN_SPINS, more when the commonest share or the rest is so small that two buckets of
    MIN_EXPECTED cannot form"""
    ps = [p for p in probs.values() if p > 0]
    if not ps:
        return MIN_SPINS
    top = max(ps)
    low = min(top, 1.0 - top)
    if low <= 0:
        return MIN_SPINS
    return max(MIN_SPINS, int(math.ceil(MIN_EXPECTED / low)))


def fit(counts, probs, alpha=ALPHA):
    """the chi-square rule of the counts {key: n} against the shares {key: p} (keys not in probs are left out: the caller names them).
    -> {verdict: 'ok' | 'off' | 'few', n, need, df, chi2, p, worst {key, seen, want}, buckets}"""
    probs = {k: float(v) for k, v in (probs or {}).items() if v and v > 0}
    total_p = sum(probs.values())
    counts = {k: int(v) for k, v in (counts or {}).items() if k in probs}
    n = sum(counts.values())
    out = {'n': n, 'need': need(probs), 'verdict': 'few', 'df': 0, 'chi2': None, 'p': None, 'worst': None, 'buckets': 0}
    if n < out['need'] or total_p <= 0:
        return out
    exp = {k: n * p / total_p for k, p in probs.items()}
    keys = sorted(exp, key=lambda k: (exp[k], k))
    # rarest first: the categories under MIN_EXPECTED pool into one bucket, and the next ones join it until the bucket reaches MIN_EXPECTED
    buckets, pool_e, pool_o, pool_k = [], 0.0, 0, []
    for k in keys:
        if exp[k] < MIN_EXPECTED or (pool_k and pool_e < MIN_EXPECTED):
            pool_e += exp[k]
            pool_o += counts.get(k, 0)
            pool_k.append(k)
        else:
            buckets.append(([k], exp[k], counts.get(k, 0)))
    if pool_k:
        buckets.append((pool_k, pool_e, pool_o))
    if any(e < MIN_EXPECTED for _, e, _ in buckets):
        buckets = []   # every category together is under MIN_EXPECTED: no test
    out['buckets'] = len(buckets)
    if len(buckets) < 2:
        return out
    stat = sum((o - e) ** 2 / e for _, e, o in buckets)
    df = len(buckets) - 1
    pv = chi2_p(stat, df)
    ks, e, o = max(buckets, key=lambda b: (abs(b[2] - b[1]) / math.sqrt(b[1]), -len(b[0])))
    label = ks[0] if len(ks) == 1 else '%d rare prizes together' % len(ks)
    out.update({'df': df, 'chi2': round(stat, 2), 'p': pv, 'verdict': 'off' if pv < alpha else 'ok',
                'worst': {'key': label, 'seen': round(o / float(n), 4), 'want': round(e / float(n), 4)}})
    return out


def fit_text(f):
    """one line of a fit for the report"""
    if f['verdict'] == 'few':
        return 'too few (%d of the %d the rule needs)' % (f['n'], f['need'])
    w = f['worst'] or {}
    return '%s: chi-square %.1f on %d df, p %.4f; farthest: %s %.1f %% (configured %.1f %%)' % (
        'outside the band' if f['verdict'] == 'off' else 'inside the band', f['chi2'], f['df'], f['p'], w.get('key'),
        100 * w.get('seen', 0), 100 * w.get('want', 0))


# ------------------------------------------------------------------------------------------------ the bot's choices
def _mixed(table, persona):
    m = (persona or {}).get('mix') or {k: 0.25 for k in table}
    return sum(float(m.get(k, 0.0)) * v for k, v in table.items()) / max(1e-9, sum(float(m.get(k, 0.0)) for k in table))


def keep_share(persona):
    return round(_mixed(KEEP, persona), 3)


def bet(persona):
    return round(_mixed(BET, persona), 3)


def spins_wanted(held, need_n, persona):
    """the spins of one visit: the tokens it does not keep, in whole spins, SPIN_MAX at most; a token it holds alone is spun by any persona that
    keeps less than half"""
    held, need_n = int(held or 0), max(1, int(need_n or 1))
    if held < need_n:
        return 0
    k = keep_share(persona)
    n = int(math.floor(held * (1.0 - k) / need_n))
    if n == 0 and k < 0.5:
        n = 1
    return min(SPIN_MAX, n)


def needs(state, persona):
    """{'wager': (score, why)} added to tester_explore.needs. state: closed (closed test mode on), busy, resting, party, since (seconds since the
    last visit, None: never), spins ({title: spins it wants}), levers (titles whose lever is known or still searched), level, min_level (the
    Gambler's), gamble_due. Nothing while closed mode is off (a spin and a purchase change the tester's items and gold), busy or resting"""
    s = dict(state or {})
    if not s.get('closed') or s.get('busy') or s.get('resting'):
        return {}
    since = s.get('since')
    if since is not None and float(since) < WAGER_GAP:
        return {}
    b = bet(persona)
    spins = sum(int(v or 0) for v in (s.get('spins') or {}).values())
    gamble = int(s.get('level') or 0) >= int(s.get('min_level') or STOCK['min_level']) and bool(s.get('gamble_due'))
    if not spins and not gamble:
        return {}
    score = 4.0 + 26.0 * b + (8.0 if since is None else min(8.0, float(since) / 150.0))
    parts = ['likes to bet %d %%' % round(100 * b)]
    if spins:
        score += min(20.0, 6.0 * spins)
        parts.append('%d spin(s) of its tokens' % spins)
    if gamble:
        score += 8.0 * b
        parts.append('the Gambler')
    if s.get('party'):
        score *= 0.5
        parts.append('in a party: later')
    return {'wager': (round(score, 2), 'roulettes and the Gambler: ' + ', '.join(parts))}


def next_step(f, rng):
    """(step, title, why): 'spin' (the roulette whose tokens it spins, the one with the most spins first, its lever known or searched), 'gamble'
    or None. f: spins {title: n}, gamble_due, level, min_level"""
    spins = {t: n for t, n in (f.get('spins') or {}).items() if n > 0}
    gamble = bool(f.get('gamble_due')) and int(f.get('level') or 0) >= int(f.get('min_level') or STOCK['min_level'])
    if spins and (not gamble or rng.random() < 0.7):
        t = sorted(spins, key=lambda k: (-spins[k], k))[0]
        return 'spin', t, '%d token spin(s) at the %s roulette' % (spins[t], t)
    if gamble:
        return 'gamble', None, 'a sealed piece at the Gambler'
    return None, None, 'no token to spin and the Gambler not due'


def visit_budget(persona, level, gold, hunting):
    """the gold a Gambler visit may spend: BUDGET_SHARE x bet() of the gold carried and in the bank, at most BUDGET_HOURS of an hour of hunting
    at the level"""
    return int(max(0.0, min(float(gold or 0) * BUDGET_SHARE * bet(persona), BUDGET_HOURS * curve(hunting, level))))


def worn_slots(found):
    """{gamble slot: score} of the worn pieces (`!tester found` worn rows; the weapon from its hands report, scored by item level)"""
    out = {}
    for w in (found or {}).get('worn') or []:
        if isinstance(w, dict) and SLOT_OF_CONST.get(int(w.get('s') or 0)):
            out[SLOT_OF_CONST[int(w['s'])]] = float(w.get('sc') or 0)
    for w in ((found or {}).get('hands') or {}).get('worn') or []:
        if isinstance(w, dict) and int(w.get('wt') or 0) not in (0, 4, 7):
            out['weapon'] = max(out.get('weapon', 0.0), float(w.get('sc') or w.get('il') or 0))
    return out


def pick_piece(rows, found, budget, bought=()):
    """(row, why) of the piece to buy: a slot with no worn piece first (the cheapest of it the budget pays), then the slot whose worn piece scores
    worst (the highest item level of it the budget pays); (None, why) when nothing fits. rows: the window's items; bought: slots of this visit"""
    worn = worn_slots(found)
    free = [e for e in rows or [] if isinstance(e, dict) and not e.get('sold') and 0 < int(e.get('p') or 0) <= int(budget or 0)
            and e.get('s') in GAMBLE_ORDER and e.get('s') not in bought]
    if not free:
        return None, 'nothing of its slots inside the budget of %d gold' % int(budget or 0)
    for slot in GAMBLE_ORDER:
        if slot in worn:
            continue
        c = sorted((e for e in free if e.get('s') == slot), key=lambda e: (int(e['p']), int(e.get('i') or 0)))
        if c:
            return c[0], 'a gap: no %s worn' % slot
    for slot in sorted(worn, key=lambda k: (worn[k], GAMBLE_ORDER.index(k) if k in GAMBLE_ORDER else 99)):
        c = sorted((e for e in free if e.get('s') == slot), key=lambda e: (-int(e.get('l') or 0), int(e['p']), int(e.get('i') or 0)))
        if c:
            return c[0], 'its worst piece: %s (score %g)' % (slot, worn[slot])
    return None, 'no piece of a slot it wears or misses inside the budget'


def refresh_wanted(a, left, persona, refreshed):
    """True when the bot buys an early refresh: the window offers one (reroll), its price is at most REFRESH_SHARE of the budget left, the bot
    likes to bet (bet() >= REFRESH_BET) and it did not refresh in this visit"""
    price = (a or {}).get('reroll')
    return (not refreshed and price is not None and int(price) > 0 and int(price) <= REFRESH_SHARE * int(left or 0)
            and bet(persona) >= REFRESH_BET)


# ------------------------------------------------------------------------------------------------ the findings
def spin_findings(rec, roul, level, hunting, tokens_before, tokens_after, free=False):
    """(outcome, prize key, [(kind, detail)]) of one pull. rec: the helper's spin record or None (no reward came); roul: the roulette
    (read_roulettes); tokens: its token count before the pull and after the record. outcome: 'spin', 'refused' (no reward, no token taken),
    'lost' (a token taken and no prize)"""
    out = []
    need_n = int(roul.get('need') or 1)
    spent = None if tokens_before is None or tokens_after is None else int(tokens_before) - int(tokens_after)
    title = roul.get('title')
    if rec is None:
        if spent and spent > 0:
            out.append(('a roulette took the token and gave no prize', '%s roulette: %d token(s) gone, no reward recorded' % (title, spent)))
            return 'lost', None, out
        return 'refused', None, out
    if spent is not None:
        if spent > need_n:
            out.append(('a spin took more tokens than its price', '%s roulette: %d taken, the price is %d' % (title, spent, need_n)))
        elif spent <= 0 and not free:
            out.append(('a spin allowed without a token', '%s roulette: the token count did not fall (%s -> %s)' % (title, tokens_before, tokens_after)))
    if not rec.get('ok'):
        out.append(('a roulette took the token and gave no prize', '%s roulette: the reward found no prize on the tile%s' % (
            title, ' (%s)' % rec['err'][:60] if rec.get('err') else '; the server keeps the next spin free')))
        return 'lost', None, out
    shown = rec.get('shown')
    if not shown:
        out.append(('a prize shown different from the prize given', '%s roulette: a reward with no prize on the tile' % title))
        return 'spin', None, out
    key = prize_key(roul['pool'], shown['id'], shown.get('count'))
    if key is None:
        out.append(('a roulette prize not in its pool', '%s roulette: item %s x%s on the tile' % (title, shown['id'], shown.get('count'))))
        return 'spin', None, out
    entry = next(e for e in roul['pool'] if e['name'] == key)
    gives = rec.get('gives') or []
    if entry['kind'] == 'gold':
        want = gold_for(shown.get('count'), level if level is not None else rec.get('level'), hunting, roul.get('per_unit', 0.2))
        got = sum(COIN_VALUE.get(int(g.get('id') or 0), 0) * int(g.get('n') or 0) for g in gives)
        if got != want:
            out.append(('a prize shown different from the prize given', '%s roulette: %s shown (%d crystal coins at level %s), %d gold given, %d '
                        'expected' % (title, key, int(shown.get('count') or 1), rec.get('level'), got, want)))
    elif entry['kind'] == 'unique':
        if not gives and int(rec.get('held1') or 0) <= int(rec.get('held0') or 0):
            out.append(('a prize shown different from the prize given', '%s roulette: the unique chest shown, nothing new held' % title))
    elif entry['kind'] == 'chest' and roul.get('chests'):
        tier = next((set(t.values()) for t in roul['chests'] if shown['id'] in t.values()), {shown['id']})
        if not any(int(g.get('id') or 0) in tier for g in gives):
            out.append(('a prize shown different from the prize given', '%s roulette: %s shown, given %s' % (
                title, key, ', '.join('%s x%s' % (g.get('id'), g.get('n')) for g in gives) or 'nothing')))
    else:
        got = sum(int(g.get('n') or 0) for g in gives if int(g.get('id') or 0) == int(shown['id']))
        if got != int(shown.get('count') or 1):
            out.append(('a prize shown different from the prize given', '%s roulette: %s x%s shown, %d given' % (title, key, shown.get('count'), got)))
    return 'spin', key, out


def probe_finding(rec, free):
    """the one pull a bot tries after its last token of a roulette: a reward is a finding unless the server kept that spin free"""
    if rec is not None and not free:
        return ('a spin allowed without a token', 'the %s roulette gave %s to a bot with no token' % (
            rec.get('title'), (rec.get('shown') or {}).get('id', 'a prize')))
    return None


def buy_findings(row, a, b, res, pieces):
    """[(kind, detail)] of one Gambler purchase. row: the stock row bought; a / b: the window before and after; res: the window's `result`
    (its data); pieces: `!tester wager piece ID` after (a list of {il, r, rn}) or None"""
    out = []
    if not isinstance(b, dict):
        return out
    spent = int((a or {}).get('money') or 0) - int(b.get('money') or 0)
    ok = isinstance(res, dict) and res.get('ok')
    rv = (res or {}).get('reveal') if isinstance(res, dict) else None
    if spent > 0 and (not ok or not isinstance(rv, dict)):
        out.append(('gold taken without a piece', 'stock %s (%s): %d gold gone, the window said: %s' % (
            row.get('i'), row.get('n'), spent, ((res or {}).get('text') if isinstance(res, dict) else None) or 'nothing')))
        return out
    if not ok:
        return out
    if spent != int(row.get('p') or 0):
        out.append(('the Gambler took other gold than the price', 'stock %s (%s) at %s gold: the gold fell by %d' % (row.get('i'), row.get('n'), row.get('p'), spent)))
    if isinstance(rv, dict):
        if int(rv.get('id') or 0) != int(row.get('id') or 0) or int(rv.get('l') or 0) != int(row.get('l') or 0):
            out.append(('a piece received different from the piece shown', 'shown %s item level %s, revealed %s item level %s' % (
                row.get('n'), row.get('l'), rv.get('n'), rv.get('l'))))
    if pieces is not None:
        levels = [p.get('il') for p in pieces if isinstance(p, dict) and p.get('il') is not None]
        if not pieces:
            out.append(('gold taken without a piece', 'stock %s (%s) paid and revealed; no item %s carried or in the inbox' % (row.get('i'), row.get('n'), row.get('id'))))
        elif levels and int(row.get('l') or 0) not in [int(x) for x in levels]:
            out.append(('the item level shown is not the item received', '%s shown at item level %s; the bot holds it at %s' % (
                row.get('n'), row.get('l'), ', '.join(str(x) for x in levels[:4]))))
    return out


def stock_sig(a):
    """the stock of a window without its sold marks: ((i, id, l, p), ...)"""
    return tuple(sorted((int(e.get('i') or 0), int(e.get('id') or 0), int(e.get('l') or 0), int(e.get('p') or 0))
                        for e in (a or {}).get('items') or [] if isinstance(e, dict)))


class StockWatch:
    """the stock each bot saw per window: the same window, the same number of early refreshes -> the same stock (gamble_core seed), after a relog
    too. note() -> a finding (kind, detail) or None"""

    def __init__(self):
        self.seen = {}

    def note(self, name, a, logins=0):
        if not isinstance(a, dict) or a.get('w') is None:
            return None
        key = (int(a['w']), int(a.get('rerolls') or 0))
        sig = stock_sig(a)
        old = self.seen.get(name)
        self.seen[name] = {'key': key, 'sig': sig, 'logins': int(logins or 0)}
        if old is None or old['key'] != key or not sig or not old['sig']:
            return None
        if old['sig'] != sig:
            relog = int(logins or 0) > old['logins']
            return ('a stock that changes inside a window', 'window %s, %d refresh(es): %d of %d pieces differ%s' % (
                key[0], key[1], len(set(sig) ^ set(old['sig'])) // 2, len(sig), ' after a relog' if relog else ''))
        return None


def refresh_findings(cfg, a, b, res, money_before, money_after):
    """[(kind, detail)] of an early refresh: the price the window offered against the config (rerollPrice of its gate and refreshes), the gold
    taken against the price, the window after (refreshes + 1)"""
    out = []
    shown = (a or {}).get('reroll')
    want = reroll_price(cfg, (a or {}).get('gate'), (a or {}).get('rerolls'))
    if shown is not None and want is not None and int(shown) != int(want):
        out.append(('a refresh priced different from the config', 'gate %s after %s refresh(es): the window asks %s, the config %s' % (
            (a or {}).get('gate'), (a or {}).get('rerolls'), shown, want)))
    ok = isinstance(res, dict) and res.get('ok')
    if money_before is not None and money_after is not None:
        spent = int(money_before) - int(money_after)
        if ok and shown is not None and spent != int(shown):
            out.append(('a refresh priced different from the config', 'the refresh at %s gold took %d' % (shown, spent)))
        if not ok and spent > 0:
            out.append(('gold taken without a piece', 'a refused refresh took %d gold (%s)' % (spent, (res or {}).get('text') if isinstance(res, dict) else 'no answer')))
    if ok and isinstance(b, dict) and int(b.get('rerolls') or 0) != int((a or {}).get('rerolls') or 0) + 1:
        out.append(('a refresh priced different from the config', 'paid, and the window counts %s refresh(es) after %s' % (b.get('rerolls'), (a or {}).get('rerolls'))))
    return out


def rarity_shares(a):
    """{rarity name: probability} of the odds the window shows ({r, n, p in percent})"""
    out = {}
    for o in (a or {}).get('odds') or []:
        if isinstance(o, dict) and o.get('n') and float(o.get('p') or 0) > 0:
            out[str(o['n'])] = out.get(str(o['n']), 0.0) + float(o['p']) / 100.0
    return out


# ------------------------------------------------------------------------------------------------ texts
_FORMATS = {}


def text_formats(chaos=CHAOS):
    """[(English format, regex)] of the roulette and Gambler texts a player reads (prizes_core / prizes / gamble / gamble_core)"""
    if chaos in _FORMATS:
        return _FORMATS[chaos]
    out, seen = [], set()
    for name in TEXT_FILES:
        s = _read(os.path.join(chaos, name)) or ''
        for line in s.splitlines():
            if not re.search(r'TEXT_\w+ =|result\(|string\.format\(|return false, "|ChaosI18n\.msg\(|Chaos\.broadcast\(|Chaos\.t\(', line):
                continue
            for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
                if ' ' in lit and lit[:1].isupper() and (lit.rstrip()[-1:] in '.!' or lit.endswith('.%s')) and lit not in seen:
                    seen.add(lit)
                    rx = '.+?'.join(re.escape(part) for part in re.split(r'%[-0-9.]*[sdif]', lit))
                    out.append((lit, re.compile('^' + rx + '$')))
    _FORMATS[chaos] = out
    return out


def pt_map(chaos=CHAOS):
    """the English keys of the server's pt-BR table (i18n_strings.lua)"""
    key = ('pt', chaos)
    if key in _FORMATS:
        return _FORMATS[key]
    s = _read(os.path.join(chaos, PT_FILE)) or ''
    out = set(re.findall(r'\[\s*"((?:[^"\\\n]|\\.)*)"\s*\]\s*=', s))
    _FORMATS[key] = out
    return out


def text_findings(text, formats=None, pt=None):
    """[(kind, detail)] of a text the bot read at a roulette or the Gambler: a Lua value or a format mark in it, an English sentence of these
    systems with no pt-BR line"""
    t = str(text or '').strip()
    out = []
    if not t:
        return out
    if TEXT_BAD.search(t):
        out.append(('a roulette or Gambler text with nil or a placeholder', t[:100]))
    for fmt, rx in formats or []:
        if rx.match(t):
            if pt is not None and fmt not in pt:
                out.append(('a roulette or Gambler text without pt-BR', fmt[:100]))
            break
    return out


# ------------------------------------------------------------------------------------------------ the run's numbers and the report
def new_stats():
    return {'bots': {}, 'roulettes': {}, 'probes': {'tried': 0, 'refused': 0}, 'gamble': {'visits': 0, 'gold': 0, 'pieces': 0, 'slots': {},
            'why': {}, 'rarities': {}, 'refresh': {'n': 0, 'gold': 0}, 'odds': {}, 'stops': 0}, 'steps': {}, 'fallbacks': 0, 'findings': {},
            'source': '', 'helper': None}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


def roulette_row(stats, title):
    return stats['roulettes'].setdefault(title, {'spins': 0, 'refused': 0, 'lost': 0, 'tokens': 0, 'kept': 0, 'prizes': {}, 'unknown': 0})


def note_spin(stats, title, outcome, key, tokens=0):
    r = roulette_row(stats, title)
    if outcome == 'spin':
        r['spins'] += 1
        if key is None:
            r['unknown'] += 1
        else:
            count(r['prizes'], key)
    else:
        count(r, outcome)
    r['tokens'] += max(0, int(tokens or 0))


def note_step(stats, step, outcome):
    count(stats['steps'].setdefault(step, {}), outcome)


def add_finding(stats, kind, detail, bot=''):
    f = stats['findings'].setdefault(kind, {'n': 0, 'first': {'bot': bot, 'detail': str(detail)[:160]}, 'examples': []})
    f['n'] += 1
    if f['n'] > 1 and len(f['examples']) < FINDING_EXAMPLES:
        f['examples'].append({'bot': bot, 'detail': str(detail)[:160]})


def share_findings(stats, books=None):
    """[(kind, detail)] of the shares at the end of a run: a roulette's prizes or the Gambler's rarities outside their band with enough
    observations (fit()); fewer observations are no finding"""
    books = read_roulettes() if books is None else books
    out = []
    for title, r in sorted((stats or {}).get('roulettes', {}).items()):
        roul = books.get(title)
        if not roul:
            continue
        f = fit(r.get('prizes') or {}, shares(roul['pool']))
        if f['verdict'] == 'off':
            out.append(('a prize share outside its band', '%s roulette, %d spins: %s' % (title, f['n'], fit_text(f))))
    g = (stats or {}).get('gamble') or {}
    if g.get('odds'):
        f = fit(g.get('rarities') or {}, g['odds'])
        if f['verdict'] == 'off':
            out.append(('rarity shares outside their band', 'the Gambler, %d pieces: %s' % (f['n'], fit_text(f))))
    return out


def live_words(mem):
    """the bet in words for the staff map (bot_live.decision_view `bet`): the roulette tokens it holds and the Gambler gold of its run; None when
    it holds none and spent none"""
    m = mem or {}
    held = ['%s %d' % (t, n) for t, n in sorted((m.get('tokens') or {}).items()) if int(n or 0) > 0]
    spent = int(m.get('spent') or 0)
    parts = []
    if held:
        parts.append('tokens: ' + ', '.join(held))
    if spent:
        parts.append('Gambler gold %d' % spent)
    return '; '.join(parts) or None


def live_steps(step, why, title=None, extra=None):
    """the plan lines of the staff bot map (bot_live.decision_view steps) for a wager visit"""
    out = ['Now: %s (%s)' % (step, why)]
    if step == 'spin':
        out.append('Walk to the %s roulette lever, pull it, read the prize' % (title or 'nearest'))
    elif step == 'gamble':
        out.append('Walk to Mordecai Ashwager, open the crates, buy inside its budget')
    if extra:
        out.append(str(extra))
    out.append('Then back to its hunt; the needs are weighed again')
    return out


def _top(d, n=10):
    return ', '.join('%s %s' % (k, d[k]) for k in sorted(d, key=lambda k: (-d[k], k))[:n])


def report_lines(stats, books=None):
    """the section "Roulettes and the Gambler (O816)" of the report (stats: run.json `wager`)"""
    if not stats:
        return []
    books = read_roulettes() if books is None else books
    out = ['== Roulettes and the Gambler (O816)']
    out.append('  bots that bet: %d; helper: %s; numbers: %s; rule: chi-square, p < %g is outside the band, at least %d observations and %d expected a '
               'bucket' % (len(stats.get('bots') or {}), 'v%d' % stats['helper'] if stats.get('helper') else 'no wager answer (older than v53)',
                           stats.get('source') or 'the roulette and Gambler configs', ALPHA, MIN_SPINS, int(MIN_EXPECTED)))
    rs = stats.get('roulettes') or {}
    if not rs:
        out.append('  roulettes: no spin (no bot carried a token or found a lever)')
    for title in sorted(rs):
        r = rs[title]
        out.append('  %s roulette: %d spins (%d token(s) spent, %d kept), %d refused, %d lost, %d prize(s) not in the pool' % (
            title, r['spins'], r['tokens'], r.get('kept', 0), r.get('refused', 0), r.get('lost', 0), r.get('unknown', 0)))
        if r['prizes']:
            out.append('    prizes: ' + _top(r['prizes']))
        roul = books.get(title)
        if roul:
            probs = shares(roul['pool'])
            n = max(1, sum(r['prizes'].values()))
            top = sorted(r['prizes'], key=lambda k: -r['prizes'][k])[:5]
            if top:
                out.append('    shares (seen / configured): ' + ', '.join('%s %.1f/%.1f %%' % (k, 100.0 * r['prizes'][k] / n, 100.0 * probs.get(k, 0))
                                                                         for k in top))
            out.append('    fit: ' + fit_text(fit(r['prizes'], probs)))
    p = stats.get('probes') or {}
    out.append('  spins tried with no token: %d (%d refused)' % (p.get('tried', 0), p.get('refused', 0)))
    g = stats.get('gamble') or {}
    out.append('  Gambler: %d visits, %d pieces for %d gold (%s), refreshes %d for %d gold, stopped at the budget %d times' % (
        g.get('visits', 0), g.get('pieces', 0), g.get('gold', 0), _top(g.get('slots') or {}) or 'no slot', (g.get('refresh') or {}).get('n', 0),
        (g.get('refresh') or {}).get('gold', 0), g.get('stops', 0)))
    if g.get('why'):
        out.append('    why that slot: ' + _top(g['why']))
    if g.get('rarities'):
        out.append('    rarities: %s; fit: %s' % (_top(g['rarities']), fit_text(fit(g['rarities'], g.get('odds') or {}))))
    st = stats.get('steps') or {}
    if st:
        out.append('  steps: ' + '; '.join('%s %s' % (k, _top(st[k])) for k in sorted(st)))
    if stats.get('fallbacks'):
        out.append('  helper steps next to a lever in place of a walk: %d' % stats['fallbacks'])
    fs = dict(stats.get('findings') or {})
    for kind, detail in share_findings(stats, books):   # the shares are judged on the whole run
        old = fs.get(kind)
        fs[kind] = dict(old, n=old.get('n', 0) + 1) if old else {'n': 1, 'first': {'bot': 'the run', 'detail': detail[:160]}, 'examples': []}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
