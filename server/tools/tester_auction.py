#!/usr/bin/env python3
"""Tester bots that use the Character Bazaar and the market auction deeper (O815, server/README.md "Bots use the Character Bazaar and
auctions (O815)"; tests: tester_auction_test.py).

Before this the bazaar saw a tester only in the closed check closed_bazaar (a listing row written by SQL, the lock read back) and the
market only as O805 left it: one listing at a price from the history, a buy, now and then a buy order. This file holds the pure parts
testers.py uses; the packets, the logins, the walks and the php calls stay in testers.py.

The Character Bazaar (website plugins/chaos/bazaar_lib.php; the game server's lock bazaar.lua)
  * bazaar_rules(), fee(), min_next_bid(): the numbers of data/scripts/chaos/bazaar_config.lua (house fee, minimum bid, bid step, level,
    snipe minutes), read from the file; the stock numbers when it is missing (named in the report). fee / min_next_bid are
    bazaar_core.lua B.fee / B.minNextBid
  * the ring: RING walking bots each get a throwaway "bazaar account" (a tstbot account of its own, made by the run) holding one spare
    character ("Tester Xxx" from Tester Zzz down, level SPARE_LEVEL, the tester storage): never a bot that runs anything else, never a staff
    or player character. The spare logs in once (a first login: the beta's starter coins come to that account while the beta is on, the
    only coins the bids use) and out again. spare_names(), pick_ring()
  * an auction: the seller bot lists its spare (listing_plan: minimum by personality, no buyout, the shortest duration), the lock is
    proved by a login of the listed spare (refused, lock_finding), one bidder tries a bid under the minimum (refused, bid_refusal_finding),
    the bidders bid in turns within a budget by personality (bid_budget, next_bid), the run ends the auction through the test switch of
    closed mode (bazaar_testers.php shorten), a late bid must be refused, the worker's settle runs (twice: the second moves nothing), then
    settle_findings (fee, gold moved once, escrow back to the outbid), account_findings (the character on the winner's account, the seller
    cannot log it in, the buyer can) and public_finding (a tester listing never on the public page)
  * the bots cannot log in to the website: testers.py drives bazaar_lib.php through bazaar_testers.php, a php CLI on the server like the
    worker (closed test mode on, tester accounts and characters only, by name)

The market deeper (beyond O805; the testers' own book, realm 900000001, gold only)
  * undercut(): two bots list the same kind and undercut each other within a floor (the market's gold minimum and the NPC sell price),
    war_rounds()
  * a buy order of one bot filled by another (fill_findings: the seller paid the price less the tax, the order's filled count moved)
  * expiry and return (`!tester auction expire offer | order ID`, helper v52, then the market's own sweep): expiry_finding,
    order_expiry_finding
  * cancel and relist: cancel_finding
  * coin offers: the testers' book refuses Chaos Coins (coin_finding when one is taken)
  * history_finding(): the price history after a tester deal moves by that deal only (a price from outside the testers' book)

  * AuctionHub: the run's ring, spares, auctions, market steps, the findings and the counts of the report; needs(); clean_statements()
    (the full cleanup by exact tester names); report_lines() (the section "Bazaar and auctions (O815)")
  * parse_charlist(): the login server's answer (session, world, the account's characters, or the refusal)

Standard library only.
"""
import os
import re
import struct

import tester_explore as TE

HERE = os.path.dirname(os.path.abspath(__file__))
CHAOS = os.path.join(HERE, '..', 'data', 'scripts', 'chaos')
BAZAAR_FILE = os.path.join(CHAOS, 'bazaar_config.lua')

REALM = 900000001           # the testers' market book (testers_core.lua K.REALM)
NAME_RE = re.compile(r'^Tester [A-Z][a-z][a-z]$')
ACCOUNT_RE = re.compile(r'^tstbot[0-9a-f]{10}$')
LETTERS = 'abcdefghijklmnopqrstuvwxyz'

RING = 3                    # bots with a bazaar account: one seller and two bidders (a bid war needs two)
SPARE_LEVEL = 60            # the spare characters' level (bazaar_config minLevel 50 and up)
MAX_AUCTIONS = 2            # bazaar auctions in one run
AUCTION_GAP = 900.0         # seconds between two auctions of the run
MARKET_GAP = 480.0          # seconds between two deeper market steps of one bot
MARKET_STEPS = ('undercut', 'fill', 'expire', 'cancel', 'coins')
BID_TURNS = 6               # bids of a war at most (all bidders)
LOCK_READ = 4.0             # seconds a probe login reads the game before it counts as in game
OFFLINE_WAIT = 12.0         # seconds a spare may take to leave players_online after its logout
SWEEP_SLACK = 20.0          # seconds over market_config sweepSeconds an expiry may take
WAR_ROUNDS = (2, 4)         # listings of an undercut war (both bots)
UNDERCUT = (0.03, 0.10)     # each new offer is the lowest one less 3 to 10 %
ONE_ONLINE = 'only login with one character'   # the engine's refusal when another character of the account is in game (onePlayerOnlinePerAccount)

STOCK_BAZAAR = {'enabled': True, 'fee_pct': 10, 'min_days': 1, 'max_days': 7, 'min_price': 100, 'max_price': 1000000, 'min_step_pct': 5,
                'min_step': 10, 'min_level': 50, 'max_active': 2, 'max_bids_hour': 20, 'snipe_minutes': 5,
                'source': 'the numbers of O815 (bazaar_config.lua not found)'}
KEYS = {'feePct': 'fee_pct', 'minDays': 'min_days', 'maxDays': 'max_days', 'minPrice': 'min_price', 'maxPrice': 'max_price',
        'minStepPct': 'min_step_pct', 'minStep': 'min_step', 'minLevel': 'min_level', 'maxActivePerAccount': 'max_active',
        'maxBidsPerAccountHour': 'max_bids_hour', 'snipeMinutes': 'snipe_minutes'}


# ------------------------------------------------------------------------------------------------ the bazaar's numbers
def bazaar_rules(path=BAZAAR_FILE):
    """bazaar_config.lua's plain numbers (the website reads the same lines, bazaar_lib.php chaos_bazaar_config); the fee is held to the
    owner's range 5..10 as the website does"""
    try:
        with open(path, encoding='utf-8') as f:
            text = re.sub(r'--[^\n]*', '', f.read())
    except OSError:
        return dict(STOCK_BAZAAR)
    out = dict(STOCK_BAZAAR)
    for key, name in KEYS.items():
        m = re.search(r'\b%s\s*=\s*(-?\d+)\b' % key, text)
        if m:
            out[name] = int(m.group(1))
    m = re.search(r'\benabled\s*=\s*(true|false)\b', text)
    if m:
        out['enabled'] = m.group(1) == 'true'
    out['fee_pct'] = max(5, min(10, out['fee_pct']))
    out['source'] = 'data/scripts/chaos/bazaar_config.lua'
    return out


def fee(price, rules):
    """bazaar_core.lua B.fee: floor of feePct of the price, at least 1 coin on a sale above 0"""
    price = max(0, int(price or 0))
    return 0 if price == 0 else max(1, price * int(rules['fee_pct']) // 100)


def min_next_bid(current, min_price, rules):
    """bazaar_core.lua B.minNextBid"""
    current = max(0, int(current or 0))
    if current <= 0:
        return max(int(rules['min_price']), int(min_price or 0))
    return current + max(int(rules['min_step']), current * int(rules['min_step_pct']) // 100)


# ------------------------------------------------------------------------------------------------ the ring and the spares
def index_name(i):
    suffix = ''
    for _ in range(3):
        suffix = LETTERS[i % 26] + suffix
        i //= 26
    return 'Tester ' + suffix.capitalize()


def spare_names(taken, n):
    """n free "Tester Xxx" names from Tester Zzz down (setup takes them from Tester Aaa up: the two never meet in a real run)"""
    out, taken = [], set(taken or ())
    for i in range(26 ** 3 - 1, -1, -1):
        name = index_name(i)
        if name not in taken:
            out.append(name)
            if len(out) >= n:
                break
    return out


def pick_ring(candidates, n=RING):
    """the names of the ring: candidates [(name, persona main, free)], free ones only, traders and socials first, then by name"""
    order = {'trader': 0, 'social': 1, 'explorer': 2, 'hunter': 3}
    free = sorted((c for c in candidates if c[2]), key=lambda c: (order.get(c[1], 9), c[0]))
    return [c[0] for c in free[:n]] if len(free) >= n else []


def spare_ok(name, account):
    return bool(NAME_RE.match(name or '')) and bool(ACCOUNT_RE.match(account or ''))


# ------------------------------------------------------------------------------------------------ the bazaar's decisions
def _mix(persona):
    return (persona or {}).get('mix') or {'trader': 0.25, 'social': 0.25, 'hunter': 0.25, 'explorer': 0.25}


def listing_plan(persona, rng, rules):
    """{min, buyout, days}: a trader asks more; the shortest duration (the run ends it early anyway), no buyout (a bid war needs time)"""
    trader = float(_mix(persona).get('trader', 0.25))
    lo = int(rules['min_price'])
    ask = lo * (1.0 + 0.5 * trader + 0.3 * rng.random())
    ask = max(lo, min(int(rules['max_price']), int(round(ask / 10.0)) * 10))
    return {'min': ask, 'buyout': 0, 'days': int(rules['min_days'])}


def bid_budget(persona, coins, rng):
    """the coins a bidder may put on this auction: a share of its bazaar account's coins (a trader and a hunter reach further)"""
    m = _mix(persona)
    share = 0.25 + 0.35 * float(m.get('trader', 0.25)) + 0.2 * float(m.get('hunter', 0.25)) + 0.1 * rng.random()
    return max(0, int(int(coins or 0) * min(0.9, share)))


def next_bid(current, min_price, rules, budget, rng, persona=None):
    """the bidder's next bid: the lowest allowed, now and then a little more (a hunter jumps); None when it is over the budget"""
    low = min_next_bid(current, min_price, rules)
    if low > int(budget or 0):
        return None
    jump = float(_mix(persona).get('hunter', 0.25)) * 0.2 * rng.random()
    amount = int(low * (1.0 + jump))
    return max(low, min(amount, int(budget), int(rules['max_price'])))


def low_bid(current, min_price, rules):
    """a bid one coin under the lowest allowed (the bidder's mistake the server must refuse)"""
    return max(1, min_next_bid(current, min_price, rules) - 1)


# ------------------------------------------------------------------------------------------------ findings of the bazaar
def lock_finding(probe):
    """a login of the listed spare (probe {'result': 'in' | 'refused' | 'error', 'text'}): in game is the lock not held"""
    if not isinstance(probe, dict) or probe.get('result') != 'in':
        return None
    return 'the listed character entered the game (%s)' % (probe.get('text') or 'no refusal in %d s' % LOCK_READ)


def bid_refusal_finding(answer, amount, why):
    """a bid the server must refuse (under the minimum, after the end): taken is the finding"""
    if isinstance(answer, dict) and answer.get('ok'):
        return 'a bid of %d coins taken %s: %s' % (int(amount), why, str(answer.get('text') or '')[:60])
    return None


def settle_findings(start, after, listing, rules, seller, winner, bidders, escrow_left=0):
    """[(kind, detail)] of a settled auction. start: coins of every account before the first bid; after: the coins after the settle;
    listing: the state row (status, current_bid, fee, bids). seller / winner: account names (winner None: no bid)"""
    out = []
    if not isinstance(listing, dict) or not isinstance(start, dict) or not isinstance(after, dict):
        return out
    price, status = int(listing.get('current_bid') or 0), listing.get('status')

    def moved(acc):
        return int(after.get(acc, 0)) - int(start.get(acc, 0))
    if winner is None:
        if status != 'expired':
            out.append(('an auction without a bid not expired', 'status %s' % status))
        for acc in [seller] + list(bidders):
            if moved(acc) != 0:
                out.append(('gold or fee wrong', '%s: %+d coins on an auction without a sale' % (acc, moved(acc))))
        return out
    if status != 'sold':
        out.append(('an auction with a bid not sold', 'status %s (%s)' % (status, listing.get('reason') or '')))
        return out
    want = fee(price, rules)
    if int(listing.get('fee') or 0) != want:
        out.append(('gold or fee wrong', 'fee %s on %d coins, bazaar_config says %d (%d %%)' % (listing.get('fee'), price, want, rules['fee_pct'])))
    if moved(seller) != price - want:
        out.append(('gold or fee wrong', 'the seller got %+d coins for a sale of %d (fee %d: %d expected)' % (moved(seller), price, want, price - want)))
    if moved(winner) != -price:
        out.append(('gold or fee wrong', 'the winner paid %d coins for a winning bid of %d' % (-moved(winner), price)))
    for acc in bidders:
        if acc != winner and moved(acc) != 0:
            out.append(('gold or fee wrong', 'an outbid bidder %+d coins after the end (the escrow must come back)' % moved(acc)))
    if int(escrow_left or 0) != 0:
        out.append(('gold or fee wrong', '%d coins of escrow left after the settle' % int(escrow_left)))
    return out


def double_settle_finding(second, after1, after2):
    """the worker's settle once more: it must report nothing settled and move no coin"""
    moved = {k: int(after2.get(k, 0)) - int(after1.get(k, 0)) for k in set(after1) | set(after2) if int(after2.get(k, 0)) != int(after1.get(k, 0))}
    if (isinstance(second, dict) and second.get('ok')) or moved:
        return 'the second settle %s; coins moved: %s' % ('settled again' if isinstance(second, dict) and second.get('ok') else 'settled nothing',
                                                           ', '.join('%s %+d' % (k, moved[k]) for k in sorted(moved)) or 'none')
    return None


def account_findings(owner, winner, seller_probe, buyer_probe):
    """[(kind, detail)] after a sale: owner = the account the spare is on now; the probes: the seller's and the buyer's login of it"""
    out = []
    if owner != winner:
        out.append(('character on the wrong account', 'on %s, the winner is %s' % (owner, winner)))
    sp = seller_probe or {}
    if sp.get('result') == 'in' or (sp.get('names') is not None and sp.get('listed')):
        out.append(('character on the wrong account', 'the seller still logs it in (%s)' % (sp.get('text') or 'in game')))
    bp = buyer_probe or {}
    if bp.get('result') == 'refused' and ONE_ONLINE not in str(bp.get('text') or '').lower():
        out.append(('the buyer cannot log the character in', str(bp.get('text') or '')[:80]))
    elif bp.get('names') is not None and not bp.get('listed'):
        out.append(('character on the wrong account', 'not in the winner\'s character list'))
    return out


def public_finding(state):
    """the state of a tester listing (bazaar_testers.php state): `public` is True when ChaosBazaar::open() lists it"""
    if isinstance(state, dict) and state.get('public'):
        return 'listing %s of a tester is on the public bazaar page' % (state.get('id') or '?')
    return None


# ------------------------------------------------------------------------------------------------ the market deeper
def floor_price(market, npc_sell, count):
    """the lowest gold a bot asks: the market's gold minimum, and never under what the NPC pays for the stack"""
    return max(int(market.get('price_min') or 100), int(npc_sell or 0) * max(1, int(count or 1)))


def undercut(lowest, floor, rng):
    """the next offer of an undercut war: the lowest one less 3 to 10 %, None when that would be under the floor (the war stops)"""
    price = int(int(lowest) * (1.0 - (UNDERCUT[0] + (UNDERCUT[1] - UNDERCUT[0]) * rng.random())))
    return price if price >= int(floor) else None


def war_rounds(rng):
    return WAR_ROUNDS[0] + int(rng.random() * (WAR_ROUNDS[1] - WAR_ROUNDS[0] + 1))


def tax(market, total):
    """market_core.lua C.tax for gold: (tax, net)"""
    t = int(total) * int(market.get('tax_gold') or 0) // 100
    return t, int(total) - t


def fill_findings(market, wallet_before, wallet_after, price, n, order_before, order_after):
    """[(kind, detail)] of a buy order filled by another bot: the seller's bank grew by the price less the tax, the order's filled count
    moved by n (a side not read is not judged)"""
    out = []
    total = int(price) * int(n)
    _, net = tax(market, total)
    if wallet_before is not None and wallet_after is not None and int(wallet_after) - int(wallet_before) != net:
        out.append(('a filled order not paying', 'the seller\'s bank %+d after a fill of %d x %d (%d less the tax expected)' % (
            int(wallet_after) - int(wallet_before), n, price, net)))
    if isinstance(order_before, dict) and isinstance(order_after, dict):
        got = int(order_after.get('filled') or 0) - int(order_before.get('filled') or 0)
        if got != int(n):
            out.append(('a filled order not paying', 'the order\'s filled count moved %d after a fill of %d' % (got, n)))
    return out


def expiry_finding(row, owed):
    """an offer after its expiry and the sweep: closed as expired and nothing owed (the item delivered back); None when fine"""
    if not isinstance(row, dict):
        return 'expiry not returning the item', 'the offer is not in My Offers after the sweep'
    if row.get('state') != 'expired':
        return 'expiry not returning the item', 'state %s after the sweep' % row.get('state')
    if int(owed or 0) > 0:
        return 'expiry not returning the item', '%d deliveries still owed after the sweep' % int(owed)
    return None


def order_expiry_finding(row, bank_before, bank_after, escrow):
    """a buy order after its expiry: closed as expired and its escrow back in the bank (the listing fee is not refunded)"""
    if not isinstance(row, dict) or row.get('state') != 'expired':
        return 'an expired order not refunding', 'state %s after the sweep' % ((row or {}).get('state') if isinstance(row, dict) else 'missing')
    if bank_before is not None and bank_after is not None and int(bank_after) - int(bank_before) != int(escrow or 0):
        return 'an expired order not refunding', 'the bank %+d, the escrow was %d' % (int(bank_after) - int(bank_before), int(escrow or 0))
    return None


def cancel_finding(row, owed):
    """an offer after its cancel: closed as cancelled, nothing owed (the item back in the stash or the inbox)"""
    if not isinstance(row, dict) or row.get('state') != 'cancelled':
        return 'state %s after a cancel' % ((row or {}).get('state') if isinstance(row, dict) else 'missing')
    if int(owed or 0) > 0:
        return '%d deliveries still owed after the cancel' % int(owed)
    return None


def coin_finding(answer, what):
    """the testers' book is gold only: a coin offer or a coin order taken is the finding"""
    if isinstance(answer, dict) and answer.get('action') == 'done':
        return '%s in Chaos Coins taken (%s)' % (what, ((answer.get('data') or {}).get('text') or '')[:60])
    return None


def history_finding(before, after, price):
    """the price history of a key right after one tester deal at unit `price`: one sale more and the last price that one; anything else
    came from outside the testers' book (or from a deal the run did not make)"""
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    b, a = int(before.get('n7') or 0), int(after.get('n7') or 0)
    last = after.get('last')
    if a > b + 1:
        return '%d sales came into the 7 days with one tester deal' % (a - b)
    if a == b + 1 and last is not None and int(last) != int(price):
        return 'the last price %s is not the tester deal\'s %d' % (last, int(price))
    return None


def find_row(rows, oid):
    for r in rows or []:
        if isinstance(r, dict) and r.get('id') == oid:
            return r
    return None


# ------------------------------------------------------------------------------------------------ the login server
def _string(buf, i):
    n = struct.unpack_from('<H', buf, i)[0]
    return buf[i + 2:i + 2 + n].decode('latin-1'), i + 2 + n


def parse_charlist(msg):
    """the login server's answer (protocol 10.98, decrypted): {'error', 'session', 'world': (host, port), 'names': [character names]}"""
    out = {'error': None, 'session': None, 'world': None, 'names': []}
    i = 0
    try:
        while i < len(msg):
            op = msg[i]
            i += 1
            if op in (0x0A, 0x0B):
                text, i = _string(msg, i)
                out['error'] = text.replace('\n', ' ')
                return out
            if op == 0x0D:
                out['error'] = 'authenticator token'
                return out
            if op == 0x0C:
                i += 1
            elif op == 0x14:
                _, i = _string(msg, i)
            elif op == 0x28:
                out['session'], i = _string(msg, i)
            elif op == 0x64:
                worlds = msg[i]
                i += 1
                for _ in range(worlds):
                    i += 1
                    _, i = _string(msg, i)
                    host, i = _string(msg, i)
                    port = struct.unpack_from('<H', msg, i)[0]
                    i += 3
                    out['world'] = (host, port)
                chars = msg[i]
                i += 1
                for _ in range(chars):
                    i += 1
                    name, i = _string(msg, i)
                    out['names'].append(name)
                break
            else:
                break
    except (IndexError, struct.error):
        out['error'] = out['error'] or 'unreadable answer'
    return out


# ------------------------------------------------------------------------------------------------ needs
def needs(state, persona):
    """{'auction': (score, why)}: the bazaar (a ring member whose auction step is due, or a bot the ring may take) and the deeper market
    (MARKET_GAP after its last step). state: on (closed test mode and the walking run), busy, turn (an auction step waits for this bot),
    ring_open (the ring may take this bot), market_due, in_town"""
    s = dict(state or {})
    if not s.get('on') or s.get('busy'):
        return {}
    trader = float(_mix(persona).get('trader', 0.25))
    if s.get('turn'):
        return {'auction': (88.0, 'the bazaar auction waits for its step: %s' % s['turn'])}
    if s.get('ring_open'):
        return {'auction': (round(10.0 + 40.0 * trader, 2), 'the Character Bazaar: lists a spare character, bids on another (trader share %d %%)'
                            % round(100 * trader))}
    if s.get('market_due'):
        return {'auction': (round(4.0 + 30.0 * trader + (6.0 if s.get('in_town') else 0.0), 2),
                            'the market deeper: %s (trader share %d %%)' % (s['market_due'], round(100 * trader)))}
    return {}


# ------------------------------------------------------------------------------------------------ the run's book
def new_stats(rules, market=None):
    return {'closed': None, 'site': None, 'rules': rules.get('source', '?'), 'fee_pct': rules.get('fee_pct'),
            'bazaar': {'spares': 0, 'first_logins': 0, 'listed': 0, 'lock_checks': 0, 'bids': 0, 'bids_refused': {}, 'low_bids': 0,
                       'late_bids': 0, 'sold': 0, 'expired': 0, 'failed': 0, 'cancelled': 0, 'coins_paid': 0, 'fees': 0, 'settles': 0,
                       'logins': {}, 'held': {}},
            'market': {'wars': 0, 'war_listings': 0, 'war_floor_stops': 0, 'orders': 0, 'fills': 0, 'expired': 0, 'order_expired': 0,
                       'cancels': 0, 'relists': 0, 'coin_tries': 0, 'history_checks': 0, 'held': {}, 'refused': {}},
            'findings': {}}


def count(table, key, n=1):
    table[key] = table.get(key, 0) + n


class AuctionHub:
    """the run's bazaar and deeper market: the ring (bot name -> its bazaar account), the spares, the auction in progress, the market
    steps due per bot, the findings"""

    def __init__(self, rules=None, market=None, stats=None):
        self.rules = rules or bazaar_rules()
        self.market = market or {}
        self.stats = stats if stats is not None else new_stats(self.rules)
        self.ring = {}           # bot name -> {'account', 'password', 'spare', 'coins'}
        self.ring_at = None
        self.ring_failed = None  # why the ring could not be made (the report)
        self.auctions = 0
        self.auction_at = -1e9
        self.busy = None         # the bot that drives an auction now
        self.market_at = {}      # bot name -> monotonic time of its last deeper market step
        self.market_next = {}    # bot name -> index into MARKET_STEPS

    def finding(self, kind, bot, detail, pos=None):
        TE.add_finding(self.stats, kind, pos, detail, bot)

    def auction_due(self, now):
        return self.busy is None and self.auctions < MAX_AUCTIONS and now - self.auction_at >= AUCTION_GAP

    def market_due(self, name, now):
        at = self.market_at.get(name)
        if at is not None and now - at < MARKET_GAP:
            return None
        return MARKET_STEPS[self.market_next.get(name, 0) % len(MARKET_STEPS)]

    def market_done(self, name, now):
        self.market_at[name] = now
        self.market_next[name] = self.market_next.get(name, 0) + 1

    def roles(self, k):
        """(seller, [bidders]) of auction number k: the ring turns"""
        names = sorted(self.ring)
        if not names:
            return None, []
        seller = names[k % len(names)]
        return seller, [n for n in names if n != seller]


# ------------------------------------------------------------------------------------------------ the cleanup
def clean_statements(present, names, accounts):
    """DELETEs of the bazaar rows of the run by exact tester names (the spares' "Tester Xxx" names and their tstbot accounts; any other
    name is dropped): the bids, the log and the listings of those characters, the coins of those accounts. testers.py cleanup then removes
    the characters and the accounts with every other row (cleanup_statements, by id)"""
    present = set(present)
    names = sorted({n for n in names or () if NAME_RE.match(n or '')})
    accounts = sorted({a for a in accounts or () if ACCOUNT_RE.match(a or '')})
    st = []
    if names and 'chaos_bazaar_listings' in present:
        nl = ', '.join("'%s'" % n for n in names)
        lsub = "(SELECT `id` FROM `chaos_bazaar_listings` WHERE `player_name` IN (%s))" % nl
        for t in ('chaos_bazaar_bids', 'chaos_bazaar_log'):
            if t in present:
                st.append("DELETE FROM `%s` WHERE `listing_id` IN %s;" % (t, lsub))
        st.append("DELETE FROM `chaos_bazaar_listings` WHERE `player_name` IN (%s);" % nl)
    if accounts and 'chaos_shop_coins' in present:
        st.append("DELETE FROM `chaos_shop_coins` WHERE `account_id` IN (SELECT `id` FROM `accounts` WHERE `name` IN (%s));"
                  % ', '.join("'%s'" % a for a in accounts))
    return st


# ------------------------------------------------------------------------------------------------ the report
def report_lines(stats):
    """the section "Bazaar and auctions (O815)" (stats: run.json `auction`)"""
    if not stats:
        return []
    b, m = stats.get('bazaar') or {}, stats.get('market') or {}
    out = ['== Bazaar and auctions (O815)']
    if stats.get('closed') is False:
        out.append('  closed test mode was off: no listing, bid or deeper market step (admin app Comandos > Ações rápidas > Testers e bots >'
                   ' Testers > Modo fechado > Ligar)')
    if stats.get('site') is False:
        out.append('  the Character Bazaar was skipped: %s' % (stats.get('site_why') or 'no website folder with bazaar_testers.php'))
    elif stats.get('site'):
        out.append('  the bots drive bazaar_lib.php through bazaar_testers.php (php CLI on the server, as the worker): the tester accounts'
                   ' do not log in to the website')
    if stats.get('ring_why'):
        out.append('  ring: %s' % stats['ring_why'])
    out.append('  Character Bazaar (rules: %s, fee %s %%): spares made %d (first logins %d), listed %d, lock checks %d; bids %d, refused %s;'
               ' sold %d, expired %d, failed %d; coins paid %d, fees %d; settles %d' % (
                   stats.get('rules', '?'), stats.get('fee_pct', '?'), b.get('spares', 0), b.get('first_logins', 0), b.get('listed', 0),
                   b.get('lock_checks', 0), b.get('bids', 0), ', '.join('%s %d' % (k, v) for k, v in sorted((b.get('bids_refused') or {}).items()))
                   or 'none', b.get('sold', 0), b.get('expired', 0), b.get('failed', 0), b.get('coins_paid', 0), b.get('fees', 0),
                   b.get('settles', 0)))
    lg = b.get('logins') or {}
    if lg:
        out.append('  logins of the spares: ' + ', '.join('%s %d' % (k, lg[k]) for k in sorted(lg)))
    if b.get('held'):
        out.append('  held back: ' + ', '.join('%s %d' % (k, v) for k, v in sorted(b['held'].items(), key=lambda kv: (-kv[1], kv[0]))))
    out.append('  market deeper (testers\' book, realm %d): undercut wars %d (%d listings, %d stopped at the floor), buy orders %d filled by'
               ' another bot %d, offers expired %d, orders expired %d, cancels %d and relists %d, coin tries %d, history checks %d' % (
                   REALM, m.get('wars', 0), m.get('war_listings', 0), m.get('war_floor_stops', 0), m.get('orders', 0), m.get('fills', 0),
                   m.get('expired', 0), m.get('order_expired', 0), m.get('cancels', 0), m.get('relists', 0), m.get('coin_tries', 0),
                   m.get('history_checks', 0)))
    for key, label in (('held', 'held back'), ('refused', 'refusals of the server')):
        t = m.get(key) or {}
        if t:
            out.append('  %s: %s' % (label, ', '.join('%s %d' % (k, t[k]) for k in sorted(t, key=lambda k: (-t[k], k))[:8])))
    fs = stats.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
