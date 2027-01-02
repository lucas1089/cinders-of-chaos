#!/usr/bin/env python3
"""Whole-world walk of the campaign map (O985, server/README.md "Whole-world walk of the campaign map (O985)"; tests: tester_worldwalk_test.py).

Owner 2026-12-11: the beta plays the campaign world (O968 / O972); install it and pass the bot test over the whole world. This file holds the
plan and the rules; testers.py --worldwalk runs it on bots in game (helper v68 `!tester campaign`, the walk of tester_explore.walk_watch).

  * load_world(server_dir): the installed world (data/world/chaos_world.json when config.lua mapName is its world, the manifest and the
    campaign json beside it), or None on the base map
  * world_marks(world): (temples, hunts) of the world for testers.py setup, in the shapes chaos_poi.lua gives on the base map
  * plan(world): the targets in walk order, by region: a city (its temple, every NPC of the world's files in it, our own NPCs of its plaza,
    every portal of its portal room with the landing checked), an act (the start of every zone, the boss room, every cave link: the hole,
    the cave floor below, the ladder back up; the act gate: sealed, then open), a link area between two continents (the Great Staircase,
    the Descent, the Pass: the floors from the gate of the act before to the first zone after)
  * assign(regions, bots): the regions shared out among the bots, the heaviest first onto the bot with the least to walk
  * walk_region(io, bot, region, state): one bot walks its region on foot; the only teleports are the TEST ONLY step to the region's start
    and, after a target it could not reach, the step to that target, so the walk after it is still tested (each counted;
    never into a boss room: O988 goes back to the zone's start instead)
  * verdict(state, server_errors): PASS / FAIL / INCOMPLETE by the rules below; report_lines(state, ...) the report section

Rules (a target's result):
  ok     reached on foot (the hole and the ladder took the bot to the next floor, the portal put it within LAND of its destination, the NPC
         answered hi, the sealed gate sent it back and the open gate let it through)
  fail   not reached after RETRIES walks (a stuck spot or the way gave out; NO_WAY: the map has no way there, a world fault), a floor change that left the bot on its floor, a portal that
         did not move it or put it elsewhere, an NPC that stood there and did not answer, a sealed gate that let it through, an open gate
         that sent it back, the bot standing on no ground
  skip   not a fault of the map: the bot died or left the game twice in the target, the NPC of a system that is off (the Guia das Sendas),
         the run ended first (also counted as not reached)
Verdict: FAIL when a target failed or the server console has a Lua error; INCOMPLETE when no target failed but some were not reached;
PASS when every planned target is ok or a named skip and the console is clean.

Routes (O988): the live run 48904183289 failed 104 of 143 targets with "no path" in seconds: the plain legs of `path toward` run
on the straight line to the goal and stop at the first wall, river or zone edge. With ROUTES['router'] set (testers.py loads
tester_worldroute.Router from the installed map, numpy) every walk first plans its way on the map (A* over the walkable tiles and
the floor changes) and walks it through waypoints at most LEG tiles apart (O991: each leg one the engine's own search finds,
tester_worldroute.legs); a goal the map itself has no way to is said so ("no way on the
map"), a world fault, not the bot's. The plain legs stay the fallback. An NPC is walked to beside it (the nearest NPC answers a
greeting: chaos_npc_focus.lua), a boss room only to its edge (NEAR_BOSS) and never by the TEST ONLY step (the act boss killed a
bot of that run), and after it the bot goes back to the zone's start.

Rounds (O988): the regions of every bot through, the run goes on until its minutes are over: each bot walks the whole world
again (round 2, 3, ...: the regions of all bots, from its own index on), every target on foot; a target ok in round 1 that fails
later and one that failed and is reached later are counted apart (`again`), the round 1 rows stay the verdict's.

Standard library only (the router's map reading needs numpy; without it the plain legs).
"""
import asyncio
from contextlib import contextmanager
from fractions import Fraction
import json
import math
import os
import re
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # run as a script with -I (tester_worldwalk.py --hold)
import tester_checks as TX  # noqa: E402
import tester_core as TC  # noqa: E402
import tester_explore as TE  # noqa: E402
import tester_journey as TJ  # noqa: E402
import tester_worldroute as TWR  # noqa: E402

# ------------------------------------------------------------------------------------------------ numbers
BOTS = 4               # the bots of a world walk unless --count N is given
RETRIES = 2            # walks of one target before it fails (a creature in the way, a leg the engine gave up)
WALKS = 4              # walk_watch calls in one walk while each gets nearer (each is LEG_ROUNDS legs, WALK_BUDGET seconds)
NEAR = 1               # tiles from a plain target that count as there
NEAR_NPC = 1           # tiles from an NPC's spot: beside it, so it is the nearest NPC and answers (chaos_npc_focus.lua)
TALK_NPC = 3           # ... or, when no way leads beside it (a counter), within the NPC library's talk radius
NEAR_BOSS = 9          # tiles from a boss spot: the edge of its room is reached, the fight is not this test's (O988: no closer)
WP_NEAR = 1            # tiles from a waypoint of a route that count as there
REPLANS = 2            # routes planned in one walk (the second from where the first ended)
LAND = 2               # tiles from a portal's destination that count as its landing
# O1240: the portals of the systems on the first city's square (campaign_square.py PORTALS, O1216) and what proves each one answers:
# 'moved' it led the bot away, 'text' it said why not (a tester of no guild), an opcode name its window came. The others stand only while
# their event runs, so the walk proves the way to their bay and takes whatever stands there
COURT = {'hideout': ('moved',), 'memorial': ('moved',), 'guildhall': ('moved', 'text'), 'descent': ('descent',), 'raid': ('raid',)}
COURT_FIGHT = re.compile(r'right after a fight|logo após uma luta', re.I)   # hideout.lua: a character that fought a moment ago waits
COURT_WAITS, COURT_WAIT = 5, 20     # that many times, seconds each: the fight of the way (config.lua pzLocked, 60 s) is over after it
COURT_OPS = ('descent', 'raid')   # testers.py on_extended counts the messages of these on bot.ext_seen
HALL_LAND = 20         # the hall of the roulettes is 39 x 18 tiles: how far from its way back the portal may land
FINISH = 18             # tiles from the goal on its floor where the last tiles go by `path pos` (the helper's TOWARD.near is 16)
SETTLE = 2.5           # seconds after a step onto a hole, a portal or a gate
ANSWER = 8.0           # seconds to wait for the helper
DEATHS = 2             # deaths or logouts in one target before it is a skip
MAX_TARGETS = 4000     # a world with more targets is cut (said in the plan)
RECHECKS = 2           # O1240: guarded walks to a skipped target before its answer (fail or skip) stands
RECHECK_ROUND = 1000   # the round number of those walks in state['again']
AGAIN_KEEP = 400       # rows of the later rounds kept for the report
NO_WAY = 'no way on the map'   # the router found no way: the map's fault, not the bot's
SHORT_ROUND = 120.0    # seconds: a later round faster than this rests REST seconds after it (every target failing at once)
REST = 30.0
OPTIONAL_NPC = {}      # NPC kind -> why its system ships off: its NPC is a named skip, not a finding (the Wandering Paths until 2026-12-25)
ROUTES = {'router': None}   # the map router of the run (tester_worldroute.Router), set by testers.py; None: the plain legs
FLEES = 3              # O995: flees in one target the walk comes back from (rest, then the TEST ONLY step back); one more: a skip
FLEE_WAIT = 10.0       # seconds in the temple after a flee at least, then until REST_MANA / REST_HEALTH or FLEE_REST_MAX
FLEE_REST_MAX = 40.0
REST_MANA = 60         # percent of the mana a shield bot rests to after a flee (the flee was at TC.FLEE_MANA)
REST_HEALTH = 80       # percent of the health
STEP_TRIES = 2         # O995: steps onto a hole or a portal while the bot stays on its tile (a step the engine dropped)
AROUND = 3             # O999: other tiles beside a goal tried when the last tiles to it fail
FLED_FAR = 20          # O999: tiles (or another floor) from where the bot stood that a flee between targets took it: walked back from
PACK_WAIT = 90.0       # O1011: seconds a route walk that gave out among monsters (a creature beside the bot) waits for the fight
PACK_PROBE = 30.0      # O1015: after this long look for a way forward even with monsters still beside the bot
PACK_POLL = 3.0        # ... looking at the tiles beside it every this many seconds
PACK_WAITS = 3         # ... waits in one walk that end with monsters still beside the bot; each wait is followed by a plan that
PACK_MAX = 30          # is not counted in REPLANS, at most PACK_MAX of them (a long route crosses hunt after hunt)
LEG_FIXES = 30         # O1261: legs of one walk mended after "no path": planned again from the bot's own tile, or waited for
LEG_WAITS = 3          # ... waits at one spot for a tile that is taken only for now (the route on the map is open)
LEG_WAIT = 3.0         # ... seconds of the first such wait (6 and 9 the next ones)
LEGS_KEPT = 60         # ... legs done and "no path" legs a report row keeps
GUARD_CLEARS = 120     # O1240: monster packs taken off the way in one guarded walk (`campaign clear`), at most
PACK_HOW = ('no path', 'stuck', 'far', 'another floor')   # the ends of a leg a pack beside the bot explains
GRIND_MAX = 1800.0     # O1046: seconds a bot hunts on in the last hunt for a zone's band floor before the step fails
# The gate's budget grows with the levels it must gain (41 -> 55 before the Fortaleza did not fit in 1800 s), at most GRIND_CAP.
GRIND_PER_LEVEL = 240.0
GRIND_CAP = 7200.0
# A boss is fought from the middle of its zone's band on (Grael 67 of 55-80, Caelith 397 of 395-400). Tester only: the campaign
# floors are the zones' bands. The gate hunts the boss zone's own spawns, BOSS_CLEAR tiles and more from the boss.
BOSS_SHARE = 0.5
BOSS_CLEAR = 16            # the boss arena of a one-floor boss zone is up to 30 x 30 with guards inside
BOSS_SUPPLIES = (50, 150)   # health and mana potions under which the bot walks to the act's apothecary before a boss
GRIND_BLOCKS = 6       # O1046: blocked patrol legs of one level wait before it gives up
# O1049: health and mana potions under which the level gate walks back to
# the act's apothecary. Live run 49915813254: the gate took the Mystic from
# 39 to 50 before the Fortaleza, spent every mana potion and died at 50.
GRIND_RESTOCK = (35, 100)   # health over GRIND_HEALTH_FLOOR: room for the walk back to town
# Live run 50828157533: the bag read sits between the gate's legs, and one leg among a pack (the waits of PACK_WAIT, the retries)
# ran for minutes. The level 43 Mystic held 118 mana potions at the read, drank one every 1-2 s in the fight, ran out in the leg at
# 16:05:49, let its shield lapse, walked back into the pack and died 84 s later. A leg of the gate now breaks off when the potions
# the bot holds (the read less the potions drunk since) fall under GRIND_POTION_FLOOR: enough for the walk to the apothecary.
# Matrix 51116573334: bots broke off at 39 and died on the walk home (one potion every 1.1 s in a fight: 40 last 44 s). 60 last a minute.
GRIND_POTION_FLOOR = 60
# Live run 50846565845: the level 42 Mystic ran out of mana potions, drank 104 health potions in 4 min and died 2 s after the last; the
# leg watched the mana potions only. Under GRIND_HEALTH_FLOOR health potions it breaks off as well; the read under GRIND_RESTOCK[0] sends it to town.
GRIND_HEALTH_FLOOR = 25
# Matrix 51116573334: eight bots ended with 29-39 mana potions and 22 to 9,858 gold, seven of them with 2,060 or more: one trip that left
# them under GRIND_RESTOCK barred every later one (`dry`), and under the floor the step ended. Now (restock_move) a dry bot goes back once
# it holds the gold of RESTOCK_POTIONS more, or under a floor RESTOCK_RETRY s after its last trip (the Loot Buyer takes what it hunted).
# A trip that left it that gold bought nothing (the NPC's window did not open): it goes again at once, RESTOCK_TRIES trips in a row at
# most (restock_failed). The step ends only under POTION_RESERVE (health, a shield bot's mana), when the trips could not fill it.
RESTOCK_POTIONS = 20
RESTOCK_RETRY = 300.0
RESTOCK_TRIES = 3
POTION_RESERVE = (12, 15)
# Mana potions a shield bot drinks per tile of a straight line (Euclid) to the act's shop: the worst walk measured. Run 51884270865
# drank 374 from Minas Rachadas to Veyra, 707 tiles (0.53), and 175 from Campos de Varn, 569 tiles (0.31); run 51870899490 left with
# 253 and arrived with 8. (Over the longer axis alone the same walks read 0.68, 0.34 and 0.45.)
MANA_PER_TILE = 0.53
# O1266: the local run of 2026-12-28: a level 56 Mystic in its first gear left the Vilas for Brenmoor with 558 and was dry after some 380 tiles
# (1.4); its other walks read 0.32, 0.47 and 0.56. A hunt leaves early enough for this rate wherever such a trip still pays (trip_level);
# whether a bot may set out at all stays with MANA_PER_TILE
MANA_PER_TILE_WORST = 1.4
# The rates are per tile of a straight line on the roads to Brenmoor, 1.1 to 1.3 tiles of road each. The road to another town bends more
# (map of 2026-12-28, Ostenvale: 499 of road for 182 in line from the Vilas, 265 for 188 from the Fortaleza, 691 for 404 from the Minas)
OTHER_TOWN_WAY = 2.0
# Mana potions a shield bot must hold over that cost to leave for the shop (doubling a cost under it, beside the town). The rate is already
# the worst walk measured, so this covers the read and the last pull only: a fight drinks one every 1.1 s (matrix 51116573334). A larger one
# would refuse the refill from Campos de Varn that worked (312 held, 302 estimated).
TRIP_MARGIN = 10
# A hunt leaves for the shop this many doses before that point: the leg in progress and the walk to the next spawn (60 tiles are 32 doses).
TRIP_LEAD = 60
TRIP_MAX = 3              # such trips in one hunt of a target, each after a new credited kill (a level in the gate): no walking to and fro
MANA_TRIP_ACT = 1         # the story act (index) those walks were measured in; the others keep the plain thresholds
# O1266: the walk to any target of that act watches the potions a class lives on (road_low): (usual, worst) doses per tile in line. The proof of
# 2026-12-29: the Mystic went back to Grael with 498 mana potions for 1,165 tiles, drank about 0.6 a tile and was dry half way with 124,507 gold
# earned on the road (0.7: a margin for a fight on the way back; with 0.53 it came to the shop with 13 in the test); the Warrior drank 49 health
# potions on 437 tiles of road (0.11), then 242 within ten minutes in the pass of Varn (0.65 over the whole way)
ROAD_RATES = {'health': (0.15, 0.65), 'mana': (0.7, MANA_PER_TILE_WORST)}
ROAD_GAIN = 50            # potions more than now, back at the same spot, that a trip from the road must bring
ROAD_NEARER = 30          # tiles nearer to the target than at the last such trip: no walking to and fro
ROAD_HEALTH_MAX = 600     # health potions a melee class buys at most for a long way (road_goal)
BOSS_FLOOR = (25, 40)     # health and a shield bot's mana potions without which no bot leaves for a boss (it cannot shop in the fight)
RECOVER_SECS = 30         # seconds a bot restores its pools, and ends the fight it is in, before the next pack
RECOVER_RETREATS = 3      # steps back in that wait at which it goes on all the same
# Run 50965396987: 15 bots of one act hunted one zone's 30 kills (campaign_config.lua) with no party; the kill goes to the last hit and
# the most damage, so 41 of them gave up at 8-29 kills when the fixed 600 s ran out, and 20 ended their level gate 2-9 levels short.
# The bots of one step now spread over its spawns (crowd_pick), the credit wait goes on while the kills still rise, and the gate's
# budget grows with the bots that share its hunt and with each level it still gains.
CREDIT_WAIT = 600.0    # seconds of a kill step's hunt before the first kill must come
CREDIT_IDLE = 600.0    # ... and after the last kill seen: the wait ends only when no kill came in this long
CREDIT_CAP = 5400.0    # seconds a kill step hunts at most
GRIND_CROWD = 0.1      # the gate's budget grows by this share for every other bot hunting the same gate
GRIND_HARD_CAP = 2 * GRIND_CAP   # a gate that still gains levels goes on to here: the matrix's 240 minutes
GRIND_PACE = 1.5       # ... for one more level at this many times the last level's seconds
EMPTY_REST = 180.0     # seconds a spawn where the bot found no monster (only "no target", no experience) is left out
# The bots of the run share one process (testers.py): the bots on each step, {step key: {bot name: True}}, so they spread out
CROWD = {}


def crowd_join(key, name):
    CROWD.setdefault(key, {})[name] = True


def crowd_leave(key, name):
    CROWD.get(key, {}).pop(name, None)


def crowd_of(key, name):
    """(this bot's slot, the bots on the step) of CROWD[key]: slots by name, so each bot gets its own"""
    names = sorted(CROWD.get(key) or {name: True})
    return (names.index(name) if name in names else 0), len(names)


def fresh_of(spots, empty, now):
    """the spawns of `spots` not found empty in the last EMPTY_REST seconds"""
    return [q for q in spots if now - (empty or {}).get(q, -EMPTY_REST) >= EMPTY_REST]


def share_of(full, slot, crowd):
    """the bot's own run of the step's spawns: `full` in (x, y) order cut into `crowd` runs that follow on, the slot-th of them (with
    more bots than spawns, the spawn its slot falls on). A bot works its own part of the zone, not the slot-th nearest spawn from
    wherever it stands (the review of #832: slot 14 crossed the zone end to end on every leg)"""
    full = sorted(full)
    n, crowd = len(full), max(1, crowd)
    if crowd <= 1 or not n:
        return full
    lo, hi = slot % crowd * n // crowd, (slot % crowd + 1) * n // crowd
    return full[lo:max(hi, lo + 1)]


def crowd_pick(spots, here, slot, crowd, empty=None, now=0.0, full=None):
    """the spawn of `spots` (the ones not walked yet this round) a bot walks to next: the nearest fresh one (fresh_of) of its own share
    (share_of over `full`, all the step's spawns), else the nearest fresh one of the others, else (every one found empty) the one found
    empty longest ago: the bot roams rather than standing"""
    empty = empty or {}
    fresh = fresh_of(spots, empty, now)
    if not fresh:
        return min(spots, key=lambda q: (empty.get(q, 0.0), q))
    own = set(share_of(full or spots, slot, crowd))
    mine = [q for q in fresh if q in own] or fresh
    return min(mine, key=lambda q: (cheb(here, q), q))


def round_left(left, full, empty, now):
    """the spawns of a round still to walk: `left`, or the whole step again (`full`) once `left` holds no fresh spawn (fresh_of) but
    `full` does; the review of #832: a round drained of its good spawns walked every spawn just found empty before it began again"""
    if fresh_of(left, empty, now) or not fresh_of(full, empty, now):
        return left if left else list(full)
    return list(full)


def found_empty(bot, before):
    """the spawn gave no fight: since `before` (the tally of no-target refusals and the time, read when the bot stood at the spawn:
    the walk there is refused on every empty corridor) the rotation was refused for no target, no experience or loot came
    (bot.last_progress) and no hit was taken (bot.hit_at)"""
    tally = getattr(bot, 'tally', None) or {}
    return (tally.get('refused:no target', 0) > before[0]
            and (getattr(bot, 'last_progress', None) or 0.0) <= before[1]
            and (getattr(bot, 'hit_at', None) or 0.0) <= before[1])


def spot_mark(io):
    """found_empty's `before`, read at the spawn"""
    return ((getattr(bot_of(io), 'tally', None) or {}).get('refused:no target', 0), io.now())


def bot_name(io):
    return str(getattr(bot_of(io), 'name', None) or id(io))


def everfull_client_ids(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos',
                                            'potions_config.lua')):
    """the client ids of the Everfull flasks (potions_config.lua clientId): `!tester info` names the potion a bot drinks by its
    client id (tester_helper.lua getClientId), a stock health potion is 266, never one of the server ids of POTION_TIERS"""
    try:
        with open(path, encoding='utf-8') as f:
            return frozenset(int(n) for n in re.findall(r'clientId\s*=\s*(\d+)', f.read()))
    except OSError:
        return frozenset(range(38645, 38657))


EVERFULL_CLIENT_IDS = everfull_client_ids()


def on_flask(bot, line):
    """True while the bot drinks the Everfull flask of `line` ('health' or 'mana'): `info` named its client id"""
    helper = getattr(bot, 'helper', None)
    return (((helper.get('info') or {}).get('potions') if isinstance(helper, dict) else None) or {}).get(line) in EVERFULL_CLIENT_IDS


def story_run(bot):
    args = getattr(bot, 'args', None)
    return getattr(args, 'only', None) == 'story' and bool(getattr(args, 'foot_campaign', False))
# O1050: the Gambler of the act's town, with the story bot's own gold (no grant).
# Live run 49931214440: a level 43 Mystic in its level 8 gear lost 35 % mana to
# one charger hit. The slots that give the most armour go first.
GEAR_SLOT_ORDER = ('Armor', 'Legs', 'Helmet', 'Boots')
GEAR_KEEP = 2000       # gold left in bank and bag after the pieces and the base potion refill
POTION_GOLD = (45, 50)  # Veyra's health and mana potion prices: the base refill to 100 / 100 is kept back from the Gambler
# Veyra's stock potions (apothecary_config.lua C.potions and her XML shop_buyable: level, id, name, price) and the weight of one
# (cap units; shortcut: the stock items.xml weights as remembered, the base tree is not in git: read them if a buy is refused for cap).
# The bot buys the strongest its level may drink, so the shield holds from Grael on. Every class drinks any potion (O175).
POTION_TIERS = {
    'health': ((0, 7618, 'health potion', 45, 270), (50, 7588, 'strong health potion', 100, 290),
               (80, 7591, 'great health potion', 190, 310), (130, 8473, 'ultimate health potion', 310, 310),
               (200, 26031, 'supreme health potion', 500, 350)),
    'mana': ((0, 7620, 'mana potion', 50, 270), (50, 7589, 'strong mana potion', 80, 290),
             (80, 7590, 'great mana potion', 120, 310), (130, 26029, 'ultimate mana potion', 350, 310)),
}
WEAPON_REROLLS = 2     # fresh stocks of the Gambler a trip pays for while the hand holds a far too weak weapon and the stock has none for the class
WEAPON_SLOTS = 2       # free backpack slots a weapon needs: its crate, and the old weapon it takes the place of
STORY_GEAR_GOLD = 30000   # gold an act a bot set at a later act holds for the Gambler's pieces (story_gold)
STORY_STUCK = 900.0    # seconds a story bot may go without progress (a target done, a level, 8 tiles walked) before it is stuck
GEAR_FAR = 300         # tiles in line from the shop past which act I's first Gambler visit waits for the next refill (gear_far)
GEAR_EVERY = 5         # levels between two visits to the Gambler while the level gate hunts
BACK_TRIES = 3         # O1001: TEST ONLY steps back to a spot before the walk goes on without it (a step that did not land: a full ring)
BACK_LANDED = 4        # O1001: tiles from the spot a step back counts as landed (the helper puts the bot on a free tile within 3)
TEMPLE_NEAR = 12       # O1008: tiles round a city temple (its room and plaza) where a flee or a respawn puts the bot
TEMPLE_FAR = 60        # O1008: a target farther than this from the temple the bot stands in is not walked from there (a skip of
                       # three flees left the bot in the Brenmoor temple, its anchor moved there, and the next walk was 1500-3900 tiles)
NOISE = re.compile(r'you gained \d+|you healed|hit points|\bmana\b|protection zone|you are exhausted|you advanced|loot of', re.I)
KINDS = ('temple', 'npc', 'portal', 'court', 'zone', 'boss', 'hole', 'cave', 'ladder', 'gate', 'stairs')


# ------------------------------------------------------------------------------------------------ the installed world
def _json(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def map_name(server_dir):
    try:
        with open(os.path.join(server_dir, 'config.lua'), encoding='latin-1') as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r'^\s*mapName\s*=\s*"([^"]*)"', text, re.M)
    return m.group(1) if m else None


def load_world(server_dir):
    """{'id', 'manifest', 'campaign'} of the generated world config.lua runs (install_world.py's marker names it), else None"""
    if not server_dir:
        return None
    wdir = os.path.join(server_dir, 'data', 'world')
    marker = _json(os.path.join(wdir, 'chaos_world.json'))
    if not marker or not str(marker.get('schema', '')).startswith('chaos-world-install/'):
        return None
    wid = marker.get('world')
    if not isinstance(wid, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', wid) or map_name(server_dir) != wid:
        return None
    man = _json(os.path.join(wdir, wid + '.json'))
    if not man:
        return None
    camp = _json(os.path.join(wdir, wid + '-campaign.json')) or (man.get('campaign') if isinstance(man.get('campaign'), dict) else None)
    return {'id': wid, 'manifest': man, 'campaign': camp, 'spawn': os.path.join(wdir, wid + '-spawn.xml')}


def pos(v):
    """(x, y, z) of [x, y, z] or {x, y, z}, else None"""
    if isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(c, int) and not isinstance(c, bool) for c in v):
        return tuple(v)
    if isinstance(v, dict) and all(isinstance(v.get(k), int) for k in 'xyz'):
        return v['x'], v['y'], v['z']
    return None


def world_marks(world):
    """(temples [(x, y, z)], hunts [(low, high, x, y, z)]) of the world: the city temples (else the manifest towns) and the zone starts with
    their level bands; testers.py setup places the bots by them as it does by data/chaos_poi.lua on the base map"""
    camp = (world or {}).get('campaign') or {}
    man = (world or {}).get('manifest') or {}
    temples = [pos(c.get('temple')) for c in camp.get('cities') or [] if isinstance(c, dict)]
    temples = [t for t in temples if t]
    if not temples:
        temples = [t for t in (pos(x.get('temple')) for x in man.get('towns') or [] if isinstance(x, dict)) if t]
    hunts = []
    for z in camp.get('zones') or []:
        st = pos(z.get('start')) if isinstance(z, dict) else None
        lv = z.get('level') if isinstance(z, dict) else None
        if st and isinstance(lv, list) and len(lv) == 2 and all(isinstance(v, int) for v in lv):
            hunts.append((lv[0], lv[1]) + st)
    return temples, hunts


def facts(world):
    """the key=value lines of tools/ci/live_world.py facts"""
    temples, hunts = world_marks(world)
    camp = world.get('campaign') or {}
    out = ['world=%s' % world['id'], 'map=%s' % world['id']]
    if temples:
        out.append('temple=%d,%d,%d' % temples[0])
    out += ['temples=%d' % len(temples), 'zones=%d' % len(hunts), 'acts=%d' % len(camp.get('acts') or []),
            'gates=%d' % len(camp.get('gates') or []), 'cities=%d' % len(camp.get('cities') or [])]
    return out


# ------------------------------------------------------------------------------------------------ the plan
def target(key, kind, region, at, name=None, **extra):
    t = {'key': key, 'kind': kind, 'k': kind, 'region': region, 'x': at[0], 'y': at[1], 'z': at[2], 'n': name or key}
    t.update(extra)
    return t


def _links_of(man):
    out = []
    for c in man.get('continents') or []:
        for l in (c.get('links') or []) if isinstance(c, dict) else []:
            if isinstance(l, dict):
                out.append(l)
    return out


def court_targets(rid, places, temple):
    """O1240: the portals of the first city's square, then the one to the hall of the roulettes and, from inside it, the one back"""
    out = []
    spots = (places.get('portal.court') or {}).get('spots') or {}
    for name in sorted(spots):
        if pos(spots[name]):
            out.append(target('%s:court:%s' % (rid, name), 'court', rid, pos(spots[name]), 'portal of the square: %s' % name,
                              answers=list(COURT.get(name) or ()), back=list(temple)))
    hall = places.get('portal.roulettes') or {}
    gate, back = pos(hall.get('gate')), pos(hall.get('back'))
    if gate and back:
        out.append(target('%s:portal:roulettes' % rid, 'portal', rid, gate, 'portal to the hall of the roulettes', to=list(back),
                          lands=[list(back)], land=HALL_LAND, back=list(back)))
        out.append(target('%s:portal:roulettes_back' % rid, 'portal', rid, back, 'portal back from the hall of the roulettes',
                          to=[gate[0], gate[1] + 1, gate[2]], back=list(temple), after=True))
    return out


def plan(world):
    """[{'id', 'kind', 'name', 'start': (x, y, z), 'targets': [...]}] in the order a person meets them; every target has key, kind, region,
    x, y, z, n and what its kind needs (to: a portal's destination; from / to: a gate's sides; below: a hole's floor)"""
    camp = (world or {}).get('campaign') or {}
    man = (world or {}).get('manifest') or {}
    regions = []
    gen_npcs = [n for n in man.get('npcs') or [] if isinstance(n, dict) and pos(n.get('at')) and n.get('name')]
    # O988: a portal room portal of a zone has no engine destination: campaign.lua picks the copy on the step (the party's, else the
    # least full), so the landing is the start of any copy of that zone, not only the one the data names
    lands_of = {}
    for z in camp.get('zones') or []:
        if isinstance(z, dict):
            starts = [list(pos(c['start'])) for c in z.get('copies') or [] if isinstance(c, dict) and pos(c.get('start'))]
            for c in z.get('copies') or []:
                if isinstance(c, dict) and c.get('area') and starts:
                    lands_of[c['area']] = starts
    for c in camp.get('cities') or []:
        if not isinstance(c, dict) or not pos(c.get('temple')):
            continue
        rid = 'city:%s' % c['id']
        temple = pos(c['temple'])
        ts = [target('%s:temple' % rid, 'temple', rid, temple, 'Temple of %s' % c.get('name', c['id']))]
        for n in gen_npcs:
            if n.get('city') == c['id']:
                ts.append(target('%s:npc:%s' % (rid, n['name']), 'npc', rid, pos(n['at']), n['name'], role=n.get('role')))
        for n in c.get('npcs') or []:
            if isinstance(n, dict) and pos(n.get('at')):
                name = n.get('npc') or n.get('name')
                ts.append(target('%s:npc:%s' % (rid, name), 'npc', rid, pos(n['at']), name, role=n.get('kind'),
                                 optional=OPTIONAL_NPC.get(n.get('kind'))))
        for p in c.get('tp_portals') or []:
            if isinstance(p, dict) and pos(p.get('at')) and pos(p.get('to')):
                lands = lands_of.get(p.get('target')) if p.get('kind', 'zone') == 'zone' else None
                ts.append(target('%s:portal:%s' % (rid, p.get('target')), 'portal', rid, pos(p['at']), 'portal to %s' % p.get('target'),
                                 to=list(pos(p['to'])), back=list(temple), lands=lands or [list(pos(p['to']))]))
        if not regions:
            ts += court_targets(rid, camp.get('places') or {}, temple)
        npcs = [t for t in ts if t['kind'] == 'npc']
        for t in npcs:   # O995: the other NPCs near it, for the nearest-NPC rule of a greeting (chaos_npc_focus.lua)
            t['others'] = [[o['x'], o['y'], o['n']] for o in npcs if o is not t and o['z'] == t['z']
                           and max(abs(o['x'] - t['x']), abs(o['y'] - t['y'])) <= 2 * TALK_NPC + 1]
        regions.append({'id': rid, 'kind': 'city', 'name': c.get('name', c['id']), 'start': temple, 'targets': ts})
    zones = {z['id']: z for z in camp.get('zones') or [] if isinstance(z, dict) and z.get('id')}
    links = _links_of(man)
    gates = [g for g in camp.get('gates') or [] if isinstance(g, dict) and pos(g.get('at'))]
    stairs = [s for s in camp.get('stairs') or [] if isinstance(s, dict)]
    for act in camp.get('acts') or []:
        if not isinstance(act, dict):
            continue
        rid = 'act:%s' % act['id']
        ts = []
        zs = [zones[z] for z in act.get('zones') or [] if z in zones and pos(zones[z].get('start'))]
        if not zs:
            continue
        seen = set()
        for z in zs:
            ts.append(target('%s:zone:%s' % (rid, z['id']), 'zone', rid, pos(z['start']), z.get('name', z['id'])))
            for l in links:
                if z['id'] not in (l.get('zones') or []) or l.get('id') in seen:
                    continue
                seen.add(l.get('id'))
                holes = [pos(h) for h in l.get('holes') or []]
                ladders = [pos(h) for h in l.get('ladders') or []]
                # hole k down, the cave walked to the ladder of the other end, up there (the generator lays a ladder under each hole)
                for k, h in enumerate(holes):
                    ld = ladders[(k + 1) % len(ladders)] if ladders else None
                    if not h or not ld:
                        continue
                    lk = '%s:%s:%d' % (rid, l.get('id'), k)
                    ts.append(target(lk + ':hole', 'hole', rid, h, 'hole of %s' % l.get('id'), below=h[2] + 1))
                    ts.append(target(lk + ':cave', 'cave', rid, ld, 'cave floor at the ladder of %s' % l.get('id')))
                    ts.append(target(lk + ':ladder', 'ladder', rid, (ld[0], ld[1], ld[2] - 1), 'ladder up of %s' % l.get('id'),
                                     ladder=list(ld)))
            b = z.get('boss') if isinstance(z.get('boss'), dict) else None
            if b and pos(b.get('at')):
                ts.append(target('%s:boss:%s' % (rid, z['id']), 'boss', rid, pos(b['at']), 'boss room of %s' % z.get('name', z['id']),
                                 back=list(pos(z['start']))))
        for g in gates:
            if g.get('from_act') == act['id'] and pos(g.get('from')) and pos(g.get('to')):
                ts.append(target('%s:gate:%s' % (rid, g.get('id')), 'gate', rid, pos(g['at']), 'gate %s' % g.get('id'),
                                 frm=list(pos(g['from'])), to=list(pos(g['to']))))
        regions.append({'id': rid, 'kind': 'act', 'name': act.get('name', act['id']), 'start': pos(zs[0]['start']), 'targets': ts})
    acts = [a for a in camp.get('acts') or [] if isinstance(a, dict)]
    for s in stairs:
        # a crossing: from the last zone of the act before (else the far side of its gate) up or down the stairs to the act's first zone
        k = next((i for i, a in enumerate(acts) if a.get('id') == s.get('act')), None)
        if k is None:
            continue
        nxt = next((zones[z] for z in (acts[k].get('zones') or [])[:1] if z in zones and pos(zones[z].get('start'))), None)
        before = [zones[z] for z in (acts[k - 1].get('zones') or []) if z in zones and pos(zones[z].get('start'))] if k > 0 else []
        gate = next((g for g in gates if g.get('to_act') == s.get('act') and pos(g.get('to'))), None)
        start = pos(gate['to']) if gate else (pos(before[-1]['start']) if before else None)
        if not nxt or not start:
            continue
        rid = 'stairs:%s' % s.get('id')
        ts = [target('%s:across' % rid, 'stairs', rid, pos(nxt['start']), '%s to %s' % (s.get('name', s.get('id')), nxt.get('name', nxt['id'])),
                     floors=list(s.get('z') or []))]
        regions.append({'id': rid, 'kind': 'stairs', 'name': s.get('name', s.get('id')), 'start': start, 'targets': ts})
    n = 0
    for r in regions:
        r['targets'] = r['targets'][:max(0, MAX_TARGETS - n)]
        n += len(r['targets'])
    return [r for r in regions if r['targets']]


def foot_plan(regions):
    """One continuous itinerary. Preserve the campaign order, including the boss rooms."""
    city = next((r for r in regions if r['kind'] == 'city'), None)
    marks = [t for r in regions if r['kind'] == 'act' for t in r['targets'] if t['kind'] in ('zone', 'boss')]
    if not city or not marks:
        return []
    return [dict(id='foot', kind='foot', name='Campaign on foot', start=city['start'], targets=marks)]


def zone_floor(z):
    """O1046: the lowest level of a campaign zone's band, or None"""
    band = z.get('level')
    if isinstance(band, (list, tuple)) and band and isinstance(band[0], int) and band[0] > 0:
        return band[0]
    return None


def mana_target(index):
    """the mana potions the act's departure buys up to: 300 in the prologue, 500 in Act I (the descent to Grael), +100 an act to 800"""
    return 300 if index == 0 else min(800, 400 + 100 * index)


def story_acts(world):
    """the campaign's story acts in order (index 0 the prologue); O1052: the post-campaign acts carry no quest"""
    return [a for a in ((world or {}).get('campaign') or {}).get('acts', []) if not a.get('post')]


def story_town(world, index):
    """the city whose quest giver serves story act `index`, or None"""
    acts = story_acts(world)
    if not 0 <= index < len(acts):
        return None
    cities = ((world or {}).get('campaign') or {}).get('cities') or []
    return next((c for c in cities if acts[index]['id'] in c.get('serves', [])
                 and any(n.get('kind') == 'quest' for n in c.get('npcs', []))), None)


def story_gold(index, level):
    """bank gold of a bot set at story act `index` (testers.py setup --story-act): the departure's potion refill at its level's tier and the
    Gambler's slots, as a player who hunted the acts before would hold. shortcut: STORY_GEAR_GOLD is a guess, read the Gambler's prices if
    story_gear reports no piece bought"""
    return (mana_target(index) * potion_tier('mana', level)[3] + GRIND_RESTOCK[0] * 3 * potion_tier('health', level)[3]
            + GEAR_KEEP + STORY_GEAR_GOLD * index)


STORY_LEVEL_MIN = 8   # a new character's level: under it a Mystic has no mana and no attack or heal spell (loadtest.py stats)


def prologue_pay(data=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos')):
    """O1308: the gold the prologue's quest pays to the bank, from the game's own files: campaign_config.lua quests.rewards, first row (`mins` minutes of
    hunting income at `level`), over hunt_gold_config.lua, rounded as campaign.lua goldOf does. 10 min at level 15: 4,800"""
    with open(os.path.join(data, 'campaign_config.lua'), encoding='utf-8') as f:
        level, mins = map(int, re.search(r'rewards = \{\s*\{level = (\d+), mins = (\d+)', f.read()).groups())
    with open(os.path.join(data, 'hunt_gold_config.lua'), encoding='utf-8') as f:
        pts = [(int(a), int(b)) for a, b in re.findall(r'\{(\d+), (\d+)\}', f.read().split('hunting = ', 1)[1])]
    gold = next((g0 + (g1 - g0) * (level - a) / (b - a) for (a, g0), (b, g1) in zip(pts, pts[1:]) if a <= level <= b), pts[0][1])
    return int(gold * mins / 60 / 100 + 0.5) * 100


def story_start(world, index):
    """{'act', 'temple', 'level', 'town', 'gold'} of a bot that begins the story at act `index` (0 the prologue .. 6 Act VI): the temple of
    the act's quest town, the band floor of the act's first zone, never under STORY_LEVEL_MIN. None: no such act or town"""
    acts = story_acts(world)
    town = story_town(world, index)
    if town is None or not pos(town.get('temple')):
        return None
    zones = {z['id']: z for z in ((world or {}).get('campaign') or {}).get('zones', [])}
    first = zones.get((acts[index].get('zones') or [None])[0]) or {}
    level = max(STORY_LEVEL_MIN, zone_floor(first) or STORY_LEVEL_MIN)
    # the engine town id of the quest town (manifest towns by temple, else by name): the character's home, not town 1 (run 50917783128)
    towns = ((world or {}).get('manifest') or {}).get('towns') or []
    tid = next((t.get('id') for t in towns if pos(t.get('temple')) == pos(town['temple'])), None)
    if tid is None:
        tid = next((t.get('id') for t in towns if t.get('name') and t.get('name') == town.get('name')), None)
    return {'act': index, 'id': acts[index]['id'], 'temple': list(pos(town['temple'])), 'level': level,
            'town': town.get('name') or town.get('id'), 'town_id': tid if isinstance(tid, int) else None,
            'gold': story_gold(index, level)}


def other_towns(cities, town, rid, floor):
    """O1266: the vendors of the other cities of the same land and floor, for near_shop: [{'apothecary': target, 'loot_buyer': ...}]"""
    out = []
    for city in cities:
        if city is town or city.get('cont') != town.get('cont'):
            continue
        found = {}
        for npc in city.get('npcs', []):
            if npc.get('kind') in ('apothecary', 'loot_buyer', 'gambler') and npc.get('npc') and pos(npc.get('at')):
                found.setdefault(npc['kind'], target(rid + ':' + npc['kind'], 'npc', rid, pos(npc['at']), npc['npc']))
        if 'apothecary' in found and found['apothecary']['z'] == floor:
            out.append(found)
    return out


def near_shop(shop, here):
    """O1266: `shop` with the vendors of the town nearest to `here`, in line and OTHER_TOWN_WAY for a town that is not the act's own. By road
    the Vilas Dizimadas are 499 tiles from Ostenvale and 1,081 from Brenmoor: the Mystic of the local run of 2026-12-28 hunted 18 min there
    and was some 110 min on the road. A vendor kind the shop does not name (no Gambler before a boss) or the town does not have is left out.
    The same shop when the act has one town or `here` is unknown"""
    if not shop or not here or not shop.get('towns'):
        return shop
    far = lambda v: math.hypot(here[0] - v['x'], here[1] - v['y'])
    best = min(shop['towns'], key=lambda c: far(c['apothecary']))
    if here[2] < best['apothecary']['z'] or far(best['apothecary']) * OTHER_TOWN_WAY >= far(shop):
        return shop
    out = dict(shop, way=OTHER_TOWN_WAY, **{k: best['apothecary'][k] for k in ('key', 'x', 'y', 'z', 'n')})
    out.pop('towns')
    for mine, kind in (('buyer', 'loot_buyer'), ('gambler', 'gambler')):
        if out.pop(mine, None) and kind in best:
            out[mine] = best[kind]
    return out


def story_plan(world, start_act=0, end_act=None):
    """Mirror the campaign's talk, hunting, waypoint and boss objectives in data order. `start_act` .. `end_act` (story act indexes,
    end None: the last): only those acts, the walk beginning in the temple of the first one's quest town (a bot set there by
    testers.py setup --story-act and `!tester campaign act N`)"""
    camp = (world or {}).get('campaign') or {}
    cities = camp.get('cities') or []
    if not cities or not pos(cities[0].get('temple')):
        return []
    zones = {z['id']: z for z in camp.get('zones', [])}
    spawns = spawn_monsters(world['spawn'])
    marks = []
    last_patrol = None
    # O1052: the acts of the post-campaign carry no quest: the story ends at the campaign's last act
    chain = story_acts(world)
    for index, act in enumerate(chain):
        rid = 'act:' + act['id']
        town, giver = next(((c, n) for c in cities if act['id'] in c.get('serves', [])
                            for n in c.get('npcs', []) if n.get('kind') == 'quest'), (None, None))
        if not giver or not pos(giver.get('at')) or not act.get('zones'):
            return []
        steps = [target(rid + ':talk', 'npc', rid, pos(giver['at']), giver['npc'])]
        for zid in act['zones']:
            z = zones.get(zid)
            if not z or not pos(z.get('start')):
                return []
            at = pos(z['start'])
            boss = z.get('boss') if zid == act['zones'][-1] else None
            bat = pos(boss.get('at')) if boss else None
            x1, y1, x2, y2 = z.get('box') or (0, 0, -1, -1)
            patrol = sorted(p for p in spawns if p[2] == at[2] and x1 <= p[0] <= x2 and y1 <= p[1] <= y2
                            and not (bat and p[2] == bat[2] and cheb(p, bat) <= BOSS_CLEAR))
            # O1046: a zone is entered at its band floor. Below it the bot hunts on in the last hunt it cleared, as a player would.
            # An act begun on another floor (the sky, hell) has no cleared hunt there: the gate hunts the zone's own spawns (tester only).
            grind = last_patrol if not last_patrol or last_patrol[0][2] == at[2] else (patrol or last_patrol)
            floor = zone_floor(z)
            gate = dict(level=floor, grind=grind) if floor and grind else {}
            if zid == act['zones'][-1]:
                if not boss or not pos(boss.get('at')):
                    return []
                steps.append(target(rid + ':reach', 'zone', rid, at, z['name'], **gate))
                fight = {}
                band = z.get('level')
                if floor and patrol and isinstance(band, (list, tuple)) and len(band) > 1 and isinstance(band[1], int) and band[1] > floor:
                    fight = dict(level=floor + int((band[1] - floor) * BOSS_SHARE), grind=patrol)
                steps.append(target(rid + ':boss', 'boss', rid, pos(boss['at']), boss['name'], **fight))
            else:
                steps.append(target(rid + ':kill:' + zid, 'zone', rid, at, z['name'], patrol=patrol, **gate))
            if patrol:
                last_patrol = patrol   # the boss zone's spawns too: the next act's first gate hunts there, not two zones back
        # Walk through camp between the prologue hunts. Later acts start at
        # the quest giver, so visit that town's vendors before heading out.
        departure = steps[2 if index == 0 else 1]
        if 'patrol' in departure:
            vendors = {}
            for npc in town.get('npcs', []):
                if npc.get('kind') in ('apothecary', 'loot_buyer', 'gambler') and npc.get('npc') and pos(npc.get('at')):
                    vendors.setdefault(npc['kind'], target(rid + ':' + npc['kind'], 'npc', rid, pos(npc['at']), npc['npc']))
            if 'apothecary' in vendors:
                # 49606376499 spent 290 of 300 on the way to Fortaleza.
                # Act I still has the descent to Grael and the return trip.
                # Acts II-VI hunt and fight above level 80 with more mana a minute: 600, 700, then 800 (the bag's cap stops it first).
                departure['shop'] = dict(vendors['apothecary'], mana_target=mana_target(index))
                others = other_towns(cities, town, rid, departure['shop']['z']) if index == MANA_TRIP_ACT else []
                if others:
                    departure['shop']['towns'] = others
                if index == 0:
                    # Run 51693635214 ran dry between the Well Ghoul and the Act I quest giver.
                    departure['shop'].update(shield_reserve=500, prologue=True)
                elif index == 1:
                    # Run 51680016384: 8 of 15 bots fled for lack of potions, often on the way back for gear.
                    # O1261: 800 did not pay for the way back: 4 bots of run 52066290664 and 3 of 52102121055 stopped short of the shop.
                    departure['shop']['shield_reserve'] = 1200
                if 'loot_buyer' in vendors:
                    departure['shop']['buyer'] = vendors['loot_buyer']
                if 'gambler' in vendors:   # O1050
                    departure['shop']['gambler'] = vendors['gambler']
                for s in steps:   # O1049: the gate buys where the act starts
                    if s.get('grind'):
                        s['restock'] = dict(departure['shop'])
                    if s['kind'] == 'boss':   # the bag topped up before the boss, when it holds under BOSS_SUPPLIES (no Gambler trip)
                        s['shop'] = dict(departure['shop'], enough=BOSS_SUPPLIES)
                        s['shop'].pop('gambler', None)
        for step, mark in enumerate(steps, 1):
            mark.update(act_index=index, step=step, final=index == len(chain) - 1)
            marks.append(mark)
    end = len(chain) - 1 if end_act is None else min(end_act, len(chain) - 1)
    marks = [m for m in marks if start_act <= m['act_index'] <= end]
    town = story_town(world, start_act) if start_act else cities[0]
    if not marks or town is None or not pos(town.get('temple')):
        return []
    return [dict(id='story', kind='story', name='Campaign quests', start=pos(town['temple']), targets=marks,
                 acts=[start_act, end], seals=seal_marks(world))]


# ---- O1266: the ways a player travels (owner 2026-12-29: "Faça eles usarem os waypoints pra se locomoverem melhor"): the waypoint seals of the
# campaign map (campaign.lua, opcode 131: step on the middle tile, the window lists the zones, `go`) and the Town Portal (townportal_config.lua).
# state['travel'] holds what the bot knows and did; without it (another region, a map with no seal) every walk is on foot as before
SEAL_COST = 20            # tiles a ride counts for the window and the arrival
SEAL_GAIN = 40            # tiles a ride must save over the way on foot
SEAL_TRIES = 2            # seals tried for one walk
SEAL_ASKS = 7             # `go` sent at one seal: a fight is over 60 s after its last hit (CONDITION_INFIGHT), SEAL_WAIT apart
SEAL_WAIT = 10.0
SEAL_START = 5            # campaign_config.lua startRadius: tiles round a zone's start that discover it
PORTAL_WORDS = 'ash domh'
PORTAL_CAST = 3.6         # seconds: the channel is 3 (castMs); a step or a hit ends it
PORTAL_TRIES = 3          # casts for one trip; as many trips without a portal in a row and the bot walks again
PORTAL_OPEN = 285.0       # seconds the way back is used after the cast (portalMinutes 5, less the last steps)
PORTAL_FAR = 80           # tiles in line from the shop under which the bot walks
PORTAL_SECS = 60           # seconds of asking for a portal in a fight after which it goes another way. The Warrior of the short run of 2026-12-29 (03:53) stood
#                            six minutes under five archers for one cast, 20 potions a minute, with the seal of the camp 20 tiles away
SEAL_NEAR = 60             # tiles in line to a seal within which it is the way to town, before the portal
TRAVEL_CHECK = 'TESTERS_TRAVEL_CHECK'   # the environment switch of a short live run: each story bot makes two trips to the shop from its first road,
#                           whatever it holds: back through the portal, then as if that had closed, by a waypoint. Off: '' or 0
PORTAL_MANA, PORTAL_HEALTH = 40, 20   # doses kept for the fight round the cast: what a trip by portal costs (trip_mana, road_low)


def seal_marks(world):
    """{'seals': [{'at', 'id', 'city', 'zone'}], 'starts': {zone id: [the start of each copy]}, 'temples': {city id: temple}, 'first': {city id:
    [(act index, zone id)]}} of the installed campaign map; None on a map without seals"""
    camp = (world or {}).get('campaign') or {}
    seals, starts, temples, first = [], {}, {}, {}
    zones = {z['id']: z for z in camp.get('zones') or [] if z.get('id')}
    for c in camp.get('cities') or []:
        if not c.get('id'):
            continue
        if pos(c.get('temple')):
            temples[c['id']] = pos(c['temple'])
        if pos(c.get('waypoint')):
            seals.append({'at': pos(c['waypoint']), 'id': c['id'], 'city': c['id'], 'zone': None})
        first[c['id']] = [(i, a['zones'][0]) for i, a in enumerate(story_acts(world)) if a['id'] in (c.get('serves') or []) and a.get('zones')]
    for z in zones.values():
        copies = z.get('copies') or []
        starts[z['id']] = [p for p in (pos(cp.get('start')) for cp in copies) if p] or [p for p in [pos(z.get('start'))] if p]
        if copies and pos(copies[0].get('waypoint')):
            seals.append({'at': pos(copies[0]['waypoint']), 'id': z['id'], 'city': z.get('hub'), 'zone': z['id']})
    return {'seals': seals, 'starts': starts, 'temples': temples, 'first': first} if seals else None


def travel_state(marks):
    """state['travel'] of a bot: `known` the zones the server lists for it, `been` those it stood in, `bad` seals that failed it"""
    return {'marks': marks, 'known': set(), 'been': set(), 'bad': set(), 'ways': {}, 'trips': [], 'refused': [], 'findings': [], 'foot': [0.0, 0.0],
            'portal_misses': 0} if marks else None


def note_zones(state, at):
    """the zones whose start area `at` lies in are discovered (campaign.lua unlocks them there)"""
    travel = state.get('travel')
    if travel and at:
        for zid, starts in travel['marks']['starts'].items():
            if any(s[2] == at[2] and cheb(s, at) <= SEAL_START for s in starts):
                travel['been'].add(zid)
                travel['known'].add(zid)


def seal_lands(travel, seal, act, rows=None):
    """{id of a window row: where it leads} at a seal: `rows` the ids the window listed, None: what it is expected to list"""
    marks = travel['marks']
    ids = set(travel['known']) if rows is None else set(rows)
    if rows is None and not seal['zone']:
        ids |= {z for i, z in marks['first'].get(seal['city'], ()) if act is None or i <= act}   # K.openAt
    out = {z: marks['starts'][z][0] for z in ids if marks['starts'].get(z) and z != seal['zone']}
    if seal['zone'] and seal['city'] in marks['temples'] and (rows is None or 'city:' + str(seal['city']) in ids):
        out['city:' + seal['city']] = marks['temples'][seal['city']]
    return out


def in_line(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def seal_picks(travel, here, goal, act=None):
    """[(tiles in line, seal, row id, landing)] of the rides worth a look, the shortest first"""
    out = []
    for seal in travel['marks']['seals']:
        if seal['id'] in travel['bad'] or seal['at'][2] != here[2]:
            continue
        for rid, land in seal_lands(travel, seal, act).items():
            if (seal['id'], rid) not in travel['bad']:
                out.append((in_line(here, seal['at']) + SEAL_COST + in_line(land, goal), seal, rid, land))
    out.sort(key=lambda r: (r[0], r[1]['id'], r[2]))
    return [r for r in out if r[0] + SEAL_GAIN <= in_line(here, goal)]


async def way_len(state, a, b, near=1):
    """the tiles on foot from `a` to `b` by the map's route, None when there is no way; in line without a router"""
    router = ROUTES.get('router')
    if router is None:
        return in_line(a, b)
    ways = state['travel']['ways']
    if (a, b) not in ways:
        path, _ = await plan_route(router, a, b, near)
        ways[(a, b)] = None if path is None else len(path)
    return ways[(a, b)]


async def seal_plan(state, here, goal, act=None):
    """(seal, row id, landing, tiles saved) of the ride to `goal`, None when the whole way on foot is no longer: to the seal, SEAL_COST and the rest"""
    picks = seal_picks(state['travel'], here, goal, act)[:2]
    if not picks:
        return None
    foot = await way_len(state, here, goal, 3)
    for _, seal, rid, land in picks:
        first, rest = await way_len(state, here, seal['at']), await way_len(state, land, goal, 3)
        if first is None or rest is None:
            continue
        saved = (10 ** 6 if foot is None else foot) - first - SEAL_COST - rest
        if saved >= SEAL_GAIN:
            return seal, rid, land, round(saved) if foot is not None else 0
    return None


def ext_read(io, action):
    """the newest message `action` of the campaign window (testers.py on_extended keeps the last of each), taken out"""
    bot = bot_of(io)
    op = (getattr(getattr(bot, 'args', None), 'ops', None) or {}).get('campaign')
    return (getattr(bot, 'last_ext', None) or {}).pop((op, action), None)


async def seal_window(io, state, seal):
    """steps on the middle of the seal beside the bot; -> the row ids of its window, None when none opened"""
    for _ in range(STEP_TRIES):
        ext_read(io, 'list')
        await step_on(io, seal['at'])
        got = ext_read(io, 'list')
        if isinstance(got, dict) and isinstance(got.get('rows'), list):
            rows = [r['z'] for r in got['rows'] if isinstance(r, dict) and isinstance(r.get('z'), str)]
            state['travel']['known'].update(z for z in rows if not z.startswith('city:'))
            return rows
    return None


def moved_to(io, at):
    """the bot travelled: the trail and the waits of where it was are over"""
    if hasattr(io, 'forget_fight'):
        io.forget_fight()
    bot = bot_of(io)
    if TC.teleported(getattr(bot, 'last_pos', None), at):
        bot.look_from = io.now() if hasattr(io, 'now') else time.monotonic()   # O1315: the damage of the old place is over
    bot.last_pos = at


def travel_no(state, what, why, finding=False):
    travel = state['travel']
    travel['refused'].append({'what': what, 'why': why})
    if finding:
        travel['findings'].append('%s: %s' % (what, why))


async def seal_go(io, state, seal, rid, goal):
    """the window and its `go`, at the seal the bot stands beside. -> the row it went to, or None (said in the travel record)"""
    travel, rows = state['travel'], None
    what = lambda: 'waypoint %s to %s' % (seal['id'], rid)

    def offered():
        """the row to take: the planned one, else the listed one nearest to the goal; the window may list a nearer one than the bot knew"""
        lands = {k: v for k, v in seal_lands(travel, seal, None, rows).items() if (seal['id'], k) not in travel['bad']}
        best = min(lands, key=lambda k: (in_line(lands[k], goal), k), default=None)
        if rid in lands and in_line(lands[best], goal) + SEAL_GAIN > in_line(lands[rid], goal):
            return rid
        return best if best and in_line(lands[best], goal) + SEAL_COST + SEAL_GAIN <= in_line(seal['at'], goal) else None
    for _ in range(SEAL_ASKS):
        if not io.alive() or last_resort(io):
            return None
        if rows is None:
            rows = await seal_window(io, state, seal)
            if rows is None:
                travel['bad'].add(seal['id'])
                travel_no(state, what(), 'no window on its middle tile', True)
                return None
            if rid not in rows and (seal['id'], rid) not in travel['bad']:
                travel['bad'].add((seal['id'], rid))
                travel_no(state, what(), 'not in the window', rid in travel['been'])
            rid = offered()
            if rid is None:
                return None
        got = await io.request('campaign', 'go', {'z': rid}, ['msg'], ANSWER)
        data = (got or {}).get('data') if isinstance(got, dict) else None
        data = data if isinstance(data, dict) else {}
        text = str(data.get('text') or 'no answer')
        if data.get('ok'):
            return rid
        if 'fight' in text or 'luta' in text:
            await io.sleep(SEAL_WAIT)
        elif 'Stand on' in text or not got:
            rows = None   # pushed off the seal, or a lost answer
        else:
            travel['bad'].add((seal['id'], rid))
            travel_no(state, what(), text[:90], True)
            rid = offered()
            if rid is None:
                return None
    travel['bad'].add((seal['id'], rid))
    travel_no(state, what(), 'still refused after %d tries: a fight, or no answer' % SEAL_ASKS)
    return None


async def seal_ride(io, ex, state, t):
    """the way to `t` by a waypoint seal when that is shorter (seal_plan). -> True when the bot stands at the landing"""
    travel = state.get('travel')
    if not travel or state['teleports']:
        return False
    goal = (t['x'], t['y'], t['z'])
    for _ in range(SEAL_TRIES):
        here, began = await where(io), io.now()
        note_zones(state, here)
        plan = await seal_plan(state, here, goal, t.get('act_index')) if here and io.alive() else None
        if not plan:
            return False
        seal, rid, land, saved = plan
        how = await continuous_leg(io, ex, state, dict(t, kind='spot', x=seal['at'][0], y=seal['at'][1], z=seal['at'][2], n='Waypoint'), 1)
        if how != 'foot':
            if not io.alive() or fled_since(io, began):
                return False
            travel['bad'].add(seal['id'])
            travel_no(state, 'waypoint %s' % seal['id'], 'the walk to it: %s' % how, how == NO_WAY)
            continue
        went = await seal_go(io, state, seal, rid, goal)
        if went is None:
            if not io.alive() or fled_since(io, began):
                return False
            continue
        await io.sleep(SETTLE)
        at = await where(io)
        marks = travel['marks']
        spots = [marks['temples'][went[5:]]] if went.startswith('city:') else marks['starts'][went]
        copy = next((i for i, s in enumerate(spots) if at and at[2] == s[2] and cheb(at, s) <= SEAL_START), None)
        if copy:   # the first copy holds the targets; the instance picker of the same window leads there
            await io.request('campaign', 'instgo', {'c': 0}, ['msg'], ANSWER)
            await io.sleep(SETTLE)
            at = await where(io)
            copy = 0 if at and at[2] == spots[0][2] and cheb(at, spots[0]) <= SEAL_START else None
        if copy is None:
            travel['bad'].add((seal['id'], went))
            travel_no(state, 'waypoint %s to %s' % (seal['id'], went), 'it stands at %s' % (at,), True)
            if at:
                moved_to(io, at)
            continue
        moved_to(io, at)
        if went != rid:   # another row of the window than the planned one
            foot, start, rest = await way_len(state, here, goal, 3), await way_len(state, here, seal['at']), await way_len(state, spots[0], goal, 3)
            saved = max(0, round(foot - start - SEAL_COST - rest)) if None not in (foot, start, rest) else 0
        first = not went.startswith('city:') and went not in travel['been']
        note_zones(state, at)
        travel['trips'].append({'by': 'waypoint', 'from': seal['id'], 'to': went, 'target': t['key'], 'first': first, 'saved': saved,
                                'secs': round(io.now() - began)})
        trip_said(bot_of(io), 'travels by the waypoint of %s to %s%s: %d tiles saved' % (seal['id'], went, ' (its first visit)' if first else '', saved))
        return True
    return False


def town_shop(shop, here, state=None):
    """near_shop, or the act's own shop by the Town Portal ('portal': no way to pay for) when the bot is far from it"""
    travel = (state or {}).get('travel')
    if (travel and shop and here and isinstance(shop.get('x'), int) and in_line(here, (shop['x'], shop['y'])) > PORTAL_FAR
            and travel['portal_misses'] < PORTAL_TRIES):
        return dict(shop, portal=True)
    return near_shop(shop, here)


def travel_check(state, shop=None, here=None):
    """the short live run (TRAVEL_CHECK): True while its two trips are due; with the shop and the bot's tile only where a portal is the way"""
    travel = state.get('travel')
    if not travel or os.environ.get(TRAVEL_CHECK, '0') in ('', '0') or travel.get('checks', 0) >= 2:
        return False
    return shop is None or bool(here and isinstance(shop.get('x'), int) and in_line(here, (shop['x'], shop['y'])) > PORTAL_FAR + 20)


async def travel_checks(io, ex, state, t, shop, record):
    """the two trips of the short live run, from the road: back through the portal, then as if it had closed, by a waypoint"""
    how = 'foot'
    while how == 'foot' and travel_check(state) and io.alive() and not last_resort(io):
        state['travel']['checks'] = state['travel'].get('checks', 0) + 1
        trip = {'why': 'travel check'}
        record.setdefault('restocks', []).append(trip)
        trip_said(bot_of(io), 'travel check %d of 2' % state['travel']['checks'])
        how = await town_trip(io, ex, state, t, dict(hunt_shop(shop, state, bot_of(io)), portal=True), trip)
        trip.pop('before_bag', None)
    return how


async def portal_look(io, kind=None):
    """the bot's own Town Portal (helper v100): `kind` 'field' or 'back' the tile of that side of its open pair, else True in a protection zone"""
    a = await io.helper('journey', 'journey', ANSWER)
    a = a if isinstance(a, dict) else {}
    if kind is None:
        return bool(a.get('pz'))
    p = (a.get('town') or {}).get(kind)
    return pos([p.get(k) for k in 'xyz']) if isinstance(p, dict) else None


def portal_said(lines):
    """what the server answered a cast, for the report. O1323: "You are exhausted." only when nothing names the portal: a potion or an attack of the
    same seconds says it too (the Mystic of 2026-12-30: its last cast was broken by a hit)"""
    said = [x[:90] for x in reversed(lines or []) if '[tester' not in x]
    return next((x for words in ('portal|protection zone', 'exhausted') for x in said if re.search(words, x)), 'no answer')


def portal_end(io):
    """O1323: how the last channel ended, as the server tells the client: 'done', 'hit', 'moved' or 'refused'; None when it said nothing. Taken out"""
    bot = bot_of(io)
    op = (getattr(getattr(bot, 'args', None), 'ops', None) or {}).get('townPortal')
    return ((getattr(bot, 'last_ext', None) or {}).pop((op, 'castEnd'), None) or {}).get('result')


async def portal_home(io, state, shop):
    """the Town Portal to the temple by the shop: the fight ended, the words, the step in. -> {'spot', 'at', 'back'} or None"""
    travel = state['travel']
    why, began = 'no cast', io.now()
    if await portal_look(io):   # the camp round a zone's start: the server refuses the portal there, and its seal is near (seal_home)
        return None
    for _ in range(PORTAL_TRIES):
        if getattr(bot_of(io), 'boss_dead', None):
            return None
        if io.now() - began > PORTAL_SECS:
            why += '; no quiet moment in %d s' % PORTAL_SECS
            break
        await recover_before_pull(io, began + PORTAL_SECS, 1)   # one hit ends the channel, on the mana shield too: no monster on it
        spot = await where(io)
        if not spot or not io.alive() or last_resort(io):
            return None
        left = travel.get('portal_at', -10 ** 9) + 60.0 - io.now()   # cooldownSeconds
        if left > 0:
            await io.sleep(left)
            began += left
            continue
        opened = io.now()
        portal_end(io)
        lines = await io.said_and_heard(PORTAL_WORDS, PORTAL_CAST)
        field = await portal_look(io, 'field') if portal_end(io) in (None, 'done') else None   # else an older pair still stands, far from here
        if not field:
            why = 'the channel was broken off or refused: ' + portal_said(lines)
            continue
        travel['portal_at'] = opened
        await step_on(io, field, STEP_TRIES)
        at = await where(io)
        if at and in_line(at, (shop['x'], shop['y'])) <= PORTAL_FAR and at[2] == shop['z']:
            moved_to(io, at)
            travel['portal_misses'] = 0
            return {'spot': spot, 'at': opened, 'back': await portal_look(io, 'back')}
        why = 'the portal beside the bot did not take it: it stands at %s' % (at,)
    travel['portal_misses'] += 1
    travel_no(state, 'town portal', why)
    return None


async def portal_back(io, ex, state, t, pair):
    """back through the same pair to where it was cast, while it is open. -> None, or why not"""
    if not pair['back']:
        return 'no return portal seen'
    if io.now() - pair['at'] > PORTAL_OPEN:
        return 'the return portal had closed'
    b = pair['back']
    how = await continuous_leg(io, ex, state, dict(t, kind='spot', x=b[0], y=b[1], z=b[2], n='Return portal'), 1)
    if how != 'foot':
        return 'the walk to the return portal: ' + how
    if io.now() - pair['at'] > PORTAL_OPEN + 10:
        return 'the return portal had closed'
    await step_on(io, b, STEP_TRIES)
    at = await where(io)
    if not at or at[2] != pair['spot'][2] or cheb(at, pair['spot']) > 3:
        return 'the return portal did not take it'
    moved_to(io, at)
    return None


async def seal_home(io, ex, state, t, shop, record, held, far=None):
    """to town by a waypoint seal: one within `far` tiles before a portal is tried, any when none opened. -> True when it rode; never when the mana
    does not pay for the way to the seal"""
    here = await where(io)
    home = dict(t, kind='spot', x=shop['x'], y=shop['y'], z=shop['z'], n='Shop')
    plan = await seal_plan(state, here, (home['x'], home['y'], home['z']), t.get('act_index')) if here else None
    if not plan or far and (in_line(here, plan[0]['at']) > far or plan[0]['city'] in state['travel']['bad']):   # no way back by the plaza's seal
        return False
    if held and trip_blocked(t, bot_of(io), here, {'x': plan[0]['at'][0], 'y': plan[0]['at'][1]}, held, record):
        return False
    return await seal_ride(io, ex, state, home)


BOSS_ASK = 3.0            # s between two looks at the act's record on a trip to the shop from the way to its boss (testers.py ask_boss)
BOSS_DEAD = 'the boss is dead'


def boss_won(t, info):
    """O1343: True when the server's record (`campaign state`) has the act of the boss target `t` done and its boss killed. Nothing else counts: no level, no gold"""
    if t.get('kind') != 'boss' or not isinstance(info, dict) or info.get('err') or not info.get('active') or not info.get('quests'):
        return False
    index = t['act_index']
    if t.get('final') and not info.get('finished'):
        return False
    return info.get('acts') == (1 << (index + 1)) - 1 and bool((info.get('bosses') or 0) >> index & 1)


def boss_told(bot, info):
    """an answer of `campaign state` while the bot is on a trip to the shop: a dead boss breaks its walk off (supplies_low)"""
    if not getattr(bot, 'boss_dead', None) and boss_won(getattr(bot, 'boss_ask', None) or {}, info):
        bot.boss_dead = info
        note = getattr(bot, 'boss_note', None)
        if note:   # written down at once: a death or a cut later on the trip takes nothing of it (boss_row)
            note(info)


async def town_trip(io, ex, state, t, shop, record, held=None):
    """_town_trip, told to the stuck watch (progress_due). O1343: from the way to a boss it asks for the act's record before it leaves and on the way: the boss may
    have died to what was still on it. Then the trip ends there: BOSS_DEAD, state['boss_dead'] and the record in the row (walk_foot)"""
    bot = bot_of(io)
    if t.get('kind') == 'boss' and 'act_index' in t:
        info = await io.helper('campaign state', 'campaign', ANSWER)
        if boss_won(t, info):
            return boss_over(bot, state, t, record, info, 'before the trip')
        bot.boss_ask, bot.boss_note = t, lambda info: boss_over(bot, state, t, record, info, 'on the way')
    trip = state['trip'] = {'spot': getattr(bot, 'last_pos', None), 'at': io.now(), 'done': False, 'back': None}
    try:
        how = await _town_trip(io, ex, state, t, shop, record, held)
        dead = getattr(bot, 'boss_dead', None)
    except BaseException:   # cut by a death, a relog or the watch: the bot goes on from elsewhere, without a trip
        state['trip'] = None
        raise
    finally:
        bot.boss_ask = bot.boss_dead = bot.boss_note = None
    trip['done'] = True
    if dead:
        return BOSS_DEAD
    if trip_back(trip, getattr(bot_of(io), 'last_pos', None)):
        trip['back'] = io.now()
    return how


def boss_over(bot, state, t, record, info, when):
    record['boss_dead'] = when
    state['boss_dead'] = state['act_over'] = t['key']   # the first until its row is written, the second to the end (testers.py story_death)
    state.setdefault('credit', {})[t['key']] = {k: info.get(k) for k in ('acts', 'bosses', 'step', 'kills', 'finished')}
    trip_said(bot, '%s is dead by the record of the server, %s to the shop: the act is done' % (t.get('n') or t['key'], when))
    return BOSS_DEAD


def boss_row(state, region, bot='', io=None):
    """O1343: the row of a target whose boss was dead by the record (boss_over) when a death, the watch or the run's end cut its walk before walk_foot wrote it:
    done, with the deaths beside it. -> True when it wrote one"""
    t = next((t for t in region['targets'] if t['key'] == state.get('boss_dead')), None)
    if t is None or t['key'] in state['done']:
        return False
    died = max(0, (getattr(bot_of(io), 'deaths_total', 0) or 0) - state.get('deaths_from', 0)) if io is not None else 0
    row(state, t, 'ok', '', bot, max(0, io.now() - state.get('target_at', io.now())) if io is not None else 0, extra=dict(route_report(state, bot), supplies=state.pop('pending_supplies', {}), credit=state['credit'].get(t['key']),
                                            deaths=died, reached=True))
    state.pop('boss_dead')
    return True


async def at_counter(io, name, **order):
    """io.shop_here, and nothing at all once the act is done (O1343)"""
    return None if getattr(bot_of(io), 'boss_dead', None) else await io.shop_here(name, **order)


async def _town_trip(io, ex, state, t, shop, record, held=None):
    """camp_supplies with the way there and back of a player: by the Town Portal and back through it, else by a waypoint, else on foot. A bot whose
    portal did not open and whose potions do not pay for the walk buys nothing and goes on (record['before'] is what it holds)"""
    if not shop.get('portal'):
        return await camp_supplies(io, ex, state, shop, record)
    began, travel = io.now(), state['travel']
    shop = {k: v for k, v in shop.items() if k != 'portal'}
    rode = await seal_home(io, ex, state, t, shop, record, held, SEAL_NEAR)
    pair = None if rode or not io.alive() or fled_since(io, began) else await portal_home(io, state, shop)
    if not pair:
        if not io.alive() or fled_since(io, began):
            return 'fled' if io.alive() else 'gone'
        if rode or await seal_home(io, ex, state, t, shop, record, held):
            record['travel'] = {'home': 'waypoint'}
            how = await camp_supplies(io, ex, state, shop, record)
            if how == 'foot' and io.alive() and not fled_since(io, began):
                record['travel']['back'] = 'waypoint' if await seal_ride(io, ex, state, t) else 'foot'
            return how
        if not io.alive() or fled_since(io, began):
            return 'fled' if io.alive() else 'gone'
        here = await where(io)
        shop = near_shop(shop, here)
        record['travel'] = {'home': 'foot'}
        if held and trip_blocked(t, bot_of(io), here, shop, held, record):
            record.setdefault('before', held)
            return 'foot'
        return await camp_supplies(io, ex, state, shop, record)
    # the return portal waits five minutes: the shop first, as a player would
    how = await camp_supplies(io, ex, state, shop, record)
    record['travel'] = {'home': 'portal'}
    if how != 'foot' or not io.alive() or last_resort(io):
        return how
    why = 'left out by the travel check' if travel.get('checks') == 2 and record.get('why') == 'travel check' else await portal_back(io, ex, state, t, pair)
    way = await way_len(state, pair['spot'], (shop['x'], shop['y'], shop['z'])) or 0
    record['travel'].update(back='portal' if why is None else 'foot', secs=round(io.now() - began))
    travel['trips'].append({'by': 'portal', 'target': t['key'], 'back': why is None, 'saved': round(way * (2 if why is None else 1)),
                            'secs': round(io.now() - began)})
    trip_said(bot_of(io), 'bought in town by the Town Portal in %d s%s' % (io.now() - began, '' if why is None else '; not back through it: ' + why))
    if why is not None and io.alive() and not last_resort(io):
        travel_no(state, 'return portal', why)
        if await seal_ride(io, ex, state, t):
            record['travel']['back'] = 'waypoint'
    return 'foot'


def travel_fold(sub):
    """the travel of a story bot for the report: rides, trips by portal, first visits by a waypoint (that road was not walked), tiles saved and
    the minutes they stand for at the pace the bot walked at (its fights on the way included), refusals and findings"""
    travel = sub.get('travel')
    if not travel:
        return None
    trips, (tiles, secs) = travel['trips'], travel['foot']
    saved = sum(r['saved'] for r in trips)
    spent = sum(r['secs'] for r in trips)
    return {'waypoints': sum(1 for r in trips if r['by'] == 'waypoint'), 'portals': sum(1 for r in trips if r['by'] == 'portal'),
            'portals_back': sum(1 for r in trips if r.get('back')), 'first': [r['to'] for r in trips if r.get('first')], 'saved': saved,
            'minutes': round(max(0.0, saved * secs / tiles - spent) / 60) if tiles else None, 'trips': trips, 'refused': travel['refused'],
            'findings': travel['findings']}


def travel_text(v):
    """travel_fold as the reports print it: apart from the helper's teleports and the flees"""
    out = '%d ride(s) by waypoint, %d trip(s) by Town Portal (%d back through it), %d tiles on foot saved%s; first visits by waypoint: %s' % (
        v['waypoints'], v['portals'], v['portals_back'], v['saved'], '' if v['minutes'] is None else ', about %d min' % v['minutes'],
        ', '.join(v['first']) or 'none')
    why = {}
    for r in v['refused']:
        k = '%s: %s' % (r['what'], r['why'])
        why[k] = why.get(k, 0) + 1
    if why:
        out += '; refused: ' + '; '.join('%dx %s' % (n, k) for k, n in sorted(why.items()))
    return out + ('; TO CHECK IN THE GAME: ' + '; '.join(sorted(set(v['findings']))) if v['findings'] else '')


async def continuous_leg(io, ex, state, t, near):
    """Allow the same bounded retries as the regional walk, always from the observed tile."""
    started = io.now()
    for attempt in range(RETRIES):
        if attempt:
            state['foot_retries'] = state.get('foot_retries', 0) + 1
        how = await walk_to(io, ex, state, t, near)
        if how not in PACK_HOW or not io.alive() or fled_since(io, started) or state['teleports']:
            break
    return how


async def npc_leg(io, ex, state, t, near=NEAR_NPC):
    """the walk beside an NPC (continuous_leg to `near`); when no way leads beside it (a counter, a queue of bots round it: run
    50917783128, 15 bots at Warden Ysolde) the bot stays or walks within TALK_NPC, the talk radius of the helper's H.NPC_TALK, as
    run_target_walk does (O988). Counted in state['npc_talk_range']. -> 'foot' or why not"""
    how = await continuous_leg(io, ex, state, dict(t, kind='spot'), near)
    if how in ('foot', 'fled', 'gone') or not io.alive() or state.get('teleports'):
        return how
    spot = (t['x'], t['y'], t['z'])
    here = await where(io)
    if not (here is not None and here[2] == spot[2] and cheb(here, spot) <= TALK_NPC):
        how = await continuous_leg(io, ex, state, dict(t, kind='spot'), TALK_NPC)
        if how != 'foot':
            return how
    state['npc_talk_range'] = state.get('npc_talk_range', 0) + 1
    return 'foot'


async def story_credit(io, ex, state, t, record=None):
    """Observe quest credit without advancing storage. Hunt nearby spawns until the server confirms the step."""
    name = bot_name(io)
    crowd_join(t['key'], name)
    try:
        return await _story_credit(io, ex, state, t, name, {} if record is None else record)
    finally:
        crowd_leave(t['key'], name)


def gold_of(bag):
    """the bank and backpack gold of a bag read (potion_stock's *_bag), None when the helper named neither"""
    got = [int(bag.get(k) or 0) for k in ('bank', 'money') if k in (bag or {})]
    return sum(got) if got else None


# O1308: a story bot that plays on its own gold (testers.py run --own-gold): it starts with the prologue's pay and the starter kit, visits no Gambler, sells its
# loot before every purchase and buys at most OWN_ORDER doses at a time. The Everfull flasks take over when the bag is empty, so no lack of potions ends a step
OWN_GOLD = [False]
OWN_ORDER = 100           # doses of one purchase, health and mana together
OWN_LOW = 20              # doses of the line the class lives on (mana for a shield bot, else health) under which it goes to town
OWN_BEST = 60             # O1342: doses of the class's line, those in the bag with them, that a tier must bring when the purse does not pay the whole order in it; else one tier down
OWN_TRIES = 2             # O1327: orders of one visit: the second, of half, when nothing of the first came
OWN_BOSS = [0]            # O1326: testers.py run --own-boss N: doses, health and mana together, it leaves the shop with for an act boss, when the purse pays them; 0, the order of any other trip
OWN_GAIN = 1000           # gold more than after its last visit that make another one worth it: 20 plain mana potions
OWN_RETRY = 900.0         # s after which it goes with less: the bag has loot to sell
OWN_FLEE = ['act']        # testers.py run --own-flee note: the last-resort flee of a bot on its own gold is noted and not done, as no player has that teleport
OWN_LOOT = [False]        # testers.py run --own-loot: the bot sets OWN_FILTER; off, the filter stays as the game gives it to a new player
# what a player who sells its loot sets in the loot filter (free for everyone): every item that fits goes to the backpack. By default only orbs and materials do
OWN_FILTER = {'action': 'set', 'data': {'s': {'routes': dict.fromkeys(('supplies', 'materials', 'orbs', 'other', 'common', 'uncommon', 'magic', 'rare'), 'loot')}}}
OWN_SHARE = (0.25, 0.6)   # the health doses' share of an order: a shield bot, any other


def own_line(bot):
    return 1 if shield_bot(bot) else 0


def own_order(held, gold, free, level, shield, boss=0):
    """((health, mana), (health row, mana row)) of one purchase: at most OWN_ORDER doses for the gold and the capacity, in the class's share; the
    strongest tier its level drinks in which the purse pays the whole order, or leaves it with OWN_BEST doses of its line (O1342), one tier down at a time, at
    last the plain one. O1326: `boss`, the doses of --own-boss: what it lacks of them"""
    if boss:
        hp = int(boss * OWN_SHARE[0 if shield else 1])
        hp, mp = max(0, hp - held[0]), max(0, boss - hp - held[1])
    else:
        hp = min(int(OWN_ORDER * OWN_SHARE[0 if shield else 1]), max(0, 100 - held[0]))
        mp = min(OWN_ORDER - hp, max(0, 100 - held[1]))
    tiers = [[r for r in POTION_TIERS[line] if r[0] <= (level if isinstance(level, int) else 0)] for line in ('health', 'mana')]
    for down in range(max(map(len, tiers))):   # O1342: at level 82 with 10,000 gold it bought 113 plain mana potions, and 113 strong ones cost 9,040
        rows = tuple(t[max(0, len(t) - 1 - down)] for t in tiers)
        cost, weight = (hp * rows[0][i] + mp * rows[1][i] for i in (3, 4))
        pays = Fraction(1) if gold >= cost > 0 else Fraction(gold) / cost if cost else Fraction(0)   # exact: 3/11 of 55 doses is 15, a float gave 14
        got = int((mp if shield else hp) * pays)
        if pays == 1 or got and held[1 if shield else 0] + got >= OWN_BEST:
            break
    part = min(pays, Fraction(free) / weight) if weight > free else pays   # O1327: the weight cuts the doses, not the tier: a strong one weighs 7 percent more and heals far more
    return (int(hp * part), int(mp * part)), rows


STAGED_NAME = 'CENÁRIO MONTADO, não vale como Ato I'
# O1343: testers.py --staged NAME: Act I from the temple of its town with only the boss left. 'poor': the Mystic of run 52969945485 after its last purchase (15:12:46); 'stocked': the same
# bot with the bag of --own-boss 150, strong mana. tester_helper_core.lua H.STAGED gives the bag; what stands in both is compared by the test
STAGED_SETS = {'poor': {'level': 76, 'gold': 43, 'health': (7618, 96), 'mana': (7620, 20)}, 'stocked': {'level': 76, 'gold': 43, 'health': (7618, 37), 'mana': (7589, 113)},
               'geared': {'level': 76, 'gold': 43, 'health': (7618, 37), 'mana': (7589, 113)}}   # O1344: 'stocked' in the set of Act II (H.ACT_KITS), what a player is expected to have found by the end of Act I
STAGED_WORN = {'geared': [1988, 2457, 2643, 2647, 8902, 18411, 24741]}   # the ids of a scenario that does not wear what the run wore; the boots stay the kit's
STAGED_ML = 64   # the set-up would give 75 at level 76 (loadtest.class_stats). That bot began Act I at 46 and trained: 180,000 to 260,000 mana spent (its casts by their cost) make 63 to 66. An estimate: no log has it
# what that run recorded of the Mystic at level 76 (death record, 15:10:42): the client ids it wore, and its health and mana with the passive tree
STAGED_RUN = {'worn': [1988, 2175, 2461, 2643, 2649, 8819, 23719], 'health': 727, 'mana': 2454}
STAGED = [None]           # the name of the scenario of this run


def doses_left(bot):
    """[health, mana potions] of the last bag read (potion_stock) less those drunk since, None unread"""
    read, tally = getattr(bot, 'own_read', None), getattr(bot, 'tally', None) or {}
    return [max(0, read[i] - (tally.get('potion:' + line, 0) - read[i + 2])) for i, line in enumerate(('health', 'mana'))] if read else None


def staged_beat(bot, now, foes, end=None):
    """O1343: TC.stage_push for a bot of a staged scenario, its rows kept and logged; the first tile on the boss's floor is noted: the way there is behind it"""
    tally, top, at = getattr(bot, 'tally', None) or {}, getattr(bot, 'mana_max', None), getattr(bot, 'last_pos', None)
    mana = getattr(bot, 'mana', None)
    now_has = {'pos': list(at) if at else None, 'health': getattr(bot, 'health', None), 'mana': 100.0 * mana / top if mana is not None and top else None, 'doses': doses_left(bot),
               'flask': [tally.get('flask:health', 0), tally.get('flask:mana', 0)]}
    bot.stage_rec, row = TC.stage_push(getattr(bot, 'stage_rec', None), now, foes, getattr(bot, 'hits', None), now_has, end)
    log = getattr(getattr(bot, 'results', None), 'log', None)
    if at and getattr(bot, 'stage_floor', None) is None and at[2] == getattr(bot, 'stage_goal', None):
        bot.stage_floor = dict(now_has, level=getattr(bot, 'level', None))
        if callable(log):
            log(bot, 'do', 'staged: on the floor of the boss at %s, doses %s' % (at, now_has['doses']))
    if bot.stage_rec['open'] and not hasattr(bot, 'stage_body'):   # at its first fight the points of the tree are spent
        bot.stage_body = {'level': getattr(bot, 'level', None), 'health': getattr(bot, 'health_max', None), 'mana': top}
    if row:
        bot.__dict__.setdefault('stage_fights', []).append(row)
        if callable(log):
            log(bot, 'do', 'staged ' + TC.stage_line(row))


def staged_facts(bot, rows):
    """O1343: what the report tells of a staged bot; `rows`: its targets"""
    tree = getattr(bot, 'stage_tree', None) or {}
    boss = next((r for r in rows or () if r.get('kind') == 'boss'), {})
    return {'name': STAGED[0], 'given': (getattr(bot, 'supply', None) or {}).get('staged'), 'tree': [t for t in (tree.get('defense'), tree.get('damage')) if t],
            'body': getattr(bot, 'stage_body', None), 'floor': getattr(bot, 'stage_floor', None), 'boss': boss.get('result'), 'reason': boss.get('reason'), 'fights': list(getattr(bot, 'stage_fights', None) or [])}


def staged_fault(v):
    """why the helper did not stage the scenario as asked, or None"""
    want, got = STAGED_SETS.get(v.get('name')) or {}, v.get('given')
    if not isinstance(got, dict) or got.get('why'):
        return 'the helper did not stage it: %s' % ((got or {}).get('why') or 'nothing told')
    off = ['%s %s, not %s' % (k, got.get(k), w) for k, w in (('level', want.get('level')), ('gold', want.get('gold')), ('health', want['health'][1]), ('mana', want['mana'][1])) if got.get(k) != w]
    return 'staged otherwise: ' + ', '.join(off) if off else None


def staged_like(v):
    """the staged bot beside the one of the run it stands for: a line, 'UNLIKE THE RUN' ahead of it when a piece differs or its health or mana is more than a tenth off"""
    got, body, off = v.get('given') or {}, v.get('body') or {}, []
    want = STAGED_WORN.get(v.get('name'))
    if sorted(got.get('ids') or []) != (want or STAGED_RUN['worn']):
        off.append('it wears %s, %s %s' % (sorted(got.get('ids') or []), 'its set is' if want else 'the run', want or STAGED_RUN['worn']))
    for k in ('health', 'mana'):
        if not body.get(k):
            off.append('its maximum %s was not read' % k)
        elif abs(body[k] - STAGED_RUN[k]) > 0.1 * STAGED_RUN[k]:
            off.append('maximum %s %d, the run %d' % (k, body[k], STAGED_RUN[k]))
    return '%smaximum health %s, mana %s at level %s (the run: %d and %d at 76); magic level %s (the run: not recorded, about %d by its casts); armor and resistances: not recorded in the run, %s' % (
        'UNLIKE THE RUN: %s. ' % '; '.join(off) if off else '', body.get('health'), body.get('mana'), body.get('level'), STAGED_RUN['health'], STAGED_RUN['mana'], got.get('magic'), STAGED_ML,
        'other pieces on purpose: the set of the end of Act I (O1307), no unique; its book and wand add 3 to the magic level' if want else 'the same pieces')


def staged_text(v):
    """staged_facts as lines"""
    got, want = v.get('given') or {}, STAGED_SETS.get(v.get('name')) or {}
    names = {r[1]: r[2] for rows in POTION_TIERS.values() for r in rows}
    out = ['%s. Scenario %s: Act I from the town with every step before the boss marked as done; level %s, %s gold, %s %s, %s %s' % (
        STAGED_NAME, v.get('name'), got.get('level'), got.get('gold'), got.get('health'), names.get((want.get('health') or (0,))[0]), got.get('mana'), names.get((want.get('mana') or (0,))[0]))]
    if staged_fault(v):
        out.append('NOT AS PLANNED: ' + staged_fault(v))
    out.append('gear: ' + (', '.join(got.get('worn') or []) or 'not told'))
    out.append(staged_like(v))
    out.append('build: ' + ('; '.join(v.get('tree') or []) or 'not told'))
    floor = v.get('floor')
    out.append('result: %s; the boss: %s%s' % (
        'reached the floor of the boss at level %s with %s doses' % (floor.get('level'), ' + '.join(map(str, floor.get('doses') or ['?']))) if floor else 'did NOT reach the floor of the boss',
        v.get('boss') or 'not reached', ' (%s)' % v['reason'] if v.get('reason') else ''))
    return out + [TC.stage_line(r) for r in v.get('fights') or []]


REAL_CAP = [None]         # O1340: testers.py --real-cap: the share of the whole capacity a refill leaves free (0.3), None the test capacity and the full goals
FIT_HEALTH = 50           # O1340: the health potions a shield bot's refill keeps, however little fits; the rest of the room is mana's


def potion_whole(bot):
    """the whole capacity (hundredths of an oz) by the last stats packet, 0 before the first"""
    return ((getattr(bot, 'own_cap', None) or {}).get('now') or (0, 0))[1]


def potion_room(bot, free, counts):
    """O1340: the weight (hundredths of an oz) all potions may have: what is free and what the potions in the bag weigh, less the share kept free. None without the option or
    before the server told the capacity"""
    whole = potion_whole(bot)
    if REAL_CAP[0] is None or not whole or not isinstance(free, int):
        return None
    weigh = {r[1]: r[4] for rows in POTION_TIERS.values() for r in rows}
    return max(0, int(free + sum(n * weigh.get(i, 0) for i, n in counts.items()) - REAL_CAP[0] * whole))


def fit_goal(bot, health, mana):
    """O1340: (health, mana) of a refill cut to what fits (potion_room), unchanged without --real-cap. A shield bot keeps FIT_HEALTH, any other class cuts both lines alike"""
    room = getattr(bot, 'potion_room', None)
    if REAL_CAP[0] is None or room is None:
        return health, mana
    level = getattr(bot, 'level', None)
    wh, wm = potion_tier('health', level)[4], potion_tier('mana', level)[4]
    if health * wh + mana * wm <= room:
        return health, mana
    bot.fit_cut = True
    part = room / (health * wh + mana * wm)
    hp = min(health, max(FIT_HEALTH, int(health * part)), room // wh) if shield_bot(bot) else int(health * part)
    return hp, min(mana, max(0, room - hp * wh) // wm)


def low_marks(bot):
    """O1340: (health, mana) under which a hunt goes to the shop: GRIND_RESTOCK, or half of the last refill's goal when less than twice that fitted, never
    under POTION_RESERVE: a bag with no potion is low whatever fits"""
    goal = getattr(bot, 'fit_goal', None)
    if REAL_CAP[0] is None or not goal:
        return GRIND_RESTOCK
    return tuple(max(least, min(usual, g // 2)) for least, usual, g in zip(POTION_RESERVE, GRIND_RESTOCK, goal))


def real_cap_of(bot):
    """O1340: what the report tells of a run with --real-cap; None without the option"""
    if REAL_CAP[0] is None:
        return None
    return {'free': round(REAL_CAP[0] * 100), 'fit': list(getattr(bot, 'fit_goal', None) or []), 'cap': getattr(bot, 'own_cap', None), 'loot_left': getattr(bot, 'loot_left', 0),
            'no_room': getattr(bot, 'no_room', 0)}


def real_cap_text(v):
    """O1340: the line of a bot: whether it had the capacity of a player, and what kind of gold it played with"""
    if not v:
        return 'test capacity (about 18,000 oz, no player has it) and test gold.'
    fit = v.get('fit') or []
    return "a player's capacity, %d%% kept free at a refill; the gold is TEST gold. Last refill's goal: %s; refills the weight did not allow: %d. %s" % (
        v['free'], '%d health, %d mana' % tuple(fit) if len(fit) == 2 else 'no refill', v.get('no_room') or 0, cap_text(v.get('cap'), v.get('loot_left') or 0, False).rstrip())


CAP_LOW = 1000            # O1327: hundredths of an oz free under which a bot is told as full: three potions
LOOT_LEFT = 'Autoloot: no room or capacity'   # lootfilter.lua's line to the owner


def own_weight(bot, caps, now):
    """O1327: the free and whole capacity of every stats packet of a bot on its own gold: the last, the least free, and the seconds nearly full"""
    if not OWN_GOLD[0] and REAL_CAP[0] is None or not caps:
        return
    w = bot.__dict__.setdefault('own_cap', {'marks': [], 'least': caps[0], 'full': 0.0, 'cuts': 0, 'refused': 0})
    if w.get('since') is not None:
        w['full'] += now - w['since']
    w['since'] = now if caps[0] < CAP_LOW else None
    w['least'], w['now'] = min(w['least'], caps[0]), list(caps)


def own_mark(bot, when, origin=None):
    """O1327: the capacity at a moment the report asks for: it leaves for a target ('leaves', from `origin`: start_label), it stands before an act boss ('boss')"""
    w = getattr(bot, 'own_cap', None)
    if (OWN_GOLD[0] or REAL_CAP[0] is not None) and w:
        w['marks'].append([when] + w['now'] + [getattr(bot, 'level', None), origin])


def cap_text(w, left, own=True):
    """O1327: the capacity line of own_text; `own` False: without the purchases of own_potions"""
    def oz(m):
        return '%d of %d oz free' % (m[0] // 100, m[1] // 100)
    if not w or not w.get('now'):
        return 'Capacity: not told by the server. '
    rows = w.get('marks') or []
    left_at = [m for m in rows if m[0] == 'leaves']
    town = [m for m in left_at if 'in the temple' in (m[4] or '')][-1:]
    last = [m for m in left_at[-1:] if m not in town]   # the last departure of all, when it was not from a temple
    marks = ['%s %s (level %s)' % (name, oz(m[1:3]), m[3]) for name, m in
             [('last start from a temple, %s:' % m[4], m) for m in town] + [('last start, from %s:' % (m[4] or 'a tile not told'), m) for m in last]
             + [('before the boss', m) for m in [x for x in rows if x[0] == 'boss'][-1:]]]
    return 'Capacity: %s; least free %d oz, %d s under %d oz; kills with loot left for room or weight %d%s. ' % (
        ', '.join(marks + ['at the end ' + oz(w['now'])]), w['least'] // 100, w['full'], CAP_LOW // 100, left,
        '; purchases cut by the weight %d, refused %d' % (w['cuts'], w['refused']) if own else '')


def own_move(held, gold, dry, now, line, level=None):
    """restock_move on its own gold: 'trip' under OWN_LOW when the purse pays OWN_LOW doses, again only with OWN_GAIN more gold; else 'hunt', on the Everfull
    if need be. After OWN_RETRY it goes with less (own_poor before the first trip): a bot whose gold never gets there still sells its loot in town"""
    if held[line] >= OWN_LOW:
        return 'hunt'
    if dry and now - dry['at'] >= OWN_RETRY:
        return 'trip'
    pays = gold is None or sum(own_order(held, gold, math.inf, level, line == 1)[0]) >= OWN_LOW
    # O1327: more gold buys nothing for a bot whose weight cut the last order: only the time sends it again
    return 'trip' if pays and (not dry or not dry.get('full') and (gold or 0) - (dry.get('gold') or 0) >= OWN_GAIN) else 'hunt'


def own_paid(bot, held, dry, bar=None):
    """O1341: True when own_move sends a bot under OWN_LOW to the shop for its gold alone (OWN_LOW doses paid, OWN_GAIN more than at the last visit), never for
    the time gone by. The gold is the last read of the purse (testers.py own_flask, every 10 s). `bar`: the gold at a watch that led to no trip; OWN_GAIN more"""
    gold, line = getattr(bot, 'purse_now', None), own_line(bot)
    if gold is None or bar is not None and gold - bar < OWN_GAIN or held[line] >= OWN_LOW:
        return False
    return own_move(held, gold, dry, dry['at'] if dry else 0, line, getattr(bot, 'level', None)) == 'trip'


def own_poor(bot, move, held, dry, now):
    """O1315: own_move's 'hunt' of a bot that is low and too poor for the shop, with no trip behind it whose time would count: 'trip' after OWN_RETRY of that"""
    if move != 'hunt' or dry or held[own_line(bot)] >= OWN_LOW:
        bot.poor_since = None
        return move
    if getattr(bot, 'poor_since', None) is None:
        bot.poor_since = now
    if now - bot.poor_since < OWN_RETRY:
        return move
    bot.poor_since = None
    return 'trip'


def own_told(bot, told, gold=None):
    """one answer of the helper's T.purseTold: the balance and all that made it, of the same moment. The last one is the report's; never half of one and half of another"""
    if isinstance(told, dict) and not told.get('err'):
        bot.purse, bot.purse_now = told, told.get('gold', gold)
        seen = bot.__dict__.setdefault('cache_seen', set())   # O1341: one line in the log for each payment, whichever read brings it first
        for at, plus, left, level in (tuple(r) for r in told.get('cache') or []):
            if (at, plus, left) not in seen:
                seen.add((at, plus, left))
                trip_said(bot, 'Embercache paid %d gold at %s, level %s: %d gold now' % (plus, time.strftime('%H:%M:%S', time.localtime(at)), level, left))
    elif gold is not None and not getattr(bot, 'purse', None):
        bot.purse_now = gold


def own_stock(bot):
    """{hp, mp, gold} of the last own_told, the `end_stock` of a run on its own gold: the same read as own_books"""
    told = getattr(bot, 'purse', None) or {}
    return {k: told.get(k) for k in ('hp', 'mp', 'gold')} if 'gold' in told else None


def unique_line(name, cls, first):
    """the first unique of a run on its own gold (T.countKill) -> (line, good), or None while its kill has not come. Not good: the kill came and the piece is not in the hand"""
    first = first if isinstance(first, dict) else {}
    kills, need = first.get('kills') or 0, first.get('need') or 150
    if not first.get('id') and kills < need:
        return None
    good = bool(first.get('id') and first.get('worn') and first.get('kill') == need)
    text = '%s, %s, %s' % (name, cls, unique_text(first))
    text = re.sub(r"[^\w '.,:;()-]", '?', re.sub(':{2,}', ':', text))[:300]
    return ('bot unique: ' if good else 'bot unique FAIL: ') + text, good


def unique_text(first):
    """the first unique as the reports print it"""
    first = first or {}
    if first.get('id'):
        return 'first unique %s (item %s) at kill %s, minute %.1f, level %s, %s' % (
            first.get('name'), first['id'], first.get('kill'), (first.get('secs') or 0) / 60, first.get('level'), 'in the hand' if first.get('worn') else 'NOT in the hand: %s' % first.get('why'))
    kills, need = first.get('kills') or 0, first.get('need') or 150
    if kills < need:
        return 'first unique not yet: %d of %d kills' % (kills, need)
    return 'NO first unique after %d of %d kills: %s' % (kills, need, first.get('why') or 'the helper gave none')


def own_note(bot, held, gold, now):
    """the times without a potion and without the gold for one: bot.broke = [{'at', 'until', 'level', 'gold'}], from one bag read to the next"""
    rows = bot.__dict__.setdefault('broke', [])
    out = sum(held) == 0 and gold is not None and gold < POTION_TIERS['health'][0][3]
    if out and (not rows or rows[-1]['until'] is not None):
        rows.append({'at': round(now), 'until': None, 'level': getattr(bot, 'level', None), 'gold': gold})
    elif not out and rows and rows[-1]['until'] is None:
        rows[-1]['until'] = round(now)


def flasks_unread(b):
    """why the count of the Everfull flasks in own_books' record proves nothing, or None: the helper says so, or its list lacks one of the two of tier 1. A statement
    without the fields at all is `lacks`"""
    if any(k in (b.get('lacks') or []) for k in ('flasks', 'flask_ok')):
        return None
    if b.get('flask_ok') is not True:
        return b.get('flask_why') or 'the helper gave no reason'
    lost = [kind for kind in ('health', 'mana') if not any(r[1] == kind and r[2] == 1 and r[3] >= 1 for r in b.get('flasks') or [])]
    return 'no %s flask of tier 1 in the list' % ' and no '.join(lost) if lost else None


def own_half(bot):
    """what the last purse read of the bot lacks to be a whole and measured statement, or None"""
    b = own_books(bot) or {'lacks': list(OWN_NEEDS)}
    return 'no ' + ', '.join(b['lacks']) if b['lacks'] else flasks_unread(b)


def own_keep(bot, before):
    """a later read never takes back what an earlier one proved: the rows of `odd` and `flask_odd` of `before` that the last read does not have. A row of `odd` is one
    entry that can grow: the larger count of the two"""
    purse = getattr(bot, 'purse', None)
    if not isinstance(purse, dict) or not isinstance(before, dict) or purse is before:
        return
    for key, name in (('odd', lambda r: (r[0], r[2], r[3])), ('flask_odd', lambda r: (r[0], r[4], r[5]))):
        rows = {name(r): list(r) for r in purse.get(key) or []}
        for r in before.get(key) or []:
            n = 1 if key == 'odd' else 3
            row = rows.setdefault(name(r), list(r))
            row[n] = max(row[n], r[n])
        if key in purse or rows:
            purse[key] = list(rows.values())


def own_faults(v):
    """why a bot of a story run (`story_fold`'s record) did not pass on what a player has: gold or potions from nowhere, a last-resort flee"""
    b = v.get('own_gold')
    if not isinstance(b, dict) or not b or b.get('missing'):   # a bot whose helper never answered proves nothing: no pass
        return ['purse statement missing: the helper never told its gold and potions (extrato ausente)'] if OWN_GOLD[0] or isinstance(b, dict) and b.get('missing') else []
    out = []
    if b.get('lacks'):
        out.append('purse statement incomplete: no %s (extrato incompleto)' % ', '.join(b['lacks']))
    if not b.get('final'):
        out.append('last purse read missing: the statement stops at %s, before the end of the walk (extrato ausente: sem leitura final)' % (
            time.strftime('%H:%M:%S', time.localtime(b['at'])) if b.get('at') else 'an unknown time'))
    out += ['%s %s with no source in the game (%s)' % (format(sum(r[1] for r in rows), ','), 'gold' if what == 'gold' else what + ' potions', ', '.join(
        '%d at level %s, minute %.1f' % (r[1], r[3], r[2] / 60) for r in rows[:4])) for what in ('health', 'mana', 'gold')
        for rows in [[r for r in b.get('odd') or [] if r[0] == what]] if rows]
    why = flasks_unread(b)
    if why:
        out.append('Everfull flasks not measured: %s (frascos sem medida)' % why)
    out += ['%d Everfull flask(s) more than the two of tier 1: item %s, %s, tier %s, at level %s, minute %.1f' % (n, i, kind, tier, lv, at / 60)
            for i, kind, tier, n, at, lv in b.get('flask_odd') or []]
    if b.get('flees'):
        out.append('finished with an emergency exit: %d last-resort flee(s) by the helper, which no player has' % b['flees'])
    return out


OWN_NEEDS = ('start', 'gold', 'hp', 'mp', 'at', 'by', 'came', 'went', 'odd', 'gone', 'flasks', 'flask_odd', 'flask_ok')   # what T.purseTold always tells: without one of them the statement is half a statement
OWN_LIMIT = ('What the count cannot see: potions or gold that come in and go out in the same amount within one second, both without a script (a pick-up and a drop by hand); '
             'and other items, which nobody counts')
OWN_GROUND = 'Limit: Legendary, Divine, unique, set and card drops fly to the ground, and the bot leaves them there; a player would take them'
NPC_LEDGER = ('loot_buyer', 'modules')   # the scripts of the NPCs' trade windows; the bot buys nothing but potions there


def own_books(bot):
    """the purse of the run: {'start', 'loot', 'sales', 'stages', 'act', 'cache', 'goals', 'other', 'potions', 'gear', 'costs', 'left', 'flask', 'broke', 'names', 'filter'}. The scripts' gold is
    counted on the server (tester_helper.lua T.purseOpen), the NPCs' too (`loot_buyer`, and `modules`: the trade window of every other NPC); only without those
    rows the bot's two purse reads at the counter stand for them, never both. The loot's coins are what no line explains, `auto` those the autoloot counted"""
    purse = getattr(bot, 'purse', None)
    if not isinstance(purse, dict):
        return None
    npc = getattr(bot, 'own_npc', None) or {}
    out = {'final': bool(getattr(bot, 'own_final', False)), 'lacks': [k for k in OWN_NEEDS if k not in purse], 'went': [list(r) for r in purse.get('went') or []], 'gone': dict(purse.get('gone') or {}),
           'start': purse.get('start') or 0, 'act': 0, 'stages': 0, 'cache': 0, 'goals': 0, 'other': 0, 'gear': 0, 'costs': 0, 'names': [], 'sales': npc.get('sales', 0),
           'dear': [list(r) for r in npc.get('dear', ())], 'potions': npc.get('potions', 0), 'doses': npc.get('doses', [0, 0]), 'left': getattr(bot, 'purse_now', None) or 0,
           'at': purse.get('at'), 'after_death': bool(getattr(bot, 'own_dead_read', False)), 'unique': purse.get('first'), 'filter': 'autoloot' if OWN_LOOT[0] else 'default', 'flask': purse.get('flask') or {}, 'bought': purse.get('bought') or {}, 'odd': [list(r) for r in purse.get('odd') or []],
           'flasks': [list(r) for r in purse.get('flasks') or []], 'flask_odd': [list(r) for r in purse.get('flask_odd') or []], 'flask_ok': purse.get('flask_ok'), 'flask_why': purse.get('flask_why'),
           'refused': purse.get('refused') or {}, 'flees': max(purse.get('flees') or 0, getattr(bot, 'own_flees', 0)), 'flees_noted': getattr(bot, 'own_noted', 0), 'flees_skipped': getattr(bot, 'own_skipped', 0),
           'cache_at': [list(r) for r in purse['cache']] if 'cache' in purse else None,
           'worn': own_gear(purse), 'cap': getattr(bot, 'own_cap', None), 'loot_left': getattr(bot, 'loot_left', 0), 'capped': [dict(r) for r in getattr(bot, 'own_capped', None) or []],
           'came': [list(r) for r in purse.get('came') or []], 'broke': [dict(b) for b in getattr(bot, 'broke', None) or []]}
    auto, seen, npc_gold = 0, set(), {'sales': 0, 'potions': 0}
    for name, plus, minus in purse.get('by') or []:
        if name in ('autoloot', 'autosell'):
            auto += plus if name == 'autoloot' else 0
            npc_gold['sales'] += plus if name == 'autosell' else 0
            continue
        if name in NPC_LEDGER:
            seen.add('sales' if plus else None), seen.add('potions' if minus else None)
            npc_gold['sales'] += plus
            npc_gold['potions'] += minus
            continue
        kind = {'campaign': 'act', 'campaign_steps': 'stages', 'embercache': 'cache', 'goals': 'goals', 'gamble': 'gear'}.get(name)
        if kind in ('act', 'stages', 'cache', 'goals'):
            out[kind] += plus
        elif plus:
            out['other'] += plus
            out['names'].append('%s +%d' % (name, plus))
        if minus and kind == 'gear':
            out['gear'] += minus
        elif minus:
            out['costs'] += minus
            out['names'].append('%s -%d' % (name, minus))
    out['sales'] = npc_gold['sales'] + (0 if 'sales' in seen else out['sales'])
    out['potions'] = npc_gold['potions'] if 'potions' in seen else out['potions']
    known = out['start'] + out['sales'] + out['act'] + out['stages'] + out['cache'] + out['goals'] + out['other'] - out['potions'] - out['gear'] - out['costs']
    out['loot'] = out['left'] - known
    out['auto'] = auto
    return out


def cache_text(b):
    """O1341: the payments of the Embercache behind its sum, each with its time; '' for a helper that tells none"""
    rows = b.get('cache_at')
    if rows is None or not b.get('cache'):
        return ''
    rest = b['cache'] - sum(r[1] for r in rows)
    return ' (%s)' % '; '.join(['%d at %s, level %s, %d after it' % (plus, time.strftime('%H:%M:%S', time.localtime(at)), level, left) for at, plus, left, level in rows]
                               + ['%d with no time' % rest] * (rest > 0) + ['no time for all of the sum: it is %d less than these payments' % -rest] * (rest < 0))


START_GEAR = 'roupa inicial; mais fraco que um jogador comum'


def own_gear(purse):
    """O1344: what a bot on its own gold wore at the last read, {'worn': [names], 'start': True when it is what it began Act I with, the first unique aside}; None untold"""
    worn, wore = purse.get('worn'), purse.get('wore')
    if not worn or not wore:
        return None
    began = {r[0] for r in wore} | {(purse.get('first') or {}).get('id')}
    return {'worn': [r[1] for r in worn], 'start': STAGED[0] not in STAGED_WORN and all(r[0] in began for r in worn)}


def gear_text(g):
    """own_gear as the reports print it"""
    return '%s%s' % (', '.join(g['worn']), ' (%s)' % START_GEAR if g.get('start') else '') if g else 'not told by the helper'


def own_text(b):
    """own_books as the reports print it"""
    if b.get('missing'):
        return 'NOT PASSED on what a player has: %s.' % own_faults({'own_gold': b})[0]
    flask, bought, doses = b.get('flask') or {}, b.get('bought') or {}, b.get('doses') or [0, 0]
    rows = b.get('broke') or []
    broke = '%d time(s) without a potion and without gold' % len(rows) + ''.join(
        '; level %s%s' % (r.get('level'), ', %d s' % (r['until'] - r['at']) if r.get('until') is not None else ', to the end') for r in rows[:6])
    auto = ' (the autoloot counted %d)' % b['auto'] if b.get('auto') and b['auto'] != b['loot'] else ''
    capped = ''.join('No more trips to the shop on the way to %s after %d: low at level %s with %s gold, it went on with what it held. ' % (
        r.get('key'), r.get('trips'), r.get('level'), r.get('gold')) for r in b.get('capped') or [])   # O1341
    lock = 'Worn at the end: %s. ' % gear_text(b.get('worn')) + capped + 'Potions by source: %s. Potions out by script, drinks apart: %s. Out with no script seen: %s. Helper commands refused: %s. Last-resort flees: %d done, %d noted and not done (%d more beats of it within 30 s of a note). %s' % (
        ', '.join('%d %s from %s' % (n, line, src) for line, src, n in sorted(b.get('came') or [])) or 'none',
        ', '.join('%d %s to %s' % (n, line, src) for line, src, n in sorted(b.get('went') or [])) or 'none', ', '.join('%d %s' % (n, what) for what, n in sorted((b.get('gone') or {}).items())) or 'none',
        ', '.join('%s %d' % r for r in sorted((b.get('refused') or {}).items())) or 'none',
        b.get('flees') or 0, b.get('flees_noted') or 0, b.get('flees_skipped') or 0, ''.join('NOT PASSED on what a player has: %s. ' % w for w in own_faults({'own_gold': b})))
    return ('loot filter: %s; start %d, coins looted %d%s, loot sold %d, stage rewards %d, act reward %d, Embercache %d%s, goals %d, other income %d; potions %d (%d health, %d mana doses), gear %d, other costs %d; '
            'left %d%s%s. Everfull drinks: %d health, %d mana; bought potions drunk: %d health, %d mana (counted by the server). Everfull flasks carried: %s. %s. %sPieces sold for more than 5,000: %s. %s') % (
        'Autoloot for every item, set by the bot' if b.get('filter') == 'autoloot' else "the game's default", b['start'], b['loot'], auto, b['sales'], b['stages'], b['act'], b['cache'], cache_text(b), b['goals'], b['other'], b['potions'], doses[0], doses[1], b['gear'], b['costs'], b['left'],
        ' (%s)' % ', '.join(b['names']) if b.get('names') else '',
        ' (balance and ledger read together at %s%s)' % (time.strftime('%H:%M:%S', time.localtime(b['at'])), ', after the last death' if b.get('after_death') else '') if b.get('at') else '', flask.get('health', 0), flask.get('mana', 0), bought.get('health', 0), bought.get('mana', 0), ', '.join('%d of item %s (%s, tier %s)' % (n, i, kind, tier) for i, kind, tier, n in b.get('flasks') or []) or ('not measured' if flasks_unread(b) or 'flask_ok' in (b.get('lacks') or []) else 'none'), broke, unique_text(b['unique']).replace('first', 'First', 1) + '. ' if b.get('unique') else '',
        ', '.join('%s (%s, item level %d) %d' % tuple(r) for r in b.get('dear') or []) or 'none', OWN_GROUND + '. ' + OWN_LIMIT + '. ' + cap_text(b.get('cap'), b.get('loot_left') or 0) + lock.strip())


async def own_potions(io, ex, state, shop, record):
    """camp_potions on its own gold: the Loot Buyer first, then one order of own_order. Only the bag read back counts as bought"""
    bot = bot_of(io)
    books = bot.__dict__.setdefault('own_npc', {'sales': 0, 'potions': 0, 'doses': [0, 0]})

    async def stock(stage):
        got = await hunt_stock(io, record, stage)
        left = gold_of(record.get(stage + '_bag'))
        if left is not None:
            record['gold_left'] = left
        return got, left

    held, _ = await stock('before')
    record['before'], record['own_line'] = held, own_line(bot)
    if not held:
        return 'foot'
    if shop.get('buyer') and io.alive():
        how = await npc_leg(io, ex, state, shop['buyer'])
        if how == 'foot' and io.alive():
            _, was = await stock('buyer')
            dear = list(getattr(bot, 'own_dear', None) or [])
            sale = await at_counter(io, shop['buyer']['n'], order=(0, 0))
            record['buyer_window'] = bool(sale and sale.get('window'))
            _, now = await stock('sale')
            if None not in (was, now):
                books['sales'] += max(0, now - was)
                for piece in getattr(bot, 'own_dear', None) or []:   # still in the bag: not sold
                    if piece in dear:
                        dear.remove(piece)
                if now > was:
                    books.setdefault('dear', []).extend(dear)
        elif how not in ('no path', 'far', 'stuck'):
            return 'loot buyer ' + how
    how = await npc_leg(io, ex, state, shop)
    if how != 'foot':
        return 'apothecary ' + how
    held, gold = await stock('shop')
    if held and io.alive() and not getattr(bot, 'boss_dead', None):
        record['at_shop'] = record['after'] = held
        bag = record.get('shop_bag') or {}
        boss = OWN_BOSS[0] if str(state.get('current') or '').endswith(':boss') else 0
        have = (story_health(bot, held[0]), held[1]) if boss and melee_bot(bot) else held   # O1326: plain potions are no stock of a Warrior of level 80
        order, rows = own_order(have, gold or 0, bag.get('free') or 0, getattr(bot, 'level', None), shield_bot(bot), boss)
        record['requested'], record['potions'] = order, [rows[0][2], rows[1][2]]
        weighed = bot.__dict__.get('own_cap') or {}
        wish = own_order(have, gold or 0, math.inf, getattr(bot, 'level', None), shield_bot(bot), boss)[0]
        if sum(order) < sum(wish):   # O1327: it buys what fits, and the report says what the weight took
            record['cap_cut'] = [sum(wish), sum(order)]
            weighed['cuts'] = weighed.get('cuts', 0) + 1
        try:
            for _ in range(OWN_TRIES):
                if not any(order) or not bag.get('slots') or not io.alive() or getattr(bot, 'boss_dead', None):
                    break
                result = await at_counter(io, shop['n'], order=order, names=(rows[0][2], rows[1][2]))
                record['window'] = bool(result and result.get('window'))
                after, left = await stock('after')
                if after:
                    record['after'] = after
                    if None not in (gold, left):
                        books['potions'] += max(0, gold - left)
                        books['doses'] = [n + max(0, a - h) for n, a, h in zip(books['doses'], after, held)]
                if not record['window'] or not after or tuple(after) != tuple(held):
                    break
                # O1327: the window was open and nothing came: the shop refuses a whole order over the weight. Once more with half, then never again this trip
                record['refused'] = record.get('refused', 0) + 1
                weighed['refused'] = weighed.get('refused', 0) + 1
                order = tuple(n // 2 for n in order)
        finally:   # O1341: here and not in the callers: a preparation, a recovery and a trip that a death cuts short after the purchase count too
            visit_note(state, record, io.now())
        await io.helper('info', 'info', ANSWER)   # the bag's potions again, or the Everfull
    return 'foot'


def load_seen(bot, gold):
    """O1340: (gold, level, free capacity, whole capacity) at the last read: the same after a refill the weight did not allow, the next one would bring nothing either"""
    return gold, getattr(bot, 'level', None), getattr(bot, 'free_seen', None), potion_whole(bot)


def restock_low(held, bot=None):
    low = low_marks(bot)
    return held[0] < low[0] or held[1] < low[1]


def restock_move(held, gold, dry, now, level, shield, bot=None):
    """what a hunting bot does about its potions: 'hunt', 'trip' (to the act's apothecary), or the line that ends the step: 'health',
    'shield'. `dry`: None, or the last trip that left it under GRIND_RESTOCK (dry_after)"""
    if OWN_GOLD[0]:
        return own_move(held, gold, dry, now, 1 if shield else 0, level)
    if not restock_low(held, bot):
        return 'hunt'
    if not dry:
        return 'trip'
    if REAL_CAP[0] is not None and dry.get('full'):   # O1340: the weight left no room: the clock opens another trip only when something changed since, RESTOCK_TRIES in all
        if dry.get('none', 0) < RESTOCK_TRIES and now - dry['at'] >= RESTOCK_RETRY and load_seen(bot, gold) != dry.get('seen'):
            return 'trip'
        return 'health' if held[0] < POTION_RESERVE[0] else 'shield' if shield and held[1] < POTION_RESERVE[1] else 'hunt'
    under = held[0] < GRIND_HEALTH_FLOOR or (shield and held[1] < GRIND_POTION_FLOOR)
    price = POTION_TIERS['mana'][0][3] if under else potion_tier('mana', level)[3]
    if gold is not None and dry.get('gold') is not None and gold - dry['gold'] >= RESTOCK_POTIONS * price:
        return 'trip'
    if under and (now - dry['at'] >= RESTOCK_RETRY or 0 < dry.get('failed', 0) < RESTOCK_TRIES):
        return 'trip'
    if held[0] < POTION_RESERVE[0]:
        return 'health'
    if shield and held[1] < POTION_RESERVE[1]:
        return 'shield'
    return 'hunt'


def good_stock(bot, held, dry=None):
    """the bag a hunting melee class decides by: its health potions are those of its level's tier (story_health). The Warrior of run 52625624406 drank the
    supreme ones first and fought on with the setup's 100 plain ones, 374 health a second against 1,306, while the count still read 94. `dry`: the last
    trip could not buy them, so what it holds counts as before"""
    if not held or dry or OWN_GOLD[0] or not melee_bot(bot):
        return held
    return (story_health(bot, held[0]),) + tuple(held[1:])


def hunt_move(bot, held, gold, dry, now, level):
    """restock_move by good_stock. A dry bot that has earned RESTOCK_POTIONS potions of its tier since goes again, however many weaker ones it holds"""
    move = restock_move(good_stock(bot, held, dry), gold, dry, now, level, shield_bot(bot), bot)
    if OWN_GOLD[0]:
        return own_poor(bot, move, held, dry, now)
    if move == 'hunt' and dry and not dry.get('full') and good_stock(bot, held) != held and restock_low(good_stock(bot, held), bot) and gold is not None \
            and dry.get('gold') is not None and gold - dry['gold'] >= RESTOCK_POTIONS * potion_tier('health', level)[3]:
        return 'trip'
    return move


def leave_at(bot):
    """O1300: the health potions at which a hunting bot goes for more: a melee class by what it drinks (TC.leave_floor), the others GRIND_HEALTH_FLOOR"""
    if not melee_bot(bot):
        return GRIND_HEALTH_FLOOR
    return TC.leave_floor(getattr(bot, 'drinks', None), time.monotonic(), GRIND_HEALTH_FLOOR)


def stage_need(state):
    """O1300: the health potions a melee class sets out with for its next target: what the last zone cost it, at most what the shop trip fills to. 0 unknown"""
    return min(MELEE_POTIONS[0], (state.get('stage_drunk') or {}).get('potions') or 0)


def melee_short(state, t, bot, held, departure=False):
    """O1300: why a melee class goes to the shop now: 'leave' (leave_at: it still gets out of the pack), 'stage' (at a departure, stage_need is not covered
    and the trip brings ROAD_GAIN), None. The Warrior of 2026-12-29 went on to the Minas with 24 potions and fled 29 s later"""
    if OWN_GOLD[0] or not held or not melee_bot(bot) or t.get('act_index') != MANA_TRIP_ACT or state.get('short_off'):
        return None
    if held[0] < leave_at(bot):
        return 'leave'
    if departure and held[0] < stage_need(state) and MELEE_POTIONS[0] - held[0] >= ROAD_GAIN:
        return 'stage'
    return None


def short_trip(state, short, held, after):
    """after a trip of melee_short: one that brought under ROAD_GAIN (no gold, no room) is the last of its kind, else the bot would walk to and fro"""
    if short and (not after or after[0] - held[0] < ROAD_GAIN):
        state['short_off'] = True


def restock_failed(trip, bot=None):
    """True when a trip to town left the bag under GRIND_RESTOCK with the gold of RESTOCK_POTIONS plain potions in hand: the purchase
    failed. An order of nothing is no failure: the bag had no room or capacity for more"""
    after = trip.get('after') or trip.get('before')
    if OWN_GOLD[0] or after and not restock_low(after, bot) or not any(trip.get('requested') or (1,)):
        return False
    return (trip.get('gold_left') or 0) >= RESTOCK_POTIONS * POTION_TIERS['mana'][0][3]


def dry_after(trip, now, dry=None, bot=None):
    """the `dry` record of a trip to town, {'gold', 'at', 'failed'}: None when it filled the bag to GRIND_RESTOCK. `dry`: the record
    before it; `failed`: the trips in a row whose purchase failed. `bot`: a melee class counts good_stock"""
    after = good_stock(bot, trip.get('after') or trip.get('before'))
    if after and (after[trip.get('own_line', 0)] >= OWN_LOW if OWN_GOLD[0] else not restock_low(after, bot)):   # O1308: its purchases are small, a hundred is a full trip
        return None
    out = {'gold': trip.get('gold_left'), 'at': now, 'failed': (dry or {}).get('failed', 0) + 1 if restock_failed(trip, bot) else 0}
    if trip.get('no_room'):   # O1340: the weight allows no potion: a failed purchase, and more trips would bring no more
        out.update(failed=RESTOCK_TRIES, full=True, none=(dry or {}).get('none', 0) + 1, seen=load_seen(bot, trip.get('gold_left')))
    if OWN_GOLD[0] and (trip.get('cap_cut') or trip.get('refused')):
        out['full'] = True   # O1327
    return out


def visit_note(state, trip, now):
    """O1341: the last visit to the shop on own gold (own_potions), kept when it filled the bag to OWN_LOW too (dry_after forgets that one): road_dry"""
    after, line = trip.get('after') or trip.get('before'), trip.get('own_line', 0)
    if after:
        state['visit'] = {'gold': trip.get('gold_left'), 'at': now, 'doses': after[line], 'full': bool(trip.get('cap_cut') or trip.get('refused'))}


def road_dry(state, left):
    """O1341: the `dry` by which the way to a boss decides with `left` doses, the same for a bot that began it under OWN_LOW and for one that comes under it there. After a visit
    that left OWN_LOW or more, or that no `dry` tells of (a preparation): None when another can bring more (OWN_GAIN stayed in the purse, and the weight, if it cut the order, has let go of OWN_LOW doses), else its record"""
    dry, v = state.get('dry'), state.get('visit')
    if not v or dry and dry['at'] >= v['at']:
        return dry
    poor = v['doses'] < OWN_LOW
    full = v['full'] and (poor or v['doses'] - left < OWN_LOW)
    return None if not full and not poor and (v['gold'] or 0) >= OWN_GAIN else {'gold': v['gold'], 'at': v['at'], 'failed': 0, 'full': full}


def recovery_dry(state, trip, now):
    """O1311: on its own gold the shop visit after a death counts as a trip: with too little gold for OWN_LOW doses the bot hunts on, on the Everfull,
    and does not go straight back to town for nothing (local proof 2026-12-30: 18 doses, 31 gold left, a walk to the hunt and back at once)"""
    if OWN_GOLD[0] and (trip.get('after') or trip.get('before')):
        state['dry'] = dry_after(trip, now, state.get('dry'))


def hunt_shop(shop, state, bot):
    """A refill uses the whole act target and only visits the Gambler when due."""
    trip_shop = dict(shop)
    trip_shop.pop('enough', None)
    if not gear_due(shop, state, bot):
        trip_shop.pop('gambler', None)
    return trip_shop


def trip_mana(here, shop, rate=None):
    """the mana potions one way to the shop costs a shield bot, None when either place is unknown. In a straight line: the A* over the
    continent takes seconds and the rate was measured in line, so a long detour or a denser road costs more than this"""
    if not here or not isinstance(shop.get('x'), int) or not isinstance(shop.get('y'), int):
        return None
    if shop.get('portal'):
        return PORTAL_MANA
    return math.ceil(math.hypot(here[0] - shop['x'], here[1] - shop['y']) * shop.get('way', 1) * (rate or MANA_PER_TILE))


def shield_first(shop, bot):
    """Act I's shop and a shield bot: the mana reserve comes before the stronger tiers and the gear budget"""
    return bool(shop.get('shield_reserve')) and not shop.get('prologue') and shield_bot(bot)


def gear_far(t, here, shop):
    """O1266: True in MANA_TRIP_ACT when the first Gambler visit is left to the next refill: the shop is over GEAR_FAR tiles away in line. The
    Ranger of the local run of 2026-12-28 left the Vilas Dizimadas at level 49 with about 700 mana potions and was an hour on the road for it"""
    return bool(not shop.get('portal') and t.get('act_index') == MANA_TRIP_ACT and here and isinstance(shop.get('x'), int) and isinstance(shop.get('y'), int)
                and math.hypot(here[0] - shop['x'], here[1] - shop['y']) > GEAR_FAR)


def trip_gain(held, bag, shop, cost):
    """the mana potions a shield bot would hold back at the hunt after a trip to the shop, over what it holds now: what is left at the
    counter plus the plain ones its gold (GEAR_KEEP and the basic health refill apart), capacity and slots take, less the way back"""
    left = held[1] - cost
    plain, health = POTION_TIERS['mana'][0], POTION_TIERS['health'][0]
    base = max(0, 100 - held[0])
    room = min(((gold_of(bag) or 0) - GEAR_KEEP - base * health[3]) // plain[3],
               ((bag.get('free') or 0) + cost * plain[4] - base * health[4]) // plain[4], (bag.get('slots') or 0) * 100)
    goal = max(shop.get('mana_target', 0), shop.get('shield_reserve', 0))
    return min(goal, left + max(0, room)) - cost - held[1]


def trip_need(cost):
    """the mana potions a shield bot must hold to set out on a way that costs `cost`"""
    return cost + min(cost, TRIP_MARGIN)


def trip_level(held, bag, shop, cost):
    """the most mana potions at which a hunting shield bot leaves for the shop: within TRIP_LEAD of trip_need and with a trip_gain of
    RESTOCK_POTIONS. None when no count it can set out with gains that"""
    need = trip_need(cost)
    return next((n for n in range(need + TRIP_LEAD, need - 1, -1) if trip_gain((held[0], n), bag, shop, cost) >= RESTOCK_POTIONS), None)


def trip_plan(held, bag, here, shop):
    """(cost, level) of a trip to the shop: by MANA_PER_TILE_WORST while that pays (trip_level) and the bag still covers it, else by
    MANA_PER_TILE"""
    for rate in (MANA_PER_TILE_WORST, MANA_PER_TILE):
        cost = trip_mana(here, shop, rate)
        level = trip_level(held, bag or {}, shop, cost) if cost is not None else None
        if level is not None and held[1] >= trip_need(cost):
            break
    return cost, level


def far_trip(state, t, bot, here, shop, held, bag, record, mark):
    """True when a hunt in MANA_TRIP_ACT is to leave for the shop now, while the mana still pays for the way. GRIND_RESTOCK alone never
    did: over about 170 tiles from the shop its 100 doses are fewer than the way costs. `mark` (kind, count): the credited kills or the
    level; a trip needs more than at the last one, and TRIP_MAX end them. Else state['trip_floor'] is the floor of the next leg's watch"""
    state['trip_floor'] = None
    if OWN_GOLD[0]:
        return False
    cost, level = trip_plan(held, bag, here, shop) if t.get('act_index') == MANA_TRIP_ACT and shield_bot(bot) else (None, None)
    if level is None:
        return False
    trips = state.setdefault('far_trips', {}).setdefault('%s:%s' % (t['key'], mark[0]), [])
    road = len(state.get('road_trips', {}).get(t['key'], ()))
    if len(trips) + road >= TRIP_MAX or trips and not (mark[1] or 0) > (trips[-1] or 0):
        if held[1] <= level:
            record['trip_refused'] = {'held': held[1], 'trips': len(trips), mark[0]: mark[1]}
        return False
    if held[1] > level:
        state['trip_floor'] = level + 1
        return False
    if held[1] < trip_need(cost) and not shop.get('portal'):
        return False
    trips.append(mark[1])
    record.setdefault('far_trips', []).append({'held': held[1], 'cost': cost, 'gain': trip_gain(held, bag or {}, shop, cost), mark[0]: mark[1]})
    return True


def melee_bot(bot):
    return hasattr(bot, 'mana_role') and bot.mana_role() == 'melee'


def road_rest(t, here, line):
    """the potions of `line` the rest of the way to the target may cost at the worst rate, with what the target itself asks for"""
    end = BOSS_SUPPLIES if t['kind'] == 'boss' else GRIND_RESTOCK
    return math.ceil(math.hypot(here[0] - t['x'], here[1] - t['y']) * ROAD_RATES[line][-1]) + end[line == 'mana']


def road_goal(t, bot, shop):
    """the health potions a melee class leaves the shop with for the way to `t` (bag_goal): a bag that does not reach the target turns back again"""
    if not melee_bot(bot) or t.get('act_index') != MANA_TRIP_ACT or not isinstance(shop.get('x'), int):
        return 0
    return min(ROAD_HEALTH_MAX, math.ceil(road_rest(t, (shop['x'], shop['y']), 'health') / 100) * 100)


def road_gain(line, held, bag, goal, cost):
    """trip_gain for either line: the potions held back at the same spot after a trip, over those held now. `bag` None: gold and room for all"""
    row, basic = POTION_TIERS[line][0], POTION_TIERS['health'][0]
    left = held[line == 'mana'] - cost
    room = goal
    if bag is not None:
        base = max(0, 100 - held[0]) if line == 'mana' else 0
        room = min(((gold_of(bag) or 0) - GEAR_KEEP - base * basic[3]) // row[3], ((bag.get('free') or 0) - base * basic[4]) // row[4],
                   (bag.get('slots') or 0) * 100)
    return min(goal, left + max(0, room)) - cost - held[line == 'mana']


def road_low(t, bot, here, shop, held, bag=None):
    """(line, cost of the way to the shop, gain) when the bot on its way to `t` is to buy now, else None: what it holds does not cover the rest of the way
    (road_rest), it still covers the way to the shop, and the purchase is worth it (ROAD_GAIN). Health for a melee class; mana and
    health for a shield bot, whose health potions are only drunk with an empty shield: they have no rate, only GRIND_RESTOCK"""
    if OWN_GOLD[0] or not here or not shop or not isinstance(shop.get('x'), int) or not isinstance(shop.get('y'), int):
        return None
    home = math.hypot(here[0] - shop['x'], here[1] - shop['y']) * shop.get('way', 1)
    shield = shield_bot(bot)
    if not shield and not melee_bot(bot):
        return None
    line = 'mana' if shield else 'health'
    have = held[line == 'mana']
    goal = max(shop.get('mana_target', 0), shop.get('shield_reserve', 0)) if shield else max(MELEE_POTIONS[0], road_goal(t, bot, shop))
    if have < road_rest(t, here, line):
        for rate in reversed(ROAD_RATES[line]):   # the worst rate wherever such a trip still pays, as trip_plan
            cost = (PORTAL_MANA if shield else PORTAL_HEALTH) if shop.get('portal') else math.ceil(home * rate)
            gain = road_gain(line, held, bag, goal, cost)
            if (shop.get('portal') or trip_need(cost) <= have) and have <= trip_need(cost) + TRIP_LEAD and gain >= ROAD_GAIN:
                return line, cost, gain
    if shield and held[0] < GRIND_RESTOCK[0] and (shop.get('portal') or held[1] >= trip_need(math.ceil(home * MANA_PER_TILE))):
        gain = road_gain('health', held, bag, 100, 0)
        if gain >= ROAD_GAIN:
            return 'health', 0, gain
    return None


def road_watch(io, t, shop, held, asked=None, state=None):
    """road_low as a call for the walk (io.trip_watch), from the bag read less the potions drunk since. It takes the gold for granted: the bag of the
    departure does not know what the hunts on the way paid. `asked`: the count at a trip refused; it asks again RESTOCK_POTIONS later"""
    bot = bot_of(io)
    if not held or not shop or shop.get('prologue') or t.get('act_index') != MANA_TRIP_ACT:
        return None
    drunk = lambda: tuple((getattr(bot, 'tally', None) or {}).get('potion:' + k, 0) for k in ('health', 'mana'))
    sent = drunk()

    def low():
        now = drunk()
        left = tuple(max(0, h - (n - s)) for h, n, s in zip(held, now, sent))
        if asked and all(n > a - RESTOCK_POTIONS for n, a in zip(left, asked)):
            return False
        here = getattr(bot, 'last_pos', None)
        return bool(road_low(t, bot, here, town_shop(shop, here, state), left))
    return low


async def road_trip(io, ex, state, t, shop, record):
    """the bag read again on the road, and the trip to the nearest shop when road_low still says so with the gold it really has. At most TRIP_MAX a
    target, each ROAD_NEARER nearer to it than the last. -> (how, held, asked)"""
    bot, read = bot_of(io), {}
    held = await hunt_stock(io, read, 'road')
    here = await where(io)
    if held is None or not here:
        return 'foot', None, None
    shop = town_shop(shop, here, state)
    due = road_low(t, bot, here, shop, held, read.get('road_bag') or {})
    trips = state.setdefault('road_trips', {}).setdefault(t['key'], [])
    left = math.hypot(here[0] - t['x'], here[1] - t['y'])
    if not due or trips_of(state, t) >= TRIP_MAX or trips and left > trips[-1] - ROAD_NEARER:
        record['road_refused'] = {'held': list(held), 'gold': gold_of(read.get('road_bag')), 'trips': len(trips), 'left': round(left)}
        return 'foot', held, held
    trips.append(left)
    line, cost, gain = due
    trip = {'level': getattr(bot, 'level', None), 'held': list(held), 'why': 'road ' + line, 'cost': cost, 'gain': gain, 'left': round(left)}
    trip_said(bot, 'walks to the shop at %s,%s for %s potions: holds %d health, %d mana potions, %d tiles from %s' % (
        shop['x'], shop['y'], line, held[0], held[1], left, t.get('n') or t['key']))
    record.setdefault('restocks', []).append(trip)
    how = await town_trip(io, ex, state, t, dict(hunt_shop(shop, state, bot), road_health=road_goal(t, bot, shop)), trip, held)
    trip.pop('before_bag', None)
    if how != 'foot':
        return 'road restock ' + how, None, None
    held = trip.get('after') or trip.get('before')
    if held:
        record['held'] = list(held)
    state['dry'] = dry_after(trip, io.now(), state.get('dry'))
    if trip.get('no_room') and state['dry']:   # O1340: dry_after without the bot (its marks here are those of before) cannot tell its load
        state['dry']['seen'] = load_seen(bot, trip.get('gold_left'))
    return 'foot', held, held


def trips_of(state, t):
    """the trips to the shop for want of potions in a target: on the way (road_trip) and by the mana of its hunt (far_trip)"""
    return len(state.get('road_trips', {}).get(t['key'], ())) + sum(
        len(v) for k, v in state.get('far_trips', {}).items() if k.rsplit(':', 1)[0] == t['key'])


def gear_near(t, state, bot, here, shop, left):
    """O1266: True when the first Gambler visit is due on the way to a hunt, its town within GEAR_FAR and the mana pays for it. The Ranger of 2026-12-29
    left for the Vilas Dizimadas at level 34, was 46 on the way and met its big packs in its first gear: the bag is read at a departure and in a hunt"""
    return bool(not state.get('gear_at') and gear_due(shop, state, bot) and here and not gear_far(t, here, shop)
                and left >= trip_need(trip_mana(here, shop, MANA_PER_TILE_WORST) or 0))


def approach_watch(io, t, held, bag, state=None, bar=None):
    """the mana watch of the walk to a hunt: a call that is True once the bag read less the potions sent since is at trip_level where the bot
    stands. None when the way is not watched, or the bag is at that count already (a trip was just refused or blocked). Run 52009605195:
    the kills of Campos de Varn all came on the way there, 745 potions in 40 minutes with no watch armed and no bag read"""
    bot, shop = bot_of(io), t.get('restock') or t.get('shop')
    if OWN_GOLD[0]:   # the walk's kills drink as the hunt's do (2026-12-29: 76 mana doses between Campos de Varn and the Minas, 0 left there)
        line = own_line(bot)
        kind = ('potion:health', 'potion:mana')[line]
        mark = (getattr(bot, 'tally', None) or {}).get(kind, 0)
        if held and shop and t['kind'] == 'boss' and state is not None:
            # O1341: too poor for the last order is not too poor for the whole way. Run 52969945485: the Mystic went on to Grael with 20 doses and 43 gold,
            # drank them and died with no mana; the first read after that death had 122,128 gold more than the last purchase left (the purse at the death was not read)
            def paid():
                left = list(held)
                left[line] = max(0, held[line] - ((getattr(bot, 'tally', None) or {}).get(kind, 0) - mark))
                if getattr(bot, 'purse_now', None) is None and held[line] >= OWN_LOW:
                    return left[line] < OWN_LOW   # no read of the purse yet: the bag tells
                return own_paid(bot, left, road_dry(state, left[line]), bar)
            return paid
        # O1326: the way to a boss too. In run 52743736441 it was not watched: the Mystic drank 98 mana potions on it and walked on with none
        if not held or not shop or t['kind'] not in ('zone', 'boss') or held[line] < OWN_LOW:
            return None
        return lambda: held[line] - ((getattr(bot, 'tally', None) or {}).get(kind, 0) - mark) < OWN_LOW
    if not held or not shop or t['kind'] != 'zone' or t.get('act_index') != MANA_TRIP_ACT or not shield_bot(bot):
        return None
    drunk = lambda: (getattr(bot, 'tally', None) or {}).get('potion:mana', 0)
    sent = drunk()
    gear = state is not None and not state.get('gear_asked')   # once: a visit refused at the counter of the trip does not stop the walk again

    def low():
        left = held[1] - (drunk() - sent)
        here = getattr(bot, 'last_pos', None)
        near = town_shop(shop, here, state)
        if gear and gear_near(t, state, bot, here, near, left):
            return True
        cost = trip_mana(here, near, MANA_PER_TILE_WORST)
        if cost is None or left > trip_need(cost) + TRIP_LEAD:
            return False
        level = trip_plan((held[0], left), bag, here, near)[1]
        return level is not None and left <= level
    if gear and gear_near(t, state, bot, getattr(bot, 'last_pos', None), town_shop(shop, getattr(bot, 'last_pos', None), state), held[1]):
        gear = False   # due where it starts: the departure has just asked
    return None if low() else low


BAG_AGAIN = 10            # O1341: seconds between two reads of the bag that the weight refused, as often as the purse is read (testers.py own_flask)


def later(io, low, at):
    """the watch `low`, asleep until `at`"""
    return lambda: io.now() >= at and low()


def boss_trips(state, t):
    """O1341: the trips to the shop from the way to the act boss `t`, on own gold: {'key', 'n', 'told'}. A death of the bot keeps the count; another target, or the boss's end, begins a new one"""
    if (state.get('boss_trips') or {}).get('key') != t['key']:
        state['boss_trips'] = {'key': t['key'], 'n': 0, 'told': False}
    return state['boss_trips']


def boss_capped(io, low, count):
    """O1341: approach_watch at TRIP_MAX trips for one boss: the walk goes on with what the bag holds. The first time it would have turned back is a line of the log and of the report"""
    def watch():
        if not count['told'] and low():
            count['told'] = True
            bot = bot_of(io)
            row = {'key': count['key'], 'trips': count['n'], 'level': getattr(bot, 'level', None), 'gold': getattr(bot, 'purse_now', None)}
            bot.__dict__.setdefault('own_capped', []).append(row)
            trip_said(bot, 'low on the way to %s, %s gold: no more trips to the shop, %d made, goes on with what it holds' % (row['key'], row['gold'], row['trips']))
        return False
    return watch


async def approach(io, ex, state, t, near, held, bag, record, shop=None):
    """the walk to a target with its potions watched (approach_watch, road_watch): it breaks off for the shop as a hunt does (far_trip through
    credit_supplies: one count of trips for the way and the hunt) or by road_trip, and starts again. No trip once the server has the step's
    kills: the walk ends, and the next departure decides. The bag is read only when a watch fires"""
    started, asked, bar, look = io.now(), None, None, 0
    shop = t.get('restock') or t.get('shop') or shop
    while True:
        check = bool(shop) and travel_check(state)   # the short live run walks its first road
        if not check and await seal_ride(io, ex, state, t) and held:
            held = await hunt_stock(io, {}, 'approach') or held   # drunk on the way to the seal
        low, road = approach_watch(io, t, held, bag, state, bar), road_watch(io, t, shop, held, asked, state)
        count = boss_trips(state, t) if OWN_GOLD[0] else None   # a hunt's key ends the count of a boss
        if low and count and t['kind'] == 'boss' and count['n'] >= TRIP_MAX:
            low = boss_capped(io, low, count)
        elif low and look:
            low = later(io, low, look)
        fired = []   # a watch that broke the walk off stays so: the fight may take the bag out of its range before the bag is read

        def watch():
            if not fired:
                fired.extend(w for w in (low, road) if w and w())
                if check and travel_check(state, shop, getattr(bot_of(io), 'last_pos', None)):
                    fired.append(travel_check)
            note_zones(state, getattr(bot_of(io), 'last_pos', None))
            return bool(fired)
        io.trip_watch = watch if low or road or state.get('travel') else None
        left_from, left_at = await where(io) if state.get('travel') else None, io.now()
        try:
            how = await continuous_leg(io, ex, state, dict(t, kind='spot'), near)
        finally:
            io.trip_watch = None
        if left_from:
            at = await where(io) if io.alive() else None
            note_zones(state, at)
            foot = state['travel']['foot']
            foot[0], foot[1] = foot[0] + (in_line(left_from, at) if at else 0), foot[1] + io.now() - left_at
        hunt = low in fired
        if how == 'foot' or not fired or not io.alive() or fled_since(io, started) or state['teleports']:
            return how
        spot = getattr(bot_of(io), 'last_pos', None)
        if travel_check in fired:
            how = await travel_checks(io, ex, state, t, shop, record.setdefault('approach', {}))
            if how != 'foot':
                return how
            held = await hunt_stock(io, {}, 'approach') or held
            continue
        held, info = None, None   # the walk goes on unwatched unless the hunt's step is still open
        if hunt:
            state['gear_asked'] = state.get('gear_asked') or gear_near(t, state, bot_of(io), spot, town_shop(t.get('restock') or t.get('shop'), spot, state), math.inf)
        if t['kind'] == 'zone':
            info = await io.helper('campaign state', 'campaign', ANSWER)
            if not isinstance(info, dict) or info.get('err') or info.get('step') != t.get('step'):
                continue
            state.setdefault('credit', {})[t['key']] = {k: info.get(k) for k in ('acts', 'step', 'kills', 'finished')}
        if not hunt:
            how, held, asked = await road_trip(io, ex, state, t, shop, record.setdefault('approach', {}))
            if how != 'foot':
                return how
            bag = None   # approach_watch: gold unknown, so the road's watch alone goes on
            continue
        way = record.setdefault('approach', {})
        trips = len(way.get('restocks') or [])
        kept, boss = state.get('dry'), OWN_GOLD[0] and t['kind'] == 'boss'
        how, _, _ = await credit_supplies(io, ex, state, t, way, kept, here=pos(info.get('pos')) if info else None, road=boss)
        if count:
            count['n'] += len(way.get('restocks') or []) - trips   # one that a death cut short counts too
        if how != 'foot':
            return how
        if boss and len(way.get('restocks') or []) > trips:
            bar = None
        elif boss:
            state['dry'] = kept
            left = (way.get('held') or (OWN_LOW, OWN_LOW))[own_line(bot_of(io))]
            if (road_dry(state, left) or {}).get('full'):
                look = io.now() + BAG_AGAIN   # refused for the weight: the doses drunk since open it, but a potion sent and not drunk must not open the bag again and again
            elif left < OWN_LOW:
                bar = way.get('purse')   # O1341: the gold of the very read that said no: it does not stop the walk again, what came in since does
        read = {}
        asked = held = await hunt_stock(io, read, 'approach')
        bag = read.get('approach_bag')


async def stranded(io, t, held, state=None):
    """why a shield bot in MANA_TRIP_ACT does not leave for the next hunt, or None: its mana potions reach neither the shop nor that hunt.
    Matrix 51931697047: the bots that set out for the shop from the end of Campos de Varn with 108 and 109, and from the Minas with 51, all
    fled dry; run 52009605195 went on to the Minas with 55 and fled after 464 s. Mana comes back with rest, the potions do not"""
    bot, shop = bot_of(io), t.get('restock') or t.get('shop')
    if OWN_GOLD[0] or t['kind'] != 'zone' or t.get('act_index') != MANA_TRIP_ACT or not shield_bot(bot):
        return None
    here = await where(io)
    shop = town_shop(shop, here, state)
    home, way = trip_mana(here, shop), trip_mana(here, t)
    if home is None or way is None or held[1] >= min(trip_need(home), trip_need(way)):
        return None
    return 'insufficient departure potions (%d mana held: the shop is %d away, the next hunt %d)' % (held[1], home, way)


def stranded_move(held):
    """restock_move for a shield bot that cannot survive the way to the shop: it hunts on with what it holds (the kills may still end the
    step) down to POTION_RESERVE"""
    if held[0] < POTION_RESERVE[0]:
        return 'health'
    return 'shield' if held[1] < POTION_RESERVE[1] else 'hunt'


def trip_blocked(t, bot, here, shop, held, record):
    """True when a shield bot in MANA_TRIP_ACT holds fewer mana potions than trip_need of the way to the shop; said in the record"""
    cost = trip_mana(here, shop) if not OWN_GOLD[0] and t.get('act_index') == MANA_TRIP_ACT and shield_bot(bot) and not shop.get('portal') else None
    if cost is None or held[1] >= trip_need(cost):
        return False
    record['return_blocked'] = {'held': held[1], 'cost': cost, 'need': trip_need(cost)}
    return True


async def boss_stop(io, t, record, state=None):
    """False when the shop stop before a boss (BOSS_SUPPLIES) is not worth its way for a shield bot in MANA_TRIP_ACT: too few mana potions
    to get there, or fewer back at the boss than now with the health over BOSS_FLOOR. From the Fortaleza do Dizimo the way costs 605. The
    bot then goes on with what it holds, or the step ends under BOSS_FLOOR. record['stop_skipped'] says why"""
    bot, shop = bot_of(io), t['shop']
    if OWN_GOLD[0] or t['kind'] != 'boss' or t.get('act_index') != MANA_TRIP_ACT or not shield_bot(bot):
        return True
    read = {}
    held = await hunt_stock(io, read, 'stop')
    enough = shop.get('enough') or BOSS_SUPPLIES
    if held is None or (story_health(bot, held[0]) >= enough[0] and held[1] >= enough[1]):
        return True
    here = await where(io)
    shop = town_shop(shop, here, state)
    cost = trip_mana(here, shop)
    if cost is None:
        return True
    gain = trip_gain(held, read.get('stop_bag') or {}, shop, cost)
    if held[1] >= trip_need(cost) and (gain >= RESTOCK_POTIONS or held[0] < BOSS_FLOOR[0]):
        return True
    record['stop_skipped'] = {'held': list(held), 'cost': cost, 'need': trip_need(cost), 'gain': gain,
                              'why': 'too few to get there' if held[1] < trip_need(cost) else 'no gain'}
    return False


async def gear_before_boss(io, state, t, record):
    """O1266: the shop of the stop before a boss, with the Gambler, for a bot whose first visit was put off (gear_far) and that needed no refill
    since: no act boss is fought in the first gear. The bag is filled to the act's target on the way. None when no visit is owed, or when a
    shield bot's mana does not pay for the way (record['gear_blocked'], and the log)"""
    bot, gambler = bot_of(io), state.get('gear_put_off')
    if t['kind'] != 'boss' or not gambler or not t.get('shop') or state.get('gear_at') or not gear_due({'gambler': gambler}, state, bot):
        return None
    held, why = await hunt_stock(io, {}, 'gear'), {}
    here = await where(io)
    shop = town_shop(dict(t['shop'], gambler=gambler), here, state)
    if held is None or trip_blocked(t, bot, here, shop, held, why):
        record['gear_blocked'] = why.get('return_blocked') or 'stock unavailable'
        trip_said(bot, 'goes to the boss in its first gear: too little mana for the way to the Gambler')
        return None
    trip_said(bot, 'walks to the shop for gear before the boss: holds %d health, %d mana potions' % tuple(held[:2]))
    shop.pop('enough', None)
    return shop


def trip_said(bot, text):
    """O1266: why the bot leaves for the shop, in the activity log"""
    results = getattr(bot, 'results', None)
    if hasattr(results, 'log'):
        results.log(bot, 'do', text)


async def credit_supplies(io, ex, state, t, record, dry, *, departure=False, here=None, road=False):
    """the review of #832: a kill step hunts up to CREDIT_CAP, so it reads the bag between spawns as the level gate does and walks to the
    act's apothecary (t['restock'], else the departure's shop) when restock_move says so, or for its first Gambler visit once it reaches
    level 40 in the hunt (a full bag used to put that off to the next refill). `here`: the bot's tile when just read. `road`: on the way to a boss (road_dry). -> (how, dry, held): how 'foot', else why the step ends"""
    shop = t.get('restock') or t.get('shop')
    if not shop or t['kind'] == 'boss' and not OWN_GOLD[0]:
        return 'foot', dry, None
    read = {}
    held = await hunt_stock(io, read, 'credit')
    if held is None:
        return 'credit stock unavailable', dry, None
    record['held'] = list(held)   # the step's last field read (potion_flow)
    bot = bot_of(io)
    if OWN_GOLD[0]:
        record['purse'] = gold_of(read.get('credit_bag'))   # approach
    if road:   # O1341: judged as the watch judged it, by the doses of this read (the watch only knows the potions sent), never by the time gone by
        dry, bot.poor_since = road_dry(state, held[own_line(bot)]), None
        dry = dry and dict(dry, at=io.now())
    good = good_stock(bot, held, dry)
    move = hunt_move(bot, held, gold_of(read.get('credit_bag')), dry, io.now(), getattr(bot, 'level', None))
    # Run 51830222107: 361 doses sufficed for a patrol but ran out crossing
    # to the next hunt. Check the act target once before travel, never per spawn.
    # Run 51884270865: 460 doses went back for 40 more and 86 arrived. The trip must pay for both ways.
    missing = shop.get('mana_target', 0) - held[1]
    ask = not OWN_GOLD[0] and departure and t.get('act_index') == MANA_TRIP_ACT and not dry and shield_bot(bot) and missing >= RESTOCK_POTIONS
    first_gear = not dry and not state.get('gear_at') and gear_due(shop, state, bot)
    if state.get('travel') or shop.get('towns') or t.get('act_index') == MANA_TRIP_ACT and (shield_bot(bot) or first_gear):
        here = here or await where(io)
        shop = town_shop(shop, here, state)
    if first_gear and gear_far(t, here, shop):
        first_gear = False
        state['gear_put_off'] = shop['gambler']   # gear_before_boss
        record['gear_put_off'] = {'at': list(here), 'level': getattr(bot, 'level', None)}
    state['trip_floor'] = None
    if move == 'hunt' and not departure and not dry:
        kills = (state.get('credit', {}).get(t['key']) or {}).get('kills')
        if far_trip(state, t, bot, here, shop, held, read.get('credit_bag'), record, ('kills', kills)):
            move = 'trip'
    short = melee_short(state, t, bot, good, departure) if move == 'hunt' and not dry else None
    if short:
        move, record['melee_short'] = 'trip', short
    if ask or move == 'trip' or first_gear:
        if trip_blocked(t, bot, here, shop, held, record):
            move, first_gear = stranded_move(held) if move == 'trip' else move, False
        elif ask:
            cost = trip_mana(here, shop)
            if cost is not None and trip_gain(held, read.get('credit_bag') or {}, shop, cost) >= RESTOCK_POTIONS:
                move = 'trip'
                record['departure_shortfall'] = missing
    if move in ('health', 'shield'):
        return 'credit %s potions out' % move, dry, held
    if move == 'hunt' and not first_gear:
        dry = dry if restock_low(good_stock(bot, held), bot) else None
        state['dry'] = dry
        return 'foot', dry, held
    trip = {'level': getattr(bot_of(io), 'level', None), 'held': list(held), 'why': 'potions' if move != 'hunt' else 'gear'}
    town = '%s,%s' % (shop.get('x'), shop.get('y'))
    trip_said(bot, 'walks to the shop at %s for %s: holds %d health, %d mana potions' % (town, trip['why'], held[0], held[1]))
    record.setdefault('restocks', []).append(trip)
    trip_shop = hunt_shop(shop, state, bot)
    how = await town_trip(io, ex, state, t, trip_shop, trip, held)
    trip.pop('before_bag', None)
    if how != 'foot':
        return 'credit restock ' + how, dry, held
    after = trip.get('after') or trip.get('before')
    if after:
        record['held'] = list(after)
    short_trip(state, short, good, good_stock(bot, after))
    dry = state['dry'] = dry_after(trip, io.now(), dry, bot)   # it outlives the step: the next one knows the trip was made
    return 'foot', dry, after


def shield_bot(bot):
    return hasattr(bot, 'mana_role') and bot.mana_role() == 'shield'


async def watch_supplies(io, held, dry, trip_floor=None):
    """the potion watches of a leg (supplies_low) from a bag read, as the level gate arms them: the potion ids read back first when
    the bag holds a kind the engine has at 0 (O823), else the watch would break the leg off with potions in the bag. A bag already under a
    floor is watched down to POTION_RESERVE. `trip_floor` (far_trip): the leg breaks off while the mana still pays for the way to the shop"""
    bot = bot_of(io)
    if OWN_GOLD[0]:   # the leg breaks off once, where own_move sends it to town; on the Everfull no watch
        line = own_line(bot)
        if held and not dry and held[line] >= OWN_LOW:
            setattr(io, ('grind_health_watch', 'grind_watch')[line],
                    (held[line], (getattr(bot, 'tally', None) or {}).get(('potion:health', 'potion:mana')[line], 0), OWN_LOW))
        return
    info = getattr(bot, 'helper', None)
    pots = ((info.get('info') or {}).get('potions') if isinstance(info, dict) else None) or {}
    # A timeout on the preceding info request may have removed the entire
    # cache. Snapshot both counters before yielding to the refresh.
    tally = getattr(bot, 'tally', None) or {}
    sent_health, sent_mana = tally.get('potion:health', 0), tally.get('potion:mana', 0)
    if held and isinstance(info, dict) and any(
            n > 0 and not pots.get(line) for line, n in zip(('health', 'mana'), held)):
        await io.helper('info', 'info', ANSWER)
    good = good_stock(bot, held, dry)   # the strongest are drunk first, so the ones of its tier are gone when the count says so
    if good and good[0] >= POTION_RESERVE[0]:
        leave = leave_at(bot) if not dry else GRIND_HEALTH_FLOOR
        io.grind_health_watch = (good[0], sent_health, leave if good[0] >= leave else
                                 GRIND_HEALTH_FLOOR if good[0] >= GRIND_HEALTH_FLOOR else POTION_RESERVE[0])
    if held and (not dry or shield_bot(bot)) and held[1] >= POTION_RESERVE[1]:
        floor = GRIND_POTION_FLOOR if held[1] >= GRIND_POTION_FLOOR else POTION_RESERVE[1]
        # Run 51693631979: 80 doses ran out on the way home. From Act II's
        # starting level, stop a long pull as soon as a refill is due.
        if shield_bot(bot) and (getattr(bot, 'level', None) or 0) >= 80 and held[1] >= GRIND_RESTOCK[1]:
            floor = GRIND_RESTOCK[1]
        if trip_floor and held[1] >= trip_floor:
            floor = max(floor, trip_floor)
        io.grind_watch = (held[1], sent_mana, floor)


@contextmanager
def shield_recovery(bot, target):
    """Share the walker's mana goal with keep_alive, including a retreat inside a hunt wait."""
    previous = getattr(bot, 'shield_goal', 0)
    bot.shield_goal = max(previous, target)
    try:
        yield
    finally:
        bot.shield_goal = previous


async def recover_before_pull(io, until=None, few=TC.STORY_FEW):
    """Let the normal rotation restore a depleted shield or health, and end the fight with the monsters on the bot, before pulling
    another pack: at most RECOVER_SECS, and not past `until`. `few`: the monsters on it that still make a fight."""
    bot = bot_of(io)
    retreats = 0
    with shield_recovery(bot, REST_MANA):
        for _ in range(RECOVER_SECS):
            if not io.alive() or supplies_low(io) or last_resort(io) or until and io.now() >= until:
                break
            health, mana, top = getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None)
            if (health is None or health >= REST_HEALTH) and (not shield_bot(bot) or not top or mana is None or mana * 100 >= REST_MANA * top) \
                    and not (hasattr(io, 'foes_on') and io.foes_on() >= few):
                break
            if hasattr(io, 'retreat_if_due') and await io.retreat_if_due():
                retreats += 1
                if retreats >= RECOVER_RETREATS:
                    break
                continue   # a step back is no end of the fight: read the pools and the monsters on it again before the next pack
            if hasattr(io, 'keep_distance'):
                await io.keep_distance()
            await io.sleep(1.0)


async def hunt_leg(io, ex, state, t, p, spots, empty, record, held, dry):
    try:
        await watch_supplies(io, held, dry, state.get('trip_floor'))
        await recover_before_pull(io)
        if not io.alive() or supplies_low(io) or last_resort(io):
            return 'fled', supplies_low(io)
        how = await continuous_leg(io, ex, state, dict(t, kind='spot', x=p[0], y=p[1], z=p[2]), 3)
        if how == 'foot' and not supplies_low(io):
            await hunt_hold(io, ex, state, t, p, spots, empty, record)
        return how, supplies_low(io)
    finally:
        io.grind_watch = io.grind_health_watch = None


async def hunt_hold(io, ex, state, t, p, spots, empty, record):
    """The helper aims within five tiles but sees seven. Approach a visible straggler inside this hunt,
    leave a confirmed empty group immediately, and never chase outside the patrol or into a boss room."""
    bot = bot_of(io)
    before = spot_mark(io)
    if hasattr(io, 'retreat_if_due') and await io.retreat_if_due():
        return
    if not io.alive() or supplies_low(io) or last_resort(io):
        return
    if hasattr(bot, 'foes_at'):
        view = await io.helper('foes', 'foes', ANSWER)
        foes = view.get('foes') if isinstance(view, dict) and not view.get('err') else None
        if foes == [] or foes == {}:
            here = getattr(bot, 'last_pos', None)
            if here and here[2] == p[2] and cheb(here, p) <= 3:
                for q in spots:
                    if q[2] == here[2] and cheb(q, here) <= 5:
                        empty[q] = io.now()
                record['empty'] = record.get('empty', 0) + 1
                return
        elif isinstance(foes, list) and foes and isinstance(foes[0], dict):
            foe = foes[0]
            at = pos(foe)
            busy = sum(1 for f in foes if isinstance(f, dict) and f.get('onMe')) >= TC.STORY_FEW   # no new pull with a pack on it
            if at and not busy and 5 < (foe.get('dist') or 0) <= 7 and io.alive() and not fled_since(io, before[1]):
                # Monsters wander. Stop within three of a patrol marker within two of the monster,
                # keeping the destination inside the cleared hunt and the monster within aim range.
                marker = min((q for q in spots if q[2] == at[2]), key=lambda q: cheb(q, at), default=None)
                if marker and cheb(marker, at) <= 2:
                    record['approaches'] = record.get('approaches', 0) + 1
                    await walk_to(io, ex, state, dict(t, kind='spot', x=marker[0], y=marker[1], z=marker[2]), 3)
    await fight_hold(io, 6)
    if found_empty(bot, before):
        empty[p] = io.now()
        record['empty'] = record.get('empty', 0) + 1


FIRST_HUNT = {'act:ato1:kill:campos_de_varn': (7, -20)}   # from the start of the zone's copy to a melee class's first hunt: (40367, 41819, 7) in
#   the first copy, two Troll Legionnaires. The nearest spawn, 19 tiles east, is in reach of nine Chitterkins: they keep 4 tiles off and hit from 7,
#   and the Warriors of the short run of 2026-12-29, level 17 and 18, fled from them twice in three minutes


def first_hunt(state, t, bot, here, full):
    """the tile of the first hunt of a melee class that has just arrived at the start of a zone (FIRST_HUNT), None for any other"""
    off, travel = FIRST_HUNT.get(t['key']), state.get('travel')
    if not off or not travel or not here or not melee_bot(bot):
        return None
    start = next((s for s in travel['marks']['starts'].get(t['key'].rsplit(':', 1)[1], ()) if s[2] == here[2] and cheb(s, here) <= SEAL_START), None)
    spot = start and (start[0] + off[0], start[1] + off[1], start[2])
    copy = t['x'] - start[0] if start else 0, t['y'] - start[1] if start else 0   # the step's spawns are those of the first copy
    return spot if spot and any(q[2] == spot[2] and cheb((q[0] - copy[0], q[1] - copy[1]), spot) <= 3 for q in full) else None


async def _story_credit(io, ex, state, t, name, record):
    index, step = t['act_index'], t['step']
    full = sorted(set(t.get('patrol', ())))
    patrol = set(full)
    started = io.now()
    dry = state.get('dry')
    # a bot that shares the spawns may wait long for its first kill, and only rising kills grow the wait: start it by the crowd too
    until = started + (min(CREDIT_CAP, crowd_budget(CREDIT_WAIT, crowd_of(t['key'], name)[1])) if patrol or t['kind'] == 'boss' else 12)
    cap = started + CREDIT_CAP
    kills = None
    empty = {}
    blocked = None
    returning = False
    arrived_now = True
    consecutive_blocks = 0
    while io.alive():
        # A long walk or fight can cross the deadline while earning the last kill.
        # Check the server before giving up, but never start a new leg past the limit.
        if fled_since(io, started):
            return 'fled'   # a flee to the temple: no wait there for the credit, no walk back to the spawn
        await story_tree(io, state)   # O1048: the points of the levels this hunt gave
        info = await io.helper('campaign state', 'campaign', ANSWER)
        if not isinstance(info, dict) or not info.get('active') or not info.get('quests') or info.get('err'):
            return 'quest state unavailable'
        acts = info.get('acts', 0)
        state.setdefault('credit', {})[t['key']] = {k: info.get(k) for k in ('acts', 'step', 'kills', 'finished')}
        if acts == (1 << (index + 1)) - 1:
            if t['kind'] != 'boss':
                return 'unexpected act completion'
            if t.get('final') and not info.get('finished'):
                return 'missing campaign completion'
            return 'foot'
        if info.get('finished') or acts != (1 << index) - 1:
            return 'unexpected act state'
        if info.get('step', 0) > step:
            return 'foot' if t['kind'] != 'boss' else 'boss credit missing'
        now_kills = info.get('kills')
        if t['kind'] != 'boss' and isinstance(now_kills, int) and info.get('step') == step:
            if kills is not None and now_kills > kills:
                until = min(cap, max(until, io.now() + CREDIT_IDLE))   # the kills still rise: the wait goes on
            kills = max(kills or 0, now_kills)
            state.setdefault('credit_waits', {})[t['key']] = round(until - started)
        if io.now() >= until:
            return blocked or 'quest credit not observed'
        if blocked:
            # A kill objective has many possible spawns. Only switch groups
            # within the same active step, after rechecking the server.
            if (not patrol or consecutive_blocks >= RETRIES
                    or info.get('step') != step or state['teleports'] or fled_since(io, started)):
                return blocked
            blocked = None
        if t['kind'] != 'boss' and full:
            # every spawn walked, or only empty ones left, the kills still rising: round them again, not stand (run 50965396987)
            patrol = set(round_left(sorted(patrol), full, empty, io.now()))
        if patrol and info.get('step') == step:
            here = pos(info.get('pos'))
            if not here:
                return 'position unavailable'
            if here[2] != t['z'] and not returning:
                return 'patrol another floor'
            t0, trips = io.now(), len(record.get('restocks') or [])
            how, dry, held = await credit_supplies(io, ex, state, t, record, dry, here=here)
            if how != 'foot':
                return how
            if len(record.get('restocks') or []) > trips:   # a trip to town: its time is not the hunt's; read the bot's tile again
                until = min(cap, until + io.now() - t0)
                returning = True   # the apothecary may be on a different floor
                continue
            p = first_hunt(state, t, bot_of(io), here, full) if arrived_now else None
            if p:
                record['first_hunt'] = list(p)
            arrived_now = False
            p = p or crowd_pick(sorted(patrol), here, *crowd_of(t['key'], name), empty=empty, now=io.now(), full=full)
            patrol.discard(p)
            how, low = await hunt_leg(io, ex, state, t, p, full, empty, record, held, dry)
            if how == 'foot':
                returning = False
            if last_resort(io):
                return 'fled'
            if low and io.alive():
                # the watch broke the leg off (walk_route says 'fled'): the read at the loop's top sends it to the apothecary
                record['supply_breaks'] = record.get('supply_breaks', 0) + 1
                continue
            # Combat during a blocked leg may have earned the last kill.
            # Read the server once more before reporting a movement failure.
            if how in PACK_HOW and not state['teleports'] and not fled_since(io, started):
                blocked = 'patrol ' + how
                consecutive_blocks += 1
                # Adjacent spawns in a pack share the same approach radius.
                patrol = {q for q in patrol if cheb(p, q) > 3}
                state.setdefault('blocked_spawns', {}).setdefault(t['key'], []).append({'at': p, 'reason': how})
                continue
            if how != 'foot':
                return 'patrol ' + how
            consecutive_blocks = 0
        else:
            await fight_hold(io, 2)
    return 'quest credit not observed'


def supplies_low(io):
    """True while a level gate leg watches the mana potions (io.grind_watch = (held at the read, potion:mana tally then, floor)) and the
    bot holds under that floor (GRIND_POTION_FLOOR when none is given), or the health potions (io.grind_health_watch, the same form),
    or the bag has none of a watched kind: the engine found none (testers.py O823 set the kind to 0), or only the Everfull flask is left"""
    if getattr(bot_of(io), 'boss_dead', None):   # O1343: no way to the shop is left to walk (town_trip)
        return True
    trip = getattr(io, 'trip_watch', None)   # the walk to a hunt (approach_watch)
    if trip and trip():
        return True
    watches = (('mana', getattr(io, 'grind_watch', None), GRIND_POTION_FLOOR),
               ('health', getattr(io, 'grind_health_watch', None), GRIND_HEALTH_FLOOR))
    if not any(w for _, w, _ in watches):
        return False
    bot = bot_of(io)
    helper = getattr(bot, 'helper', None)
    pots = ((helper.get('info') or {}).get('potions') if isinstance(helper, dict) else None) or {}
    tally = getattr(bot, 'tally', None) or {}
    for kind, watch, floor in watches:
        if watch and (pots.get(kind) == 0 or pots.get(kind) in EVERFULL_CLIENT_IDS
                      or watch[0] - (tally.get('potion:' + kind, 0) - watch[1]) < (watch[2] if len(watch) > 2 else floor)):
            return True
    return False


def health_potions_left(io):
    """the health potions (every tier of POTION_TIERS the level drinks) of the bot's last bag read (potion_stock) less those drunk since; None unknown,
    or while the bot drinks an Everfull flask (its client id, EVERFULL_CLIENT_IDS: `info` gives client ids) outside the story: a story bot drinks the
    bought ones first (H.storyPotion), so on the flask what is left of them is what counts, and its sips have a tally of their own (testers.py drank). A 0 potion id is no 0 left: O823 sets it when one stack ran out and asks
    `info` again (a weaker tier may be in the bag). testers.py keep_alive flees on it in a fight (tester_core.foot_last_flee)"""
    bot = bot_of(io)
    helper = getattr(bot, 'helper', None)
    pots = ((helper.get('info') or {}).get('potions') if isinstance(helper, dict) else None) or {}
    if pots.get('health') in EVERFULL_CLIENT_IDS and not story_run(bot):
        return None
    read = getattr(bot, 'potion_read', None)
    if not read:
        return None
    return max(0, read[0] - ((getattr(bot, 'tally', None) or {}).get('potion:health', 0) - read[1]))


async def fight_hold(io, secs):
    """the bot stands at a spawn while the rotation fights, checking the step back (O1047) every second. Live runs 49981500837 and
    50007022507: a level 8 Mystic stood 22 s under crocodiles in Brenmoor in the plain 6 s waits of the patrol, never stepped back
    and died; the same choke in runs where it stepped back on its health was passed. -> True when it stepped back"""
    for _ in range(max(1, int(secs))):
        if not io.alive() or supplies_low(io) or last_resort(io):
            break
        await io.sleep(1.0)
        if hasattr(io, 'retreat_if_due') and await io.retreat_if_due():
            return True
        if hasattr(io, 'keep_distance'):
            await io.keep_distance()
    return False


def afford_tier(line, level, want, gold, free=None):
    """the row of POTION_TIERS[line] a bot buys `want` of with `gold`: the strongest it drinks and can pay whole, else the plain one.
    A few strong potions left it under GRIND_RESTOCK, so it was dry. Only tiers its bag count reads (potion_ids)"""
    rows = [r for r in POTION_TIERS[line] if r[1] in potion_ids(level)[line]]
    return next((r for r in reversed(rows) if want * r[3] <= gold and (free is None or want * r[4] <= free)), rows[0])


def potion_tier(line, level):
    """the row of POTION_TIERS[line] a bot of `level` buys: the strongest it may drink"""
    rows = POTION_TIERS[line]
    lv = level if isinstance(level, int) else 0
    return [r for r in rows if r[0] <= lv][-1]


def potion_ids(level):
    """All drinkable stock tiers fit in one count, including strong health at level 200."""
    lv = level if isinstance(level, int) else 0
    return {line: [r[1] for r in rows if r[0] <= lv] for line, rows in POTION_TIERS.items()}


def health_order(level, counts, gold, free=None):
    """Fill the best affordable tier to 100, crediting that tier and better ones already held.
    Only the plain tier can be ordered partially when even the cheapest refill is too dear."""
    held = 0
    ids = potion_ids(level)['health']
    for row in reversed(POTION_TIERS['health']):
        if row[1] not in ids:
            continue
        held += counts.get(row[1], 0)
        missing = max(0, 100 - held)
        if row[1] == ids[0] or (missing * row[3] <= gold and (free is None or missing * row[4] <= free)):
            return row, missing


def potion_rows_named(shop, names):
    """the rows of an NPC's trade window that are the potions `names` (health name, mana name): (health row, mana row)"""
    rows = {str(i.get('name') or '').lower(): i for i in shop or [] if int(i.get('buy') or 0) > 0}
    return tuple(rows.get(str(n).lower()) for n in names)


async def hunt_stock(io, record, stage):
    """Retry a missing bag read once before deciding whether to hunt or buy."""
    held = await potion_stock(io, record, stage)
    if held is None and io.alive():
        held = await potion_stock(io, record, stage)
    return held


async def potion_stock(io, record, stage):
    """Read the actual bag, not the number of use packets sent: (health potions, mana potions) of every tier the level drinks"""
    ids = potion_ids(getattr(bot_of(io), 'level', None))
    answer = await io.helper('count ' + ' '.join(str(i) for i in ids['health'] + ids['mana']), 'count', ANSWER)
    if not isinstance(answer, dict) or answer.get('err') or not isinstance(answer.get('n'), list):
        return None
    counts = {}
    for item in answer['n']:
        if not isinstance(item, dict) or type(item.get('id')) is not int or type(item.get('n')) is not int:
            return None
        if item['n'] < 0 or item['id'] in counts:
            return None
        counts[item['id']] = item['n']
    if not any(i in counts for i in ids['health']) or not any(i in counts for i in ids['mana']):
        return None
    record[stage + '_bag'] = {k: answer[k] for k in ('slots', 'free', 'money', 'bank') if k in answer}   # an old helper: none of them
    health = sum(counts.get(i, 0) for i in ids['health'])
    bot = bot_of(io)
    bot.health_counts = {i: counts.get(i, 0) for i in ids['health']}
    bot.potion_room = potion_room(bot, answer.get('free'), counts)
    bot.free_seen = answer.get('free')
    if REAL_CAP[0] is not None:   # O1340: the share kept free is not there for a purchase: every order of this trip counts with the rest, by its own weight
        weigh, whole = {r[1]: r[4] for r in POTION_TIERS['health']}, potion_whole(bot)
        bot.health_load = sum(n * weigh.get(i, 0) for i, n in bot.health_counts.items())
        record[stage + '_bag']['free'] = answer['free'] - math.ceil(REAL_CAP[0] * whole) if whole and isinstance(answer.get('free'), int) else 0
    bot.health_strong = counts.get(potion_tier('health', getattr(bot, 'level', None))[1], 0)   # those of its level: story_health
    if OWN_GOLD[0]:
        own_told(bot, answer.get('purse'), gold_of(record[stage + '_bag']))
        bot.own_dear = [tuple(r) for r in answer.get('dear') or [] if isinstance(r, list) and len(r) == 4]
        mana, tally = sum(counts.get(i, 0) for i in ids['mana']), getattr(bot, 'tally', None) or {}
        bot.own_read = health, mana, tally.get('potion:health', 0), tally.get('potion:mana', 0)   # testers.py own_flask
        own_note(bot, (health, mana), bot.purse_now, io.now())
    bot.potion_read = (health, (getattr(bot, 'tally', None) or {}).get('potion:health', 0))   # health_potions_left
    held = health, sum(counts.get(i, 0) for i in ids['mana'])
    if story_run(bot) and any(n > 0 and on_flask(bot, line) for line, n in zip(('health', 'mana'), held)):
        await io.helper('info', 'info', ANSWER)   # bought since the flask took over: the bought ones again
    return held


def story_health(bot, held):
    """the health potions that spare a bot a refill: only those of its level's tier. Run 51402979877: the 100 plain ones of the setup counted as a
    full bag, so a bot of level 300 (2,600 health) walked on with them and never bought a stronger one"""
    return min(held, getattr(bot, 'health_strong', held))


async def loot_weapons(io, state):
    """O1266, a record only: each weapon the backpack holds at a new level under the Gambler's gate, against the one in the hand. No shop sells a
    weapon before TX.GAMBLE_MIN and the bot does not wear loot there; the log says whether a person would have. -> the new rows"""
    bot, level = bot_of(io), getattr(bot_of(io), 'level', None)
    if not isinstance(level, int) or level >= TX.GAMBLE_MIN or not io.alive():
        return []
    found, _ = await TX.found_look(io)
    hands = (found or {}).get('hands')
    if not isinstance(hands, dict):
        return []
    cls, seen, out = getattr(bot, 'cls', None), state.setdefault('loot_seen', set()), []
    power, stats = TX.weapon_power_fn(io, cls) or (lambda row: None), TX.weapon_numbers(io)
    worn = TX.hand_weapon(hands)
    for row in hands.get('bag') or []:
        if not isinstance(row, dict) or row.get('id') in seen or worn and row.get('id') == worn.get('id'):
            continue
        seen.add(row.get('id'))
        need = next((n for n in range(1, 301) if TX.equip_fitter(io, cls, n)(row)), None)
        out.append({'level': level, 'id': row.get('id'), 'attack': (stats.get(row.get('id')) or {}).get('attack'), 'power': power(row), 'need': need,
                    'hand': (worn or {}).get('id'), 'hand_power': power(worn) if worn else None,
                    'better': need is not None and need <= level and TX.weapon_better(row, (worn or {}).get('il'), power, power(worn) if worn else 0, 'il')})
    state.setdefault('loot_weapons', []).extend(out)
    log = getattr(getattr(bot, 'results', None), 'log', None)
    for w in out if callable(log) else ():
        log(bot, 'do', 'loot weapon: item %(id)s, attack %(attack)s, power %(power)s, from level %(need)s; in the hand item %(hand)s, power %(hand_power)s: ' % w
            + ('a person would change' if w['better'] else 'no better'))
    return out


async def story_tree(io, state):
    """O1048: the free passive points of the story bot, spent as a person does in the Auto build window (autobuildApply, mode add, no
    cost): the Defense build first, what is left on the damage build (tester_checks.gear_tree / gear_tree_rest). Once per level gained.
    Live runs 49618537217, 49879654932, 49896496256: the Mystic reached level 36 on foot and never spent a point"""
    bot = bot_of(io)
    level = getattr(bot, 'level', None)
    if not isinstance(level, int) or level <= state.get('tree_level', 0) or not hasattr(io, 'request') or not io.alive():
        return None
    state['tree_level'] = level
    await loot_weapons(io, state)
    g = {'notes': []}
    await TX.gear_tree(io, g)
    if io.alive():
        await TX.gear_tree_rest(io, g)
    entry = {'level': level, 'defense': g.get('tree'), 'damage': g.get('tree_rest'), 'notes': g['notes'][:3]}
    state.setdefault('tree', []).append(entry)
    if STAGED[0] and not hasattr(bot, 'stage_tree'):
        bot.stage_tree = entry   # O1343: the build it starts with
    log = getattr(getattr(bot, 'results', None), 'log', None)
    if callable(log) and (entry['defense'] or entry['damage']):
        log(bot, 'do', '; '.join(t for t in (entry['defense'], entry['damage']) if t))
    return entry


def grind_budget(level, need):
    """seconds the level gate may hunt: GRIND_PER_LEVEL a level to gain, at least GRIND_MAX, at most GRIND_CAP"""
    return min(GRIND_CAP, max(GRIND_MAX, (need - level) * GRIND_PER_LEVEL))


def crowd_budget(budget, crowd):
    """the gate's budget with `crowd` bots on its hunt: GRIND_CROWD more for every other one, at most GRIND_HARD_CAP"""
    return min(GRIND_HARD_CAP, budget * (1.0 + GRIND_CROWD * max(0, crowd - 1)))


async def level_gate(io, ex, state, t, record):
    name, key = bot_name(io), t['key'] + ':gate'
    crowd_join(key, name)
    state['gating'] = True   # held_due
    try:
        return await _level_gate(io, ex, state, t, record, name, key)
    finally:
        state['gating'] = False
        crowd_leave(key, name)


def grind_goal(t, p):
    """the target of the level gate's own ways: a spot of its hunt"""
    return dict(t, kind='spot', x=p[0], y=p[1], z=p[2])


async def _level_gate(io, ex, state, t, record, name, key):
    """O1046: before a zone above the bot's level, hunt on in the last cleared hunt (t['grind']) until the bot reaches the
    zone's band floor (t['level']), at most GRIND_MAX seconds. Live run 49618537217: the Mystic walked into Vilas Dizimadas
    (35-55) at level 33 and died there at 35 to a pack of Mechanical Fighters. No test command, no level grant"""
    need, spots = t.get('level'), list(t.get('grind') or ())
    bot = bot_of(io)
    level = getattr(bot, 'level', None)
    if not need or (isinstance(level, int) and level >= need):
        return 'foot'
    if not isinstance(level, int):
        return 'grind level unavailable'
    if not spots:
        return 'grind no spawns'
    started = io.now()
    base = grind_budget(level, need)
    crowd = crowd_of(key, name)[1]
    budget = crowd_budget(base, crowd)
    record.update({'from': level, 'need': need, 'budget': round(budget), 'crowd': crowd})
    todo = []
    empty = {}
    gained, seen = started, level
    consecutive_blocks = 0
    dry, asked = state.get('dry'), False   # the last trip that left the bag under GRIND_RESTOCK (restock_move)
    while io.alive():
        if last_resort(io):
            return 'grind fled'   # the last-resort flee took the bot to the temple: no free trip to the apothecary, the step ends
        lv = getattr(bot, 'level', 0)
        if lv >= need:
            break
        crowd = max(crowd, crowd_of(key, name)[1])
        budget = max(budget, crowd_budget(base, crowd))
        if isinstance(lv, int) and lv > seen:
            # a level gained: the gate goes on for one more level at the pace it is going (GRIND_PACE x the last level's seconds),
            # at least a level's time on a hunt shared by `crowd` bots (the review of #832: Act V needed 289-344 s a level with 3 bots)
            pace = (io.now() - gained) / (lv - seen)
            seen, gained = lv, io.now()
            budget = min(GRIND_HARD_CAP, max(budget, gained - started + max(GRIND_PACE * pace, crowd_budget(GRIND_PER_LEVEL, crowd))))
        record.update({'budget': round(budget), 'crowd': crowd})
        # A level gained on the last leg also earns time, within GRIND_HARD_CAP.
        if io.now() - started >= budget:
            break
        await story_tree(io, state)
        here = await where(io)
        if not here:
            return 'grind position unavailable'
        held = None
        if t.get('restock'):
            shop = town_shop(t['restock'], here, state)
            read = {}
            held = await hunt_stock(io, read, 'grind')
            if held is None:
                return 'grind stock unavailable'
            record['held'] = list(held)
            good = good_stock(bot, held, dry)
            move = hunt_move(bot, held, gold_of(read.get('grind_bag')), dry, io.now(), lv)
            state['trip_floor'] = None
            if move == 'hunt' and not dry and far_trip(state, t, bot, here, shop, held, read.get('grind_bag'), record, ('level', lv)):
                move = 'trip'
            short = melee_short(state, t, bot, good, not asked) if move == 'hunt' and not dry else None   # the gate begins: a departure
            asked = True
            if short:
                move, record['melee_short'] = 'trip', short
            gear = not dry and gear_due(shop, state, bot)
            if (move == 'trip' or gear) and trip_blocked(t, bot, here, shop, held, record):
                move, gear = stranded_move(held) if move == 'trip' else move, False
            if move in ('health', 'shield'):
                return 'grind %s potions out' % move   # the trip just made could not fill it: the gate ends here, not in the pack
            if not restock_low(good_stock(bot, held), bot):
                dry = state['dry'] = None
            if move == 'trip' or gear:
                trip = {'level': getattr(bot, 'level', level), 'held': list(held)}
                record.pop('held', None)   # the trip now owns this read
                record.setdefault('restocks', []).append(trip)
                back = min(spots, key=lambda q: (q[2] != here[2], cheb(q, here), q))   # O1266: back to this hunt, not to the zone above its level
                how = await town_trip(io, ex, state, grind_goal(t, back), hunt_shop(shop, state, bot), trip, held)
                trip.pop('before_bag', None)
                if how != 'foot':
                    return 'grind restock ' + how
                short_trip(state, short, good, good_stock(bot, trip.get('after') or trip.get('before')))
                dry = state['dry'] = dry_after(trip, io.now(), dry, bot)
                todo = []
                continue
        # A temple or restock on another floor must not waive the gate. Route back to the hunt.
        floor = sorted(p for p in spots if p[2] == here[2]) or sorted(spots)
        todo = round_left(todo, floor, empty, io.now())
        slot, n = crowd_of(key, name)
        p = crowd_pick(sorted(todo), here, slot, n, empty=empty, now=io.now(), full=floor)
        # O1266: from the temple (a flee, a death, a restock) to the hunt by a waypoint: the Warrior at level 19 of 24 and the Ranger at 66 of 67 walked
        if await seal_ride(io, ex, state, grind_goal(t, p)):
            record['rides'] = record.get('rides', 0) + 1
            todo = []
            continue
        if last_resort(io):
            return 'grind fled'
        todo.remove(p)
        how, low = await hunt_leg(io, ex, state, t, p, floor, empty, record, held, dry)
        if last_resort(io):
            return 'grind fled'
        if low and io.alive():
            record['supply_breaks'] = record.get('supply_breaks', 0) + 1   # the read at the loop's top sends it to the apothecary
            continue
        if how in PACK_HOW and not state['teleports']:
            # A monster can block the step while its kill unlocks the next zone.
            if io.alive() and not fled_since(io, started) and getattr(bot, 'level', 0) >= need:
                break
            record['blocked'] = record.get('blocked', 0) + 1
            consecutive_blocks += 1
            empty[p] = io.now()
            todo = [q for q in todo if cheb(q, p) > 3]
            if consecutive_blocks > GRIND_BLOCKS:
                return 'grind ' + how
            continue
        if how != 'foot':
            return 'grind ' + how
        consecutive_blocks = 0
    record.update({'to': getattr(bot, 'level', level), 'secs': round(io.now() - started)})
    if getattr(bot, 'level', 0) >= need:
        return 'foot'
    return 'grind level %s of %d' % (getattr(bot, 'level', level), need) if io.alive() else 'interrupted'


async def camp_supplies(io, ex, state, shop, record):
    """O1050: the Gambler's pieces first from level 40 (the gold of the potion refill kept back), then the act's apothecary.
    Live run 49966591100: the potions first left 12,662 gold, under the cheapest piece and its reserve"""
    if state.get('gear_unworn') and io.alive():
        await wear_bought(io, state, record)   # bought on an earlier trip and still in the bag
    if not OWN_GOLD[0] and shop.get('gambler') and io.alive():
        started = io.now()
        how = await story_gear(io, ex, state, shop['gambler'], record, shop.get('mana_target', 300))
        if how != 'foot':
            # A blocked optional vendor must not end a hunt or count as a purchase.
            # Preserve disconnections, escapes and confirmed map failures.
            if (how not in ('no path', 'far', 'stuck') or not io.alive()
                    or state.get('teleports') or fled_since(io, started)):
                return 'gambler ' + how
            record['gear'][-1]['blocked'] = how
            level = getattr(bot_of(io), 'level', None)
            if isinstance(level, int):
                state['gear_at'] = max(state['gear_at'], level)
    return await camp_potions(io, ex, state, shop, record)


def potion_keep(held, floor=GEAR_KEEP, prices=POTION_GOLD, mana=100):
    """O1050: the gold the Gambler leaves: the refill to 100 health and `mana` mana potions at Veyra's prices (of the bot's tier), and the
    floor. Run 50965396987: kept for 100 mana only, the Act VI Gambler took 490,000 of 514,000 gold and 11 of 15 bots left with 200 of
    the 800 mana potions; the trip's own mana target (the shop's mana_target) is kept now"""
    h, m = held if held else (0, 0)
    return floor + max(0, 100 - h) * prices[0] + max(0, max(100, mana) - m) * prices[1]


BETTER_HEALTH = 20          # health potions of its level's best tier a bot leaves the shop with, bought before a shield bot's mana reserve (better_order)
DRUNK_AT_SHOP = 10          # potions a bot may drink while the shop's window is open, with the delivery still whole (delivered)
MELEE_POTIONS = (300, 300)   # health and mana potions a melee class leaves an act's shop with (any other: 100 health, the act's mana). The Warriors
#                              of the local runs of 2026-12-28 took 100 health and 500 mana, ran out of health twice and ended with 63,000 gold


def better_order(level, counts, bag, mana=0):
    """O1266: (row, amount) of the better health potions a bot still lacks at the counter, None for none. health_order buys a tier by the whole 100 or
    not at all: the Mystic of 2026-12-29 left the shop at level 55 with 100 plain ones (150 each, strong ones 300), was at 0 % mana 14 s
    in the Descent and died with 95 of them. The gold and the capacity of `mana` plain mana potions (what is short of the act's target) and
    GEAR_KEEP stay"""
    usable = potion_ids(level)['health']
    row = [r for r in POTION_TIERS['health'] if r[1] in usable][-1]
    if row[0] == 0 or not (bag or {}).get('slots'):
        return None
    plain = POTION_TIERS['mana'][0]
    amount = min(BETTER_HEALTH - (counts or {}).get(row[1], 0), ((gold_of(bag) or 0) - GEAR_KEEP - mana * plain[3]) // row[3],
                 (bag.get('free', 0) - mana * plain[4]) // row[4])
    return (row, amount) if amount > 0 else None


def bag_goal(shop, bot):
    """O1266: (health, mana) potions of a refill, before a shield bot's reserve"""
    mana = shop.get('mana_target', 300)
    if shop.get('prologue') or not hasattr(bot, 'mana_role') or bot.mana_role() != 'melee':
        hp, whole = fit_goal(bot, 100, max(mana, shop.get('shield_reserve', mana)) if shield_bot(bot) else mana)   # O1340: a shield's reserve shares the room too
        return hp, min(mana, whole)
    return fit_goal(bot, max(MELEE_POTIONS[0], shop.get('road_health', 0)), min(mana, MELEE_POTIONS[1]))


def delivered(before, after, order, price, bags):
    """O1266: True when an order (health, mana) arrived whole: the counts say so, or the gold went down by its price and the bag is short of
    it by at most DRUNK_AT_SHOP potions a line. The Mystic of the local run of 2026-12-28 drank three while the window was open: the reserve
    was given up with 28,013 gold in hand and 397 mana potions, and it was back at the shop half an hour later"""
    if not before or not after:
        return False
    want = before[0] + order[0], before[1] + order[1]
    if after == want:
        return True
    paid = [gold_of(b) for b in bags]
    return (None not in paid and price > 0 and paid[0] - paid[1] == price
            and all(0 <= w - a <= DRUNK_AT_SHOP for w, a in zip(want, after)))


async def camp_potions(io, ex, state, shop, record):
    """Normal NPC transaction. Only the observed inventory changes confirm a purchase."""
    if OWN_GOLD[0]:
        return await own_potions(io, ex, state, shop, record)
    async def stock(stage):
        # Retry the observation, never the purchase, on a lost count reply.
        got = await hunt_stock(io, record, stage)
        left = gold_of(record.get(stage + '_bag'))
        if left is not None:
            record['gold_left'] = left   # restock_move: how much richer it is since this trip
        return got

    level = getattr(bot_of(io), 'level', None)
    tier = potion_tier('health', level), potion_tier('mana', level)
    names = tier[0][2], tier[1][2]

    def can_buy_mana(stage, amount, row, keep=0):
        bag = record.get(stage + '_bag', {})
        return (bag.get('slots', 0) > 0 and bag.get('free', 0) >= amount * row[4]
                and bag.get('bank', 0) + bag.get('money', 0) >= keep + amount * row[3])

    # 51846282345: tier upgrades consumed the budget for the last stack.
    # Hold back the plain cost and weight of later mandatory doses only.
    # Run 51884270865: 48,685 gold went on 100 strong health and 414 strong mana potions, 500 doses. In Act I the whole
    # shield reserve is held back at the plain price, and GEAR_KEEP with it: stronger tiers get only what is over both.
    def later_mana(target):
        bot = bot_of(io)
        first = shield_first(shop, bot)
        count = max(0, (shop['shield_reserve'] if first else mana_target) - target) if shield_bot(bot) else 0
        plain = POTION_TIERS['mana'][0]
        return count * plain[3] + (GEAR_KEEP if first and count and target <= mana_target else 0), count * plain[4]

    before = await stock('before')
    record['before'] = before
    bot_of(io).fit_cut = False
    health_goal, mana_target = bag_goal(shop, bot_of(io))
    record['mana_target'] = mana_target
    record['potions'] = list(names)
    # Extra stacks use only spare gold. The setup balance and the mandatory refill stay the same.
    def current_target():
        return max(mana_target, fit_goal(bot_of(io), health_goal, shop.get('shield_reserve', mana_target))[1]) if shield_bot(bot_of(io)) else mana_target

    reserve_target = current_target()

    def extra_budget():
        # Run 51735937877: reserving the first gear purchase before the
        # Gambler opens left the Mystic without mana on the way to level 40.
        # Run 51884270865: the 30,000 kept for gear at level 58 left the Act I reserve at 500 of 800. The mana comes
        # first there; GEAR_KEEP stays, the gold of 40 plain potions for a next trip that finds no loot to sell.
        level = getattr(bot_of(io), 'level', None)
        if shop.get('prologue') or shield_first(shop, bot_of(io)) or (isinstance(level, int) and 0 < level < TX.GAMBLE_MIN):
            return GEAR_KEEP
        return STORY_GEAR_GOLD + GEAR_KEEP

    def extra_amount(stage, want, keep):
        # Before the first equipment trip even a fraction of a stack matters.
        plain = POTION_TIERS['mana'][0]
        if keep > GEAR_KEEP:
            return want if can_buy_mana(stage, want, plain, keep) else 0
        bag = record.get(stage + '_bag', {})
        if not bag.get('slots'):
            return 0
        return max(0, min(want, ((gold_of(bag) or 0) - keep) // plain[3], bag.get('free', 0) // plain[4]))

    if before and mana_target <= before[1] < reserve_target:
        amount = 100 - before[1] % 100
        if not extra_amount('before', amount, extra_budget()):
            reserve_target = mana_target
    enough = shop.get('enough') or (health_goal, reserve_target)   # a boss's stop only tops up a bag under BOSS_SUPPLIES
    # 51833062206: the prologue boss and the return through the well share one supply.
    # Only detour for an optional stack when both the purse and bag can cover it.
    if before and shop.get('prologue') and shop.get('enough') and shield_bot(bot_of(io)):
        plain = POTION_TIERS['mana'][0]
        slots = 2 if before[1] % 100 else 1
        if (reserve_target - before[1] >= 100 and record['before_bag'].get('slots', 0) >= slots
                and can_buy_mana('before', 100, plain, GEAR_KEEP)):
            enough = enough[0], reserve_target
    # O1340: the goals were cut by the weight: the loot is sold before the counter, and a bag that is only `enough` because loot takes its room goes there too
    cut = getattr(bot_of(io), 'fit_cut', False)
    if not before or (story_health(bot_of(io), before[0]) >= enough[0] and before[1] >= enough[1] and not (cut and restock_low(before, bot_of(io)))):
        return 'foot'
    # Only the regular Loot Buyer can make room (or gold) here. No bag top-up or item drops.
    buyer = shop.get('buyer')
    gold = lambda stage: sum(int(record.get(stage + '_bag', {}).get(k, 0) or 0) for k in ('bank', 'money'))
    # A shield user depends on the whole planned refill for the journey.
    # Sell loot before the counter even if the purse pays for the first stack alone.
    needed = mana_target if shield_bot(bot_of(io)) else min(100, mana_target)
    cost = max(0, min(100, health_goal) - story_health(bot_of(io), before[0])) * tier[0][3] + max(0, needed - before[1]) * tier[1][3]
    short = any(k in record['before_bag'] for k in ('bank', 'money')) and gold('before') < cost
    if buyer and (record['before_bag'].get('slots') == 0 or short or cut) and io.alive():
        how = await npc_leg(io, ex, state, buyer)
        if how != 'foot':
            return 'loot buyer ' + how
        if io.alive():
            await stock('buyer')
            sale = await at_counter(io, buyer['n'], order=(0, 0))
            record['buyer_window'] = bool(sale and sale.get('window'))
            await stock('sale')
    how = await npc_leg(io, ex, state, shop)
    if how != 'foot':
        return 'apothecary ' + how
    # The walk back can consume potions too.
    held = await stock('shop')
    if held and io.alive() and not getattr(bot_of(io), 'boss_dead', None):
        record['at_shop'] = held
        health_goal, mana_target = bag_goal(shop, bot_of(io))   # O1340: the sale may have made room
        record['mana_target'] = mana_target
        # Combat on the way to the shop can unlock the shield as well as a new tier.
        reserve_target = record['shop_target'] = current_target()
        if REAL_CAP[0] is not None:
            b, wh, wm = bot_of(io), potion_tier('health', level)[4], potion_tier('mana', level)[4]
            if b.potion_room is not None:   # the health it holds weighs what its kinds weigh; the mana gets what that and the missing health leave
                rest = b.potion_room - b.health_load - max(0, health_goal - held[0]) * wh
                reserve_target = record['shop_target'] = min(reserve_target, max(0, rest) // wm)
                mana_target = record['mana_target'] = min(mana_target, reserve_target)
            record['fit'] = b.fit_goal = [health_goal, reserve_target]
            if b.potion_room is None or max(held[0], health_goal) < POTION_RESERVE[0] or shield_bot(b) and max(held[1], reserve_target) < POTION_RESERVE[1]:
                record['no_room'] = {'free': record['shop_bag'].get('free'), 'told': b.potion_room is not None}
                b.no_room = getattr(b, 'no_room', 0) + 1
        level = getattr(bot_of(io), 'level', None)
        hp, mp = max(0, min(100, health_goal) - story_health(bot_of(io), held[0])), max(0, min(100, mana_target) - held[1])
        # run 50965396987: a level 128 bot asked for 100 great mana potions (12,000) with 2,506 in the bank and the NPC sold none;
        # the order asks at most what the gold and the capacity pay (a stack over it is refused whole), the short part in the record.
        # The NPC sells the health line first, so the mana line (the shield is the Mystic's life) takes the gold and room first and the
        # health line what is left (the review of #832: both lines priced alone left the mana stack unpaid after the health one)
        bag = record.get('shop_bag', {})
        free = int(bag.get('free', 0) or 0)
        want = hp, mp
        if 'free' in bag and any(k in bag for k in ('bank', 'money')):   # a count with no bag facts (an old helper) asks as before
            purse = gold('shop')
            later_gold, _ = later_mana(held[1] + mp)
            if later_gold:
                # Never starve the first stack or the basic health refill.
                base_hp = max(0, min(100, health_goal) - held[0])
                hp_row, plain = POTION_TIERS['health'][0], POTION_TIERS['mana'][0]
                future = max(0, min(later_gold // plain[3],
                                    (purse - base_hp * hp_row[3]) // plain[3] - mp,
                                    (free - base_hp * hp_row[4]) // plain[4] - mp))
                purse -= future * plain[3]
                free -= future * plain[4]
                mana_row = afford_tier('mana', level, mp, purse - base_hp * hp_row[3], free - base_hp * hp_row[4])
            else:
                mana_row = afford_tier('mana', level, mp, purse)
            mp = max(0, min(mp, purse // mana_row[3], free // mana_row[4]))
            health_gold = purse - mp * mana_row[3]
            health_row, hp = health_order(level, bot_of(io).health_counts, health_gold, free - mp * mana_row[4])
            tier = health_row, mana_row
            names = tier[0][2], tier[1][2]
            record['potions'] = list(names)
            if REAL_CAP[0] is not None:   # O1340: health_order fills to 100
                hp = min(hp, max(0, health_goal - held[0]))
            hp = max(0, min(hp, health_gold // health_row[3], (free - mp * mana_row[4]) // health_row[4]))
        if (hp, mp) != want:
            record['short'] = {'wanted': list(want), 'gold': gold('shop'), 'free': bag.get('free', 0)}
        record['requested'] = hp, mp
        previous = 'shop'
        record['after'] = held
        if hp or mp:
            result = await at_counter(io, shop['n'], order=(hp, mp), names=names)
            record['window'] = bool(result and result.get('window'))
            record['refill'] = record['after'] = await stock('refill')
            previous = 'refill'
            # Run 49588847965: the NPC delivered all six health potions
            # but none of the 53 mana potions. Reopen once for mana alone,
            # after another count in case the delivery was just delayed.
            if (mp and record['window'] and record['after'] == (held[0] + hp, held[1])
                    and can_buy_mana(previous, mp, tier[1]) and io.alive()):
                previous = 'recheck'
                record['after'] = await stock(previous)
                if record['after'] == record['refill'] and can_buy_mana(previous, mp, tier[1]) and io.alive():
                    record['retry_requested'] = (0, mp)
                    retry = await at_counter(io, shop['n'], order=(0, mp), names=names)
                    record['retry_window'] = bool(retry and retry.get('window'))
                    previous = 'retry'
                    record['retry'] = record['after'] = await stock(previous)
            if (not record['window'] or not record.get('retry_window', True)
                    or not delivered(held, record['after'], (hp, mp), hp * tier[0][3] + mp * tier[1][3],
                                     (record.get('shop_bag'), record.get(previous + '_bag')))):
                previous = None  # never build a reserve on a partial delivery
        # O1266: a melee class's further health potions, a stack an order, before the mana it needs less; GEAR_KEEP and the first 100 mana stay
        while health_goal > 100 and previous and io.alive() and story_health(bot_of(io), record['after'][0]) < health_goal:
            held, bag, row = record['after'], record.get(previous + '_bag', {}), tier[0]
            amount = min(100, health_goal - story_health(bot_of(io), held[0]), ((gold_of(bag) or 0) - GEAR_KEEP) // row[3], bag.get('free', 0) // row[4])
            if amount <= 0 or bag.get('slots', 0) <= 0:
                break
            hp += amount
            record['requested'] = hp, mp
            order = await at_counter(io, shop['n'], order=(amount, 0), names=names)
            stage = 'health%d' % (held[0] + amount)
            record[stage] = record['after'] = await stock(stage)
            record['after_bag'] = record.get(stage + '_bag', {})
            previous = stage if order and order.get('window') and delivered(held, record['after'], (amount, 0), amount * row[3],
                                                                                   (bag, record['after_bag'])) else None
        better = better_order(level, getattr(bot_of(io), 'health_counts', None), record.get(previous + '_bag'),
                              max(0, mana_target - record['after'][1])) if previous and io.alive() and shield_first(shop, bot_of(io)) else None
        if better:
            held, bag, (row, amount) = record['after'], record.get(previous + '_bag', {}), better
            hp += amount
            record['requested'] = hp, mp
            record['better_health'] = [row[2], amount]
            order = await at_counter(io, shop['n'], order=(amount, 0), names=(row[2], names[1]))
            record['better'] = record['after'] = await stock('better')
            record['after_bag'] = record.get('better_bag', {})
            previous = 'better' if order and order.get('window') and delivered(held, record['after'], (amount, 0), amount * row[3],
                                                                                (bag, record['after_bag'])) else None
        # A quieter walk may bring a partial reserve back to town. Finish
        # each stack before starting the next one, checking the actual cost.
        stages = {200: 'reserve', 300: 'return', 400: 'boss', 500: 'home'}
        for target_mp in [*range(200, reserve_target + 1, 100)] + ([reserve_target] if reserve_target > 100 and reserve_target % 100 else []):
            stage = stages.get(target_mp, 'stock%d' % target_mp)
            if previous is None or not io.alive():
                break
            held = record['after']
            amount = target_mp - held[1]
            if amount <= 0:
                continue
            # The first refill may have needed just one potion, or none at all.
            # Price each reserve independently after the preceding delivery.
            usable = potion_ids(level)['mana']
            protected = extra_budget() if target_mp > mana_target else 0
            if protected:
                amount = extra_amount(previous, amount, protected)
                if amount <= 0:
                    break
            later_gold, later_weight = later_mana(target_mp)
            room = record.get(previous + '_bag', {}).get('free', 0)
            reserve = next((r for r in reversed(POTION_TIERS['mana'])
                            if r[1] in usable and room >= amount * r[4] + later_weight
                            and can_buy_mana(previous, amount, r, protected + later_gold)), None)
            if not reserve and shield_bot(bot_of(io)):
                # Run 51709197827 left 3,413 gold behind when the next stack cost 5,000.
                bag = record.get(previous + '_bag', {})
                plain = POTION_TIERS['mana'][0]
                amount = min(amount, ((gold_of(bag) or 0) - protected) // plain[3], bag.get('free', 0) // plain[4])
                if amount > 0 and can_buy_mana(previous, amount, plain, protected):
                    reserve = plain
            if not reserve:
                break
            mp += amount
            record['requested'] = hp, mp
            record[stage + '_potion'] = reserve[2]
            before_bag = record.get(previous + '_bag')
            order = await at_counter(io, shop['n'], order=(0, amount), names=(names[0], reserve[2]))
            record[stage + '_window'] = bool(order and order.get('window'))
            record[stage] = record['after'] = await stock(stage)
            record['after_bag'] = record.get(stage + '_bag', {})
            if (not record[stage + '_window'] or held[1] + amount < target_mp
                    or not delivered(held, record['after'], (0, amount), amount * reserve[3], (before_bag, record['after_bag']))):
                break
            previous = stage
        await io.helper('info', 'info', ANSWER)  # refresh the potion ids after running out
    return 'foot'


def gear_due(shop, state, bot):
    """O1050: a visit to the Gambler is due: one is in the act's town, the bot is past its gate and GEAR_EVERY levels past the last visit"""
    level = getattr(bot, 'level', None)
    return not OWN_GOLD[0] and bool((shop or {}).get('gambler')) and isinstance(level, int) and level >= TX.GAMBLE_MIN \
        and level >= state.get('gear_at', 0) + GEAR_EVERY


def gear_buys(rows, worn_l, gold, keep=GEAR_KEEP, order=GEAR_SLOT_ORDER):
    """O1050: the Gambler rows to buy, in slot order: for each slot the unsold piece of the highest item level the gold pays for, above the
    item level last bought for that slot (`worn_l` {slot name: level}). The window lists only what the character may wear"""
    out, left = [], int(gold or 0) - keep
    for name in order:
        cands = [e for e in rows or [] if isinstance(e, dict) and e.get('sn') == name and not e.get('sold')
                 and 0 < int(e.get('p') or 0) <= left and int(e.get('l') or 0) > int(worn_l.get(name, 0))]
        if not cands:
            continue
        best = max(cands, key=lambda e: (int(e.get('l') or 0), -int(e['p']), -int(e.get('i') or 0)))
        out.append(best)
        left -= int(best['p'])
    return out


def gear_none_note(rows, worn_l, gold, keep=GEAR_KEEP, order=GEAR_SLOT_ORDER):
    """O1050: why gear_buys picked nothing: the gold against the cheapest piece that would be an upgrade"""
    ups = [int(e.get('p') or 0) for e in rows or [] if isinstance(e, dict) and e.get('sn') in order and not e.get('sold')
           and int(e.get('p') or 0) > 0 and int(e.get('l') or 0) > int(worn_l.get(e.get('sn'), 0))]
    if not ups:
        return 'no upgrade in the window'
    return 'gold %d, keep %d, cheapest upgrade %d' % (int(gold or 0), keep, min(ups))


async def wear_bought(io, state, trip, initial=None):
    """the backpack's best pieces worn (tester_checks.gear_wear). No potion cuts the drag off (drag_quiet), and state['gear_unworn'] keeps
    a piece that stayed in the bag for the next trip to town"""
    bot, g = bot_of(io), {'worn': 0, 'pieces': [], 'notes': []}
    quiet = getattr(bot, 'drag_quiet', False)
    bot.drag_quiet = True
    try:
        left = await TX.gear_wear(io, g, set(), initial=initial)
    finally:
        bot.drag_quiet = quiet
    state['gear_unworn'] = left is None or TX.chase_pick(left) is not None
    trip['dragged'] = trip.get('dragged', 0) + g['worn']
    trip.setdefault('notes', []).extend(g['notes'][:2])
    return g['worn']


def weapon_line(w):
    """one weapon look at the Gambler (story_weapon) in words"""
    head = 'level %s: ' % w.get('level')
    seen = '%d weapon(s) seen, %d for the class' % (w.get('seen', 0), w.get('fit', 0))
    if w.get('rerolls'):
        seen += ', %d new stock(s) for %d gold' % (w['rerolls'], w.get('reroll_gold', 0))
    what = 'item %s (item level %s, power %s over %s) for %s gold' % (w.get('id'), w.get('il'), w.get('power'), w.get('hand_power'), w.get('price'))
    return head + {'worn': 'bought and wore ' + what, 'bag': 'bought but not in the hand: ' + what, 'refused': 'the Gambler did not sell ' + what,
                   'gold': 'found, not enough gold: ' + what + ', %s to spend' % w.get('spend'), 'none': 'none better found',
                   'kept': 'the hand holds the best', 'unknown': 'not looked at'}.get(w.get('result'), str(w.get('result'))) \
        + ' (%s%s)' % (seen, '; ' + w['note'] if w.get('note') else '')


async def story_weapon(io, state, trip, a, gold, keep, slots=None):
    """The story bot buys the weapon of its own hand with its own gold (owner's gate F1; run 51402979877: all 161 deaths with the starting wand).
    `a` the open Gambler window. The best weapon the class's spells can use (tester_checks.weapon_pick by power), before the armour; when the stock has
    none and the hand is far under its level, at most WEAPON_REROLLS paid new stocks. Never the test gold of gold_enough, never the potions'
    gold (`keep`), never with under WEAPON_SLOTS free `slots` (the crate would go to the inbox). -> (the window's last state, the gold left); trip['weapon'] says what happened, for the report: a bot that found no weapon is not
    a bot the map was too hard for"""
    bot, level, cls = bot_of(io), trip['level'], getattr(bot_of(io), 'cls', None)
    w = trip['weapon'] = {'level': level, 'result': 'unknown', 'seen': 0, 'fit': 0}
    state.setdefault('weapons', []).append(w)
    power = TX.weapon_power_fn(io, cls)
    if power is None:
        w['note'] = 'no weapon numbers for the class'
        return a, gold
    found, why = await TX.found_look(io)
    hands = (found or {}).get('hands')
    if not isinstance(hands, dict):
        w['note'] = why or 'the helper reads no hands'
        return a, gold
    worn = TX.hand_weapon(hands)
    il, hand = int((worn or {}).get('il') or 0), (power(worn) if worn else 0) or 0
    w['hand_power'] = round(hand)
    allowed = TX.equip_fitter(io, cls, level)
    fits = lambda row: allowed(row) and (power(row) or 0) > 0
    trip['hands'] = hands
    if TX.weapon_held(hands, il, fits=fits, power=power, worn_power=hand) is not None:
        w['result'], w['note'] = 'kept', 'a better one is in the bag already'
        return a, gold
    if isinstance(slots, int) and slots < WEAPON_SLOTS:
        w['note'] = 'only %d free backpack slots' % slots
        return a, gold
    seen = set()

    def look(state_):
        rows = [e for e in state_.get('items') or [] if isinstance(e, dict) and e.get('sn') == 'Weapon']
        fresh = [e for e in rows if (w.get('rerolls', 0), e.get('i')) not in seen]
        seen.update((w.get('rerolls', 0), e.get('i')) for e in fresh)
        w['seen'] += len(fresh)
        w['fit'] += sum(1 for e in fresh if fits(e))
        better = TX.weapon_pick(rows, il, fits=fits, power=power, worn_power=hand)
        pays = TX.weapon_pick(rows, il, cap=min(TX.GEAR_WEAPON_CAP, max(0, gold - keep)), fits=fits, power=power, worn_power=hand)
        return pays, better, max([int(e.get('p') or 0) for e in rows] or [0])

    row, better, dear = look(a)
    short = TX.TW is not None and TX.TW.power_short(hand, level, cls)
    while better is None and short and io.alive() and w.get('rerolls', 0) < WEAPON_REROLLS:
        price = int(a.get('reroll') or 0)
        # a new stock costs half an armour piece of the level: only when a weapon can still be paid after it
        if price <= 0 or gold - keep < price + max(dear, 3 * price // (2 ** w.get('rerolls', 0))):
            w['note'] = 'no gold for a new stock (%d, %d to spend)' % (price, gold - keep) if price > 0 else 'no new stock left in this window'
            break
        await io.sleep(TX.GAMBLE_GAP)
        got = await io.request('gamble', 'reroll', {'w': a.get('w')}, ('state', 'result'), ANSWER)
        await io.sleep(1.0)
        again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        b = (again or {}).get('data') if isinstance(again, dict) else None
        if not isinstance(b, dict) or not b.get('items') or b.get('rerolls') == a.get('rerolls'):
            w['note'] = 'no new stock (%s)' % TX.gamble_refusal(got, b)
            a = b if isinstance(b, dict) and b.get('items') else a
            break
        a, gold = b, gold - price
        w['rerolls'], w['reroll_gold'] = w.get('rerolls', 0) + 1, w.get('reroll_gold', 0) + price
        row, better, dear = look(a)
    pick = row or better
    if pick is None:
        w['result'] = 'none' if short else 'kept'
        return a, gold
    w.update(id=pick.get('id'), il=int(pick.get('l') or 0), power=round(power(pick) or 0), price=int(pick['p']), spend=max(0, gold - keep))
    if row is None:
        w['result'] = 'gold'
        return a, gold
    if not io.alive():
        return a, gold
    await io.sleep(TX.GAMBLE_GAP)
    got = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), ANSWER)
    await io.sleep(1.0)
    again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
    b = (again or {}).get('data') if isinstance(again, dict) else None
    now = next((e for e in (b or {}).get('items') or [] if e.get('i') == row.get('i')), None) if isinstance(b, dict) else None
    if now is None or not now.get('sold'):
        w['result'], w['note'] = 'refused', TX.gamble_refusal(got, b)
        return (b if isinstance(b, dict) and b.get('items') else a), gold
    w['result'] = 'bag'   # until story_weapon_wear sees it in the hand
    trip['bought'].append('Weapon l%s for %d' % (row.get('l'), int(row['p'])))
    return b, gold - int(row['p'])


async def story_weapon_wear(io, state, trip):
    """the best weapon of the backpack onto the hand (tester_checks.wear_weapon), the one just bought or one of an earlier trip"""
    w = trip.get('weapon')
    hands = trip.pop('hands', None)
    if not w or hands is None or not io.alive() or not hasattr(io, 'wear') or w['result'] not in ('bag', 'kept'):
        return
    bot, cls = bot_of(io), getattr(bot_of(io), 'cls', None)
    found, _ = await TX.found_look(io)
    hands = (found or {}).get('hands') or hands
    power, worn = TX.weapon_power_fn(io, cls), TX.hand_weapon(hands)
    if w['result'] == 'bag' and worn and worn.get('id') == w.get('id'):
        w['result'] = 'worn'   # an empty hand takes it at the delivery
        return
    allowed = TX.equip_fitter(io, cls, getattr(bot, 'level', trip['level']))
    mine = TX.weapon_held(hands, int((worn or {}).get('il') or 0), fits=lambda r: allowed(r) and (power(r) or 0) > 0, power=power,
                          worn_power=(power(worn) if worn else 0) or 0)
    if mine is None:
        if w['result'] == 'bag':
            w['note'] = 'not in the backpack'
        return
    g = {'worn': 0, 'pieces': [], 'notes': []}
    if await TX.wear_weapon(io, g, mine, worn, room=False):   # never `!tester bag`: it gives potions
        if w['result'] == 'kept':
            w.update(id=mine.get('id'), il=mine.get('il'), power=round(power(mine) or 0), price=0)
        w['result'] = 'worn'
    else:
        w['note'] = '; '.join(g['notes'][:1])[:200]


def weapon_tally(looks):
    """a bot's weapon looks for the report: {'result': worn / bag / refused / gold / none / kept / unknown, 'looks', 'line'}, or None. The best
    result of the run counts, its last look with it is the line"""
    order = ('worn', 'bag', 'refused', 'gold', 'none', 'kept', 'unknown')
    if not looks:
        return None
    best = min((w.get('result') for w in looks), key=lambda r: order.index(r) if r in order else len(order))
    return {'result': best, 'looks': len(looks), 'line': weapon_line([w for w in looks if w.get('result') == best][-1])}


async def story_gear(io, ex, state, gambler, record, mana=100):
    """O1050: on foot to the Gambler, pieces bought with the bot's own gold (gear_buys), then the backpack's best pieces worn
    (tester_checks.gear_wear: the paper doll, the server's class and level rules). No gold grant, no helper walk"""
    bot = bot_of(io)
    level = getattr(bot, 'level', None)
    if not isinstance(level, int) or level < TX.GAMBLE_MIN:
        return 'foot'
    state['gear_at'] = level   # before any early end, so the level gate never asks again at once
    trip = {'level': level, 'bought': [], 'notes': []}
    record.setdefault('gear', []).append(trip)
    if not hasattr(io, 'request'):
        trip['notes'].append('no window requests on this client')
        return 'foot'
    how = await npc_leg(io, ex, state, gambler)
    if how != 'foot':
        return how
    bag = await potion_stock(io, trip, 'gold')
    gold = sum(trip.get('gold_bag', {}).get(k, 0) for k in ('bank', 'money')) if bag is not None else 0
    if bag is not None:
        bag = story_health(bot, bag[0]), bag[1]
    keep = trip['keep'] = potion_keep(bag, prices=(potion_tier('health', level)[3], potion_tier('mana', level)[3]), mana=mana)
    slots = trip.pop('gold_bag', {}).get('slots')
    last = state.setdefault('gear_l', {})
    purchased = {}
    before = None
    try:
        reply = await io.request('gamble', 'open', {}, ('state',), ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict):
            trip['notes'].append('no state in the Gambler window')
            return 'foot'
        a, gold = await story_weapon(io, state, trip, a, gold, keep, slots)
        buys = gear_buys(a.get('items'), last, gold, keep)
        if not buys:
            trip['notes'].append(gear_none_note(a.get('items'), last, gold, keep))
        elif hasattr(io, 'wear'):
            before, why = await TX.found_look(io)
            if not isinstance((before or {}).get('worn'), list):
                before = None
                trip['notes'].append('before purchase: ' + (why or 'missing worn slots'))
        for row in buys:
            if not io.alive():
                break
            await io.sleep(TX.GAMBLE_GAP)
            got = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), ANSWER)
            await io.sleep(1.0)
            again = await io.request('gamble', 'open', {}, ('state',), ANSWER)
            b = (again or {}).get('data') if isinstance(again, dict) else None
            now = next((e for e in (b or {}).get('items') or [] if e.get('i') == row.get('i')), None) if isinstance(b, dict) else None
            if now is not None and now.get('sold'):
                trip['bought'].append('%s l%s for %d' % (row.get('sn'), row.get('l'), int(row['p'])))
                last[row['sn']] = int(row.get('l') or 0)
                purchased[row['sn']] = row.get('id')
                a = b
            else:
                trip['notes'].append('%s not sold (%s)' % (row.get('sn'), TX.gamble_refusal(got, b)))
    finally:
        await io.request('gamble', 'close', {}, [], ANSWER)
        now_lv = getattr(bot, 'level', level)
        if isinstance(now_lv, int) and now_lv > state.get('gear_at', 0):
            state['gear_at'] = now_lv
    await story_weapon_wear(io, state, trip)
    if io.alive() and hasattr(io, 'wear'):
        # addItemEx can fill an empty slot before the first drag. Count only a matching
        # server id in that slot, never a sold flag, an old piece or a backpack delivery.
        initial = await TX.found_look(io) if purchased else None
        direct = trip['direct'] = []
        if initial and before is not None and initial[0] is not None:
            after = {w.get('s'): w.get('id') for w in initial[0].get('worn') or [] if isinstance(w, dict)}
            for slot, name in TX.slot_gaps(before).items():
                if purchased.get(name) and after.get(slot) == purchased[name]:
                    direct.append(name)
        trip['worn'] = len(direct) + await wear_bought(io, state, trip, initial=initial)
        if purchased and not trip['worn']:
            trip['notes'].append('no wear confirmed after purchase')
    log = getattr(getattr(bot, 'results', None), 'log', None)
    if callable(log):
        log(bot, 'do', 'gambler: bought %s; wore %d; weapon: %s' % (', '.join(trip['bought']) or 'nothing', trip.get('worn', 0),
                                                                    weapon_line(trip['weapon']) if trip.get('weapon') else 'not looked at'))
    return 'foot'


STORY_RECOVERIES = 2   # deaths a walk comes back from, at most one per target
# O1190: matrices 51802867597, 51836471752 and 51931697047 brought no bot of 45 through Act I; 31 walks ended in the temple, alive and with
# 50,000 to 60,000 gold, because one last-resort flee failed the target and with it the walk
STORY_FLEES = 2         # last-resort flees a walk comes back from in one target
STORY_WALK_FLEES = 6    # ... and in the whole walk
FLED = 'last-resort flee'   # how the reason of such a row begins


def fled_row(r):
    """True for a row (or a kept attempt of one) that ended in the counted last-resort flee"""
    return r.get('result') == 'fail' and str(r.get('reason') or '').startswith(FLED)


def attempts_of(r):
    """every attempt at a row's target in order, the row itself last"""
    return [*(r.get('attempts') or []), r]


def flees_of(rows):
    """the last-resort flees of the rows, the attempts a retry took the place of included"""
    return sum(1 for r in rows for a in attempts_of(r) if fled_row(a))


def dry_flee(r):
    """O1300: True for a flee for want of potions in a target the bot had not reached yet: those potions were drunk in the target before"""
    return fled_row(r) and '(potions)' in str(r.get('reason')) and r.get('reached') is False


def flees_counted(r):
    """the flees of a row and its attempts that count for STORY_FLEES"""
    return sum(1 for a in attempts_of(r) if fled_row(a) and not dry_flee(a))


def retry_story(state, region, bot):
    """Keep the failed row until the next login. A run ending before that login still reports the death."""
    if region['id'] != 'story' or not state['rows'] or state['teleports'] or STAGED[0]:   # O1343: after a death the bag is no longer the scenario's
        return False
    last = state['rows'][-1]
    return (last['result'] == 'fail' and last['reason'].startswith('died in combat')
            and last.get('deaths') == 1 and getattr(bot, 'died', False)   # the sum of its attempts: a second death in the target ends it
            and state.get('recoveries', 0) < STORY_RECOVERIES)


def retry_flee(state, region, bot):
    """O1190: a last-resort flee is a lost fight, not a lost walk: the bot stands in its temple alive, so it buys at the apothecary and
    walks back to the same target on foot. No teleport back, no quest reset; STORY_FLEES a target (flees_counted) and STORY_WALK_FLEES a walk"""
    if region['id'] != 'story' or not state['rows'] or state['teleports'] or getattr(bot, 'died', False):
        return False
    last = state['rows'][-1]
    return fled_row(last) and flees_counted(last) <= STORY_FLEES and state.get('flee_retries', 0) < STORY_WALK_FLEES


def flee_shop(region, t):
    """the apothecary of a target's act: its own, else the one another target of that act names"""
    own = t.get('restock') or t.get('shop')
    return own or next((x.get('restock') or x.get('shop') for x in region['targets']
                        if x.get('act_index') == t.get('act_index') and (x.get('restock') or x.get('shop'))), None)


async def flee_rest(io):
    """after a last-resort flee: the walk state of the lost fight goes (the trail leads nowhere from the temple), then the bot rests there
    as a person does, FLEE_WAIT to FLEE_REST_MAX seconds, until its pools are back"""
    bot = bot_of(io)
    bot.last_resort = None
    if hasattr(io, 'forget_fight'):
        io.forget_fight()
    began = io.now()
    while io.alive() and not run_ended(io) and io.now() - began < FLEE_REST_MAX:
        await io.sleep(1.0)
        health, mana, top = getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None)
        if (io.now() - began >= FLEE_WAIT and (health is None or health >= REST_HEALTH)
                and (not shield_bot(bot) or not top or mana is None or mana * 100 >= REST_MANA * top)):
            break


def own_respawn(bot, prior, start):
    """O1311: True where the server wakes a bot on its own gold after its death: the temple of its town, as the helper tells it. Only for a retry after a
    death; any other spot, and any other run, still has to be the start of the walk"""
    home = getattr(bot, 'home_spot', None)
    return bool(OWN_GOLD[0] and prior and prior.get('deaths') and not fled_row(prior) and home and start[2] == home[2] and cheb(start, home) <= 3)


async def walk_foot(io, ex, state, region):
    """Resume only after a confirmed death and normal login, or after a last-resort flee from the temple it led to. Never reset the
    quest or jump to the target."""
    if hasattr(io, 'chase'):
        await io.chase(False)
    expected = tuple(region['start'])
    woke = state['rows'][-1] if state.pop('credit_death', False) else None   # O1343: the row before this login: done, and the bot died after it
    if region.get('seals') and not state.get('travel'):
        state['travel'] = travel_state(region['seals'])
    for t in region['targets']:
        if state['done'].get(t['key']) == 'ok':
            continue
        prior = state.get('retry_row')
        if prior and prior['key'] != t['key']:
            raise ValueError('wrong story retry target')
        state['current'] = t['key']   # the stuck watch's target (story_walk)
        began = io.now()
        retries = state.get('foot_retries', 0)
        died0 = state['deaths_from'] = getattr(bot_of(io), 'deaths_total', 0) or 0
        state['target_at'] = began
        supplies = {}
        if region['id'] == 'story':
            # A timer or a cancelled task can end the walk before row() runs.
            state['pending_supplies'] = supplies
        after_flee = bool(prior) and fled_row(prior)
        if after_flee:
            await flee_rest(io)
        if region['id'] == 'story':
            await xp_note(io, state)
        start = await where(io)
        if after_flee and start:
            bot_of(io).last_pos = start   # the walks plan from the temple, not from the tile it fled
        goal = (t['x'], t['y'], t['z'])
        how = 'unexpected start'
        if region['id'] == 'story':
            io.step_events = {}
            for kept in ROUTE_KEPT:
                state.get(kept, {}).pop(ex.name, None)
        bot_of(io).last_resort = None   # testers.py keep_alive: one last-resort flee a target
        waited = getattr(io, 'skirmish_seconds', 0)
        near = 3 if region['id'] == 'story' and t['kind'] == 'boss' else near_of(t)
        leaving = None, None   # the bag read at the departure (approach_watch)
        credited = False   # the server gave the act for the boss's death
        reached = False    # O1300: it got to the target itself (dry_flee)
        kinds0, drunk0 = kinds_now(io, state), (getattr(bot_of(io), 'tally', None) or {}).get('potion:health', 0)
        trees = len(state.get('tree', []))
        if region['id'] == 'story':
            await story_tree(io, state)   # O1048
        if start is not None and (start == expected or ((prior or woke or not state['rows']) and start[2] == expected[2] and cheb(start, expected) <= 3)
                                  or own_respawn(bot_of(io), prior or woke, start)):
            how = 'foot'
            if prior:
                shop = flee_shop(region, t) if after_flee else t.get('restock') or t.get('shop')
                if shop:
                    shop = near_shop(shop, start)
                    how = await camp_supplies(io, ex, state, dict(shop, enough=None, road_health=road_goal(t, bot_of(io), shop)), supplies.setdefault('recovery', {}))
                    recovery_dry(state, supplies['recovery'], io.now())
            gate = {}
            if how == 'foot' and t.get('level'):
                supplies['level_gate'] = gate
                how = await level_gate(io, ex, state, t, gate)
                if not gate:
                    supplies.pop('level_gate')
            if how == 'foot' and t.get('restock') and not t.get('shop') and io.alive():
                # A last kill can level the bot just as it runs out. Check before crossing the next zone.
                for _ in range(RESTOCK_TRIES):
                    how, dry, _ = await credit_supplies(io, ex, state, t, supplies.setdefault('preparation', {}), state.get('dry'), departure=True)
                    if how != 'foot' or not dry or not 0 < dry.get('failed', 0) < RESTOCK_TRIES or not io.alive():
                        break
            geared = await gear_before_boss(io, state, t, supplies) if how == 'foot' else None
            if how == 'foot' and t.get('shop') and (geared or not (prior and 'recovery' in supplies and not gate) and await boss_stop(io, t, supplies, state)):
                stop = geared or (town_shop(t['shop'], await where(io), state) if t['shop'].get('towns') or state.get('travel') else t['shop'])
                for i in range(RESTOCK_TRIES):
                    trip = supplies
                    if i:
                        trip = {}
                        supplies.setdefault('shop_retries', []).append(trip)
                    how = await town_trip(io, ex, state, t, dict(stop, gambler=None) if i else stop, trip)
                    if how != 'foot' or not restock_failed(trip) or not io.alive():
                        break
            if region['id'] == 'story' and how == 'foot' and io.alive() and not fled_since(io, began) and not state['teleports']:
                held = supplies['departure'] = await potion_stock(io, supplies, 'departure')
                if t.get('restock') or t.get('shop'):
                    if held is None and io.alive():
                        held = supplies['departure'] = await potion_stock(io, supplies, 'departure')
                    least = BOSS_FLOOR if t['kind'] == 'boss' else POTION_RESERVE   # a hunt can go back to town, a boss fight cannot
                    if OWN_GOLD[0]:
                        least = 0, 0   # the Everfull flasks
                    if held is None:
                        how = 'departure stock unavailable'
                    elif held[0] < least[0] or (shield_bot(bot_of(io)) and held[1] < least[1]):
                        how = 'insufficient departure potions'
                        if 'stop_skipped' in supplies:
                            how += ' (the shop is %(cost)d mana potions away: %(why)s)' % supplies['stop_skipped']
                    else:
                        how = await stranded(io, t, held, state) or how
                        if how == 'foot':
                            sent = (getattr(bot_of(io), 'tally', None) or {}).get('potion:mana', 0)
                            await recover_before_pull(io)
                            sent = (getattr(bot_of(io), 'tally', None) or {}).get('potion:mana', 0) - sent
                            leaving = (held[0], held[1] - sent), supplies.get('departure_bag')
                elif held:
                    leaving = held, supplies.get('departure_bag')
            if how == 'foot' and io.alive() and not fled_since(io, began) and not state['teleports']:
                if OWN_GOLD[0]:
                    own_mark(bot_of(io), 'leaves', start_label(state, await where(io)))
                if t['kind'] == 'npc':
                    await seal_ride(io, ex, state, t)
                    how = await npc_leg(io, ex, state, t, near)   # beside it, else within its talk radius (review of #826)
                else:
                    how = await approach(io, ex, state, t, near, *leaving, supplies, flee_shop(region, t))
        if state.get('boss_dead') != t['key'] and how == 'foot' and region['id'] == 'story' and io.alive() and not fled_since(io, began) and not state['teleports']:
            if t['kind'] == 'npc':
                await io.npc_hi(t['n'], TE.NPC_WAIT)
            credit = supplies['credit'] = {}
            reached = True
            if t['kind'] == 'boss':
                own_mark(bot_of(io), 'boss')
            how = await story_credit(io, ex, state, t, credit)
            if not credit:
                supplies.pop('credit')
            credited = how == 'foot' and t['kind'] == 'boss'
            at = await where(io) if credited and io.alive() else None
            if at and not arrived(t, at, goal, near):
                # it kept its distance: back to the boss's spot. The act is won wherever it stands: a way that fails is noted, no failure
                supplies['boss_return'] = {'from': list(at), 'how': await continuous_leg(io, ex, state, dict(t, kind='spot'), near)}
        given = state.get('boss_dead') == t['key']
        if given:   # O1343: the act was given while the bot was off to the shop (town_trip); it does not walk back, and what befell it since is told beside it
            how, credited, reached = 'foot', True, True
        if region['id'] == 'story' and io.alive():
            supplies['arrival'] = await potion_stock(io, supplies, 'arrival')
        end = await where(io) if io.alive() else None
        if run_ended(io) and not given:
            state['walk_deaths'] = state.get('walk_deaths', 0) + max(0, (getattr(bot_of(io), 'deaths_total', 0) or 0) - died0)
            fold_walk(state, io, t)   # the retreats of a target the run's end cut off still count
            return  # the remaining targets are incomplete, not a path failure
        if given:
            pass
        elif getattr(bot_of(io), 'died', False):
            how = 'died in combat'
        elif last_resort(io):
            how = 'last-resort flee (%s)' % last_resort(io)
        elif not io.alive() or fled_since(io, began) or state['teleports']:
            how = 'interrupted'
        elif how == 'foot' and not (credited and end) and not arrived(t, end, goal, near):
            how = 'arrival not confirmed'
        ok = how == 'foot'
        # every death in the target (its level gate and supply trips too) is the story's (run 50965396987: 29 in the report, 41 in the console)
        died = max(0, (getattr(bot_of(io), 'deaths_total', 0) or 0) - died0)
        state['walk_deaths'] = state.get('walk_deaths', 0) + died
        result = row(state, t, 'ok' if ok else 'fail', '' if ok else (how if end is None else '%s at %s' % (how, end)), ex.name, io.now() - began,
            tries=1 + state.get('foot_retries', 0) - retries, extra={'start': start, 'end': end, 'supplies': supplies,
                          'blocked_spawns': list(state.get('blocked_spawns', {}).get(t['key'], [])),
                          'skirmish_seconds': getattr(io, 'skirmish_seconds', 0) - waited,
                          'step_events': getattr(io, 'step_events', {}),
                          'credit': state.get('credit', {}).get(t['key']), 'deaths': died, 'reached': reached,
                          'tree': state.get('tree', [])[trees:]})
        if region['id'] == 'story':
            result.update(route_report(state, ex.name))
        state.pop('pending_supplies', None)
        if given:
            state.pop('boss_dead')
        if region['id'] == 'story' and io.alive():
            await xp_note(io, state)
        if region['id'] == 'story':
            result['kinds'] = kinds_since(kinds0, kinds_now(io, state))
            if t['kind'] == 'zone' and ok:   # what this stage cost, for the next one (stage_need)
                drunk = (getattr(bot_of(io), 'tally', None) or {}).get('potion:health', 0) - drunk0
                state['stage_drunk'] = {'potions': drunk, 'secs': round(io.now() - began)}
        if prior:
            finish_retry(state, result)
        fold_walk(state, io, t)
        if not ok:
            break
        if given and (getattr(bot_of(io), 'died', False) or not io.alive()):
            state['credit_death'] = bool(died)   # the next login goes on with the next target (story_try)
            break
        expected = end


def kinds_now(io, state):
    """O1300: {monster: [looks as the target, of those beside the bot, seconds as the target, damage taken from it, kills]} so far"""
    bot, out = bot_of(io), {}
    for name, row3 in TC.aim_kinds(getattr(bot, 'fight_log', None)).items():
        out.setdefault(name, [0, 0, 0.0, 0, 0])[:3] = row3
    for name, n in (getattr(bot, 'hurt_by', None) or {}).items():
        out.setdefault(name, [0, 0, 0.0, 0, 0])[3] = n
    reads = (state.get('xp') or {}).get('reads') or []
    for name, n in ((reads[-1].get('by') if reads else None) or {}).items():
        out.setdefault(name, [0, 0, 0.0, 0, 0])[4] = n
    return out


def kinds_since(was, now):
    """kinds_now of one target: what came on top, as {monster: {looks, beside, secs, hurt, kills}}"""
    out = {}
    for name, new in now.items():
        diff = [b - a for a, b in zip(was.get(name) or [0] * 5, new)]
        if any(diff):
            out[name] = dict(zip(('looks', 'beside', 'secs', 'hurt', 'kills'), (*diff[:2], round(diff[2]), *diff[3:])))
    return out


async def xp_note(io, state):
    """O1190: a read of `!tester xp` (helper v95) into state['xp']: the level, the experience stage, the day's bonuses, and the kills with
    their experience before and after every bonus since the server started. The first read stays, the later ones take the last place"""
    r = await io.helper('xp', 'xp', ANSWER)
    if not isinstance(r, dict) or r.get('err') or not isinstance(r.get('level'), int):
        return
    reads = state.setdefault('xp', {'reads': [], 'events': {}})
    for e in r.get('events') or ():
        if isinstance(e, dict) and e.get('name'):
            reads['events'][str(e['name'])] = e.get('xp') or 1   # a run over midnight has both days
    reads['reads'][1:] = [{'at': io.now(), **{k: r.get(k) for k in ('level', 'stage', 'kills', 'base', 'got', 'by')}}]


def xp_fold(xp, rows):
    """the experience of one story walk for the report: 'events' {name: multiplier}, 'stage' the engine's rate at the first and last level,
    'mult' the experience a kill really gave over the same kill with no bonus, 'kills_hour', 'per_kill' (base experience of a kill),
    'levels_hour' of the whole walk, 'gates' [[target, from, to, levels an hour]] of each level wait. None with no read"""
    gates = []
    for r in rows:
        for part in attempts_of(r):
            g = (part.get('supplies') or {}).get('level_gate') or {}
            if g.get('secs') and isinstance(g.get('to'), int) and g['to'] > g.get('from', g['to']):
                gates.append([r['key'], g['from'], g['to'], round((g['to'] - g['from']) * 3600.0 / g['secs'], 1)])
    reads = (xp or {}).get('reads') or []
    if not reads:
        return {'events': {}, 'gates': gates} if gates else None
    first, last = reads[0], reads[-1]
    secs = last['at'] - first['at']
    kills, base, got = (max(0, (last.get(k) or 0) - (first.get(k) or 0)) for k in ('kills', 'base', 'got'))
    return {'events': dict(xp.get('events') or {}), 'stage': [first.get('stage'), last.get('stage')], 'gates': gates,
            'from': first['level'], 'to': last['level'], 'secs': round(secs), 'kills': kills,
            'mult': round(got / base, 2) if base else None, 'per_kill': round(base / kills) if kills else None,
            'kills_hour': round(kills * 3600.0 / secs) if secs > 0 else None,
            'levels_hour': round((last['level'] - first['level']) * 3600.0 / secs, 1) if secs > 0 else None}


def xp_text(xp):
    """an xp_fold as the reports print it"""
    if not isinstance(xp, dict):
        return 'not read'
    said = ['%s x%g' % (n, m) if m != 1 else '%s (no experience)' % n for n, m in sorted((xp.get('events') or {}).items())]
    out = 'bonuses of the day: %s' % (', '.join(said) or 'none')
    if xp.get('levels_hour') is not None:
        out += '; engine rate x%s to x%s; level %s to %s, %s levels an hour; %s kills an hour, %s base experience a kill, x%s after every bonus' % (
            *('?' if s is None else '%g' % s for s in xp['stage']), xp['from'], xp['to'], xp['levels_hour'], xp['kills_hour'],
            *('?' if xp.get(k) is None else xp[k] for k in ('per_kill', 'mult')))
    return out


def zone_counts(sub):
    """O1266: {target key: {'retreats', 'lost' (of them, from a fight the bot was losing), 'flees', 'deaths'}} of a story bot, so that a bot that
    leaves in time does not hide a place that is too hard"""
    out = {}

    def add(key, kind):
        out.setdefault(key or '?', {'retreats': 0, 'lost': 0, 'flees': 0, 'deaths': 0})[kind] += 1
    for r in sub.get('retreats') or ():
        add(r.get('key'), 'retreats')
        if r.get('lost'):
            add(r.get('key'), 'lost')
    for r in sub.get('rows') or ():
        for a in attempts_of(r):
            if fled_row(a):
                add(r.get('key'), 'flees')
    for d in sub.get('death_log') or ():
        add(d.get('target'), 'deaths')
    return out


def zone_text(zones):
    """zone_counts as the reports print it, '' without any"""
    return '; '.join('%s: %d retreat(s), %d from a lost fight, %d flee(s), %d death(s)' % (
        str(k).split(':')[-1], z['retreats'], z['lost'], z['flees'], z['deaths']) for k, z in sorted((zones or {}).items()))


def flee_text(v):
    """the flees and the attempts of a story_fold entry, and where they were (zone_counts); a story that came through with a flee says so"""
    n = v.get('flees') or 0
    zones, low = zone_text(v.get('zones')), v.get('low') or {}
    under = '. Under %d %% health %d time(s): 30 s on it lived %d, died %d; the flee rule said go in %d' % (
        TC.FLEE_AT, low['n'], low['lived'], low['died'], low['losing']) if low.get('n') else ''   # O1315
    return '%s%d last-resort flee(s), %d walk(s) back after one, %d after a death; %d attempt(s) at %d target(s)%s' % (
        'THROUGH ONLY AFTER A FLEE: ' if v.get('done') and n else '', n, v.get('flee_retries') or 0, v.get('death_retries') or 0,
        v.get('attempts') or 0, (v.get('ok') or 0) + (v.get('fail') or 0), under + ('. By zone: ' + zones if zones else ''))


def fold_walk(state, io, t):
    """the walking retreats and the boxed-in spots of the io (testers.py retreat_if_due) since the last target, into the state's
    movement (movement_summary). Live run 50846565845: 22 retreats in the activity log, "0 walking retreat(s)" in the report"""
    # The story can fold twice or end without a row. Drain only confirmed
    # refusals, leaving the per-row step_events intact for diagnosis.
    refused = getattr(io, 'walk_refusals', 0)
    if refused:
        state['step_refused'] = state.get('step_refused', 0) + refused
        io.walk_refusals = 0
    for key, attr in (('retreats', 'walk_retreats'), ('boxed', 'walk_stuck'), ('retreat_notes', 'retreat_notes')):
        got = getattr(io, attr, None)
        if got:
            state.setdefault(key, []).extend(dict(r, key=t['key']) for r in got)
            setattr(io, attr, [])


STUCK_TILES = 8        # tiles walked since the last mark that count as progress for the stuck watch


def story_marks(state, io):
    """Targets done, level, tile and server-confirmed kills for the active objective."""
    bot = bot_of(io)
    at = getattr(bot, 'last_pos', None) or getattr(bot, 'pos', None)
    credit = state.get('credit', {}).get(state.get('current')) or {}
    return len(state['rows']), getattr(bot, 'level', None), tuple(at) if at else None, credit.get('kills') or 0


HELD_TILES = 24   # O1266: a story bot that stays within these tiles for STORY_STUCK seconds with no kill credit and no target done is stuck


def held_due(watch, marks, now, gated=False, stuck=STORY_STUCK):
    """O1266: True for a bot that fights on one spot and gets no further: levels and steps to and fro are no progress on the way to its target
    (local run of 2026-12-28: a Warrior 34 min and a Mystic 17 min in a loop of retreats, "0 s since progress" all along). `gated`: it hunts
    for a level the target asks for (level_gate)"""
    target, _, pos = marks[:3]
    mark = target, marks[3] if len(marks) > 3 else 0
    held = watch.get('held')
    if gated or held is None or held[0] != mark or (pos is not None and (
            held[1] is None or pos[2] != held[1][2] or cheb(pos, held[1]) > HELD_TILES)):
        watch['held'] = mark, pos if pos is not None else held and held[1], now
        return False
    return now - held[2] >= stuck


def stuck_due(watch, marks, now, stuck=STORY_STUCK):
    """Reset only on confirmed gains or a new position. A lost reading is not progress."""
    old = watch.get('marks')
    target, level, pos = marks[:3]
    kills = marks[3] if len(marks) > 3 else 0
    if old is None or target != old[0]:
        watch.update(level=0, kills=0, positions=[])
    gained = (level or 0) > watch['level'] or kills > watch['kills']
    watch['level'] = max(watch['level'], level or 0)
    watch['kills'] = max(watch['kills'], kills)
    recent = watch['positions']
    if gained:
        recent.clear()
    moved = pos is not None and pos not in recent and (
        not recent or pos[2] != recent[-1][2] or cheb(pos, recent[-1]) >= STUCK_TILES)
    if moved:
        recent.append(pos)
        del recent[:-8]
    if old is None or target != old[0] or gained or moved:
        watch['marks'], watch['at'] = marks, now
        return False
    return now - watch['at'] >= stuck


def trip_back(trip, spot):
    """True when the bot is where the trip to the shop began"""
    return bool(trip['spot'] and spot) and spot[2] == trip['spot'][2] and cheb(spot, trip['spot']) <= HELD_TILES


def progress_due(state, watch, marks, now, stuck=STORY_STUCK):
    """O1326: (stuck_due, held_due, since when) of a story bot. A trip to the shop (town_trip) and the way back to the spot it left are no progress
    toward the target: the clocks of the spot stop when it leaves and go on when it is back, else the same trip over and over kept a walk alive for
    good. The trip has clocks of its own, and one of TRIP_MOST seconds ends the walk whatever happened on it. A level on the trip counts for
    the spot once it is back (a level between two trips is progress; without a trip it is none for held_due), and one after the shop ends the trip"""
    trip, old = state.get('trip'), watch.get('trip')
    if trip is not old:
        if old:
            _trip_over(watch, old, old['back'] or (trip or {}).get('at', now), marks)
        if trip:
            _trip_gain(watch, marks)
            watch.update(trip=trip, gains=marks, away={})
    if trip:
        old = watch['gains']
        if marks[0] != old[0] or trip['done'] and ((marks[1] or 0) > (old[1] or 0) or marks[3] > old[3]):
            _trip_over(watch, trip, now, marks)
        elif trip['done'] and (trip['back'] is not None or not trip['spot'] or trip_back(trip, marks[2])):
            _trip_over(watch, trip, now if trip['back'] is None else trip['back'], marks)
        else:
            if now - trip['at'] >= TRIP_MOST:
                watch['long'] = True
                return False, True, trip['at']
            return _clocks(watch['away'], marks, now, state, stuck)
        state['trip'] = None
    return _clocks(watch, marks, now, state, stuck)


TRIP_MOST = 1800.0   # the longest trip to the shop, there and back


def _clocks(watch, marks, now, state, stuck):
    still = stuck_due(watch, marks, now, stuck)
    held = held_due(watch, marks, now, bool(state.get('gating')), stuck) and not still
    return still, held, watch['held'][2] if held else watch['at']


def _trip_gain(watch, marks):
    level = marks[1] or 0
    if level > watch.get('trip_level', level):
        watch.pop('held', None)
    watch['trip_level'] = max(level, watch.get('trip_level', level))


def _trip_over(watch, trip, until, marks):
    """the clocks of the spot go on: the seconds from trip['at'] to `until` do not count"""
    on = lambda since: since + max(0.0, until - max(since, trip['at']))
    if 'at' in watch:
        watch['at'] = on(watch['at'])
    if watch.get('held'):
        watch['held'] = watch['held'][:2] + (on(watch['held'][2]),)
    watch['trip'] = None
    _trip_gain(watch, marks)


async def story_open(io, state, act):
    """a bot set at story act `act` > 0: `!tester campaign act N` (TEST ONLY) marks the acts before as done, so their gates let it
    through; True when the helper did it (act 0: nothing to mark)"""
    if not act:
        return True
    r = await io.helper('campaign act %d' % act, 'campaign', ANSWER)
    if isinstance(r, dict) and not r.get('err'):
        return True
    state.setdefault('errors', []).append('campaign act %d: %s' % (act, r.get('err') if isinstance(r, dict) else 'no answer'))
    return False


ROUTE_KEPT = ('route_end', 'route_legs', 'route_blocks')   # per bot, of the target it is on (route_report)


def finish_retry(state, result):
    """the row of the attempt that went before becomes result['attempts'][-1], each attempt with its own numbers; the row has the sums"""
    prior = state.pop('retry_row')
    before = prior.pop('attempts', [])
    keys = ('deaths', 'secs', 'tries')
    for key in keys:
        prior[key] = prior.get(key, 0) - sum(a.get(key, 0) for a in before)
    result['attempts'] = [*before, prior]
    for key in keys:
        result[key] = result.get(key, 0) + sum(a.get(key, 0) for a in result['attempts'])


async def story_walk(io, ex, state, region, stuck=STORY_STUCK, poll=30.0):
    """story_try until the walk ends or waits for a login: after a last-resort flee (retry_flee) the same bot goes on at once"""
    while True:
        outcome = await story_try(io, ex, state, region, stuck, poll)
        if outcome != 'fled':
            return outcome
        log = getattr(getattr(bot_of(io), 'results', None), 'log', None)
        if callable(log):
            log(bot_of(io), 'do', 'story: fled to the temple, buys and walks back to %s (flee %d of the walk)' % (
                state['rows'][-1]['key'], state.get('flee_retries', 0) + 1))


async def story_try(io, ex, state, region, stuck=STORY_STUCK, poll=30.0):
    """walk_foot of one bot with a stuck watch: no target done, no new kill credit or level and under STUCK_TILES walked in `stuck` seconds ends the
    walk; the target it was on gets a 'fail' row "stuck" and state['stuck'] the spot. Returns story_outcome's word, 'stuck', 'recovering'
    (a death: the next login goes on) or 'fled' (a last-resort flee: story_walk goes on)"""
    if state.pop('retry_pending', False):
        prior = state['retry_row'] = state['rows'].pop()
        del state['done'][prior['key']]
        for kept in ROUTE_KEPT:   # on the prior row already: what is kept from here on is the new attempt's
            state.get(kept, {}).pop(getattr(ex, 'name', ''), None)
        if fled_row(prior):   # its own count: neither a death nor a leg walked again
            state['flee_retries'] = state.get('flee_retries', 0) + 1
        else:
            state['recoveries'] = state.get('recoveries', 0) + 1
            state['foot_retries'] = state.get('foot_retries', 0) + 1
    task = asyncio.ensure_future(walk_foot(io, ex, state, region))
    try:
        outcome = await _story_watch(io, ex, state, region, task, stuck, poll)
        if outcome == 'failed' and retry_story(state, region, bot_of(io)) and not run_ended(io):
            state['retry_pending'] = True
            return 'recovering'
        if outcome == 'ended' and state.get('credit_death') and not STAGED[0] and state.get('recoveries', 0) < STORY_RECOVERIES and not run_ended(io):
            state['recoveries'] = state.get('recoveries', 0) + 1
            return 'recovering'
        if outcome == 'failed' and retry_flee(state, region, bot_of(io)) and io.alive() and not run_ended(io):
            state['retry_pending'] = True
            return 'fled'
        return outcome
    finally:
        if not task.done():
            task.cancel()   # the bot's own task was cancelled (a death, the run's end): the walk goes with it
        boss_row(state, region, getattr(ex, 'name', ''), io)
        prior = state.get('retry_row')
        if prior:
            if prior['key'] in state['done']:
                finish_retry(state, state['rows'][-1])
            else:   # a timeout or disconnect during recovery cannot erase the death
                # O1261: nor does the death hide where the cut attempt gave out (QA review of #1047)
                prior.setdefault('cut_attempts', []).append(route_report(state, getattr(ex, 'name', '')))
                state['rows'].append(state.pop('retry_row'))
                state['done'][prior['key']] = 'fail'
        t = next((t for t in region['targets'] if t['key'] == state.get('current')), None)
        if t is not None:
            fold_walk(state, io, t)   # a cut walk's retreats live on this io only: the next login has a new one


async def _story_watch(io, ex, state, region, task, stuck, poll):
    watch = {}
    state['trip'] = None   # a trip that a death or a flee cut is not this try's
    while not task.done():
        marks = story_marks(state, io)
        still, held, since = progress_due(state, watch, marks, io.now(), stuck)
        timed_out = still or held
        # run.json's live view (testers.py worldwalk_setup links it as run['story_progress'][bot]): small, saved every few seconds
        state.setdefault('progress', {}).update(rows=marks[0], ok=sum(1 for r in state['rows'] if r['result'] == 'ok'),
                                                planned=state.get('planned'), current=state.get('current'), level=marks[1],
                                                at=list(marks[2]) if marks[2] else None, since=round(io.now() - since))
        if timed_out:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            at = story_marks(state, io)[2]
            t = next((t for t in region['targets'] if t['key'] == state.get('current')), None)
            if t is not None:
                fold_walk(state, io, t)   # the cancelled walk_foot never folded the retreats of the target it stuck on
            if boss_row(state, region, getattr(ex, 'name', ''), io):
                return story_outcome(state, region)
            if t is not None and t['key'] not in state['done']:
                name = getattr(ex, 'name', '')
                extra = {'end': list(at) if at else None, 'step_events': dict(getattr(io, 'step_events', {})),
                         'supplies': state.pop('pending_supplies', {})}
                extra.update(route_report(state, name))
                what = ('a trip to the shop not over', TRIP_MOST) if watch.get('long') else ('no way made' if held else 'no progress', stuck)
                row(state, t, 'fail', 'stuck: %s in %d min at %s' % (what[0], what[1] // 60, ','.join(map(str, at)) if at else '?'),
                    name, io.now() - since, extra=extra)
            state.setdefault('stuck', []).append({'key': state.get('current'), 'at': list(at) if at else None})
            return 'stuck'
        t0 = io.now()
        await io.sleep(poll)
        # io.sleep ends at once while the bot is dead or logging in; a fake clock's sleep does not yield: the walk runs between looks
        await asyncio.sleep(0 if io.now() - t0 >= poll else 1.0)
    task.result()
    return story_outcome(state, region)


def story_outcome(state, region):
    """how a walk_foot that ended by itself ended: 'done' (every target ok), 'failed' (a target failed: a death, a flee, no arrival)
    or 'ended' (the run's clock stopped it before the last target)"""
    keys = [t['key'] for t in region['targets']]
    if keys and all(state['done'].get(k) == 'ok' for k in keys):
        return 'done'
    if any(r['result'] == 'fail' for r in state['rows']):
        return 'failed'
    return 'ended'


def story_refused(state, region, bot=''):
    """`!tester campaign act N` refused: the walk's first target fails with the helper's answer (FAIL in the verdict, the reason
    in the report's last target), the others are not reached"""
    if region['targets'] and not state['rows']:
        row(state, region['targets'][0], 'fail', 'story open refused: %s' % ((state.get('errors') or ['?'])[-1]), bot)


def story_cut(state, region, bot='', io=None):
    """a story walk cut by a death or a disconnect before its target's row: that target fails (the run did not end, the bot did)"""
    t = next((t for t in region['targets'] if t['key'] == state.get('current')), None)
    if t is not None and io is not None:
        fold_walk(state, io, t)   # its retreats until the cut
    if t is not None and t['key'] not in state['done']:
        row(state, t, 'fail', 'the walk was cut: death or disconnect', bot, extra=route_report(state, bot))


def potion_flow(rows):
    """(health, mana) potions of a story walk from its bag reads (the supplies of its rows) in the order they were taken: the level
    gate's trips, the departure, the trips of the walk to a hunt (supplies['approach']),
    the kill step's trips and its last field read (supplies['credit']), the arrival. The first read, the
    potions the shops delivered (each stop's read after less its read at the counter), the last read and the net use (first + bought
    - last). open: the walk's last target has no arrival read (a death, a cut run), so the use is a lower bound; never under 0 (a level's
    gift of potions is no purchase). None: no read"""
    reads, bought = [], [0, 0]
    for r in (part for target_row in rows for part in attempts_of(target_row)):
        s = r.get('supplies') or {}
        credit = s.get('credit') or {}
        gate = s.get('level_gate') or {}
        prep = s.get('preparation') or {}
        road = s.get('approach') or {}
        stops = ([s.get('recovery') or {}] + list(gate.get('restocks') or []) + [{'held': gate.get('held')}]
                 + list(prep.get('restocks') or []) + [{'held': prep.get('held')}]
                 + [dict(s, departure=None, arrival=None)]
                 + list(s.get('shop_retries') or []) + [{'departure': s.get('departure')}]
                 + list(road.get('restocks') or []) + [{'held': road.get('held')}]
                 + list(credit.get('restocks') or []) + [{'held': credit.get('held')}, {'arrival': s.get('arrival')}])
        for st in stops:
            for k in ('held', 'before', 'at_shop', 'after', 'departure', 'arrival'):
                v = st.get(k)
                if isinstance(v, (list, tuple)) and len(v) == 2:
                    reads.append(tuple(v))
            if isinstance(st.get('at_shop'), (list, tuple)) and isinstance(st.get('after'), (list, tuple)):
                for i in (0, 1):
                    bought[i] += max(0, st['after'][i] - st['at_shop'][i])
    if not reads:
        return None
    first, last = reads[0], reads[-1]
    walked = [r for r in rows if r.get('result') != 'skip']
    end = (walked[-1].get('supplies') or {}).get('arrival') if walked else None
    return {'first': list(first), 'bought': bought, 'last': list(last), 'used': [max(0, first[i] + bought[i] - last[i]) for i in (0, 1)],
            'open': not isinstance(end, (list, tuple))}


def test_gold(setup, supply):
    """the gold a story bot got for the test, none of it earned: 'setup' the bank gold of --story-act (story_gold), 'helper' the first
    login's bank gold, 'kit' the starter kit's own coins. helper and kit are None while the helper never said (`info` supply)"""
    s = supply if isinstance(supply, dict) else {}
    out = {'setup': int(setup or 0), 'helper': s.get('gold'), 'kit': s.get('kitGold')}
    out['total'] = out['setup'] + int(s.get('gold') or 0) + int(s.get('kitGold') or 0)
    if OWN_GOLD[0]:   # O1308: the prologue's pay and the kit are what every player has; only what the helper adds would be test gold
        out = {'start': {'prologue': out['setup'], 'kit': out['kit']}, 'setup': 0, 'helper': out['helper'], 'kit': 0, 'total': int(s.get('gold') or 0)}
    return out


def start_weapon_text(w, stats=None):
    """the weapon the helper put in the hand of a story bot of Act I (tester_helper.lua T.firstUnique), for the log and the report"""
    if w.get('later'):
        return 'starts with the weapon of the kit; the first unique comes at kill %s, %s counted for the prologue' % (w['later'], w.get('from'))
    if not w.get('name'):
        return 'starts without the first unique: %s' % w.get('why')
    base = (stats or {}).get(w.get('id')) or {}
    power = 'attack %s' % w['atk'] if w.get('atk') else 'wand damage %s' % base['wand'] if base.get('wand') else 'attack %s' % (base.get('attack') or '?')
    return 'starts with %s (item %s, %s), the first unique of the game for its class and level%s' % (
        w['name'], w.get('id'), power, '' if w.get('worn') else '; NOT in the hand: %s' % w.get('why'))


LOGIN_LINE = 'bot login: '        # tools/ci/live_testers.sh shows these lines, and no other, in the job log while the bots run
LOGIN_FAIL = 'bot login FAIL: '


def kit_told(kit):
    """O1307: (the text of an act's set, True when every piece is worn). `kit` the helper's T.kitNow: {act, why, rows: [slot, id, name, id worn now, why]}"""
    kit = kit if isinstance(kit, dict) else {}
    rows = [r for r in kit.get('rows') or [] if isinstance(r, list) and len(r) >= 4]
    if not rows:
        return 'set of the act: NO, %s' % (kit.get('why') or 'the helper named none'), False
    lost = [r for r in rows if not r[1] or r[1] != r[3]]
    text = 'set of act %s: %s' % (kit.get('act'), ', '.join('%s %s (item %s)' % (r[0], r[2], r[1]) for r in rows if r not in lost) or 'nothing worn')
    if not lost:
        return text + ', complete: yes', True
    return '%s, complete: NO, missing %s' % (text, ', '.join('%s %s (item %s; worn %s%s)' % (
        r[0], r[2], r[1], r[3] or 'nothing', '; %s' % r[4] if len(r) > 4 and r[4] else '') for r in lost)), False


def login_line(name, cls, level, hand, weapon, need, kit=None, need_kit=False):
    """O1303: a bot's first login for the job log -> (line, True when the run may go on). `hand` what it holds now (tester_helper.lua T.hand),
    `weapon` the first unique the game's rule chose for it (T.firstUnique; only in Act I), `need` True when the run asks for it.
    `kit` the set of Acts II to VI it wears now (T.kitNow, O1307), `need_kit` True when the run asks for it: the line then tells the set.
    Letters, digits and plain signs only: no name can start a second line or a workflow command"""
    hand, weapon = hand if isinstance(hand, dict) else None, weapon if isinstance(weapon, dict) else {}
    holds = 'not told by the helper' if hand is None else 'empty' if not hand.get('id') else '%s (item %s)' % (hand.get('name') or '?', hand['id'])
    good = bool(hand and hand.get('unique') and weapon.get('name') and hand.get('id') == weapon.get('id'))
    if weapon.get('name'):
        want = 'expected unique: %s' % ('yes' if good else 'NO, it should be %s (item %s)' % (weapon['name'], weapon.get('id')))
    elif weapon.get('later') and OWN_GOLD[0]:   # O1308: asked for at that kill, not at the login (testers.py own_unique)
        good, want = True, 'expected unique: at kill %s, %s counted for the prologue' % (weapon['later'], weapon.get('from'))
    elif weapon or need:
        want = 'expected unique: NO, %s' % (weapon.get('why') or 'the helper named none')
    else:
        want = 'expected unique: none in this run'
    whole = True
    if kit or need_kit:
        want, whole = kit_told(kit)
    text = '%s, %s, level %s, hand: %s, %s' % (name, cls, level, holds, want)
    text = re.sub(r"[^\w '.,:;()-]", '?', re.sub(':{2,}', ':', text))[:600 if kit else 300]
    ok = (good or not need) and (whole or not need_kit)
    return (LOGIN_LINE if ok else LOGIN_FAIL) + text, ok


def test_potions(supply):
    """the potions a story bot got for the test: 'kit' [health, mana] of its first login, None while the helper never said, 'refill' True where the helper tops them up for
    nothing (`!tester bag`): every run but one on its own gold (O1308) or with --real-cap (O1340)"""
    s = supply if isinstance(supply, dict) else {}
    kit = [s.get('health'), s.get('mana')]
    return {'kit': kit if None not in kit else None, 'refill': not OWN_GOLD[0] and REAL_CAP[0] is None}


def test_potions_text(p):
    kit = p.get('kit')
    return '%s; %s' % ('starter kit: %d health + %d mana, TEST potions, given once' % tuple(kit) if kit else 'starter kit: not told by the helper',
                       'the helper also tops them up for nothing in town and between fights (TEST potions, not counted here)' if p.get('refill') else 'no other potion is given')


def gold_text(g):
    """a test_gold as the reports print it"""
    if not isinstance(g, dict):
        return ''
    if isinstance(g.get('start'), dict):
        return "player's starting gold: %s of the prologue + %s of the kit; test gold: %s" % (
            *('?' if g['start'].get(k) is None else format(g['start'][k], ',') for k in ('prologue', 'kit')), g.get('total'))
    return '%s (%s setup, %s helper, %s kit)' % tuple('?' if g.get(k) is None else g[k] for k in ('total', 'setup', 'helper', 'kit'))


def story_fold(run, mine, name, deaths=0, level=None, extra=None):
    """one bot's story state (mine: testers.py WORLDWALK['foot'][name]) into the run's worldwalk state: its rows (the not reached ones
    skips), its numbers in run['story'][name] (acts, targets, deaths, retries, stuck, outcome, the last target and its reason, level)
    and its retreats, boxed spots, blocked spawns, stuck spots and errors with the run's. `extra`: the bot's session numbers
    (deaths_session: every death of the run, room_fails, potions_sent: the use packets), kept beside them"""
    sub, region = mine['state'], mine['region']
    deaths = max(int(deaths or 0), int(sub.get('walk_deaths') or 0))
    not_reached(sub, [region], name)
    run['rows'].extend(sub['rows'])
    run['done'].update({'%s|%s' % (name, k): v for k, v in sub['done'].items()})
    run['teleports'] = run.get('teleports', 0) + sub.get('teleports', 0)
    run['deaths'] = run.get('deaths', 0) + deaths
    run['not_reached'] = run.get('not_reached', 0) + sub.get('not_reached', 0)
    run['step_refused'] = int(run.get('step_refused') or 0) + int(sub.get('step_refused') or 0)
    for k in ('retreats', 'retreat_notes', 'boxed', 'stuck', 'errors', 'death_targets', 'death_log'):
        if sub.get(k):
            run.setdefault(k, []).extend(dict(v, bot=name) if isinstance(v, dict) else '%s: %s' % (name, v) for v in sub[k])
    for k, v in (sub.get('blocked_spawns') or {}).items():
        run.setdefault('blocked_spawns', {}).setdefault(k, []).extend(v)
    t = totals(sub)
    last = next((r for r in reversed(sub['rows']) if r['result'] != 'skip'), None)
    # Keep unfinished reads after all completed attempts without awarding a target.
    measured = sub['rows']
    if 'pending_supplies' in sub:
        measured = [*measured, {'supplies': sub['pending_supplies']}]
    run.setdefault('story', {})[name] = {
        'acts': region.get('acts'), 'planned': t['planned'], 'ok': t['ok'], 'fail': t['fail'], 'not_reached': t['not reached'],
        'deaths': deaths, 'retries': sub.get('foot_retries', 0), 'stuck': len(sub.get('stuck') or []), 'outcome': mine.get('outcome'),
        'level': level, 'secs': sum(r.get('secs', 0) for r in sub['rows']),
        'last': {'key': last['key'], 'result': last['result'], 'reason': last['reason']} if last else None,
        'done': bool(t['planned']) and t['ok'] == t['planned'], 'potions': potion_flow(measured),
        'weapon': weapon_tally(sub.get('weapons')),   # the weapon it bought itself, or why none
        'flees': flees_of(sub['rows']), 'zones': zone_counts(sub), 'flee_retries': sub.get('flee_retries', 0), 'death_retries': sub.get('recoveries', 0),
        'attempts': sum(len(attempts_of(r)) for r in sub['rows'] if r['result'] != 'skip'),   # every try at a target, the failed ones too
        'xp': xp_fold(sub.get('xp'), sub['rows']),
        'travel': travel_fold(sub),   # O1266: by waypoint and Town Portal, no helper teleport and no flee among them
        'credit_waits': dict(sub.get('credit_waits') or {})}   # s each kill step's wait reached (CREDIT_WAIT, grown by CREDIT_IDLE)
    if extra:
        run['story'][name].update(extra)
        if own_faults(run['story'][name]) or extra.get('staged'):
            run['story'][name]['done'] = False   # O1311: through, but not on what a player has; O1343: a staged scenario is no act
        if 'deaths_session' in extra:
            run['deaths_session'] = run.get('deaths_session', 0) + int(extra['deaths_session'] or 0)
    return run['story'][name]


def weight(region):
    """the walk a region asks, in plain units: a target, more for one that crosses a floor or a long way"""
    w = 0
    for t in region['targets']:
        w += {'stairs': 6, 'zone': 3, 'boss': 3, 'gate': 3, 'portal': 2, 'court': 2}.get(t['kind'], 1)
    return w


def assign(regions, bots):
    """{bot name: [region ids]}: the heaviest region first, each onto the bot with the least to walk (ties by the bot's order); the same
    regions and bots give the same split"""
    out = {b: [] for b in bots}
    if not bots:
        return out
    load = {b: 0 for b in bots}
    for r in sorted(regions, key=lambda r: (-weight(r), r['id'])):
        b = min(bots, key=lambda b: (load[b], bots.index(b)))
        out[b].append(r['id'])
        load[b] += weight(r)
    for b in bots:   # each bot walks its regions in the world's order
        order = [r['id'] for r in regions]
        out[b].sort(key=order.index)
    return out


def new_state(regions, split):
    return {'regions': [{k: r[k] for k in ('id', 'kind', 'name', 'start')} for r in regions], 'split': split,
            'planned': sum(len(r['targets']) for r in regions), 'rows': [], 'teleports': 0, 'deaths': 0, 'explore': TE.new_world(),
            'done': {}, 'gone': {},
            **({'staged': STAGED[0]} if STAGED[0] else {}),   # O1343: the report is judged by a process that never saw the option
            # O1008: the city temples (a flee, a death and the end of a skip put the bot there)
            'temples': [[r['name'], list(r['start'])] for r in regions if r.get('kind') == 'city' and r.get('start')]}


def temple_of(state, p):
    """O1008: (name, tiles) of the city temple within TEMPLE_NEAR of `p` on its floor, else None"""
    if p is None:
        return None
    best = None
    for name, at in (state or {}).get('temples') or []:
        if at[2] == p[2] and cheb(at, p) <= TEMPLE_NEAR and (best is None or cheb(at, p) < best[1]):
            best = (name, cheb(at, p))
    return best


def start_label(state, p):
    """O1008: a try's start for the report: the tile, and the temple it stands in"""
    if p is None:
        return '?'
    tp = temple_of(state, p)
    return '%s%s' % (','.join(str(c) for c in p), ' (in the temple of %s)' % tp[0] if tp else '')


def recheck_of(state, key):
    """O1240: the book of a target skipped in round 1: {'result': None | 'ok' | 'fail' | 'skip', 'walks': guarded walks begun, ...}"""
    return state.setdefault('recheck', {}).setdefault(key, {'result': None, 'walks': 0})


def recheck_totals(state):
    """O1240: of the targets skipped in round 1: confirmed by a later walk, failed on a guarded walk, still unconfirmed. A planned skip
    (the NPC of a system that is off) and a target the run never reached are not among them"""
    out = {'ok': 0, 'fail': 0, 'left': 0}
    book = state.get('recheck') or {}
    for r in state.get('rows') or []:
        if r['result'] != 'skip' or r.get('optional') or str(r.get('reason', '')).startswith('not reached'):
            continue
        got = (book.get(r['key']) or {}).get('result')
        out[got if got in ('ok', 'fail') else 'left'] += 1
    return out


def row(state, t, result, reason='', bot='', secs=0.0, tries=1, again=0, extra=None):
    """a target's result. Round 1 (again 0) is the verdict's row; a later round (again N) is kept apart in state['again'] (the last
    AGAIN_KEEP rows) and counted, with the targets whose result changed from round 1 in state['changed']"""
    d = {'key': t['key'], 'kind': t['kind'], 'region': t['region'], 'name': t.get('n'), 'at': [t['x'], t['y'], t['z']], 'result': result,
         'reason': str(reason)[:160], 'bot': bot, 'secs': int(secs), 'tries': tries}
    if t.get('optional'):
        d['optional'] = True
    if extra:
        d.update(extra)
    if again:
        d['round'] = again
        ag = state.setdefault('again', [])
        ag.append(d)
        del ag[:-AGAIN_KEEP]
        c = state.setdefault('again_counts', {'ok': 0, 'fail': 0, 'skip': 0})
        c[result] = c.get(result, 0) + 1
        first = state['done'].get(t['key'])
        if first == 'skip':
            # O1240: a place skipped in round 1 (the bot fled or died) is confirmed by any later walk that is ok; only a guarded walk
            # may call it a failure of the map
            rec = recheck_of(state, t['key'])
            if rec['result'] != 'ok' and (result == 'ok' or again == RECHECK_ROUND):
                rec.update(d, first=first)
        if first in ('ok', 'fail') and result in ('ok', 'fail') and first != result:
            ch = state.setdefault('changed', {})
            ch[t['key']] = dict(d, first=first)
        return d
    state['rows'].append(d)
    state['done'][t['key']] = result
    return d


# ------------------------------------------------------------------------------------------------ in game
def cheb(a, b):
    return TE.cheb(a, b)


async def where(io):
    """the bot's tile (helper `campaign state`), or None"""
    r = await io.helper('campaign state', 'campaign', ANSWER)
    if isinstance(r, dict) and r.get('home'):
        bot_of(io).home_spot = TE.pos_of(r['home'])   # the temple the server wakes it in (own_respawn)
    return TE.pos_of(r.get('pos')) if isinstance(r, dict) else None


async def go(io, state, at, why):
    """the TEST ONLY step to a free tile beside `at` (helper `campaign go`), counted; -> the new tile or None"""
    r = await io.helper('campaign go %d %d %d' % tuple(at), 'campaign', ANSWER)
    state['teleports'] += 1
    TE.note_fallback(state['explore'], why)
    if not isinstance(r, dict) or r.get('err'):
        return None
    await io.sleep(0.5)
    return TE.pos_of(r.get('pos'))


async def finish(io, goal, near):
    """the last tiles by `path pos` (the engine's path to within one tile of the goal): `path toward` takes no teleport, hole or stair
    as its goal, so the walk to one ends here; -> 'foot' or why not"""
    halt = getattr(io, 'walk_halt', None)
    for _ in range(3):
        if not io.alive():
            return 'gone'
        if halt and halt():
            return 'fled'
        r = await io.helper('path pos %d %d %d' % tuple(goal), 'path', ANSWER)
        if not isinstance(r, dict):
            return 'no answer'
        if r.get('here') or (r.get('dist') is not None and r['dist'] <= max(1, near)):
            return 'foot'
        if r.get('err'):
            return str(r['err'])[:40]
        steps = TX.raid_path_steps(r.get('path'), diagonal=True)   # O1008
        if not steps:
            return 'an empty path'
        await io.walk(steps)
    if not io.alive():
        return 'gone'
    if halt and halt():
        return 'fled'
    # The third approach can succeed too. Confirm it from the server.
    actual = await where(io)
    return 'foot' if actual and actual[2] == goal[2] and cheb(actual, goal) <= max(1, near) else 'far'


def route_stats(state):
    return state.setdefault('routes', {'planned': 0, 'none': 0, 'walked': 0, 'doors': 0, 'replans': 0, 'plain': 0, 'misread': 0,
                                       'doors_open': 0})


def legs_from(router, here, path, avoid=None):
    """the waypoints of a route (tester_worldroute.legs). O1011: the first leg is searched from where the bot stands, not from the
    route's first tile one step on (router.route leaves the start out); `here` is never a waypoint of its own"""
    full = ([tuple(here)] + list(path)) if here is not None and tuple(here) != tuple(path[0]) else list(path)
    if avoid:   # the engine's search would take the taken tile again (it leaves creatures out): legs that do not cross it
        wps = TWR.legs(full, router.walkable, router.doors, avoid=avoid)
    else:
        wps = TWR.legs(full, router.walkable, router.doors)
    return [w for w in wps if here is None or tuple(w) != tuple(here)] or [path[-1]]


def route_legs(router, here, goal, near, avoid=None):
    """the route and its waypoints: legs the engine's own search finds (tester_worldroute.legs, O991); (None, []) with no route.
    O1007: `avoid`, tiles found taken in game"""
    path = router.route(here, goal, near, avoid) if avoid else router.route(here, goal, near)
    if path is None:
        return None, []
    return path, legs_from(router, here, path, avoid)


async def plan_route(router, here, goal, near, avoid=None):
    """route_legs in a worker thread (a long way over a continent takes a few seconds; the other bots walk on meanwhile)"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, route_legs, router, here, goal, near, avoid)


def taken_next(path, at, wp):
    """O1007: the tile the bot could not step onto: the one after `at` on the route towards waypoint `wp` (None when `at` is not on
    it or is the waypoint). Live run 49094677243: in the Ostenvale plaza the bot stood south of Mordecai Ashwager and every plan led
    out by the same tile; the walk ended there for Warden Ysolde and then for the portal to the suburbs ("stuck" at 40828,40980)"""
    if at is None or path is None:
        return None
    at = tuple(at)
    try:
        i = path.index(at)
    except ValueError:
        return None
    if i + 1 >= len(path) or at == tuple(wp):
        return None
    return tuple(path[i + 1])


async def door_closed(io, wp):
    """O1001: is the door of the map file at `wp` still closed in game (`!tester tile`: solid)? The router reads the doors from the map
    file, closed; once a bot opened one it stays open, and the use packet with the closed door's client id was refused: 203 "cannot
    use object" of live run 49074680966 (222 uses of the 32 doors of the world, most of them the two temple doors of Brenmoor on the
    walks out of the temple after a flee). True when the helper does not say (the use as before)"""
    r = await io.helper('tile %d %d %d' % tuple(wp), 'tile', ANSWER)
    if isinstance(r, dict) and not r.get('err') and r.get('solid') is not None:
        return bool(r['solid'])
    return True


async def snap(io, rs, at, wp, nxt, router):
    """O1008: onto the waypoint `wp` the bot stands one tile off. `path toward` walks to within one tile of a near goal (the
    helper's pathTo maxD 1), so every leg ended a tile short, but tester_worldroute.legs checks the next leg by the engine's search
    from the waypoint itself. From the tile beside it the search can fail (the 512 nodes, the search box): the offline replica of live
    run 49117697622 (the bot's own walk_to on the map with the helper's answers) ended 8 legs out of the Brenmoor temple at
    40193,40623 "no path", as the live walks did. Step onto the approach tile before changing floors too: otherwise the bot
    can be two tiles from the stair and the helper answers "another floor" (run 49202170718).
    -> True when a step was sent (counted in routes['snapped'])"""
    if at is None or nxt is None or at[2] != wp[2] or cheb(at, wp) != 1:
        return False
    if nxt[2] != wp[2] and nxt not in router.jumps.get(wp, ()):
        return False
    if not (router.walkable(wp) or router.door(wp) is not None):
        return False
    done, _refused = await io.walk([(wp[0] - at[0], wp[1] - at[1])])
    rs['snapped'] = rs.get('snapped', 0) + 1
    if not done:
        rs['snap_refused'] = rs.get('snap_refused', 0) + 1
    return True


async def alternate_approach(io, router, rs, at, blocked, landing, started):
    """After a refused approach step, try neighbouring tiles that serve this exact landing."""
    if at is None or at[2] == landing[2] or landing in router.jumps.get(at, ()):
        return at
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        p = (at[0] + dx, at[1] + dy, at[2])
        if p == blocked or landing not in router.jumps.get(p, ()):
            continue
        if not io.alive() or fled_since(io, started):
            break
        await io.walk([(dx, dy)])
        rs['stair_attempts'] = rs.get('stair_attempts', 0) + 1
        here = await where(io)
        if here != at:
            if here == p and not fled_since(io, started):
                rs['stair_alternates'] = rs.get('stair_alternates', 0) + 1
            return here
    return at


async def approach_blocked_leg(io, path, at, wp, previous):
    """A pack can block the far end of a leg before any monster is beside us. Approach along
    this leg by ordinary steps, stopping short of the waypoint. Never cross floors here."""
    if at is None or at[2] != wp[2] or cheb(at, wp) <= WP_NEAR:
        return
    start = path.index(previous) + 1 if previous is not None else 0
    end = path.index(wp)
    # On a short leg the first three-tile fallback is already beside us.
    # Ask for a tile next to the obstruction so the normal fight wait can run.
    gaps = (0, 1, 2) if cheb(at, wp) < 5 else (3, 6)
    for gap in gaps:
        if end - start < gap or cheb(at, wp) <= gap + 1:
            break
        mid = path[end - gap]
        if mid[2] != at[2] or (gap and cheb(at, mid) >= cheb(at, wp)):
            break
        if await finish(io, mid, 1) != 'no path':
            break


async def players_beside(io, router, at):
    """Only solid players count. A player on the trail is not a monster to wait 90 seconds fighting."""
    taken = set()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            p = (at[0] + dx, at[1] + dy, at[2])
            if p == at or not router.walkable(p):
                continue
            tile = await io.helper('tile %d %d %d' % p, 'tile', ANSWER)
            if isinstance(tile, dict) and tile.get('who') == 'player' and TE.step_obstacle(at, tile) == 'occupied':
                taken.add(p)
    return taken


async def pack_beside(io, router, at):
    """O1011: is a creature on a tile beside `at` the map walks, outside a protection zone (a monster, not an NPC of a plaza)? The
    helper's `tile` answer names a creature on the tile (Tile:getTopCreature). The first one found answers"""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            p = (at[0] + dx, at[1] + dy, at[2])
            if (dx, dy) == (0, 0) or not router.walkable(p):
                continue
            r = await io.helper('tile %d %d %d' % p, 'tile', ANSWER)
            if isinstance(r, dict) and r.get('creature') and r.get('who') not in ('player', 'npc') and not r.get('pz'):
                return True
    return False


def leg_open(router, at, wp):
    """O1261: the tiles of the engine's own search from `at` to within a tile of `wp` on the empty map, or None when it gives up (its 512
    nodes): then the leg is too long for the place the bot stands on, else something the map does not know closes it"""
    return TWR.engine_path(router.walkable, tuple(at), tuple(wp), 1, TWR.search_dist(at, wp))


async def leg_blocker(io, tiles):
    """O1261: the first of `tiles` taken in game -> {'tile', 'who'} ('monster', 'player', 'npc', or why a step is refused), or None. The
    helper tells the kind of the creature, not its name"""
    for p in tiles:
        r = await io.helper('tile %d %d %d' % tuple(p), 'tile', ANSWER)
        if not isinstance(r, dict) or r.get('err'):
            continue
        why = TE.step_obstacle(TE.pos_of(r.get('pos')), r)   # its own `pos`: a tile further on is no stale leg
        if why in ('occupied', 'solid', 'missing ground'):
            return {'tile': list(p), 'who': r.get('who') or why}
    return None


def leg_done(state, name, wp):
    """O1261: the legs a walk finished, in order, for the report row of its target: the count and the last LEGS_KEPT waypoints"""
    d = state.setdefault('route_legs', {}).setdefault(name, {'done': 0, 'last': []})
    d['done'] += 1
    d['last'] = (d['last'] + [list(wp)])[-LEGS_KEPT:]


async def mend_leg(io, state, router, name, at, left, wp, spots, avoid):
    """O1261: a leg ended "no path" though the map has a way. Run 52066290664: five bots on the way to Grael. A retreat had put three of
    them off the waypoint their next leg was cut from; the goal 12 to 26 tiles off was past the engine's 512 nodes, and the walk
    aimed at it until its plans ran out. `at`: where the bot stands now, `left`: where the leg began.
    -> True: plan again from the bot's own tile (short legs the engine finds from there), at once when the leg was too long or the bot
    moved, after a short wait when something stands in the way; False: this spot had its LEG_WAITS"""
    rs = route_stats(state)
    note = {'bot': name, 'from': list(at), 'to': list(wp)}
    tiles = leg_open(router, at, wp)
    if tiles is None or at != left:
        note['why'] = 'off the stair' if at[2] != wp[2] else 'too long' if tiles is None else 'moved'
        rs['leg_splits'] = rs.get('leg_splits', 0) + 1
    else:
        n = spots.get(at, 0) + 1
        if n > LEG_WAITS:
            return False
        spots[at] = n
        note['why'] = 'taken'
        by = await leg_blocker(io, tiles)
        if by:
            note.update(by)
            if n > 1:   # still there after a wait: the next plan goes round it (a plan with no way round forgets it again)
                avoid.add(tuple(by['tile']))
        note['wait'] = n * LEG_WAIT
        rs['leg_waits'] = rs.get('leg_waits', 0) + 1
        await io.sleep(n * LEG_WAIT)
    kept = state.setdefault('route_blocks', {}).setdefault(name, [])
    kept.append(note)
    del kept[:-LEGS_KEPT]
    return True


def route_report(state, name):
    """O1261: what the story row of the target `name` was on says of its walk, whatever ended it (the clock and a cut too): the legs done in
    order, the legs that ended "no path" with their cause ([]: none) and the last leg that gave out (None: none did)"""
    return {'route_legs': state.get('route_legs', {}).get(name) or {'done': 0, 'last': []},
            'route_blocks': state.get('route_blocks', {}).get(name) or [],
            'last_route_obstacle': state.get('route_end', {}).get(name)}


def story_end_note(outcome):
    """what a story bot says while it waits in the temple: "through" only when every target is ok (story_outcome 'done')"""
    return 'its story is through' if outcome == 'done' else 'its story ended (%s)' % (outcome or 'no outcome')


async def guard_clear(io, state):
    """O1240: a guarded walk (O1240) takes the monsters round the bot off the way (`!tester campaign clear`, TEST ONLY) and goes on.
    Live run 52334227548: 21 places failed "no path" with the bot boxed in where it could not kill the pack in time, though the map had a
    route to each. The monsters come back by their spawns; a boss stays. -> how many went: 0 means no monster closes the way"""
    if not getattr(bot_of(io), 'world_guard', False):
        return 0
    r = await io.helper('campaign clear', 'campaign', ANSWER)
    n = r.get('cleared') if isinstance(r, dict) and not r.get('err') else 0
    n = n if isinstance(n, int) else 0
    state['guard_cleared'] = state.get('guard_cleared', 0) + n
    return n


async def wait_pack(io, state, router, wp=None):
    """O1011: the bot stays where it stands while monsters are beside it (it fights them: the rotation, the helper's aim; chase stays
    off), up to PACK_WAIT seconds, looking every PACK_POLL. -> 'clear', 'progress' through a gap, 'still' or 'fled'"""
    rs = route_stats(state)
    rs['pack_waits'] = rs.get('pack_waits', 0) + 1
    t0 = io.now()
    halt = getattr(io, 'walk_halt', None)
    while io.now() - t0 < PACK_WAIT:
        if halt and halt():
            return 'fled'
        await io.sleep(PACK_POLL)
        if not io.alive() or fled_since(io, t0) or (halt and halt()):
            return 'fled'
        # A retreat can outlast the poll window and finish on a different tile.
        moved = hasattr(io, 'retreat_if_due') and await io.retreat_if_due()
        if not io.alive() or fled_since(io, t0) or (halt and halt()):
            return 'fled'
        here = await where(io)
        if here is None or not io.alive() or fled_since(io, t0) or (halt and halt()):
            return 'fled'
        if wp is not None and wp[2] == here[2] and cheb(here, wp) <= WP_NEAR:
            rs['pack_progress'] = rs.get('pack_progress', 0) + 1
            return 'progress'
        if moved:
            continue
        if not await pack_beside(io, router, here):
            rs['pack_clear'] = rs.get('pack_clear', 0) + 1
            return 'clear'
        # A sustained fight can leave a way forward long before the last neighbour is gone.
        # Give the initial pack time to thin out, then ask the engine for a walk at each poll.
        if wp is None or wp[2] != here[2] or io.now() - t0 < PACK_PROBE:
            continue
        rs['pack_probes'] = rs.get('pack_probes', 0) + 1
        r = await io.helper('path pos %d %d %d' % tuple(wp), 'path', ANSWER)
        if not isinstance(r, dict) or r.get('err') or not r.get('path'):
            continue
        steps = TX.raid_path_steps(r['path'], diagonal=True)
        if not steps or fled_since(io, t0) or not io.alive():
            continue
        rs['pack_paths'] = rs.get('pack_paths', 0) + 1
        await io.walk(steps)
        after = await where(io)
        if not io.alive() or fled_since(io, t0):
            return 'fled'
        if after is not None and after[2] == wp[2] and cheb(after, wp) <= WP_NEAR:
            rs['pack_progress'] = rs.get('pack_progress', 0) + 1
            return 'progress'
    return 'still'


async def walk_route(io, ex, state, t, near):
    """O988: the walk by the map's route (ROUTES['router']): planned from where the bot stands, walked waypoint by waypoint by
    tester_explore.walk_watch, a closed door on the way opened by use; up to REPLANS plans. -> 'foot', NO_WAY (no route on the map),
    why not, or None without a router"""
    router = ROUTES.get('router')
    if router is None:
        return None
    rs = route_stats(state)
    started = io.now()
    goal = (t['x'], t['y'], t['z'])
    how = 'far'
    avoid = set()
    k, plans, packs, queues = 0, REPLANS, 0, 0
    fixes, spots = 0, {}   # O1261
    clears = 0   # O1240
    pack_at = None
    best_distance = None
    while k < plans:
        k += 1
        here = await where(io)
        if here is None:
            return 'no answer'
        if here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
            return 'foot'
        if here[2] == goal[2]:
            distance = cheb(here, goal)
            best_distance = distance if best_distance is None else min(best_distance, distance)
        path, wps = await plan_route(router, here, goal, near, avoid)
        rs['planned'] += 1
        if k > 1:
            rs['replans'] += 1
        if path is None and avoid:
            # A temporary obstruction can close the only corridor. Retry the original route within the
            # existing plan budget. Only a search without exclusions can establish a missing connection.
            avoid.clear()
            path, wps = await plan_route(router, here, goal, near)
            rs['planned'] += 1
            rs['replans'] += 1
        if path is None:
            rs['none'] += 1
            return NO_WAY
        rs['walked'] += 1
        how = 'foot'
        for i, wp in enumerate(wps):
            if not io.alive():
                return 'gone'
            leg_at = await where(io)
            if i and await snap(io, rs, leg_at, wps[i - 1], wp, router):
                before_step = leg_at
                leg_at = await where(io)
                if wp[2] != before_step[2] and leg_at == before_step:
                    leg_at = await alternate_approach(io, router, rs, leg_at, wps[i - 1], wp, started)
            # The beat loop can send the bot back to town during a leg. Save only an observed
            # position, never the planned waypoint or a temple read after the flee.
            if fled_since(io, started):
                return 'fled'
            if i and leg_at is not None and leg_at[2] == wps[i - 1][2] and cheb(leg_at, wps[i - 1]) <= WP_NEAR:
                keep_anchor(io, state, ex.name, started, leg_at, goal)
            door = router.door(wp)
            if door is not None:
                if await door_closed(io, wp):
                    if leg_at is not None and leg_at[2] == wp[2] and cheb(leg_at, wp) > 1:
                        # O1008: the use reaches one tile; the bot stood 2 tiles off the door (the waypoint before it reached
                        # within WP_NEAR), the use did nothing and the closed door was "no path" (Brenmoor's plaza door 40155,40610)
                        rs['door_far'] = rs.get('door_far', 0) + 1
                        await finish(io, wp, 1)
                    rs['doors'] += 1
                    await io.use_at(wp, door[0], door[1], 0.8)
                else:
                    rs['doors_open'] = rs.get('doors_open', 0) + 1
            how = await TE.walk_watch(io, ex, state['explore'], dict(t, kind='spot', x=wp[0], y=wp[1], z=wp[2]),
                                      0 if door is not None else WP_NEAR)
            if how in ('fled', 'gone'):
                return how
            if fled_since(io, started):
                return 'fled'
            if how == 'foot':
                leg_done(state, ex.name, wp)
            if how != 'foot':
                at = await where(io)
                if how == 'no path' and door is None and at == leg_at:
                    await approach_blocked_leg(io, path, at, wp, wps[i - 1] if i else None)
                    if fled_since(io, started):
                        return 'fled'
                    at = await where(io)
                if at is not None and at[2] == wp[2] and cheb(at, wp) <= WP_NEAR:
                    leg_done(state, ex.name, wp)
                    how = 'foot'
                    continue
                # O1008: where the route walk of this bot gave out, kept for the row of a failing try
                state.setdefault('route_end', {})[ex.name] = [list(at) if at else None, list(wp), how]
                if how in PACK_HOW and at and queues < 6 and getattr(io, 'step_events', {}).get('occupied'):
                    players = await players_beside(io, router, at)
                    if players:
                        avoid.update(players)
                        queues += 1
                        plans += 1
                        rs['queues'] = rs.get('queues', 0) + 1
                        # Stagger retries even if exclusions close the only passage and the next plan clears them.
                        await io.sleep(1.0 + queues * 0.5 + sum(map(ord, ex.name)) % 7 * 0.25)
                        if not io.alive() or fled_since(io, started):
                            return 'fled'
                        if hasattr(io, 'retreat_if_due'):
                            await io.retreat_if_due()
                        break
                if how in PACK_HOW and clears < GUARD_CLEARS and await guard_clear(io, state):
                    clears += 1
                    plans += 1   # its own bound (GUARD_CLEARS), not one of REPLANS
                    break
                # Replanning can clear one group and reach a different one without wait_pack seeing the gap.
                # Bound repeated waits at the same spot separately from the route-wide PACK_MAX.
                if packs and at is not None and (at[2] != pack_at[2] or cheb(at, pack_at) >= STUCK_TILES):
                    packs = 0
                if (how in PACK_HOW and packs < PACK_WAITS and plans - REPLANS < PACK_MAX and at is not None
                        and await pack_beside(io, router, at)):
                    # O1011: a monster pack round the bot: the engine's search leaves no way (live runs 49142230795 / 49163868206:
                    # among the Werelionesses at 41020,41052,7 and the Elder Bloodjaws at 41776,40701,5, "no path" to a waypoint 2
                    # tiles off, every try). The bot fights where it stands (its rotation, the helper's aim) and plans again after
                    if not packs:
                        pack_at = at
                    got = await wait_pack(io, state, router, wp if door is None else None)
                    if got == 'fled':
                        return 'fled'
                    if got == 'progress':
                        packs = 0  # the next waypoint is a different fight; PACK_MAX still bounds the route
                        leg_done(state, ex.name, wp)
                        how = 'foot'
                        continue
                    plans += 1
                    packs = packs + 1 if got == 'still' else 0
                    break
                # the stair of the next floor is asked for from beside it: a retreat can have put the bot off it too
                off_stair = (how == 'another floor' and i and at is not None and at[2] == wps[i - 1][2] != wp[2]
                             and cheb(at, wps[i - 1]) > WP_NEAR)
                if ((how == 'no path' and door is None and at is not None and at[2] == wp[2] or off_stair) and fixes < LEG_FIXES
                        and await mend_leg(io, state, router, ex.name, at, leg_at, wp, spots, avoid)):
                    if not io.alive() or fled_since(io, started):
                        return 'fled'
                    fixes += 1
                    plans += 1   # its own bound (LEG_FIXES), not one of REPLANS
                    break
                # A retreat can put the waypoint out of reach after a long advance.
                # Only a new best distance earns a replan, within the shared route cap.
                if (how in PACK_HOW and at and at[2] == goal[2] and best_distance is not None
                        and cheb(at, goal) + STUCK_TILES <= best_distance and plans - REPLANS < PACK_MAX):
                    best_distance = cheb(at, goal)
                    plans += 1
                    rs['advances'] = rs.get('advances', 0) + 1
                if how == 'far':
                    break   # an out-of-range waypoint says nothing about the next tile
                # O1007: the bot did not leave its tile: the next tile of the route is taken in game; the next plan goes round it
                nxt = taken_next(path, at, wp) if at is not None and leg_at is not None and tuple(at) == tuple(leg_at) else None
                if nxt is not None and nxt != goal:
                    avoid.add(nxt)
                    rs['avoided'] = rs.get('avoided', 0) + 1
                break
        if how == 'foot':
            here = await where(io)
            if here is not None and here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
                return 'foot'
            if here is not None and here[2] == goal[2] and cheb(here, goal) <= FINISH:
                # A waypoint may end one tile outside the boss radius.
                # The final direct approach can be blocked by a fresh pack too.
                how = await finish(io, goal, near)
                if how in PACK_HOW and io.alive() and clears < GUARD_CLEARS and await guard_clear(io, state):
                    clears += 1
                    plans += 1
                    continue
                if how not in PACK_HOW or not io.alive() or packs >= PACK_WAITS or plans - REPLANS >= PACK_MAX:
                    return how
                at = await where(io)
                if fled_since(io, started):
                    return 'fled'
                if not at or at[2] != goal[2] or not await pack_beside(io, router, at):
                    return how
                if await wait_pack(io, state, router) == 'fled':
                    return 'fled'
                packs += 1
                pack_at = at
                plans += 1
                continue
            how = 'far'
    return how


async def around(io, ex, state, router, goal, near, how):
    """O999: the last tiles failed (`path pos` "no path", stuck): the map's other walkable tiles beside the goal, nearest the bot first,
    each walked to by `path toward` (it takes a plain tile as its goal), up to AROUND of them. A creature or another bot on the tile the
    engine aimed at (live run 49034546621: lago_de_fogo in an open plaza, "no path" in 14 s) no longer ends the walk. -> 'foot' or `how`"""
    here = await where(io)
    if here is None or here[2] != goal[2] or cheb(here, goal) > FINISH:
        return how
    ring = [(goal[0] + dx, goal[1] + dy, goal[2]) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]
    ring = sorted((p for p in ring if router.walkable(p) and p != tuple(here)), key=lambda p: (cheb(p, here), p))
    for p in ring[:AROUND]:
        state['around'] = state.get('around', 0) + 1
        got = await TE.walk_watch(io, ex, state['explore'], {'kind': 'spot', 'k': 'spot', 'x': p[0], 'y': p[1], 'z': p[2], 'n': 'beside the goal',
                                                             'key': 'around'}, 0)
        if got in ('gone', 'fled'):
            return got
        here = await where(io)
        if here is not None and here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
            state['around_ok'] = state.get('around_ok', 0) + 1
            return 'foot'
    return how


async def walk_to(io, ex, state, t, near):
    """the walk on foot to `t`: by the map's route when the run has one (walk_route), else (or when the route was walked and gave
    out) in up to WALKS calls of tester_explore.walk_watch while each gets nearer, the last tiles by `path pos`; O999: when those fail
    near the goal, the other tiles beside it (around); -> 'foot' or why not"""
    routed = await walk_route(io, ex, state, t, near)
    if routed in ('foot', 'gone', 'fled'):   # O1011: a flee in a fight wait: the try's own flee rule takes it
        return routed
    if routed is not None:
        route_stats(state)['plain'] += 1
    how = await walk_plain(io, ex, state, t, near)
    router = ROUTES.get('router')
    if how in ('gone', 'fled'):
        return how
    if how != 'foot' and routed not in (None, NO_WAY) and router is not None:
        how = await around(io, ex, state, router, (t['x'], t['y'], t['z']), near, how)
    if routed == NO_WAY:
        if how == 'foot':   # the plain legs found a way the router did not: the router misread a tile (the report counts it)
            route_stats(state)['misread'] += 1
            return how
        return NO_WAY
    return how


async def walk_plain(io, ex, state, t, near):
    """the plain legs: up to WALKS calls of tester_explore.walk_watch while each gets nearer, the last tiles by `path pos`"""
    best, how = None, 'far'
    goal = (t['x'], t['y'], t['z'])
    for _ in range(WALKS):
        how = await TE.walk_watch(io, ex, state['explore'], t, near)
        if how in ('foot', 'gone', 'fled'):
            return how
        here = await where(io)
        if here is None:
            return 'no answer'
        if here[2] == goal[2] and cheb(here, goal) <= max(near, 1):
            return 'foot'
        if here[2] == goal[2] and cheb(here, goal) <= FINISH:
            return await finish(io, goal, near)
        if how != 'far':
            return how
        d = cheb(here, goal) + 100 * abs(here[2] - goal[2])
        if best is not None and d >= best:
            return 'far'
        best = d
    return how


def step_plan(here, at, k=0):
    """O999: the steps from `here` onto `at` beside it. A diagonal goes as one diagonal step (testers.py STEP_BYTES 0x6A-0x6D): the two
    cardinal steps of TJ.step_toward ran into a blocked tile beside three portals of live run 49034546621 (the east step refused, the north
    one left the bot west of the portal). A later try `k` sends the cardinal order whose middle tile the map's router can walk, the other
    order after it. On the tile itself the bot steps off to a walkable side and back on (a ladder put it on the hole of its cave)"""
    if here is None:
        return []
    at = tuple(at)
    dx, dy = at[0] - here[0], at[1] - here[1]
    if here[2] != at[2]:
        return []
    router = ROUTES.get('router')
    if (dx, dy) == (0, 0):
        sides = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]
        free = [d for d in sides if router is None or router.walkable((at[0] + d[0], at[1] + d[1], at[2]))]
        if not free:
            return []
        d = free[k % len(free)]
        return [d, (-d[0], -d[1])]
    if max(abs(dx), abs(dy)) > 1:
        return TJ.step_toward(here, at)
    if not (dx and dy) or k == 0:
        return [(dx, dy)]
    orders = [[(dx, 0), (0, dy)], [(0, dy), (dx, 0)]]
    if router is not None:
        orders.sort(key=lambda o: not router.walkable((here[0] + o[0][0], here[1] + o[0][1], here[2])))
    return orders[(k - 1) % 2]


async def step_on(io, at, tries=1, state=None):
    """from beside `at` onto it; -> True when a step was sent. O995: with `tries` > 1 a step that left the bot on its own tile (the
    engine dropped it: live run 48980742083 "landed" three portals one tile west of them, where the walk ended, with no server line)
    is sent again, counted in state['steps_again']. O999: the steps by step_plan (one diagonal step; the bot on the tile itself steps
    off and back on); a try that moved the bot to another tile beside `at` is also tried again"""
    sent = False
    for k in range(max(1, tries)):
        here = await where(io)
        steps = step_plan(here, at, k)
        if not steps:
            return sent
        if here is not None and tuple(here) == tuple(at) and state is not None:
            state['steps_off'] = state.get('steps_off', 0) + 1
        for dx, dy in steps:
            await io.step(dx, dy)
            await io.sleep(0.35)
        sent = True
        await io.sleep(SETTLE)
        if k + 1 >= tries:
            break
        after = await where(io)
        if after is None or tuple(after) == tuple(at) or after[2] != here[2] or cheb(after, at) > 1:
            break
        if state is not None:
            state['steps_again'] = state.get('steps_again', 0) + 1
    return sent


def bot_of(io):
    """O995: the bot of an io (testers.py ExploreIO keeps the server texts and the flees on io.bot), else the io itself"""
    return getattr(io, 'bot', None) or io


def heard_n(io):
    return getattr(bot_of(io), 'recent_n', 0) or 0


def last_flee(io):
    """O995: the monotonic time of the bot's newest flee (testers.py flee_log), or None"""
    log = getattr(bot_of(io), 'flee_log', None) or []
    return log[-1][0] if log else None


def fled_since(io, t0):
    """a flee since t0; also True when a level gate leg's mana potions ran low (supplies_low): every walk loop breaks off as on a flee"""
    t = last_flee(io)
    return (t is not None and t >= t0) or supplies_low(io) or bool(last_resort(io))


def last_resort(io):
    """the reason of the foot campaign's last-resort flee (testers.py keep_alive, tester_core.foot_last_flee) taken in this target,
    else None: every walk, wait and gate loop ends at once (fled_since, walk_halt), the target ends; walk_foot clears it"""
    got = getattr(bot_of(io), 'last_resort', None)
    return got[1] if got else None


async def restock(io, state=None):
    """O1001: the bot in the temple after a flee tops its potions up as a person buys them in town: `!tester bag` (the helper tops the
    potions up to their number, as at a login) and `!tester info` (the bot's potion ids again: O823 set a kind to 0 when the engine found
    none in the bags, and nothing asked again). Live run 49074680966: the three shield bots drank 114 to 134 mana potions, ran out at
    06:22, 06:25 and 07:22, and fled on their mana every 30 s from then on (Aad 245 flees), the walk mostly from the temple"""
    if not io.alive():
        return False
    r = await io.helper('bag', 'bag', ANSWER) if REAL_CAP[0] is None else None   # O1340: `bag` gives potions for nothing
    await io.helper('info', 'info', ANSWER)
    if state is not None:
        state['restocks'] = state.get('restocks', 0) + 1
        if isinstance(r, dict) and r.get('topped'):
            state['restocked'] = state.get('restocked', 0) + 1
    return isinstance(r, dict) and not r.get('err')


async def rest_after_flee(io, state=None):
    """O995: after a flee (`!tester town`, the temple) the bot rests FLEE_WAIT seconds, then until its mana and health are back (the
    flee of a shield bot is at TC.FLEE_MANA percent of its mana), at most FLEE_REST_MAX. O1001: it first tops its potions up (restock)"""
    b = bot_of(io)
    t0 = io.now()
    await restock(io, state)
    while io.alive() and io.now() - t0 < FLEE_REST_MAX:
        await io.sleep(2.0)
        if io.now() - t0 < FLEE_WAIT:
            continue
        mana, top, health = getattr(b, 'mana', None), getattr(b, 'mana_max', None), getattr(b, 'health', None)
        if (not top or mana is None or mana * 100 >= REST_MANA * top) and (health is None or health >= REST_HEALTH):
            return


async def here_at(io):
    """O1001: (the time just BEFORE the read, the bot's tile): a flee said while `campaign state` was on its way (the bot's beat loop runs
    beside the walk) teleports the bot before the answer; with the time taken after the read, fled_since missed it and the next walk
    started from the temple"""
    t = io.now()
    return t, await where(io)


async def go_back(io, state, at, why):
    """O1001: the counted TEST ONLY step back to `at`, tried again when it did not land within BACK_LANDED of it (the helper found no free
    tile, a flee came in between); -> the tile or None. The walk of live run 49074680966 went on from the temple when the step back did
    not land, and every later step back then went to that temple tile"""
    for k in range(BACK_TRIES):
        if not io.alive():
            return None
        if k:
            await io.sleep(2.0)
        await go(io, state, at, why)
        here = await where(io)
        if here is not None and here[2] == at[2] and cheb(here, at) <= BACK_LANDED:
            return here
        state['back_again'] = state.get('back_again', 0) + 1
    state['back_missed'] = state.get('back_missed', 0) + 1
    return None


def heard_since(io, n0, skip=(), first=None):
    """O991: the newest server text the bot read after its counter stood at n0 ('' when none): a refused
    portal or hole (campaign.lua X.enter: every copy full, a sealed act) sends the bot back beside it with a
    line that says why, and the report row carries it. `first`: a pattern whose newest line goes before every other text. O995: the texts are the bot's (io.bot.recent), not the io's: the rows of
    live run 48980742083 never carried a server line"""
    b = bot_of(io)
    recent, n = getattr(b, 'recent', None) or [], getattr(b, 'recent_n', 0) or 0
    new = [x for x in (recent[-(n - n0):] if n > n0 else []) if x and x.strip() not in skip and TC.classify(x)[0] != 'helper']
    if first is not None:
        for text in reversed(new):
            if first.search(text):
                return text.strip()[:140]
    # O999: a refusal line first: potion, spell and experience texts of the same seconds hid it in live run 49034546621
    for text in reversed(new):
        if TC.classify(text)[0] not in ('xp', 'loot', 'sold', 'advance') and not NOISE.search(text):
            return text.strip()[:140]
    for text in reversed(new):
        return text.strip()[:140]
    return ''


def said(io, n0):
    text = heard_since(io, n0)
    return '; the server said: %s' % text if text else ''


def nearer_npcs(t, here):
    """O995: the NPCs of the city (t['others']) that stand as near the bot as `t` or nearer, within the talk radius: only the nearest
    NPC answers a greeting (chaos_npc_focus.lua F.answers; a tie is counted against the target, the creature ids are the server's)"""
    me = (t['x'], t['y'])
    mine = max(abs(me[0] - here[0]), abs(me[1] - here[1]))
    out = []
    for o in t.get('others') or []:
        d = max(abs(o[0] - here[0]), abs(o[1] - here[1]))
        if d <= TALK_NPC and d <= mine:
            out.append(o[2])
    return out


def focus_tiles(t):
    """O995: the tiles round the NPC, nearest first, where it is the nearest NPC to the bot (nearer_npcs empty)"""
    out = []
    for r in (1, 2):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if max(abs(dx), abs(dy)) == r:
                    p = (t['x'] + dx, t['y'] + dy, t['z'])
                    if not nearer_npcs(t, p):
                        out.append(p)
    return out


async def focus_spot(io, ex, state, t):
    """O995: the bot moves to a tile where the NPC is the nearest NPC before it greets it (live run 48980742083: Warden Ysolde of
    Ostenvale stands 3 tiles from the Gambler, the bot greeted from the talk radius and the other NPC took the hi). -> the bot's tile"""
    here = await where(io)
    if here is None or not t.get('others') or not nearer_npcs(t, here):
        return here
    router = ROUTES.get('router')
    spot = (t['x'], t['y'], t['z'])
    tiles = sorted((p for p in focus_tiles(t) if router is None or router.walkable(p)), key=lambda p: (cheb(p, spot), cheb(p, here)))
    for p in tiles[:6]:
        how = await finish(io, p, 1)
        if how == 'foot':
            await step_on(io, p)
        here = await where(io)
        if here is not None and here[2] == t['z'] and not nearer_npcs(t, here) and cheb(here, (t['x'], t['y'], t['z'])) <= TALK_NPC:
            state['npc_moved'] = state.get('npc_moved', 0) + 1
            return here
    return here


async def hi_named(io, state, name):
    """O1007: the second greeting names the NPC ('hi Warden Ysolde'): chaos_npc_focus.lua lets a greeting that names an NPC within the
    talk radius reach it, however near another NPC stands. Live run 49094677243: in the Ostenvale plaza the bot stood beside Mordecai
    Ashwager, 3 tiles from Warden Ysolde, and the plain hi went to Mordecai twice. Counted in state['npc_named'] when it answered"""
    try:
        spoke = await io.npc_hi(name, TE.NPC_WAIT, greet='hi ' + name)
    except TypeError:   # an io of before (tests): the plain hi again
        spoke = await io.npc_hi(name, TE.NPC_WAIT)
    if spoke:
        state['npc_named'] = state.get('npc_named', 0) + 1
    return spoke


async def judge(io, ex, state, t, t0=None):
    """what the bot does at a reached target and the verdict there: -> (result, reason)"""
    k = t['kind']
    if k == 'npc':
        here = await focus_spot(io, ex, state, t)
        if await io.npc_hi(t['n'], TE.NPC_WAIT):
            return 'ok', ''
        if await hi_named(io, state, t['n']):
            return 'ok', ''
        if not t.get('optional') and not (t0 is not None and fled_since(io, t0)):   # O995: a system that ships off is no finding (its NPC is a named skip)
            TE.add_finding(state['explore'], 'an NPC did not answer hi', (t['x'], t['y'], t['z']), t['n'], ex.name)
        nearer = nearer_npcs(t, here) if here is not None else []
        return 'fail', 'stood at %s and it did not answer hi twice (the bot at %s, %s tiles from it%s)' % (
            t['n'], list(here) if here else '?', cheb(here, (t['x'], t['y'], t['z'])) if here else '?',
            '; as near or nearer: ' + ', '.join(nearer) if nearer else '')
    if k == 'hole':
        n0 = heard_n(io)
        if not await step_on(io, (t['x'], t['y'], t['z']), STEP_TRIES, state):
            return 'fail', 'no step onto the hole from where the walk ended'
        after = await where(io)
        if after is None or after[2] != t['below']:
            if not (t0 is not None and fled_since(io, t0)):
                TE.add_finding(state['explore'], 'a hole did not take the bot down', (t['x'], t['y'], t['z']), t['n'], ex.name)
            return 'fail', 'the hole left the bot on floor %s%s' % (after[2] if after else '?', said(io, n0))
        return 'ok', ''
    if k == 'portal':
        n0 = heard_n(io)
        if not await step_on(io, (t['x'], t['y'], t['z']), STEP_TRIES, state):
            return 'fail', 'no step onto the portal from where the walk ended'
        after = await where(io)
        dest = tuple(t['to'])
        lands = [tuple(q) for q in t.get('lands') or [t['to']]]
        ok = after is not None and any(after[2] == q[2] and cheb(after, q) <= t.get('land', LAND) for q in lands)
        why = '' if ok else said(io, n0)
        if not ok and not (t0 is not None and fled_since(io, t0)):
            TE.add_finding(state['explore'], 'a portal did not lead to its destination', (t['x'], t['y'], t['z']),
                           '%s: landed %s' % (t['n'], after), ex.name)
        await go(io, state, t['back'], 'world walk: back to the portal room after a portal')
        return ('ok', '') if ok else ('fail', 'landed at %s, not within %d of %s%s%s' % (
            after, t.get('land', LAND), list(dest), ' or the start of another copy of its zone' if len(lands) > 1 else '', why))
    if k == 'court':
        return await judge_court(io, ex, state, t, t0)
    if k == 'gate':
        return await judge_gate(io, ex, state, t)
    if k in ('zone', 'temple', 'boss'):
        here = await where(io)
        if here is not None:
            st = await io.helper('explore 1', 'explore', ANSWER)
            if isinstance(st, dict) and st.get('ground') is False:
                TE.add_finding(state['explore'], 'the bot stands on no ground', here, t['n'], ex.name)
                return 'fail', 'on no ground'
    return 'ok', ''


def court_seen(io):
    seen = getattr(bot_of(io), 'ext_seen', None) or {}
    return {op: seen.get(op, 0) for op in COURT_OPS}


def portal_labels(server=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
    """the orange words over the city portals (cityportals_config.lua), in English and pt-BR: the bots read them like any server text, and
    they come every few seconds, so they are no answer to a step (the city test of 2026-12-29 took them for one)"""
    chaos = os.path.join(server, 'data', 'scripts', 'chaos')
    with open(os.path.join(chaos, 'cityportals_config.lua'), encoding='utf-8') as f:
        out = set(re.findall(r'\blabel = "([^"]+)"', f.read()))
    with open(os.path.join(chaos, 'i18n_strings.lua'), encoding='utf-8') as f:
        text = f.read()
    for en in sorted(out):
        out.update(re.findall(r'\["%s"\] = "([^"]+)"' % re.escape(en), text))
    return frozenset(out)


async def judge_court(io, ex, state, t, t0=None):
    """O1240: a step onto a portal of the square. One that always stands must answer as COURT says; the bay of an event's portal is
    empty while the event is not on, so there the way to it is the whole question"""
    answers = t.get('answers') or ()
    labels = portal_labels()
    for k in range(COURT_WAITS + 1):
        n0, seen = heard_n(io), court_seen(io)
        if not await step_on(io, (t['x'], t['y'], t['z']), STEP_TRIES, state):
            return 'fail', 'no step onto the portal from where the walk ended'
        after = await where(io)
        moved = after is not None and (after[2] != t['z'] or cheb(after, (t['x'], t['y'], t['z'])) > LAND)
        now, text = court_seen(io), heard_since(io, n0, labels, COURT_FIGHT)   # O1290: any later text hid the refusal, and the bot did not wait
        got = {'moved': moved, 'text': bool(text)}
        got.update((op, now[op] > seen[op]) for op in COURT_OPS)
        ok = not answers or any(got[a] for a in answers)
        if ok or k == COURT_WAITS or not COURT_FIGHT.search(text) or (t0 is not None and fled_since(io, t0)):
            break
        state['court_waits'] = state.get('court_waits', 0) + 1
        await io.sleep(COURT_WAIT)
    if not ok and not (t0 is not None and fled_since(io, t0)):
        TE.add_finding(state['explore'], 'a portal of the square did not answer', (t['x'], t['y'], t['z']), t['n'], ex.name)
    if moved:
        await go(io, state, t['back'], 'world walk: back to the city after a portal of the square')
    return ('ok', '') if ok else ('fail', 'no answer (%s) after the step, the bot at %s%s' % (
        ' or '.join(answers), after, '; the server said: %s' % text if text else ''))


async def judge_gate(io, ex, state, t):
    """the act gate: from its `from` side, sealed (the helper's `campaign seal`) it must send the bot back; open (`campaign open`) it must
    let it through to the `to` side. The bot's mark is left open after, so the walk goes on"""
    frm, at, to = tuple(t['frm']), (t['x'], t['y'], t['z']), tuple(t['to'])
    here = await where(io)
    if here is not None and here != frm and here[2] == frm[2] and cheb(here, frm) <= 1:
        await step_on(io, frm)
        here = await where(io)
    if here != frm:
        return 'fail', 'the bot could not stand on the gate\'s near side %s (at %s)' % (list(frm), here)
    await io.helper('campaign seal', 'campaign', ANSWER)
    await step_on(io, at)
    sealed_at = await where(io)
    sealed_ok = sealed_at is not None and sealed_at not in (at, to)
    await io.helper('campaign open', 'campaign', ANSWER)
    if sealed_at != frm and sealed_at is not None and cheb(sealed_at, frm) <= 1:
        await step_on(io, frm)
    await step_on(io, at)
    here = await where(io)
    if here == at:
        await step_on(io, to)
    after = await where(io)
    open_ok = after is not None and after[2] == to[2] and cheb(after, to) <= 1 and after not in (frm, at)
    if not sealed_ok:
        TE.add_finding(state['explore'], 'a sealed act gate let the bot through', at, t['n'], ex.name)
    if not open_ok:
        TE.add_finding(state['explore'], 'an open act gate sent the bot back', at, t['n'], ex.name)
    if sealed_ok and open_ok:
        return 'ok', ''
    return 'fail', '; '.join(x for x in ('sealed it let the bot through (at %s)' % (sealed_at,) if not sealed_ok else '',
                                          'open it left the bot at %s' % (after,) if not open_ok else '') if x)


def arrived(t, end, goal, near):
    """the walk's end counts as there: a patrol anywhere, an NPC within TALK_NPC (the helper's H.NPC_TALK, the walk of npc_leg; the sight
    is the NPC's own answer, the hi and the quest credit that follow: run 50917783128 queued 15 bots at Warden Ysolde, the ones 2-3 tiles
    off failed), else within `near` on the goal's floor"""
    if not end:
        return False
    if 'patrol' in t:
        return True
    reach = TALK_NPC if t.get('kind') == 'npc' else max(1, near)
    return end[2] == goal[2] and cheb(end, goal) <= reach


def near_of(t):
    return {'npc': NEAR_NPC, 'boss': NEAR_BOSS, 'gate': 1}.get(t['kind'], NEAR)


def far_from(here, spot):
    """O999: another floor, or more than FLED_FAR tiles away"""
    return here is not None and spot is not None and (here[2] != spot[2] or cheb(here, spot) > FLED_FAR)


async def back_between(io, ex, state, spot, why):
    """O999: a flee the walk of a target did not see (it came after the walk: in a judgement that passed, the TEST ONLY step back, the
    rest, or between two targets): the bot rests and takes the counted TEST ONLY step back to `spot`. Live run 49034546621: nine rows of
    acts II-VI were walked from Brenmoor, the home temple, thousands of tiles off, and failed as "no path"""
    state['flee_between'] = state.get('flee_between', 0) + 1
    await rest_after_flee(io, state)
    if io.alive():
        await go_back(io, state, spot, why)


def keep_anchor(io, state, name, t, here, goal=None):
    """O1001: where the bot stands, kept as its anchor (the spot a flee is walked back to) unless a flee came since `t`, the time
    before the read: then `here` may be the temple. O1008: nor a city temple while the anchor before it is out of that temple and the
    target (`goal`) is far from it: after a skip of three flees the bot stood in the Brenmoor temple with the flee long before `t`,
    the anchor moved there, and every later walk and step back of live run 49117697622 started there"""
    if here is None or fled_since(io, t):
        return
    anchors = state.setdefault('anchors', {})
    old = anchors.get(name)
    # After an unsuccessful return, the helper can still report a valid tile in a
    # distant temple. This applies even when the world has no temple metadata.
    if old is not None and fled_since(io, old[0]) and far_from(here, old[1]):
        state['anchor_kept'] = state.get('anchor_kept', 0) + 1
        return
    tp = temple_of(state, here)
    if tp and old is not None and not temple_of(state, old[1]) and not near_temple_goal(state, here, goal):
        state['anchor_kept'] = state.get('anchor_kept', 0) + 1
        return
    anchors[name] = (t, tuple(here))


def near_temple_goal(state, here, goal):
    """O1008: is `goal` within TEMPLE_FAR of the temple `here` stands in (a city target: the walk from the temple is the test)"""
    return goal is not None and goal[2] == here[2] and cheb(goal, here) <= TEMPLE_FAR


async def run_target(io, ex, state, t, again=0):
    """one target (run_target_walk); O999: before it a flee since the last target (the bot far from where it stood then) is walked back
    from, after it a flee once the walk had reached the target (the bot far from that tile) too; where the bot stands then is kept for the
    next target in state['anchors']"""
    anchors = state.setdefault('anchors', {})
    anc = anchors.get(ex.name)
    if anc is not None and fled_since(io, anc[0]) and io.alive():
        _t, here = await here_at(io)
        if far_from(here, anc[1]):
            await back_between(io, ex, state, anc[1], 'world walk: back to where a flee between targets took the bot from')
    reached = state.setdefault('reached', {})
    reached.pop(ex.name, None)
    r = await run_target_walk(io, ex, state, t, again)
    if io.alive():
        th, here = await here_at(io)
        got = reached.pop(ex.name, None)
        if got is not None and fled_since(io, got[0]) and far_from(here, got[1]):
            await back_between(io, ex, state, got[1], 'world walk: back to a target a flee took the bot from after its walk')
            th, here = await here_at(io)
        keep_anchor(io, state, ex.name, th, here, (t['x'], t['y'], t['z']))
    return r


def run_ended(io):
    """An expired run leaves the target for not_reached(), even if the bot is still connected."""
    return hasattr(io, 'run_ended') and io.run_ended()


async def run_target_walk(io, ex, state, t, again=0):
    """one target: the walk on foot (up to RETRIES walks), then its own judgement; -> the row, or {'gone': True} when the bot left the
    game (the target is tried again after the next login; DEATHS of them make it a skip). `again`: the round of a later walk (row).
    O995: a flee (`!tester town`: the temple, live run 48980742083 fled 325 times on mana) in a walk or a judgement is no result of
    the map: the bot rests (rest_after_flee), takes the counted TEST ONLY step back to where it stood before and tries again; after
    FLEES of them the target is a skip"""
    t0 = io.now()
    if t['kind'] == 'gate':
        walk_t = dict(t, kind='spot', x=t['frm'][0], y=t['frm'][1], z=t['frm'][2])
    else:
        # an NPC by its spot: our own plaza NPCs keep one name in every city, so `path npc NAME` could lead to another city's
        walk_t = dict(t, kind='spot')
    if hasattr(io, 'plan'):
        io.plan(walk_t, None)
    gone = state['gone'] if not again else state.setdefault('gone_again', {})
    flees = 0
    goal = (t['x'], t['y'], t['z'])
    starts, ends = [], []   # O1008: where each try started and where its route walk gave out (the row of a failing target names them)
    ends_of = state.setdefault('route_end', {})

    def trace():
        return {'starts': [start_label(state, p) for p in starts], 'route_ends': ends}

    async def back_from_flee(at):
        nonlocal flees
        flees += 1
        state['flee_resumes'] = state.get('flee_resumes', 0) + 1
        await rest_after_flee(io, state)
        # O1001: back to the anchor (where the bot last stood with no flee since), not to `before`: a `before` read in the temple
        # sent every later step back to the temple
        anc = state.setdefault('anchors', {}).get(ex.name)
        at = anc[1] if anc is not None else at
        if at is not None and io.alive():
            await go_back(io, state, at, 'world walk: back to where a flee took the bot from')

    def interrupted():
        # The final try has no next loop iteration to notice a death. Apply the same
        # login and retry policy after every walk, including the NPC fallback and judgement.
        if run_ended(io):
            return {'gone': True}
        if io.alive():
            return None
        n = gone[t['key']] = gone.get(t['key'], 0) + 1
        state['deaths'] += 1
        if n >= DEATHS:
            return row(state, t, 'skip', 'the bot died or left the game %d times in this target' % n, ex.name, io.now() - t0,
                       tries, again)
        return {'gone': True}

    while True:
        tries, how = 0, 'far'
        fled = False
        while tries < RETRIES:
            stopped = interrupted()
            if stopped:
                return stopped
            tries += 1
            tw, before = await here_at(io)
            anc = state.setdefault('anchors', {}).get(ex.name)
            if anc is not None and fled_since(io, anc[0]) and far_from(before, anc[1]) and io.alive():
                # O1001: a flee no walk saw (said while the bot's tile was read, or a step back that did not land): the bot is in the
                # temple, thousands of tiles from its target; rested and stepped back to its anchor before the walk
                state['flee_missed'] = state.get('flee_missed', 0) + 1
                await rest_after_flee(io, state)
                await go_back(io, state, anc[1], 'world walk: back to where a flee no walk saw took the bot from')
                tw, before = await here_at(io)
            anc = state.setdefault('anchors', {}).get(ex.name)
            if (anc is not None and temple_of(state, before) and not temple_of(state, anc[1]) and not near_temple_goal(state, before, goal)
                    and io.alive()):
                # O1008: the bot stands in a city temple, its anchor out in the field: the end of a skip of three flees (no step back
                # after the third), a flee in a judgement or between the reads. Live run 49117697622: 11 of the 13 rows that ended
                # near Brenmoor came right after such a skip of the same bot; the walk from the temple was 1500-3900 tiles
                state['temple_starts'] = state.get('temple_starts', 0) + 1
                if fled_since(io, anc[0]):
                    await rest_after_flee(io, state)
                await go_back(io, state, anc[1], 'world walk: back to its anchor from a temple')
                tw, before = await here_at(io)
            keep_anchor(io, state, ex.name, tw, before, goal)
            starts.append(before)
            ends_of.pop(ex.name, None)
            how = await walk_to(io, ex, state, walk_t, near_of(t))
            stopped = interrupted()
            if stopped:
                return stopped
            ends.append(ends_of.pop(ex.name, None))
            if how != 'foot' and fled_since(io, tw):
                fled = True
                if flees >= FLEES:
                    break
                await back_from_flee(before)
                tries -= 1
                continue
            if how in ('foot', NO_WAY):
                break
        if fled and how != 'foot' and flees >= FLEES:
            r = row(state, t, 'skip', 'the bot fled %d times in this target (health or mana): not a fault of the map' % flees,
                    ex.name, io.now() - t0, tries, again, trace())
            # O1008: rested and back to the anchor: the third flee left the bot in the temple and the next target was walked from there
            anc = state.setdefault('anchors', {}).get(ex.name)
            if io.alive():
                state['skip_back'] = state.get('skip_back', 0) + 1
                await rest_after_flee(io, state)
                if anc is not None:
                    await go_back(io, state, anc[1], 'world walk: back to its anchor after a target the flees made a skip')
            return r
        if how != 'foot' and t['kind'] == 'npc' and io.alive():
            # O988: a counter between: no way beside the NPC, within the talk radius it is still greeted
            here = await where(io)
            if here is not None and here[2] == t['z'] and cheb(here, (t['x'], t['y'], t['z'])) <= TALK_NPC:
                how = 'foot'
            else:
                how = await walk_to(io, ex, state, walk_t, TALK_NPC)
                stopped = interrupted()
                if stopped:
                    return stopped
        if how != 'foot':
            if t.get('optional'):
                return row(state, t, 'skip', '%s (not reached: %s)' % (t['optional'], how), ex.name, io.now() - t0, tries, again)
            if not again:
                TE.add_finding(state['explore'], 'a place of the world not reached on foot', (t['x'], t['y'], t['z']),
                               '%s (%s)' % (t['n'], how), ex.name)
            ended = await where(io)
            why = ('the map has no way on foot there from where the bot stood (a world fault)' if how == NO_WAY
                   else 'not reached on foot after %d walks: %s (the walk ended at %s)' % (tries, how, list(ended) if ended else '?'))
            r = row(state, t, 'fail', why, ex.name, io.now() - t0, tries, again, trace())
            if t['kind'] == 'boss':   # O988: never the TEST ONLY step into a boss room (the act boss killed a bot of run 48904183289)
                if t.get('back'):
                    await go(io, state, t['back'], 'world walk: back to the zone start after a boss room')
            else:
                await go(io, state, (t['x'], t['y'], t['z']), 'world walk: to a target the walk did not reach')
            return r
        tj, before = await here_at(io)
        if before is not None:
            state.setdefault('reached', {})[ex.name] = (tj, before)
        result, reason = await judge(io, ex, state, t, tj)
        stopped = interrupted()
        if stopped:
            return stopped
        if result == 'fail' and fled_since(io, tj) and flees < FLEES and io.alive():
            await back_from_flee(before)
            continue
        if result == 'fail' and fled_since(io, tj):
            result, reason = 'skip', 'a flee in the judgement (%s): not a fault of the map' % reason
        break
    if result == 'fail' and t.get('optional'):
        result, reason = 'skip', '%s (%s)' % (t['optional'], reason)
    r = row(state, t, result, reason, ex.name, io.now() - t0, tries, again)
    if t['kind'] == 'boss' and t.get('back'):   # the edge of the room reached: away before the boss sees the bot
        await go(io, state, t['back'], 'world walk: back to the zone start after a boss room')
    return r


async def walk_region(io, ex, state, region, again=0, keys=None):
    """the bot walks every target of `region` it has not done; -> True when through (False: the bot left the game, the next login goes on).
    A later round (`again` N, O988) walks every target again; `keys` holds the targets done in that round (kept by the caller)"""
    keys = keys if keys is not None else set()
    book = keys if again else state['done']
    if hasattr(io, 'chase'):
        # O995: the login turns chase on and the helper aims every tester at the nearest monster within 5 tiles, so the engine walked
        # the bot after it every 2 s and off its way (live run 48980742083: 339 stuck spots, portals stepped beside); off for the walk
        await io.chase(False)
        state['chase_off'] = state.get('chase_off', 0) + 1
    todo = [t for t in region['targets'] if t['key'] not in book]
    if not todo:
        return True
    here = await where(io)
    done = [t for t in region['targets'] if t['key'] in book]
    # the region's start, or after a new login the last target done in it (the walk from there on is still on foot)
    start = (done[-1]['x'], done[-1]['y'], done[-1]['z']) if done else tuple(region['start'])
    if done and done[-1]['kind'] in ('boss', 'portal', 'court') and done[-1].get('back'):
        start = tuple(done[-1]['back'])
    if here is None or here[2] != start[2] or cheb(here, start) > 3:
        await go_back(io, state, start, 'world walk: to the start of %s' % region['id'])
    # O1001: the anchor is this region's start (the one of the region before would take a flee's step back there)
    state.setdefault('anchors', {}).pop(ex.name, None)
    th, here = await here_at(io)
    keep_anchor(io, state, ex.name, th, here)
    for t in todo:
        r = await run_target(io, ex, state, t, again)
        if r.get('gone'):
            return False
        if again:
            keys.add(t['key'])
        if not io.alive():
            return False   # a skip after the second death must not charge the next target another death
    return True


def next_recheck(state, regions):
    """O1240: (region, index of the target) of the next place skipped in round 1 no later walk confirmed, no bot is on and that has a
    guarded walk left; the ones with the fewest walks first; None when there is none"""
    best = None
    for region in regions:
        for i, t in enumerate(region['targets']):
            if state['done'].get(t['key']) != 'skip' or t.get('optional') or t['key'] in state.get('recheck_on', {}):
                continue
            rec = recheck_of(state, t['key'])
            if rec['result'] == 'ok' or rec['walks'] >= RECHECKS:
                continue
            if best is None or rec['walks'] < best[0]:
                best = (rec['walks'], region, i)
    return best and best[1:]


async def recheck_skips(io, ex, state, regions):
    """O1240: the places round 1 skipped because the bot fled or died, walked again on foot from the target before, the bot taking no
    damage (`!tester campaign guard on`, TEST ONLY): the walk asks whether the map leads there, not whether a lone bot lives there.
    -> False when the bot left the game (the next login goes on)"""
    bot = bot_of(io)
    while not run_ended(io) and not state.get('guard_refused'):
        got = next_recheck(state, regions)
        if got is None:
            return True
        region, i = got
        t = region['targets'][i]
        on = state.setdefault('recheck_on', {})
        on[t['key']] = ex.name
        try:
            r = await io.helper('campaign guard on', 'campaign', ANSWER)
            if not isinstance(r, dict):
                return io.alive()   # no answer: asked again after the next region or login
            if r.get('err') or r.get('guard') is not True:
                state['guard_refused'] = str(r.get('err') or 'helper older than v97')
                state.setdefault('errors', []).append('%s: campaign guard: %s' % (ex.name, state['guard_refused']))
                return True
            bot.world_guard = True
            recheck_of(state, t['key'])['walks'] += 1
            j = i - 1 if t['kind'] == 'cave' and i and region['targets'][i - 1]['kind'] == 'hole' else i   # a cave is entered by its hole
            before = region['targets'][j - 1] if j and (region.get('kind') != 'city' or t.get('after')) else None
            start = region['start'] if before is None else before.get('back') or (before['x'], before['y'], before['z'])
            if not await walk_region(io, ex, state, dict(region, start=tuple(start), targets=region['targets'][j:i + 1]), again=RECHECK_ROUND):
                return False
        finally:
            on.pop(t['key'], None)
            bot.world_guard = False
        await io.helper('campaign guard off', 'campaign', ANSWER)
    return io.alive()


def round_order(region_ids, index):
    """the regions of a later round: every region of the world, from the bot's own index on (the bots spread over the world)"""
    ids = list(region_ids)
    if not ids:
        return []
    k = index % len(ids)
    return ids[k:] + ids[:k]


def not_reached(state, regions, bot=''):
    """the planned targets with no result: rows 'skip' with the reason, counted apart. Run 50965396987: a story walk that stopped
    at a failed target said "the run ended first" for the targets after it (a 38 min run of 240); those say the failure now"""
    left = 0
    for r in regions:
        # the story's targets follow on, so a failure stops the rest; another region's targets are free of each other
        failed = False
        for t in r['targets']:
            # This is the bot's own ordered plan, including targets labelled act:prologo or act:atoN.
            if r['id'] == 'story' and state['done'].get(t['key']) == 'fail':
                failed = True
            if t['key'] not in state['done']:
                # the target a story bot was on when the clock ran out: its walk so far, not only "not reached"
                walked = route_report(state, bot) if r['id'] == 'story' and t['key'] == state.get('current') else None
                row(state, t, 'skip', 'not reached: an earlier target failed' if failed else 'not reached: the run ended first', bot, 0, 0,
                    extra=walked)
                state['done'][t['key']] = 'not reached'
                left += 1
    state['not_reached'] = state.get('not_reached', 0) + left   # a story run folds each bot's own first (story_fold)
    return left


# ------------------------------------------------------------------------------------------------ verdict and report
def totals(state):
    out = {'ok': 0, 'fail': 0, 'skip': 0}
    for r in state.get('rows') or []:
        out[r['result']] = out.get(r['result'], 0) + 1
    out['not reached'] = int(state.get('not_reached') or 0)
    out['planned'] = int(state.get('planned') or 0)
    return out


def foot_outcome(state):
    """The action log runs before not_reached adds rows for an expired timer."""
    counts = totals(state)
    if counts['fail'] or not counts['planned'] or state.get('teleports') or state.get('deaths'):
        return False
    return True if counts['ok'] == counts['planned'] else None


def verdict(state, server_errors=0):
    """('PASS' | 'FAIL' | 'INCOMPLETE', reasons)"""
    if not state or not state.get('planned'):
        return 'FAIL', ['no target planned: no campaign world on the server, or its data has no city, act or zone']
    t = totals(state)
    why = [STAGED_NAME] if state.get('staged') else []   # O1343: never a PASS
    if t['fail']:
        why.append('%d target(s) failed' % t['fail'])
    rc = recheck_totals(state)
    if rc['fail']:
        why.append('%d skipped target(s) failed when walked again without damage' % rc['fail'])
    if server_errors:
        why.append('%d Lua error group(s) in the server console' % server_errors)
    why += ['%s: %s' % (b, w) for b, v in sorted((state.get('story') or {}).items()) for w in own_faults(v)]   # O1311
    if OWN_GOLD[0] and not state.get('story'):
        why.append('no bot left a purse statement (extrato ausente)')
    if why:
        return 'FAIL', why
    if t['not reached']:
        return 'INCOMPLETE', ['%d of %d target(s) not reached before the run ended' % (t['not reached'], t['planned'])]
    flees = flees_of(state.get('rows') or [])
    return 'PASS', ['every one of %d target(s) ok or a named skip, the console clean%s%s' % (
        t['planned'], '; of the skips, %d confirmed by a later walk, %d not' % (rc['ok'], rc['left']) if rc['ok'] or rc['left'] else '',
        '; %d last-resort flee(s) on the way' % flees if flees else '')]


def movement_summary(state):
    """blocked spots (refused steps, blocked spawns, stuck findings, boxed-in retreats), step refusals, walking retreats and boxed-in
    spots; missing keys count 0 / []"""
    explore = state.get('explore') or {}
    spots = set(explore.get('refused') or {})
    for attempts in (state.get('blocked_spawns') or {}).values():
        spots.update('%d:%d:%d' % tuple(item['at']) for item in attempts if item.get('at'))
    for finding, details in (explore.get('findings') or {}).items():
        if 'stuck' in finding:
            for sample in [details.get('first')] + (details.get('examples') or []):
                if sample and sample.get('pos'):
                    spots.add('%d:%d:%d' % tuple(sample['pos']))
    boxed = state.get('boxed') or []
    spots.update('%d:%d:%d' % tuple(b['at']) for b in boxed if len(b.get('at') or ()) == 3)
    return dict(blocked_spots=sorted(spots), step_refused=int(state.get('step_refused') or 0),
                retreats=state.get('retreats') or [], death_targets=state.get('death_targets') or [], boxed=boxed)


def report_lines(state, server_errors=0):
    if not state:
        return []
    v, why = verdict(state, server_errors)
    t = totals(state)
    out = ['', '== Whole-world walk of the campaign map (O985) ==', 'verdict: %s (%s)' % (v, '; '.join(why)),
           'targets: %d planned, %d ok, %d fail, %d skip (%d of them not reached); %d TEST ONLY teleports, %d deaths' % (
               t['planned'], t['ok'], t['fail'], t['skip'], t['not reached'], int(state.get('teleports') or 0), int(state.get('deaths') or 0))]
    movement = movement_summary(state)
    out.append('movement: %d step refused signal(s), %d observed blockage location(s), %d walking retreat(s), %d boxed in (stuck)' %
               (movement['step_refused'], len(movement['blocked_spots']), len(movement['retreats']), len(movement['boxed'])))
    for b, v in sorted((state.get('story') or {}).items()):
        if 'flees' in v:
            out.append('attempts of %s: %s' % (b, flee_text(v)))
            if v.get('travel'):
                out.append('travel of %s: %s' % (b, travel_text(v['travel'])))
        if v.get('xp'):
            out.append('experience of %s: %s' % (b, xp_text(v['xp'])))
        if v.get('staged'):
            out += ['staged %s: %s' % (b, line) for line in staged_text(v['staged'])]
        if v.get('test_gold'):
            out.append(('gold of %s at the start: %s' if v['test_gold'].get('start') else 'test gold of %s, given and not earned: %s') % (b, gold_text(v['test_gold'])))
        if v.get('test_potions'):
            out.append('test potions of %s: %s' % (b, test_potions_text(v['test_potions'])))
        if v.get('own_gold'):
            out.append('own gold of %s: %s' % (b, own_text(v['own_gold'])))
        if v.get('real_cap'):
            out.append('real capacity of %s: %s' % (b, real_cap_text(v['real_cap'])))
        if v.get('start_weapon'):
            out.append('%s %s' % (b, start_weapon_text(v['start_weapon'])))
        if v.get('start_set'):
            out.append('%s starts with the %s' % (b, kit_told(v['start_set'])[0]))
    for e in state.get('death_log') or []:
        out.append('death of %s%s (level %s, %s%s): %s' % (e.get('bot'), ' at %s' % e['clock'] if e.get('clock') else '', e.get('level'), e.get('target'),
                                                          ", after the act was done by the server's record" if e.get('after_act') else '', TC.death_line(e)))
    by = {}
    for r in state.get('rows') or []:
        b = by.setdefault(r['kind'], {'ok': 0, 'fail': 0, 'skip': 0})
        b[r['result']] = b.get(r['result'], 0) + 1
    for k in KINDS:
        if k in by:
            out.append('  %-7s ok %d, fail %d, skip %d' % (k, by[k]['ok'], by[k]['fail'], by[k]['skip']))
    rs = state.get('routes')
    if rs:
        out.append('routes (O988): %d planned, %d walked, %d with no way on the map, %d replans, %d doors opened, %d walks on the '
                   'plain legs after a route, %d reached by the plain legs where the map had no way (router misread)' % (
                       rs['planned'], rs['walked'], rs['none'], rs['replans'], rs['doors'], rs['plain'], rs['misread']))
        if rs.get('leg_splits') or rs.get('leg_waits'):
            out.append('walk (O1261): %d leg(s) with no path planned again from where the bot stood, %d short wait(s) for a taken tile' % (
                rs.get('leg_splits', 0), rs.get('leg_waits', 0)))
    else:
        out.append('routes (O988): none (no map router: the plain legs of `path toward`)')
    out.append('walk (O995): chase off %d time(s), %d flee(s) walked back from, %d step(s) onto a hole or portal sent again, '
               '%d NPC greeting(s) moved to where that NPC is the nearest' % (
                   int(state.get('chase_off') or 0), int(state.get('flee_resumes') or 0), int(state.get('steps_again') or 0),
                   int(state.get('npc_moved') or 0)))
    out.append('walk (O999): %d flee(s) between targets or after a walk walked back from, %d step(s) off a hole tile and back on, '
               '%d other tile(s) beside a goal tried (%d reached it)' % (
                   int(state.get('flee_between') or 0), int(state.get('steps_off') or 0), int(state.get('around') or 0),
                   int(state.get('around_ok') or 0)))
    out.append('walk (O1001): %d restock(s) after a flee (%d topped a potion up), %d flee(s) no walk saw walked back from, %d step(s) '
               'back sent again, %d that never landed, %d door(s) found open (no use sent)' % (
                   int(state.get('restocks') or 0), int(state.get('restocked') or 0), int(state.get('flee_missed') or 0),
                   int(state.get('back_again') or 0), int(state.get('back_missed') or 0), int((rs or {}).get('doors_open') or 0)))
    out.append('walk (O1007): %d tile(s) found taken in game and walked round, %d NPC(s) greeted by name' % (
        int((rs or {}).get('avoided') or 0), int(state.get('npc_named') or 0)))
    out.append('walk (O1008): %d step(s) onto a waypoint the leg ended a tile short of (%d refused), %d door(s) walked up to before the '
               'use, %d try start(s) in a temple stepped back to the anchor, %d skip(s) stepped back after, %d temple tile(s) not kept '
               'as the anchor' % (
                   int((rs or {}).get('snapped') or 0), int((rs or {}).get('snap_refused') or 0), int((rs or {}).get('door_far') or 0),
                   int(state.get('temple_starts') or 0), int(state.get('skip_back') or 0), int(state.get('anchor_kept') or 0)))
    out.append('walk (O1011): %d wait(s) for a fight where a monster pack round the bot left no way (%d cleared)' % (
        int((rs or {}).get('pack_waits') or 0), int((rs or {}).get('pack_clear') or 0)))
    if (rs or {}).get('pack_probes'):
        out.append('walk (O1015): %d checks for a gap, %d paths tried, %d fight wait(s) reached the waypoint' % (
            rs['pack_probes'], rs.get('pack_paths', 0), rs.get('pack_progress', 0)))
    if (rs or {}).get('stair_attempts'):
        out.append('walk (O1017): %d alternate stair steps tried, %d reached another approach' % (
            rs['stair_attempts'], rs.get('stair_alternates', 0)))
    rounds = state.get('rounds') or {}
    ac = state.get('again_counts') or {}
    if rounds or ac:
        out.append('later rounds (O988): %s; targets walked again: ok %d, fail %d, skip %d; %d changed from round 1' % (
            ', '.join('%s %d' % (b, n) for b, n in sorted(rounds.items())) or 'none',
            ac.get('ok', 0), ac.get('fail', 0), ac.get('skip', 0), len(state.get('changed') or {})))
        for d in list((state.get('changed') or {}).values())[:30]:
            out.append('  CHANGED %s %s at %s: round 1 %s, round %d %s (%s)' % (
                d['kind'], d['name'], ','.join(str(c) for c in d['at']), d['first'], d['round'], d['result'], d['reason'] or 'ok'))
    book = state.get('recheck') or {}
    if book:
        rc = recheck_totals(state)
        out.append('skipped targets walked again (O1240, TEST ONLY no damage): %d confirmed, %d failed, %d not confirmed%s' % (
            rc['ok'], rc['fail'], rc['left'], '; guard refused: %s' % state['guard_refused'] if state.get('guard_refused') else ''))
        out.append('  monsters taken off the way of those walks (O1240, TEST ONLY): %d' % int(state.get('guard_cleared') or 0))
        for key, rec in sorted(book.items()):
            if rec['result'] != 'ok':
                out.append('  %s %s after %d walk(s): %s' % ((rec['result'] or 'not walked').upper(), key, rec['walks'], rec.get('reason') or '-'))
    for r in [r for r in state.get('rows') or [] if r['result'] == 'fail'][:60]:
        out.append('  FAIL %s %s at %s (%s): %s' % (r['kind'], r['name'], ','.join(str(c) for c in r['at']), r['bot'], r['reason']))
        if r.get('starts'):
            out.append('    tries (O1008): %s' % try_text(r))
    for b, rs in sorted((state.get('split') or {}).items()):
        out.append('  %s walked %s' % (b, ', '.join(rs) or 'nothing'))
    return out


def try_text(r):
    """O1008: each try of a row: where it started and where its route walk gave out (the tile, the waypoint it aimed at, why)"""
    parts = []
    ends = r.get('route_ends') or []
    for k, st in enumerate(r.get('starts') or []):
        e = ends[k] if k < len(ends) else None
        gave = ('the route gave out at %s before waypoint %s (%s)' % (
            ','.join(str(c) for c in e[0]) if e[0] else '?', ','.join(str(c) for c in e[1]), e[2]) if e else 'the route walked through')
        parts.append('try %d from %s, %s' % (k + 1, st, gave))
    return '; '.join(parts)


def report_rows(state):
    """the rows for the Markdown report: FAIL first, then skip, then ok"""
    order = {'fail': 0, 'skip': 1, 'ok': 2}
    return sorted(state.get('rows') or [], key=lambda r: (order.get(r['result'], 3), r['region'], r['key']))


# ------------------------------------------------------------------------------------------------ offline: every target holds (O995)
def hold(router, regions, only=()):
    """O995: the world walk without a server: every target from where the bot stands after the one before (as walk_region walks),
    routed on the map (router.route) and cut into legs (tester_worldroute.legs), each leg on one floor checked by the engine's own
    search on the map (tester_worldroute.engine_path, creatures left out). -> [{'region', 'key', 'kind', 'name', 'result': 'ok' |
    'no way' | 'bad leg', 'len', 'legs', 'floors', 'bad'}]"""
    out = []
    for reg in regions:
        if only and reg['id'] not in only:
            continue
        here = tuple(reg['start'])
        for t in reg['targets']:
            goal = (t['x'], t['y'], t['z'])
            walk_goal = tuple(t['frm']) if t['kind'] == 'gate' else goal
            d = {'region': reg['id'], 'key': t['key'], 'kind': t['kind'], 'name': t['n'], 'at': list(goal), 'bad': []}
            path = router.route(here, walk_goal, near_of(t))
            if path is None:
                out.append(dict(d, result='no way', len=0, legs=0, floors=0))
                here = goal
                continue
            lg = legs_from(router, here, path)
            prev = here
            for w in lg:
                if w[2] == prev[2] and w not in router.doors and prev not in router.doors and cheb(prev, w) > 1:
                    if TWR.engine_path(router.walkable, prev, w, 1, TWR.search_dist(prev, w)) is None:
                        d['bad'].append([list(prev), list(w)])
                prev = w
            floors = sum(1 for a, b in zip(path, path[1:]) if a[2] != b[2])
            out.append(dict(d, result='bad leg' if d['bad'] else 'ok', len=len(path), legs=len(lg), floors=floors))
            if t['kind'] == 'hole':
                here = (goal[0], goal[1], t['below'])
            elif t['kind'] == 'ladder':
                here = goal
            elif t['kind'] in ('portal', 'court', 'boss') and t.get('back'):
                here = tuple(t['back'])
            else:
                here = path[-1]
    return out


def spawn_monsters(path):
    """O1011: the tiles of the monsters of a spawn file (centre + offset; no NPC) -> set of (x, y, z); empty when it cannot be read"""
    import xml.etree.ElementTree as ET
    out = set()
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return out
    for sp in root.iter('spawn'):
        try:
            cx, cy = int(sp.get('centerx')), int(sp.get('centery'))
        except (TypeError, ValueError):
            continue
        for m in sp.iter('monster'):
            try:
                out.add((cx + int(m.get('x')), cy + int(m.get('y')), int(m.get('z'))))
            except (TypeError, ValueError):
                continue
    return out


def walk_offline(router, regions, only=(), start=None, creatures=None):
    """O1008: the bot's own walk (walk_to: the legs, replans, the last tiles, the tiles beside the goal) on the map, the helper answered by
    tester_worldreplica.HelperIO as tester_helper.lua does; every target from where the walk before it ended (as walk_region), or with
    `start` every target from that tile (a walk from the Brenmoor temple). -> [{'region', 'key', 'kind', 'name', 'at', 'result': 'ok' |
    why not, 'secs', 'from', 'ended', 'gave_out', 'routes'}]. O1011: `creatures`, monster tiles (spawn_monsters): each region's walk
    meets them where they spawn and fights them while it waits (tester_worldreplica.HelperIO)"""
    import tester_worldreplica as WR
    old = ROUTES.get('router')
    ROUTES['router'] = router
    out = []
    try:
        for reg in regions:
            ts = [t for t in reg['targets'] if not only or reg['id'] in only or t['key'] in only]
            if not ts:
                continue
            io = WR.HelperIO(router, start or reg['start'], creatures=creatures)
            for t in ts:
                if start:
                    io.pos = tuple(start)
                frm = io.pos
                st = new_state([], {})
                walk_t = dict(t, kind='spot', x=t['frm'][0], y=t['frm'][1], z=t['frm'][2]) if t['kind'] == 'gate' else dict(t, kind='spot')
                t0 = io.clock
                how = asyncio.run(walk_to(io, SimpleNamespace(name=WR.NAME), st, walk_t, near_of(t)))
                out.append({'region': reg['id'], 'key': t['key'], 'kind': t['kind'], 'name': t['n'], 'at': [t['x'], t['y'], t['z']],
                            'result': 'ok' if how == 'foot' else how, 'secs': int(io.clock - t0), 'from': list(frm), 'ended': list(io.pos),
                            'gave_out': (st.get('route_end') or {}).get(WR.NAME), 'routes': dict(st.get('routes') or {})})
                goal = (t['x'], t['y'], t['z'])
                if t['kind'] == 'hole':
                    io.pos = (goal[0], goal[1], t['below'])
                elif t['kind'] in ('portal', 'court', 'boss') and t.get('back'):
                    io.pos = tuple(t['back'])
                elif t['kind'] in ('ladder', 'gate') or how != 'foot':
                    io.pos = tuple(t['to']) if t['kind'] == 'gate' else goal   # the step after a fail: the TEST ONLY go to the target
    finally:
        ROUTES['router'] = old
    return out


def main(argv):
    """python3 -I tester_worldwalk.py --hold SERVER_DIR [REGION ...]: hold() on the installed world (needs numpy); exit 1 when a target
    has no way or a leg the engine's search does not find. O1008: --walk SERVER_DIR [--from X,Y,Z] [REGION or KEY ...]: walk_offline,
    the bot's own walk against the helper replica (tester_worldreplica.py); exit 1 when a target is not reached. O1011: --spawns puts
    the monsters of the spawn file on their tiles"""
    if len(argv) < 2 or argv[0] not in ('--hold', '--walk'):
        print('usage: tester_worldwalk.py --hold SERVER_DIR [REGION ...] | --walk SERVER_DIR [--from X,Y,Z] [--spawns] [REGION or KEY ...]')
        return 2
    world = load_world(argv[1])
    if world is None:
        print('no generated world installed in %s' % argv[1])
        return 2
    router = TWR.Router.load(argv[1], world['id'], log=print)
    if router is None:
        print('no map router (numpy, the map file)')
        return 2
    rest = list(argv[2:])
    if argv[0] == '--walk':
        start = None
        if '--from' in rest:
            k = rest.index('--from')
            start = tuple(int(v) for v in rest[k + 1].split(','))
            del rest[k:k + 2]
        creatures = None
        if '--spawns' in rest:   # O1011: the monsters of the world's spawn file stand on their tiles
            rest.remove('--spawns')
            creatures = spawn_monsters(world['spawn'])
        rows = walk_offline(router, plan(world), set(rest), start, creatures)
        for r in rows:
            print('%-12s %-24s %-7s %s at %s: from %s, %d s, ended %s%s' % (
                r['result'][:12], r['region'], r['kind'], r['name'], ','.join(map(str, r['at'])), ','.join(map(str, r['from'])),
                r['secs'], ','.join(map(str, r['ended'])), ('; %d pack wait(s)' % r['routes']['pack_waits'] if r['routes'].get('pack_waits')
                                                            else '') + ('; the route gave out at %s before %s (%s)' % tuple(r['gave_out'])
                if r['gave_out'] else '')))
        bad = [r for r in rows if r['result'] != 'ok']
        print('world walk offline as live (O1008): %d targets, %d reached, %d not' % (len(rows), len(rows) - len(bad), len(bad)))
        return 1 if bad else 0
    rows = hold(router, plan(world), set(rest))
    for r in rows:
        print('%-7s %-24s %-7s %s at %s: %d tiles, %d legs, %d floor changes%s' % (
            r['result'], r['region'], r['kind'], r['name'], ','.join(map(str, r['at'])), r['len'], r['legs'], r['floors'],
            ' bad legs %s' % r['bad'][:3] if r['bad'] else ''))
    bad = [r for r in rows if r['result'] != 'ok']
    print('world walk offline (O995): %d targets, %d hold, %d do not' % (len(rows), len(rows) - len(bad), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
