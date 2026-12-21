#!/usr/bin/env python3
"""Tester bots use the depot, the bank and houses like players (O807, server/README.md "Bots use the depot, the bank and houses (O807)";
tests: tester_home_test.py).

Owner 2026-11-30 (pt-BR): "Faça os bots usarem depot, banco e casas."

The walking run (testers.py run, the default since O803) only; closed test mode, --journey, --video and --teleports keep their rules. A
bot that a check or PARTY_BUSY holds is never sent on an errand, never picked as a guest and never sent gold.

  * the pure parts: the keep plan of a depot visit (what goes away, what comes back), the gold a player keeps in hand and the bank move
    of the moment, the proof of a bank move by the gold in the backpack and in the bank before and after, the broker's answers, the house
    pick and the run's cap, the guest list text, the rent rule, the needs the act loop weighs, the report section
  * the errands (async, on a bot of testers.py and its JourneyIO): depot_at_locker (the locker the journey walks to: the stash window it
    opens since O316, a few items stored and one taken back, a little sorting), bank_visit (Cassian Auric on foot: hi, balance, the bank
    window, one move, bye), house_errand (Halvard Deedkeeper's list and sale, the door, the guest list, an item or two inside and back, a bed
    now and then, the rent kept in the bank, the leave before the run ends)
  * sniff(): the house window (0x97) and the container a locker opens (0x6E) out of the server's messages

Only tester characters: the gold moves between a tester's backpack and its own bank, a transfer goes to another tester of the run, a house
is bought only from the broker's free list and left again; testers.py cleanup gives back every house a tester still owns.
"""
import random
import re
import struct

import bot_live as BL
import tester_core as TC

NPC_CHANNEL = 12           # TALKTYPE_PRIVATE_PN: the words to the NPC a player talks to (testers.NPC_CHANNEL)
BANKER = 'Cassian Auric'   # service_npcs_config.lua banker: says the balance, opens the bank window (opcode 60)
BROKER = 'Halvard Deedkeeper'   # service_npcs_config.lua broker: lists the free houses, sells one after a "yes"
NPC_WAIT = 3.0             # seconds an NPC answer is waited for
WINDOW_WAIT = 4.0          # seconds the bank window's answer is waited for
STASH_WAIT = 2.5           # seconds a stash request collects its answers (tester_checks.STASH_WAIT)
STORE_MAX = 3              # items stored in one depot visit
TAKE_P = 0.6               # share of the visits that take something back
SORT_P = 0.5               # share of the visits that move one item inside the backpack
KEEP_MIN, KEEP_MAX, KEEP_PER_LEVEL = 1000, 50000, 40   # gold kept in hand: potion money
TRANSFER_MIN_BANK = 2000   # a bot sends gold only from a balance of at least this
TRANSFER_MAX = 10000
DEPOSIT_ALL_P = 0.25       # share of the deposits said as "deposit all"
HOUSE_LEVEL = 100          # a house is for a bot of this level or more
HOUSE_RESERVE = 2.0        # gold (carried and bank) the bot needs: the price times this (the rent and the potions stay)
HOUSE_PRICE_GUESS = 20000   # the cheapest free house before a bot of the run read the list (20 tiles at the broker's 1000)
HOUSE_RUN_MAX = 4          # houses bought in one run at most
HOUSE_OWNERS_MAX = 2       # bots that own a house at the same time at most
HOUSE_STAY = (240.0, 720.0)   # seconds a bot keeps its house before it leaves
HOUSE_LEAVE_BEFORE = 420.0    # seconds before the run's end in which an owner leaves its house
BED_P = 0.35               # share of the house stays that end in the bed (a logout on it)
BED_LOGOUT = 10.0          # seconds after the use of a bed in which the connection closing is the bed's logout
ITEMS_IN_HOUSE = 2
PERSONA_HOUSE = ('trader', 'social')
FREE_LIST = 6              # houses `!tester house free` lists

RENT_PERIODS = {'daily': 86400, 'weekly': 7 * 86400, 'monthly': 30 * 86400, 'yearly': 365 * 86400}

# the findings (kinds of the report); the detail carries the exact texts
F_LOCKER = 'the depot locker did not open'
F_STORED = 'an item stored in the depot is not there after reopen'
F_COUNT = 'an item count changed in the depot without a move'
F_TAKEN = 'an item taken from the depot is not in the backpack'
F_ZERO = 'a bank move that moved no gold'
F_WRONG = 'a bank move that moved the wrong amount'
F_REFUSED = 'a bank move refused with gold enough'
F_WINDOW = 'the bank window and the backpack disagree'
F_BALANCE = 'the banker said a balance that is not the bank'
F_PEER = 'a transfer that did not reach the other tester'
F_TEXT = 'banker text with a Lua value or a placeholder'
F_BUY = 'a house buy refused with level and gold enough'
F_BUY_OWNER = 'a house sold but the bot is not its owner'
F_PRICE = 'a house buy that took the wrong gold'
F_BROKER = 'the broker does not know a house of its own list'
F_DOOR_OWNER = 'a house door that does not open for its owner'
F_DOOR_STRANGER = 'a house that lets a character in that is not invited'
F_GUESTS = 'the guest list was not kept'
F_GUEST_WINDOW = 'the guest list window did not open in the own house'
F_ITEM_PLACED = 'an item put down in the house is not there'
F_ITEM_LOST = 'an item inside the house was lost'
F_RENT = 'rent charged twice'
F_BED = 'a bed logout that does not work'
F_LEAVE = 'a house that could not be left'

def _gold(text):
    """a gold amount of a server line: the game groups thousands (1,234 / pt-BR 1.234, O1037)"""
    return int(re.sub(r'[.,]', '', text))


BANK_TEXTS = {
    'deposit': re.compile(r'You deposited ([\d.,]+) gold\. Bank balance: ([\d.,]+) gold\.'),
    'withdraw': re.compile(r'You withdrew ([\d.,]+) gold(?:\. Bank balance: ([\d.,]+) gold\.|; ([\d.,]+) gold did not fit)'),
    'transfer': re.compile(r'You transferred ([\d.,]+) gold to (.+?)\.$'),
}
INCOMING = re.compile(r'^(.+?) transferred ([\d.,]+) gold to your bank account\.')
# O821: gold the server put into the bank on its own while the bot stood at the banker (auto loot of a late corpse, a pet's fetch,
# the auto seller, a reward): "Auto loot: 16 gold to your bank." / "Auto Loot: 16 de ouro no seu banco."
CREDITS = (re.compile(r'([\d.,]+) gold \(?to your bank\b'), re.compile(r'([\d.,]+) de ouro \(?(?:no|para o) seu banco\b'))
# refusals a player meets in normal play (counted, never a finding)
EXPECTED_REFUSALS = ('do not have room or capacity', 'bank is busy', 'need level', 'between realms', 'cannot transfer to yourself',
                     'is not available')
BANK_REFUSALS = ('balance is too low', 'do not carry that much gold', 'do not carry any gold', 'balance is empty',
                 'Could not take the gold', 'does not exist', 'not a valid character name') + EXPECTED_REFUSALS
STEP_BYTES = {(0, -1): 0x65, (1, 0): 0x66, (0, 1): 0x67, (-1, 0): 0x68, (1, -1): 0x6A, (1, 1): 0x6B, (-1, 1): 0x6C, (-1, -1): 0x6D}
LUA_LEAK = re.compile(r'\bnil\b|table: 0x|%[sd]|\{name\}')


# ------------------------------------------------------------------------------------------------ the run's numbers
def new_home():
    return {'depot': {'visits': 0, 'opened': 0, 'stored': 0, 'taken': 0, 'sorted': 0, 'reads': 0, 'kinds': {}},
            'bank': {'visits': 0, 'looks': 0, 'deposits': 0, 'withdraws': 0, 'transfers': 0, 'gold_in': 0, 'gold_out': 0, 'gold_sent': 0,
                     'proved': 0, 'refused': {}},
            'houses': {'looked': 0, 'bought': 0, 'left': 0, 'buy_refused': {}, 'guests': 0, 'guests_kept': 0, 'items_placed': 0,
                       'items_back': 0, 'beds': 0, 'bed_logouts': 0, 'rent_looks': 0, 'strangers_kept_out': 0, 'stays': []},
            'owners': {}, 'claimed': [], 'fallbacks': {}, 'findings': {}}


def home_of(results):
    d = results.d
    if d.get('home') is None:
        d['home'] = new_home()
    return d['home']


def add_finding(home, kind, bot, detail, pos=None):
    f = home['findings'].get(kind)
    if f is None:
        f = home['findings'][kind] = {'n': 0, 'first': None, 'examples': []}
    row = {'bot': bot, 'detail': str(detail)[:240], 'pos': list(pos) if pos else None}
    f['n'] += 1
    if f['first'] is None:
        f['first'] = row
    elif len(f['examples']) < 3:
        f['examples'].append(row)
    return f['n']


def note_fallback(home, why):
    home['fallbacks'][why] = home['fallbacks'].get(why, 0) + 1


def r100(n, up=False):
    n = int(n)
    return -(-n // 100) * 100 if up else (n // 100) * 100


# ------------------------------------------------------------------------------------------------ the depot
ORB_RE = re.compile(r'\{\s*key\s*=\s*"(\w+)"[^}]*?\bid\s*=\s*(\d+)')


def orb_ids(text):
    """the server ids of the crafting orbs (data/lib/chaos_crafting.lua `orbs`); an empty set when the file is not there"""
    block = (text or '').split('orbs = {', 1)
    if len(block) < 2:
        return set()
    return {int(m.group(2)) for m in ORB_RE.finditer(block[1].split('\nC.', 1)[0])}


def load_orb_ids(server_dir):
    try:
        with open('%s/data/lib/chaos_crafting.lua' % server_dir, encoding='utf-8', errors='replace') as f:
            return orb_ids(f.read())
    except (OSError, TypeError):
        return set()


def keep_plan(report, orbs, rng):
    """the rows of a `!tester bag` report a player puts away in the depot: crafting orbs (for later), the pieces the Loot Buyer refuses (a
    unique or a quest item: `locked`), and one spare gear piece of the best score the bot does not wear; never a supply, coins or a bag.
    -> [(row, why)], at most STORE_MAX, a seeded pick"""
    rows = [r for r in (report or {}).get('rows') or [] if isinstance(r, dict) and r.get('k') not in ('supply', 'currency', 'container')
            and isinstance(r.get('i'), int) and r.get('cid')]
    out = []
    for r in rows:
        if r.get('id') in (orbs or ()):
            out.append((r, 'a crafting orb for later'))
    for r in rows:
        if r.get('k') == 'locked' and r.get('id') not in (orbs or ()):
            out.append((r, 'a piece the Loot Buyer does not take: kept'))
    gear = sorted((r for r in rows if r.get('s') and r.get('k') == 'sell' and (r.get('sc') or 0) > 0 and report.get('better') != r.get('i')),
                  key=lambda r: (-(r.get('sc') or 0), r['i']))
    if gear:
        out.append((gear[0], 'a gear piece for later'))
    rng.shuffle(out)
    seen, plan = set(), []
    for r, why in out:
        if r['i'] not in seen:
            seen.add(r['i'])
            plan.append((r, why))
    return plan[:STORE_MAX]


def stash_list(msgs):
    """{item id: (units, [row ids])} of every `addItems` message of a stash read; None when the window sent no list"""
    lists = [m['data'] for m in msgs or [] if isinstance(m, dict) and isinstance(m.get('data'), dict) and m['data'].get('make') == 'addItems']
    if not lists:
        return None
    out = {}
    for d in lists:
        for i in d.get('items') or []:
            if isinstance(i, dict) and isinstance(i.get('id'), int):
                n, rows = out.get(i['id'], (0, []))
                out[i['id']] = (n + int(i.get('count') or 1), rows + ([i['row']] if i.get('row') is not None else []))
    return out


def stash_closed(msgs):
    for m in msgs or []:
        d = m.get('data') if isinstance(m, dict) else None
        if isinstance(d, dict) and d.get('make') in ('access', 'tabs') and d.get('canDeposit') is False:
            return d.get('depositWhy') or 'closed'
    return None


def take_plan(listing, report, rng):
    """one entry to take back from the stash: potions when the bag holds few, else now and then a stored piece. -> (item id, row or
    None, why) or None"""
    if not listing or rng.random() >= TAKE_P:
        return None
    pots = (report or {}).get('potions') or {}
    low = [k for k in ('health', 'mana') if isinstance(pots.get(k), int) and pots[k] < 20]
    ids = sorted(listing)
    if low:
        return None   # the bag's potions are the helper's top-up (O584): a stash potion would be the same stock
    pick = rng.choice(ids)
    units, rows = listing[pick]
    if units <= 0:
        return None
    return pick, (rows[0] if rows else None), 'a stored piece back into the bag'


def depot_verdict(t):
    """[(finding kind, detail)] of a depot visit. t: opened (locker container seen), stash (a stash message came), before / after_store /
    after_take / reopen (stash_list results), stored [(id, n)], took (id, n) or None, back (the bag holds the taken item: True / False /
    None), closed (the window's reason for refusing a deposit)"""
    out = []
    if not t.get('opened') and not t.get('stash'):
        out.append((F_LOCKER, 'the locker at %s was used and neither its container nor the stash window came' % (t.get('locker'),)))
        return out
    before, stored = t.get('before'), t.get('after_store')
    if before is not None and stored is not None and not t.get('closed'):
        for iid, n in t.get('stored') or []:
            if stored.get(iid, (0, []))[0] < before.get(iid, (0, []))[0] + n:
                out.append((F_STORED, 'item %s: %s unit(s) before, %s after storing %s' % (
                    iid, before.get(iid, (0, []))[0], stored.get(iid, (0, []))[0], n)))
    last = t.get('reopen')
    if before is not None and last is not None:
        moved = {iid for iid, _ in t.get('stored') or []} | ({t['took'][0]} if t.get('took') else set())
        for iid in sorted(set(before) | set(last)):
            if iid not in moved and before.get(iid, (0, []))[0] != last.get(iid, (0, []))[0]:
                out.append((F_COUNT, 'item %s: %s unit(s) at the first read, %s at the reopen, the bot moved none' % (
                    iid, before.get(iid, (0, []))[0], last.get(iid, (0, []))[0])))
    if t.get('took') and t.get('back') is False:
        out.append((F_TAKEN, 'item %s asked back from the stash; the backpack does not hold it' % t['took'][0]))
    return out


# ------------------------------------------------------------------------------------------------ the bank
def keep_in_hand(level):
    """the gold a player keeps in the backpack: potion money that grows with the level"""
    return r100(min(KEEP_MAX, max(KEEP_MIN, KEEP_PER_LEVEL * max(1, int(level or 1)))))


def bank_plan(carried, bank, level, rng, reason=None, partner=None, need=0):
    """the bank move of the moment, as a player makes it. -> {'kind': 'deposit' | 'deposit_all' | 'withdraw' | 'transfer' | 'balance',
    'amount', 'to', 'why'}. reason: 'rent' (the house rent must be in the bank: `need`), 'market' (gold for a purchase: `need` in hand)"""
    carried, bank, keep = max(0, int(carried or 0)), max(0, int(bank or 0)), keep_in_hand(level)
    if reason == 'rent' and need > bank:
        give = min(carried, r100(need - bank, True))
        if give > 0:
            return {'kind': 'deposit', 'amount': give, 'why': 'the house rent (%d) in the bank' % need}
    if reason == 'market' and need > carried:
        take = min(bank, r100(need - carried, True))
        if take > 0:
            return {'kind': 'withdraw', 'amount': take, 'why': 'gold in hand for a purchase of %d' % need}
    if carried >= keep + 1000:
        if rng.random() < DEPOSIT_ALL_P:
            return {'kind': 'deposit_all', 'amount': carried, 'why': 'after the hunt: all the coins into the bank (the shops take from it)'}
        return {'kind': 'deposit', 'amount': r100(carried - keep), 'why': 'after the hunt: keeps %d in hand for potions' % keep}
    if carried < keep // 2 and bank >= keep:
        return {'kind': 'withdraw', 'amount': r100(keep - carried, True), 'why': 'potion money: %d in hand of %d' % (carried, keep)}
    if partner and bank >= TRANSFER_MIN_BANK and rng.random() < 0.5:
        amount = max(100, min(TRANSFER_MAX, r100(bank * (0.01 + 0.04 * rng.random()))))
        return {'kind': 'transfer', 'amount': amount, 'to': partner, 'why': 'a share for %s' % partner}
    return {'kind': 'balance', 'amount': 0, 'why': 'a look at the balance'}


def bank_action(plan):
    """the bank window's request of a move: (action, data) of game_bank (bank.lua)"""
    k, n = plan['kind'], int(plan.get('amount') or 0)
    if k == 'deposit_all':
        return 'depositAll', ['gold']
    if k == 'transfer':
        return 'transfer', ['gold', plan['to'], n]
    return k, ['gold', n]


def balance_said(text):
    """the gold of the banker's balance line ("Your account holds 12345 gold coins." / the window line), else None"""
    m = re.search(r'(?:account holds|balance is) ([\d.,]+) gold', text or '')
    return _gold(m.group(1)) if m else None


def incoming(texts, me=None):
    """gold other testers sent to this bot's bank in these texts"""
    n = 0
    for t in texts or []:
        m = INCOMING.match(t)
        if m and m.group(1) != me:
            n += _gold(m.group(2))
    return n


def credits(texts):
    """gold the server lines say went into the bank on their own (not a tester's transfer: `incoming`)"""
    n = 0
    for t in texts or []:
        if INCOMING.match(t):
            continue
        for rx in CREDITS:
            m = rx.search(t)
            if m:
                n += _gold(m.group(1))
                break
    return n


def balance_finding(said, *reads):
    """O821: the banker's balance against the bank read before and after the talk; gold the server credits in between (a late
    auto loot) moves it, so a finding only when the line matches neither read. -> the detail or None"""
    held = [r for r in reads if isinstance(r, int)]
    if said is None or not held or said in held:
        return None
    return 'the banker said %d, the bank holds %s' % (said, ' then '.join(str(r) for r in held))


def bank_verdict(plan, before, after, texts, window=None, peer_got=None):
    """(moved gold, [(finding, detail)]) of one move proved by the gold in the backpack and the bank before and after (`!tester gold`:
    money, bank), the server's lines in between and the bank window's last state (carried, bank). A refusal the server explains is no
    move; a refusal of a move the gold allowed is a finding; no change without a refusal is a finding with the exact texts"""
    k, n = plan['kind'], int(plan.get('amount') or 0)
    texts = [str(t) for t in texts or []]
    said = ' | '.join(texts[-6:]) or 'no server line'
    if not isinstance(before, dict) or not isinstance(after, dict):
        return 0, []
    dc = int(after.get('money') or 0) - int(before.get('money') or 0)
    extra = incoming(texts, plan.get('me')) + credits(texts)
    db = int(after.get('bank') or 0) - int(before.get('bank') or 0) - extra
    out = []
    refusal = next((t for t in texts if any(r in t for r in BANK_REFUSALS)), None)
    if refusal:
        if any(r in refusal for r in EXPECTED_REFUSALS):
            return 0, []
        can = {'deposit': int(before.get('money') or 0) >= n, 'deposit_all': int(before.get('money') or 0) > 0,
               'withdraw': int(before.get('bank') or 0) >= n, 'transfer': int(before.get('bank') or 0) >= n}.get(k, False)
        if can:
            out.append((F_REFUSED, '%s %d with %d carried and %d in the bank: "%s"' % (k, n, before.get('money') or 0, before.get('bank') or 0, refusal)))
        return 0, out
    if k == 'deposit_all':
        want_c, want_b = -int(before.get('money') or 0), int(before.get('money') or 0)
    elif k == 'deposit':
        want_c, want_b = -n, n
    elif k == 'withdraw':
        paid = n
        for t in texts:
            m = BANK_TEXTS['withdraw'].search(t)
            if m:
                paid = _gold(m.group(1))   # what fitted; the rest stays in the bank ("did not fit")
        want_c, want_b = paid, -paid
    elif k == 'transfer':
        want_c, want_b = 0, -n
    else:
        return 0, []
    if dc == 0 and db == 0:
        out.append((F_ZERO, '%s %d: backpack %d -> %d, bank %d -> %d; the server said: %s' % (
            k, n, before.get('money') or 0, after.get('money') or 0, before.get('bank') or 0, after.get('bank') or 0, said)))
        return 0, out
    if (dc, db) != (want_c, want_b):
        out.append((F_WRONG, '%s %d: the backpack moved %+d (want %+d), the bank %+d (want %+d); the server said: %s' % (
            k, n, dc, want_c, db, want_b, said)))
    if isinstance(window, (list, tuple)) and len(window) >= 2 and all(isinstance(v, int) for v in window[:2]):
        a_c, a_b = int(after.get('money') or 0), int(after.get('bank') or 0)
        if window[0] != a_c or window[1] not in (a_b, a_b - extra):
            out.append((F_WINDOW, 'the window shows %d carried and %d in the bank, the helper reads %d and %d' % (window[0], window[1], a_c, a_b)))
    if k == 'transfer' and peer_got is False:
        out.append((F_PEER, '%d gold to %s: the sender lost it, no "transferred" line reached the other tester' % (n, plan.get('to'))))
    return abs(want_b) if not out else 0, out


def text_leak(text):
    """a banker or broker line with a Lua value or a placeholder that was never filled"""
    return bool(LUA_LEAK.search(text or ''))


# ------------------------------------------------------------------------------------------------ houses
def house_candidate(index, persona):
    """the bots that may buy a house in a run: mostly traders and social ones, a few others (seeded by the index)"""
    rng = random.Random(104729 * (int(index) + 1))
    main = (persona or {}).get('main')
    return rng.random() < (0.5 if main in PERSONA_HOUSE else 0.1)


def house_ok(level, gold, cheapest, home, name):
    """may the bot look for a house now: its level, its gold (carried and bank) against the cheapest free house, the run's caps"""
    if int(level or 0) < HOUSE_LEVEL:
        return False, 'level %d under %d' % (int(level or 0), HOUSE_LEVEL)
    if name in home['owners']:
        return True, 'owns one'
    if home['houses']['bought'] >= HOUSE_RUN_MAX:
        return False, 'the run bought %d houses already' % HOUSE_RUN_MAX
    if len(home['owners']) >= HOUSE_OWNERS_MAX:
        return False, '%d testers own a house now' % len(home['owners'])
    if cheapest is not None and int(gold or 0) < HOUSE_RESERVE * cheapest:
        return False, '%d gold, the cheapest free house costs %d' % (int(gold or 0), cheapest)
    return True, 'level %d and %d gold' % (int(level or 0), int(gold or 0))


def pick_house(free, gold, claimed, rng):
    """one house of the helper's free list (nearest first) the bot can pay twice over, not claimed by another bot of the run. -> row or None"""
    rows = [h for h in free or [] if isinstance(h, dict) and isinstance(h.get('id'), int) and h['id'] not in (claimed or ())
            and isinstance(h.get('price'), int) and 0 < h['price'] * HOUSE_RESERVE <= int(gold or 0) and h.get('name')]
    if not rows:
        return None
    rows = rows[:3]
    return rng.choice(rows)


def broker_answer(text):
    """what the broker's line says: ('offer', price) | ('bought', name) | ('refused', reason key) | ('list', None) | (None, None)"""
    t = text or ''
    m = re.search(r'costs (\d+) gold coins, paid from your backpack', t)
    if m:
        return 'offer', int(m.group(1))
    m = re.match(r'(.+) is yours\.', t)
    if m:
        return 'bought', m.group(1)
    for key, words in (('premium', 'needs a premium account'), ('off', 'not for sale on this server'), ('taken', 'already has an owner'),
                       ('owns', 'already own a house'), ('unknown', 'know no house of that name'), ('many', 'More than one house'),
                       ('money', 'gold coins (carried or in the bank) for that house'), ('cannot', 'cannot be done now'),
                       ('declined', 'As you wish')):
        if words in t:
            return 'refused', key
    if 'free houses' in t or 'Free houses by town' in t or 'No house is free' in t:
        return 'list', None
    return None, None


def buy_verdict(reason, level, gold, price, listed_free=True):
    """(finding kind or None, why) of a broker refusal. A premium rule, houses off and a race with another buyer are expected"""
    if reason in ('premium', 'off', 'declined'):
        return None, 'expected: %s' % reason
    if reason == 'money':
        if price and int(gold or 0) >= int(price) and int(level or 0) >= HOUSE_LEVEL:
            return F_BUY, 'refused for money with %d gold for a price of %d (level %d)' % (int(gold or 0), int(price), int(level or 0))
        return None, 'not enough gold'
    if reason in ('unknown', 'many'):
        return F_BROKER, 'the broker answered "%s" for a house of the helper\'s free list' % reason
    if reason == 'taken':
        return (F_BUY, 'refused as owned a moment after the free list named it') if listed_free else (None, 'taken')
    if reason == 'owns':
        return F_BUY, 'the broker says the bot owns a house; the helper sees none'
    return F_BUY, 'refused: %s' % reason


def guest_text(text, name):
    """the guest list window's text with `name` on its own line (once)"""
    lines = [ln.strip() for ln in (text or '').replace('\r', '').split('\n')]
    lines = [ln for ln in lines if ln]
    if not any(ln.lower() == name.lower() for ln in lines):
        lines.append(name)
    return '\n'.join(lines)


def guests_of(house):
    g = (house or {}).get('guests')
    if isinstance(g, list):
        return [str(x) for x in g]
    if isinstance(g, str):
        return [ln.strip() for ln in g.split('\n') if ln.strip() and not ln.strip().startswith('#')]
    return []


def rent_finding(prev, cur):
    """a rent charged twice: two looks at the own house ({'paid' (houses.paid), 'rent', 'period', 'bank'}) where the paid-until time went
    on by more than one period at once, or the bank fell by two rents or more while it went on by one. -> detail or None"""
    if not isinstance(prev, dict) or not isinstance(cur, dict):
        return None
    p0, p1, rent = prev.get('paid'), cur.get('paid'), cur.get('rent')
    period = RENT_PERIODS.get(str(cur.get('period') or '').lower())
    if not all(isinstance(v, int) for v in (p0, p1, rent)) or not period or rent <= 0 or p0 <= 0 or p1 <= p0:
        return None
    steps = (p1 - p0 + period // 2) // period
    if steps >= 2:
        return 'paid until moved %d periods at once (%d -> %d)' % (steps, p0, p1)
    b0, b1 = prev.get('bank'), cur.get('bank')
    if steps == 1 and isinstance(b0, int) and isinstance(b1, int) and b0 - b1 >= 2 * rent:
        return 'one rent period paid and the bank fell by %d (rent %d)' % (b0 - b1, rent)
    return None


# ------------------------------------------------------------------------------------------------ the needs
def needs(state, persona):
    """{behaviour: (score, why)} of the bank and the house, added to tester_explore.needs (the depot is its `depot` need). state: carried,
    bank (None: unknown), level, since {'bank', 'house'}, reason (('rent' | 'market', gold) a bank move asked), owns (the bot owns a house),
    leave_why (the stay is over or the run ends), house_ok ((bool, why)), candidate, busy (a check holds it), resting"""
    m = (persona or {}).get('mix') or {'trader': 0.25, 'social': 0.25}
    s = dict(state or {})
    if s.get('busy') or s.get('resting'):
        return {}
    since = s.get('since') or {}

    def ago(name, cap, per):
        t = since.get(name)
        return cap if t is None else min(cap, float(t) / per)
    out = {}
    carried, keep = int(s.get('carried') or 0), keep_in_hand(s.get('level'))
    trader, social = float(m.get('trader', 0.25)), float(m.get('social', 0.25))
    if s.get('reason'):
        out['bank'] = (62.0, 'gold for %s: %d' % (s['reason'][0], s['reason'][1]))
    elif carried >= keep + 1000:
        out['bank'] = (12.0 + min(40.0, 4.0 * carried / max(1, keep)) + 15.0 * trader,
                       'carries %d gold and keeps %d in hand: the rest into the bank' % (carried, keep))
    elif s.get('bank') is not None and carried < keep // 2 and int(s['bank']) >= keep:
        out['bank'] = (18.0 + 10.0 * trader, 'potion money short: %d in hand of %d' % (carried, keep))
    else:
        out['bank'] = (2.0 + 10.0 * trader + ago('bank', 6, 120), 'a word with the banker: the balance (trader share %d %%)' % round(100 * trader))
    if s.get('owns'):
        if s.get('leave_why'):
            out['house'] = (95.0, 'leaves its house: %s' % s['leave_why'])
        else:
            out['house'] = (8.0 + 20.0 * social + ago('house', 10, 60), 'in its own house a while: the guest list, a few items, the bed')
    elif s.get('candidate') and (s.get('house_ok') or (False,))[0]:
        out['house'] = (3.0 + 16.0 * (trader + social) + ago('house', 8, 120), 'a house of its own: %s' % s['house_ok'][1])
    return {k: (round(v, 2), why) for k, (v, why) in out.items()}


# ------------------------------------------------------------------------------------------------ the packets
CONTAINER_RE = re.compile(rb'\x6e([\x00-\x0f])([\x00-\xff]{2})\xff')


def sniff(plain):
    """{'containers': [(container id, client id, name)], 'house_window': (window id, text) or None} of one decrypted server message"""
    out = {'containers': [], 'house_window': None}
    for m in CONTAINER_RE.finditer(plain or b''):
        i = m.end()
        if plain[i:i + 1] == b'\xfe':
            i += 1
        # F2: a login with our client's markers (loadtest.game_markers) gets the item attributes of src-patch 0003 after the item:
        # u16 count, then u16 key + u64 value each; the plain wire has none
        for skip in (0, None):
            if skip is None:
                if i + 2 > len(plain):
                    break
                skip = 2 + 10 * (plain[i] | plain[i + 1] << 8)
            j = i + skip
            if j + 2 > len(plain):
                continue
            size = plain[j] | plain[j + 1] << 8
            name = plain[j + 2:j + 2 + size]
            if 2 <= size <= 40 and len(name) == size and all(32 <= c < 127 for c in name):
                out['containers'].append((m.group(1)[0], struct.unpack('<H', m.group(2))[0], name.decode('latin-1')))
                break
    k = (plain or b'').find(b'\x97\x00')
    while k >= 0:
        if k + 8 <= len(plain):
            wid = struct.unpack('<I', plain[k + 2:k + 6])[0]
            size = plain[k + 6] | plain[k + 7] << 8
            body = plain[k + 8:k + 8 + size]
            if size <= 4096 and len(body) == size and all(c in (9, 10, 13) or 32 <= c < 256 for c in body):
                out['house_window'] = (wid, body.decode('latin-1'))
                break
        k = plain.find(b'\x97\x00', k + 1)
    return out


def seen(store, plain):
    """what an errand watches for (bot.home_seen) out of one server message: the containers that opened, the newest house window"""
    got = sniff(plain)
    store.setdefault('containers', []).extend(got['containers'])
    del store['containers'][:-8]
    if got['house_window']:
        store['house_window'] = got['house_window']
    return store


def bed_logout(bot, now, text=None):
    """the connection closed within BED_LOGOUT seconds of the use of a bed with no text of the server: the bed's logout, no kick"""
    at = getattr(bot, 'bed_at', None)
    if at is None or now - at > BED_LOGOUT or text:
        return False
    bot.bed_at = None
    return True


def house_window_packet(window_id, text, door=0):
    """the client's answer to the house window (0x8A): u8 door id, u32 window id, the text"""
    b = text.encode('latin-1', 'replace')
    return b'\x8a' + struct.pack('<BI', door, window_id) + struct.pack('<H', len(b)) + b


def is_locker(name):
    n = (name or '').lower()
    return 'locker' in n or 'depot' in n


# ------------------------------------------------------------------------------------------------ the report
def report_lines(home):
    """the section "Depot, bank and houses (O807)" of the report (home: run.json `home`)"""
    d, b, h = home.get('depot') or {}, home.get('bank') or {}, home.get('houses') or {}
    out = ['== Depot, bank and houses (O807)',
           'depot: %d visits, the locker opened %d times; %d items stored, %d taken back, %d moved inside the bag; %d stash reads' % (
               d.get('visits', 0), d.get('opened', 0), d.get('stored', 0), d.get('taken', 0), d.get('sorted', 0), d.get('reads', 0))]
    if d.get('kinds'):
        out.append('  stored by why: ' + ', '.join('%s %d' % kv for kv in sorted(d['kinds'].items(), key=lambda kv: -kv[1])))
    out.append('bank: %d visits at %s (%d balance looks); %d deposits (%d gold in), %d withdrawals (%d gold out), %d transfers to testers '
               '(%d gold); %d moves proved by the backpack and the bank' % (
                   b.get('visits', 0), BANKER, b.get('looks', 0), b.get('deposits', 0), b.get('gold_in', 0), b.get('withdraws', 0),
                   b.get('gold_out', 0), b.get('transfers', 0), b.get('gold_sent', 0), b.get('proved', 0)))
    if b.get('refused'):
        out.append('  refused as a player meets it: ' + ', '.join('%s %d' % kv for kv in sorted(b['refused'].items(), key=lambda kv: -kv[1])))
    out.append('houses: %d looks at the broker\'s list, %d bought, %d left; %d guests put on a list (%d kept), %d items put down inside '
               '(%d taken back), %d beds used (%d logouts), %d rent looks, %d times a house kept its former owner out' % (
                   h.get('looked', 0), h.get('bought', 0), h.get('left', 0), h.get('guests', 0), h.get('guests_kept', 0),
                   h.get('items_placed', 0), h.get('items_back', 0), h.get('beds', 0), h.get('bed_logouts', 0), h.get('rent_looks', 0),
                   h.get('strangers_kept_out', 0)))
    if h.get('buy_refused'):
        out.append('  buys refused: ' + ', '.join('%s %d' % kv for kv in sorted(h['buy_refused'].items(), key=lambda kv: -kv[1])))
    for s in (h.get('stays') or [])[:8]:
        out.append('  %s: %s, %d s' % (s.get('bot'), s.get('house'), int(s.get('s') or 0)))
    if home.get('owners'):
        out.append('  still owned at the end of the report (testers.py cleanup gives them back): ' + ', '.join(
            '%s (house %s)' % kv for kv in sorted(home['owners'].items())))
    if home.get('fallbacks'):
        out.append('helper teleports in place of walking: ' + ', '.join('%s %d' % kv for kv in sorted(home['fallbacks'].items(), key=lambda kv: -kv[1])))
    f = home.get('findings') or {}
    if not f:
        out.append('findings: none')
    else:
        out.append('findings:')
        for kind, v in sorted(f.items(), key=lambda kv: -kv[1]['n']):
            first = v.get('first') or {}
            out.append('  %s: %d (first %s: %s)' % (kind, v['n'], first.get('bot'), first.get('detail')))
            for e in v.get('examples') or []:
                out.append('    also %s: %s' % (e.get('bot'), e.get('detail')))
    return out


# ------------------------------------------------------------------------------------------------ the errands (on a bot of testers.py)
def _new_texts(bot, n0):
    new = min(bot.recent_n - n0, len(bot.recent))
    return list(bot.recent[-new:]) if new > 0 else []


def _pos(bot):
    p = getattr(bot, 'last_pos', None)
    return tuple(p) if isinstance(p, (list, tuple)) and len(p) == 3 else None


def _finding(bot, kind, detail):
    home = home_of(bot.results)
    add_finding(home, kind, bot.name, detail, _pos(bot))
    bot.results.log(bot, 'HOME', 'finding: %s: %s' % (kind, detail))


def _view(bot, kind, errand, plan):
    """the staff map (O727): the errand in words after the need's reason, its steps as the plan (bot_live.decision_view)"""
    try:
        v = BL.decision_view(kind, '', None, plan, errand=errand)
        bot.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])
    except Exception:  # noqa: BLE001 - the staff map is a view only
        pass


async def _say_npc(bot, io, text, first=False, wait=NPC_WAIT):
    """a word to the NPC the bot stands at (hi as a plain say, the rest in the NPC channel); -> the server lines of the next `wait` seconds"""
    n0 = bot.recent_n
    bot.say(text) if first else bot.say(text, NPC_CHANNEL)
    await io.sleep(wait)
    return _new_texts(bot, n0)


async def reach(bot, io, clock, npc, why):
    """next to a service NPC of the hub on foot (the Town Portal first); the helper's `enter npc` last (counted). -> True when there"""
    if not await bot.go_town(clock, why):
        return False
    how = await bot.walk_to('npc ' + npc, clock)
    if how == 'foot':
        return True
    if how == 'gone':
        return False
    r = await bot.helper_says('enter npc ' + npc, 'enter', 8.0)
    if isinstance(r, dict) and not r.get('err'):
        note_fallback(home_of(bot.results), '%s: enter npc %s: %s' % (why, npc, how))
        bot.fallback('%s: enter npc %s: %s' % (why, npc, how))
        return True
    return False


async def gold_now(bot):
    r = await bot.helper_says('gold', 'gold', 6.0)
    if isinstance(r, dict) and not r.get('err') and isinstance(r.get('bank'), int):
        bot.home_bank = r['bank']
        return {'money': int(r.get('money') or 0), 'bank': int(r['bank'])}
    return None


# ---- the depot
async def depot_at_locker(bot, io, lk):
    """at the locker the journey walked to (testers.HomeIO.open_locker): use it, see it open (its container or the stash window it opens
    since O316), read the stash, store what the keep plan names, take one thing back, move one item inside the bag, read the stash again"""
    home = home_of(bot.results)
    dep = home['depot']
    dep['visits'] += 1
    if not io.alive() or not all(isinstance(lk.get(k), int) for k in ('x', 'y', 'z', 'cid')):
        return False
    bot.results.keep('journey_depot')
    rng = bot.rng()
    _view(bot, 'depot', 'puts loot away, takes back what it needs (O807)',
          ['Open the depot locker', 'Store: orbs, pieces the Loot Buyer refuses, a spare gear piece', 'Take one thing back', 'Read it again'])
    bot.home_seen = {'containers': [], 'house_window': None}
    t = {'locker': (lk['x'], lk['y'], lk['z']), 'stored': [], 'took': None, 'back': None, 'closed': None}
    bot.conn.send(TC.use_packet((lk['x'], lk['y'], lk['z']), lk['cid'], int(lk.get('sp') or 1)))
    first = await io.collect('stash', 'Stash', [], 2.0)
    t['opened'] = any(is_locker(c[2]) for c in bot.home_seen['containers'])
    t['stash'] = bool(first)
    if t['opened'] or t['stash']:
        dep['opened'] += 1
    reads = await io.collect('stash', 'Stash', [{'make': 'SendItems'}], STASH_WAIT)
    dep['reads'] += 1
    t['before'] = stash_list(reads)
    report = await bot.keep_report()
    plan = keep_plan(report, getattr(bot.args, 'orb_ids', None) or set(), rng) if report else []
    if plan and t['before'] is not None:
        await bot.open_bag(report)
        for row, why in sorted(plan, key=lambda p: -p[0]['i']):   # the last slot first: the earlier slots keep their place
            n = int(row.get('n') or 1)
            msgs = await io.collect('stash', 'Stash', [{'make': 'Stash', 'Pos': {'x': 65535, 'y': 64, 'z': row['i'], 'stackpos': row['i']},
                                                        'ItemId': int(row['cid']), 'Count': n, 'UpdateList': False}], 1.0)
            t['closed'] = t['closed'] or stash_closed(msgs)
            t['stored'].append((row['id'], n))
            dep['kinds'][why] = dep['kinds'].get(why, 0) + 1
            bot.results.log(bot, 'HOME', 'depot: stored item %s x%d (%s)' % (row['id'], n, why))
        t['after_store'] = stash_list(await io.collect('stash', 'Stash', [{'make': 'SendItems'}], STASH_WAIT))
        dep['reads'] += 1
        if t['after_store'] is not None and not t['closed']:
            dep['stored'] += sum(1 for iid, n in t['stored']
                                 if t['after_store'].get(iid, (0, []))[0] >= (t['before'] or {}).get(iid, (0, []))[0] + n)
    listing = t.get('after_store') or t.get('before')
    take = take_plan(listing, report, rng) if listing and not t['closed'] else None
    if take:
        iid, row, why = take
        ask = {'make': 'Redeem', 'row': row} if row is not None else {'make': 'Redeem', 'item': iid, 'count': 1}
        await io.collect('stash', 'Stash', [ask], 1.0)
        t['took'] = (iid, 1)
        after = await bot.keep_report()
        if after is not None and len(after.get('rows') or []) >= int(after.get('used') or 0):
            t['back'] = any(r.get('id') == iid for r in after.get('rows') or [])
            if t['back']:
                dep['taken'] += 1
        report = after or report
        bot.results.log(bot, 'HOME', 'depot: took item %s back (%s)' % (iid, why))
    if report and rng.random() < SORT_P:
        rows = [r for r in report.get('rows') or [] if r.get('k') in ('sell', 'junk') and isinstance(r.get('i'), int)]
        if len(rows) >= 2:
            a = rng.choice(rows)
            bot.conn.send(TC.move_packet((0xFFFF, 0x40, a['i']), int(a['cid']), a['i'], (0xFFFF, 0x40, 0), int(a.get('n') or 1)))
            dep['sorted'] += 1
            await io.sleep(0.8)
    if t['before'] is not None:
        await io.sleep(1.0)
        t['reopen'] = stash_list(await io.collect('stash', 'Stash', [{'make': 'SendItems'}], STASH_WAIT))
        dep['reads'] += 1
    for c in bot.home_seen['containers']:
        if is_locker(c[2]):
            bot.conn.send(b'\x87' + bytes([c[0]]))
    for kind, detail in depot_verdict(t):
        _finding(bot, kind, detail)
    bot.home_seen = None
    return True


# ---- the bank
def _peers(bot, online, busy):
    """testers of the run a bot may send gold to or invite: its party first, then any online tester; never one a check holds"""
    names = []
    try:
        g = bot.group()
    except Exception:  # noqa: BLE001 - a bot of a run without the social hub
        g = None
    if g is not None:
        names += [n for n in g.names() if n and n != bot.name]
    names += sorted(b.name for b in (online or {}).values() if getattr(b, 'name', None) and b.name != bot.name)
    out = []
    for n in names:
        if n not in out and n not in (busy or ()) and any(getattr(b, 'name', None) == n and b.alive for b in (online or {}).values()):
            out.append(n)
    return out


async def bank_visit(bot, io, clock, online, busy):
    """Cassian Auric on foot: hi, balance (compared with the bank), "deposit" opens the bank window, one move a player makes, the gold before
    and after (`!tester gold`) proves it, bye"""
    home = home_of(bot.results)
    bank = home['bank']
    rng = bot.rng()
    if not await reach(bot, io, clock, BANKER, 'bank'):
        return False
    bank['visits'] += 1
    before = await gold_now(bot)
    if before is None:
        return False
    peers = _peers(bot, online, busy)
    reason = getattr(bot, 'home_reason', None)
    plan = bank_plan(before['money'], before['bank'], bot.level, rng, reason[0] if reason else None, peers[0] if peers else None,
                     reason[1] if reason else 0)
    plan['me'] = bot.name
    _view(bot, 'bank', plan['why'], ['Walk to %s' % BANKER, 'hi, balance', '%s %s' % (plan['kind'].replace('_', ' '), plan.get('amount') or ''),
                                     'The gold before and after proves it', 'bye'])
    said = await _say_npc(bot, io, 'hi', True)
    said += await _say_npc(bot, io, 'balance')
    for t in said:
        if text_leak(t) and not t.startswith('[tester-'):
            _finding(bot, F_TEXT, t[:160])
    seen = [balance_said(t) for t in said if balance_said(t) is not None]
    bank['looks'] += 1
    now = await gold_now(bot)   # O821: the bank again after the talk: the server may have credited gold meanwhile (a late auto loot)
    wrong = balance_finding(seen[-1] if seen else None, before['bank'], now['bank'] if now else None)
    if wrong:
        _finding(bot, F_BALANCE, '%s ("%s")' % (wrong, said[-1][:100]))
    before = now or before   # the move is proved from the read right before it
    ok = True
    if plan['kind'] != 'balance':
        await _say_npc(bot, io, {'deposit': 'deposit', 'deposit_all': 'deposit all', 'withdraw': 'withdraw', 'transfer': 'transfer'}[plan['kind']])
        action, data = bank_action(plan)
        peer = next((b for b in (online or {}).values() if getattr(b, 'name', None) == plan.get('to')), None)
        p0 = peer.recent_n if peer is not None else 0
        n0 = bot.recent_n
        msg = await io.request('bank', action, data, ['open'], WINDOW_WAIT)
        await io.sleep(1.0)
        texts = _new_texts(bot, n0)
        after = await gold_now(bot)
        peer_got = None
        if plan['kind'] == 'transfer' and peer is not None:
            peer_got = any(('%s transferred %s gold' % (bot.name, '{:,}'.format(plan['amount']))) in x for x in _new_texts(peer, p0))
        window = (msg or {}).get('data') if isinstance(msg, dict) else None
        moved, found = bank_verdict(plan, before, after, texts, window, peer_got)
        refusal = next((x for x in texts if any(r in x for r in EXPECTED_REFUSALS)), None)
        if refusal:
            bank['refused'][refusal[:60]] = bank['refused'].get(refusal[:60], 0) + 1
        for kind, detail in found:
            _finding(bot, kind, detail)
        if moved:
            bank['proved'] += 1
            key = {'deposit': 'deposits', 'deposit_all': 'deposits', 'withdraw': 'withdraws', 'transfer': 'transfers'}[plan['kind']]
            bank[key] += 1
            bank[{'deposits': 'gold_in', 'withdraws': 'gold_out', 'transfers': 'gold_sent'}[key]] += moved
            bot.results.log(bot, 'HOME', 'bank: %s %d proved (%s)' % (plan['kind'], moved, plan['why']))
            if reason:
                bot.home_reason = None
        ok = not found
    await _say_npc(bot, io, 'bye', wait=0.5)
    return ok


# ---- houses
async def house_look(bot, what='mine'):
    r = await bot.helper_says('house ' + what, 'house', 6.0)
    return r if isinstance(r, dict) and not r.get('err') else None


async def _go_inside(bot, io, clock, h):
    """from the street into the house: the entry, the door used when it is closed, the inside tile. -> the helper's look or None"""
    e, inside = h.get('entry'), h.get('spot')
    if not isinstance(e, dict) or not isinstance(inside, dict):
        return None
    await bot.walk_to('pos %d %d %d' % (e['x'], e['y'], e['z']), clock)
    for d in h.get('doors') or []:
        if isinstance(d, dict) and not d.get('open') and all(isinstance(d.get(k), int) for k in ('x', 'y', 'z', 'cid')):
            bot.conn.send(TC.use_packet((d['x'], d['y'], d['z']), d['cid'], int(d.get('sp') or 1)))
            await io.sleep(1.0)
            break
    await bot.walk_to('pos %d %d %d' % (inside['x'], inside['y'], inside['z']), clock)
    look = await house_look(bot, 'look %d' % h['id'])
    if look and not look.get('inside') and isinstance(look.get('pos'), dict):
        p = look['pos']
        dx, dy = max(-1, min(1, inside['x'] - p['x'])), max(-1, min(1, inside['y'] - p['y']))
        if (dx, dy) != (0, 0):
            bot.conn.send(bytes([STEP_BYTES[(dx, dy)]]))   # the last step onto the inside tile (the path helper stops next to it)
            bot.moved()
            await io.sleep(0.8)
            look = await house_look(bot, 'look %d' % h['id'])
    return look


async def _buy(bot, io, clock, home):
    """the broker's list, a free house the bot can pay twice over, buy, yes; -> the helper's look at the new house or None"""
    hs = home['houses']
    free = await house_look(bot, 'free %d' % FREE_LIST)
    rows = (free or {}).get('houses') or []
    g0 = await gold_now(bot)
    if g0 is None:
        return None
    prices = [h['price'] for h in rows if isinstance(h, dict) and isinstance(h.get('price'), int) and h['price'] > 0]
    if prices:
        home['cheapest'] = min(prices)
    pick = pick_house(rows, g0['money'] + g0['bank'], home['claimed'], bot.rng())
    if pick is None:
        return None
    home['claimed'].append(pick['id'])
    _view(bot, 'house', 'buys %s (%d gold) at %s' % (pick['name'], pick['price'], BROKER),
          ['Walk to %s' % BROKER, 'list, buy %s, yes' % pick['name'], 'Walk to the door, in', 'Guest list, items, the bed', 'Leave it before the run ends'])
    if not await reach(bot, io, clock, BROKER, 'house'):
        return None
    await _say_npc(bot, io, 'hi', True)
    listed = await _say_npc(bot, io, 'list')
    hs['looked'] += 1
    for t in listed:
        if text_leak(t) and not t.startswith('[tester-'):
            _finding(bot, F_TEXT, t[:160])
    said = await _say_npc(bot, io, 'buy ' + pick['name'])
    kind, val = None, None
    for t in said:
        k, v = broker_answer(t)
        if k in ('offer', 'refused'):
            kind, val = k, v
    if kind == 'offer':
        said = await _say_npc(bot, io, 'yes')
        kind, val = None, None
        for t in said:
            k, v = broker_answer(t)
            if k in ('bought', 'refused'):
                kind, val = k, v
    await _say_npc(bot, io, 'bye', wait=0.5)
    if kind != 'bought':
        reason = val if kind == 'refused' else 'no answer'
        hs['buy_refused'][reason] = hs['buy_refused'].get(reason, 0) + 1
        f, why = buy_verdict(reason, bot.level, g0['money'] + g0['bank'], pick['price'])
        if f:
            _finding(bot, f, '%s (%s); the broker said: %s' % (why, pick['name'], ' | '.join(said)[:160]))
        return None
    mine = await house_look(bot, 'mine')
    if not mine or mine.get('id') != pick['id']:
        _finding(bot, F_BUY_OWNER, '%s: the broker said it is ours, the helper sees %s' % (pick['name'], (mine or {}).get('id')))
        return None
    g1 = await gold_now(bot)
    if g1 is not None and (g0['money'] + g0['bank']) - (g1['money'] + g1['bank']) != pick['price']:
        _finding(bot, F_PRICE, '%s costs %d; the gold went %d -> %d' % (pick['name'], pick['price'], g0['money'] + g0['bank'],
                                                                          g1['money'] + g1['bank']))
    hs['bought'] += 1
    home['owners'][bot.name] = pick['id']
    bot.home_house = {'id': pick['id'], 'name': pick['name'], 'since': io.now(), 'stay': HOUSE_STAY[0] + (HOUSE_STAY[1] - HOUSE_STAY[0]) * bot.rng().random(),
                      'rent': None, 'guest': None, 'bed': bot.rng().random() < BED_P, 'done': set()}
    if isinstance(mine.get('rent'), int) and mine['rent'] > 0:
        bot.home_reason = ('rent', mine['rent'])   # the rent is paid from the bank: the next bank visit keeps it there
    bot.results.log(bot, 'HOME', 'house: bought %s for %d' % (pick['name'], pick['price']))
    return mine


def _rent_look(bot, mine):
    hh = bot.home_house
    cur = {'paid': mine.get('paid'), 'rent': mine.get('rent'), 'period': mine.get('period'), 'bank': getattr(bot, 'home_bank', None)}
    home_of(bot.results)['houses']['rent_looks'] += 1
    why = rent_finding(hh.get('rent'), cur)
    if why:
        _finding(bot, F_RENT, '%s: %s' % (hh.get('name'), why))
    hh['rent'] = cur


async def _guest(bot, io, mine, online, busy):
    hs = home_of(bot.results)['houses']
    peers = _peers(bot, online, busy)
    if not peers:
        return
    guest = peers[0]
    bot.home_seen = {'containers': [], 'house_window': None}
    n0 = bot.recent_n
    bot.say('aleta sio')
    for _ in range(8):
        await io.sleep(0.5)
        if bot.home_seen and bot.home_seen.get('house_window'):
            break
    win = (bot.home_seen or {}).get('house_window')
    bot.home_seen = None
    if not win:
        _finding(bot, F_GUEST_WINDOW, '"aleta sio" in %s: no window; the server said: %s' % (mine.get('name'), ' | '.join(_new_texts(bot, n0))[:160]))
        return
    bot.conn.send(house_window_packet(win[0], guest_text(win[1], guest)))
    await io.sleep(1.5)
    hs['guests'] += 1
    look = await house_look(bot, 'mine')
    if look and guest.lower() in [g.lower() for g in guests_of(look)]:
        hs['guests_kept'] += 1
        bot.home_house['guest'] = guest
        bot.results.log(bot, 'HOME', 'house: %s on the guest list' % guest)
    else:
        _finding(bot, F_GUESTS, '%s put on the list of %s; the list reads: %s' % (guest, mine.get('name'), guests_of(look)[:6]))


async def _items(bot, io, mine):
    """one or two items of the bag put down on the bot's own tile inside, seen there by the helper, taken back into the bag"""
    hs = home_of(bot.results)['houses']
    report = await bot.keep_report()
    me = (mine or {}).get('pos')
    if not report or not isinstance(me, dict):
        return
    rows = [r for r in report.get('rows') or [] if r.get('k') in ('sell', 'junk') and isinstance(r.get('i'), int) and r.get('cid')][:ITEMS_IN_HOUSE]
    if not rows:
        return
    await bot.open_bag(report)
    for row in sorted(rows, key=lambda r: -r['i']):
        bot.conn.send(TC.move_packet((0xFFFF, 0x40, row['i']), int(row['cid']), row['i'], (me['x'], me['y'], me['z']), 1))
        await io.sleep(1.0)
        look = await house_look(bot, 'mine')
        there = [i for i in (look or {}).get('items') or [] if i.get('id') == row['id']]
        if not there:
            _finding(bot, F_ITEM_PLACED, 'item %s put down at %s,%s,%s in %s: the helper does not see it' % (
                row['id'], me['x'], me['y'], me['z'], mine.get('name')))
            continue
        hs['items_placed'] += 1
        it = there[0]
        bot.conn.send(TC.move_packet((it['x'], it['y'], it['z']), int(it.get('cid') or row['cid']), int(it.get('sp') or 1), (0xFFFF, 3, 0), 1))
        await io.sleep(1.0)
        after = await bot.keep_report()
        if after is not None and any(r.get('id') == row['id'] for r in after.get('rows') or []):
            hs['items_back'] += 1
        elif after is not None:
            look = await house_look(bot, 'mine')
            if not any(i.get('id') == row['id'] for i in (look or {}).get('items') or []):
                _finding(bot, F_ITEM_LOST, 'item %s taken from the floor of %s: neither in the bag nor in the house' % (row['id'], mine.get('name')))


async def _bed(bot, io, mine):
    """the bed of the house: the use logs the character out (the engine's sleep); the connection closing within BED_LOGOUT is the proof"""
    hs = home_of(bot.results)['houses']
    beds = [b for b in mine.get('beds') or [] if isinstance(b, dict) and all(isinstance(b.get(k), int) for k in ('x', 'y', 'z', 'cid'))]
    if not beds:
        return False
    b = beds[0]
    await bot.walk_to('pos %d %d %d' % (b['x'], b['y'], b['z']), bot.clock_ref())
    hs['beds'] += 1
    n0 = bot.recent_n
    bot.bed_at = io.now()
    bot.conn.send(TC.use_packet((b['x'], b['y'], b['z']), b['cid'], int(b.get('sp') or 1)))
    for _ in range(int(BED_LOGOUT * 2)):
        await io.sleep(0.5)
        if not bot.alive:
            hs['bed_logouts'] += 1
            bot.home_house['stay'] = 0.0   # the night is the end of the stay: the next errand leaves the house
            bot.results.log(bot, 'HOME', 'house: slept in the bed of %s (logged out)' % mine.get('name'))
            return True
    said = _new_texts(bot, n0)
    if not any(w in ' '.join(said) for w in ('premium', 'occupied', 'cannot use', 'not possible')):
        _finding(bot, F_BED, 'the bed at %s,%s,%s of %s was used and the character stayed in; the server said: %s' % (
            b['x'], b['y'], b['z'], mine.get('name'), ' | '.join(said)[:120] or 'nothing'))
    bot.bed_at = None
    return False


async def _leave(bot, io, clock, mine, why):
    """!leavehouse inside; the helper's `house leave` only when that did not work (counted, a finding); then the former owner tries the door
    and the inside tile again: a house that lets it in is a finding"""
    home = home_of(bot.results)
    hs = home['houses']
    hh = bot.home_house or {}
    if hh.get('guest'):
        look = await house_look(bot, 'mine')
        if look and hh['guest'].lower() not in [g.lower() for g in guests_of(look)]:
            _finding(bot, F_GUESTS, '%s was on the list of %s and is gone from it at the leave' % (hh['guest'], mine.get('name')))
    n0 = bot.recent_n
    bot.say('!leavehouse')
    await io.sleep(2.0)
    look = await house_look(bot, 'mine')
    if look is None or look.get('none'):
        hs['left'] += 1
    else:
        _finding(bot, F_LEAVE, '!leavehouse in %s: still the owner; the server said: %s' % (mine.get('name'), ' | '.join(_new_texts(bot, n0))[:140]))
        r = await bot.helper_says('house leave', 'house', 6.0)
        note_fallback(home, 'house: the helper gave %s back' % mine.get('name'))
        if isinstance(r, dict) and r.get('left'):
            hs['left'] += 1
    home['owners'].pop(bot.name, None)
    hs['stays'].append({'bot': bot.name, 'house': mine.get('name'), 's': io.now() - (hh.get('since') or io.now()), 'why': why})
    bot.home_house = None
    # the former owner as a stranger: the door and the inside tile
    look = await house_look(bot, 'look %d' % mine['id'])
    if look and isinstance(look.get('entry'), dict):
        entered = await _go_inside(bot, io, clock, look)
        if entered and entered.get('inside'):
            _finding(bot, F_DOOR_STRANGER, '%s: its former owner walked in after the leave' % mine.get('name'))
        elif entered is not None:
            hs['strangers_kept_out'] += 1
    bot.results.log(bot, 'HOME', 'house: left %s (%s)' % (mine.get('name'), why))
    return True


async def house_errand(bot, io, clock, online, busy):
    """the house of a bot: bought at the broker when it has none, then in through its door, the guest list, an item or two, the rent, the
    bed now and then, and the leave when its stay is over or the run ends"""
    home = home_of(bot.results)
    mine = await house_look(bot, 'mine')
    if mine is None:
        return False
    if mine.get('none'):
        if getattr(bot, 'home_house', None):   # it lost its house (the rent, a staff hand): the stay ends
            home['owners'].pop(bot.name, None)
            bot.home_house = None
        mine = await _buy(bot, io, clock, home)
        if mine is None:
            return None
    hh = bot.home_house
    if hh is None:   # a house from an earlier session of this run (a bed logout): the stay goes on
        hh = bot.home_house = {'id': mine.get('id'), 'name': mine.get('name'), 'since': io.now(), 'stay': 0.0, 'rent': None, 'guest': None,
                               'bed': False, 'done': {'guest', 'items', 'bed'}}
        home['owners'][bot.name] = mine.get('id')
    _rent_look(bot, mine)
    leave = leave_due(hh, io.now(), clock)
    _view(bot, 'house', ('leaves %s: %s' % (mine.get('name'), leave)) if leave else 'in its house %s' % mine.get('name'),
          ['Walk to the door, open it', 'In: guest list, items, the bed', 'Leave it (!leavehouse)'])
    look = await _go_inside(bot, io, clock, mine)
    if not look or not look.get('inside'):
        _finding(bot, F_DOOR_OWNER, '%s: the owner did not get in (doors %s)' % (mine.get('name'), [
            (d.get('x'), d.get('y'), d.get('open')) for d in mine.get('doors') or [] if isinstance(d, dict)][:3]))
        if leave:
            r = await bot.helper_says('house leave', 'house', 6.0)
            note_fallback(home, 'house: the helper gave %s back (the owner could not get in)' % mine.get('name'))
            if isinstance(r, dict) and r.get('left'):
                home['houses']['left'] += 1
                home['owners'].pop(bot.name, None)
                bot.home_house = None
        return False
    mine = await house_look(bot, 'mine') or mine
    if leave:
        return await _leave(bot, io, clock, mine, leave)
    if 'guest' not in hh['done']:
        hh['done'].add('guest')
        await _guest(bot, io, mine, online, busy)
    if 'items' not in hh['done']:
        hh['done'].add('items')
        await _items(bot, io, mine)
    if 'bed' not in hh['done'] and hh.get('bed'):
        hh['done'].add('bed')
        await _bed(bot, io, mine)
    return True


def leave_due(hh, now, clock):
    """why the bot leaves its house now (its stay is over, the run ends soon) or None"""
    if not hh:
        return None
    left = (clock or {}).get('until', now + 3600.0) - now
    if left < HOUSE_LEAVE_BEFORE:
        return 'the run ends in %d s' % max(0, left)
    if hh.get('stay') is not None and now - (hh.get('since') or now) >= hh['stay']:
        return 'its stay of %d s is over' % hh['stay']
    return None
