#!/usr/bin/env python3
"""Tester bots: characters that play on the live server to find bugs (server/README.md "Tester bots").

Standard library only. The owner runs it through chaos-ctl.sh (testers start | stop | status | report | cleanup);
by hand, as root:

  setup    create N tester accounts and characters (state folder: a root-only state.json with their random passwords)
             python3 -I testers.py setup --count 100 --server-dir SERVER [--state /var/lib/chaos/testers]
                 [--levels 30,100,250,500,750,1000,1250,1500,1750,2000] [--classes auto | NAME:WEIGHT,...] [--hash-iterations 120000]
  run      log them in and play until --minutes are over (default 60), then log out
             python3 -I testers.py run --key-file /etc/chaos/tester-client-key --server-dir SERVER
                 [--state DIR] [--minutes 60] [--count N] [--host 127.0.0.1] [--port 7171] [--log SERVER_LOG]
                 [--scenarios FILE] [--ramp 1.0] [--keystones] [--checks] [--guided] [--worldwalk]
  report   the bug harvest of the last run (the bots' results and the server log since the run started)
             python3 -I testers.py report [--state DIR] [--log SERVER_LOG] [--scenarios FILE]
  cleanup  delete the tester accounts, their characters and every database row of them; nothing else
             python3 -I testers.py cleanup [--state DIR] [--dry-run]
  status   bots=, minutes=, online= (in game now), online_peak=, logins=, deaths= of the state folder (chaos-ctl.sh testers status)

Safety (live server with real players):
  * at most 150 bots (MAX_BOTS), default 100; the database rows of a tester carry the player storage 7102900 = 1
    (Chaos.storage.tester; the engine never counts it online, src-patch 0059); names "Tester Xxx", accounts
    "tstbot" + 10 random hex digits, group 1, account type 1, never staff
  * every account gets its own random password; it lives only in state.json (mode 0600, root)
  * the client guard key comes from --key-file: a file owned by root (or the user running this), not readable by group
    or others, made by the owner with `read -rs` (server/README.md "Tester bots"); never from argv or the environment.
    The public development key is refused, and so is a server with clientGuardAllowDevKey = true
  * cleanup deletes only rows of characters that have the tester storage AND a "Tester Xxx" name AND an account named
    "tstbot..." (the ids in state.json, plus such characters the state lost); no LIKE on names
What a bot does, by the weighted behaviours of tester_core.BEHAVIOURS: hunts (the helper server/tools/tester_helper.lua,
TEST ONLY, gives it a target), casts its class rotation, heals itself with its best healing spell and with potions (the
hotkey packet: use with creature at position 0xFFFF on its own creature id), really dies and logs in again, goes to town,
a depot locker (the retired depot: it opens the stash), an NPC (hi, trade, buy potions, sell, bye), parties, private messages, client module
requests (--scenarios tester_scenarios.json: tester_scenarios.py, also places and NPC dialogs through the helper's
`!tester enter`), loot filter takes, opens its backpack, logs out and in. A dropped connection (server restart) is
retried with a growing pause, so the bots come back after a restart.
--keystones (needs --scenarios): each bot first runs the keystone and mastery scenario of its class once (tester_keystones.py,
O249): allocates every node of its class the points allow, as the tree window does, checks that the effect shows (the
totals of the tree window, the keystone's own row of the combat log) or says it cannot be seen, and resets the tree.
--checks: each bot then runs the system checks of its class once (tester_checks.py, O110): pets, the Necromancer's minions,
the Beastmaster's wolf (O86: no summon takes its owner or a party member for a target), party play and its shared experience, a rift and its layout, waystone runs by tier and modifiers, the content rewards, the waystone
atlas, the reward chest, the cursed chest and the Auto setup spell list. A failed check is a "BUG ..." line in the report.
--journey (O654, tester_journey.py, helper v20; setup --journey --levels 8 makes the characters in the temple of Cinderhold): the bots level
from their level onward on foot, like a person: they read the next hunt of their level (`!tester journey`), walk to the temple's teleport, the
hall's stairs and the hunt's teleport by the engine path, hunt, move on when the level has outgrown the hunt, go back to town by the Town Portal,
sell, buy potions and open the depot on a trip, die and go on from the temple. Minutes per level are in the report against progression_model.lua
--curve-json; every helper teleport in place of walking is counted with its reason. A run of its own: not with --keystones, --checks or --closed.
--guided (O820, tester_guided.py): 4 bots (or --count N) share one checklist of every system (the checks of tester_checks.py, one action of each
O804-O818 module, the journey's walk, a helper probe, a window per opcode of --scenarios) split by area; each walks its rows one after the other,
a failed row is tried once more, then FAIL with the reason; a closed row with closed mode off is SKIP. The report's "Guided run (O820)" has a line
per row (FAIL first) and the totals OK / FAIL / SKIP / no test yet. With --closed; not with --journey, --keystones, --checks or --video.
--only KEY,AREA keeps just those rows (tester_guided.select_rows; the live tester run in CI, tools/ci/live_testers.sh).
--worldwalk (O985, tester_worldwalk.py, helper v68 `!tester campaign`): 4 bots (or --count N) share the regions of the installed campaign world
(every city: its temple, NPCs and portal room; every act: its zone starts, cave links, boss rooms and gate; the crossings between continents) and
walk every target on foot; the report's "Whole-world walk of the campaign map (O985)" gives PASS / FAIL / INCOMPLETE and every failing target.
With --closed; not with --guided, --journey, --keystones, --checks or --video. --only REGION,KIND keeps those regions (city:ID, act:ID, act ...).
--boss NAME (O981 b, helper v67; with --checks or --guided): boss_copy_walk asks for the copy of that boss (a part of its name, an act boss of the
campaign too, e.g. caelith) instead of the highest key boss of the level, and checks an act boss's effect layer in each fight phase.
--closed (O582, tester_closed.py; the switch data/chaos_testers_closed must be on): closed test mode. Two tester guilds are made
before the bots log in; the bots then run the closed checks (arena, battleground, the Marches, guild war, market, the bazaar
lock, the guards the server runs) among themselves, never with a player, and play the raid like a party of people (walk, fight, loot,
leave: closed_raid, O588). The guilds, wars, tester market book, arena records and raid rows
of the run are removed when it ends, and by cleanup.
--live-dir DIR / --no-live (O727, bot_live.py): every bot publishes its state (position, goal, why, spot, now, plan, last 50 log lines) as one JSON line in its own file of DIR (default
SERVER/data/chaos_botlive), for the staff's live map (website page botmap, admin app); the files go when the run ends and are cleared at its start; --no-live switches it off.
--no-gear (O658): the checks run without the gear-up (tester_checks.py gear_up: before the hard checks a bot wears its best pieces, buys potions
and basic pieces at the shops on foot, a TEST ONLY gold grant as the named fallback); the gearless run of before, for a comparison.
--video [--prep-minutes N] (O689, tools/ci/boss_video.sh; with --checks --closed --only pinnacle_party): the run of the boss fight video. The bots never hunt and never run
the free activities (a bot whose check is done waits in the temple), a member waits for its leader to the end, the leader tries the gather again (every bot alive and in
the temple first) inside N minutes (default 120), a member that dies in the prep waits for its next login and its prep goes on, the trials of the prep are the
helper's TEST ONLY grant, not a fight. A death line names the last hits the server sent. The normal closed audit is unchanged.
Walking (O803, tester_explore.py, helper v48; the default): a bot decides by its needs, not by fixed timers: health, the rest after a flee or a death,
the bag, the time since it last explored, the places near it no bot reached, other testers online give scores (tester_explore.needs), and it does one
of the best with some randomness and a personality of its own (explorer, hunter, trader, social, seeded by its index). It walks to its hunts by
the journey's route (the temple teleport, the hall's stairs, the hunt teleport), to the shops and the depot on foot, back to town by the Town
Portal; it rests by walking slowly in the protection zone; it explores: walks to map marks, NPCs, teleports and stairs no bot reached yet, notes
a refused step on a free path, a teleport or stairs that do not move it or put it elsewhere, a landing on no ground, a stuck spot, an NPC that
does not answer hi, a server text with a Lua value or a placeholder and a window answer that is not JSON. The report adds "Bots that walk and
explore (O803)", "Map coverage" and "Exploration findings"; every helper teleport in place of a walk is counted with its reason. The flee under
40 % health stays the helper's `town` (an emergency). --teleports: the run of before.
Parties and talk (O804, tester_social.py; the walking run): a bot that wants company (its social share, a tester near of a level that shares
the experience: the rule of party_xp_core.lua) invites it (0xA3) or answers an invite (0xA4); the leader keeps the hunt, the members walk to it
(`path toward`), the leader waits for one that fell back, the party rests together after a flee or a death, the leader switches shared
experience on (0xA8) and reads why it is off (`!tester party`); a party ends after its session (5 to 25 minutes), when the levels no longer
share, and the lead passes to the first member when the leader logs out. The bots say short pt-BR and English lines that fit the moment (a
greeting, "bora party?", "puxa mais", "upei", "morri kkk", "vou depot", goodbyes) in say, the party channel, a private message to a friend and
now and then the trade channel, answer lines of other testers after 1 to 6 s, one line per bot per 20 s on average, the run capped. The
report adds "Parties and talk (O804)".
Quests and NPCs (O806, tester_quests.py; the walking run): each bot keeps a quest log (the main quest, a tale, a kill task, the daily reward,
a faction turn-in, the ascension's Calling, the line spell quest) and picks by its level and personality; it walks to the NPC on foot,
talks (hi / oi, the keywords offered, yes / no, windows, bye), does the step and comes back to turn it in; a step it cannot do is put
aside with its reason. Now and then it greets an NPC no bot talked to yet in its share of the map (helper v49 `!tester npcs`). The report
adds "Quests and NPCs (O806)".

Market and trades (O805, tester_trade.py, helper v49 `!tester count`; the walking run): the market is a need (time since the last visit, a
full bag, few potions, the trader share): the bot walks to the depot, reads its wallet, the Sell tab, a Browse page and My Offers, cancels
stale offers, lists 1 to 3 items at the history's price undercut a little (never under the NPC sell price), buys potions, a piece of its class
and level or an orb it uses when the price is fair, posts a buy order of potions now and then, keeping a potion reserve. The server takes a
tester's list, buy and order only in closed test mode (data/chaos_testers_closed): with the switch off the bots browse and read prices only.
Two testers near agree in chat ("vendo X", "quanto?", "fechado" / "caro, passo", "valeu") and run the engine's trade window (0x7D, 0x7F); a
piece its class cannot wear goes to a class that can, potions go to a party member that said "to sem pot". Findings: a fee or tax unlike
market_config, an offer missing from browse, a buy refused with gold enough, gold or an item not moved, duplicated or lost, a window that
never opens or closes by itself, price history not updated, a sale notification not received. The testers' book (realm 900000001) is cleaned
when the run ends. The report adds "Market and trades (O805)".

Dungeons and raids (O809, tester_groupcontent.py; the walking run): a bot of the right level takes its party, or free testers of its level with a
tank and a healer by the class roles, to a dungeon of its level at the difficulty of its ladder (one up after a clear, one down after a wipe),
the raid when testers of its level are in game, now and then a rift, the Descent, a Tower climb or a pocket boss, within a daily and a weekly cap
(hunters and social bots more often). The run is the checks' own loop (walk on foot, enter together, fight with the bots' rotation, dodge a mark,
retreat home on the second retreat, loot, leave); the members wait while their leader moves them (held like a party check). Dungeons and the raid
need the closed switch on (testers never take a player's place). The report adds "Dungeons and raids (O809)".

PvP and the arena (O811, tester_pvp.py; the walking run, only while closed test mode is on: chaos-ctl.sh testers closed on): bots of close
level queue for the arena (1v1; a party of two or three for 2v2 / 3v3), walk to the temple to queue, fight with their rotation plus PvP choices
(the healer first, the burst on a low target, the heal thresholds of the PvP heal rule, a step back when low), read the rating change; the
hunters and a share of the others ask a tester for a duel in the Marches ("x1?"), and the battleground is called when two teams of testers are
online. Only a tester in a PvP place is ever a target (tester_pvp.may_attack). The report adds "PvP and arena (O811)"; the run's tester arena
records, ratings, honor and Marches rows are removed when it ends.
Roulettes and the Gambler (O816, tester_wager.py; the walking run, only while closed test mode is on): a bot that carries roulette tokens
walks to the lever and spins like a player (its personality keeps some), each prize read back from the helper's record (`!tester wager`, v53)
and checked against what the tile showed; after its last token one more pull must be refused. The Gambler gets a budget per visit, the slot of a
gap or of its worst piece, now and then an early refresh; the stock is watched across a relog. The report adds "Roulettes and the Gambler
(O816)": prize and rarity shares against the configs by chi-square, "too few" under the sample it needs.
--retreat-at N (O662): the bots retreat under N percent health instead of 30 (a timid player): the scenario that forces a second retreat in a loop, so the
raid's Leave button and the Town Portal refusal inside a dungeon are asked live (tester_checks.py retreat_at).
"""
import asyncio
import base64
import hashlib
import json
import math
import os
import random
import re
import secrets
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import loadtest as LT  # noqa: E402
import tester_core as TC  # noqa: E402
import tester_keystones as TK  # noqa: E402  (the keystone and mastery scenario, O249)
import tester_checks as TX  # noqa: E402  (the system checks, O110)
import tester_closed as TCL  # noqa: E402  (closed test mode, O582)
import tester_journey as TJ  # noqa: E402  (the levelling journey on foot, O654)
import tester_guided as TGD  # noqa: E402  (the guided run: 4 bots walk a fixed checklist of every system, O820)
import tester_worldwalk as TWW  # noqa: E402  (O985: the whole-world walk of the campaign map)
import tester_worldroute as TWR  # noqa: E402  (O988: its routes over the installed map)
import tester_weapons as TW  # noqa: E402  (what a weapon is worth to a class's spells, O665)
import bot_live as BL  # noqa: E402  (the live state of the bots for the staff map, O727)
import tester_explore as TE  # noqa: E402  (bots that walk, explore and decide by their needs, O803)
import tester_social as SOC  # noqa: E402  (bots in parties and talking, O804)
import tester_quests as TQ  # noqa: E402  (bots do quests and talk with NPCs, O806)
import tester_trade as TT  # noqa: E402  (bots use the market and trade with each other, O805)
import tester_home as TH  # noqa: E402  (bots use the depot, the bank and houses, O807)
import tester_guild as TG  # noqa: E402  (bots in guilds and at war, O808)
import tester_groupcontent as GC  # noqa: E402  (bots run dungeons and raids, O809)
import tester_pvp as PVP  # noqa: E402  (bots in PvP and the arena, O811)
import tester_style as STY  # noqa: E402  (bots ride mounts and wear cosmetics, O812)
import tester_craft as CR  # noqa: E402  (bots that craft and use professions, O810)
import tester_codex as CDX  # noqa: E402  (bots use the Codex and the achievements, O813)
import tester_shops as SH  # noqa: E402  (bots use the NPC shops and the exchange NPCs, O814)
import tester_events as EV  # noqa: E402  (bots take part in the events and the invasions, O817)
import tester_auction as TA  # noqa: E402  (bots use the Character Bazaar and the market auction deeper, O815)
import tester_wager as WG  # noqa: E402  (bots use the roulettes and the Gambler, O816)
import tester_daily as DLY  # noqa: E402  (bots use the season pass and the daily rewards, O818)
import tester_timeuse as TU  # noqa: E402  (bots act like players: the time budget, needs put aside, the idle and crowd guards, O819)
import tester_nav as NV  # noqa: E402  (O1053: the bots know the map: regions, ways between floors, doors, NPC tiles)
import tester_fight as FT  # noqa: E402  (O1053: the bots fight like good players: heal ladder, spells by resistance, kiting)

DEFAULT_STATE = '/var/lib/chaos/testers'
LETTERS = 'abcdefghijklmnopqrstuvwxyz'


# ------------------------------------------------------------------------------------------------ names, state
def tester_name(index):
    i, suffix = index, ''
    for _ in range(3):
        suffix = LETTERS[i % 26] + suffix
        i //= 26
    return 'Tester ' + suffix.capitalize()


def new_account_name():
    return 'tstbot' + secrets.token_hex(5)


def safe_name(name):
    return bool(TC.NAME_RE.match(name or ''))


def safe_account(name):
    return bool(TC.ACCOUNT_RE.match(name or ''))


def state_path(folder):
    return os.path.join(folder, 'state.json')


def write_private(path, text):
    """write a file only its owner can read (0600), atomically"""
    folder = os.path.dirname(path) or '.'
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.tmp', dir=folder)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def load_state(folder):
    try:
        with open(state_path(folder)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'bots': []}


def save_state(folder, st):
    write_private(state_path(folder), json.dumps(st, indent=1, sort_keys=True))


# ------------------------------------------------------------------------------------------------ the client key
def read_key_file(path):
    """the client guard key (64 hex digits) of a root-only file; exits with the reason otherwise"""
    try:
        info = os.lstat(path)
    except OSError as e:
        sys.exit('--key-file %s: %s (create it: see server/README.md "Tester bots")' % (path, e.strerror))
    if not stat.S_ISREG(info.st_mode):
        sys.exit('--key-file %s: not a plain file' % path)
    if info.st_uid not in (0, os.getuid()):
        sys.exit('--key-file %s: not owned by root' % path)
    if info.st_mode & 0o077:
        sys.exit('--key-file %s: readable by group or others (chmod 600)' % path)
    with open(path) as f:
        key = f.read().strip()
    if not re.match(r'^[0-9a-fA-F]{64}$', key):
        sys.exit('--key-file %s: not 64 hex digits' % path)
    raw = bytes.fromhex(key)
    if raw == LT.GUARD_DEV_KEY:
        sys.exit('--key-file %s: that is the public development key; the live server needs the real client key' % path)
    return raw


def dev_key_allowed(config_text):
    """config.lua lets the development key in (clientGuardAllowDevKey = true): never on this server"""
    text = re.sub(r'--[^\n]*', '', config_text or '')
    m = re.search(r'^\s*clientGuardAllowDevKey\s*=\s*(\w+)', text, re.M)
    return bool(m and m.group(1).lower() == 'true')


def lua_setting_string(config_text, name):
    """the plain string value of NAME = "..." in config.lua, or '' (an expression such as os.getenv counts as '')"""
    text = re.sub(r'--[^\n]*', '', config_text or '')
    m = re.search(r'^\s*%s\s*=\s*"([^"\n]*)"' % re.escape(name), text, re.M)
    return m.group(1) if m else ''


def login_key_file(config_text, server_dir, env=None):
    """the first file of rsaKeyFile as the engine reads it (src-patches/0046): a plain string, or
    os.getenv("CHAOS_RSA_KEY_FILE") or "x" (prod_config.py) read from ENV (chaos-ctl.sh loads chaos.env); empty means
    key.pem. A relative path is under SERVER_DIR, as the engine starts there. Returns (path, configured)"""
    env = os.environ if env is None else env
    text = re.sub(r'--[^\n]*', '', config_text or '')
    value, configured = '', False
    m = re.search(r'^\s*rsaKeyFile\s*=\s*([^\n]*)', text, re.M)
    if m:
        expr = m.group(1)
        g = re.match(r'\s*os\.getenv\(\s*"(\w+)"\s*\)(?:\s*or\s*"([^"\n]*)")?', expr)
        if g:
            value = (env.get(g.group(1)) or '').strip() or (g.group(2) or '')
        else:
            value = lua_setting_string(config_text, 'rsaKeyFile')
        configured = True
    first = value.split(',')[0].strip() or 'key.pem'
    configured = configured and first != 'key.pem'
    return (first if os.path.isabs(first) else os.path.join(server_dir, first)), configured


def manifest_floor(text):
    """min_package of an updater manifest (an envelope with JSON inside a JSON string), the same reading as the
    engine's ClientGuard::manifestFloor (src-patches/0021); None when absent"""
    m = re.search(r'min_package[\\":\s]{0,16}?(\d{1,5})', text or '')
    return int(m.group(1)) if m else None


def guard_build(config_text, read=None):
    """the client build the bots announce: the engine refuses a build missing from clientGuardBuilds or below the
    min_package of clientGuardManifest (ClientGuard::gateReason), so take the newest build both accept"""
    read = read or LT.read_text
    builds = sorted({int(t) for t in re.split(r'[\s,;]+', lua_setting_string(config_text, 'clientGuardBuilds'))
                     if t.isdigit() and int(t) <= 0xFFFF})
    floor = 0
    manifest = lua_setting_string(config_text, 'clientGuardManifest')
    if manifest:
        try:
            floor = manifest_floor(read(manifest)) or 0
        except OSError:
            floor = 0
    ok = [b for b in builds if b >= floor]
    if ok:
        return ok[-1]
    if builds:
        return builds[-1]
    return max(1, min(floor, 0xFFFF))


def binds_only_global(config_text):
    text = re.sub(r'--[^\n]*', '', config_text or '')
    m = re.search(r'^\s*bindOnlyGlobalAddress\s*=\s*(\w+)', text, re.M)
    return bool(m and m.group(1).lower() == 'true')


# ------------------------------------------------------------------------------------------------ database
def mysql_cmd(db):
    """the mysql command line and its temporary option file (the password never on a command line)"""
    fd, opt = tempfile.mkstemp(prefix='chaos_testers_', suffix='.cnf')
    os.chmod(opt, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write('[client]\n')
        if os.environ.get('CHAOS_DB_SOCKET'):
            f.write('socket="%s"\n' % os.environ['CHAOS_DB_SOCKET'].replace('"', ''))
        else:
            f.write('host="%s"\nport="%s"\n' % (os.environ.get('CHAOS_DB_HOST', '127.0.0.1').replace('"', ''),
                                              os.environ.get('CHAOS_DB_PORT', '3306').replace('"', '')))
        f.write('user="%s"\n' % os.environ.get('CHAOS_DB_USER', 'chaos').replace('"', ''))
        f.write('password="%s"\n' % os.environ.get('CHAOS_DB_PASS', '').replace('\\', '\\\\').replace('"', '\\"'))
    client = os.environ.get('CHAOS_MYSQL') or shutil.which('mysql') or shutil.which('mariadb') or 'mysql'
    return [client, '--defaults-extra-file=' + opt, '--batch', '-N', db], opt


def sql(statements, db=None):
    db = db or os.environ.get('CHAOS_DB_NAME', 'chaos')
    cmd, opt = mysql_cmd(db)
    try:
        proc = subprocess.run(cmd, input='\n'.join(statements).encode(), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT)
        out = proc.stdout.decode(errors='replace')
        if proc.returncode != 0:
            sys.exit('database: ' + out.strip())
        return out
    finally:
        os.unlink(opt)


def rows(out):
    return [line.split('\t') for line in out.splitlines() if line.strip()]


def ids_sql(ids):
    clean = sorted({int(i) for i in ids})
    return ','.join(str(i) for i in clean) if clean else 'NULL'


# ------------------------------------------------------------------------------------------------ setup
def pbkdf2_hash(password, iterations):
    """accounts.password as the website writes it (engine src-patch 0014); always salted PBKDF2: the testers
    never write the old unsalted SHA-1 that loadtest.py's --hash-iterations 0 allows"""
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, iterations, 32)
    return 'pbkdf2-sha256$%d$%s$%s' % (iterations, base64.b64encode(salt).decode(), base64.b64encode(key).decode())


# the level bands of the testers (beta 2026-10-22: up to the endgame, 2000)
LEVELS = (30, 100, 250, 500, 750, 1000, 1250, 1500, 1750, 2000)


def plan_bots(count, classes, levels, story=False):
    """[(class, level)] of the testers: the levels in turn, so every band gets count / len(levels) of them whatever
    the number of classes, and the classes shifted by one each round, so a band does not get the same classes (the
    load test's assign() fills the bands class by class: 100 testers over 15 classes never reached the last bands)"""
    wheel = [name for name, w in classes for _ in range(w)]
    if story:   # O1266: every story bot starts at the level of its act: the classes in turn (six bots over three classes got one Warrior)
        return [(wheel[i % len(wheel)], levels[i % len(levels)]) for i in range(count)]
    plan = [(wheel[(i + i // len(levels)) % len(wheel)], levels[i % len(levels)]) for i in range(count)]
    # the shift skips classes (21 testers over 21 classes left 3 out): with at least one tester a class, a class seen
    # twice gives its later place to a class not seen yet, in the same band
    missing = [c for c in dict.fromkeys(wheel) if c not in {c for c, _ in plan}]
    seen = set()
    for k, (c, lv) in enumerate(plan):
        if c in seen and missing:
            plan[k] = (missing.pop(0), lv)
        seen.add(plan[k][0])
    return plan


def plan_classes(spec, vocations):
    """[(name, weight)]: 'auto' = every class of vocations.xml except None (id 0)"""
    if spec == 'auto':
        return [(name, 1) for name, v in sorted(vocations.items(), key=lambda kv: kv[1]['id']) if v['id'] > 0]
    weights = LT.parse_weights(spec)
    missing = [n for n, _ in weights if n not in vocations]
    if missing:
        sys.exit('--classes: no such vocation in vocations.xml: %s' % ', '.join(missing))
    return weights


def setup_statements(bots, pw_hash_of):
    """the INSERTs of the tester accounts, characters and their marker storages (names checked before)"""
    st = []
    for b in bots:
        assert safe_account(b['account']) and safe_name(b['name'])
        st.append("INSERT INTO `accounts` (`name`, `password`, `email`, `type`) VALUES ('%s', '%s', '', 1);"
                  % (b['account'], pw_hash_of(b)))
        st.append("INSERT INTO `players` (`name`, `account_id`, `group_id`, `vocation`, `level`, `health`, `healthmax`, "
                  "`experience`, `mana`, `manamax`, `maglevel`, `skill_fist`, `skill_club`, `skill_sword`, `skill_axe`, "
                  "`skill_dist`, `skill_shielding`, `cap`, `town_id`, `posx`, `posy`, `posz`, `lastlogin`, `looktype`, `sex`) "
                  "SELECT '%s', `id`, 1, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, %d, "
                  "UNIX_TIMESTAMP() - 86400, 128, 1 FROM `accounts` WHERE `name` = '%s';"
                  % (b['name'], b['vocation'], b['level'], b['hp'], b['hp'], LT.exp_for_level(b['level']), b['mana'],
                     b['mana'], b['ml'], b['skill'], b['skill'], b['skill'], b['skill'], b['skill'], b['skill'],
                     b.get('cap', 3000), b['town'], b['pos'][0], b['pos'][1], b['pos'][2], b['account']))
        if b.get('balance'):   # setup --story-act: the bank gold of the acts before (tester_worldwalk.story_gold)
            st.append("UPDATE `players` SET `balance` = %d WHERE `name` = '%s';" % (int(b['balance']), b['name']))
        for off, val in ((0, 1), (2, b['pos'][0]), (3, b['pos'][1]), (4, b['pos'][2])):
            st.append("INSERT INTO `player_storage` (`player_id`, `key`, `value`) SELECT `id`, %d, %d FROM `players` "
                      "WHERE `name` = '%s';" % (TC.TESTER_STORAGE + off, val, b['name']))
    return st


def ramp_pause(ramp, rnd=random):
    """seconds between two logins: `ramp`, and from 2 s on 0.5 to 1.5 times it, so the bots of one temple tile do not reach their
    first NPC in step (run 50917783128; review of #826). The mean stays `ramp`"""
    return ramp * (0.5 + rnd.random()) if ramp >= 2 else ramp


def start_stats(text):
    """{vocation id: (health, mana, gainhp, gainmana)} of a start_stats.lua (one row per line, as the file asks of its readers)"""
    out = {}
    for m in re.finditer(r'^\s*\[(\d+)\]\s*=\s*\{health = (\d+), mana = (\d+),[^}]*gainhp = (\d+), gainmana = (\d+)', text or '', re.M):
        out[int(m.group(1))] = tuple(int(g) for g in m.groups()[1:])
    return out


def start_hp_mana(row, level):
    """health and mana of a character of `level` by its start_stats row (NP.statsFor: the level 1 row plus (level - 1) gains). Run
    50917783128: loadtest.class_stats gave every class 185 / 90 at level 8, a Mystic has 185 / 300 there"""
    up = max(0, level - 1)
    return row[0] + up * row[2], row[1] + up * row[3]


SNAP_REACH = 30  # sqm round a hunt mark in which a spawn centre safe for the level is looked for
SNAP_CLEAR = 14  # sqm round the chosen centre in which every other spawn centre must be safe too (their monsters aggro)


def place_testers(levels, hunts, temples, index=None, centres=None):
    """one position per tester: in a hunt its level may hold (TC.safe_hunts: the whole band, in hunting levels, at or under
    the level), on the nearest spawn centre whose monsters all hunt at or under the level (spawn_levels; none within SNAP_REACH:
    the temple)"""
    pos = LT.level_positions(hunts, temples, levels, 0.0, pick=TC.safe_hunts if hunts else None)
    if index is None:
        return pos
    out = []
    for i, (p, lv) in enumerate(zip(pos, levels)):
        q = LT.snap_to_spawn(p, index, reach=SNAP_REACH if centres is not None else 12, centre_levels=centres, max_level=lv,
                             clear=SNAP_CLEAR)
        if centres is not None and centres.get(q, 10 ** 9) > lv and q not in temples:
            q = tuple(temples[i % len(temples)])  # no safe spawn within reach: the temple, a player's start
        out.append(q)
    return out


def setup(a):
    if not 1 <= a.count <= TC.MAX_BOTS:
        sys.exit('--count 1..%d' % TC.MAX_BOTS)
    st = load_state(a.state)
    if st.get('bots'):
        sys.exit('%s already lists %d testers: run cleanup first' % (state_path(a.state), len(st['bots'])))
    data = os.path.join(a.server_dir, 'data')
    vocs = LT.parse_vocations(LT.read_text(os.path.join(data, 'XML', 'vocations.xml')))
    classes = plan_classes(a.classes, vocs)
    levels = [int(v) for v in a.levels.split(',') if v.strip()]
    world = TWW.load_world(a.server_dir)
    if world is not None:
        # O985: a generated world (install_world.py): its own temples, zone starts and spawn file; data/chaos_poi.lua and the first
        # spawn file of data/world are the base map's there
        temples, hunts = TWW.world_marks(world)
        spawns = [world['spawn']] if os.path.isfile(world['spawn']) else []
        if not temples:
            sys.exit('no temples in the installed world %s (data/world/%s.json, -campaign.json)' % (world['id'], world['id']))
    else:
        poi = LT.read_text(os.path.join(data, 'chaos_poi.lua'))
        temples = [m[1:] for m in LT.poi_marks(poi) if m[0] == 'temple']
        hunts = LT.hunt_marks(poi)
        if not temples:
            sys.exit('no temple marks in data/chaos_poi.lua (install step poi)')
        spawns = sorted(__import__('glob').glob(os.path.join(data, 'world', '*-spawn.xml')))[:1]
    plan = plan_bots(a.count, classes, levels, getattr(a, 'story_act', -1) >= 0)
    index = LT.spawn_index(LT.read_text(spawns[0])) if spawns else None
    centres = None
    pool = os.path.join(data, 'scripts', 'chaos', 'bounty_pool.lua')
    if spawns and os.path.isfile(pool):
        wcfg = os.path.join(data, 'scripts', 'chaos', 'waystone_tiers_config.lua')
        blocked = LT.waystone_areas(LT.read_text(wcfg)) if os.path.isfile(wcfg) else ()
        centres = LT.spawn_levels(LT.read_text(spawns[0]), LT.pool_levels(LT.read_text(pool)), blocked=blocked)
    elif spawns:
        print('no data/scripts/chaos/bounty_pool.lua: the testers are not kept off spawns above their level')
    positions = place_testers([lv for _, lv in plan], hunts, temples, index, centres)
    if a.journey:   # O654: the characters begin where a new one does, in the temple of Cinderhold; the journey takes them to the hunts
        positions = [TJ.start_position(temples) for _ in plan]
    if getattr(a, 'worldwalk', False):   # O985: the world walk begins in the first temple of the world (each bot then goes to its region)
        positions = [tuple(temples[0]) for _ in plan]
    story = None
    if getattr(a, 'story_act', -1) >= 0:   # the story walk from act N: its town's temple, its band floor, the gold of the acts before
        story = TWW.story_start(world, a.story_act) if world is not None else None
        if story is None:
            sys.exit('--story-act %d: no such story act with a quest town in the installed campaign world' % a.story_act)
        if getattr(a, 'own_gold', False):
            story['gold'] = TWW.prologue_pay()
        plan = [(cls, story['level']) for cls, _ in plan]
        positions = [tuple(story['temple']) for _ in plan]
        print('story act %d (%s): level %d, the temple of %s, %d bank gold' % (
            story['act'], story['id'], story['level'], story['town'], story['gold']))
    # names: the first free "Tester Xxx" (a name a player already has is skipped, never touched)
    taken = {r[0] for r in rows(sql(["SELECT `name` FROM `players` WHERE `name` LIKE 'Tester %';"]))}
    bots, i = [], 0
    path = os.path.join(data, 'scripts', 'chaos', 'start_stats.lua')
    if not os.path.isfile(path):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'scripts', 'chaos', 'start_stats.lua')
    starts = start_stats(LT.read_text(path)) if os.path.isfile(path) else {}
    for k, (cls, level) in enumerate(plan):
        while tester_name(i) in taken:
            i += 1
        name = tester_name(i)
        i += 1
        hp, mana, ml, skill = LT.class_stats(cls, level, vocs[cls])
        if vocs[cls]['id'] in starts:   # the class's own health and mana at its level, as the server makes them (start_stats.lua)
            hp, mana = start_hp_mana(starts[vocs[cls]['id']], level)
        bots.append({'account': new_account_name(), 'password': secrets.token_urlsafe(18), 'name': name,
                     'class': cls, 'vocation': vocs[cls]['id'], 'level': level, 'hp': hp, 'mana': mana, 'ml': ml,
                     'skill': skill, 'town': (story or {}).get('town_id') or a.town, 'pos': list(positions[k]),
                     # O656: the capacity of a real character of that level (17970 at level 8, the class's gaincap a level); 3000 for every level
                     # ran out (0) after enough deaths, each one takes a level and its gaincap, and a bot could carry nothing: "You do not have enough capacity"
                     'cap': 17970 + max(0, level - 8) * int(vocs[cls].get('cap', 20))})
        if story is not None:
            bots[-1].update(story_act=story['act'], balance=story['gold'])
    exist = rows(sql(["SELECT `name` FROM `accounts` WHERE `name` IN (%s);"
                      % ','.join("'%s'" % b['account'] for b in bots)]))
    if exist:
        sys.exit('account names already exist (random clash, run setup again): %s' % exist)
    hashes = {b['account']: pbkdf2_hash(b['password'], a.hash_iterations) for b in bots}
    # the state first: a cleanup after a crash half way still finds every account by name
    st = {'bots': bots, 'created': int(time.time()), 'server_dir': a.server_dir}
    save_state(a.state, st)
    sql(setup_statements(bots, lambda b: hashes[b['account']]))
    got = rows(sql(["SELECT p.`id`, p.`name`, a.`id`, a.`name` FROM `players` p JOIN `accounts` a ON a.`id` = "
                    "p.`account_id` WHERE a.`name` IN (%s);" % ','.join("'%s'" % b['account'] for b in bots)]))
    by_acc = {r[3]: r for r in got}
    for b in bots:
        r = by_acc.get(b['account'])
        if r and r[1] == b['name']:
            b['player_id'], b['account_id'] = int(r[0]), int(r[2])
    save_state(a.state, st)
    print('%d tester characters created (%d classes, levels %s); state: %s' % (
        sum(1 for b in bots if 'player_id' in b), len(classes), a.levels, state_path(a.state)))


# ------------------------------------------------------------------------------------------------ closed test mode (O582)
def closed_start(a, entries, st):
    """--closed: only with the switch on (data/chaos_testers_closed); leftovers of an older run go, then the two tester guilds are
    made before the bots log in (the engine loads a guild at login). The plan is kept in the state and in a.closed_plan"""
    if not TCL.flag_on(a.server_dir):
        sys.exit('closed test mode is off: chaos-ctl.sh testers closed on (data/chaos_testers_closed)')
    ids = [int(b['player_id']) for b in entries if b.get('player_id')]
    sql(closed_clean(ids))
    a.closed_plan = TCL.plan([b['name'] for b in entries])
    if a.closed_plan['guilds']:
        sql(TCL.guild_statements(a.closed_plan))
    st['closed'] = {'guilds': [g['name'] for g in a.closed_plan['guilds']], 'at': int(time.time())}
    save_state(a.state, st)
    print('closed test mode: %s' % (', '.join('%s (%d members)' % (g['name'], len(g['members'])) for g in a.closed_plan['guilds'])
                                    or 'no guilds (fewer than %d bots per guild)' % TCL.MIN_MEMBERS), flush=True)


def closed_tables():
    """the names of the tables closed mode touches that exist now"""
    out = rows(sql(["SELECT `TABLE_NAME` FROM `information_schema`.`TABLES` WHERE `TABLE_SCHEMA` = DATABASE() AND "
                    "(`TABLE_NAME` LIKE 'chaos\\_%' OR `TABLE_NAME` LIKE 'guild%');"]))
    return {r[0] for r in out if r}


def closed_clean(ids):
    return TCL.clean_statements(closed_tables(), ids)


def market_finish(a):
    """O805: after a walking run, the testers' market book (realm 900000001: offers, buy orders, price history) goes, like the closed
    run's; players never saw it (market_core.lua realmClause). Nothing to do while closed test mode is off: the server took no write"""
    if getattr(a, 'journey', False) or getattr(a, 'video', False) or not TCL.flag_on(a.server_dir):
        return
    try:
        st = TT.clean_statements(closed_tables())
        if st:
            sql(st)
            print('testers\' market book cleaned (%d statements)' % len(st), flush=True)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - the report must still be written
        print('testers\' market book not cleaned: %s' % e, flush=True)


def closed_finish(a, entries):
    """the run is over: the guilds, wars, tester market book and tester arena records it made go"""
    try:
        sql(closed_clean([int(b['player_id']) for b in entries if b.get('player_id')]))
        print('closed test mode: guilds, orders and arena records of the run removed', flush=True)
    except (SystemExit, OSError, subprocess.SubprocessError) as e:
        print('closed test mode: the clean-up failed (%s): testers cleanup --yes removes them' % e, flush=True)


def guild_clean(ids):
    """O808: the guilds the bots founded in a walking run (tester_guild.WORDS names owned by testers), their wars, ranks, members, invites"""
    return TG.clean_statements(closed_tables(), ids)


def guild_finish(a, entries, when='end'):
    """O808: a walking run's tester guilds and wars go at its start (leftovers) and its end; a run of no walk made none"""
    if not getattr(a, 'walk', False) or (getattr(a, 'closed', False) and not getattr(a, 'guided', False)) or getattr(a, 'journey', False) \
            or getattr(a, 'video', False):   # O820: a guided run's guild rows walk like the free run's
        return
    try:
        sql(guild_clean([int(b['player_id']) for b in entries if b.get('player_id')]))
        print('guilds of the bots (O808): %s' % ('leftovers removed' if when == 'start' else 'guilds and wars of the run removed'), flush=True)
    except (SystemExit, OSError, subprocess.SubprocessError) as e:
        print('guilds of the bots (O808): the clean-up failed (%s): testers cleanup --yes removes them' % e, flush=True)


def pvp_finish(a, entries):
    """O811: the run is over: the tester arena matches, ratings, season rows, honor and Marches rows its PvP made go (by player id)"""
    try:
        sql(PVP.clean_statements(closed_tables(), [int(b['player_id']) for b in entries if b.get('player_id')]))
        print('PvP: the tester arena records, ratings and Marches rows of the run removed', flush=True)
    except (SystemExit, OSError, subprocess.SubprocessError) as e:
        print('PvP: the clean-up failed (%s): testers cleanup --yes removes them' % e, flush=True)


# ------------------------------------------------------------------------------------------------ cleanup
def cleanup_targets(state_bots, db_rows):
    """the (player ids, account ids) cleanup may delete. db_rows: [(player id, player name, account id, account name,
    tester storage value)] of the candidates (the state's ids and every character with the tester storage).
    A row qualifies only with the storage 1 AND a "Tester Xxx" name AND a "tstbot..." account."""
    players, accounts = set(), set()
    for pid, pname, aid, aname, mark in db_rows:
        if str(mark) == '1' and safe_name(pname) and safe_account(aname):
            players.add(int(pid))
            accounts.add(int(aid))
    # accounts of the state with no character left (setup crashed between the two INSERTs)
    return players, accounts


KICK_WAIT = 8  # seconds: remote_cmd.lua takes remote.cmd every 2.5 s, a kicked character is saved on its way out


def kick_lines(names):
    """remote.cmd lines that kick the given characters: only exact "Tester Xxx" names (server/README.md "Tester bots")"""
    return ['kick %s' % n for n in sorted(set(names)) if safe_name(n)]


def kick_online(server_dir, names, wait):
    """Delete a character that is still in game and the engine cannot save it any more: its `players` row is gone
    (Game::saveIncremental logs "Could not save player", at shutdown "Error while saving player"). So the testers are
    kicked first, through the server's remote commands, and cleanup waits for their save. No server folder or no
    server running: remote.cmd is not read, and the server removes a leftover file at its start."""
    lines = kick_lines(names)
    if not lines or not server_dir or not os.path.isdir(server_dir):
        return 0
    with open(os.path.join(server_dir, 'remote.cmd'), 'a') as f:
        f.write('\n'.join(lines) + '\n')
    if wait > 0:
        time.sleep(wait)
    return len(lines)


def cleanup(a):
    st = load_state(a.state)
    pids = [int(b['player_id']) for b in st.get('bots', []) if b.get('player_id')]
    accs = [b['account'] for b in st.get('bots', []) if safe_account(b.get('account'))]
    spares = [s for s in st.get('spares', []) if safe_account(s.get('account')) and safe_name(s.get('name'))]   # O815: the bazaar ring
    accs += [s['account'] for s in spares]
    cand = rows(sql([
        "SELECT p.`id`, p.`name`, a.`id`, a.`name`, IFNULL(s.`value`, 0) FROM `players` p JOIN `accounts` a ON a.`id` = "
        "p.`account_id` LEFT JOIN `player_storage` s ON s.`player_id` = p.`id` AND s.`key` = %d WHERE p.`id` IN (%s) "
        "OR s.`value` = 1;" % (TC.TESTER_STORAGE, ids_sql(pids))]))
    players, accounts = cleanup_targets(st.get('bots', []), [tuple(r) for r in cand if len(r) == 5])
    # empty accounts of the state (no character): by exact name, and only when no character is on them
    if accs:
        for r in rows(sql(["SELECT a.`id`, a.`name` FROM `accounts` a LEFT JOIN `players` p ON p.`account_id` = a.`id` "
                           "WHERE a.`name` IN (%s) AND p.`id` IS NULL;" % ','.join("'%s'" % n for n in accs)])):
            if safe_account(r[1]):
                accounts.add(int(r[0]))
    skipped = [r for r in cand if len(r) == 5 and int(r[0]) not in players]
    for r in skipped:
        print('NOT deleted (not a tester by every rule): player %s %r account %r' % (r[0], r[1], r[3]))
    if not players and not accounts:
        print('no tester characters or accounts in the database')
        if not a.dry:
            st['bots'] = []
            st.pop('spares', None)
            save_state(a.state, st)
        return
    tables = rows(sql(["SELECT `TABLE_NAME`, `COLUMN_NAME` FROM `information_schema`.`COLUMNS` WHERE "
                       "`TABLE_SCHEMA` = DATABASE() AND (`COLUMN_NAME` IN ('player_id', 'account_id') OR `COLUMN_NAME` "
                       "LIKE '%\\_player\\_id' OR `COLUMN_NAME` LIKE '%\\_account\\_id') AND `TABLE_NAME` NOT IN "
                       "('players', 'accounts') ORDER BY 1, 2;"]))
    has_houses = bool(rows(sql(["SELECT 1 FROM `information_schema`.`TABLES` WHERE `TABLE_SCHEMA` = DATABASE() AND "
                                "`TABLE_NAME` = 'houses';"])))
    stmts = closed_clean(players) + cleanup_statements(tables, players, accounts, has_houses)
    stmts = guild_clean(players) + stmts   # O808: guilds the bots founded in a walking run
    stmts = TA.clean_statements(closed_tables(), [s['name'] for s in spares], [s['account'] for s in spares]) + stmts   # O815: bazaar rows by exact names
    print('cleanup: %d characters, %d accounts; rows in %d tables' % (len(players), len(accounts), len(tables)))
    if a.dry:
        print('\n'.join(stmts))
        return
    names = [r[1] for r in cand if len(r) == 5 and int(r[0]) in players]
    kicked = kick_online(a.server_dir, names, a.kick_wait)
    if kicked:
        print('kicked %d tester characters still in game, waited %d s for their save' % (kicked, a.kick_wait))
    sql(stmts)
    st['bots'] = []
    st.pop('spares', None)
    st['cleaned'] = int(time.time())
    save_state(a.state, st)
    print('tester accounts, characters and their rows deleted')


def cleanup_statements(tables, players, accounts, has_houses=False):
    """DELETEs by exact ids only: every row whose player column (player_id, *_player_id) or account column (account_id,
    *_account_id) holds a tester's id, a house a tester owns given back, then players, then accounts"""
    p, acc = ids_sql(players), ids_sql(accounts)
    out = []
    for table, column in tables:
        if not re.match(r'^[A-Za-z0-9_]+$', table) or not re.match(r'^([a-z0-9_]+_)?(player|account)_id$', column):
            continue
        out.append('DELETE FROM `%s` WHERE `%s` IN (%s);' % (table, column, acc if column.endswith('account_id') else p))
    if has_houses:
        out.append('UPDATE `houses` SET `owner` = 0 WHERE `owner` IN (%s);' % p)
        out.append('UPDATE `houses` SET `bid` = 0, `bid_end` = 0, `last_bid` = 0, `highest_bidder` = 0 '
                   'WHERE `highest_bidder` IN (%s);' % p)
    out.append('DELETE FROM `players` WHERE `id` IN (%s);' % p)
    out.append('DELETE FROM `accounts` WHERE `id` IN (%s) AND NOT EXISTS (SELECT 1 FROM `players` WHERE '
               '`account_id` IN (%s));' % (acc, acc))
    return out


# ------------------------------------------------------------------------------------------------ the bot
SHOP_RE_CACHE = {}
WALKED_INTO = 'not possible (a blind step into an obstacle)'  # expected (tester_core.EXPECTED)
ACT_WINDOW = 1.5   # O802: seconds after an action in which a "not possible" is named after it
# O800: since O584 `!tester bag` empties nothing; the finding is a full bag right after the bot kept it (sold, dropped, wore)
ROOM_AFTER_BAG = 'not enough room right after the bag was kept'  # a bug if it happens
NPC_CHANNEL = 12  # TALKTYPE_PRIVATE_PN: words to the NPC a player is talking to (the client's NPC channel)
SHOP_NOTHING = 'shop: Loot Buyer buys nothing the tester carries'  # expected (tester_core.EXPECTED)


NO_PRICE = 0xFFFFFFFF
SHOP_UNSET = 'shop: the trade window prices an item the NPC does not trade as 4294967295 (-1 as u32; install_all step shopprices)'


def trade_miss(bot):
    """O802: why no trade window came, for the failure line: the window came and could not be read, the NPC answered the
    greeting and not the trade word, or it never answered the greeting"""
    if getattr(bot, 'shop_unreadable', False):
        return 'a window came, unreadable'
    return 'it answered' if bot.npc_spoke else 'no answer to hi'


def parse_shop(plain, npc):
    """the NPC trade window (0x7A, the NPC's name, u16 count, items: u16 client id, u8 sub, string name, u32 weight,
    u32 buy, u32 sell) in a decrypted message, or None"""
    key = b'\x7a' + struct.pack('<H', len(npc)) + npc.encode('latin-1', 'replace')
    i = plain.find(key)
    if i < 0:
        return None
    i += len(key)
    items = []
    try:
        count = struct.unpack_from('<H', plain, i)[0]
        i += 2
        for _ in range(min(count, 500)):
            cid, sub = struct.unpack_from('<HB', plain, i)
            name, i = LT.read_string(plain, i + 3)
            weight, buy, sell = struct.unpack_from('<III', plain, i)
            i += 12
            # the stock ShopModule prices "not sold / not bought" as -1 and the engine sends it as a u32: 4294967295
            # (patch_shop_prices.py makes it 0). Such a price is no offer: a trade on it raises a Lua error in the NPC
            unset = NO_PRICE in (buy, sell)
            items.append({'id': cid, 'sub': sub, 'name': name, 'buy': 0 if buy == NO_PRICE else buy,
                          'sell': 0 if sell == NO_PRICE else sell, 'unset': unset})
        return items
    except (struct.error, IndexError):
        # O802: a window cut short (a long list at the end of a message) still lists what it holds: the rest is sold next visit
        return items or None


EXT_RE = re.compile(rb'\x32([\x00-\xff])([\x00-\xff]{2})')


def extended_messages(plain):
    """[(opcode, text)] of the extended opcode messages (0x32, u8 opcode, string) in a decrypted message"""
    out = []
    at = 0
    while True:
        m = EXT_RE.search(plain, at)
        if m is None:
            break
        n = struct.unpack('<H', m.group(2))[0]
        body = plain[m.end():m.end() + n]
        if n and len(body) == n and body[:1] in (b'{', b'[', b'S', b'P', b'E'):
            out.append((m.group(1)[0], body.decode('latin-1')))
            at = m.end() + n
        else:
            # O661: a 0x32 byte of another message (an item id of a map update) is no header; the scan goes on one byte after it. It went on after the
            # four bytes of the false header (finditer), which swallowed the real header that followed a 0x32: the first answer of a window that
            # came right after a map update was lost for the bots (the hideout's first `place`, 3 of 3 fresh rooms)
            at = m.start() + 1
    return out


def parse_modal(plain, ids):
    """[{id, title, message, buttons: [(id, text)], choices: [(id, text)], escape, enter}] of the modal windows (0xfa: u32 id, title, message, u8 buttons
    {text, u8 id}, u8 choices {text, u8 id}, u8 escape, u8 enter, u8 priority) in a decrypted message whose id is one of `ids` (O655: the bots know the
    ids of the windows of the Oracle and of Archivist Maelis from the server's settings, the message is not framed by packets here)"""
    out = []
    for wid in ids:
        key = b'\xfa' + struct.pack('<I', wid)
        at = plain.find(key)
        while at >= 0:
            i = at + 5
            try:
                def text(i):
                    n = struct.unpack_from('<H', plain, i)[0]
                    if i + 2 + n > len(plain):
                        raise IndexError
                    return plain[i + 2:i + 2 + n].decode('latin-1'), i + 2 + n
                title, i = text(i)
                message, i = text(i)
                nb = plain[i]
                i += 1
                buttons = []
                for _ in range(nb):
                    t, i = text(i)
                    buttons.append((plain[i], t))
                    i += 1
                nc = plain[i]
                i += 1
                choices = []
                for _ in range(nc):
                    t, i = text(i)
                    choices.append((plain[i], t))
                    i += 1
                out.append({'id': wid, 'title': title, 'message': message, 'buttons': buttons, 'choices': choices, 'escape': plain[i], 'enter': plain[i + 1]})
            except (struct.error, IndexError):
                pass
            at = plain.find(key, at + 1)
    return out


MODAL_IDS = (7101, 7102) + tuple(range(7111, 7150)) + (7170, 7171)   # O655: the Oracle's trial, choice and confirm windows (ascension_quest_config.lua modal), the tales (tales_config.lua)
MODAL_IDS = MODAL_IDS + (5000,)   # O662: the waypoint window of the base script (customs/waypoints/waypoint.lua: choices by town, button 110 Select)
MODAL_IDS = MODAL_IDS + (7490,)   # O667: the Keeper of the Pinnacle's window of the four bosses (pinnacle_config.lua modal.list)

LIVE_POLL = 20.0   # seconds without a position before a bot asks the helper `info` for the live map (O727)
LIVE_EVERY = 1.0   # seconds between two looks of the live writer at the files that are due (O727)
ACTIVITY_MAX = 300000  # lines of one run's activity log (100 testers, 60 minutes: about 40,000)


class Results:
    """what every bot saw, for the report (written to the state folder as run.json); with `activity` (a path) every
    action, its outcome and every error, one line each, as it happens (runs/<run>.log, the owner reads it with
    chaos-ctl.sh testers log)"""

    def __init__(self, n, activity=None):
        self.lines = 0
        self.activity = None
        self.live = None   # O727: a bot_live.BotBoard while the run publishes its bots (every log line is also the bot's live log)
        if activity:
            os.makedirs(os.path.dirname(activity), mode=0o700, exist_ok=True)
            fd = os.open(activity, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            self.activity = os.fdopen(fd, 'a', buffering=1, encoding='utf-8', errors='replace')
        self.d = {'bots': n, 'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'logins': 0, 'deaths': 0, 'relogs': 0,
                  'reconnects': 0, 'behaviours': {}, 'failures': {}, 'lua_errors': {}, 'kicks': {}, 'anomalies': [],
                  'first': {}, 'coverage': {}}

    def log(self, bot, kind, text):
        """one line of the activity log: time, tester (level, class), what, outcome or error"""
        if self.live is not None and bot is not None:
            self.live.log(bot.name, text, kind)
        if not self.activity or self.lines >= ACTIVITY_MAX:
            return
        self.lines += 1
        who = '%s (L%s %s)' % (bot.name, bot.level, bot.cls) if bot is not None else '-'
        line = '%s %s %-8s %s' % (time.strftime('%H:%M:%S'), who, kind, ' '.join(str(text).split()))
        if self.lines == ACTIVITY_MAX:
            line += ' [the log stops here: %d lines]' % ACTIVITY_MAX
        try:
            self.activity.write(line + '\n')
        except OSError:
            self.activity = None

    def close(self):
        if self.activity:
            self.activity.close()
            self.activity = None

    def first(self, key, bot):
        self.d['first'].setdefault(key, {'bot': bot.name, 'did': bot.last, 'at': time.strftime('%H:%M:%S')})

    def count(self, table, key, bot):
        t = self.d[table]
        t[key] = t.get(key, 0) + 1
        self.log(bot, {'failures': 'FAIL', 'lua_errors': 'LUAERROR', 'kicks': 'KICK'}.get(table, table.upper()), key)
        self.first({'failures': 'fail:', 'lua_errors': 'lua:', 'kicks': 'kick:'}.get(table, table + ':') + key, bot)

    # seconds an answer of the helper took: the buckets of the report's "Helper answers" line
    HELPER_BUCKETS = (1.0, 2.0, 4.0, 8.0)

    def helper_answer(self, outcome, seconds=None):
        """outcome: 'answered' (with the seconds it took), 'late' (an answer after its wait, dropped), 'lost' (no answer in time
        from a bot that was still there). Why: the first live run of 100 bots read "no helper answer" in 4 % of the commands,
        and no way to tell a busy server from a helper that never answered (O579)"""
        h = self.d.setdefault('helper', {'answered': 0, 'late': 0, 'lost': 0, 'slow': [0] * (len(self.HELPER_BUCKETS) + 1),
                                         'max_s': 0.0})
        if outcome == 'late' or outcome == 'lost':
            h[outcome] += 1
        else:
            h['answered'] += 1
        if seconds is not None:
            i = 0
            while i < len(self.HELPER_BUCKETS) and seconds >= self.HELPER_BUCKETS[i]:
                i += 1
            h['slow'][i] += 1
            h['max_s'] = round(max(h['max_s'], seconds), 1)

    def keep(self, key, n=1):
        """the bag keeping counters of the report's "Bag keeping" line (O584)"""
        k = self.d.setdefault('keep', {})
        k[key] = k.get(key, 0) + n

    def behaviour(self, name, outcome, bot=None):
        b = self.d['behaviours'].setdefault(name, {'tried': 0, 'ok': 0, 'failed': 0, 'expected': 0})
        b[outcome] = b.get(outcome, 0) + 1
        if bot is not None and outcome != 'tried':
            self.log(bot, 'do', '%s %s' % (name, outcome))

    def anomaly(self, rule, bot, **data):
        if len(self.d['anomalies']) < 500:
            data.update(rule=rule, who=bot.name, did=bot.last, t=int(time.time()))
            self.d['anomalies'].append(data)
        self.log(bot, 'ANOMALY', '%s while %s %s' % (rule, bot.last, json.dumps({k: v for k, v in data.items()
                 if k not in ('rule', 'who', 'did', 't')}, sort_keys=True)))


class KeyIO:
    """what tester_keystones.KeyTest needs of a bot in game: requests with their answers, pauses, whether it is still there"""

    def __init__(self, bot, clock):
        self.bot, self.clock = bot, clock
        self.go_err = None
        self.formed = None

    def alive(self):
        return bool(self.bot.alive and not self.bot.died and not self.clock['stop'])

    async def go(self, place):
        """the temple ('town') or the hunt spot ('hunt') through the helper; True when it answered without an error. O803: in a walking run
        the bot goes there as a person does (the Town Portal; the hall's teleports and stairs), the helper's teleport is the counted fallback"""
        if not self.alive():
            return False
        held = getattr(self.bot, 'held', False)   # O992: a check that holds the bot (raid_mode) keeps it held at the hunt too
        self.bot.stay = TC.check_stay(place, held)
        walking = getattr(self.bot, 'walking', None)
        if walking is not None and walking() and place in ('town', 'hunt'):
            if place == 'town':
                ok = await self.bot.go_town(self.clock, 'a check asked for the temple')
            else:
                ok = await self.bot.go_hunt(self.clock, 'a check asked for the hunt', budget=TE.CHECK_COMMUTE)
            self.go_err = None if ok else 'the walk and the helper fallback failed'
            self.bot.stay = TC.check_stay(place, held)
            return ok
        r = await self.bot.helper_says(place, place)
        self.go_err = (r.get('err') if r else 'no helper answer') or None
        return bool(r and not r.get('err'))

    async def sleep(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.alive():
            await asyncio.sleep(min(0.5, max(0.0, end - time.monotonic())))

    def last_message(self, opname, action):
        """O686 phase 8b: the data of the newest message `action` of the window `opname` the bot received (None when none came): a request that sends several
        messages returns the first one, the others are read here"""
        op = self.bot.args.ops.get(opname)
        return getattr(self.bot, 'last_ext', {}).get((op, action)) if op is not None else None

    async def request(self, opname, action, data, expect, timeout):
        bot = self.bot
        op = bot.args.ops.get(opname)
        if op is None or not self.alive():
            return None
        # O660: a person clicks no faster than the windows answer: the server drops a request that follows another of the same window within
        # its rate limit (Chaos.limited / ChaosRateLimit: 250 to 300 ms for the Gambler, the hideout edits, the supports ...), unanswered
        sent = bot.__dict__.setdefault('req_at', {})
        late = sent.get(op, -999.0) + REQUEST_GAP - time.monotonic()
        if late > 0:
            await asyncio.sleep(late)
        sent[op] = time.monotonic()
        fut = asyncio.get_event_loop().create_future()
        waiter = (op, set(expect), fut)
        if expect:
            bot.waiters.append(waiter)
        try:
            payload = json.dumps({'action': action, 'data': data}, separators=(',', ':'))
            bot.conn.send(b'\x32' + bytes([op]) + LT.string(payload))
            await bot.conn.w.drain()
            if not expect:
                return None
            return await asyncio.wait_for(fut, timeout)
        except (asyncio.TimeoutError, ConnectionError, OSError):
            return None
        finally:
            if waiter in bot.waiters:
                bot.waiters.remove(waiter)


DAILY_BOOKS = {}   # O818: state folder path -> {bot name: its daily claim day and streak} (tester_daily.BOOK_FILE)
FIGHT_TALLIES = ('beat:emergency', 'cast:cure', 'target:switch', 'move:kite', 'move:lure_exit')


def nav_report_lines(n):
    """O1053: the report's lines of the bot map and the fight"""
    f = n.get('fight') or {}
    return ['Bot map (O1053): %s, %s regions, %s ways between floors' % (n.get('map'), n.get('regions'), n.get('ways')),
            '  plans %d, replans %d, no plan %d, ways taken %d, ways that did not move a bot %d, doors opened %d, NPC tiles %d' % tuple(
                int(n.get(k) or 0) for k in ('plans', 'replans', 'no_plan', 'portals', 'portal_fail', 'doors', 'anchors')),
            '  stuck: waypoint %d, route %d, trip %d' % tuple(int(n.get(k) or 0) for k in ('stuck_waypoint', 'stuck_route', 'stuck_travel')),
            'Fight (O1053): emergency beats %d, cures %d, target switches %d, kite steps %d, backed out of a pack %d' % tuple(
                int(f.get(k) or 0) for k in FIGHT_TALLIES)]


def NV_goal(args):
    """O1053: (x, y, z) of a `pos X Y Z` or `toward X Y Z` walk, else None"""
    m = re.match(r'^(?:pos|toward)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)', str(args or ''))
    return tuple(int(v) for v in m.groups()) if m else None


NAV = NV.NavHub()   # O1053: the run's map (read in a thread at the start; None until ready)
FIGHT = {'data': {}, 'book': {}, 'on': False}   # O1053: on: the run asks `!tester foes` (run_bots sets it); spell elements and shapes (client spelldata.lua), monster resistances (the monster files)
DEATH_REC_FRESH = 5.0   # seconds between the server's death record and the death itself, either way round
DEATH_LOG_KEEP = 40     # deaths a story bot's state keeps
FOES_EVERY, FOES_FRESH = 2.0, 4.0   # O1053: seconds between two `!tester foes` in a fight; an answer older than this is not read
REQUEST_GAP = 0.35   # O660: seconds between two requests of the same opcode (one window): above the 250 and 300 ms rate limits of the windows


STEP_BYTES = {(0, -1): 0x65, (1, 0): 0x66, (0, 1): 0x67, (-1, 0): 0x68,   # the walk packets: north, east, south, west
              (1, -1): 0x6A, (1, 1): 0x6B, (-1, 1): 0x6C, (-1, -1): 0x6D}   # O683: northeast, southeast, southwest, northwest (a dodge runs off a mark in a line)


class CheckIO(KeyIO):
    """what tester_checks.CheckRun needs of a bot in game (KeyIO's requests and pauses, plus the helper, speech and parties)"""

    async def helper(self, command, kind, wait=4.0):
        if not self.alive():
            return None
        return await self.bot.helper_says(command, kind, wait)

    def rested(self):
        """O992: True when a held bot that fled or died has rested as the free play's back rule asks (TC.back_due: BACK_HEALTH,
        BACK_MANA of a shield bot, or BACK_WAIT_MAX); True with no rest begun"""
        b = self.bot
        if not getattr(b, 'back_at', None):
            return True
        return TC.back_due(time.monotonic(), b.back_at, b.health, b.rest_since, b.shield_mana_pct())

    def rest_over(self):
        """O992: the check took the bot back to its fight: the rest of the flee is over"""
        self.bot.back_at, self.bot.rest_since = None, None

    async def open_bag(self, client_id):
        """the own backpack as container 0 (a position inside it is (0xFFFF, 0x40, slot)); nothing without the client id"""
        if self.alive() and client_id:
            for message in TC.open_bag_messages(int(client_id)):
                self.bot.conn.send(message)
            await self.bot.conn.w.drain()

    async def use_item(self, client_id):
        """uses an item the character carries by its client id, as a hotkey does (0x82 with the position 0xFFFF: a rift key, O592)"""
        if self.alive() and client_id:
            self.bot.conn.send(TC.use_packet((0xFFFF, 0, 0), int(client_id)))
            await self.bot.conn.w.drain()
            return True
        return False

    async def drop(self, row, report):
        """O840: a row of the `!tester bag` answer thrown on the bot's own tile (room in the capacity before a purchase)"""
        if not self.alive():
            return False
        return await self.bot.drop(row, report)

    async def use_with(self, from_slot, from_sprite, to_slot, to_sprite):
        """use the backpack item in from_slot on the one in to_slot (a gem on a piece of gear)"""
        if self.alive():
            self.bot.conn.send(TC.use_with_packet((0xFFFF, 0x40, from_slot), int(from_sprite), from_slot,
                                                  (0xFFFF, 0x40, to_slot), int(to_sprite), to_slot))
            await self.bot.conn.w.drain()

    async def wear(self, index, client_id, slot, container=0):
        """moves the backpack item in slot `index` to the equipment slot `slot` (a person drags a piece onto the paper doll, O653); `container` the
        id the backpack is open under (O983: helper v70 `bagCid`), 0 when it is container 0"""
        if self.alive():
            cid = max(0, min(15, int(container or 0)))
            self.bot.conn.send(TC.move_packet((0xFFFF, 0x40 + cid, int(index)), int(client_id), int(index), (0xFFFF, int(slot), 0), 1))
            await self.bot.conn.w.drain()

    async def say(self, text, kind=1):
        """kind 1 is a plain say; NPC_CHANNEL (12) is what a player says to the NPC it has greeted (O840)"""
        if self.alive():
            self.bot.say(text, kind)
            await self.bot.conn.w.drain()

    # ---- O655: what a person sees and answers in a talk: the server's text lines, a modal window, a purchase
    async def said_and_heard(self, text, wait=1.5, kind=1):
        """says `text` (a spell's words, a word to an NPC) and returns the server's text lines of the next `wait` seconds"""
        if not self.alive():
            return []
        n0 = self.bot.recent_n
        self.bot.say(text, kind)
        await self.bot.conn.w.drain()
        return await heard_since(self.bot, n0, wait)

    async def say_modal(self, text, ids, wait=5.0, kind=1):
        """says `text` to an NPC and waits for a modal window with one of `ids`: (the window dict of parse_modal or None, the server's text lines meanwhile)"""
        if not self.alive():
            return None, []
        self.bot.modals.clear()
        n0 = self.bot.recent_n
        self.bot.say(text, kind)
        await self.bot.conn.w.drain()
        found, end = None, time.monotonic() + wait
        while found is None and time.monotonic() < end and self.alive():
            for w in reversed(self.bot.modals):
                if w['id'] in ids:
                    found = w
                    break
            if found is None:
                await asyncio.sleep(0.2)
        new = min(self.bot.recent_n - n0, len(self.bot.recent))
        return found, (list(self.bot.recent[-new:]) if new > 0 else [])

    async def modal_answer(self, window_id, button, choice, wait=1.5, ids=()):
        """presses a button of a modal window (with the choice picked: 0 for none); waits `wait` seconds and returns (the next window with one of `ids`
        or None, the server's text lines meanwhile)"""
        if not self.alive():
            return None, []
        self.bot.modals.clear()
        n0 = self.bot.recent_n
        self.bot.conn.send(TC.modal_answer_packet(window_id, button, choice))
        await self.bot.conn.w.drain()
        found, end = None, time.monotonic() + wait
        while time.monotonic() < end and self.alive():
            for w in reversed(self.bot.modals):
                if w['id'] in ids:
                    found = w
                    break
            if found is not None:
                break
            await asyncio.sleep(0.2)
        new = min(self.bot.recent_n - n0, len(self.bot.recent))
        return found, (list(self.bot.recent[-new:]) if new > 0 else [])

    def note(self, text):
        """O689: a line of the activity log (kind RETRY) from a check: what the video run tries again and why"""
        self.bot.results.log(self.bot, 'RETRY', text)

    def class_spells(self):
        """the spells of this bot's class as parsed from the spell file (words, name, group, level, needlearn, params, needtarget): what the class lists"""
        return list(getattr(self.bot, 'all_spells', None) or [])

    def wide_spell_ids(self):
        """F2: True when this bot's login asked 16-bit spell ids (capability bit 6, server chaosWideSpellIds on): every new spell cast brings a 0xA4"""
        return bool(getattr(getattr(self.bot, 'args', None), 'wide_spell_ids', False))

    def held_new_spells(self):
        """O998: the new spell ids (O982) the install kept out of spells.xml while chaosWideSpellIds was false (TX.held_new_spells)"""
        return list(getattr(getattr(self.bot, 'args', None), 'held_new_spells', None) or [])

    async def shop_window(self, npc, wait=5.0):
        """says hi and trade to the NPC and waits for its trade window: the items [{id (client id), name, buy, sell}] or None"""
        bot = self.bot
        bot.shop_npc, bot.shop = npc, None
        await self.say('hi')
        await asyncio.sleep(1.5)
        if self.alive():   # O656: the words to a greeted NPC go in the NPC channel (a plain "trade" after "hi" is ignored by the NPC library)
            self.bot.say('trade', NPC_CHANNEL)
            await self.bot.conn.w.drain()
        end = time.monotonic() + wait
        while bot.shop is None and time.monotonic() < end and self.alive():
            await asyncio.sleep(0.2)
        return bot.shop

    def shop_close(self):
        self.bot.shop_npc = None

    # ---- O658: what the retreat of the play loops reads and does (tester_checks.py retreat_check)
    @property
    def health(self):
        """the bot's own health in percent (its creature's health updates), None while none was seen"""
        return self.bot.health if self.bot.health_at is not None else None

    async def heal_now(self):
        """a person under a third of his health drinks or casts a heal: the bot's own heal spell when it is ready, else the stock health potion
        (the packet of the heal rule, keep_alive), whatever the health threshold of the rule; 'spell', 'potion' or None when both are on cooldown"""
        bot, now = self.bot, time.monotonic()
        if not (self.alive() and bot.cid):
            return None
        if bot.heal and bot.ready.get('heal', 0) <= now and bot.ready.get(bot.heal['group'], 0) <= now:
            bot.say(bot.heal['words'])
            bot.ready['heal'] = now + max(1.0, bot.heal['cooldown'] / 1000.0)
            bot.ready[bot.heal['group']] = now + bot.heal['groupcooldown'] / 1000.0 + 0.1
            bot.results.behaviour('heal_spell', 'tried')
            TesterBot.pend(bot, 'heal_spell', now)
            await bot.conn.w.drain()
            return 'spell'
        pot = (bot.helper.get('info') or {}).get('potions', {}).get('health')
        if pot and bot.ready.get('potion', 0) <= now:
            bot.conn.send(b'\x84' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HB', pot, 0) + struct.pack('<I', bot.cid))
            bot.ready['potion'] = now + 1.1
            bot.results.behaviour('potion', 'tried')
            TesterBot.pend(bot, 'potion', now)
            bot.last_potion = 'health'
            await bot.conn.w.drain()
            return 'potion'
        return None

    async def buy(self, item_id, amount=1):
        """buys from the NPC whose trade window is open (a person presses Buy)"""
        if self.alive():
            n0 = self.bot.recent_n
            await TC.paced_buy(self.bot, item_id, 0, amount, asyncio.sleep)   # O656: the server's lines of the purchase ("You do not have enough money", "Thanks for buying") come back to the check
            new = min(self.bot.recent_n - n0, len(self.bot.recent))
            return list(self.bot.recent[-new:]) if new > 0 else []
        return []

    async def use_at(self, pos, client_id, stackpos=0, wait=1.5):
        """uses an item that lies on the map (a node, a lever, a ladder: 0x82 with a map position, {x, y, z} or (x, y, z); O840: one method,
        the tuple form of the rift ladder too); returns the server's text lines of the next `wait` seconds"""
        if not self.alive() or not client_id:
            return []
        if isinstance(pos, dict):
            pos = (pos.get('x'), pos.get('y'), pos.get('z'))
        if not (isinstance(pos, (tuple, list)) and len(pos) == 3) or any(v is None for v in pos):
            return []
        n0 = self.bot.recent_n
        self.bot.conn.send(TC.use_packet((int(pos[0]), int(pos[1]), int(pos[2])), int(client_id), int(stackpos or 0)))
        await self.bot.conn.w.drain()
        await asyncio.sleep(wait)
        new = min(self.bot.recent_n - n0, len(self.bot.recent))
        return list(self.bot.recent[-new:]) if new > 0 else []

    async def collect(self, opname, action, datas, wait=3.0):
        """sends each of `datas` as `action` of the window and returns every message the window sent back in `wait` seconds (a window that answers
        one request with several: the stash)"""
        bot = self.bot
        op = bot.args.ops.get(opname)
        if op is None or not self.alive():
            return []

        class Keep:
            def __init__(self):
                self.items = []

            def done(self):
                return False

            def set_result(self, msg):
                self.items.append(msg)

        keep = Keep()
        waiter = (op, {'*'}, keep)
        bot.waiters.append(waiter)
        try:
            for data in datas:
                bot.conn.send(b'\x32' + bytes([op]) + LT.string(json.dumps({'action': action, 'data': data}, separators=(',', ':'))))
                await bot.conn.w.drain()
                await asyncio.sleep(0.7)
            await asyncio.sleep(wait)
        finally:
            if waiter in bot.waiters:
                bot.waiters.remove(waiter)
        return keep.items

    # ---- O657: a tool used on a thing of the map and the mount button, as the client sends them
    async def use_item_with(self, client_id, pos, target_client_id, target_stackpos=0, wait=1.5):
        """uses a tool the character carries (by its client id, the hotkey place 0xFFFF 0 0: the server finds it in the backpack) on a thing that lies on
        the map (a corpse, a water tile; 0x83): the server's text lines of the next `wait` seconds"""
        if not self.alive() or not client_id or not isinstance(pos, dict):
            return []
        n0 = self.bot.recent_n
        self.bot.conn.send(TC.use_with_packet((0xFFFF, 0, 0), int(client_id), 0, (int(pos['x']), int(pos['y']), int(pos['z'])),
                                              int(target_client_id or 0), int(target_stackpos or 0)))
        await self.bot.conn.w.drain()
        await asyncio.sleep(wait)
        new = min(self.bot.recent_n - n0, len(self.bot.recent))
        return list(self.bot.recent[-new:]) if new > 0 else []

    def release_partner(self, name, other):
        """O671: the two names a partner() call took are free again (a check that ends with no party leave)"""
        release_party(name, other)

    def io_of(self, name):
        """O681: the io of ANOTHER bot in game (the gear-up of a party member runs on its own bot), None when it is not in game"""
        b = next((b for b in ONLINE.values() if b.name == name and b.alive and not b.died), None)
        return CheckIO(b, self.clock) if b is not None else None

    def class_of(self, name):
        """O681: the class of a bot in game (a party of mixed classes), '' when it is not in game"""
        b = next((b for b in ONLINE.values() if b.name == name), None)
        return str(getattr(b, 'cls', '') or '') if b is not None else ''

    def level_of(self, name):
        b = next((b for b in ONLINE.values() if b.name == name), None)
        return int(getattr(b, 'level', 0) or 0) if b is not None else 0

    def heal_earlier(self, names, on, spell_at=75, potion_at=55, first_at=0):
        """O681: a person heals earlier against a boss whose hit is a third of his health: the bots' heal spell and potion thresholds
        (60 / 40 percent) are raised while a pinnacle fight is played, and put back after. O684: under `first_at` percent the bot casts no attack
        while its heal spell or its potion is ready (a person at 40% stops hitting and heals)"""
        for b in [b for b in ONLINE.values() if b.name in names]:
            b.heal_at = (spell_at, potion_at) if on else TC.HEAL_AT
            b.heal_first = first_at if on else 0

    def health_of(self, name):
        """O684: the health in percent of a bot in game as its own creature updates show it (the party's healer picks the lowest), None when unknown"""
        b = self._bot(name)
        return b.health if b is not None and b.health_at is not None else None

    async def heal_spell_of(self, name):
        """O684: the bot's heal spell cast now when it is ready (the Mystic's Purifying Wellspring heals the party within 3 tiles), never the potion.
        -> True when it was cast"""
        b, now = self._bot(name), time.monotonic()
        if b is None or not b.heal or b.ready.get('heal', 0) > now or b.ready.get(b.heal['group'], 0) > now:
            return False
        b.say(b.heal['words'])
        getattr(b, 'tally_count', lambda kind: None)('cast:heal')   # O695
        b.ready['heal'] = now + max(1.0, b.heal['cooldown'] / 1000.0)
        b.ready[b.heal['group']] = now + b.heal['groupcooldown'] / 1000.0 + 0.1
        b.results.behaviour('heal_spell', 'tried')
        TesterBot.pend(b, 'heal_spell', now)
        await b.conn.w.drain()
        return True

    def fight_tally(self, reset=False):
        """O695: a copy of this bot's tally (casts, refusals, potions, beats) and the lowest mana percent since the last reset; `reset` starts both again. A boss
        fight reads one snapshot at its start and one at its end"""
        b = self.bot
        out = dict(getattr(b, 'tally', None) or {})
        out['mana_low'] = getattr(b, 'mana_low', None)
        if reset:
            b.tally, b.mana_low = {}, None
        return out

    def casting(self):
        """O695: True while a cast-time spell of this bot is on the cast bar (a step now would cancel it)"""
        return bool(self.bot.casting(time.monotonic()))

    def rotation_names(self):
        """O686 phase 8: the lowercase names of the attack spells of the bot's rotation (the spell the Forms and awakening checks pick when it has Forms)"""
        return [str(s.get('name') or '').lower() for s in (getattr(self.bot, 'rotation', None) or []) if s.get('group') == 'attack']

    def rotation_words(self, n=3):
        """O685: the words of the first `n` attack spells of the bot's rotation (the spells a support rune goes into)"""
        return [s['words'] for s in (getattr(self.bot, 'rotation', None) or []) if s.get('group') == 'attack'][:n]

    def pause_rotation(self, name, on):
        """O686 phase 8: the bot's rotation casts no attack spell while `on` (the heal and the potions go on); a check that casts two spells a second apart needs the
        attack group for itself"""
        b = self._bot(name)
        if b is not None:
            b.rotation_paused = bool(on)

    def ready_in(self, name, words):
        """O686 phase 8: seconds until the bot may cast the spell of `words` (its own cooldown or its group's, the bot's own clock); 0 when ready, None when the
        bot has no such spell"""
        b, now = self._bot(name), time.monotonic()
        spell = next((s for s in (getattr(b, 'all_spells', None) or []) if s.get('words') == words and not s.get('needlearn')), None) if b is not None else None
        if b is None or spell is None:
            return None
        return max(0.0, b.ready.get(words, 0) - now, b.ready.get(spell['group'], 0) - now)

    async def cast_words_of(self, name, words, gap=2.0):
        """O685: the bot casts the spell of `words` of its own class now when it is ready (a healer's Mirror Mend, Lucid Reverie, Kindled Breath: no
        target word, the spell picks the most hurt party member). The cooldown is the spell's own, the group cooldown the spell's group. -> True when it was cast"""
        b, now = self._bot(name), time.monotonic()
        spell = next((s for s in (getattr(b, 'all_spells', None) or []) if s.get('words') == words and not s.get('needlearn')), None) if b is not None else None
        if b is None or spell is None or b.ready.get(words, 0) > now or b.ready.get(spell['group'], 0) > now:
            return False
        b.say(words)
        getattr(b, 'tally_count', lambda kind: None)('cast:support')   # O695
        b.ready[words] = now + max(gap, spell['cooldown'] / 1000.0)
        b.ready[spell['group']] = now + spell['groupcooldown'] / 1000.0 + 0.1
        b.results.behaviour('support_cast', 'tried')
        await b.conn.w.drain()
        return True

    def set_potions(self, health, mana):
        """O681: the potions the heal rule drinks (client ids; `!tester info` answers the same once the bot carries the flasks)"""
        info = self.bot.helper.setdefault('info', {})
        pots = info.setdefault('potions', {})
        if health:
            pots['health'] = health
        if mana:
            pots['mana'] = mana

    def hold_party(self, names):
        """O681: the bots of a long party fight stay named busy (PARTY_HOLD_S is 120 s, a pinnacle fight lasts up to 20 minutes): no random party step
        of theirs, no other check takes them as a partner"""
        PARTY_BUSY.update([n for n in names if n])

    async def party_group(self, others):
        """O681: one party of this bot (the leader) and all of `others`: everybody leaves the old party, the leader invites each (0xA3), each joins
        (0xA4). False when a bot is gone"""
        bots = [next((b for b in ONLINE.values() if b.name == n and b.alive and not b.died), None) for n in others]
        bot = self.bot
        if not self.alive() or not bot.cid or any(b is None or not b.cid for b in bots):
            return False
        for b in [bot] + bots:
            await b.helper_says('party leave', 'party')
        for b in bots:
            bot.conn.send(b'\xA3' + struct.pack('<I', b.cid))      # invite
            await bot.conn.w.drain()
            await asyncio.sleep(0.8)
            b.conn.send(b'\xA4' + struct.pack('<I', bot.cid))       # join the leader
            await b.conn.w.drain()
            await asyncio.sleep(0.4)
        return True

    async def party_group_leave(self, others):
        """O681: the party of party_group ends: every bot leaves (the helper takes a bot out that is in a fight, as party('leave') does)"""
        names = [self.bot.name] + list(others)
        asyncio.get_running_loop().call_later(PARTY_RELEASE_S, release_party, *names)
        for b in [b for b in ONLINE.values() if b.name in names and b.alive and not b.died]:
            b.conn.send(b'\xA7')
            await b.conn.w.drain()
        await asyncio.sleep(0.5)
        for b in [b for b in ONLINE.values() if b.name in names and b.alive and not b.died]:
            await b.helper_says('party leave', 'party')

    async def helper_of(self, name, command, kind, wait=4.0):
        """O671: the helper's answer for ANOTHER bot in game (the stranger of the loot test is a bot of its own): None when it is not in game"""
        b = self._bot(name)
        if b is None:
            return None
        return await b.helper_says(command, kind, wait)

    async def open_bag_of(self, name, client_id):
        """O671: the backpack of another bot opened as container 0 (the target of its drag)"""
        b = self._bot(name)
        if b is not None and client_id:
            for message in TC.open_bag_messages(int(client_id)):
                b.conn.send(message)
            await b.conn.w.drain()

    async def drag_of(self, name, src, client_id, stackpos, dst=(0xFFFF, 0x40, 0), count=1, wait=1.5, until_text=None):
        """O671: the move item packet of the bot `name` (this one or another in game): a thing on the map tile `src` (x, y, z) with its client id and place
        in the tile's stack onto `dst` (the first slot of its open backpack when none is given). -> the server's text lines of the next `wait` seconds
        (a refusal arrives as one; a bot that is not next to the item first walks there, so `until_text` ends the wait at the first line with that text),
        None when the bot is not in game"""
        b = self._bot(name)
        if b is None:
            return None
        n0 = b.recent_n

        def lines():
            new = min(b.recent_n - n0, len(b.recent))
            return list(b.recent[-new:]) if new > 0 else []

        b.conn.send(TC.move_packet((int(src[0]), int(src[1]), int(src[2])), int(client_id), int(stackpos), tuple(int(v) for v in dst), int(count)))
        await b.conn.w.drain()
        end = time.monotonic() + wait
        while time.monotonic() < end and b.alive:
            await asyncio.sleep(0.25)
            if until_text and any(until_text in str(l) for l in lines()):
                break
        return lines()

    def tap_of(self, name, box=None):
        """O678: starts (box given) or stops (box None) reading the map's effects and items for the bot `name` (this one or another in game); stopping
        returns the events [(seconds, kind, a, b)] of the tap, None when the bot is not in game or no tap ran"""
        b = self._bot(name)
        if b is None:
            return None
        if box is not None:
            b.tap = TC.WorldTap(box)
            return []
        tap, b.tap = b.tap, None
        return list(tap.events) if tap is not None else None

    def msgs_of(self, name, op_name, action, since):
        """O678: the extended messages of window `op_name` with `action` that the bot `name` read after the monotonic time `since`: [(seconds, data)]"""
        b = self._bot(name)
        if b is None:
            return []
        return [(t, d) for t, n, a, d in b.msgs if n == op_name and a == action and t >= since]

    async def toggle_mount(self, on, wait=2.5):
        """the mount button (0xD4, u8 1 = mount, 0 = dismount): the server's text lines of the next `wait` seconds"""
        if not self.alive():
            return []
        n0 = self.bot.recent_n
        self.bot.conn.send(b'\xD4' + (b'\x01' if on else b'\x00'))
        await self.bot.conn.w.drain()
        await asyncio.sleep(wait)
        new = min(self.bot.recent_n - n0, len(self.bot.recent))
        return list(self.bot.recent[-new:]) if new > 0 else []

    async def partner(self, min_level=0, max_level=None):
        # O997: `max_level` too (the arena pairs only levels its level rule lets meet: a bot of 1000 took one of 500 and waited 40 s for nothing)
        # a bot that is in no other party check: the checks of all bots start together, and when every bot picked the
        # same partner (the lowest id) only one party formed and the others read 0 members (local run 2026-10-31)
        # Every bot also starts its party checks at about the same time: wait up to PARTNER_WAIT_S for a free one
        # (live run 2026-11-01: 13 of 14 party_xp checks found none free and skipped)
        end = time.monotonic() + PARTNER_WAIT_S
        while True:
            if self.bot.name not in PARTY_BUSY:
                # F3: a bot in its own new spells probe last: it teleports to its lanes and an aura of this bot's probe misses it
                for cid, other in sorted(ONLINE.items(), key=lambda kv: (kv[1].name in NEW_SPELL_PROBING, kv[0])):
                    if cid != self.bot.cid and other is not self.bot and other.alive and not other.died \
                            and other.name not in PARTY_BUSY and (getattr(other, 'level', 0) or 0) >= min_level \
                            and (max_level is None or (getattr(other, 'level', 0) or 0) <= max_level) \
                            and guided_free(other.name, self.bot.name):   # O820: in a guided run only the partner its pair row holds
                        PARTY_BUSY.update((self.bot.name, other.name))
                        return other.name
            if time.monotonic() >= end or not self.alive():
                return None
            await asyncio.sleep(min(2.0, max(0.05, end - time.monotonic())))

    async def partners(self, n, min_level=0):
        """O681: up to `n` other bots in no party check, taken at once (partner() called again would wait: the first call named this bot busy). Waits up to
        PARTNER_WAIT_S for all n; takes what is free then. Different classes first (a party of mixed classes). -> [names] (empty when none)"""
        end = time.monotonic() + PARTNER_WAIT_S
        while True:
            if self.bot.name not in PARTY_BUSY:
                free = [o for cid, o in sorted(ONLINE.items()) if cid != self.bot.cid and o is not self.bot and o.alive and not o.died
                        and o.name not in PARTY_BUSY and (getattr(o, 'level', 0) or 0) >= min_level and guided_free(o.name, self.bot.name)]
                if len(free) >= n or (free and time.monotonic() >= end):
                    seen, picked, rest = {str(getattr(self.bot, 'cls', ''))}, [], []
                    for o in free:
                        c = str(getattr(o, 'cls', ''))
                        if c not in seen and len(picked) < n:
                            seen.add(c)
                            picked.append(o)
                        else:
                            rest.append(o)
                    picked += rest[:max(0, n - len(picked))]
                    names = [o.name for o in picked]
                    PARTY_BUSY.update([self.bot.name] + names)
                    return names
            if time.monotonic() >= end or not self.alive():
                return []
            await asyncio.sleep(min(2.0, max(0.05, end - time.monotonic())))

    async def party(self, action, other_name):
        other = next((b for b in ONLINE.values() if b.name == other_name), None)
        bot = self.bot
        if other is None or not self.alive() or not other.alive or not bot.cid or not other.cid:
            if action in ('form', 'leave'):
                PARTY_BUSY.discard(bot.name)
                PARTY_BUSY.discard(other_name)
            return False
        if action == 'form':
            self.formed = (other_name, other.cid, bot.cid)
            # out of any party the random party behaviour made before this check
            await bot.helper_says('party leave', 'party')
            await other.helper_says('party leave', 'party')
            bot.conn.send(b'\xA3' + struct.pack('<I', other.cid))      # invite
            await bot.conn.w.drain()
            await asyncio.sleep(1.0)
            other.conn.send(b'\xA4' + struct.pack('<I', bot.cid))       # join the leader
            await other.conn.w.drain()
        elif action == 'join':
            # the leader's invite came from the Party Finder (the server made it): the other bot only joins (0xA4)
            other.conn.send(b'\xA4' + struct.pack('<I', bot.cid))
            await other.conn.w.drain()
        elif action in ('share', 'unshare'):
            bot.conn.send(b'\xA8' + (b'\x01' if action == 'share' else b'\x00'))   # the leader's shared experience switch
            await bot.conn.w.drain()
        else:
            # both stay busy a while: the check reads the party again after the leave, and a random party step of a
            # freed bot could join another party first (local run 2026-10-31)
            asyncio.get_running_loop().call_later(PARTY_RELEASE_S, release_party, bot.name, other_name)
            other.conn.send(b'\xA7')                                    # leave
            bot.conn.send(b'\xA7')
            await other.conn.w.drain()
            await bot.conn.w.drain()
            # the engine refuses the leave packet in a fight (Game::playerLeaveParty), and hunting bots are in one:
            # the helper takes both out (Party:removeMember), else the partner stays in the party for the next check
            await asyncio.sleep(0.5)
            await other.helper_says('party leave', 'party')
            await bot.helper_says('party leave', 'party')
        return True

    def partner_kept(self, other_name):
        """False when this bot or the partner died, left the game or logged in again (a new creature id) since the
        party was formed: a party of 0 or 1 is then no bug (live run 2026-11-01 at level 1600: bots died every few s)"""
        formed = getattr(self, 'formed', None)
        other = next((b for b in ONLINE.values() if b.name == other_name), None)
        if not formed or formed[0] != other_name or other is None or not self.alive():
            return False
        return other.alive and not other.died and other.cid == formed[1] and self.bot.cid == formed[2]

    def autosetup(self):
        return getattr(self.bot.args, 'checks_rotation', None)

    # closed test mode (O582): the same calls for another bot, the plan of the tester guilds, the bazaar rows
    def _bot(self, name):
        return next((b for b in ONLINE.values() if b.name == name and b.alive and not b.died), None)

    def _any_bot(self, name):
        """O979: the bot of `name` also while it is dead: what a check leaves on a bot (its flee command) must be taken back after a death too"""
        return next((b for b in ONLINE.values() if b.name == name), None)

    def online(self, name):
        return name if name and self._bot(name) is not None else None

    def closed_plan(self):
        return (getattr(self.bot.args, 'closed_plan', None) or {}).get('of', {}).get(self.bot.name)

    async def helper_of(self, other, command, kind, wait=4.0):
        b = self._bot(other)
        return await b.helper_says(command, kind, wait) if b is not None and self.alive() else None

    async def go_of(self, other, place):
        b = self._bot(other)
        if b is None or not self.alive():
            return False
        b.stay = TC.check_stay(place, getattr(b, 'held', False))   # O992
        r = await b.helper_says(place, place)
        return bool(r and not r.get('err'))

    async def request_of(self, other, opname, action, data, expect, timeout):
        b = self._bot(other)
        return await KeyIO(b, self.clock).request(opname, action, data, expect, timeout) if b is not None else None

    # the raid in closed test mode (O588): the walk steps of a person, the loot, and no flight to the temple inside
    STEP_BYTES = STEP_BYTES

    async def step_of(self, other, dx, dy):
        b = self._bot(other)
        if b is None or not b.alive or b.died or (dx, dy) not in self.STEP_BYTES:
            return False
        b.walk_until = time.monotonic() + 3.0  # a "not possible" in this time is a blocked step, not a bug
        b.conn.send(bytes([self.STEP_BYTES[(dx, dy)]]))
        await b.conn.w.drain()
        return True

    async def step(self, dx, dy):
        return await self.step_of(self.bot.name, dx, dy)

    async def chase_of(self, other, on):
        """O683: the fight mode's chase switch of a bot (a person who steps off a mark does not want the game to walk him back to the monster)"""
        b = self._bot(other)
        if b is None or not b.alive or b.died:
            return False
        b.conn.send(b'\xA0\x01' + (b'\x01' if on else b'\x00') + b'\x01\x00')
        await b.conn.w.drain()
        return True

    async def chase(self, on):
        return await self.chase_of(self.bot.name, on)

    async def loot(self):
        if self.alive():
            await self.bot.do_loot(self.clock)

    def raid_mode(self, names, on, keep_flee=False):
        """inside a run of closed mode: no walk back to the hunt; `keep_flee`: the bot may still flee to the temple at low health
        (a dungeon does not catch a lethal hit as the raid does, so there the bot flees like a person, and leaves the run)"""
        for name in names or []:
            b = self._bot(name)
            if b is not None:
                state = (bool(on) and not keep_flee, bool(on), bool(on))
                if getattr(b, 'hold_by', None):   # F3: another check holds it: this is the hold it gets back when that check lets go
                    b.hold_prior = state
                    continue
                b.in_raid, b.stay, b.held = state   # held: O992, io.go('hunt') inside the run keeps the hold (TC.check_stay)

    def hold_take(self, name, by):
        """F3: the bot `name` held where it stands (no walk, no hunt; it may still flee at low health, the probe follows it) for the check of the bot `by`; the hold it had is kept and given
        back by the last hold_release, and a raid_mode of its own check meanwhile only changes that kept hold. False when it is not in game"""
        b = self._bot(name)
        if b is None:
            return False
        holders = b.__dict__.setdefault('hold_by', set())
        if not holders:
            b.hold_prior = (getattr(b, 'in_raid', False), getattr(b, 'stay', False), getattr(b, 'held', False))
        holders.add(by)
        b.stay = b.held = True
        return True

    def hold_release(self, name, by):
        """F3: the hold of hold_take by `by` ends; the last one puts back the bot's own hold (as its own check set it meanwhile)"""
        b = self._any_bot(name)
        holders = getattr(b, 'hold_by', None) if b is not None else None
        if not holders or by not in holders:
            return
        holders.discard(by)
        if not holders:
            b.in_raid, b.stay, b.held = getattr(b, 'hold_prior', None) or (False, False, False)
            b.hold_prior = None

    def probing(self, on):
        """F3: this bot runs the new spells probe (it teleports to its lanes): partner() takes another bot first"""
        (NEW_SPELL_PROBING.add if on else NEW_SPELL_PROBING.discard)(self.bot.name)

    def flee_to(self, names, command=None):
        """O977: the helper command a flee says (None: `town`, the temple). A Wandering Path ends for a member out of its area for
        leaveSeconds, so its check retreats the bot to the path's camp (`paths camp`) while the path runs (live run 2026-12-11, fifth)"""
        for name in names or []:
            b = self._any_bot(name)   # O979: a dead bot too (live run 6: `_bot` skipped it, `paths camp` stayed after the check)
            if b is not None:
                b.flee_cmd = command

    def flees(self, name):
        """O977: [(monotonic time, health percent, command)] of the bot's flees"""
        b = self._any_bot(name)   # O979: the flees of a bot that died in the check count too
        return list(getattr(b, 'flee_log', None) or []) if b is not None else []

    def sql(self, statements):
        try:
            sql(statements)
            return True
        except (SystemExit, OSError, subprocess.SubprocessError):
            return False

    def spells(self):
        return getattr(self.bot.args, 'checks_spells', None) or {}

    def equip_rules(self):
        """O663: the parsed data/lib/chaos_equip_rules.lua of the server (tester_checks.parse_equip_rules), or None"""
        return getattr(self.bot.args, 'checks_equip', None)

    def timers(self):
        return getattr(self.bot.args, 'checks_timers', None)

    def weapon_stats(self):
        """O665: {item id: attack / wand damage} of the server's items.xml and weapons.xml (tester_weapons.load_weapon_stats), or None"""
        return getattr(self.bot.args, 'checks_weapons', None)


def load_check_spells(server_dir, vocs):
    """{spell id: {name, level, vocations: [vocation ids]}} of the Chaos spells (spells_chaos.xml) and the stock ones
    (stock_spells.csv): what Auto setup's presets are held against"""
    out = {}
    data = os.path.join(server_dir, 'data', 'spells')
    chaos = os.path.join(data, 'chaos', 'spells_chaos.xml')
    if os.path.exists(chaos):
        text = re.sub(r'<!--.*?-->', '', LT.read_text(chaos), flags=re.S)
        for m in re.finditer(r'<instant\b([^>]*?)(/>|>(.*?)</instant>)', text, flags=re.S):
            a = LT._attrs(m.group(1))
            if 'spellid' in a:
                names = re.findall(r'<vocation\s+name="([^"]+)"', m.group(3) or '')
                out[int(a['spellid'])] = {'name': a.get('name', ''), 'level': int(a.get('level', 0) or 0),
                                          'vocations': [vocs[n]['id'] for n in names if n in vocs]}
    stock = os.path.join(data, 'stock_spells.csv')
    if not os.path.exists(stock):
        # no install step copies the table: the repo's copy (server/data/spells, made from the installed spells.xml).
        # Without it every stock spell of a preset read "not on the server" (local run 2026-10-31)
        stock = os.path.join(HERE, '..', 'data', 'spells', 'stock_spells.csv')
    if os.path.exists(stock):
        for line in LT.read_text(stock).splitlines()[1:]:
            c = line.split(',')
            if len(c) > 11 and c[0].isdigit() and int(c[0]) not in out:
                names = [n for n in c[11].split(';') if n]
                out[int(c[0])] = {'name': c[1], 'level': int(c[4] or 0), 'vocations': [vocs[n]['id'] for n in names if n in vocs]}
    return out


class JourneyIO(CheckIO):
    """what tester_journey.Journey needs of a bot in game (O654): the clock, the depot locker, the trade window of a shop NPC and the bag
    keeping; the walk steps, the speech, the helper and the loot are CheckIO's"""

    def run_ended(self):
        return self.clock['stop'] or time.monotonic() >= self.clock['until']

    def alive(self):
        return bool(self.bot.alive and not self.bot.died and not self.run_ended())

    def now(self):
        return time.monotonic()

    async def open_locker(self, lk):
        """the depot locker next to the temple, opened as `do_depot` does (use the item on its tile), closed after a moment"""
        if not self.alive() or not all(isinstance(lk.get(k), int) for k in ('x', 'y', 'z', 'cid')):
            return False
        bot = self.bot
        bot.conn.send(b'\x82' + struct.pack('<HHB', lk['x'], lk['y'], lk['z']) + struct.pack('<HBB', lk['cid'], int(lk.get('sp') or 1), 0))
        await bot.conn.w.drain()
        await self.sleep(3)
        bot.conn.send(b'\x87\x00')
        bot.results.keep('journey_depot')
        return True

    async def shop_here(self, name, order=None, names=None):
        """the trade window of the NPC the bot stands at: hi, trade, sell what the window lists as bought (the Loot Buyer), buy potions
        (the Apothecary; `names`: the health and mana potion rows by name, else the stock ones), bye.
        -> {'sold': kinds sold, 'bought': potions requested, 'window': the window opened}"""
        bot = self.bot
        if not self.alive():
            return None
        bot.shop_npc, bot.shop, bot.npc_spoke, bot.nothing_to_sell = name, None, False, False
        bot.say('hi')
        await self.sleep(1.5)
        bot.say('trade', NPC_CHANNEL)
        await self.sleep(1.5)
        sold = bought = 0
        window = bot.shop is not None
        if bot.shop:
            # The Loot Buyer offers 9/10 gold for the very potions we need.
            # Match the trade names since client item ids can differ from server ids.
            loot = [i for i in bot.shop if i['sell'] > 0 and 'potion' not in str(i.get('name') or '').lower()]
            for item in loot[:TC.SELL_ITEMS]:
                bot.conn.send(TC.sale_packet(item['id'], item['sub'], TC.SELL_AMOUNT))
                await bot.conn.w.drain()
                sold += 1
                await self.sleep(0.7)
            # The two cheapest potions are both health potions. Use the regular
            # health and mana rows, whose client ids may differ from server ids.
            hp, mp = TX.potion_rows(bot.shop) if names is None else TWW.potion_rows_named(bot.shop, names)
            amounts = order if order is not None else (TJ.POTION_BUY, TJ.POTION_BUY)
            for item, amount in zip((hp, mp), amounts):
                if not item or not amount:
                    continue
                # Each trade packet buys at most one stack.
                while amount > 0 and self.alive():
                    batch = min(amount, 100)
                    if not await TC.paced_buy(bot, item['id'], item['sub'], batch, self.sleep):
                        break
                    bought += batch  # requested quantity, not confirmation
                    amount -= batch
            bot.conn.send(b'\x7c')
        elif not bot.nothing_to_sell:
            bot.results.count('failures', 'journey: no trade window from %s (%s)' % (name, trade_miss(bot)), bot)
        bot.say('bye', NPC_CHANNEL)
        bot.shop_npc = None
        bot.results.keep('journey_shops')
        return {'sold': sold, 'bought': bought, 'window': window}

    async def keep(self):
        """the bag the way a person keeps it on the road (`!tester bag`: the helper tops the potions up and reports): wear a better piece, drop
        junk; the sale is the trip's. -> {'sell': the bag is full enough to make a trip worth it}"""
        bot = self.bot
        r = await bot.keep_report()
        if r is None:
            return None
        plan = TC.keep_plan(r, bot.equip_refused, bot.room_fails)
        bot.room_fails = 0
        await bot.open_bag(r)
        if plan['equip']:
            await bot.equip(plan['equip'], r)
            r = await bot.keep_report() or r
        for row in TC.drop_rows(r):
            await bot.drop(row, r)
        return {'sell': bool(plan['sell'] or TC.bag_fill(r) >= TC.BAG_JAM)}


class ExploreIO(JourneyIO):
    """what tester_explore.explore_once needs of a bot in game (O803): steps at a person's pace with a stop now and then, a look round, a
    greeting, the plan for the staff map; the helper, the clock and the single steps are JourneyIO's"""

    def under_attack(self):
        # The combat state lasts six seconds after a hit. A stale combat
        # indicator alone should not stop a walker on a clear road.
        if getattr(self.bot.args, 'only', None) == 'story':
            return (TC.in_fight(self.now(), self.bot.hit_at, self.bot.health_hist, TC.STORY_HIT_WINDOW)
                    or self.foes_on() >= TC.STORY_FEW)
        return self.bot.in_fight(self.now())

    kite_at, kite_n = -1e9, 0   # the last step off a monster at its side and how many in a row (keep_distance)
    fight_from = None   # the tile the bot began to step back from; its next own step to a target forgets it (walk)

    def story(self):
        """the campaign's story walk: the kit, retreat, distance and supply rules of its own"""
        args = getattr(self.bot, 'args', None)
        return getattr(args, 'only', None) == 'story' and bool(getattr(args, 'foot_campaign', False))

    async def open_bag(self, client_id):
        """gear_wear asks only when the bag is open nowhere (bagCid -1), so the use alone opens it. (The shared open_bag once joined the closes
        and the use in one message, of which the engine reads one opcode: matrix 51116573334, 330 Gambler trips, 0 pieces dragged)"""
        if not self.story():
            return await super().open_bag(client_id)
        if self.alive() and client_id:
            self.bot.conn.send(TC.use_packet((0xFFFF, 3, 0), int(client_id)))
            await self.bot.conn.w.drain()

    def foes_now(self):
        """the monsters of the last `!tester foes` answer while it is fresh (keep_alive asks in every fight), else None"""
        helper = getattr(self.bot, 'helper', None)
        got = helper.get('foes') if isinstance(helper, dict) else None
        if not isinstance(got, dict) or got.get('err') or self.now() - getattr(self.bot, 'foes_at', -1e9) > FOES_FRESH:
            return None
        return [f for f in got.get('foes') or () if isinstance(f, dict)]

    def foes_on(self):
        """the monsters in view that aim at the bot"""
        return sum(1 for f in self.foes_now() or () if f.get('onMe'))

    async def keep_distance(self):
        """A ranged class of the story steps off a monster at its side, back along its own trail first (tester_fight.kite_step).
        fight_moves does it in free play, but `stay` holds it on the world walk. Every step is checked by walk() as any other.
        STORY_KITE_LEASH holds the whole fight round the tile it began at; a retreat (retreat_if_due) may still leave it.
        -> True when it stepped"""
        bot, now = self.bot, self.now()
        if (not self.story() or getattr(self, 'retreating', False) or not self.alive() or getattr(bot, 'cls', None) not in FT.KITE_CLASSES
                or now - self.kite_at < TC.STORY_KITE_GAP or (hasattr(bot, 'casting') and bot.casting(now))):
            return False
        if now - self.kite_at > TC.STORY_KITE_REST:
            self.kite_n = 0
        here = TE.pos_of(getattr(bot, 'last_pos', None))
        foes = [f for f in self.foes_now() or () if f.get('x') is not None and f.get('y') is not None]
        if here is None or not foes or self.kite_n >= TC.STORY_KITE_STEPS:
            return False
        if self.fight_from is None or self.fight_from[2] != here[2]:
            self.fight_from = here
        home = self.fight_from[:2]
        reach = max(TC.STORY_KITE_LEASH, TWW.cheb(here, home))   # already past it (a retreat): no farther
        trail, z = self.__dict__.setdefault('trail', []), here[2]
        back = []   # the tiles of its own trail, the oldest first
        x, y = here[:2]
        for dx, dy in reversed(trail):
            x, y = x - dx, y - dy
            back.insert(0, (x, y))
        taken, nav = {(f['x'], f['y']) for f in foes}, NAV.nav

        def free(px, py):
            if (px, py) in taken or TWW.cheb((px, py), home) > reach:
                return False
            return (px, py) in back if nav is None else nav.walkable((px, py, z)) and not nav.is_door((px, py, z))
        step = FT.kite_step(here[:2], foes, free, back, keep=2)
        if step is None or step not in STEP_BYTES:
            return False
        self.kite_at = now
        self.retreating = True   # walk(): no wait, no retreat and no trail entry for this one step
        try:
            done, _ = await self.walk([step])
        finally:
            self.retreating = False
        if not done:
            return False
        self.kite_n += 1
        if trail and step == (-trail[-1][0], -trail[-1][1]):
            trail.pop()
        else:
            trail.append(step)
            del trail[:-TC.FOOT_RETREAT_STEPS * 2]
        if hasattr(bot, 'tally_count'):
            bot.tally_count('move:kite')
        return True

    async def finish_skirmish(self):
        """Give the normal rotation time to clear nearby attackers before pulling the next pack."""
        if not getattr(getattr(self.bot, 'args', None), 'foot_campaign', False) or getattr(self, 'retreating', False):
            return   # O1047: a retreat walks on through the fight
        # A sustained attack used to restart a 12 s wait before EVERY step.
        # Keep moving after one pause until the fight signal actually clears.
        if not self.alive():
            return
        if not self.under_attack():
            self.skirmish_waited, self.skirmish_holds = False, 0
            return
        if getattr(self, 'skirmish_waited', False):
            # Matrix 51680016384: Act I died with a median of 16 monsters in tow. A story bot walks on past one wait only while the
            # same few follow it: one more on it, or STORY_TOW steps with STORY_FEW behind it, and it fights again.
            on = self.foes_on()
            self.skirmish_steps = getattr(self, 'skirmish_steps', 0) + 1
            # O1190: with STORY_PACK or more on it no step at all, but for STORY_HOLDS fights in a row that made them no fewer.
            hold = on >= TC.STORY_PACK and getattr(self, 'skirmish_holds', 0) < TC.STORY_HOLDS
            if not self.story() or on < TC.STORY_FEW or (self.skirmish_steps < (TC.PRESS_TOW if self.melee_press() else TC.STORY_TOW) and (
                    self.pressing() or not hold and on <= getattr(self, 'skirmish_left', 0))):
                return
        self.skirmish_waited = True
        before = getattr(self, 'skirmish_left', 0)
        try:
            await self.skirmish()
        finally:
            left = self.foes_on()
            self.skirmish_holds = getattr(self, 'skirmish_holds', 0) + 1 if left >= max(TC.STORY_PACK, before) else 0
            self.skirmish_left, self.skirmish_steps = left, 0

    def forget_fight(self):
        """O1190: after a last-resort flee the bot stands in its temple: the trail, the waits and the retreats of the lost fight are over"""
        self.__dict__.setdefault('trail', []).clear()
        self.trail_z = self.fight_from = None
        self.retreat_times, self.retreat_fail_until = [], 0.0
        self.skirmish_waited, self.skirmish_left, self.skirmish_steps, self.skirmish_holds = False, 0, 0, 0
        self.kite_n = 0
        self.bot.retreat_boxed = None

    def hard_hit(self):
        """O1266: it loses this fight on its health (TC.hard_hit). A shield bot has its mana marks"""
        bot = self.bot
        if not self.story() or not hasattr(bot, 'mana_role') or bot.mana_role() == 'shield':
            return False
        now, level = self.now(), TC.potion_level(bot.helper.get('info') if isinstance(getattr(bot, 'helper', None), dict) else None, getattr(bot, 'level', None))
        if bot.mana_role() != 'melee':
            return TC.hard_hit(TC.fight_rates(bot, now)[0], getattr(bot, 'health', None), getattr(bot, 'health_max', None), level)
        taken = TC.hit_rate(bot, now)
        hard = TC.hard_hit(taken, getattr(bot, 'health', None), getattr(bot, 'health_max', None), level)
        self.losing = TC.still_losing(self.losing, hard, None if self.foes_now() is None else self.foes_on(), taken, level, getattr(bot, 'health_max', None))
        return self.losing

    losing = False   # hard_hit of a melee class, with its memory (TC.still_losing)

    def lost_fight(self):
        """hard_hit of a melee class only: the rules a class that kills from afar does not need"""
        return hasattr(self.bot, 'mana_role') and self.bot.mana_role() == 'melee' and self.hard_hit()

    def pressing(self):
        """O1266: it has stepped back often enough round here (TC.press_on): it walks on between two fights, whatever follows it"""
        return self.story() and not self.hard_hit() and TC.press_on(getattr(self, 'retreat_spots', None), getattr(self.bot, 'last_pos', None), self.now(),
                                            getattr(self, 'fight_spots', None))

    def melee_press(self):
        """O1266: a melee class that presses on in good health: short fights and more steps between them, as a person runs through a nest of archers"""
        bot = self.bot
        return (hasattr(bot, 'mana_role') and bot.mana_role() == 'melee' and (getattr(bot, 'health', None) or 0) > TC.STORY_PACK_POOL
                and self.pressing())

    async def skirmish(self):
        """the wait of finish_skirmish: until the fight signal clears, at most STORY_SKIRMISH seconds (12 outside the story)"""
        began, at = self.now(), getattr(self.bot, 'last_pos', None)
        await self.chase_fight(True)
        try:
            await self._skirmish()
        finally:
            await self.chase_fight(False)
            await self.chase_home()
            fights = self.__dict__.setdefault('fight_spots', [])   # O1266 (TC.press_on)
            fights.append((self.now(), at, self.now() - began))
            del fights[:-60]

    fight_home = None   # the tile chase_fight(True) began at

    async def chase_fight(self, on):
        """O1266: a melee class of the story follows its target while it waits in a fight, as a player's chase does; off again before the next step
        (O995: the chase pulled the walkers off their way), and off at TC.CHASE_LEASH tiles from where the fight began. Its steps join the
        trail, so a retreat still knows the way back. The Warrior of the local run of 2026-12-28 stood 34 min among archers it never reached"""
        bot = self.bot
        if on:
            if self.story() and not getattr(self, 'retreating', False) and self.alive() and getattr(bot, 'last_pos', None) and (
                    hasattr(bot, 'mana_role') and bot.mana_role() == 'melee'):
                self.fight_home, self.chase_steps = bot.last_pos, []
                await self.chase(True)
        elif self.fight_home is not None:
            self.fight_home = None
            if self.alive():
                await self.chase(False)
                await self.chase_seen()

    async def chase_seen(self):
        """where the chase took it: its tile and its trail"""
        bot, was = self.bot, getattr(self.bot, 'last_pos', None)
        here = await TWW.where(self)
        if here is None or was is None or here == was:
            return
        steps, trail = TC.king_steps(was, here), self.__dict__.setdefault('trail', [])
        if not steps:
            trail.clear()
            self.chase_steps = []   # a jump: no way back known
        trail.extend(steps)
        self.chase_steps = self.chase_steps + steps
        del trail[:-TC.FOOT_RETREAT_STEPS * 2]
        bot.last_pos = here
        self._sync_trail_z(here)

    chase_steps = []   # the steps of the chase of this fight; a retreat forgets them

    async def chase_home(self):
        """O1266: back from a chase to the tile of its way where the fight began, so that the next fight does not begin farther off"""
        steps, self.chase_steps = self.chase_steps, []
        if not steps or not self.alive() or getattr(self, 'retreating', False):
            return
        back = TC.foot_retreat_steps(steps, len(steps))
        self.retreating = True   # walk(): no wait, no retreat and no trail entry on these steps
        try:
            gone, _ = await self.walk(back)
        finally:
            self.retreating = False
        if gone:
            trail = self.__dict__.setdefault('trail', [])
            del trail[-gone:]
        if gone < len(back):
            self.step_note('off its way after a chase', getattr(self.bot, 'last_pos', None))

    async def _skirmish(self):
        for i in range((TC.PRESS_SKIRMISH if self.melee_press() else TC.STORY_SKIRMISH) if self.story() else 12):
            if i >= 12 and (self.foes_on() < TC.STORY_FEW or not self.bot.in_fight(self.now())):
                return   # few left, or monsters that aim at it and cannot reach it
            await self.sleep(1.0)
            self.skirmish_seconds = getattr(self, 'skirmish_seconds', 0) + 1
            if not self.alive():
                return
            if not self.under_attack():
                self.skirmish_waited = False
                return
            if self.fight_home is not None:
                await self.chase_seen()
                if self.fight_home and TWW.cheb(self.bot.last_pos, self.fight_home) >= TC.CHASE_LEASH:
                    await self.chase_fight(False)
            if await self.retreat_if_due() or self.walk_halt():
                return   # supplies low: the walk stops at its next step (walk_halt), no wait in the pack
            await self.keep_distance()

    def _sync_trail_z(self, pos):
        if pos is None:
            return False
        z = pos[2]
        prev = getattr(self, 'trail_z', None)
        self.trail_z = z
        if prev is not None and z != prev:
            self.__dict__.setdefault('trail', []).clear()   # O1047: the trail of another floor leads nowhere here
            return True
        return False

    async def walk_floor(self, steps):
        """a floor change on foot. O1324: the story's bot takes it fit and with the fight behind it, writes down when, and how many were on it before and
        after, and keeps the stair back in mind. -> what walk() says; False when it did not try"""
        if not self.story():
            return await self.walk(steps, allow_jump=True)
        if not await self.stair_ready():
            return False
        bot, start = self.bot, getattr(self.bot, 'last_pos', None)
        before, top = self.stair_state(), self.foes_on()
        got = await self.walk(steps, allow_jump=True)
        if not got[0] and getattr(bot, 'last_pos', None) != start:
            return False   # a fight in front of the stair took it off: plan again, no stair that failed
        if not got[0] and got[1] is None:
            await self.sleep(TE.SETTLE)
            return False   # a monster on the stair: no step was sent. It keeps the way back it has and looks again
        if got[0] and start:
            here = await self.stair_landed(start)
            if not here:
                self.stair_home = None   # the step was sent and the floor is the same: a portal, or a stair that did not take it. The old way back is not known to lead there
            else:
                sent = self.now()
                back = await self.stair_back(here, (start[0] + sum(s[0] for s in steps), start[1] + sum(s[1] for s in steps)), 'up' if here[2] > start[2] else 'down')
                self.stair_home = back and {'stair': back, 'at': here, 'top': top, 'from': start, 'jumps': getattr(bot, 'jumps', 0)}
                await self.helper('foes', 'foes', 1.0)
                self.stair_note('takes the stair %s -> %s: before %s; there %s; way back %s' % (start, here, before, self.stair_state(), back or 'not found'))
                self.stair_seen = {'at': sent, 'spot': here, 'most': self.foes_on()}
        return got

    stair_home = None   # O1324: {stair, at, top, from, jumps}: the stair back to the floor it came from, the tile beside it where it arrived, how many were on it up
                        # there, where it stood there, bot.jumps then. It counts while the bot has only walked since
    stair_seen = None   # the first STAIR_WATCH seconds after a stair, for one line of the record
    climbing = False    # on its way out by the stair: walk() may step on it
    stair_unfit = False   # the last wait before a stair ran out

    def stair_note(self, text):
        self.bot.results.log(self.bot, 'do', 'campaign stair: ' + text)

    def stair_state(self):
        bot = self.bot
        return '%d on it of %d in view, %s %% health, mana %s of %s, %s health potions' % (
            self.foes_on(), len(self.foes_now() or ()), getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None), TWW.health_potions_left(self))

    def stair_watch(self):
        """one line of the most monsters on it in the first STAIR_WATCH seconds after a stair"""
        seen = self.stair_seen
        if seen:
            seen['most'] = max(seen['most'], self.foes_on())
            if self.now() - seen['at'] >= TC.STAIR_WATCH:
                self.stair_seen = None
                self.stair_note('%d s after %s: at most %d on it, now %s' % (self.now() - seen['at'], seen['spot'], seen['most'], self.stair_state()))

    async def stair_landed(self, start):
        """the tile a floor change took it to; None when it is still on its floor"""
        for _ in range(3):
            here = await TWW.where(self)
            if here is not None and here[2] != start[2]:
                self.bot.last_pos = here
                self._sync_trail_z(here)
                self.fight_from, self.skirmish_waited = None, False
                return here
            await self.sleep(0.3)
        return None

    async def stair_back(self, here, trod, way):
        """the other end of the stair just taken: the engine (Tile::queryDestination) puts it at the x, y of the tile it trod on, on the new floor. None for a
        hole, which leaves the bot on that tile; another stair beside it is not taken for the way back"""
        if here[:2] == trod or TWW.cheb(here, trod) > 1:
            return None
        tile = await self.helper('tile %d %d %d' % (trod[0], trod[1], here[2]), 'tile', 1.0)
        return (trod[0], trod[1], here[2]) if isinstance(tile, dict) and tile.get('change') == way else None

    def life_left(self):
        """O1324: TC.life_left on the higher of the two damage windows and the potion it holds"""
        bot = self.bot
        info = bot.helper.get('info') if isinstance(getattr(bot, 'helper', None), dict) else None
        level, role = getattr(bot, 'level', None), bot.mana_role() if hasattr(bot, 'mana_role') else None
        pots = info.get('potions') if isinstance(info, dict) else None
        held = pots.get('mana_level') if isinstance(pots, dict) else None
        if getattr(bot, 'shield_lapsed', False):
            role = None
        return TC.life_left(role, TC.hit_rate(bot, self.now()), getattr(bot, 'health', None), getattr(bot, 'health_max', None), getattr(bot, 'mana', None),
                            getattr(bot, 'mana_max', None), level if role == 'shield' else TC.potion_level(info, level), held if isinstance(held, int) else None)

    async def stair_ready(self):
        """O1324: beside a stair, before it takes it: drinks and fights on until its pools are at the marks of a retreat that is over and nothing is on it
        (STAIR_CLEAR seconds at most for those it can hold). FOOT_RETREAT_REST seconds at most. -> False: a retreat or a flee took it off, or the
        fight here is being lost or it is not fit after that time (stair_unfit, walk_watch's reason): no stair now"""
        bot, started = self.bot, self.now()
        self.stair_unfit = False
        role = bot.mana_role() if hasattr(bot, 'mana_role') else None
        if role == 'melee':
            bot.rest_potion = TC.FOOT_BACK_HEALTH
        try:
            with TWW.shield_recovery(bot, TC.BACK_MANA):
                while self.alive():
                    if TWW.fled_since(self, started) or self.walk_halt() or await self.retreat_if_due():
                        return False
                    waited = self.now() - started
                    held = self.life_left() > TC.STORY_SKIRMISH
                    shield = role == 'shield' and not getattr(bot, 'shield_lapsed', False)
                    fit = TC.foot_rested('health', getattr(bot, 'health', None), None, None) and (
                        not shield or TC.foot_rested('mana', None, getattr(bot, 'mana', None), getattr(bot, 'mana_max', None)))
                    if fit and held and (waited >= TC.STAIR_CLEAR or not self.under_attack()):
                        return True
                    if waited >= TC.FOOT_RETREAT_REST:
                        self.stair_unfit = True
                        self.stair_note('stays: not fit after %d s: %s' % (waited, self.stair_state()))
                        return False
                    await self.sleep(1.0)
        finally:
            bot.rest_potion = 0
        return False

    async def stair_retreat(self, why, now):
        """O1324: out by the stair it came by when that is near and its life or its shield does not last (TC.stair_escape). No monster follows. Beyond it
        stair_ready holds it until it is fit. -> True when it is on the other floor"""
        bot, home, here = self.bot, self.stair_home, getattr(self.bot, 'last_pos', None)
        if home and home['jumps'] != getattr(bot, 'jumps', 0):
            home = self.stair_home = None   # a portal, a waypoint or a flee since
        if not home or not self.story() or not here or here[2] != home['at'][2] or now < getattr(self, 'stair_fail_until', 0.0):
            return False
        tiles, life = TWW.cheb(here, home['stair']), self.life_left()
        if tiles > TC.FOOT_RETREAT_STEPS or not self.under_attack() or not TC.stair_escape(why, life, tiles, self.foes_on(), home['top']):
            return False
        trips = self.__dict__.setdefault('stair_out', [])
        n = TC.stair_trips(trips, home['stair'], now)
        if n >= TC.STAIR_TRIPS:
            self.stair_fail_until = now + 30.0
            self.stair_note('no escape by %s: %d in %d s already; %s' % (home['stair'], n, TC.STAIR_SPAN, self.stair_state()))
            return False
        if self.fight_home is not None:
            await self.chase_fight(False)
        before = self.stair_state()
        self.retreating = self.climbing = bot.falling_back = True
        gone = 0
        out = None
        try:
            for _ in range(4):   # a monster can step onto the way: plan again from where it stands
                here = await TWW.where(self) or here
                bot.last_pos = here
                if not self.alive() or here[2] != home['stair'][2]:
                    break
                if TWW.cheb(here, home['stair']) > 1:
                    r = await self.helper('path pos %d %d %d' % home['stair'], 'path', 1.0)   # it ends beside the stair; for `at` the helper says `here` a tile off it
                    steps = TX.raid_path_steps(r.get('path'), diagonal=True) if isinstance(r, dict) and not r.get('err') else []
                    n_to = next((i + 1 for i in range(len(steps)) if TWW.cheb(TE.step_target(here, steps, i), home['stair']) <= 1), 0)
                    done, _ = await self.walk(steps[:n_to])
                    gone += done
                    if not done:
                        break
                    if done < n_to:
                        continue
                    here = getattr(bot, 'last_pos', None) or here
                if TWW.cheb(here, home['stair']) == 1:
                    done, _ = await self.walk([(home['stair'][0] - here[0], home['stair'][1] - here[1])], allow_jump=True)
                    gone += done
                    out = await self.stair_landed(home['stair']) if done else None
                    if out:
                        break
        finally:
            self.retreating = self.climbing = bot.falling_back = False
        life_text = 'it holds' if life == float('inf') else '%d s left' % life
        if not out:
            self.stair_fail_until = self.now() + TC.FOOT_RETREAT_FAIL_COOLDOWN
            self.stair_note('no way to %s (%s, %s, %d steps): %s' % (home['stair'], why or 'losing', life_text, gone, self.stair_state()))
            return False
        self.stair_home = None
        if out[2] != home['from'][2] or TWW.cheb(out, home['from']) > 2:   # a step onto the stair and its landing: two tiles at most
            self.stair_note('%s led to %s, not to where it came from (%s): no escape counted' % (home['stair'], out, home['from']))
            return True
        trips.append((now, home['stair']))
        await self.helper('foes', 'foes', 1.0)
        self.stair_seen = {'at': self.now(), 'spot': out, 'most': self.foes_on()}
        self.step_note('retreat by stair', home['stair'])
        self.stair_note('escape %d by %s in %.1f s (%s, %s): before %s; out at %s with %s' % (
            n + 1, home['stair'], self.now() - now, why or 'losing', life_text, before, out, self.stair_state()))
        self.__dict__.setdefault('walk_retreats', []).append({'at': list(home['at']), 'why': 'stair', 'steps': gone, 'back': 0, 'lost': True})
        return True

    async def retreat_if_due(self):
        """O1047: on the campaign walk on foot, a bot whose shield or health is going fast steps back along its own trail (at most
        TC.FOOT_RETREAT_STEPS), rests until TC.foot_rested or FOOT_RETREAT_REST seconds, then walks the same steps again when
        recovered; the potions and the rotation go on all the while (keep_alive). -> True when it stepped back. No test command"""
        bot = self.bot
        if getattr(self, 'retreating', False) or not getattr(bot.args, 'foot_campaign', False) or not self.alive():
            return False
        now = self.now()
        self.stair_watch()
        blocked = now < getattr(self, 'retreat_fail_until', 0.0)
        if blocked and not self.stair_home:
            return False
        self._sync_trail_z(getattr(bot, 'last_pos', None))
        role = bot.mana_role() if hasattr(bot, 'mana_role') else None
        fight = TC.in_fight(now, getattr(bot, 'hit_at', None), getattr(bot, 'health_hist', None), TC.FIGHT_WINDOW)
        # Run 51823086544: once shield upkeep stops for lack of potions,
        # low mana alone must not send the bot back over its last step forever.
        # Use health and pack pressure here only. Shopping still needs the shield role.
        if role == 'shield' and self.story() and getattr(bot, 'shield_lapsed', False):
            role = None
        why = TC.foot_retreat_due(role, getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None),
                                  getattr(bot, 'mana_hist', None), getattr(bot, 'health_hist', None), now, fight=fight)
        if self.stair_home and await self.stair_retreat(why, now):
            return True   # O1324
        if blocked:
            return False
        if not why and self.story():
            why = TC.story_retreat_due(role, getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None),
                                       self.foes_now(), fight, self.hard_hit())
        if why == 'pack' and self.pressing():
            pool = TC.story_pool(role, getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None))
            if pool is not None and pool > (TC.PRESS_POOL if role == 'shield' else TC.STORY_POOL):
                return False   # O1266
        trail = self.__dict__.setdefault('trail', [])
        recent = [t for t in self.__dict__.setdefault('retreat_times', []) if now - t < TC.FOOT_RETREAT_SPAN]
        self.retreat_times = recent
        emergency = bool(why) and TC.foot_retreat_emergency(
            role, getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None))
        min_trail = 1 if emergency else 2
        if not why or len(trail) < min_trail or (len(recent) >= TC.FOOT_RETREAT_MAX and not emergency and not self.lost_fight()):
            return False
        here = await TWW.where(self)
        if here is not None:
            bot.last_pos = here
            if self._sync_trail_z(here):
                return False
        if len(trail) < min_trail:
            return False
        back = TC.foot_retreat_steps(trail)
        start = getattr(bot, 'last_pos', None)
        self.step_note('retreat ' + why, start)
        if self.story() and self.fight_from is None:
            self.fight_from = start
        if self.fight_home is not None:
            await self.chase_fight(False)
            back = TC.foot_retreat_steps(trail)
            start = getattr(bot, 'last_pos', None)
        self.retreating, self.chase_steps = True, []
        bot.falling_back = True
        note = TC.retreat_note(why, start, bot, self.foes_now(), now)   # O1266
        gone, again = 0, 0
        lost = self.lost_fight()
        taken = []
        sidestepped = False
        try:
            events = self.__dict__.setdefault('step_events', {})
            occupied = events.get('occupied', 0)
            gone, _ = await self.walk(back)
            if gone:
                taken = list(back[:gone])
            # A monster can enter the trail after the first step. Detour once from the
            # actual obstacle, never from a stale position or a floor change.
            if not trail:  # a new server position invalidated the origin of the retreat
                return bool(gone)
            if self.alive() and gone < len(back) and (not gone or events.get('occupied', 0) > occupied):
                blocked = back[gone]
                for alt in TC.foot_retreat_escape(blocked) + TC.foot_retreat_away(blocked):
                    if not self.alive():
                        break
                    moved, _ = await self.walk([alt])
                    if moved:
                        sidestepped = True
                        taken.append(alt)
                        # away from a pack that stands on the trail: on in the same direction, not back towards it
                        away = alt[0] * blocked[0] + alt[1] * blocked[1] < 0
                        follow = [alt] * (TC.FOOT_ESCAPE_AWAY - 1) if away else back[gone + 1:]
                        if follow and self.alive():
                            more, _ = await self.walk(follow)
                            taken.extend(follow[:more])
                        gone = len(taken)
                        break
            # A full retreat may still leave a critical bot surrounded.
            # Use at most one more section of its own trail, checking each
            # tile as usual. Never extend a blocked retreat or a sidestep.
            if (self.story() and self.alive() and not sidestepped and gone == len(back) < len(trail)
                    and self.foes_on() >= TC.STORY_PACK_BIG and (lost or TC.foot_retreat_emergency(   # O1266: out of the reach of a nest
                        role, getattr(bot, 'health', None), getattr(bot, 'mana', None), getattr(bot, 'mana_max', None)))):
                extra = TC.foot_retreat_steps(trail[:-gone])
                more, _ = await self.walk(extra)
                taken.extend(extra[:more])
                gone += more
            if gone:
                self.retreat_fail_until = 0.0
                started = self.now()
                interrupted = False
                bot.rest_potion = TC.FOOT_BACK_HEALTH if self.story() and role == 'melee' else 0   # O1266: it drinks to the mark it waits for
                with TWW.shield_recovery(bot, TC.BACK_MANA):
                    while self.alive() and self.now() - started < TC.FOOT_RETREAT_REST:
                        # A stop on supplies or a flee supersedes the wait. When
                        # the shield lapses, replan from safety instead of waiting
                        # for a mana refill and replaying the trail into the pack.
                        if TWW.fled_since(self, started) or (
                                self.story() and getattr(bot, 'shield_lapsed', False)
                                and not self.under_attack() and TC.foot_rested('health', getattr(bot, 'health', None), None, None)):
                            interrupted = True
                            break
                        if TC.rest_over(why, getattr(bot, 'health', None), getattr(bot, 'mana', None),
                                        getattr(bot, 'mana_max', None), role, self.under_attack(), self.foes_on() if self.story() else 0, self.hard_hit()):
                            break
                        await self.sleep(1.0)
                stats = self.__dict__.setdefault('retreat_stats', {})
                stats['rest'] = stats.get('rest', 0) + round(self.now() - started)
                bot.rest_potion = 0
                rested = TC.rest_over(why, getattr(bot, 'health', None), getattr(bot, 'mana', None),
                                      getattr(bot, 'mana_max', None), role, self.under_attack(), self.foes_on() if self.story() else 0, self.hard_hit())
                if rested and role == 'shield' and getattr(bot, 'mana', None) is not None and getattr(bot, 'mana_max', None):
                    rested = bot.mana * 100 > TC.FOOT_RETREAT_MANA_LOW * bot.mana_max
                rested = rested and not interrupted and not TWW.fled_since(self, started)
                TC.retreat_rest(note, why, bot, self.foes_now(), self.now(), started, rested, interrupted, self.under_attack())
                if self.alive() and rested:
                    self.returning = self.story()
                    again, _ = await self.walk(TC.foot_retreat_steps(taken, len(taken)))
                elif self.alive():
                    self.step_note('retreat hold ' + why, getattr(bot, 'last_pos', None))
        finally:
            self.returning = self.retreating = bot.falling_back = False
            bot.rest_potion = 0
        if not gone:
            if not self.alive():
                return False   # a death or a lost link in the walk is no boxed-in spot
            failed = self.now()   # after the walks: `now` is older by every tile check of them
            self.retreat_fail_until = failed + TC.FOOT_RETREAT_FAIL_COOLDOWN
            box = bot.retreat_boxed = TC.foot_boxed(getattr(bot, 'retreat_boxed', None), start, failed)
            if box['n'] == TC.FOOT_BOXED:   # stuck: keep_alive takes the counted last-resort flee (TC.foot_last_flee)
                self.step_note('stuck boxed in ' + why, box['at'])
                self.__dict__.setdefault('walk_stuck', []).append({'at': list(box['at'] or ()), 'why': why})
            return False
        # 51841746256: a minute under fire spent most of the 90 s window.
        # Count completed retreats so two long holds still allow time to fight.
        recent.append(self.now() if self.story() else now)
        bot.retreat_boxed = None
        # the world walk's movement line (tester_worldwalk.fold_walk): live run 50846565845 counted 0 of its 22 retreats
        self.__dict__.setdefault('walk_retreats', []).append({'at': list(start or ()), 'why': why, 'steps': gone, 'back': again, 'lost': lost})
        spots = self.__dict__.setdefault('retreat_spots', [])
        spots.append((self.now(), start))
        del spots[:-20]
        self.__dict__.setdefault('retreat_notes', []).append(dict(note, steps=gone, back=again))
        log = getattr(getattr(bot, 'results', None), 'log', None)
        if callable(log):
            log(bot, 'do', TC.retreat_line(note, getattr(bot, 'fight_log', None)))
        # Back where it stood when the whole way out came back; else only the steps that are still behind it count.
        if not sidestepped:
            del trail[len(trail) - (gone - again):]
        elif again < gone:
            # out on a sidestep and not back: the next retreat goes on the same way (the pack behind it), not disarmed
            trail[:] = [(-dx, -dy) for dx, dy in reversed(taken[:gone - again])]
        return True

    def walk_halt(self):
        """True when a walk on foot stops before its next step: a level gate leg whose potions ran low (TWW.supplies_low; the retreat's
        own steps go on), or the last-resort flee of the target (TWW.last_resort). tester_explore.walk_watch asks it before each leg"""
        return bool(TWW.last_resort(self)) or (not getattr(self, 'retreating', False) and TWW.supplies_low(self))

    async def walk(self, steps, allow_jump=False):
        """the steps of an engine path at a person's pace; -> (steps done, index of the refused step or None)"""
        bot = self.bot
        rng = bot.rng()
        story = getattr(bot.args, 'only', None) == 'story' and getattr(bot.args, 'foot_campaign', False)
        jump = allow_jump and (self.climbing or not getattr(self, 'retreating', False))
        origin = getattr(bot, 'last_pos', None) if story else None
        self._sync_trail_z(origin)
        previous = None
        done = 0
        for i, (dx, dy) in enumerate(steps):
            kites = self.kite_n, self.kite_at
            before = getattr(bot, 'last_pos', None)
            await self.finish_skirmish()
            if story and before != getattr(bot, 'last_pos', None):
                return done, None   # a retreat changed the origin of this path
            if not self.alive():
                break
            if kites != (self.kite_n, self.kite_at):
                return done, None   # it stepped off a monster in the wait: plan on from the tile it stands on
            if story and await self.retreat_if_due():
                # O1047: the bot stepped back and walked in again; plan on from the tile it stands on
                return done, None
            if story and self.walk_halt():
                return done, None
            if origin is not None:
                # Monsters can move onto a path between the plan and the
                # step. Give the planner the actual position on the next leg.
                dest = (origin[0] + dx, origin[1] + dy, origin[2])
                tile = await self.helper('tile %d %d %d' % dest, 'tile', 1.0)
                if not self.alive():
                    break
                reason = TE.step_obstacle(origin, tile, allow_jump=jump)
                # A slow step (e.g. diagonal or heavy ground) can still be queued at the next tile read.
                # Wait up to two short ticks and recheck both the origin and the destination.
                for _ in range(2):
                    if not (reason == 'position changed' and done and TE.pos_of(tile.get('pos')) == previous):
                        break
                    await asyncio.sleep(0.25)
                    if not self.alive():
                        break
                    tile = await self.helper('tile %d %d %d' % dest, 'tile', 1.0)
                    if not self.alive():
                        break
                    reason = TE.step_obstacle(origin, tile, allow_jump=jump)
                if not self.alive():
                    break
                if reason:
                    if reason == 'position changed' and isinstance(tile, dict):
                        actual = TE.pos_of(tile.get('pos'))
                        if actual is not None:
                            bot.last_pos = actual
                            self._sync_trail_z(actual)
                            trail = self.__dict__.setdefault('trail', [])
                            if actual == previous and trail and not getattr(self, 'retreating', False) and not jump:
                                trail.pop()
                                done -= 1
                            else:
                                trail.clear()
                            self.fight_from = None
                    self.step_note(reason, dest)
                    return done, None
            # A flee or supply break can arrive while the tile query is in flight.
            if story and self.walk_halt():
                return done, None
            if getattr(self, 'returning', False) and (self.under_attack() or self.foes_on() or TWW.supplies_low(self)):
                self.skirmish_waited = False
                return done, None   # replan here instead of replaying the trail through a new fight
            if story and not getattr(self, 'retreating', False):
                self.fight_from = None   # it walks on of its own: the next fight has its own place
            refused = bot.walk_refused
            # The engine can also answer a blocked move with "not enough
            # room". That line alone can just as easily concern inventory.
            room = getattr(bot, 'room_fails', 0)
            bot.walk_until = time.monotonic() + 1.5
            bot.conn.send(bytes([STEP_BYTES[(dx, dy)]]))
            bot.moved()
            await bot.conn.w.drain()
            pause, linger = TE.step_pause(rng)
            if story and linger and bot.in_fight(self.now()):
                pause, linger = TE.STEP_PAUSE[1], False
            await asyncio.sleep(pause)
            if story:
                bot.walk_until = 0.0
            room_message = story and getattr(bot, 'room_fails', 0) > room
            if bot.walk_refused != refused or room_message:
                if origin is None:
                    return done, i
                actual = await TWW.where(self)
                if actual == origin:
                    self.walk_refusals = getattr(self, 'walk_refusals', 0) + 1
                    self.step_note('refused', dest)
                    return done, i
                if actual != dest:
                    if actual is not None:
                        bot.last_pos = actual
                        self._sync_trail_z(actual)
                    self.step_note('unconfirmed', dest)
                    return done, None  # a floor change is not a refused step
                # The step landed. Keep it in the retreat trail exactly once.
                self.step_note('message after arrival', dest)
            if origin is not None:
                previous, origin = origin, dest
                bot.last_pos = dest
            if story and not getattr(self, 'retreating', False) and not jump:
                trail = self.__dict__.setdefault('trail', [])
                trail.append((dx, dy))
                del trail[:-TC.FOOT_RETREAT_STEPS * 2]
            done += 1
            if linger:
                await bot.look_around(1)
        return done, None

    def step_note(self, reason, dest):
        stats = self.__dict__.setdefault('step_events', {})
        stats[reason] = stats.get(reason, 0) + 1
        self.bot.results.log(self.bot, 'do', 'campaign step %s at %s' % (reason, dest))

    async def turn(self, d):
        if self.alive():
            self.bot.conn.send(bytes([TE.TURN_BYTES[d]]))
            await self.bot.conn.w.drain()

    async def npc_hi(self, name, wait, greet='hi'):
        """hi to the NPC (a plain say), its answer awaited, bye in the NPC channel; -> True when it spoke. O1007: `greet` 'hi NAME'
        greets it by its name (chaos_npc_focus.lua: a greeting that names an NPC near reaches it, however near another stands)"""
        bot = self.bot
        if not self.alive():
            return True
        bot.shop_npc, bot.shop, bot.npc_spoke = name, None, False
        bot.say(greet or 'hi')
        spoke = await bot.wait_until(lambda: bot.npc_spoke, wait)
        bot.say('bye', NPC_CHANNEL)
        bot.shop_npc = None
        return spoke

    def plan(self, t, pos):
        what = {'gate': 'step on it and see where it leads', 'npc': 'say hi and wait for the answer'}.get(t.get('kind'), 'look round')
        self.bot.live_set(spot=TE.label(t), plan=['Walk to %s by the engine path, in legs' % TE.label(t), 'There: ' + what,
                                                   'Note what is wrong on the way: a refused step, a stuck spot, a wrong landing'])


class HomeIO(JourneyIO):
    """O807: the locker the journey walks to is the depot visit of tester_home.py (store, take back, read again)"""

    async def open_locker(self, lk):
        return await TH.depot_at_locker(self.bot, self, lk)


class GroupIO(CheckIO):
    """O809: what the checks' run loops (tester_checks.dungeon_play, raid_play, the solo walks) need of a bot of the walking run. The group was
    chosen before the run (tester_groupcontent.form_group), so partner() takes nobody more; a member goes to the temple on foot like its leader"""

    async def partner(self, min_level=0, max_level=None):
        return None

    async def partners(self, n, min_level=0):
        return []

    async def go_of(self, other, place):
        b = self._bot(other)
        if b is None or not self.alive():
            return False
        walking = getattr(b, 'walking', None)
        if walking is not None and walking() and place in ('town', 'hunt'):
            b.stay = TC.check_stay(place, getattr(b, 'held', False))   # O992
            ok = await (b.go_town(self.clock, 'its group run asked for the temple') if place == 'town'
                        else b.go_hunt(self.clock, 'its group run is over', budget=TE.CHECK_COMMUTE))
            b.stay = TC.check_stay(place, getattr(b, 'held', False))
            return ok
        return await CheckIO.go_of(self, other, place)


class GroupHub:
    """O809: the run's group content (one per Results, shared by the bots of the process): the bots a run holds (member -> leader), the dungeons
    a tester run of this process takes now, each bot's caps, last run and difficulty ladder, the closed switch as the last probe read it, the
    server's numbers (tester_groupcontent.read_config)"""

    REFUSED_WAIT = 1800.0   # seconds a content the server refused to a bot is not picked by it again

    def __init__(self, results):
        self.results = results
        if results.d.get('groupruns') is None:
            results.d['groupruns'] = GC.new_stats()
        self.stats = results.d['groupruns']
        self.cfg = GC.read_config()
        self.held = {}          # member name -> leader name, while a run holds it
        self.dungeons = set()   # dungeon ids a run of these bots takes now
        self.closed_on = None
        self.raid_by = None
        self.raid_killed = {}   # leader -> bosses slain in its last raid of the week
        self.rows = {}          # bot name -> {'last', 'day', 'week', 'dk', 'wk'}
        self.refused = {}       # bot name -> {content: monotonic time of a refusal}

    def ladder(self, name):
        st = self.stats.setdefault('ladders', {}).setdefault(name, {})
        return GC.Ladder(st, self.cfg['dungeon'].get('maxDifficulty') or 6)

    def counts(self, name, t=None):
        """the bot's runs of the day and of the raid's week (Monday 06:00: raid_config.lua resetDay 2, resetHour 6; the server time taken as UTC)"""
        t = time.time() if t is None else t
        day, week = int(t // 86400), int((t - 4 * 86400 - 6 * 3600) // (7 * 86400))
        row = self.rows.setdefault(name, {'last': None, 'day': {}, 'week': {}, 'dk': day, 'wk': week})
        if row['dk'] != day:
            row['day'], row['dk'] = {}, day
        if row['wk'] != week:
            row['week'], row['wk'] = {}, week
        return row

    def done(self, name, content, now=None):
        row = self.counts(name)
        row['day'][content] = row['day'].get(content, 0) + 1
        row['week'][content] = row['week'].get(content, 0) + 1
        row['last'] = time.monotonic() if now is None else now

    def tried(self, name, now=None):
        """a pick that found nothing to run: the bot waits a gap before it asks again (as after a run, without the caps)"""
        self.counts(name)['last'] = time.monotonic() if now is None else now

    def solo_ok(self, name, now):
        return {c: False for c, t in (self.refused.get(name) or {}).items() if now - t < self.REFUSED_WAIT}

    def hold(self, leader, names):
        for n in names:
            self.held[n] = leader
        PARTY_BUSY.update(list(names) + [leader])

    def release(self, names):
        for n in names:
            self.held.pop(n, None)

    def finding(self, kind, detail, bot=''):
        if GC.add_finding(self.stats, kind, detail, bot):
            self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))


def group_hub(results):
    hub = getattr(results, 'group_hub', None)
    if hub is None:
        hub = results.group_hub = GroupHub(results)
    return hub


class BusyNames:
    """the bot names in a party check now (partner() picks among the others; leave frees both). A name frees itself
    PARTY_HOLD_S after it was taken: a check cut off by the bot's death never sends the leave, and the two names stayed
    busy for the rest of the run (live run 2026-11-01: 14 of 14 party_xp checks "no free bot")"""

    def __init__(self):
        self.until = {}

    def __contains__(self, name):
        t = self.until.get(name)
        return t is not None and t > time.monotonic()

    def __iter__(self):
        return iter([n for n in self.until if n in self])

    def update(self, names):
        for n in names:
            self.until[n] = time.monotonic() + PARTY_HOLD_S

    def discard(self, name):
        self.until.pop(name, None)

    def clear(self):
        self.until.clear()


PARTNER_WAIT_S = 60.0  # seconds partner() waits for a bot in no other party check
PARTY_HOLD_S = 120.0  # a party check (form, look, leave and PARTY_RELEASE_S) is over well within it

async def heard_since(bot, n0, wait):
    """the server's text lines from line number `n0` on for `wait` seconds, each as it comes (Bot.on_text hands it to the sink): the bot
    keeps only its last 60 lines, and a busy hunt (damage, loot, the helper's answers) sent more in a cast's 2.7 s than that, so a read at
    the end lost the refusal (F1, live run 51024520874: 40 casts with no refusal heard, no cast run, no 0xA4 and no Lua error)"""
    n = bot.recent_n
    out = list(bot.recent[-min(n - n0, len(bot.recent)):]) if n > n0 else []   # what came between the say and the sink
    sinks = bot.__dict__.setdefault('text_sinks', [])
    sinks.append(out)
    try:
        await asyncio.sleep(wait)
    finally:
        sinks.remove(out)
    return out

NEW_SPELL_PROBING = set()   # F3: the bots running the new spells probe (tester_checks.probe_new_spells) now
PARTY_BUSY = BusyNames()
PARTY_RELEASE_S = 10.0  # seconds after a leave before both bots are free again


def release_party(*names):
    for n in names:
        PARTY_BUSY.discard(n)
ONLINE = LT.ONLINE  # creature id -> bot in game (loadtest's party_step reads the same table)


class SocialHub:
    """O804: the run's parties, chat budget and deliveries (one per Results), shared by the bots of the process"""

    def __init__(self, results):
        self.results = results
        self.rule = SOC.share_rule()
        if results.d.get('social') is None:
            results.d['social'] = SOC.new_social(self.rule)
        self.stats = results.d['social']
        self.parties = SOC.Parties(self.stats)
        self.cap = SOC.ChatCap()
        self.deliveries = SOC.Deliveries()
        self.tick_at = 0.0

    def bots(self):
        return {b.name: b for b in list(ONLINE.values()) if getattr(b, 'alive', False) and not getattr(b, 'died', False)}

    def online(self, name):
        return name in self.bots()

    def finding(self, kind, bot, detail, pos=None):
        TE.add_finding(self.stats, kind, pos, detail, bot)
        self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))

    def tick(self, now):
        """once a second for the run: invites over their time, deliveries that never came, the parties' far members and their hunt"""
        if now - self.tick_at < 1.0:
            return
        self.tick_at = now
        bots = self.bots()
        P = self.parties
        for name in list(P.of):
            if name in PARTY_BUSY:   # a party check took the bot (it leaves every party first): out of the bots' own view
                P.left(name, now, 'a party check took it')
        for ev, leader, member in P.expire(now, lambda n: n in bots):
            if ev == 'unseen':
                self.finding('an invite never reached the invited tester', leader, 'invited %s, no invite text or shield in %d s' % (
                    member, SOC.INVITE_SEEN), getattr(bots.get(member), 'last_pos', None))
            elif ev == 'unanswered' and leader in bots and member in bots and bots[member].cid:
                lb = bots[leader]
                try:
                    lb.conn.send(b'\xA5' + struct.pack('<I', bots[member].cid))   # the leader takes its invite back
                except (ConnectionError, OSError, AttributeError):
                    pass
        for d in self.deliveries.due(now, lambda n: n in bots):
            if d['kind'] == 'pm':
                self.finding('a private message to an online tester never arrived', d['from'], 'to %s: "%s"' % (d['to'], d['text']))
            else:
                self.finding('a party channel line a member never saw', d['from'], '%s did not see "%s"' % (d['to'], d['text']))
        for g in list(P.groups.values()):
            if not g.members:
                continue
            lb = bots.get(g.leader)
            pos = {n: getattr(bots.get(n), 'last_pos', None) for n in g.names()}
            together = lb is not None and lb.hunt_since is not None and all(
                SOC.in_range(pos.get(g.leader), pos.get(m), self.rule) for m in g.members)
            g.hunt_since = (g.hunt_since or now) if together else None
            for m, secs, mp in P.far(g, pos, now, self.rule):
                self.finding('a member stuck far from its leader for over %d s' % SOC.FAR_FINDING, m, '%d s out of the share range of %s (%s)' % (
                    secs, g.leader, ','.join(str(v) for v in mp)), mp)
        self.stats['capped'] = self.cap.dropped


def social_hub(results):
    hub = getattr(results, 'social_hub', None)
    if hub is None:
        hub = results.social_hub = SocialHub(results)
    return hub


class TradeHubRun(TT.TradeHub):
    """O805: the run's market book, deals and notices (one per Results); its findings also go to the run log"""

    def __init__(self, results):
        if results.d.get('trade') is None:
            results.d['trade'] = TT.new_trade(TT.market_rules())
        stats = results.d['trade']
        TT.TradeHub.__init__(self, stats, TT.market_rules(), TT.history_rules())
        self.results = results
        self.tick_at = 0.0

    def finding(self, kind, bot, detail, pos=None):
        TT.TradeHub.finding(self, kind, bot, detail, pos)
        self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))


def trade_hub(results):
    hub = getattr(results, 'trade_hub', None)
    if hub is None:
        hub = results.trade_hub = TradeHubRun(results)
    return hub


def sql_try(statements):
    """O808: sql() for a bot's step in the run: False on a database error in place of the run's exit"""
    try:
        sql(statements)
        return True
    except (SystemExit, OSError, subprocess.SubprocessError):
        return False


def sql_rows_try(statements):
    """O808: the rows of sql(), None on a database error"""
    try:
        return rows(sql(statements))
    except (SystemExit, OSError, subprocess.SubprocessError):
        return None


class GuildHub:
    """O808: the run's tester guilds and wars as the bots see them (one per Results), the guild chat deliveries, the closed switch; shared by
    the bots of the process. The guild life needs the closed switch (testers_core.lua K.guildBlocked: a tester uses a tester guild only in
    closed test mode): with it off nothing is founded and the report says why"""

    SWITCH_EVERY = 60.0   # seconds between two reads of the closed switch

    def __init__(self, results, args):
        self.results = results
        self.cfg = TG.rules()
        if results.d.get('guilds') is None:
            results.d['guilds'] = TG.new_stats(self.cfg)
        self.stats = results.d['guilds']
        self.reg = TG.Guilds(self.stats, random.Random(80808), self.cfg)
        self.deliveries = SOC.Deliveries()
        self.book = TG.FragBook()
        server_dir = getattr(args, 'server_dir', '') or ''
        self.on_reader = lambda: TCL.flag_on(server_dir) if server_dir else False
        self.same_ip = not str(getattr(args, 'host', '127.0.0.1')).startswith('127.')   # loadtest: a source address per bot over 127.x
        self.switch_at, self.switch = -1e9, False
        self.tick_at = 0.0
        self.present = None   # the guild tables that exist (guild_invites is the website's, may be missing)
        self.hall_portal = None   # the Guild Hall Portal tile a member's walk ended at (`!tester guildboss path` dest)

    def on(self, now=None):
        now = time.monotonic() if now is None else now
        if now - self.switch_at >= self.SWITCH_EVERY:
            self.switch_at = now
            try:
                self.switch = bool(self.on_reader())
            except Exception:  # noqa: BLE001 - an unreadable switch is off, as the server reads it
                self.switch = False
            if self.switch:
                self.stats['on'] = True   # on at least once in the run
            elif self.stats.get('on') is not True:
                self.stats['on'] = False
                self.stats['off_why'] = ('the closed switch is off (data/chaos_testers_closed): a tester uses a tester guild only in closed test '
                                         'mode (testers_core.lua K.guildBlocked); chaos-ctl.sh testers closed on')
        return self.switch

    def finding(self, kind, bot, detail, pos=None):
        TE.add_finding(self.stats, kind, pos, detail, bot)
        self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))

    def tick(self, now, bots):
        """once a second for the run: guild lines that never came, wars the server should have ended"""
        if now - self.tick_at < 1.0:
            return
        self.tick_at = now
        for d in self.deliveries.due(now, lambda n: n in bots):
            self.finding('a guild chat line a member never saw', d['from'], '%s did not see "%s"' % (d['to'], d['text']))
        for w in list(self.reg.wars.values()):
            why = TG.war_end_due(w, now)
            if why is None:
                w.over_since = None
                continue
            w.over_since = w.over_since or now
            if now - w.over_since > TG.WAR_END_GRACE:
                w.over_since = now + 3600.0   # once an hour at most
                self.finding('a war the server did not end at its %s' % ('frag limit' if why == 'limit' else 'time'), w.a,
                             'war %s: %s against %s, score %d : %d' % (w.id, w.a, w.b, w.kills.get(w.a, 0), w.kills.get(w.b, 0)))


def guild_hub(results, args=None):
    hub = getattr(results, 'guild_hub', None)
    if hub is None:
        hub = results.guild_hub = GuildHub(results, args)
    return hub


def pvp_switch(args):
    """O811: (on, why) for PvP in the walking run: the closed switch of the server (testers may fight testers only while it is on)"""
    if not getattr(args, 'walk', False) or getattr(args, 'closed', False) or getattr(args, 'journey', False) or getattr(args, 'video', False):
        return False, 'not a walking run (the closed checks, the journey and the video have their own PvP rules)'
    folder = getattr(args, 'server_dir', '') or ''
    if not folder or not TCL.flag_on(folder):
        return False, 'closed test mode is off (chaos-ctl.sh testers closed on lets testers fight testers)'
    return True, ''


class PvpHub:
    """O811: the run's arena queue, duels, battleground call, caps and findings (one per Results), shared by the bots of the process"""

    def __init__(self, results, args):
        self.results, self.args = results, args
        self.rule = PVP.rules()
        if results.d.get('pvp') is None:
            results.d['pvp'] = PVP.new_pvp(self.rule)
        self.stats = results.d['pvp']
        self.board = PVP.Board(self.rule, self.stats)
        self.stats['enabled'], self.stats['off'] = pvp_switch(args)
        self.places = {}     # name -> (PvP place or None, when) of the newest `pvp state`
        self.ready = set()   # team members standing in the temple for their leader's arena queue
        self.outcomes = {}   # sorted names of a match -> [{name, side, result}]
        self.bg_waiting = set()   # testers in the battleground queue now
        self.tick_at = 0.0

    def bots(self):
        return {b.name: b for b in list(ONLINE.values()) if getattr(b, 'alive', False) and not getattr(b, 'died', False)}

    def place_of(self, name, now, window=10.0):
        p = self.places.get(name)
        return p[0] if p and now - p[1] <= window else None

    def finding(self, kind, bot, detail, pos=None):
        TE.add_finding(self.stats, kind, pos, detail, bot)
        self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))

    def tick(self, now):
        if now - self.tick_at < 1.0 or not self.stats['enabled']:
            return
        self.tick_at = now
        self.board.expire(now)
        for a, b, secs in self.board.never_matched(now):
            self.finding('two testers of fitting levels in the arena queue never matched', a, 'with %s, %d s together in the 1v1 queue' % (b, secs))
        eligible = [b for b in self.bots().values() if b.pvp_free() and (b.level or 0) >= self.rule['bg']['minLevel']
                    and not self.board.busy(b.name)]
        self.board.call_bg(eligible, now)


def pvp_hub(results, args):
    hub = getattr(results, 'pvp_hub', None)
    if hub is None:
        hub = results.pvp_hub = PvpHub(results, args)
    return hub


class PvpIO(JourneyIO):
    """O811: what tester_pvp.fight needs of a bot in game: its probe (the places of the testers are noted), the target by the filter, the
    burst, the heals; the steps, pauses and the helper are JourneyIO's"""

    async def helper(self, command, kind, wait=4.0):
        r = await super().helper(command, kind, wait)
        if command == 'pvp state' and isinstance(r, dict) and not r.get('err'):
            self.bot.pvp_hub().places[self.bot.name] = (r.get('place'), time.monotonic())
        return r

    def places(self):
        hub, now = self.bot.pvp_hub(), time.monotonic()
        return {n: hub.place_of(n, now) for n in hub.places}

    def attack(self, name):
        """the target packet (0xA1) for the tester `name`, only when tester_pvp.may_attack allows it (a tester bot of the run, both in one PvP place)"""
        bot = self.bot
        hub, now = bot.pvp_hub(), time.monotonic()
        bots = hub.bots()
        ok, why = PVP.may_attack(bot.name, name, set(bots), hub.place_of(bot.name, now), hub.place_of(name, now), hub.stats['enabled'])
        foe = bots.get(name)
        if not ok or foe is None or not foe.cid:
            hub.stats['filtered'] += 1
            bot.results.log(bot, 'pvp', 'no target %s: %s' % (name, why if not ok else 'not in game'))
            return False
        bot.conn.send(b'\xA1' + struct.pack('<II', foe.cid, foe.cid))
        hub.stats['targets'] += 1
        return True

    def burst(self):
        """the first attack spell of the rotation that is ready, cast at once (the bot's burst on a low target)"""
        bot, now = self.bot, time.monotonic()
        spell = LT.next_spell(bot.rotation or [], bot.ready, now, mana=bot.mana) if bot.rotation else None
        if not spell or spell.get('group') != 'attack':
            return False
        bot.say(spell['words'])
        bot.mark_act('spell ' + spell['words'])
        bot.tally_count('cast:attack')
        bot.ready[spell['words']] = now + spell['cooldown'] / 1000.0 + TC.CAST_SLOP
        bot.ready[spell['group']] = now + spell['groupcooldown'] / 1000.0 + TC.CAST_SLOP
        bot.pvp_hub().stats['bursts'] += 1
        return True

    def heals(self):
        bot, now = self.bot, time.monotonic()
        heal = bool(bot.heal and bot.ready.get('heal', 0) <= now and bot.ready.get(bot.heal['group'], 0) <= now)
        pot = bool(bot.ready.get('potion', 0) <= now and (bot.helper.get('info') or {}).get('potions', {}).get('health'))
        return heal, pot
BAG_EVERY = 240  # seconds between the bag clean-ups (and potion top-ups) of a bot
ROOM_FAILS_BAG = 3  # "not enough room" messages that call a clean-up at once
PING_EVERY = 2.0  # seconds between the pings of a session (the engine kicks 60 s after the last one)
HEAL_SEEN = 3.0  # seconds: a heal or a potion counts ok when the health rises within them (a potion also on its own speech, O802)
POTION_SOUND = b'Aaaah...'   # potions_config.lua `sound`: the drinker says it (O802)
FLEE_AT = TC.FLEE_AT  # O800: percent of health under which the bot leaves for the temple, whatever is ready (tester_core.flee_due)
FLEE_REST = 15  # seconds in the temple after a flee at least, then back to the hunt once the health is back (TC.back_due)
SPEAK_RE = re.compile(rb'\xaa[\x00-\xff]{4}[\x00-\xff]{2}')  # a creature speaks: statement id, then its name


_CRAFT_DATA = {}


def shop_data(server_dir):
    """O814: the NPC lists (installed and repository files), the market floor rule and the Conquest vendor's level, read once a run"""
    if 'cat' not in _SHOP_DATA:
        _SHOP_DATA['cat'] = SH.read_catalog(server_dir)
        _SHOP_DATA['floor'] = SH.floor_rule(os.path.join(server_dir or SH.SERVER, SH.MARKET_FILE))
        _SHOP_DATA['cmin'] = SH.conquest_min(server_dir)
    return _SHOP_DATA


_SHOP_DATA = {}


def craft_book():
    """O810: professions_config.lua read once a run (tester_craft.read_professions)"""
    if 'book' not in _CRAFT_DATA:
        _CRAFT_DATA['book'] = CR.read_professions()
    return _CRAFT_DATA['book']


_WAGER_DATA = {}


def wager_book():
    """O816: the roulette configs, the Gambler's numbers, the hunting gold curve and the texts, read once a run (tester_wager.py)"""
    if not _WAGER_DATA:
        _WAGER_DATA.update(roulettes=WG.read_roulettes(), gamble=WG.read_gamble(), hunting=WG.read_hunting(), formats=WG.text_formats(),
                           pt=WG.pt_map(), watch=WG.StockWatch())
    return _WAGER_DATA


def craft_allow():
    """O810: the item fusion allowlist read once a run (tester_craft.read_fusion_allow)"""
    if 'allow' not in _CRAFT_DATA:
        _CRAFT_DATA['allow'] = CR.read_fusion_allow()
    return _CRAFT_DATA['allow']


# ------------------------------------------------------------------------------------------------ O815: the Character Bazaar and the market deeper
class AuctionHubRun(TA.AuctionHub):
    """O815: the run's ring of bazaar accounts, the auctions, the deeper market steps (tester_auction.AuctionHub); its findings also go to the
    run log"""

    def __init__(self, results):
        if results.d.get('auction') is None:
            results.d['auction'] = TA.new_stats(TA.bazaar_rules())
        TA.AuctionHub.__init__(self, TA.bazaar_rules(), TT.market_rules(), results.d['auction'])
        self.results = results
        self.owner = {}   # spare name -> the tester account it is on now

    def finding(self, kind, bot, detail, pos=None):
        TA.AuctionHub.finding(self, kind, bot, detail, pos)
        self.results.log(None, 'FINDING', '%s: %s: %s' % (bot, kind, detail))


def auction_hub(results):
    hub = getattr(results, 'auction_hub', None)
    if hub is None:
        hub = results.auction_hub = AuctionHubRun(results)
    return hub


def bazaar_cli(site):
    """the php CLI of the bots' door to the bazaar (website plugins/chaos/bazaar_testers.php) and why it cannot run, else None"""
    path = os.path.join(site or '', 'plugins', 'chaos', 'bazaar_testers.php')
    if not site or not os.path.isfile(os.path.join(site, 'config.local.php')):
        return None, 'no config.local.php in %s (--site, or CHAOS_SITE_DIR)' % (site or '?')
    if not os.path.isfile(path):
        return None, 'no plugins/chaos/bazaar_testers.php in %s (install the website again)' % site
    if shutil.which('php') is None:
        return None, 'no php CLI on the server'
    return path, None


def bazaar_call(path, site, server_dir, req):
    """one request to bazaar_testers.php (closed test mode and tester rows only, by name): its JSON answer, or {'ok': False, 'error'}"""
    try:
        out = subprocess.run(['php', path, '--site', site, '--server-dir', server_dir or ''], input=json.dumps(req), capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return {'ok': False, 'error': str(e)[:120]}
    for line in reversed((out.stdout or '').strip().splitlines()):
        try:
            v = json.loads(line)
        except ValueError:
            continue
        return v if isinstance(v, dict) else {'ok': False, 'error': 'not an object'}
    return {'ok': False, 'error': ((out.stderr or '').strip() or 'no answer')[:120]}


def spare_entries(names, classes, server_dir):
    """O815: the throwaway bazaar accounts of the ring, one spare character each ("Tester Xxx" from Tester Zzz down, level
    tester_auction.SPARE_LEVEL, the class of its ring bot, in a temple): [{'account', 'password', 'name', ...}] for setup_statements"""
    data = os.path.join(server_dir, 'data')
    vocs = LT.parse_vocations(LT.read_text(os.path.join(data, 'XML', 'vocations.xml')))
    world = TWW.load_world(server_dir)   # O985: a generated world's temples, not the base map's marks
    temples = TWW.world_marks(world)[0] if world is not None else \
        [m[1:] for m in LT.poi_marks(LT.read_text(os.path.join(data, 'chaos_poi.lua'))) if m[0] == 'temple']
    out = []
    for k, (name, cls) in enumerate(zip(names, classes)):
        if cls not in vocs or not temples or not safe_name(name):
            return []
        hp, mana, ml, skill = LT.class_stats(cls, TA.SPARE_LEVEL, vocs[cls])
        out.append({'account': new_account_name(), 'password': secrets.token_urlsafe(18), 'name': name, 'class': cls,
                    'vocation': vocs[cls]['id'], 'level': TA.SPARE_LEVEL, 'hp': hp, 'mana': mana, 'ml': ml, 'skill': skill, 'town': 1,
                    'pos': list(temples[k % len(temples)]), 'cap': 17970 + (TA.SPARE_LEVEL - 8) * int(vocs[cls].get('cap', 20))})
    return out


def spare_statements(entries, iterations=120000):
    """the INSERTs of the spares: as setup's, with lastlogin 0 (a character never in game: its first login is a player's first login,
    the beta's starter coins come to its account then while the beta is on)"""
    st = setup_statements(entries, lambda e: pbkdf2_hash(e['password'], iterations))
    return [s.replace('UNIX_TIMESTAMP() - 86400', '0') for s in st]


class ProbeBot(LT.Bot):
    """O815: one login of a spare character by a tester account (the lock, the seller after the sale, the buyer): the character list,
    then the game for tester_auction.LOCK_READ seconds; the connection closes (the spare stands in a temple, a protection zone: it leaves
    at once). Its own source address (127.2.x.y) so the probes never share the bots' addresses"""

    def __init__(self, k, args, n_rsa, account, password, name):
        self.index = k
        self.account, self.password, self.name = account, password, name
        self.args, self.n, self.stats = args, n_rsa, {'no_challenge': 0}
        self.source = '127.2.%d.%d' % (1 + k // 250, 1 + k % 250) if args.host.startswith('127.') else None
        self.conn = None
        self.alive = False
        self.stage = 'start'
        self.cid = 0
        self.guard_wait = 0
        self.abort_at = None

    async def charlist(self):
        c = await self.open(self.args.port)
        c.key = self.key()
        rsa1 = b'\x00' + struct.pack('<4I', *c.key) + LT.string(self.account) + LT.string(self.password)
        rsa2 = b'\x00' + LT.string('') + b'\x00'
        body = (b'\x01' + struct.pack('<HHI', LT.OS_OTCLIENT_LINUX, LT.VERSION, self.args.client_id) + struct.pack('<3I', 0, 0, 0)
                + b'\x00' + LT.rsa_block(rsa1, self.n) + LT.rsa_block(rsa2, self.n))
        c.send_raw(body)
        await c.w.drain()
        msg = c.decrypt(await asyncio.wait_for(c.read_message(), 15))
        c.w.close()
        return TA.parse_charlist(msg)

    async def probe(self, enter=True):
        """{'result': 'in' | 'refused' | 'error' | 'listed' | 'not listed', 'text', 'names', 'listed'}"""
        try:
            cl = await self.charlist()
        except Exception as e:  # noqa: BLE001 - a probe reports, it never breaks the run
            return {'result': 'error', 'text': LT.failure_reason('the character list', e), 'names': None, 'listed': None}
        if cl['error']:
            return {'result': 'refused', 'text': cl['error'], 'names': None, 'listed': None}
        out = {'names': cl['names'], 'listed': self.name in cl['names']}
        if not enter or not out['listed']:
            out.update(result='listed' if out['listed'] else 'not listed', text='')
            return out
        if not cl['session'] or not cl['world']:
            out.update(result='error', text='no session key / world in the login answer')
            return out
        c = None
        try:
            c = await self.enter_game(cl['session'], cl['world'])
            end = time.monotonic() + TA.LOCK_READ
            out.update(result='in', text='in game for %d s' % TA.LOCK_READ)
            while time.monotonic() < end:
                try:
                    plain = c.decrypt(await asyncio.wait_for(c.read_message(), max(0.1, end - time.monotonic())))
                except asyncio.TimeoutError:
                    break
                text = LT.disconnect_text(plain)
                if text:
                    out.update(result='refused', text=text)
                    break
        except Exception as e:  # noqa: BLE001
            text = str(e)
            out.update(result='refused' if text.startswith('game refused') else 'error', text=text[:120])
        finally:
            if c is not None:
                try:
                    c.w.close()
                except Exception:  # noqa: BLE001
                    pass
        return out


class TesterBot(LT.Bot):
    back_at = None  # O990: a bot built without __init__ (tester_scenarios_test) has no flee rest
    def __init__(self, index, entry, args, n_rsa, results, spells):
        self.index = index
        self.account, self.password, self.name = entry['account'], entry['password'], entry['name']
        self.level = entry.get('level', 1)
        self.story_act = int(entry.get('story_act') or 0)   # setup --story-act N: the story walk begins at act N
        self.story_gold = int(entry.get('balance') or 0)   # the bank gold setup gave it with that act (the report's test gold)
        self.cls = entry.get('class', '?')
        self.args, self.n, self.results = args, n_rsa, results
        self.stats = {'no_challenge': 0}
        self.source = '127.1.%d.%d' % (1 + index // 250, 1 + index % 250) if args.host.startswith('127.') else None
        self.conn = None
        self.alive = False
        self.stage = 'start'
        self.cid = 0
        self.guard_wait = 0
        self.abort_at = None
        self.invited_by = []
        self.rotation = spells['rotation']
        self.all_spells = spells.get('all') or []   # O655: every spell of the class at its level (the support and learned-spell checks)
        self.heal = spells['heal']
        self.shield = TC.shield_spell(self.all_spells)   # O983: Ward of the Mind of the Mystic, Ranger and Necromancer lines, kept up in every fight
        self.vocation = entry.get('vocation')   # O665: the rotation is rebuilt for the level the character really has (refresh_rotation)
        self.rotation_level = self.level
        self.ready = {}
        self.sched = TC.Scheduler(index)
        self.last = 'login'
        self.health = 100
        self.mana, self.mana_max = None, None   # O663: from the player stats packet (0xA0), None until one is seen
        self.health_at = None  # monotonic time of the last health update of its own creature (None: none seen yet)
        self.deaths_at = []  # monotonic times of its deaths (TC.death_rest)
        self.deaths_total = 0   # every death of the run: deaths_at keeps the last 20 only
        self.helper = {}
        self.helper_seq = 0   # the number of the newest numbered helper command: "!tester <cmd> #N" (O579)
        self.shop = None
        self.kills = []
        self.chunks = {}
        self.tap = None        # O678: a TC.WorldTap while a check reads the effects and items of the map around a loot burst
        self.msgs = []         # O678: the last extended messages of the loot windows: (seconds, opcode name, action, data)
        self.died = False
        self.after_death = False
        self.fails = 0
        self.pending = {}  # 'heal_spell' / 'potion' -> until when a health rise counts it as ok
        self.back_at = None  # after a flee: when to go back to the hunt
        self.equip_refused = set()  # item ids the server refused to wear (a class or level rule): not tried again (O584)
        self.jams = 0  # keep rounds in a row that ended with a jammed bag
        self.hunt_since = None  # when the bot came to its hunt spot (login, `!tester hunt`); None: away from it (O584)
        self.last_progress = None  # the last experience or loot message (TC.hunt_outcome)
        self.last_move = None  # O689: (helper move 'hunt' / 'town', monotonic time) of the last answer, for the death line
        self.flee_check = None  # (when to judge it, health at the flee) of the flee under way (TC.flee_outcome)
        self.flee_cmd = None    # O977: the helper command of a flee a check sets (None: `town`, the temple); `paths camp` while a path runs
        self.flee_log = []      # O977: (monotonic time, health percent, helper command) of each flee, the checks read it
        self.npc_spoke = False
        self.nothing_to_sell = False
        self.buy_too_soon = False   # TC.paced_buy
        self.walk_until = 0.0  # until when a blind walk is the likely cause of a "not possible"
        self.room_fails = 0  # "not enough room" since the bag was last emptied (helper "bag")
        self.room_fails_total = 0   # every one of the run: room_fails is reset when the bag is kept (the story report's room_fails)
        self.bag_at = -999.0  # when the bag was last looked at
        self.bag_report = {}  # the newest `!tester bag` answer
        self.waiters = []  # (opcode, {actions}, future): requests of the keystone scenario waiting for their answer
        self.last_ext = {}  # O686 phase 8b: (opcode, action) -> the data of the newest extended message of that kind (a check reads the messages a request sent after the first)
        self.modals = []   # O655: the modal windows the server opened (parse_modal), the newest last
        self.recent_n = 0
        self.recent = []   # O655: the last server text lines (a check reads what a cast or a word was answered with)
        self.helper_buf = None   # O821: a long helper answer the server split, joined again (tester_core.helper_join)
        self.class_index = 0  # this bot's place among the bots of its class (the keystone scenario starts there)
        self.keytest_done = False
        self.keytest_flushed = False
        self.stay = False  # the keystone scenario keeps the bot in the temple: no walk back to the hunt
        self.keytest = None  # the KeyTest of this bot: it goes on after a death and a new login (O249)
        self.checks = None  # the CheckRun of this bot (O110): it goes on after a death and a new login
        self.checks_done = False
        self.checks_flushed = False
        self.in_raid = False  # inside the testers' raid (O588): the engine catches a lethal hit there, no flight to the temple
        self.held = False  # O992: a check holds the bot (raid_mode): io.go('hunt') keeps stay (TC.check_stay)
        self.drag_quiet = False  # O990: a check drags a piece onto the paper doll: no mana potion or shield cast takes the engine's next action
        self.fight_tg, self.trail, self.foes_ask, self.foes_at = FT.Targeting(), [], 0.0, 0.0   # O1053: target hold, own trail, the foes answer
        self.nav_bl, self.nav_stats = NV.Blacklist(), NV.NavStats()   # O1053: ways that did not move this bot; its navigation counters
        self.rotation_paused = False  # O686 phase 8: keep_alive casts no attack spell while a check casts a pair itself (heals and potions go on)
        self.heal_at = TC.HEAL_AT  # O681: health percent under which the bot casts its heal spell / drinks a potion (a boss fight sets it higher; O800: 70 / 50)
        self.health_hist = []  # O800: (monotonic time, health percent) of the last seconds (TC.flee_due measures the fall)
        self.trouble = []  # O800: monotonic times of the bot's deaths and flees (TC.step_down_due: two in a row, an easier hunt)
        self.rest_since = None  # O800: when the flee or the death began the rest in the temple (TC.back_due)
        self.logout_town = False  # O800: the relog logged out in the temple: the next login is there, not at the hunt
        self.walk_refused = 0  # O800: blind-step refusals so far (a path walk stops and asks again after one)
        self.heal_first = 0  # O684: health percent under which the bot casts no attack while its heal spell or its potion is ready (a pinnacle fight: 40)
        self.tally = {}  # O695: what the bot cast and what the server refused, by kind (tally_count); a boss fight reads the difference of two snapshots
        self.mana_low = None  # O695: the lowest mana percent seen since the last tally reset
        self.live_pos_at = 0.0  # O727: monotonic time of the last position the live map got (a helper answer that carries `pos`)
        self.live_poll_at = 0.0
        # O803: a walking run (the default; --teleports is the run of before): the bot's personality, its needs' clock, its stands
        self.persona = TE.personality(index)
        self.done_at = {}
        self.idle_watch = TE.IdleWatch() if self.walking() else None

    # ---------------------------------------------------------------- sessions until the end
    async def run(self, clock):
        pause = 3
        while time.monotonic() < clock['until'] and not clock['stop']:
            entered = await self.session(clock)
            if clock['stop'] or time.monotonic() >= clock['until']:
                break
            if entered:
                pause = 3
            else:
                pause = min(120, pause * 2)  # the server is down or restarting: try again, slower each time
            await asyncio.sleep(pause * (0.5 + random.random()))

    def own_purse(self, data):
        """O1308: the helper's balance and ledger of one moment; the last one is the report's. O1311: once own_last asked, only the answer with its number
        counts: a periodic one still under way is of before, and comes neither as the last read nor over it"""
        ask = getattr(self, 'purse_ask', None)
        if ask is not None and not (isinstance(data, dict) and data.get('seq') == ask):
            return
        TWW.own_told(self, data)
        pots, tally, now = (self.helper.get('info') or {}).get('potions') or {}, getattr(self, 'tally', None) or {}, time.monotonic()
        if ask is None and self.conn and isinstance(data, dict) and now >= getattr(self, 'flask_at', 0) and any(
                (data.get(k) or 0) > 0 and (pots.get(line) in TWW.EVERFULL_CLIENT_IDS or not pots.get(line)) for k, line in (('hp', 'health'), ('mp', 'mana'))):
            # O1315: on the flask with potions in the bag: a gift, loot. They are drunk first, as own_flask does after a purchase
            self.own_read = data.get('hp') or 0, data.get('mp') or 0, tally.get('potion:health', 0), tally.get('potion:mana', 0)
            self.flask_at = now + OWN_PURSE_EVERY
            self.say('!tester info')
        self.purse_told = ask
        self.own_final = ask is not None and not data.get('err')
        self.own_unique(data.get('first'))

    def own_unique(self, first):
        """O1308: one console line when the first unique came at its kill; with --need-unique a bot whose kill came and whose hand does not hold it stops the run"""
        told = None if getattr(self, 'unique_said', False) else TWW.unique_line(self.name, self.cls, first)
        if told is None:
            return
        self.unique_said = True
        print(told[0], flush=True)
        self.results.log(self, 'do', TWW.unique_text(first))
        if not told[1] and getattr(self.args, 'need_unique', False):
            self.results.d['no_unique'] = self.results.d.get('no_unique', 0) + 1
            if getattr(self, 'clock', None) is not None:
                self.clock['stop'] = True

    async def own_last(self):
        """O1308: the last read of the run, just before the logout"""
        self.helper_seq = getattr(self, 'helper_seq', 0) + 1
        self.purse_ask, self.purse_told, self.own_final = self.helper_seq, None, False   # O1311: without own_final the run does not pass
        try:
            self.say('!tester purse #%d' % self.purse_ask)
            for _ in range(round(OWN_LAST_WAIT * 10)):
                if self.purse_told == self.purse_ask or not self.alive:
                    break
                await asyncio.sleep(0.1)
        except (ConnectionError, OSError):
            pass
        self.results.log(self, 'do', 'last purse read asked as #%d: %s' % (self.purse_ask, 'answer #%d%s' % (
            self.purse_told, '' if self.own_final else ', an error') if self.purse_told == self.purse_ask else 'no answer with that number'))

    def own_flee(self, why, now):
        """O1311: the one switch of the last-resort flee on its own gold (TWW.OWN_FLEE): 'act', it goes and is counted; 'note', it is written down every 30 s
        at most and the bot fights on, retreats and drinks. -> the reason, or None when it stays"""
        if self.in_raid or (self.back_at and not self.stay):
            return None
        if self.ready.get('flee', 0) > now:
            self.own_skipped = getattr(self, 'own_skipped', 0) + (TWW.OWN_FLEE[0] == 'note')   # O1315: beats that said go within the 30 s of a note
            return None
        if TWW.OWN_FLEE[0] != 'note':
            self.own_flees = getattr(self, 'own_flees', 0) + 1
            return why
        self.own_noted = getattr(self, 'own_noted', 0) + 1
        self.ready['flee'] = now + 30
        self.results.log(self, 'do', 'last-resort flee noted, not done, at %d %% health%s (%s; %s)' % (
            self.health, ' at %s,%s,%s' % tuple(self.last_pos) if getattr(self, 'last_pos', None) else '', why, TC.flee_numbers(self, now, TWW.health_potions_left(self))))
        return None

    def low_watch(self, now, lost=False, dead=False):
        """O1315: TC.low_push for this bot, a line when a stay under FLEE_AT percent ended"""
        self.low_rec, line = TC.low_push(self.low_rec, now, self.health, lost, dead)
        if line:
            self.results.log(self, 'do', line)

    def own_flask(self, now):
        """O1308: the helper names the potion to drink, the bought one while the bag holds any, else the Everfull: asked again when a line runs out"""
        lf = (getattr(self.args, 'ops', None) or {}).get('lootfilter')
        if TWW.OWN_LOOT[0] and lf and self.conn and not getattr(self, 'own_filter', False):   # the loot filter's window of a player who sells its loot; the character keeps it
            self.own_filter = True
            self.conn.send(b'\x32' + bytes([lf]) + LT.string(json.dumps(TWW.OWN_FILTER)))
        if now >= getattr(self, 'purse_at', 0):   # a run cut short still has a read of its last seconds
            self.purse_at = now + OWN_PURSE_EVERY
            self.say('!tester purse')
        read, tally = getattr(self, 'own_read', None), getattr(self, 'tally', None) or {}
        pots = (self.helper.get('info') or {}).get('potions') or {}
        if read and now >= getattr(self, 'flask_at', 0) and any(
                read[i] - (tally.get('potion:' + line, 0) - read[i + 2]) <= 0 and pots.get(line) not in TWW.EVERFULL_CLIENT_IDS
                for i, line in enumerate(('health', 'mana'))):
            self.flask_at = now + 5
            self.say('!tester info')

    def login_told(self, data=None):
        """O1303: one line on the console at the bot's first login: name, class, level, the weapon in the hand, whether it is the expected unique.
        With --need-unique a bot without it stops the run (run() ends with NO_UNIQUE_EXIT); with --need-kit (O1307, Acts II to VI) one that does
        not wear every piece of its act's set. `data` the helper's info, None when none came"""
        if getattr(self, 'login_said', False):
            return
        self.login_said = True
        self.start_set = (data or {}).get('set')   # O1307: for the report
        line, good = TWW.login_line(self.name, self.cls, self.level, (data or {}).get('hand'), ((data or {}).get('supply') or {}).get('weapon'),
                                    getattr(self.args, 'need_unique', False), (data or {}).get('set'), getattr(self.args, 'need_kit', False))
        print(line, flush=True)
        if not good:
            self.results.d['no_unique'] = self.results.d.get('no_unique', 0) + 1
            if getattr(self, 'clock', None) is not None:
                self.clock['stop'] = True

    async def login_wait(self):
        """O1303: a bot in the game whose helper never answers has no proof of its weapon either"""
        await asyncio.sleep(LOGIN_TOLD_WAIT)
        self.login_told()

    async def session(self, clock):
        try:
            session, world = await self.login_server()
            self.conn = await self.enter_game(session, world)
        except Exception as e:  # noqa: BLE001 - every failure is a result of the test
            self.fails += 1
            if self.fails > 1:
                self.results.d['reconnects'] += 1
            reason = LT.failure_reason(self.stage, e)
            self.results.log(self, 'login', 'failed: %s' % reason)
            if not reason.startswith('timeout') and 'Connection' not in reason:
                self.results.count('kicks', 'login: ' + reason, self)
            return False
        self.results.d['logins'] += 1
        self.logins_n = getattr(self, 'logins_n', 0) + 1   # O816: a relog inside a Gambler window (tester_wager.StockWatch)
        self.live_set(cls=self.cls, level=self.level)
        self.results.log(self, 'login', 'in game')
        self.alive, self.died, self.health, self.health_at = True, False, 100, None
        self.mana, self.mana_max = None, None
        self.purse_ask, self.own_final = None, False   # O1311: the bot goes on: its last read is still to come
        self.ready.pop('shield', None)   # O983: a new login has no mana shield up: it is cast again at once
        self.hunt_since, self.flee_check = time.monotonic(), None  # the login spot is the hunt spot
        self.health_hist = []
        self.mana_hist, self.hits, self.cures, self.pool_hist, self.shield_lapsed = [], [], [], [], False   # O1010: a new login, a new fight record
        self.clock = clock
        if getattr(self, 'idle_watch', None) is not None:
            self.idle_watch.reset(time.monotonic())   # O803: the login is no stand
        if not TC.login_at_hunt(self.after_death, self.logout_town):
            self.hunt_since = None  # O800: it wakes in the temple: no hunt is judged there (the rest counted as "no experience in 90 s")
        ONLINE[self.cid] = self
        reader = asyncio.ensure_future(self.drain())
        guard = asyncio.ensure_future(self.guard())
        told = asyncio.ensure_future(self.login_wait()) if (getattr(self.args, 'need_unique', False) or getattr(self.args, 'need_kit', False)) and not getattr(self, 'login_said', False) else None
        self.conn.send(b'\xA0\x01\x01\x01\x00')  # offensive, chase on, secure mode on (never a player)
        self.say('!tester info')
        if self.checks_stay() or self.video():   # O660: the checks run from the temple, not from a hunt spot of a bot with no gear; O689: the video run never hunts
            self.stay = True
            if not self.walking() and not getattr(self, 'rift_attempt', None):   # a revived tester stays in the rift
                self.say('!tester town')
        if getattr(self, 'rift_attempt', None):
            self.after_death = False
            self.in_raid = self.stay = self.held = True
            self.back_at = self.rest_since = None
        elif self.after_death:  # a dead tester wakes in the temple and rests there before it goes back to its hunt
            self.after_death = False
            rest = TC.death_rest(self.deaths_at, time.monotonic())
            self.back_at = time.monotonic() + rest
            self.rest_since = time.monotonic()
            self.results.log(self, 'do', 'rests %d s in the temple after %d deaths' % (
                rest, len([t for t in self.deaths_at if time.monotonic() - t <= TC.DEATH_WINDOW])))
        elif self.logout_town and not self.stay and not self.video():
            self.back_at, self.rest_since = time.monotonic() + 3.0, None  # O800: the relog was in the temple: back to the hunt
        self.logout_town = False
        if self.walking():   # O804: the session's channels start closed; the channel list names the trade channel
            self.chan_open, self.chan_asked, self.chan_failed, self.channels = set(), {}, set(), None
            if self.talker is not None:
                self.talker.queue = []
            self.conn.send(SOC.PKT_CHANNELS)
            self.guild_login()   # O808: the guild channel of a member
            if self.deaths_at and time.monotonic() - self.deaths_at[-1] < 120:
                self.say_after_login = (time.monotonic() + 3.0 + 5.0 * self.rng().random(), 'death')   # "morri kkk"
            self.style_login()   # O812: the relog check of its look comes with the first look at the wardrobe
        if self.args.after_login:
            self.say(self.args.after_login)
        try:
            await self.act(clock)
            if TWW.OWN_GOLD[0] and self.alive and not self.died:
                await self.own_last()
        finally:
            ONLINE.pop(self.cid, None)
            if self.walking():   # O804: a logout leaves the party; the engine passes the lead to the first member
                res, new = self.hub().parties.left(self.name, time.monotonic(), 'logout')
                if res == 'handover':
                    self.results.log(self, 'party', 'logged out; %s leads the party now' % new)
                self.thub().drop(self.name, time.monotonic(), 'logged out')   # O805: its open deal ends
            if getattr(self, 'idle_watch', None) is not None and self.walking():
                TE.merge_stand(self.world(), self.idle_watch)   # O803: the stands of this session into the report
            for kind in list(self.pending):   # O802: the session ended (relog, kick) before the heal could be seen
                self.settle(kind, 'expected')
            reader.cancel()
            guard.cancel()
            if told is not None:
                told.cancel()
            if self.alive:
                try:
                    self.conn.send(b'\x14')
                    await self.conn.w.drain()
                except Exception:  # noqa: BLE001
                    pass
            self.conn.w.close()
            self.alive = False
        return True

    def say(self, text, kind=1):
        self.conn.send(b'\x96' + bytes([kind]) + LT.string(text))

    pending_n = None   # O802: the defaults of a bare test double
    acted = None

    def mark_act(self, label):
        """O802: the last action the bot sent that the engine may answer with "Sorry, not possible." (a use, a potion, a cast, a move)"""
        self.acted = (label[:40], time.monotonic())
        self.moved()
    last_potion = None

    def pend(self, kind, now):
        """O802: one more try of the heal spell or the potion waits for its proof. The old setdefault kept one entry per kind, so a
        potion drunk 1.1 s after the last (HEAL_SEEN is 3 s) was tried and never judged: about 15000 of 51818 in the 4 h run of
        2026-11-29. The count is judged with the entry; the deadline moves to the newest try"""
        if getattr(self, 'pending_n', None) is None:
            self.pending_n = {}
        self.pending_n[kind] = (self.pending_n.get(kind, 0) if kind in self.pending else 0) + 1
        self.pending[kind] = now + HEAL_SEEN

    def settle(self, kind, outcome, n=None):
        """O802: the tries of `kind` still waiting judged `outcome` (all of them, or `n`)"""
        counts = getattr(self, 'pending_n', None) or {}
        waiting = counts.get(kind, 1) if kind in self.pending else 0
        n = waiting if n is None else min(n, waiting)
        for _ in range(n):
            self.results.behaviour(kind, outcome, self)
        if waiting - n <= 0:
            self.pending.pop(kind, None)
            counts.pop(kind, None)
        else:
            counts[kind] = waiting - n

    # ---------------------------------------------------------------- the live map (O727)
    def live_set(self, **fields):
        live = self.results.live
        if live is not None:
            live.set(self.name, **fields)

    def live_seen(self, data):
        """a helper answer: its `pos` and `level` are where the bot is now (the staff map's marker)"""
        live = self.results.live
        if not isinstance(data, dict):
            return
        p = BL.pos_list(data.get('pos'))
        if p:
            if TC.teleported(getattr(self, 'last_pos', None), p):
                self.jumps = getattr(self, 'jumps', 0) + 1   # O1324: the stair it came by is no way back from here
                self.look_from = time.monotonic()
            if getattr(self, 'last_pos', None) != tuple(p):
                self.moved()   # O803: the bot stands elsewhere: it moved (a step, the engine's chase)
            self.last_pos = tuple(p)
            FT.push_trail(self.trail, p)   # O1053: the backtrack of a kite
            if self.walking():
                TE.cover(self.world(), p)   # O803: the cells and regions the bots stood in (the report's "Map coverage")
                self.style_pos(p)   # O812: the walk time per tile on foot and mounted
        if live is None:
            return
        pos = BL.pos_list(data.get('pos'))
        if pos:
            self.live_pos_at = time.monotonic()
            live.set(self.name, pos=pos)
        if isinstance(data.get('level'), int):
            live.set(self.name, level=data['level'])

    def live_poll(self, now):
        """a bot whose position the live map has not had for LIVE_POLL seconds asks the helper `info` (the journey bots get it from every look)"""
        if self.results.live is None or not self.cid or now - max(self.live_pos_at, self.live_poll_at) < LIVE_POLL:
            return
        self.live_poll_at = now
        self.say('!tester info')

    def live_check(self, key, todo):
        """the check about to run (tester_checks.CheckRun.live): the goal is the check, the plan the checks after it"""
        rest = [k for k in todo if k != key]
        self.live_set(goal='Check: %s' % key, why='system checks of the class %s: %d still to run, this one first' % (self.cls, len(todo)),
                      spot='', plan=['Check: %s' % k for k in rest])

    def live_goal(self, name, why=None, score=None):
        """the behaviour the scheduler picked is the bot's goal, with the reason the scheduler gives (a weighted pick); O803: a need the bot
        picked by its scores carries the reason of its score"""
        if self.results.live is None:
            return
        todo = self.checks.todo() if name == 'checks' and self.checks is not None else None
        party, said = None, None
        if why and self.walking():   # O804: the party and the last line on the staff map
            g = self.group()
            if g is not None:
                party = '%s of %d, leader %s' % ('leads a party' if g.leader == self.name else 'in a party', g.size(), g.leader)
            said = self.talker.last_line if self.talker is not None else None
        look = STY.view(self.style) if why and self.walking() else None   # O812: its mount and its look on the staff map
        chase = CDX.goal_words(self.codex_goal()) if why and self.walking() else None   # O813: the achievement it chases
        event = EV.live_words(self.events.get('cur')) if why and self.walking() and self.events else None   # O817: the event it plays
        bet = WG.live_words(self.wager_mem) if why and name == 'wager' else None   # O816: its tokens and Gambler gold on the staff map
        if why and self.walking() and self.daily_task():   # O818: the task of the day it works on
            chase = '; '.join(x for x in (chase, DLY.task_words(self.daily_task())) if x)
        quest = self.quest_live if why and name in ('quest', 'npc') else None   # O806: the quest step and the NPC in talk
        trade = None
        if why and self.walking():   # O805: the trade in progress on the staff map
            d = self.thub().deal_of(self.name)
            trade = '%s (%s)' % (d.label(), d.state) if d is not None else None
        guild = TG.live_words(self.ghub().reg, self.name) if why and self.walking() else None   # O808: guild and war on the staff map
        v = BL.decision_view(name, why, score, party=party, said=said, quest=quest, trade=trade, guild=guild, look=look, chase=chase, event=event) if why else BL.behaviour_view(name, todo)
        auction = self.ac_live if why and name == 'auction' else None   # O815: the auction or market step in progress
        v = BL.decision_view(name, why, score, party=party, said=said, quest=quest, trade=trade, guild=guild, look=look, chase=chase, auction=auction) if why else BL.behaviour_view(name, todo)
        v = BL.decision_view(name, why, score, party=party, said=said, quest=quest, trade=trade, guild=guild, look=look, chase=chase, bet=bet) if why else BL.behaviour_view(name, todo)
        self.live_set(cls=self.cls, level=self.level, goal=v['goal'], why=v['why'], spot='', plan=v['plan'])

    # ---------------------------------------------------------------- what the server sends
    async def drain(self):
        last = None
        try:
            while True:
                last = await self.conn.read_message()
                plain = self.conn.decrypt(last)
                if self.guard_wait:
                    nonce = LT.find_challenge(plain)
                    if nonce is not None:
                        self.send_guard_answer(self.conn, nonce)
                    elif time.monotonic() > self.guard_wait:
                        self.guard_wait = 0
                self.read(plain)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - the server closed the connection
            if self.alive:
                self.alive = False
                text = None
                try:
                    text = LT.disconnect_text(self.conn.decrypt(last)) if last else None
                except Exception:  # noqa: BLE001
                    pass
                if TH.bed_logout(self, time.monotonic(), text):
                    pass   # O807: the bed of the bot's own house logged it out (the engine's sleep): no kick
                elif not self.died:
                    self.results.count('kicks', text or 'connection closed without a message', self)

    def read(self, plain):
        if plain[:1] == b'\x28':  # the death window
            self.on_death()
            return
        if self.tap is not None:
            self.tap.feed(time.monotonic(), plain)
        if self.cid:
            for m in re.finditer(re.escape(b'\x8c' + struct.pack('<I', self.cid)) + rb'([\x00-\x64])', plain):
                before, self.health = self.health, m.group(1)[0]
                seen_at, self.health_at = self.health_at, time.monotonic()
                self.health_hist = TC.health_push(self.health_hist or [], self.health_at, self.health)   # O800: the fall the flee rule measures
                self.cures = TC.cure_push(self.cures, self.health_at, before if seen_at is not None else None, self.health, self.health_max)   # O1315
                self.pool_hist = TC.pool_push(self.pool_hist, self.health_at, self.health, self.health_max, self.mana)
                rule = TC.health_anomaly(before, self.health, False,
                                         None if seen_at is None else self.health_at - seen_at, seen_at is not None)
                if rule:
                    self.results.anomaly(rule, self, health_before=before)
                if self.health > before:
                    for kind in list(self.pending):  # the heal or the potion worked (every try still waiting: O802)
                        self.settle(kind, 'ok')
        if self.pending.get('potion') and getattr(self, 'last_potion', None) == 'health' and POTION_SOUND in plain \
                and TC.own_speech(plain, self.name, POTION_SOUND):
            # O802: the potion script says its sound as the drinker's own speech once the drink went through (potions.lua
            # who:say(cfg.sound)): under steady damage the health rise is hidden, the speech is not. The flasks are never
            # used up (O273), so no count drops to read
            self.settle('potion', 'ok')
        if self.shield_sent is not None and self.shield and TC.own_speech(plain, self.name, self.shield['words'].encode('latin-1')):
            # O983: the engine says a spell's words as the caster's speech only when the cast went through: the shield is up
            if getattr(self.args, 'only', '') == 'story' and getattr(self.args, 'foot_campaign', False):
                self.ready['shield'] = self.shield_sent + TC.STORY_SHIELD_REFRESH
            self.shield_sent = None
            self.shield_note('up')
            self.results.log(self, 'do', 'mana shield: up (the server said %s)' % self.shield['words'])
        if b'\xa0' in plain:   # O663: the mana of the stats packet, for the mana potion and the spells the bot can pay
            stats = TC.parse_stats_all(plain)
            if stats is not None:
                self.mana, self.mana_max, self.health_max = stats
                self.mana_hist = TC.mana_push(getattr(self, 'mana_hist', None), time.monotonic(), self.mana, self.mana_max)   # O1010
                self.pool_hist = TC.pool_push(self.pool_hist, time.monotonic(), self.health if self.health_at is not None else None, self.health_max, self.mana)
        if self.shop_npc and SPEAK_RE.search(plain) and self.shop_npc.encode('latin-1', 'replace') in plain:
            self.npc_spoke = True
        if self.shop_npc and any(t in plain for t in TC.BUY_TOO_SOON):
            self.buy_too_soon = True
        if self.shop_npc and b'carry nothing I buy' in plain:
            self.nothing_to_sell = True
        if self.shop_npc and b'\x7a' in plain:
            items = parse_shop(plain, self.shop_npc)
            if items is not None:
                self.shop = items
                if getattr(self, 'thub', None) is not None and self.walking():
                    self.thub().learn_shop(items)   # O805: the NPC prices the market prices lean on
            elif b'\x7a' + struct.pack('<H', len(self.shop_npc)) + self.shop_npc.encode('latin-1', 'replace') in plain:
                self.shop_unreadable = True   # O802: the window came but could not be read: its own line in the report
        if plain[:1] in (b'\x7d', b'\x7e', b'\x7f') and getattr(self, 'trade_read', None) is not None and self.walking():
            self.trade_read(plain)   # O805: the trade window of a deal between two bots
        if b'\xfa' in plain:
            self.modals.extend(parse_modal(plain, MODAL_IDS))
            del self.modals[:-8]
        if self.home_seen is not None and (b'\x6e' in plain or b'\x97' in plain):
            TH.seen(self.home_seen, plain)   # O807: the container a depot locker opens, the house's guest list window
        # O800: the texts first: a refusal the server sends with its answer in one tick ("You do not have room or capacity for any
        # coins." and then the bank's state) is in the bot's recent texts when the effect scenario judges that answer
        for text in TC.strings_of(plain):
            self.on_text(text)
        for op, text in extended_messages(plain):
            self.on_extended(op, text)
        if self.walking():
            try:
                self.social_read(plain)   # O804: lines of other testers, channels, the invite shield
                self.guild_read(plain)   # O808: guild channel lines, the bot's skull
            except (IndexError, struct.error, ValueError) as e:
                self.results.count('failures', 'talk: unreadable message (%s)' % type(e).__name__, self)
            if self.cid and b'\x90' in plain and self.pvp_hub().stats['enabled']:
                self.pvp_read(plain)   # O811: a skull or frag a PvP place should not give
            if (b'\x8e' in plain or b'\xc8' in plain) and self.walking():
                self.style_read(plain)   # O812: its own outfit (0x8E) and the outfit window (0xC8)
        if self.npc_listen is not None:
            self.quest_read(plain)   # O806: the answers and windows of the NPC the bot talks to

    shop_npc = None
    shop_unreadable = False
    # O807: the depot, the bank and houses (tester_home.py): what the errand watches for, the bot's house, a bank move asked, the last balance
    home_seen = None
    home_house = None
    home_reason = None
    home_bank = None
    bed_at = None
    # O800: the defaults of a bare test double (TesterBot.__new__) that never ran __init__
    health_hist = None
    trouble = None
    rest_since = None
    logout_town = False
    walk_refused = 0

    held = False   # O992: a check holds the bot (CheckIO.raid_mode); a bare test double has it off
    shield = None   # O983: the mana shield spell of the class (TC.shield_spell), None for a class without one
    shield_sent = None   # O983: the monotonic time of the last shield cast not yet confirmed by its words
    hit_at = None   # O1009: the monotonic time of the last damage line the bot took ("You lose N ... due to an attack by"): the fight signal
    health_max = None   # O1266: of the stats packet (TC.hard_hit)
    look_from = 0.0     # a look at the monsters from before this time was of another place (a flee, a teleport): TC.aimed_here
    cures = None        # O1315: what its health rose by, and when (TC.cure_push)
    pool_hist = None    # O1315: its health and mana together (TC.pool_push), the net loss of a mana shield bot
    low_since = None    # O1315: when its health went under the potion mark (TC.drink_first)
    low_rec = None      # O1315: its stays under 40 % health (TC.low_push)
    pack_rec = None     # O1266: TC.pack_push
    falling_back = False   # O1266: it steps back or rests after that (WalkIO.retreat_if_due), for TC.fight_push
    hits = None   # O1010: the damage lines of the last half minute (TC.hit_push): the flee line names who hit and how hard
    mana_hist = None   # O1010: (time, mana percent) of the last stats packets (TC.mana_push): the shield's fall the flee rule measures
    shield_lapsed = False   # O1010: the shield is let lapse (no mana potion, under TC.SHIELD_DROP): logged once until it is kept again
    last_fail = None

    def shield_note(self, kind):
        """O983: one more `kind` (cast / up / unheard / flee) in the run's mana shield table (results.d['shield'][bot], the report section)"""
        t = self.results.d.setdefault('shield', {}).setdefault(self.name, {})
        t[kind] = t.get(kind, 0) + 1

    def shield_on(self):
        """O983: True when the bot keeps a mana shield (its class has Ward of the Mind at its level)"""
        return bool(getattr(self, 'shield', None))

    def mana_role(self):
        """O1009: the bot's mana role (TC.mana_role: 'shield', 'caster', 'hybrid' or 'melee')"""
        return TC.mana_role(getattr(self, 'cls', None), self.shield_on())

    def in_fight(self, now):
        """O1009: a hit taken or the health falling within TC.FIGHT_WINDOW seconds"""
        return TC.in_fight(now, getattr(self, 'hit_at', None), self.health_hist, TC.FIGHT_WINDOW)

    def shield_mana_pct(self):
        """O983: the mana percent of a shield bot (its pool), None for any other bot or while the mana is not known"""
        if not self.shield_on() or self.mana is None or not self.mana_max:
            return None
        return 100 * self.mana // max(1, self.mana_max)

    def on_death(self):
        if self.died:
            return
        self.died = self.after_death = True
        if self.low_rec:
            self.low_watch(time.monotonic(), dead=True)
        self.held = False   # O992: a death ends the check's hold (raid_mode skips a dead bot); the check run again holds it again
        if isinstance(getattr(self, 'ready', None), dict):
            self.ready.pop('shield', None)   # O983: the death took the shield: it is cast again after the login
        self.flee_cmd = None   # O979: a death ends the bot's Wandering Path: the next flee is the temple's (live run 6: `paths camp` after the check)
        if self.flee_check:  # the flee did not save it
            self.flee_check = None
            self.results.behaviour('flee', 'failed', self)
            self.results.count('failures', 'flee: died within %d s of the flee' % TC.FLEE_LOOK, self)
        self.hunt_since = None
        for kind in list(self.pending):  # dead before the heal or the potion could work: the deaths have their section
            self.settle(kind, 'expected')
        self.deaths_at.append(time.monotonic())
        del self.deaths_at[:-20]
        self.deaths_total = getattr(self, 'deaths_total', 0) + 1
        self.codex_event('death')   # O813: its own count of deaths (the achievement counter `deaths`)
        if getattr(self, 'idle_watch', None) is not None:
            self.idle_watch.reset(time.monotonic())   # O803: a dead bot does not stand
        self.trouble = (self.trouble or []) + [time.monotonic()]   # O800: two in a row: an easier hunt
        del self.trouble[:-10]
        self.results.d['deaths'] += 1
        self.results.log(self, 'DEATH', 'died while %s%s%s' % (self.last, self.death_facts(), self.story_death()))
        if self.walking() and getattr(self, 'results', None) is not None:
            self.pvp_death()   # O811: nobody dies in a PvP place
        age = None if self.health_at is None else time.monotonic() - self.health_at
        rule = TC.health_anomaly(self.health, 0, True, age, self.health_at is not None)
        if rule:
            self.results.anomaly(rule, self, health_before=self.health)

    def story_death(self):
        """a story bot's death into its state (`death_log`, run.json and the report); -> the log line's part, '' in any other run.
        The server's record comes just before the death; one that comes late fills the same entry (story_death_late)"""
        mine = (WORLDWALK.get('foot') or {}).get(self.name)
        if mine is None or getattr(self.args, 'only', None) != 'story':
            return ''
        now = time.monotonic()
        got = getattr(self, 'death_rec', None)
        rec = got[1] if got and now - got[0] <= DEATH_REC_FRESH else None
        self.death_rec = None
        foes = self.helper.get('foes') if now - self.foes_at <= FOES_FRESH else None
        foes = [f for f in foes.get('foes') or () if isinstance(f, dict)] if isinstance(foes, dict) and not foes.get('err') else None
        by = {}
        for t, n, who in getattr(self, 'hits', None) or []:
            if now - t <= TC.HIT_WINDOW:
                row = by.setdefault(who, [who, 0, 0])
                row[1], row[2] = row[1] + 1, row[2] + n
        view = {'target': mine['state'].get('current'), 'level': self.level, 'pos': list(getattr(self, 'last_pos', None) or ()) or None,
                'healthPct': self.health, 'mana': self.mana, 'maxMana': self.mana_max, 'worn': None, 'potions': None,
                'near': None if foes is None else sum(1 for f in foes if (f.get('dist') or 0) <= TC.STORY_NEAR),
                'onMe': None if foes is None else sum(1 for f in foes if f.get('onMe')), 'foes': None if foes is None else len(foes),
                'by': sorted(by.values(), key=lambda r: (-r[2], r[0]))}
        entry = TC.death_entry(rec, view)
        log = mine['state'].setdefault('death_log', [])
        log.append(entry)
        del log[:-DEATH_LOG_KEEP]
        self.death_open = None if rec else (now, entry)
        return '; ' + TC.death_line(entry)

    def story_death_late(self, data):
        """the server's record of a death the bot already wrote down"""
        opened, self.death_open = getattr(self, 'death_open', None), None
        if not opened or time.monotonic() - opened[0] > DEATH_REC_FRESH:
            self.death_rec = (time.monotonic(), data)
            return
        opened[1].update(TC.death_entry(data, dict(opened[1])))
        self.results.log(self, 'do', 'death record: ' + TC.death_line(opened[1]))

    def death_facts(self):
        """O689: what the server said before the death, for the activity log: the attackers named in the last damage lines ("You lose 812 hitpoints due to an
        attack by a Dragon."), the last other lines about damage or death, the last helper move (hunt / town) and how long ago. The second video run lost a
        level 1900 bot about a hundred times with only "died while town" to show for it: that name is the last behaviour started, not the place"""
        facts = TC.death_facts(self.recent, self.last_move, time.monotonic())
        return '; ' + facts if facts else ''

    def on_text(self, text):
        self.helper_buf, text = TC.helper_join(getattr(self, 'helper_buf', None), text)   # O821: a split helper answer
        if text is None:
            return
        bar = TC.cast_bar(text)   # O665: the cast bar of the bot's own cast-time spell
        if bar:
            self.cast_until = time.monotonic() + bar[1] / 1000.0 + TC.CAST_SLOP if bar[0] == 'start' else 0.0
        self.recent.append(text)
        self.recent_n += 1
        for sink in getattr(self, 'text_sinks', None) or ():   # F1: a cast's lines, every one (heard_since)
            sink.append(text)
        if TC.HIT_RE.search(text):
            self.hit_at = time.monotonic()   # O1009: a hit taken, the fight the mana rules ask for
            self.hits = TC.hit_push(getattr(self, 'hits', None), self.hit_at, text)   # O1010: who and how hard, for the flee line
            if self.hits and self.hits[-1][0] == self.hit_at and TC.HIT_RE.search(str(text)):   # O1300: by monster (TWW.kinds_now)
                hurt = self.__dict__.setdefault('hurt_by', {})
                hurt[self.hits[-1][2].lower()] = hurt.get(self.hits[-1][2].lower(), 0) + self.hits[-1][1]
        del self.recent[:-60]
        kind, detail = TC.classify(text)
        if self.grun is not None and kind != 'helper':
            self.group_text(kind, detail, text)   # O809: the experience, loot, rewards and attackers of a group run
        if kind != 'helper' and self.walking():
            f = TE.text_finding(text)   # O803: a Lua value or a placeholder in a text of the server
            if f:
                TE.add_finding(self.world(), f[0], getattr(self, 'last_pos', None), f[1], self.name)
            self.social_text(text)   # O804: an invite that reached the bot, a line the server refused
            self.trade_text_seen(text)   # O805: a trade request, a cancelled window, a market sale line
            self.event_heard(text, kind, 'text')   # O817: an event line (broadcast), a reward line
        if kind == 'helper':
            hk, data = detail
            seq = data.get('seq') if isinstance(data, dict) else None
            # Login and stack-change info can be unsolicited. A numbered info
            # reply must not rewind a newer refresh, even after a tile request.
            newest = getattr(self, 'info_seq', 0) if hk == 'info' else self.helper_seq
            if isinstance(seq, int) and seq < newest and not (hk == 'purse' and seq == getattr(self, 'purse_ask', None)):
                # the answer to a command the bot stopped waiting for (a busy server): it is not the answer to the newer
                # command of the same kind (live run 2026-11-15: a late "chest none" read as the new chest's state)
                self.results.helper_answer('late')
                return
            self.helper[hk] = data
            if hk == 'purse':
                self.own_purse(data)
            elif hk == 'count' and TWW.OWN_GOLD[0] and isinstance(data.get('purse'), dict):
                self.own_unique(data['purse'].get('first'))
            if hk in ('town', 'camp'):
                self.look_from = time.monotonic()   # it stands there now; the answers come in order, so a later look is of here
            if hk == 'foes':
                self.foes_at = time.monotonic()   # O1053
                self.fight_log = TC.fight_push(getattr(self, 'fight_log', None), self.foes_at, data, self.falling_back)   # O1266
                if isinstance(data.get('stock'), dict):
                    self.stock_seen = data['stock']   # the last one is what it held when the run ended, whatever ended it
            elif hk == 'death':
                self.story_death_late(data)   # sent only to the campaign's story bots (tester_helper.lua H.storyWalk)
            # Potion ids can still be useful when a newer step has already
            # superseded the position in this numbered info reply.
            if not (hk == 'info' and isinstance(seq, int) and seq < self.helper_seq):
                self.live_seen(data)
            if hk in ('hunt', 'town') and not data.get('err'):
                self.last_move = (hk, time.monotonic())   # O689: for the death line
            if hk == 'hunt' and not data.get('err') and not data.get('where'):   # O803: `hunt where` only reads the spot
                self.hunt_since = time.monotonic()
            elif hk == 'town':
                self.hunt_since = None
            if hk == 'info':
                if isinstance(data.get('supply'), dict):
                    if getattr(self, 'supply', None) is None and isinstance(data['supply'].get('weapon'), dict):
                        self.results.log(self, 'do', TWW.start_weapon_text(data['supply']['weapon'], getattr(self.args, 'checks_weapons', None)))
                    self.supply = data['supply']   # what the helper gave a story bot at its first login (the report's test gold)
                self.level = data.get('level', self.level)
                self.follow_vocation(data.get('voc'))   # O685: an ascension in the run changes the class
                self.refresh_rotation()   # O665: state.json holds the level of the setup; deaths and levelling moved the real one
                cid = data.get('cid')
                if isinstance(cid, int) and cid > 0 and cid != self.cid:
                    # the login answer may come after other messages (the client guard's challenge first): without
                    # its own creature id a bot tracks no health, uses no potion and is no party or pm partner
                    ONLINE.pop(self.cid, None)
                    self.cid = cid
                    ONLINE[cid] = self
                self.login_told(data)   # O1303
            if hk == 'error':
                self.results.count('failures', 'helper: ' + str(data.get('err'))[:80], self)
        elif kind == 'lua_error':
            self.results.count('lua_errors', text[:200], self)
        elif kind == 'failure':
            now = time.monotonic()
            if self.shield_sent is not None:
                self.last_fail = detail   # O983: the refusal that came while a shield cast waits for its words
            if detail == 'not possible' and now < self.walk_until:
                # A generic refusal can belong to another action in the
                # same beat. The story walker checks where it actually landed.
                detail = ('not possible (during campaign step)' if getattr(self.args, 'only', None) == 'story'
                          else WALKED_INTO)
                self.walk_refused += 1   # O800: a path walk stops and asks again
            elif detail == 'not possible':
                # O802: 69575 plain "not possible" in the 4 h run of 2026-11-29 with only the first one's action named (opcodes:usekey);
                # the action the bot sent just before is named now, so the report splits them by cause
                act = getattr(self, 'acted', None)
                if act and now - act[1] <= ACT_WINDOW:
                    detail = 'not possible (after %s)' % act[0]
                    if act[0] in ('health potion', 'mana potion'):
                        # O823: the engine found no such potion in the bags: drink none of that kind until the next `info` names
                        # one the bot carries (the helper answers the potions it holds since v54)
                        pots = (self.helper.get('info') or {}).get('potions')
                        line = act[0].split()[0]
                        if isinstance(pots, dict) and pots.get(line):
                            pots[line] = 0
                            # helper v78 names the next stock tier the bag still holds (a stronger stack ran out), else 0 again
                            self.say('!tester info')
            elif detail == 'not enough room' and now < self.walk_until:
                # a step (a stroll, a path) into an occupied tile, not a full bag: a refused step for the walk that sent it
                # (ExploreIO.walk, walk_path), no bag check (run 50917783128; review of #826)
                self.walk_refused += 1
            elif detail == 'not enough room':
                self.room_fails += 1
                self.room_fails_total = getattr(self, 'room_fails_total', 0) + 1
                if now - self.bag_at < 30:
                    detail = ROOM_AFTER_BAG  # not expected: the bot kept its bag a moment ago (O800: bag_at is the end of do_keep)
            elif detail in ('no mana', 'no soul', 'no chi', 'exhausted') and self.pending:
                # the heal spell (no mana / exhausted) or the potion (exhausted) was not cast: expected, not a heal
                # that did not heal. Exhausted: the newest of the two
                kind_ = 'heal_spell' if detail != 'exhausted' and 'heal_spell' in self.pending else \
                    max(self.pending, key=self.pending.get)
                if detail == 'exhausted' or kind_ == 'heal_spell':
                    self.settle(kind_, 'expected', 1)   # O802: one try was not cast; the others still wait
            self.tally_count('refused:' + str(detail)[:24])   # O695: what the server refused, by kind (exhausted, no mana, no target, too far ...)
            self.results.count('failures', detail, self)
        elif kind == 'sold':
            self.results.keep('sold_units', detail[0])
            self.results.keep('sold_gold', detail[1])
            self.results.log(self, 'keep', 'sold %d for %d gold' % detail)
        elif kind == 'xp':
            self.last_progress = time.monotonic()
            rule = TC.xp_anomaly(self.level, detail)
            if rule:
                self.results.anomaly(rule, self, gained=detail)
        elif kind == 'loot':
            self.last_progress = time.monotonic()
            if self.walking() and SOC.rare_drop(text):
                self.talk_party_or('drop', 'say')   # O804: "boa drop"
            rule = TC.gold_anomaly(self.level, detail[1])
            if rule:
                self.results.anomaly(rule, self, monster=detail[0], gold=detail[1])
        elif kind == 'advance':
            self.level = detail[1]
            self.refresh_rotation()   # O665: a new level may open a spell (and the preset of the level)
            self.results.log(self, 'advance', text)
            if self.walking():
                self.talk_party_or('level', 'say')   # O804: "upei"
                self.style_event('level')   # O812: a new level, a new look; the level-up wings must come
                self.codex_event('level')   # O813: a level achievement may be due; the achievements are looked at again
        elif kind == 'death':
            self.on_death()

    def on_extended(self, op, text):
        if text[:1] in ('S', 'P', 'E') and not text.startswith('{'):
            if text[0] == 'S':
                self.chunks[op] = text[1:]
                return
            if op not in self.chunks:
                return
            self.chunks[op] += text[1:]
            if text[0] == 'P':
                return
            text = self.chunks.pop(op)
        try:
            msg = json.loads(text)
        except ValueError:
            seen = self.__dict__.setdefault('bad_json', set())
            if text[:1] in ('{', '[') and op not in seen and self.walking():
                ops = getattr(self.args, 'ops', None)
                f = TE.window_finding(op, text, set(ops.values()) if ops else None)   # O823: None for the bytes of another message
                if f:
                    seen.add(op)   # O803: once per window and bot
                    TE.add_finding(self.world(), f[0], getattr(self, 'last_pos', None), f[1], self.name)
            return
        if not isinstance(msg, dict):
            return
        for name in TWW.COURT_OPS:   # O1240: the windows the portals of the city square open
            if op == self.args.ops.get(name):
                seen = self.__dict__.setdefault('ext_seen', {})
                seen[name] = seen.get(name, 0) + 1
        if getattr(self, 'trade_ext', None) is not None and self.walking():
            self.trade_ext(op, msg)   # O805: the market wallet and the sale toast
        for name in ('groundLoot', 'lootfilter'):   # O678: the explode, tiles and beam messages the loot burst check reads
            if op == self.args.ops.get(name):
                self.msgs.append((time.monotonic(), name, msg.get('action'), msg.get('data')))
                del self.msgs[:-300]
        if op == self.args.ops.get('lootfilter') and msg.get('action') == 'kill':
            data = msg.get('data') or {}
            if data.get('items'):
                self.kills.append(data)
                del self.kills[:-5]
        last = getattr(self, 'last_ext', None)
        if isinstance(last, dict):   # a bare test double of a bot has no table
            last[(op, msg.get("action"))] = msg.get("data")
        for w_op, w_actions, fut in list(self.waiters):
            if w_op == op and ('*' in w_actions or msg.get('action') in w_actions) and not fut.done():
                fut.set_result(msg)
        if getattr(self, 'style_ext', None) is not None and self.walking():
            self.style_ext(op, msg)   # O812: the level-up wings, the looks of the footprints and pieces, the dissolve kills
        if getattr(self, 'codex_ext', None) is not None and self.walking():
            self.codex_ext(op, msg)   # O813: achievement lists and unlocks, Bestiary kills, its own kills (the loot filter)
        if getattr(self, 'event_ext', None) is not None and self.walking():
            self.event_ext(op, msg)   # O817: the event toasts, the invasion HUD and calendar, its kills at an event
        if getattr(self, 'daily_ext', None) is not None and self.walking():
            self.daily_ext(op, msg)   # O818: the pass tier rows, bounty progress, its own kills
        hook = getattr(self.args, 'on_answer', None)
        if hook:
            hook(self, op, msg)

    # ---------------------------------------------------------------- what the bot does
    async def tidy_bag(self):
        """the potion top-up and a look at the backpack (`!tester bag`, O584): the helper tops the potions up (a count of 100 does
        not last 29 deaths) and reports the slots; it removes nothing any more. What to do with the drops is `do_keep`: sell,
        wear a better piece, drop junk. The report also tells the bot how full the bag is"""
        self.results.behaviour('bag', 'tried')
        r = await self.helper_says('bag', 'bag', 6.0)
        if not r or r.get('err'):
            if self.died or not self.alive:
                self.results.behaviour('bag', 'expected', self)
                return False
            return self.failed('bag', r)
        self.bag_report = r
        self.results.behaviour('bag', 'ok', self)
        return True

    async def keep_report(self):
        """a fresh `!tester bag` report, None when the helper did not answer"""
        r = await self.helper_says('bag', 'bag', 6.0)
        if not r or r.get('err'):
            return None
        self.bag_report = r
        return r

    async def open_bag(self, report):
        """the own backpack as container 0, so a slot has a position the move packet can name"""
        cid = report.get('bagClientId')
        if cid:
            for message in TC.open_bag_messages(int(cid)):
                self.conn.send(message)
            await asyncio.sleep(1.0)

    async def sell_trip(self, report=None):
        """to the Loot Buyer by the helper, the NPC trade window, every kind it lists sold, back (O584: the trade path a player
        takes). True when it sold at least once"""
        self.results.keep('sell_visits')
        self.hunt_since = None
        r = None
        if self.walking():   # O803: on foot by the hall; the helper's teleport to the Loot Buyer only as the counted fallback
            if await self.reach_npc(self.clock_ref(), 'Loot Buyer', 'keep: sell trip'):
                r = {'npc': 'Loot Buyer'}
            else:
                self.fallback('keep: sell trip: the walk to the Loot Buyer did not arrive')
        if r is None:
            r = await self.helper_says('shop Loot Buyer', 'shop')
        if not r or r.get('err') or not r.get('npc'):
            self.failed('keep: sell trip', r)
            if not self.walking() and not self.errand_rests():   # O992
                await self.helper_says('hunt', 'hunt')
            return False
        before = self.results.d.get('keep', {}).get('sold_units', 0)
        self.shop_npc, self.shop, self.npc_spoke, self.nothing_to_sell = r['npc'], None, False, False
        await self.open_trade()
        if self.shop:
            for item, times in TC.sale_counts(report, self.shop):   # O802: every kind listed, a kind over 100 more than once
                for _ in range(times):
                    self.conn.send(TC.sale_packet(item['id'], item['sub'], TC.SELL_AMOUNT))
                    await self.conn.w.drain()
                    await asyncio.sleep(0.7)
            await asyncio.sleep(1)
            self.conn.send(b'\x7c')
        elif self.nothing_to_sell:
            self.results.keep('nothing')
        else:
            self.results.count('failures', 'keep: no trade window from %s (%s)' % (
                r['npc'], trade_miss(self)), self)
        self.say('bye', NPC_CHANNEL)
        self.shop_npc = None
        if not self.walking() and not self.errand_rests():   # O803: a walking bot walks back to its hunt when its needs say so; O992
            await self.helper_says('hunt', 'hunt')
        return self.results.d.get('keep', {}).get('sold_units', 0) > before

    async def do_keep(self, clock):
        """keep the bag like a player (O584): look at it (`!tester bag`), wear a piece that beats the worn one (the move packet
        to the equipment slot), sell at the Loot Buyer when it is full, drop junk when it is still jammed (the move packet to the
        floor). The helper only reports. A bag that stays jammed with what can be neither sold nor dropped is wiped by the helper
        after MAX_JAMS rounds, as a counted failure"""
        r = await self.keep_report()
        if r is None:
            return self.failed('keep', self.helper.get('bag'))
        plan = TC.keep_plan(r, self.equip_refused, self.room_fails)
        self.room_fails = 0
        await self.open_bag(r)
        if plan['equip']:
            await self.equip(plan['equip'], r)
            r = await self.keep_report() or r
        if plan['sell']:
            await self.sell_trip(r)
            r = await self.keep_report() or r
        dropped = 0
        for row in TC.drop_rows(r):
            await self.drop(row, r)
            dropped += 1
        if dropped:
            r = await self.keep_report() or r
        self.bag_at = time.monotonic()   # O800: the bag was kept now (a "not enough room" in the next 30 s is a finding)
        if TC.bag_fill(r) >= TC.BAG_JAM and not dropped:
            self.jams += 1
            if self.jams >= TC.MAX_JAMS:
                self.jams = 0
                self.results.keep('wiped')
                self.results.count('failures', 'keep: the bag stayed jammed with items that are neither sold nor dropped: wiped by the helper', self)
                await self.helper_says('bag wipe', 'bag', 6.0)
        else:
            self.jams = 0
        return True

    async def equip(self, row, report):
        """wear the piece: move it from its backpack slot to its equipment slot; ok when the slot of the backpack holds another
        thing afterwards. The server's refusal (a class or level rule) is remembered, not retried"""
        slot = row.get('s')
        if not slot:
            return False
        self.conn.send(TC.move_packet((0xFFFF, 0x40, row['i']), int(row['cid']), row['i'], (0xFFFF, slot, 0), 1))
        self.mark_act('keep: wear')
        await self.conn.w.drain()
        await asyncio.sleep(1.5)
        after = await self.keep_report()
        left = TC.row_at(after, row['i']) if after else None
        if after is not None and not (left and left.get('id') == row['id']):
            self.results.keep('equipped')
            self.results.log(self, 'keep', 'wore item %s (score %s)' % (row['id'], row.get('sc')))
            return True
        self.equip_refused.add(row['id'])
        self.results.keep('equip_refused')
        return False

    async def drop(self, row, report):
        """throw a junk item on the floor of the bot's own tile, as a player clears a bag"""
        pos = report.get('pos') or {}
        if not all(isinstance(pos.get(k), int) for k in 'xyz'):
            return False
        self.mark_act('keep: drop')
        self.conn.send(TC.move_packet((0xFFFF, 0x40, row['i']), int(row['cid']), row['i'], (pos['x'], pos['y'], pos['z']),
                                      int(row.get('n') or 1)))
        await self.conn.w.drain()
        await asyncio.sleep(1.0)
        self.results.keep('dropped')
        self.results.log(self, 'keep', 'dropped item %s' % row['id'])
        return True

    async def act(self, clock):
        next_ping = next_pick = next_bag = time.monotonic()
        next_bag += BAG_EVERY
        while self.alive and not self.died and time.monotonic() < clock['until'] and not clock['stop']:
            now = time.monotonic()
            if now >= next_ping:
                self.conn.send(b'\x1E')
                next_ping = now + 2
            # O1311: a bot on its own gold never keeps its bag here: `!tester bag` gives 200 potions, and the sale takes it from the temple to the Loot Buyer by the
            # helper. Run 52664176438: the Warrior's walk after its death ended there, "unexpected start". It sells on its own way (own_potions)
            if (self.room_fails >= ROOM_FAILS_BAG or now >= next_bag) and self.cid and not getattr(self, 'rift_attempt', None) and not TWW.OWN_GOLD[0]:
                next_bag = now + BAG_EVERY
                try:
                    if self.room_fails >= ROOM_FAILS_BAG:
                        self.last = 'keep'
                        self.results.behaviour('keep', 'tried')  # no room for a pickup: keep the bag now
                        ok = await self.do_keep(clock)
                        self.results.behaviour('keep', 'ok' if ok else 'failed', self)
                    elif await self.tidy_bag() and TC.keep_due(self.bag_report):
                        # O800: the look found the bag full (or junk, or a better piece): a player keeps it now, not at the
                        # next keep pick; a full bag refused the bank's coins and the daily reward of the live run
                        self.last = 'keep'
                        self.results.behaviour('keep', 'tried')
                        ok = await self.do_keep(clock)
                        self.results.behaviour('keep', 'ok' if ok else 'failed', self)
                except (ConnectionError, OSError, asyncio.IncompleteReadError):
                    break
            if now >= next_pick:
                name, why, score = None, None, None
                if getattr(self.args, 'guided', False) and not self.guided_done:
                    name = 'guided'   # O820: the checklist of the guided run, row by row (tester_guided.py)
                elif getattr(self.args, 'worldwalk', False):
                    name = 'worldwalk'   # O985: the walk of its regions of the campaign world (tester_worldwalk.py), the only thing this run does
                elif getattr(self.args, 'keystones', False) and not self.keytest_done:
                    name = 'keytest'  # before anything else, until it is through (it goes on after a death and a new login)
                elif (getattr(self.args, 'checks', False) or getattr(self.args, 'closed', False)) and not self.checks_done:
                    name = 'checks'  # then the system checks (tester_checks.py)
                elif getattr(self.args, 'journey', False):
                    name = 'journey'  # O654: the levelling journey on foot, the only thing this run does
                elif self.video():
                    name = 'hold'  # O689: the checks are done (a verdict or a member's wait is over): the bot waits in the temple, no hunt, no errand that ends at a hunt
                elif self.walking():
                    name, why, score = self.decide(now)   # O803: the need with the best score, some randomness, the bot's personality
                else:
                    name = self.sched.next(now) or 'hunt'
                self.last = name
                self.results.behaviour(name, 'tried')
                self.live_goal(name, why, score)
                t0 = time.monotonic()
                try:
                    ok = await getattr(self, 'do_' + name)(clock)
                except (ConnectionError, OSError, asyncio.IncompleteReadError):
                    break
                if why is not None and self.walking():
                    self.tu_after(name, ok, why, t0, time.monotonic())   # O819: put aside what could not act, count the trip's errands
                # a behaviour cut short by the bot's own death or a dropped connection is not a failure of the system
                # it tried: the deaths and kicks have their sections
                cut = not ok and (self.died or not self.alive)
                if ok is None:  # not judged (TC.hunt_outcome: the bot has not been at its hunt long enough)
                    outcome = 'expected'
                else:
                    outcome = 'expected' if cut else 'ok' if ok else 'failed'
                self.results.behaviour(name, outcome, self)
                # O803: a person decides again after a moment (0.3 to 2 s), not after 5 to 15 s of standing
                next_pick = time.monotonic() + (TE.human_pause(self.rng()) if self.walking() else 5 + random.random() * 10)
            try:
                await self.conn.w.drain()
            except Exception:  # noqa: BLE001
                break
            await asyncio.sleep(0.25)
        if self.died:
            await asyncio.sleep(3)
            self.results.d['relogs'] += 1

    async def guard(self):
        """keep_alive four times a second for the whole session, also while a behaviour waits (a shop visit, a coverage
        scenario at the hunt): the bot heals in every fight, not only between behaviours. Also the ping: the engine logs a
        player out without a message 60 s after its last answer to a ping (Player::sendPing, "no-pong kick"), and
        the ping of act() stops while one behaviour runs long (the keystone scenario waits for minutes): the 65
        "connection closed without a message" of the first live run, the first after keytest"""
        next_ping = 0.0
        while self.alive and not self.died:
            try:
                now = time.monotonic()
                if now >= next_ping:
                    self.conn.send(b'\x1E')
                    next_ping = now + PING_EVERY
                self.keep_alive(now)
                self.live_poll(now)   # O727: the position for the staff's map, also while a long behaviour or a check runs
                self.talk_tick(now)   # O804: answers after their typing time, greetings, the run's party and delivery rules
                self.style_tick(now)   # O812: minutes mounted, off the mount in a fight, the level-up wings awaited
                self.codex_tick(now)   # O813: Bestiary kills awaited, the reward texts after an unlock
                self.tu_tick(now)   # O819: the time use, the spot it stands at
            except (ConnectionError, OSError):
                return
            await asyncio.sleep(TC.beat_delay(time.monotonic(), self.ready))   # O665: awake when the attack group is ready, not on a 0.25 s grid

    def tally_count(self, kind, n=1):
        """O695: one more of `kind` in the bot's tally: cast:attack / cast:heal / cast:support / potion:health / potion:mana, refused:<kind of TC.FAILURES>,
        beat:no_spell (a beat the rotation had no ready spell it could pay), beat:held (an attack held for a heal). Cheap, always on, TEST ONLY bots"""
        self.tally[kind] = self.tally.get(kind, 0) + n
        if kind in ('potion:health', 'flask:health'):
            self.drinks = TC.drink_push(getattr(self, 'drinks', None), time.monotonic())   # O1300

    def drank(self, line):
        """one drink of `line`: 'potion:' a bought one, 'flask:' the story bot's Everfull, so that its sips are not taken off the bought stock"""
        self.tally_count(('flask:' if TWW.story_run(self) and TWW.on_flask(self, line) else 'potion:') + line)
        self.sipped = line + (' (Everfull)' if TWW.story_run(self) and TWW.on_flask(self, line) else '')   # TC.empty_push

    def keep_alive(self, now):
        """heal by spell under 60 %, by potion (hotkey: use with creature at 0xFFFF on its own id) under 40 %; under
        FLEE_AT % with both on cooldown, back to the temple (as a player's town portal) and to the hunt FLEE_REST
        seconds later; cast the rotation otherwise (not under 50 % with a heal: the mana is for the heal). A heal or a
        potion counts ok when the health rises within HEAL_SEEN seconds, else failed"""
        if self.flee_check and now >= self.flee_check[0]:
            at_flee = self.flee_check[1]
            self.flee_check = None
            kind = TC.flee_kind(self.flee_cmd)   # O977: the answer of the command the flee said (`town`, or `camp` of `paths camp`)
            answer = self.helper.get(kind)
            outcome, why = TC.flee_outcome(at_flee, self.health, self.died, answer, 100)   # O802: health in percent
            self.results.behaviour('flee', outcome, self)
            if outcome != 'ok':
                self.results.count('failures', 'flee: ' + why, self)
            if not self.died and TC.flee_fallback(self.flee_cmd, answer):
                # O979: the camp is gone (no path runs): the temple, as a person's town portal, and no camp flee again
                self.results.log(self, 'do', 'the camp retreat was refused (%s): flees to the temple' % str(answer.get('err'))[:60])
                self.flee_cmd = None
                self.say('!tester town')
                self.back_at = now + FLEE_REST
                self.rest_since = now
                self.flee_log.append((now, self.health, 'town'))
                del self.flee_log[:-20]
                return
        for kind, until in list(self.pending.items()):
            if now > until:
                self.settle(kind, 'failed')
        if self.back_at and not self.stay and not self.video() and TC.back_due(now, self.back_at, self.health, self.rest_since, self.shield_mana_pct()):
            # O800: back once the health is up again (or after BACK_WAIT_MAX); after two deaths or flees in a row an easier hunt
            self.back_at, self.rest_since = None, None
            move = TC.back_move(self.walking(), bool(getattr(self.args, 'worldwalk', False)), TC.step_down_due(self.trouble or [], now))
            if move == 'stay':
                # O1007: the world walk steps back to its own anchor (tester_worldwalk.go_back): no teleport to the hunt spot behind it
                self.trouble = []
            elif move == 'walk':
                # O803: the bot walks back (the `back` need of the next pick); after two deaths or flees in a row the hunt it had is left out
                self.want_back = True
                if TC.step_down_due(self.trouble or [], now):
                    self.trouble = []
                    self.results.log(self, 'do', 'leaves its hunt out after two deaths or flees in a row: walks to another of its level')
                    self.route().avoid(getattr(self, 'route_hunt', None), 'deaths', now)
            elif move == 'easier':
                self.trouble = []
                self.results.log(self, 'do', 'steps down to an easier hunt after two deaths or flees in a row')
                self.say('!tester hunt easier')
            else:
                self.say('!tester hunt')
        if self.mana is not None and self.mana_max:
            pct = 100 * self.mana // max(1, self.mana_max)
            self.mana_low = pct if self.mana_low is None else min(self.mana_low, pct)   # O695
        continuous = getattr(self.args, 'foot_campaign', False)
        can_heal = self.mana is None or self.mana >= int((self.heal or {}).get('mana') or 0)
        healed = False   # O663: the heal went this beat
        pot_ready = bool(self.heal_first and self.cid and self.ready.get('potion', 0) <= now
                         and (self.helper.get('info') or {}).get('potions', {}).get('health'))   # O684: a potion could go this beat
        foes = self.fight_view(now)   # O1053: the monsters in view and the bot's conditions (helper `foes`), None when not fresh
        if getattr(self, 'probing_heal', False) or TC.drag_hold(getattr(self, 'probing_spells', False), self.health):
            # The ladder itself can cast a dispel. Hold even emergency heals during the controlled hurt and cast only.
            mode, heal_at = None, (0, 0)
        else:
            mode, heal_at = self.heal_ladder(now, foes)
        if self.health < heal_at[0] and self.heal and can_heal and self.ready.get('heal', 0) <= now \
                and self.ready.get(self.heal['group'], 0) <= now:
            healed = True
            self.say(self.heal['words'])
            self.mark_act('spell ' + self.heal['words'])
            self.tally_count('cast:heal')
            self.ready['heal'] = now + max(1.0, self.heal['cooldown'] / 1000.0)
            self.ready[self.heal['group']] = now + self.heal['groupcooldown'] / 1000.0 + 0.1
            self.results.behaviour('heal_spell', 'tried')
            self.pend('heal_spell', now)
        if continuous and getattr(self.args, 'only', None) == 'story':
            self.aim_story(foes)
        story, on = continuous and getattr(self.args, 'only', None) == 'story', 0
        mana_first, potion_at, lost = False, 0, False
        if story:
            on = sum(1 for f in (foes or {}).get('foes') or () if isinstance(f, dict) and f.get('onMe'))
            taken = TC.fight_rates(self, now)[0]
            pot_level = TC.potion_level(self.helper.get('info'), self.level)
            mana_first = self.mana_role() == 'melee' and bool((self.helper.get('info') or {}).get('potions', {}).get('mana')) and TC.melee_mana_first(
                self.health, self.health_max, taken, self.mana, TC.area_cost(self.rotation, self.heal), on)
            if self.mana_role() == 'shield' and TC.shield_empty(self.mana, self.mana_max, on):   # O1266: its health takes the hits
                potion_at = TC.empty_shield_potion_at(self.health_max, pot_level, self.mana_max, self.level)
            shield = self.mana_role() == 'shield' and self.shield_on()
            lost = TC.losing(*TC.net_loss(self, now), self.health, self.health_max, self.mana if shield else 0)
            low = self.health < max(heal_at[1], getattr(self, 'rest_potion', 0), potion_at)
            self.low_since = (now if self.low_since is None else self.low_since) if low else None
            if lost and not shield and not mana_first and (self.helper.get('info') or {}).get('potions', {}).get('health'):
                lost = not TC.drink_first(self, now, self.low_since, pot_level)
            self.pack_rec, line = TC.pack_push(self.pack_rec, now, on, taken, self.tally, [
                f for f in (foes or {}).get('foes') or () if isinstance(f, dict) and f.get('onMe')], foes,
                TC.fight_rates(self, now, TC.FLEE_RATE_WINDOW)[0], getattr(self, 'fight_log', None))
            if line:
                self.results.log(self, 'do', line)
            self.low_watch(now, lost)
            line = TC.empty_push(self, now, on)
            if line:
                self.results.log(self, 'do', line)
            line = TC.time_push(self, now, self.falling_back, on > 0 or TC.hit_lately(now, self.hit_at, None), getattr(self, 'last_pos', None))
            if line:
                self.results.log(self, 'do', line)
        if story and TWW.OWN_GOLD[0]:
            self.own_flask(now)
        mark = max(heal_at[1], getattr(self, 'rest_potion', 0), potion_at)
        due, drunk = self.health < mark and self.ready.get('potion', 0) <= now, sum((getattr(self, 'tally', None) or {}).get(k, 0) for k in ('potion:health', 'flask:health'))
        if not mana_first and due and self.cid:
            pot = (self.helper.get('info') or {}).get('potions', {}).get('health')
            if pot:
                self.conn.send(b'\x84' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HB', pot, 0)
                               + struct.pack('<I', self.cid))
                self.ready['potion'] = now + 1.1
                self.mark_act('health potion')
                self.drank('health')
                if story:
                    self.results.log(self, 'do', ('health flask' if TWW.on_flask(self, 'health') else 'health potion') + ' at %d %% health, %d %% mana' % (self.health, 100 * (self.mana or 0) // max(1, self.mana_max or 1)))
                self.results.behaviour('potion', 'tried')
                self.pend('potion', now)
                self.last_potion = 'health'
        if story and on:   # O1266: how long its health is under the potion mark, and a potion that was ready and not drunk (pack_push)
            for kind, n in (('beat:foes', 1), ('beat:low', self.health < mark), ('beat:unfed', due and self.tally.get('potion:health', 0) + self.tally.get('flask:health', 0) == drunk)):
                self.tally_count(kind, int(n))
        role, fight = self.mana_role(), self.in_fight(now)   # O1009: the mana rules of the class role, in a fight or out of one
        pot = (self.helper.get('info') or {}).get('potions', {}).get('mana')
        quiet = TC.drag_hold(getattr(self, 'drag_quiet', False), self.health)   # O990: a drag of a check is not cut by a potion or the shield
        mana_fast = TC.mana_falling_fast(getattr(self, 'mana_hist', None), now)   # O1010: the shield emptied faster than it lasts
        story = continuous and getattr(self.args, 'only', None) == 'story'
        attacked = TC.in_fight(now, self.hit_at, self.health_hist, TC.STORY_HIT_WINDOW) if story else fight
        if story:
            # Keep the short attack-spell window separate from shield protection (run 51662120403).
            attackers = sum(1 for f in (foes or {}).get('foes') or () if isinstance(f, dict) and f.get('onMe'))
            threshold = TC.story_potion_at(role, fight if role == 'shield' else attacked, self.health, mana_fast,
                                           getattr(self, 'shield_goal', 0), attackers)
        else:
            threshold = TC.mana_potion_at(role, fight)
        if pot and self.cid and not quiet and self.ready.get('potion', 0) <= now and (mana_first or TC.mana_potion_due(
                self.health, self.mana, self.mana_max, threshold)):
            self.conn.send(b'\x84' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HB', pot, 0) + struct.pack('<I', self.cid))   # O663: a person drinks a mana potion
            self.ready['potion'] = now + 1.1
            self.last_potion = 'mana'   # O802: its speech is not the health potion's
            self.mark_act('mana potion')
            self.drank('mana')
            self.results.log(self, 'do', ('mana flask' if story and TWW.on_flask(self, 'mana') else 'mana potion') + ' at %d %% mana, %d %% health' % (100 * self.mana // max(1, self.mana_max), self.health))
        if self.stay:   # a check or the keystone scenario holds the bot (a boss fight sets its own heals): the old last-resort rule, and a
            # shield bot leaves on its mana as in free play (O983: three check deaths of live run 8 with the shield drained)
            # O1009: on mana only in a fight (the live world walk fled every 30 s from the temple at full health on its mana)
            why = TC.stay_flee_due(self.health, self.ready.get('heal', 0) <= now, self.ready.get('potion', 0) <= now,
                                   False, None, None) or TC.mana_flee_due(role, self.health, self.mana, self.mana_max, fight,
                                                                          TC.health_falling(self.health_hist, now), mana_fast)
        else:
            why = TC.flee_due(self.health, self.health_hist, now) or TC.mana_flee_due(
                role, self.health, self.mana, self.mana_max, fight, TC.health_falling(self.health_hist, now), mana_fast)
        if self.world_guard and why == 'mana':
            why = None   # O1240: no hit takes its mana (tester_worldwalk.recheck_skips); its own spells do, no reason to leave
        # The continuous campaign test never retreats via a test command, but as its counted last resort (live run 50846565845: boxed
        # in, then out of health potions, dead): TC.foot_last_flee
        # once a target (tester_worldwalk.walk_foot clears it): the walk ends after it, no second flee from the temple 30 s on
        # A burn that goes on in the temple is no fight (run 52625624406: five flees there at 2 to 15 damage a second, no potion bought with 170,169 gold)
        fled = self.flee_log[-1][0] if self.flee_log else None
        aimed = not story or TC.aimed_here(on, self.foes_at if foes is not None else None, self.look_from)
        last = TC.foot_last_flee(TC.foot_boxed_in(getattr(self, 'retreat_boxed', None), now), TWW.health_potions_left(self),
                                 fight and aimed and TC.hit_lately(now, self.hit_at, fled),
                                 lost, TWW.OWN_GOLD[0]) if continuous and not getattr(self, 'last_resort', None) else None
        if last and TWW.OWN_GOLD[0]:
            last = self.own_flee(last, now)
        if last:
            why = last
        if why and (last or not continuous) and not self.in_raid and (not self.back_at or self.stay) and self.ready.get('flee', 0) <= now:
            # O983: a check holds the bot, so its back_at of an earlier flee is never cleared (the check walks it back): it no longer
            # blocks the next flee; ready['flee'] still spaces them 30 s apart
            # O800: at FLEE_AT whatever is ready, or under FLEE_SOFT when the health falls faster than it lasts (was: under 20 %
            # with the heal and the potion both on cooldown, one second from death in a pack)
            cmd = self.flee_cmd or 'town'   # O977: a check that holds a Wandering Path retreats to the path's camp, not the temple
            self.helper.pop(TC.flee_kind(cmd), None)
            self.say('!tester ' + cmd + (' flee' if last and cmd == 'town' and TWW.OWN_GOLD[0] else ''))   # O1311: the one teleport its lock lets through
            self.flee_log.append((now, self.health, cmd))
            del self.flee_log[:-20]
            seen = TC.flee_numbers(self, now, TWW.health_potions_left(self)) if last else ''   # before its window is emptied
            self.look_from = now + TC.FLEE_LOOK   # until the server says it arrived (the answer of the command): what comes before is the old place
            self.ready['flee'] = now + 30
            self.retreat_boxed = None
            if last:
                self.last_resort = (now, last)   # tester_worldwalk.last_resort: every walk and wait of the target ends
            if not self.flee_cmd:   # the camp retreat keeps the check's loop going: no rest in the temple, a second retreat 30 s on
                self.back_at = now + FLEE_REST
            self.rest_since = now
            self.trouble = (self.trouble or []) + [now]
            del self.trouble[:-10]
            self.flee_check = (now + TC.FLEE_LOOK, self.health)
            self.results.behaviour('flee', 'tried')
            if why == 'mana' and self.shield_on():
                self.shield_note('flee')
            mp = '' if why != 'mana' or self.mana is None or not self.mana_max else ', %d %% mana' % (100 * self.mana // max(1, self.mana_max))
            hs = TC.hit_summary(getattr(self, 'hits', None), now)   # O1010: who hit it and how hard (live ltww6 had no word of it)
            at = ' at %s,%s,%s' % tuple(self.last_pos) if continuous and getattr(self, 'last_pos', None) else ''
            if last:   # O1266: the numbers the rule saw
                hs += '; ' + seen
            self.results.log(self, 'do', 'flee at %d %% health%s (%s%s; %s)%s' % (self.health, at, why, mp, hs, '' if cmd == 'town' else ': ' + cmd))
            return
        if self.shield_sent is not None and now - self.shield_sent > TC.SHIELD_HEARD:
            # O983: the server did not say the words: the cast was refused (mana, cooldown, a protection zone) or lost; the next is due in SHIELD_EVERY
            self.shield_sent = None
            self.shield_note('unheard')
            self.results.log(self, 'do', 'mana shield: cast not confirmed by the server (%s)' % (self.last_fail or 'no refusal heard'))
            self.last_fail = None
        available = TC.campaign_mana(self.mana, self.heal, healed) if continuous else self.mana
        keep = TC.shield_keep(self.mana, self.mana_max, bool(pot))   # O1010: no mana potion and under SHIELD_DROP: the shield lapses
        if self.shield_on() and keep == bool(getattr(self, 'shield_lapsed', False)):
            self.shield_lapsed = not keep
            self.results.log(self, 'do', ('mana shield: kept up again at %d %% mana' if keep else 'mana shield: let lapse at %d %% mana, no mana '
                                          'potion (the mana regenerates for the heals, the health takes the hits)')
                             % (100 * (self.mana or 0) // max(1, self.mana_max or 1)))
        # Keep healing and potions available while isolating the spell probe.
        hold_shield = TC.drag_hold(getattr(self, 'probing_spells', False), self.health)
        if self.shield_on() and keep and not quiet and not hold_shield and TC.shield_due(self.shield, self.ready, now, available):
            # O983: Ward of the Mind up in every fight, as the survival model counts it (the mana takes the hits first)
            sp = self.shield
            self.say(sp['words'])
            self.mark_act('spell ' + sp['words'])
            self.tally_count('cast:shield')
            self.shield_note('cast')
            self.shield_sent, self.last_fail = now, None
            self.results.log(self, 'do', TC.shield_cast_line(sp, self.mana, self.mana_max))   # O983 (live run 8): every cast is in the log
            self.ready['shield'] = now + TC.SHIELD_EVERY
            self.ready[sp['words']] = now + sp['cooldown'] / 1000.0 + TC.CAST_SLOP
            self.ready[sp.get('group') or 'support'] = now + sp['groupcooldown'] / 1000.0 + TC.CAST_SLOP
            return
        if TC.rotation_quiet(self.rest_since is not None and now - self.rest_since < TC.BACK_WAIT_MAX, fight):
            return   # O1009: no attack spell in the temple while the bot rests after a flee or a death and nothing hits it
        if continuous and not attacked:
            return  # keep mana for the hunt instead of casting attacks on empty paths
        if self.rotation_paused:   # O686 phase 8: a check casts the pair of spells itself (the rotation would take the attack group between the two)
            return
        if foes is not None and self.fight_moves(now, foes):
            return   # O1053: a kite step or the way out of a pack this beat, no cast
        if mode == 'emergency':
            self.tally_count('beat:emergency')
            return   # O1053: the potion and the heal this beat, the attack held
        if self.rotation and not TC.hold_attack(self.health, self.heal, healed or (
                self.heal and can_heal and self.ready.get('heal', 0) <= now and self.ready.get(self.heal['group'], 0) <= now)) \
                and not TC.heal_first_hold(self.health, self.heal_first, self.heal, healed, pot_ready):   # O663: the heal on cooldown, the attack goes
            attacks = self.fight_rotation(foes, now)
            if story and role == 'melee' and foes is not None:
                attacks = FT.in_reach(attacks, FIGHT['data'], [f for f in foes.get('foes') or () if isinstance(f, dict)])   # O1300
            spell = LT.next_spell(attacks, self.ready, now, mana=available)
            if spell:
                self.say(spell['words'])
                self.mark_act('spell ' + spell['words'])
                self.tally_count('cast:' + ('attack' if spell.get('group') == 'attack' else 'support'))
                if spell.get('group') == 'attack' and (spell.get('t5') or 0) >= 2:
                    self.tally_count('cast:area')
                self.ready[spell['words']] = now + spell['cooldown'] / 1000.0 + TC.CAST_SLOP   # O665: 0.03 s, not 0.1 s
                self.ready[spell['group']] = now + spell['groupcooldown'] / 1000.0 + TC.CAST_SLOP
            elif self.ready.get('attack', 0) <= now:
                self.tally_count('beat:no_spell')   # O695: the attack group was ready and no spell of the rotation could be paid (mana) or was ready
        elif self.rotation:
            self.tally_count('beat:held')   # O695: the beat went to a heal, not to an attack

    # ------------------------------------------------------------------ O1053: the fight as a good player plays it
    def fight_view(self, now):
        """the last `!tester foes` answer when it is fresh, else None; asks for the next one every FOES_EVERY seconds in a fight, and the
        campaign's story bot on the road too (O1190): it stops for the monsters that aim at it before the first hit"""
        args = getattr(self, 'args', None)
        story = getattr(args, 'only', None) == 'story' and getattr(args, 'foot_campaign', False)
        if FIGHT['on'] and (self.in_fight(now) or story) and now - self.foes_ask >= FOES_EVERY and not self.video():
            self.foes_ask = now
            self.say('!tester foes')
        got = self.helper.get('foes')
        if not isinstance(got, dict) or got.get('err') or now - self.foes_at > FOES_FRESH:
            return None
        return got

    def heal_ladder(self, now, view):
        """(mode, heal marks of this beat): an emergency heals at once with both, a condition is cured by the class's cure spell"""
        conds = (view or {}).get('conds') or ()
        args = getattr(self, 'args', None)
        if (getattr(args, 'only', None) == 'story' and getattr(args, 'foot_campaign', False) and self.mana_role() == 'shield'
                and any(isinstance(f, dict) and f.get('onMe') for f in (view or {}).get('foes') or ())):
            conds = [c for c in conds if c != 'poison']   # O1266: what aims at it poisons it again before the next cure (server/README.md, O1266)
        cure = FT.cure_spell(self.all_spells, self.level) if conds else None
        mode = FT.heal_mode(self.health, self.heal_at, conds, cure, TC.health_falling(self.health_hist, now))
        if mode == 'dispel' and cure and self.ready.get(cure['words'], 0) <= now and self.ready.get(cure.get('group') or 'healing', 0) <= now \
                and (self.mana is None or self.mana >= int(cure.get('mana') or 0)):
            self.say(cure['words'])
            self.mark_act('cure ' + cure['words'])
            self.tally_count('cast:cure')
            self.ready[cure['words']] = now + int(cure.get('cooldown') or 2000) / 1000.0 + TC.CAST_SLOP
            self.ready[cure.get('group') or 'healing'] = now + int(cure.get('groupcooldown') or 1000) / 1000.0 + TC.CAST_SLOP
            self.results.log(self, 'do', 'cures %s with %s' % ('/'.join(conds), cure.get('name')))
        marks = self.heal_at
        if (marks == TC.HEAL_AT and getattr(args, 'only', None) == 'story' and getattr(args, 'foot_campaign', False)
                and self.mana_role() == 'melee' and (self.helper.get('info') or {}).get('potions', {}).get('health')):
            marks = TC.STORY_MELEE_HEAL
        return mode, ((101, 101) if mode == 'emergency' else marks)

    rest_potion = 0   # O1266: percent health up to which it drinks while it rests after a retreat (retreat_if_due)
    aimed_at = None   # the look aim_story answered last

    def aim_story(self, view):
        """O1266: the story bot clicks the monster it can hit (TC.melee_aim, TC.ranged_aim), once a look"""
        if view is None or self.foes_at == self.aimed_at or not self.conn:
            return
        self.aimed_at = self.foes_at
        want = (TC.melee_aim if self.mana_role() == 'melee' else TC.ranged_aim)([f for f in view.get('foes') or () if isinstance(f, dict)], view.get('aim'))
        if want is not None and want != view.get('aim'):
            self.conn.send(b'\xA1' + struct.pack('<II', int(want), int(want)))   # a person clicks the monster
            self.tally_count('target:switch')
            if getattr(self, 'fight_log', None):
                self.fight_log['last_aim'] = want   # TC.fight_push: did the one it clicked go invisible

    def fight_rotation(self, view, now):
        """the rotation in the order of what each spell does to the foes in view; the bot's own target held (0xA1 when it changes)"""
        foes = [f for f in (view or {}).get('foes') or () if isinstance(f, dict) and f.get('id')]
        if not foes:
            self.fight_tg.pick([], now)   # an add seen again after a step back is targeted again (0xA1)
            return self.rotation
        was = self.fight_tg.cur
        rift = getattr(self, 'rift_attempt', None)
        boss = rift.get('boss_name') if isinstance(rift, dict) else None
        target = self.fight_tg.pick(foes, now, FT.BOSS_ADDS | {boss} if boss else FT.BOSS_ADDS)
        # a held bot (the world walk, a check) keeps the helper's aim, except on a boss's add or totem: a person breaks those first.
        # F5: the rift combat bot clicks for itself. The helper's setTarget skips onTargetCombat, so its weapon hits had no class events,
        # and it kept the nearest monster by distance, one behind a wall too
        if target is not None and target.get('id') != was and self.conn and (not self.stay or rift is not None or target.get('name') in FT.BOSS_ADDS):
            self.conn.send(b'\xA1' + struct.pack('<II', int(target['id']), int(target['id'])))   # a person clicks the monster
            self.tally_count('target:switch')
        return FT.order_spells(self.rotation, FIGHT['data'], foes, target, FIGHT['book'])

    def fight_moves(self, now, view):
        """a ranged class steps off a foe at its side (back along its trail), any class backs out of a pack it does not hold;
        on the bot map only (free tiles are known). -> True when it stepped"""
        nav, here = NAV.nav, TE.pos_of(getattr(self, 'last_pos', None))
        foes = [f for f in view.get('foes') or () if isinstance(f, dict) and f.get('x') is not None]
        if nav is None or here is None or not foes or self.stay or self.casting(now) or now < self.ready.get('kite', 0):
            return False
        why = FT.lure_exit(foes, self.health)
        if not why and self.cls not in FT.KITE_CLASSES:
            return False
        z = here[2]
        occupied = {(f['x'], f['y']) for f in foes}
        step = FT.kite_step(here[:2], foes, lambda x, y: nav.walkable((x, y, z)) and not nav.is_door((x, y, z)) and (x, y) not in occupied,
                            self.trail, keep=3 if why else 2)
        if step is None or step not in STEP_BYTES:
            return False
        self.conn.send(bytes([STEP_BYTES[step]]))
        self.ready['kite'] = now + 0.6
        self.tally_count('move:' + ('lure_exit' if why else 'kite'))
        if why:
            self.results.log(self, 'do', 'backs out of the pack (%s)' % why)
        return True


    async def helper_says(self, command, kind, wait=4.0):
        """say `!tester <command> #N` and wait for the answer of that kind that carries N (the helper echoes it). The helper's own
        error answer for this command comes back as {err, cmd}: a command that failed is a failure with its reason, not "no
        answer". None when nothing came within `wait` (the helper is not there, the bot died, the server was busy; counted
        in the report's "Helper answers" line)"""
        self.helper_seq += 1
        seq = self.helper_seq
        if kind == 'info':
            self.info_seq = seq
        self.helper.pop(kind, None)
        self.helper.pop('error', None)
        self.say('!tester %s #%d' % (command, seq))
        t0 = time.monotonic()
        end = t0 + wait
        while time.monotonic() < end and self.alive:
            if kind in self.helper:
                self.results.helper_answer('answered', time.monotonic() - t0)
                return self.helper[kind]
            err = self.helper.get('error')
            if isinstance(err, dict) and err.get('seq') == seq:
                self.helper.pop('error', None)
                self.results.helper_answer('answered', time.monotonic() - t0)
                return err
            # Do not spend most of a step waiting to notice a tile reply.
            await asyncio.sleep(0.03 if kind == 'tile' and getattr(self.args, 'foot_campaign', False) else 0.2)
        if self.alive and not self.died:
            self.results.helper_answer('lost', time.monotonic() - t0)
        return None

    def walk(self, steps):
        self.walk_until = time.monotonic() + 3.0  # a "Sorry, not possible." in this time is a blind step into an obstacle
        for _ in range(steps):
            self.conn.send(bytes([random.choice((0x65, 0x66, 0x67, 0x68))]))

    async def wander_near(self):
        """O800: a few steps the way a person takes them: the helper's path to a free tile two to four steps away (`path near`).
        The old blind steps (a random direction each) ran into walls, counters and creatures: 6009 "not possible (a blind step)"
        in the live run of 2026-11-29. -> True when it walked"""
        r = await self.helper_says('path near', 'path', 4.0)
        steps = TX.raid_path_steps(r.get('path')) if isinstance(r, dict) and not r.get('err') else None
        if not steps:
            return False
        await self.walk_path(steps)
        return True

    async def walk_path(self, steps, pause=0.3):
        """the steps of an engine path, one at a time; stops at the first refused step (a creature came into the way: the rest of
        the path is off by one from then on and would run into the walls beside it). -> True when every step went"""
        refused = self.walk_refused
        for dx, dy in steps:
            if not self.alive or self.died:
                return False
            self.walk_until = time.monotonic() + 1.5   # per step: a refusal after a long path is still this walk's (O800)
            self.conn.send(bytes([STEP_BYTES[(dx, dy)]]))
            self.moved()
            await self.conn.w.drain()
            await asyncio.sleep(pause)
            if self.walk_refused != refused:
                return False
        return True

    async def do_hunt(self, clock):
        """O584: ok only when the bot gained experience or loot within TC.HUNT_WINDOW seconds; failed when it stood at its
        hunt that long and gained none; not judged (None) before it has been there a window. It said ok always before.
        O800: after a failed window the bot does what a person does at an empty spot: it asks for another spot of its level
        (`!tester hunt move`), it does not stand there for the next window"""
        await self.ride_for(clock, 'hunt', 0)   # O812: off the mount before the fight
        if self.tu_move and self.walking():   # O819: the idle guard found it standing at its spot with no fight: it walks on
            self.tu_move = False
            await self.hunt_move_walk(clock)
            return None
        outcome = TC.hunt_outcome(time.monotonic(), self.hunt_since, self.last_progress)
        if outcome == 'failed':
            self.results.count('failures', 'hunt: no experience in %d s at the hunt spot' % TC.HUNT_WINDOW, self)
            self.hunt_since = time.monotonic()  # judged again after the next window, not at every pick
            if not self.stay and not self.video():
                if self.walking():
                    await self.hunt_move_walk(clock)   # O803: a person walks on to the next spot
                elif not self.errand_rests():   # O992: a resting bot stood in the temple, not at an empty spot
                    await self.helper_says('hunt move', 'hunt')
            return False
        return True if outcome == 'ok' else None

    def errand_rests(self):
        """O992: True when an errand (town, depot, shop, the sell trip) skips its closing `!tester hunt`: the rest after a flee or a death is
        not over (TC.scenario_hunt_step 'rest'), or a check holds the bot. The back rule (TC.back_due) sends it back once its health and its
        shield's mana are up. Live run 48955050691: 57 of 73 deaths came within 40 s of an errand that ended in that teleport during the rest;
        the rest's back_at also held the flee rule off, so 49 of them had no flee in their last 30 s (a level 1800 Elementalist went to 1401)"""
        if self.stay or getattr(getattr(self, 'args', None), 'worldwalk', False):
            # O1007: a world walk holds the bot where its walk is (tester_worldwalk.py): the sell trip after a login ended in `!tester hunt`
            return True
        return TC.scenario_hunt_step(bool(self.back_at), self.walking()) == 'rest'

    def video(self):
        """O689: the run of the boss video (--video): no hunt, no free activity"""
        return bool(getattr(self.args, 'video', False))

    async def do_hold(self, clock):
        """O689 (video run): the free activity loop of a bot whose check is done. The second run's bots fell into it, walked errands that end with `!tester hunt`
        (town, depot, shop) and died at their hunts at level 1900. Now: the temple, nothing else"""
        self.stay = True
        self.back_at = None
        if self.helper.get('town') is None:
            await self.helper_says('town', 'town')
        await asyncio.sleep(5)
        return True

    async def do_wander(self, clock):
        # O665: a person does not step off while his own cast-time spell runs (a move cancels it and the mana comes back: the bar says "You moved:
        # the spell is interrupted."); the strongest spells of the Deadeye, the Elementalist and the Juggernaut are such casts
        waited = 0.0
        while self.casting(time.monotonic()) and waited < TC.CAST_WAIT_MAX and self.alive and not self.died:
            await asyncio.sleep(0.1)
            waited += 0.1
        await self.wander_near()   # O800: a path, not blind steps
        return True

    def follow_vocation(self, voc):
        """O685: the class the character is now (the helper's `info` carries its vocation id): an ascension in a run (the Oracle's Choice) makes a Mystic an
        Illusionist, and its rotation, heal and spell list are the new class's. -> True when the class changed"""
        ctx = getattr(self.args, 'rotation_ctx', None)
        if not ctx or isinstance(voc, bool) or not isinstance(voc, int) or voc <= 0 or voc == self.vocation:
            return False
        name = ctx[2].get(voc)
        if not name:
            return False
        self.vocation, self.cls, self.rotation_level = voc, name, None
        return True

    def refresh_rotation(self):
        """O665: the rotation, the heal and the spell list of the level the character really has. `entry['level']` is the level of the setup (800 to 2000 for
        the ten testers) and the bots lose and win levels: a Deadeye of 574 cast the preset of level 1000 and a Mystic of 447 the preset of level 800. -> True when
        the lists changed"""
        ctx = getattr(self.args, 'rotation_ctx', None)
        level = self.level
        if not ctx or not isinstance(level, int) or level <= 0 or level == self.rotation_level:
            return False
        spells, model, by_id, auto = ctx
        cs = class_spells(spells, model, by_id.get(self.vocation, ''), level, auto)
        self.rotation, self.heal, self.all_spells = cs['rotation'], cs['heal'], cs.get('all') or []
        self.shield = TC.shield_spell(self.all_spells)
        self.rotation_level = level
        return True

    def casting(self, now):
        """True while a cast-time spell of the bot is on the cast bar (the bar's own start message, ChaosCasting; `cast_until` is set in on_text)"""
        return now < getattr(self, 'cast_until', 0.0)

    def failed(self, behaviour, r):
        """False, and why in the failure list: no helper answer, or the helper's own err"""
        if self.died or not self.alive:
            return False  # the bot died (or lost its connection) while it waited: no answer to wait for
        why = r.get('err') if r else 'no helper answer'
        self.results.count('failures', '%s: %s' % (behaviour, why or 'incomplete answer'), self)
        return False

    async def do_town(self, clock):
        if self.walking():   # O803: the Town Portal, a walk round the temple, an NPC; the walk back is the next `back` need
            ok = await self.go_town(clock, 'a walk round the town')
            await self.ride_check_pz(clock)   # O812: the temple is a protection zone: no bot stays mounted there
            self.style_event('town')
            await self.stroll(clock, 8 + 8 * self.rng().random(), 'walks round the town')
            return ok
        r = await self.helper_says('town', 'town')
        if not r or r.get('err'):
            return self.failed('town', r)
        await self.wander_near()   # O800: a path, not blind steps
        await asyncio.sleep(8)
        if self.errand_rests():   # O992: the rest after a flee or a death is not over: the back rule sends it back
            return True
        r = await self.helper_says('hunt', 'hunt')
        return True if r and not r.get('err') else self.failed('town back to the hunt', r)

    async def do_depot(self, clock):
        if self.walking():
            self.talk_party_or('depot', 'say')   # O804: "vou depot"
            if self.name in PARTY_BUSY:
                return None   # O807: a check holds the bot
            if await self.walk_depot(clock, HomeIO(self, clock)):   # O803: the Town Portal, then the locker beside the temple on foot; O807: the visit
                return True
            self.fallback('depot: the walk to the locker did not arrive')
        r = await self.helper_says('depot', 'depot')
        if not r or r.get('err') or 'locker' not in r:
            return self.failed('depot', r)
        p = r['locker']
        self.conn.send(b'\x82' + struct.pack('<HHB', p['x'], p['y'], p['z']) + struct.pack('<HBB', r['clientId'], r.get('stackpos', 1), 0))
        await asyncio.sleep(3)
        self.conn.send(b'\x87\x00')  # close the container
        if not self.walking() and not self.errand_rests():   # O992
            await self.helper_says('hunt', 'hunt')
        return True

    async def do_shop(self, clock):
        r = None
        if self.walking():   # O803: one of the hall's shops on foot (the Loot Buyer, the Apothecary)
            name = self.rng().choice([n for n, _ in TJ.TRIP_NPCS])
            if await self.reach_npc(clock, name, 'shop'):
                r = {'npc': name}
            else:
                self.fallback('shop: the walk to %s did not arrive' % name)
        if r is None:
            r = await self.helper_says('shop', 'shop')
        if not r or r.get('err') or not r.get('npc'):
            return self.failed('shop', r)
        self.shop_npc, self.shop, self.npc_spoke, self.nothing_to_sell = r['npc'], None, False, False
        await self.open_trade()
        ok = self.shop is not None  # the trade window opened: what the shop system must do
        if self.shop:
            if any(i.get('unset') for i in self.shop):
                self.results.count('failures', SHOP_UNSET, self)
            buy = [i for i in self.shop if i['buy'] > 0]
            buy = [i for i in buy if 'potion' in i['name'].lower()] or buy
            if buy:
                item = min(buy, key=lambda i: i['buy']) if random.random() < 0.5 else random.choice(buy)
                # purchase: u16 id, u8 sub type, u8 amount, u8 ignore capacity, u8 in backpacks
                self.conn.send(b'\x7a' + struct.pack('<HBBBB', item['id'], item['sub'], 1, 0, 0))
            sell = [i for i in self.shop if i['sell'] > 0]
            if sell and random.random() < 0.5:
                item = random.choice(sell)
                # sale: u16 id, u8 sub type, u8 amount, u8 ignore equipped
                self.conn.send(b'\x7b' + struct.pack('<HBBB', item['id'], item['sub'], 1, 1))
            await asyncio.sleep(1)
            self.conn.send(b'\x7c')
        elif self.nothing_to_sell:
            # the Loot Buyer lists what the player carries and buys: a tester with potions and gold only gets his
            # "You carry nothing I buy" (loot_buyer.lua onTradeRequest). Right answer, counted as expected
            self.results.count('failures', SHOP_NOTHING, self)
            ok = True
        else:
            self.results.count('failures', 'shop: no trade window from %s (%s)' % (
                r['npc'], trade_miss(self)), self)
        self.say('bye', NPC_CHANNEL)
        self.shop_npc = None
        if not self.walking() and not self.errand_rests():   # O992
            await self.helper_says('hunt', 'hunt')
        return ok

    TRADE_WAIT = 4.0   # seconds a trade window may take to come after "trade" (a busy server: 1.5 s was too short, O800)

    async def wait_until(self, cond, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.alive and not self.died:
            if cond():
                return True
            await asyncio.sleep(0.1)
        return bool(cond())

    async def open_trade(self):
        """greet the NPC and ask for its trade window as a person does: "hi" (a plain say; the NPC then focuses the player), wait for
        the NPC's greeting, then "trade" in the NPC channel (TALKTYPE_PRIVATE_PN: the NPC library takes a keyword from a focused
        player only from there; the first live run's plain "trade" opened 0 of 164 windows), and wait for the window. O800: the fixed
        1.5 s waits lost the window on a busy server (10 "no trade window from Material Broker (it answered)"): the bot waits up to
        TRADE_WAIT and asks once more, as a person repeats a word the NPC did not take. -> True when the window (or the Loot
        Buyer's "nothing I buy") came"""
        self.shop_unreadable = False
        self.say('hi')
        await self.wait_until(lambda: self.npc_spoke, 3.0)
        await asyncio.sleep(0.3)
        for _ in range(2):
            self.say('trade', NPC_CHANNEL)
            if await self.wait_until(lambda: self.shop is not None or self.nothing_to_sell, self.TRADE_WAIT):
                return True
        return False

    async def do_party(self, clock):
        # not while a party check holds this bot: a random invite, join or leave broke the check's party (local run
        # 2026-10-31: "left the party, the helper still sees 2 members", "joined, the party has 0 members")
        if self.name in PARTY_BUSY:
            return False
        if self.walking():
            return await self.party_life(clock)   # O804: a real party (tester_social.py)
        self.party_step()
        return True

    def other(self):
        ids = [cid for cid in ONLINE if cid != self.cid]
        return ONLINE[random.choice(ids)] if ids else None

    def count(self, key):
        self.results.behaviour('party_' + key, 'tried')

    async def do_pm(self, clock):
        if self.walking():
            return self.chat_word()   # O804: a word that fits, to a friend or a tester near
        other = self.other()
        if not other:
            return False
        self.conn.send(b'\x96\x05' + LT.string(other.name) + LT.string(random.choice(LT.WORDS)))
        return True

    # ---------------------------------------------------------------- O804: parties and talk (tester_social.py)
    talker = None
    chan_open = None
    chan_asked = None
    chan_failed = None
    channels = None
    soc_tick = None
    greet_at = 0.0
    say_after_login = None
    route_hunt_name = None

    def hub(self):
        return social_hub(self.results)

    def talker_of(self):
        if self.talker is None:
            self.talker = SOC.Talker(self.name, self.index, self.persona)
        return self.talker

    def group(self):
        return self.hub().parties.group_of(self.name)

    def fighting(self):
        return self.hunt_since is not None and self.last_progress is not None and time.monotonic() - self.last_progress < 15.0

    def open_channel(self, cid):
        """0x98: the channel `cid` (the party's own is 1); the server's 0xAC confirms it (read)"""
        if self.chan_asked is None:
            self.chan_asked = {}
        if self.chan_open is None:
            self.chan_open = set()
        if self.chan_failed is None:
            self.chan_failed = set()
        if cid is None or cid in self.chan_open or cid in self.chan_asked or cid in self.chan_failed or not self.conn:
            return
        self.chan_asked[cid] = time.monotonic()
        self.conn.send(SOC.pkt_open_asked(cid))

    def talk(self, kind, channel='say', to=None, **kw):
        """one line of `kind` in `channel` ('say', 'party', 'pm', 'trade') when the bot may say one (tester_social.Talker: its pace, a fight, the
        run's cap, no repeat). -> the text or None"""
        if not self.walking() or not self.alive or self.died or not self.conn:
            return None
        h, t, now = self.hub(), self.talker_of(), time.monotonic()
        g = self.group()
        opened = self.chan_open or set()
        if channel == 'party' and (g is None or SOC.PARTY_CHANNEL not in opened):
            channel = 'say'
        trade = SOC.trade_channel(self.channels) if channel == 'trade' else None
        if channel == 'trade' and (trade is None or trade not in opened or now < t.trade_ok):
            return None
        if channel == 'pm' and not to:
            return None
        text = t.line(kind, now, self.fighting(), h.cap, **kw)
        if text is None:
            return None
        if channel == 'say':
            self.conn.send(SOC.pkt_say(text))
        elif channel == 'party':
            self.conn.send(SOC.pkt_channel(SOC.PARTY_CHANNEL, text))
            bots = h.bots()
            h.deliveries.expect('party', self.name, [n for n in g.names() if n in bots and SOC.PARTY_CHANNEL in (bots[n].chan_open or set())],
                                text, now)
        elif channel == 'pm':
            self.conn.send(SOC.pkt_pm(to, text))
            if h.online(to):
                h.deliveries.expect('pm', self.name, [to], text, now)
        else:
            self.conn.send(SOC.pkt_channel(trade, text))
            t.trade_ok = now + SOC.TRADE_GAP
        h.deliveries.spoke(self.name, channel, text, now)
        SOC.count(h.stats['lines'], channel)
        t.last_line = (channel, text)
        self.results.log(self, 'talk', '%s%s: %s' % (channel, (' to ' + to) if channel == 'pm' else '', text))
        return text

    def talk_party_or(self, kind, fallback='say', **kw):
        """a line to the party when the bot is in one, else in `fallback` (a friend online by private message when 'pm')"""
        if self.group() is not None:
            return self.talk(kind, 'party', **kw)
        if fallback == 'pm':
            friends = [f for f in sorted(self.talker_of().friends) if self.hub().online(f)]
            if friends:
                return self.talk(kind, 'pm', to=self.talker_of().rng.choice(friends), **kw)
            return None
        return self.talk(kind, fallback, **kw)

    def near_testers(self, within=SOC.NEAR):
        """[(tiles, bot)] of the testers in game on this floor within `within` tiles, nearest first"""
        out = []
        for b in self.hub().bots().values():
            if b is self:
                continue
            d = SOC.tiles(self.last_pos, getattr(b, 'last_pos', None))
            if d is not None and d <= within:
                out.append((d, b))
        out.sort(key=lambda r: r[0])
        return out

    def social_free(self):
        """a bot another may invite: in game, walking, not held by a check"""
        return bool(self.cid) and self.walking() and self.name not in PARTY_BUSY and not self.stay

    def partner_rows(self):
        P = self.hub().parties
        rows = []
        for b in self.hub().bots().values():
            if b is self:
                continue
            g = P.group_of(b.name)
            rows.append({'name': b.name, 'level': b.level, 'pos': getattr(b, 'last_pos', None), 'hunt': getattr(b, 'route_hunt', None),
                         'free': P.free(b.name) and b.social_free() and not P.invited(b.name)})
            if g is not None and g.size() >= SOC.MAX_SIZE:
                rows[-1]['free'] = False
        return rows

    def social_state(self, now):
        """the facts tester_social.needs weighs"""
        h = self.hub()
        P = h.parties
        g = P.group_of(self.name)
        t = self.talker_of()
        bots = h.bots()
        st = {'others': max(0, len(bots) - 1), 'at_hunt': self.hunt_since is not None,
              'friends': len([f for f in t.friends if f in bots])}
        if g is None:
            waiting = P.waiting_for(self.name, now)
            st['invite_from'] = waiting[0] if waiting else None
            lo, hi = SOC.level_window(self.level, h.rule)
            st['near'] = len([1 for _, b in self.near_testers() if lo <= (b.level or 0) <= hi and P.free(b.name) and b.social_free()])
            return st
        st['role'] = 'leader' if g.leader == self.name else 'member'
        st['size'] = g.size()
        st['since_look'] = now - g.look_at if g.look_at else SOC.LOOK_EVERY
        levels = [getattr(bots.get(n), 'level', None) for n in g.names() if n in bots]
        st['leave_why'] = SOC.leave_reason(g, now, levels, g.leader in bots, h.rule)
        if st['role'] == 'member':
            lb = bots.get(g.leader)
            st['leader_far'] = SOC.tiles(self.last_pos, lb.last_pos) if lb is not None and lb.last_pos and self.last_pos else 0
        else:
            far = [m for m in g.members if m in bots and bots[m].last_pos and not SOC.in_range(self.last_pos, bots[m].last_pos, h.rule)]
            st['member_far'] = far[0] if far else None
        return st

    def invite(self, name):
        """0xA3 to the tester `name` and the bots' own note of it"""
        b = self.hub().bots().get(name)
        if b is None or not b.cid or name in PARTY_BUSY:
            return False
        near = SOC.tiles(self.last_pos, b.last_pos)
        if near is not None and near <= 8:
            self.talk('invite_ask', 'say', name=name)
        else:
            self.talk('invite_ask', 'pm', to=name, name=name)
        # O832: an engine invite never runs out (Party::invitePlayer keeps it until a join, a revoke or the end of the party) and a second
        # invite of one still standing is dropped without a word: the bots' own invite ran out after 15 s or was declined, so the old one
        # is revoked (0xA5) and the invite sent again; a revoke of none changes nothing
        self.conn.send(b'\xA5' + struct.pack('<I', b.cid))
        self.conn.send(b'\xA3' + struct.pack('<I', b.cid))
        self.hub().parties.invite(self.name, name, time.monotonic())
        self.results.log(self, 'party', 'invites %s (L%s)' % (name, b.level))
        return True

    async def party_look(self, g):
        """the leader reads its party (`!tester party`): the member list against the bots' own view, shared experience on and why it is off"""
        h = self.hub()
        look = await self.helper_says('party', 'party', 6.0)
        now = time.monotonic()
        g.look_at = now
        if not isinstance(look, dict) or look.get('err') or self.group() is not g:
            return
        if any(n in PARTY_BUSY for n in g.names()):
            return
        diff = h.parties.compare(g, look.get('leader'), look.get('members'))
        if diff:
            h.finding("the party the helper sees differs from the bots' own view", self.name, diff, self.last_pos)
        if int(look.get('size') or 0) < 2:
            return
        if not look.get('shareActive') and not look.get('leaderBlocked'):
            self.conn.send(b'\xA8\x01')   # the leader's shared experience switch (the engine takes it out of a fight or in a protection zone)
            g.share_on = True
        sh = h.stats['share']
        state, why = SOC.share_reason(look, h.rule)
        sh['looks'] += 1
        if state == 'working':
            sh['working'] += 1
            g.share_off = 0
            return
        SOC.count(sh['off'], why.split(':')[0] if why else 'no reason the helper sees')
        if look.get('shareActive') and not why and g.hunt_since is not None and now - g.hunt_since > SOC.SHARE_GRACE:
            g.share_off += 1
            if g.share_off >= 2:
                g.share_off = 0
                h.finding('shared experience off without a reason', self.name, 'party of %s at its hunt for %d s, switched on, no level, range or '
                          'idle problem the helper sees' % (look.get('size'), now - g.hunt_since), self.last_pos)
        else:
            g.share_off = 0

    async def party_leave(self, why):
        h = self.hub()
        g = self.group()
        if g is None:
            return False
        self.talk('leave', 'party')
        self.conn.send(b'\xA7')
        await asyncio.sleep(1.5)
        look = await self.helper_says('party', 'party', 6.0)
        if isinstance(look, dict) and (look.get('leader') == self.name or self.name in (look.get('members') or [])):
            await self.helper_says('party leave', 'party')   # the engine refuses the leave packet in a fight (Game::playerLeaveParty)
        res, new = h.parties.left(self.name, time.monotonic(), why.split(' (')[0])
        if self.chan_open is not None:
            self.chan_open.discard(SOC.PARTY_CHANNEL)   # the engine closes the party channel of a player that left
        self.results.log(self, 'party', 'left: %s%s' % (why, ', %s leads now' % new if res == 'handover' else ''))
        return True

    async def answer_invite(self, leader):
        """the invite of `leader` reached this bot: join (0xA4) when the levels share and it wants to, read the party back; else decline"""
        h = self.hub()
        P = h.parties
        t = self.talker_of()
        bots = h.bots()
        lb = bots.get(leader)
        if lb is None or not lb.cid:
            P.invites.pop((leader, self.name), None)
            return None
        fits = SOC.shares([self.level, lb.level], h.rule) and P.group_of(leader) is not None
        if not fits or t.rng.random() > 0.85:
            P.invites.pop((leader, self.name), None)
            h.stats['parties']['declined'] += 1
            self.talk('decline', 'pm', to=leader)
            return True
        self.conn.send(b'\xA4' + struct.pack('<I', lb.cid))
        await asyncio.sleep(SOC.JOIN_LOOK)
        look = await self.helper_says('party', 'party', 6.0)
        if not isinstance(look, dict) or look.get('err'):
            return None
        if self.name in (look.get('members') or []):
            P.joined(self.name, leader, time.monotonic())
            g = P.group_of(self.name)
            for n in (g.names() if g is not None else []):
                if n != self.name and n in bots:
                    t.friends.add(n)
                    bots[n].talker_of().friends.add(self.name)
            self.open_channel(SOC.PARTY_CHANNEL)
            lb.open_channel(SOC.PARTY_CHANNEL)
            self.results.log(self, 'party', 'joined the party of %s' % leader)
            self.talk('accept', 'say')
            return True
        P.invites.pop((leader, self.name), None)
        h.stats['parties']['refused_joins'] += 1
        h.finding('a join the server refused', self.name, 'joined %s after its invite; the helper sees leader %s, %s member(s)' % (
            leader, look.get('leader'), look.get('size')), self.last_pos)
        return False

    async def party_life(self, clock):
        """O804: one step of party life: answer an invite, look for a party (invite a near tester of a level that shares, or ask for one),
        follow the leader, wait for a member, read the party, leave when it is over. -> True / False / None (not judged)"""
        h = self.hub()
        P = h.parties
        now = time.monotonic()
        t = self.talker_of()
        bots = h.bots()
        g = P.group_of(self.name)
        me = {'name': self.name, 'level': self.level, 'pos': self.last_pos, 'hunt': self.route_hunt}
        if g is None:
            waiting = P.waiting_for(self.name, now)
            if waiting:
                return await self.answer_invite(waiting[0])
            if P.invited(self.name):
                return None   # its invite still stands
            prefer = t.asked_by[0] if t.asked_by and now - t.asked_by[1] < 60 else None
            name = SOC.pick_partner(me, self.partner_rows(), t.rng, h.rule, prefer)
            if name is None:
                hunt = self.route_hunt_name or ''
                if t.rng.random() < 0.1 and SOC.trade_channel(self.channels) is not None:
                    self.open_channel(SOC.trade_channel(self.channels))
                    self.talk('lf_party', 'trade', hunt=hunt)
                else:
                    self.talk('lf_party', 'say', hunt=hunt)
                return None
            return self.invite(name)
        lb = bots.get(g.leader)
        levels = [getattr(bots.get(n), 'level', None) for n in g.names() if n in bots]
        why = SOC.leave_reason(g, now, levels, lb is not None, h.rule)
        if why:
            return await self.party_leave(why)
        self.open_channel(SOC.PARTY_CHANNEL)
        if g.leader != self.name:
            lp = getattr(lb, 'last_pos', None)
            d = SOC.tiles(self.last_pos, lp)
            if lp is not None and self.last_pos is not None and d is None:
                if lb.hunt_since is not None and self.hunt_since is None:
                    self.live_set(goal='Party', why='the leader %s hunts on another floor: to a hunt first' % g.leader)
                    await self.go_hunt(clock, 'the leader %s hunts' % g.leader)
                return None
            if lp is not None and d is not None and d > SOC.FOLLOW:
                self.live_set(goal='Party', why='the leader %s is %d tiles away: walks to it' % (g.leader, d),
                              plan=['Walk to %s' % g.leader, 'Hunt next to it'])
                how = await self.walk_to('toward %d %d %d' % tuple(lp), clock)
                d2 = SOC.tiles(self.last_pos, getattr(lb, 'last_pos', None))
                if how == 'foot' or (d2 is not None and d2 <= SOC.FOLLOW + 2):
                    if lb.hunt_since is not None:
                        await self.helper_says('hunt here', 'hunt')   # its spot is the leader's now
                    return True
                if d2 is not None and d2 > 2 * SOC.FOLLOW:
                    self.talk('wait', 'party')
                return None
            if self.fighting() and t.rng.random() < 0.25:
                self.talk('pull', 'party')
            elif self.mana is not None and self.mana_max and self.mana < 0.15 * self.mana_max and t.rng.random() < 0.4:
                if self.talk('no_pot', 'party'):
                    self.thub().short[self.name] = time.monotonic()   # O805: a party member near may give it potions
            await self.stroll(clock, 2.0 + 2.0 * t.rng.random(), 'next to the leader')
            return True
        # the leader keeps the hunt; it fills the party, reads it, waits for a member that fell back
        if g.size() + len(P.invited(self.name)) < g.goal:
            name = SOC.pick_partner(me, self.partner_rows(), t.rng, h.rule)
            if name is not None:
                self.invite(name)
        if now - g.look_at >= SOC.LOOK_EVERY:
            await self.party_look(g)
        far = [m for m in g.members if m in bots and bots[m].last_pos and not SOC.in_range(self.last_pos, bots[m].last_pos, h.rule)]
        if far:
            self.talk('come_back', 'party', name=far[0])
            self.live_set(goal='Party', why='waits for %s, who fell back' % far[0], plan=['Wait near here', 'Then hunt on together'])
            await self.stroll(clock, 4.0 + 3.0 * t.rng.random(), 'waits for %s' % far[0])
        elif g.rest_until > now:
            self.talk('rest', 'party')
        return True

    def chat_word(self):
        """O804: a word to a friend online (private), else a greeting to a tester near; None (not judged) when nobody is there"""
        h = self.hub()
        t = self.talker_of()
        friends = [f for f in sorted(t.friends) if h.online(f)]
        if friends:
            return True if self.talk('friend', 'pm', to=t.rng.choice(friends)) else None
        near = self.near_testers(8)
        gr, now = self.tu_greets(), time.monotonic()
        for _, b in near:   # O819: a tester near whose pair has not greeted within the hour
            if not gr.greet(self.name, b.name, now):
                self.tu_stats()['greet_skipped'] += 1
                continue
            t.greeted[b.name] = now
            return True if self.talk('greet', 'say', name=b.name) else None
        return None

    def heard(self, plain):
        """O804: the lines of other testers in a message from the server: deliveries, counts, an answer after its typing time"""
        h = self.hub()
        bots = h.bots()
        t = self.talker_of()
        now = time.monotonic()
        for row in SOC.parse_talk(plain):
            who = row['name']
            if who == self.name or who not in bots:
                continue
            ch = SOC.channel_of(row)
            if ch is None:
                continue
            SOC.count(h.stats['heard'], 'channel' if ch.startswith('channel:') else ch)
            if ch in ('pm', 'party'):
                h.deliveries.heard(self.name, who, row['text'], ch)
            if SOC.is_answer(row['text']) or TT.is_deal_line(row['text']):   # O805: a deal's line is answered by the deal
                continue
            g = h.parties.group_of(self.name)
            lo, hi = SOC.level_window(self.level, h.rule)
            kind = SOC.answers(row['text'], 'trade' if ch.startswith('channel:') else ch, t, self.name.lower() in row['text'].lower(),
                               free=g is None and self.name not in PARTY_BUSY, fits=lo <= (bots[who].level or 0) <= hi)
            if kind is None:
                continue
            if kind == 'yes_party':
                t.asked_by = (who, now)
            if kind == 'greet_back' and not self.tu_greets().may_answer(self.name, who, now):
                self.tu_stats()['greet_skipped'] += 1   # O819: one answer to a greeting, no greeting back and forth
                continue
            t.schedule(now, 'pm' if ch.startswith('channel:') else ch, who, kind)

    def social_read(self, plain):
        """O804: what the client gets for parties and talk: the lines of other testers, the channel list and the opened channels, the invite
        shield of a leader that invited this bot"""
        if b'\xaa' in plain:
            self.heard(plain)
        if b'\xab' in plain:
            ch = SOC.parse_channels(plain)
            if ch:
                self.channels = ch
        if b'\xac' in plain and self.chan_asked:
            for cid in SOC.parse_opened(plain, list(self.chan_asked)):
                self.chan_open.add(cid)
                self.chan_asked.pop(cid, None)
        if b'\x91' in plain:
            h = self.hub()
            for (leader, member), v in list(h.parties.invites.items()):
                if member == self.name and v.get('seen') is None:
                    lb = h.bots().get(leader)
                    if lb is not None and SOC.shield_invited(plain, lb.cid):
                        h.parties.seen(self.name, leader, time.monotonic())

    def social_text(self, text):
        """O804: a server text: an invite that reached this bot, a line of its the server refused, a join the engine refused"""
        h = self.hub()
        now = time.monotonic()
        leader = SOC.invite_seen(text)
        if leader:
            h.parties.seen(self.name, leader, now)
            return
        r = h.deliveries.refused(self.name, text, now)
        if r:
            kind, channel, line = r
            SOC.count(h.stats['refused'], kind)
            h.finding('a line the server refused (%s)' % kind, self.name, '%s "%s": %s' % (channel, line, text[:80]), self.last_pos)

    def talk_tick(self, now):
        """O804, in the guard loop: the answers whose typing time is over, a greeting to a tester that came near, the hunt time in a party,
        the run's party and delivery rules once a second"""
        if not self.walking() or not self.alive or self.died:
            return
        h = self.hub()
        h.tick(now)
        self.trade_tick(now)   # O805: sale lines that never came, deals nobody plays
        self.ghub().tick(now, h.bots())   # O808: guild lines that never came, wars the server should have ended
        t = self.talker_of()
        last, self.soc_tick = self.soc_tick, now
        g = h.parties.group_of(self.name)
        if last is not None and self.hunt_since is not None:
            dt = min(5.0, now - last)
            h.stats['hunt_s'] += dt
            if g is not None and g.size() >= 2:
                h.stats['hunt_party_s'] += dt
        if g is not None and self.back_at:
            g.rest_until = max(g.rest_until, now + SOC.REST_TOGETHER)   # a member fled or died: the party rests together
        for _, ch, to, kind, _about in t.due(now):
            if self.talk(kind, ch, to=to, name=to):
                h.stats['replies'] += 1
        if self.say_after_login and now >= self.say_after_login[0]:
            kind = self.say_after_login[1]
            self.say_after_login = None
            self.talk_party_or(kind, 'pm')
        if now >= self.greet_at:
            self.greet_at = now + 5.0
            gr = self.tu_greets()   # O819: one greeting per pair of bots per hour (whoever greets first), never back and forth
            for _, b in self.near_testers(6):
                if t.may_greet(b.name, now) and (g is None or b.name not in g.names()) and gr.may_greet(self.name, b.name, now):
                    t.greeted[b.name] = now
                    if t.rng.random() < 0.5 and gr.greet(self.name, b.name, now):
                        self.talk('greet', 'say', name=b.name)
                    break
        asked = self.chan_asked or {}
        for cid, at in list(asked.items()):
            if now - at > 10.0:
                asked.pop(cid, None)
                self.chan_failed = (self.chan_failed or set()) | {cid}   # asked once a session: one finding, not one every 10 s
                h.finding('a channel the server did not open', self.name, 'channel %d asked (0x98), no 0xAC in 10 s' % cid, self.last_pos)

    # ---------------------------------------------------------------- O808: guilds and wars (tester_guild.py)
    guild_step_at = None
    guild_login_at = None
    guild_verify = None      # the change of its guild rows a new login must show (read back with `!tester closed`)
    guild_skull = None
    guild_hall_at = -1e9
    guild_mismatch = 0
    guild_attack_seq = 0

    def ghub(self):
        return guild_hub(self.results, getattr(self, 'args', None))

    async def guild_sql(self, statements):
        """the website's rows (guild_* tables) written by the run's process, off the event loop; True when the database took them"""
        if not statements:
            return True
        return await asyncio.get_event_loop().run_in_executor(None, sql_try, statements)

    async def guild_tables(self):
        h = self.ghub()
        if h.present is None:
            got = await asyncio.get_event_loop().run_in_executor(None, sql_rows_try, [
                "SELECT `TABLE_NAME` FROM `information_schema`.`TABLES` WHERE `TABLE_SCHEMA` = DATABASE() AND (`TABLE_NAME` LIKE 'guild%' "
                "OR `TABLE_NAME` LIKE 'chaos_guild%');"])
            h.present = {r[0] for r in got if r} if got is not None else set()
        return h.present

    def guild_login(self):
        """a new session: the guild channel (0) is opened when the bot is in a guild; the read-back of a change waits RELOG_LOOK seconds"""
        self.guild_login_at = time.monotonic()
        self.guild_skull = None
        if self.walking() and self.ghub().reg.guild_of(self.name) is not None:
            self.open_channel(TG.CHANNEL)

    def guild_state(self, now):
        """the facts tester_guild.needs weighs (empty: no guild life now: the switch is off, the bot is held, not a walking run)"""
        if not self.walking() or self.name in PARTY_BUSY or self.stay:
            return {}
        h = self.ghub()
        if not h.on(now):
            return {}
        reg = h.reg
        st = {'on': True, 'since': None if self.guild_step_at is None else now - self.guild_step_at}
        if reg.relog.get(self.name):
            st['relog'] = reg.relog[self.name]
            return st
        if self.guild_verify and self.guild_login_at is not None and now - self.guild_login_at >= TG.RELOG_LOOK:
            st['verify'] = self.guild_verify
            return st
        g = reg.guild_of(self.name)
        bots = self.hub().bots()
        if g is None:
            inv = reg.invite_of(self.name, now)
            st['invite'] = inv[0] if inv else None
            free = sorted((b for b in bots.values() if reg.of.get(b.name) is None and b.social_free()),
                          key=lambda b: (-TG.founder_score(b.persona), b.name))
            wanted = TG.founders_wanted(len(free) + sum(1 for b in bots.values() if reg.of.get(b.name)), len(reg.guilds))
            names = [b.name for b in free]
            st['may_found'] = self.name in names and TG.may_found(self.persona, names.index(self.name), wanted)
            st['door'] = h.hall_portal is not None and self.rng().random() < 0.05
            return st
        rank = g.members.get(self.name, 1)
        st.update(guild=g.name, rank=rank)
        w = reg.war_of(g.name)
        st['war'] = w.enemy(g.name) if w is not None else None
        if TG.can('accept', rank, h.cfg):
            st['offer'] = next((x.a for x in reg.wars.values() if x.status == 'pending' and x.b == g.name), None)
            if w is None and self.level >= int(h.cfg['war']['minLevel']):
                levels = {b.name: b.level for b in bots.values()}
                pairs = [p for p in TG.war_pairs(reg, levels, now) if g.name in p]
                st['pair'] = next((b if a == g.name else a for a, b in pairs), None)
        return st

    async def do_guild(self, clock):
        """O808: one step of guild life (tester_guild.py): a new login after a change of its rows, the read-back, an invite answered, a guild
        founded, a war answered, fought, given up or declared, a look at the guild (members, ranks, bank, chat), an invite, a rank, a kick,
        a leave, the hall, the guild boss. -> True / False / None (not judged)"""
        if not self.walking() or self.name in PARTY_BUSY:
            return None
        now = time.monotonic()
        h = self.ghub()
        st = self.guild_state(now)
        if not st:
            return None
        self.guild_step_at = now
        reg = h.reg
        await self.guild_tables()
        if st.get('relog'):
            why = reg.relog.pop(self.name)
            self.guild_verify = why
            h.stats['guilds']['relogs'] += 1
            self.live_set(goal='Guild', why='%s: logs out and in again (the engine reads the guild at login)' % why)
            return await self.do_relog(clock)
        if st.get('verify'):
            return await self.guild_read_back()
        g = reg.guild_of(self.name)
        if g is None:
            if st.get('invite'):
                return await self.guild_answer(now)
            if st.get('may_found'):
                return await self.guild_found(now)
            if st.get('door'):
                return await self.guild_door(clock)
            return None
        if st.get('offer'):
            return await self.guild_war_answer(clock, g, st['offer'])
        w = reg.war_of(g.name)
        if w is not None:
            await self.guild_war_look(clock, g)
            w = reg.war_of(g.name)
            if w is not None and TG.can('surrender', st['rank'], h.cfg) and TG.surrender_due(w, g.name, now, self.clock_ref()['until'] - now):
                return await self.guild_war_end(clock, g, w)
            if w is not None:
                return await self.guild_war_fight(clock, g, w)
        if st.get('pair'):
            return await self.guild_declare(clock, g, st['pair'])
        return await self.guild_routine(clock, g, st['rank'])

    def guild_say(self, kind, **kw):
        """a guild line (tester_guild.LINES) in the guild channel; the members whose channel is open are waited for (their delivery)"""
        h = self.ghub()
        if not self.walking() or not self.alive or self.died or not self.conn:
            return None
        g = h.reg.guild_of(self.name)
        if g is None or TG.CHANNEL not in (self.chan_open or set()):
            return None
        now = time.monotonic()
        t = self.talker_of()
        text = TG.guild_line(t, kind, now, self.hub().cap, **kw)
        if text is None:
            return None
        self.conn.send(SOC.pkt_channel(TG.CHANNEL, text))
        bots = self.hub().bots()
        h.deliveries.expect('guild', self.name, [n for n in g.members if n in bots and TG.CHANNEL in (bots[n].chan_open or set())
                                                 and not h.reg.relog.get(n)], text, now)
        h.stats['lines'] += 1
        t.last_line = ('guild', text)
        self.results.log(self, 'talk', 'guild: %s' % text)
        return text

    def guild_read(self, plain):
        """O808, from the server's messages: guild channel lines of other testers (their delivery), the bot's own skull (0x90)"""
        if not self.walking():
            return
        h = self.ghub()
        if b'\x90' in plain and self.cid:
            s = TG.parse_skull(plain, self.cid)
            if s is not None:
                self.guild_skull = s
        if b'\xaa' not in plain or not h.deliveries.pending:
            return
        for row in SOC.parse_talk(plain):
            if SOC.channel_of(row) == 'channel:%d' % TG.CHANNEL and row.get('name') != self.name:
                h.stats['heard'] += 1
                h.deliveries.heard(self.name, row.get('name'), row.get('text'), 'guild')

    async def guild_read_back(self):
        """the helper's view of the bot's own guild after the new login (`!tester closed`: guild name, rank level, side) against the bots'
        own view; a change the server did not take is a finding"""
        h = self.ghub()
        why, self.guild_verify = self.guild_verify, None
        r = await self.helper_says('closed', 'closed', 6.0)
        if not isinstance(r, dict) or r.get('err'):
            return None
        g = h.reg.guild_of(self.name)
        diff = TG.helper_diff(g.name if g else None, g.members.get(self.name) if g else None, r)
        if diff:
            h.finding('a guild change the server did not take at the login', self.name, '%s: %s' % (why, diff), self.last_pos)
            return False
        if g is not None:
            self.open_channel(TG.CHANNEL)
            await asyncio.sleep(1.0)
            if why.startswith('joined'):
                self.guild_say('joined')
            elif why.startswith('founded'):
                self.guild_say('hello')
        return True

    async def guild_found(self, now):
        h = self.ghub()
        name = TG.guild_name(self.rng(), list(h.reg.guilds))
        if name is None:
            return None
        self.live_set(goal='Guild', why='founds %s on the website (leader-minded, few guilds yet)' % name,
                      plan=['Write the guild rows as the website does', 'Log out and in again', 'Invite testers it partied with'])
        if not await self.guild_sql(TG.found_statements(name, self.name)):
            h.finding('the website rows of a guild could not be written', self.name, 'found %s' % name)
            return False
        h.reg.founded(name, self.name, now)
        h.stats['names'].append(name)
        self.results.log(self, 'guild', 'founded %s' % name)
        return True

    async def guild_answer(self, now):
        h = self.ghub()
        inv = h.reg.invite_of(self.name, now)
        if not inv:
            return None
        guild, _, by = inv
        t = self.talker_of()
        if TG.wants_join(self.persona, t.rng, by in t.friends):
            if not await self.guild_sql(TG.join_statements(guild, self.name, h.present)):
                h.finding('the website rows of a join could not be written', self.name, 'join %s' % guild)
                return False
            h.reg.joined(self.name, guild, now)
            self.talk('accept', 'pm', to=by)
            self.results.log(self, 'guild', 'joined %s (invited by %s)' % (guild, by))
            return True
        await self.guild_sql(TG.uninvite_statements(self.name, h.present))
        h.reg.declined(self.name)
        self.talk('decline', 'pm', to=by)
        self.results.log(self, 'guild', 'declined the invite of %s' % guild)
        return True

    async def guild_routine(self, clock, g, rank):
        """a look at the guild window (members against the bots' view, the bank), then one more thing by chance: an invite, a rank, a kick,
        a leave, a deposit, a line, the hall, the guild boss"""
        h = self.ghub()
        reg = h.reg
        now = time.monotonic()
        rng = self.rng()
        bots = self.hub().bots()
        state = await self.guild_look(clock, g)
        war = reg.war_of(g.name)
        min_war = int(h.cfg['war']['minMembers'])
        if TG.can('invite', rank) and g.size() + sum(1 for v in reg.invites.values() if v[0] == g.name) < g.goal:
            t = self.talker_of()
            cands = [{'name': b.name, 'level': b.level, 'free': reg.of.get(b.name) is None and b.name not in reg.invites and b.social_free()}
                     for b in bots.values() if b is not self]
            name = TG.pick_invitee(cands, rng, t.friends, list(t.greeted))
            if name is not None and await self.guild_sql(TG.invite_statements(g.name, name, h.present)):
                reg.invite(g.name, name, self.name, now)
                self.talk('invite_ask', 'pm', to=name, name=name)
                self.results.log(self, 'guild', 'invites %s into %s' % (name, g.name))
                return True
        if rank == 3 and len(g.vices()) < TG.MAX_VICE:
            ready = sorted(n for n, r in g.members.items() if r == 1 and now - g.joined.get(n, now) >= TG.PROMOTE_AFTER)
            if ready and rng.random() < 0.5:
                n = rng.choice(ready)
                if await self.guild_sql(TG.rank_statements(g.name, n, 2)):
                    reg.ranked(n, 2)
                    self.guild_say('promo', name=n)
                    self.results.log(self, 'guild', '%s named vice-leader' % n)
                    return True
        step = TG.GUILD_GAP / 3600.0
        lower = sorted(n for n, r in g.members.items() if n != self.name and TG.can('kick', rank, h.cfg, r))
        if lower and rng.random() < TG.KICK_PER_HOUR * step * len(lower) and not (war is not None and g.size() <= min_war):
            n = rng.choice(lower)
            if await self.guild_sql(TG.leave_statements(g.name, n)):
                reg.left(n, 'kick')
                self.results.log(self, 'guild', 'kicked %s from %s' % (n, g.name))
                return True
        if TG.can('leave', rank) and rng.random() < TG.LEAVE_PER_HOUR * step and not (war is not None and g.size() <= min_war):
            self.guild_say('leave')
            if await self.guild_sql(TG.leave_statements(g.name, self.name)):
                reg.left(self.name, 'leave')
                self.results.log(self, 'guild', 'left %s' % g.name)
                return True
        roll = rng.random()
        if roll < 0.25 and isinstance(state, dict) and TG.can('deposit', rank, h.cfg):
            return await self.guild_deposit(clock, g, state)
        if roll < 0.4 and now - self.guild_hall_at >= TG.HALL_GAP:
            return await self.guild_hall(clock, g, rank)
        if roll < 0.5 and rank == 3 and g.boss_tries < TG.BOSS_TRIES and self.level >= int(h.cfg['boss']['minLevel']):
            return await self.guild_boss(clock, g)
        if roll < 0.75:
            self.guild_say('hello')
        return True if state is not None else None

    async def guild_look(self, clock, g):
        """the guild window (opcode guild, `refresh`): its member list and ranks against the bots' own view (two looks in a row before a
        finding); -> the window's `guild` table or None"""
        h = self.ghub()
        r = await KeyIO(self, clock).request('guild', 'refresh', {}, ['state', 'none'], 6.0)
        if not isinstance(r, dict):
            return None
        h.stats['guilds']['looks'] += 1
        data = r.get('data') or {}
        if r.get('action') == 'none' or not isinstance(data.get('guild'), dict):
            if self.guild_verify is None and not h.reg.relog.get(self.name):
                self.guild_mismatch += 1
                if self.guild_mismatch >= TG.MISMATCH_LOOKS:
                    self.guild_mismatch = 0
                    h.finding('the guild window shows no guild for a member', self.name, "in %s by the bots' view" % g.name, self.last_pos)
            return None
        diff = TG.members_diff(g.members, data.get('members'))
        if data['guild'].get('name') != g.name:
            diff = 'the window shows %s' % data['guild'].get('name')
        if diff and not any(h.reg.relog.get(n) for n in g.members):
            self.guild_mismatch += 1
            if self.guild_mismatch >= TG.MISMATCH_LOOKS:
                self.guild_mismatch = 0
                h.finding("the guild window's members differ from the bots' own view", self.name, '%s: %s' % (g.name, diff), self.last_pos)
        else:
            self.guild_mismatch = 0
        g.bank = data['guild'].get('bank')
        return data['guild']

    async def guild_deposit(self, clock, g, state):
        h = self.ghub()
        amount = max(int(h.cfg['bank']['minDeposit']), self.rng().randint(*TG.DEPOSIT))
        before = state.get('bank')
        r = await KeyIO(self, clock).request('guild', 'deposit', {'amount': amount}, ['message'], 6.0)
        if not isinstance(r, dict):
            return None
        ok = bool((r.get('data') or {}).get('ok'))
        await asyncio.sleep(0.5)
        after = await self.guild_look(clock, g)
        moved = TG.bank_moved(before, (after or {}).get('bank'), amount, ok)
        if moved:
            h.finding('guild bank gold not moved', self.name, moved, self.last_pos)
        if ok:
            h.stats['guilds']['deposits'] += 1
            h.stats['guilds']['deposited'] += amount
            self.guild_say('bank')
        return ok

    def step_onto(self, dest):
        """one step from where the bot stands onto `dest` (a neighbour tile: the portal the path ended next to)"""
        p = self.last_pos
        if not p or not isinstance(dest, dict) or not self.conn:
            return False
        dx = max(-1, min(1, int(dest.get('x', p[0])) - int(p[0])))
        dy = max(-1, min(1, int(dest.get('y', p[1])) - int(p[1])))
        if (dx, dy) not in STEP_BYTES:
            return False
        self.conn.send(bytes([STEP_BYTES[(dx, dy)]]))
        self.moved()
        return True

    async def guild_hall(self, clock, g, rank):
        """the guild hall: the leader buys the free hall of a tester guild (the guild window), a member walks to the Guild Hall Portal by the
        engine path, steps in and looks round; the helper's `guildboss hall` only when the walk does not take it there (a counted fallback)"""
        h = self.ghub()
        self.guild_hall_at = time.monotonic()
        a = await self.helper_says('guildboss state', 'guildboss', 6.0)
        if not isinstance(a, dict) or a.get('err'):
            return None
        if not a.get('hasHall'):
            if rank != 3:
                return None
            r = await KeyIO(self, clock).request('guild', 'buyHall', {'from': 'bank'}, ['message'], 6.0)
            if r is None:
                return None
            d = r.get('data') or {}
            if not d.get('ok') and TG.refusal_kind(d.get('text')) == 'refused':
                h.finding('a tester guild could not take its free hall', self.name, str(d.get('text', ''))[:90], self.last_pos)
            g.hall = bool(d.get('ok')) or g.hall
            return bool(d.get('ok'))
        self.live_set(goal='Guild hall', why='a visit to the hall of %s' % g.name, plan=['Walk to the Guild Hall Portal', 'Step in, look round'])
        if not a.get('inHall'):
            await self.go_town(clock, 'to the Guild Hall Portal')
            for _ in range(4):
                p = await self.helper_says('guildboss path', 'guildboss', 6.0)
                if not isinstance(p, dict) or p.get('err'):
                    break
                if isinstance(p.get('dest'), dict):
                    h.hall_portal = p['dest']
                steps = TX.raid_path_steps(p.get('path'))
                if p.get('here') or not steps:
                    self.step_onto(p.get('dest'))
                    await asyncio.sleep(1.5)
                    break
                await self.walk_path(steps)
            a = await self.helper_says('guildboss state', 'guildboss', 6.0)
        if not (isinstance(a, dict) and a.get('inHall')):
            got = await self.helper_says('guildboss hall', 'guildboss', 6.0)
            self.fallback('guild hall: the walk did not take it in')
            if not (isinstance(got, dict) and got.get('inHall')):
                return False
        h.stats['guilds']['hall_visits'] += 1
        self.guild_say('hall')
        await self.stroll(clock, 5.0 + 4.0 * self.rng().random(), 'looks round the guild hall')
        await self.go_town(clock, 'out of the guild hall')
        return True

    async def guild_door(self, clock):
        """a tester of no guild tries the Guild Hall Portal: it must not take it into a hall"""
        h = self.ghub()
        dest = h.hall_portal
        if not dest:
            return None
        why = await self.walk_to('toward %d %d %d' % (int(dest['x']), int(dest['y']), int(dest['z'])), clock)
        if why != 'foot':
            return None
        self.step_onto(dest)
        await asyncio.sleep(2.0)
        if TG.in_hall_area(self.last_pos, h.cfg):
            h.finding('a guild hall portal let a non-member in', self.name, 'stood at %s' % (self.last_pos,), self.last_pos)
            await self.go_town(clock, 'out of a hall it should not be in')
            return False
        return True

    async def guild_boss(self, clock, g):
        """the guild boss with the bot's guild (tester_checks.check_closed_guildboss: the free hall, the Summoning Stone, Gorvath), once a
        guild and run; the bot is held (PARTY_BUSY) while it plays"""
        h = self.ghub()
        g.boss_tries += 1
        h.stats['boss']['tries'] += 1
        self.guild_say('boss')
        PARTY_BUSY.update([self.name])
        try:
            res = await TX.check_closed_guildboss(CheckIO(self, clock), self.name, self.cls, self.level)
            status, text = res.status, res.detail
        except Exception as e:  # noqa: BLE001 - the run goes on; the report names it
            status, text = 'error', str(e)[:80]
        finally:
            PARTY_BUSY.discard(self.name)
        SOC.count(h.stats['boss']['results'], str(status))
        self.results.log(self, 'guild', 'guild boss: %s %s' % (status, text))
        return status != 'error'

    async def guild_war_look(self, clock, g):
        """the guild war window (opcode guildWar, `refresh`): offers, the active war and its score, the end; the score against the kills the
        bots expect -> the state data or None"""
        h = self.ghub()
        r = await KeyIO(self, clock).request('guildWar', 'refresh', {'tab': 'wars'}, ['state'], 6.0)
        if not isinstance(r, dict):
            return None
        data = r.get('data') or {}
        now = time.monotonic()
        for ev, w in TG.sync_wars(h.reg, g.name, data, now):
            self.results.log(self, 'guild', 'war %s: %s (%s against %s)' % (w.id, ev, w.a, w.b))
            if ev == 'ended':
                self.guild_say('peace', guild=w.enemy(g.name))
        for w in h.reg.wars.values():
            if g.name in (w.a, w.b) and w.status in ('active', 'ended'):
                bad = h.book.check(w, g.name, w.kills.get(g.name, 0))
                if bad:
                    h.finding(bad[0], self.name, 'war %s: %s' % (w.id, bad[1]), self.last_pos)
                    h.book.expected[(w.id, g.name)] = w.kills.get(g.name, 0)   # one finding per difference
        h.stats['wars']['frags_shown'] = sum(sum(w.kills.values()) for w in h.reg.wars.values())
        h.stats['wars']['frags_expected'] = sum(h.book.expected.values())
        return data

    async def guild_declare(self, clock, g, target):
        h = self.ghub()
        now = time.monotonic()
        info = TG.declare_info(h.reg, g.name, target, now, g.members.get(self.name, 1), self.level)
        if TG.declare_error(info, h.cfg):
            return None
        before = await self.guild_war_look(clock, g)
        terms = TG.war_terms(h.cfg)
        self.live_set(goal='Guild war', why='declares war on %s (close strength)' % target,
                      plan=['Declare in the Guild Wars window', 'Wait for the answer', 'Gather in the PvP place'])
        r = await KeyIO(self, clock).request('guildWar', 'declare', dict(terms, target=target), ['message'], 6.0)
        if not isinstance(r, dict):
            return None
        d = r.get('data') or {}
        g.declared_at = now
        after = await self.guild_war_look(clock, g)
        if d.get('ok'):
            self.guild_say('war', guild=target)
            return True
        text = str(d.get('text', ''))[:90]
        if TG.refusal_kind(text) == 'refused':
            h.finding('a war declare refused when the rules allow it', self.name, '%s against %s: %s' % (g.name, target, text), self.last_pos)
        paid = TG.stake_paid(((before or {}).get('guild') or {}).get('bank'), ((after or {}).get('guild') or {}).get('bank'), False)
        if paid:
            h.finding('a war declare refused with its cost paid', self.name, paid, self.last_pos)
        return False

    async def guild_war_answer(self, clock, g, enemy):
        h = self.ghub()
        w = next((x for x in h.reg.wars.values() if x.status == 'pending' and x.b == g.name and x.a == enemy), None)
        if w is None:
            return None
        r = await KeyIO(self, clock).request('guildWar', 'accept', {'id': w.id}, ['message'], 6.0)
        if not isinstance(r, dict):
            return None
        d = r.get('data') or {}
        await self.guild_war_look(clock, g)
        if d.get('ok'):
            self.guild_say('war', guild=enemy)
            return True
        text = str(d.get('text', ''))[:90]
        if TG.refusal_kind(text) == 'refused':
            h.finding('a war accept refused when the rules allow it', self.name, 'war %s of %s: %s' % (w.id, enemy, text), self.last_pos)
        return False

    async def guild_war_end(self, clock, g, w):
        h = self.ghub()
        r = await KeyIO(self, clock).request('guildWar', 'surrender', {'id': w.id}, ['message'], 6.0)
        if not isinstance(r, dict):
            return None
        d = r.get('data') or {}
        await self.guild_war_look(clock, g)
        if d.get('ok'):
            h.reg.ended(w.id, time.monotonic(), 'surrender')
            self.results.log(self, 'guild', 'surrendered the war %s against %s' % (w.id, w.enemy(g.name)))
            return True
        text = str(d.get('text', ''))[:90]
        if TG.refusal_kind(text) == 'refused':
            h.finding('a war surrender refused when the rules allow it', self.name, 'war %s: %s' % (w.id, text), self.last_pos)
        return False

    async def guild_war_fight(self, clock, g, w):
        """the war in the PvP place of the testers (the Marches): with its guild's members in a party (O804), the bot attacks only members of
        the enemy guild that are testers in the same place (tester_guild.fight_targets); a foe beaten there is a defeat, not a death, so no war
        kill is expected; a player in the place, a hit on a player cancelled, a skull after the fight are findings"""
        h = self.ghub()
        bots = self.hub().bots()
        enemy = w.enemy(g.name)
        eg = h.reg.guilds.get(enemy)
        enemies = sorted(eg.members) if eg else []
        if not any(n in bots for n in enemies):
            return None   # no enemy member in game
        P = self.hub().parties
        if self.group() is None and not P.invited(self.name):   # O804: the guild's members gather in a party
            mates = [n for n in sorted(g.members) if n != self.name and n in bots and bots[n].social_free() and P.free(n)]
            if mates:
                self.invite(mates[0])
        self.guild_say('gather')
        self.live_set(goal='Guild war', why='%s at war with %s: to the PvP place with the members' % (g.name, enemy),
                      plan=['To the temple', 'Into the Marches', 'Fight only members of %s' % enemy, 'Back to town'])
        if not await self.go_town(clock, 'to the PvP place for the war'):
            return None
        await KeyIO(self, clock).request('pvpZone', 'enter', {'accept': True}, ['*'], 6.0)
        h.stats['wars']['fights'] += 1
        t0 = time.monotonic()
        first, kills0, cancelled0, inside_seen, place = None, None, None, False, None
        left_alone = set()
        while time.monotonic() - t0 < TG.WAR_FIGHT and self.alive and not self.died and not self.clock_ref()['stop']:
            s = await self.helper_says('pvp state', 'pvp', 6.0)
            if not isinstance(s, dict) or s.get('err'):
                break
            zone = s.get('zone') or {}
            if not zone.get('inside'):
                if inside_seen or time.monotonic() - t0 > 12.0:
                    break
                await asyncio.sleep(2.0)
                continue
            inside_seen = True
            place = s.get('place') or 'zone'
            kills0 = int(zone.get('kills') or 0) if kills0 is None else kills0
            cancelled0 = int(s.get('cancelledPlayer') or 0) if cancelled0 is None else cancelled0
            if int(zone.get('others') or 0) > 0:
                h.finding("a player in the testers' PvP place during a war", self.name, '%s player(s) in the %s' % (zone['others'], place),
                          self.last_pos)
            foes = [dict(f, place=place, tester=f.get('name') in bots) for f in zone.get('foes') or [] if isinstance(f, dict)]
            targets = TG.fight_targets({'pos': self.last_pos, 'place': place}, foes, enemies, s.get('closed'))
            for f in foes:
                if f not in targets and f.get('name') not in left_alone:
                    left_alone.add(f.get('name'))
                    h.stats['wars']['refused_targets'] += 1
            if targets:
                f = targets[0]
                eb = bots.get(f.get('name'))
                if eb is not None and eb.cid:
                    self.guild_attack_seq += 1
                    self.conn.send(b'\xA1' + struct.pack('<II', eb.cid, self.guild_attack_seq))
                    first = first or f.get('name')
                d = SOC.tiles(self.last_pos, (f.get('x'), f.get('y'), f.get('z')))
                if d is None or d > 3:
                    await self.walk_to('toward %d %d %d' % (int(f['x']), int(f['y']), int(f['z'])), clock)
                else:
                    await asyncio.sleep(2.0)
            else:
                await self.stroll(clock, 3.0, 'waits for a member of %s' % enemy)
            beaten = int(zone.get('kills') or 0) - kills0
            if beaten > 0:
                kills0 += beaten
                w.defeats[g.name] = w.defeats.get(g.name, 0) + beaten
                h.stats['wars']['defeats'] += beaten
                self.guild_say('beat', guild=enemy)
        if first:
            self.conn.send(b'\xBE')   # stop the attack
        h.stats['wars']['fight_s'] += time.monotonic() - t0
        s = await self.helper_says('pvp state', 'pvp', 6.0) if self.alive else None
        if isinstance(s, dict) and cancelled0 is not None and int(s.get('cancelledPlayer') or 0) > cancelled0:
            h.finding('a war member aimed at a player (the server cancelled the hit)', self.name, '%d hit(s)' % (
                int(s.get('cancelledPlayer') or 0) - cancelled0), self.last_pos)
        sk = TG.skull_finding(self.guild_skull, place, True)
        if sk:
            h.finding('a skull after a war fight in a PvP place', self.name, sk, self.last_pos)
        await self.go_town(clock, 'out of the PvP place')
        await self.guild_war_look(clock, g)
        self.results.log(self, 'guild', 'war fight against %s: %s' % (enemy, ('attacked %s' % first) if first else 'no enemy in reach'))
        return True if inside_seen else None

    # ---------------------------------------------------------------- O811: PvP and the arena (tester_pvp.py)
    pvp_ended_at = None
    pvp_skull = 0

    def pvp_hub(self):
        return pvp_hub(self.results, self.args)

    def pvp_free(self):
        """a bot that may play PvP or be asked to: in game, walking, held by no check, not in a check run that is not through"""
        return (bool(self.cid) and self.walking() and self.name not in PARTY_BUSY and not self.stay and not self.died
                and not (getattr(self.args, 'checks', False) and not self.checks_done))

    def pvp_state(self, now):
        """the facts tester_pvp.needs weighs"""
        hub = self.pvp_hub()
        hub.tick(now)
        b = hub.board
        st = {'enabled': hub.stats['enabled'], 'level': self.level, 'health': self.health, 'resting': bool(self.back_at)}
        if not st['enabled']:
            return st
        m = b.matches.get(self.name)
        if m:
            st['match'] = m['kind']
            return st
        if not self.pvp_free():
            return st
        st['allowed'] = b.allowed(self.name, self.level, now)
        st['invite_from'] = b.invite_for(self.name, now)
        st['queue_near'] = b.queue_near(self.name, self.level)
        st['bg_call'] = b.bg_call is not None and self.name not in b.bg_call['names']
        return st

    def pvp_say(self, kind, to=None):
        """a PvP line (x1?, gg) to `to` by private message, or in say; held back by the run's chat cap (O804)"""
        if not self.conn or not self.alive:
            return None
        text = PVP.line(kind, self.rng())
        if not self.hub().cap.take(time.monotonic(), text):
            return None
        self.conn.send(SOC.pkt_pm(to, text) if to else SOC.pkt_say(text))
        self.results.log(self, 'talk', '%s: %s' % ('pm to ' + to if to else 'say', text))
        return text

    def pvp_live(self, why, match, target=None, plan=None):
        v = BL.decision_view('pvp', why, None, plan, match=match, target=target)
        self.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])

    def pvp_hold(self, on):
        """inside a match: no flight to the temple (nobody dies in a PvP place), the heal thresholds of the PvP heal rule"""
        if on:
            self.pvp_heal_was = self.heal_at
            self.heal_at = PVP.pvp_heal_at(self.heal_at, self.pvp_hub().rule['healingTaken'])
        else:
            self.heal_at = getattr(self, 'pvp_heal_was', None) or self.heal_at
        self.in_raid = self.stay = bool(on)

    def pvp_read(self, plain):
        """O811: the bot's own skull (0x90, creature id, skull) against the PvP places' rules"""
        for mm in re.finditer(re.escape(b'\x90' + struct.pack('<I', self.cid)) + rb'([\x00-\x06])', plain):
            skull = mm.group(1)[0]
            if skull == self.pvp_skull:
                continue
            self.pvp_skull = skull
            hub, now = self.pvp_hub(), time.monotonic()
            place = hub.place_of(self.name, now)
            f = PVP.skull_finding(skull, place, None if self.pvp_ended_at is None else now - self.pvp_ended_at)
            if f:
                hub.finding('a skull or frag a PvP place should not give', self.name, f, self.last_pos)

    def pvp_death(self):
        """O811: a death in a PvP place where nobody dies (the arena, the battleground, the Marches catch the lethal hit)"""
        hub = self.pvp_hub()
        place = hub.place_of(self.name, time.monotonic(), PVP.DEATH_WINDOW)
        if place in PVP.PLACES:
            hub.finding('a death in a PvP place where nobody dies', self.name, 'died in the %s' % place, self.last_pos)

    async def do_pvp(self, clock):
        """O811: one PvP step: play the match the bot is in, answer a duel invitation, or start one (the battleground call, the arena queue,
        a duel in the Marches). -> True / False / None (not judged)"""
        hub = self.pvp_hub()
        if not hub.stats['enabled']:
            return None
        b, now, rng = hub.board, time.monotonic(), self.rng()
        m = b.matches.get(self.name)
        if m:
            return await self.pvp_match(clock, m)
        st = self.pvp_state(now)
        allowed = st.get('allowed') or set()
        inviter = st.get('invite_from')
        if inviter:
            b.answer(inviter, self.name)
            other = hub.bots().get(inviter)
            if other is None or not other.pvp_free() or b.busy(inviter) or rng.random() > 0.4 + 0.5 * PVP.appetite(self.persona, self.index):
                hub.stats['open']['declined'] += 1
                self.pvp_say('duel_no', inviter)
                return None
            hub.stats['open']['accepted'] += 1
            self.pvp_say('duel_yes', inviter)
            b.start(self.name, 'zone', 'duel', now, foe=inviter)
            b.start(inviter, 'zone', 'duel', now, foe=self.name, leads=True)
            return await self.pvp_match(clock, b.matches[self.name])
        g = self.group()
        mode = PVP.pick_team_mode(g.size(), hub.rule) if g is not None and g.leader == self.name else None
        bots = hub.bots()
        if 'bg' in allowed and st.get('bg_call'):
            b.bg_call['names'].add(self.name)
            self.pvp_say('bg_call')
            b.start(self.name, 'bg', 'bg', now)
        elif 'arena' in allowed and mode and not getattr(self.args, 'checks', False) and all(
                n in bots and bots[n].pvp_free() and not b.busy(n) for n in g.members):
            b.start(self.name, 'arena', mode, now, members=list(g.members))
            for n in g.members:
                b.start(n, 'arena', mode, now, leader=self.name)
        elif 'arena' in allowed and (st.get('queue_near') or rng.random() < 0.6 or 'zone' not in allowed):
            self.pvp_say('arena')
            b.start(self.name, 'arena', '1v1', now)
        elif 'zone' in allowed:
            rows = [{'name': o.name, 'level': o.level, 'free': o.pvp_free() and not b.busy(o.name) and 'zone' in b.allowed(o.name, o.level, now)}
                    for o in bots.values() if o is not self]
            other = PVP.pick_duel({'name': self.name, 'level': self.level}, rows, rng, hub.rule)
            if other is None:
                return None
            b.invite(self.name, other, now)
            hub.stats['open']['asked'] += 1
            self.pvp_say('duel_ask', other)
            self.pvp_live('asked %s (L%s) for a duel in the Marches' % (other, bots[other].level), 'duel asked', other)
            return None
        else:
            return None
        return await self.pvp_match(clock, b.matches[self.name])

    async def pvp_match(self, clock, m):
        """the match `m` of the board, played by this bot from the walk to the temple to the end; the board forgets it after"""
        hub = self.pvp_hub()
        hub.args.pvp_played = True
        io = PvpIO(self, clock)
        kind = m['kind']
        self.pvp_hold(True)
        try:
            self.pvp_live('walks to the temple to %s' % ('queue for the arena' if kind == 'arena' else 'enter the Marches' if kind == 'zone'
                                                          else 'queue for the battleground'), '%s %s' % (kind, m['mode']), m.get('foe'))
            if not await self.go_town(clock, 'a PvP match (%s)' % kind):
                return None
            if kind == 'arena':
                return await self.pvp_arena(io, m)
            if kind == 'zone':
                return await self.pvp_zone(io, m)
            return await self.pvp_bg(io, m)
        finally:
            self.pvp_hold(False)
            hub.board.done(self.name)
            hub.ready.discard(self.name)
            self.pvp_ended_at = time.monotonic()
            self.want_back = True

    async def pvp_rating(self, io, mode):
        r = await io.request('arena', 'open', {}, ['state'], TX.ANSWER)
        rt = ((((r or {}).get('data') or {}).get('ratings') or {}).get(mode) or {}).get('rating') if isinstance(r, dict) else None
        if isinstance(rt, (int, float)):
            hub = self.pvp_hub()
            hub.stats['rating_reads'] += 1
            hub.stats['ratings'].setdefault(self.name, {})[mode] = rt
        return rt

    async def pvp_wait_inside(self, io, kind, wait):
        end = time.monotonic() + wait
        while time.monotonic() < end and io.alive():
            s = await io.helper('pvp state', 'pvp', TX.ANSWER)
            if isinstance(s, dict) and TX.pvp_inside(s, kind):
                return s
            await io.sleep(2.0)
        return None

    async def pvp_fight(self, io, kind, mode, foe=None, stop=None):
        hub = self.pvp_hub()
        bots = hub.bots()
        self.pvp_live('fights in the %s' % PVP.KIND_PLACE[kind], '%s %s' % (kind, mode), foe,
                      ['Aim at a tester foe the filter allows (the healer first, then the lowest health)',
                       'Burst a low target, heal early (the PvP heal rule), step back when low', 'Accept the result'])
        trace = PVP.new_trace(kind, self.level)
        await PVP.fight(io, self.name, kind, trace, PVP.BUDGET[kind], set(bots), {n: o.cls for n, o in bots.items()}, self.rng(), hub.rule, stop)
        for k, d in trace['findings']:
            hub.finding(k, self.name, d, self.last_pos)
        for k in trace['kills']:
            victim = bots.get(k['foe'])
            hub.stats['kills'].append({'cls': self.cls, 'victim': getattr(victim, 'cls', '?'), 'level': self.level, 'secs': k['secs']})
            del hub.stats['kills'][:-PVP.DUELS_KEEP]
        hub.stats['retreats'] += trace['retreats']
        return trace

    async def pvp_after(self, io, kind, trace, extra):
        """the end of a match: a match that ran over its clock, a bot still inside after the end (then the walk out)"""
        hub = self.pvp_hub()
        now = time.monotonic()
        if not trace['ended'] and trace['was_in'] and PVP.match_overdue(kind, now - trace['secs'], now + 31, hub.rule):
            hub.finding('a PvP match that does not end', self.name, '%s still running after %d s' % (kind, trace['secs']), self.last_pos)
        await io.sleep(extra + PVP.STUCK_GRACE)
        s = await io.helper('pvp state', 'pvp', TX.ANSWER)
        if isinstance(s, dict) and not s.get('err') and TX.pvp_inside(s, kind):
            hub.finding('a bot still inside a PvP place after its match', self.name, 'in the %s %d s after the end' % (
                PVP.KIND_PLACE[kind], extra + PVP.STUCK_GRACE), self.last_pos)
            await self.go_town(io.clock, 'still inside after the match')

    async def pvp_arena(self, io, m):
        hub = self.pvp_hub()
        b, st, rule = hub.board, hub.stats['arena'], hub.rule
        mode = m['mode']
        if m.get('leader'):   # a member of its leader's team: in the temple, the leader queues the party
            hub.ready.add(self.name)
            s = await self.pvp_wait_inside(io, 'arena', PVP.GATHER_WAIT + PVP.QUEUE_WAIT)
            if s is None:
                return None
            trace = await self.pvp_fight(io, 'arena', mode)
            await self.pvp_after(io, 'arena', trace, rule['arena']['endDelay'])
            return trace['ended']
        members = m.get('members') or []
        end = time.monotonic() + PVP.GATHER_WAIT
        while members and not all(n in hub.ready for n in members) and time.monotonic() < end and io.alive():
            await io.sleep(2.0)
        before = await self.pvp_rating(io, mode)
        q = await io.request('arena', 'queue', {'mode': mode}, ['state'], TX.ANSWER)
        if q is None:
            return None
        st['queued'] += 1
        b.enqueue(self.name, self.level, mode, time.monotonic())
        self.pvp_live('waits in the arena %s queue (rating %s)' % (mode, before), 'arena %s queue' % mode)
        s = await self.pvp_wait_inside(io, 'arena', PVP.QUEUE_WAIT)
        b.queue.pop(self.name, None)
        if s is None:
            await io.request('arena', 'leave', {}, ['state'], TX.ANSWER)
            st['left_queue'] += 1
            return None
        st['matched'] += 1
        PVP.count(st['modes'], mode)
        bots = hub.bots()
        foes = [f.get('name') for f in TX.pvp_sec(s, 'arena').get('foes') or [] if isinstance(f, dict)]
        for n in foes:
            b.matched(self.name, n)
        levels = [self.level] + [bots[n].level for n in foes if n in bots]
        if len(levels) > 1 and not PVP.level_fits(levels, rule):
            hub.finding('the arena matched levels its rule refuses', self.name, 'levels %s (ratio %.2f, slack %d)' % (
                levels, rule['arena']['ratio'], rule['arena']['slack']), self.last_pos)
        trace = await self.pvp_fight(io, 'arena', mode, foes[0] if foes else None)
        st['played'] += 1
        st['ended'] += 1 if trace['ended'] else 0
        end_msg = io.last_message('arena', 'end')
        await self.pvp_after(io, 'arena', trace, rule['arena']['endDelay'])
        after = await self.pvp_rating(io, mode)
        for d in (PVP.rating_findings(mode, before, end_msg, after) if trace['ended'] else []):
            hub.finding('an arena rating that is wrong', self.name, '%s: %s' % (mode, d), self.last_pos)
        result = end_msg.get('result') if isinstance(end_msg, dict) else None
        if result:
            self.pvp_result(mode, foes, result)
        return trace['ended']

    def pvp_result(self, mode, foes, result):
        """a result of the arena: by class, the two results of a 1v1 against each other, the duel against the model's matrix"""
        hub = self.pvp_hub()
        bots = hub.bots()
        PVP.record_result(hub.stats, self.cls, result)
        if mode != '1v1' or not foes:
            return
        key = tuple(sorted([self.name, foes[0]]))
        rows = hub.outcomes.setdefault(key, [])
        rows.append({'name': self.name, 'side': len(rows), 'result': result})
        if len(rows) == 2:
            for d in PVP.results_findings(rows):
                hub.finding('arena results that do not add up', self.name, d, self.last_pos)
            hub.outcomes.pop(key, None)
        if foes[0] in bots and self.name < foes[0]:
            o = bots[foes[0]]
            PVP.record_duel(hub.stats, 'arena', mode, {'name': self.name, 'cls': self.cls, 'level': self.level},
                            {'name': o.name, 'cls': o.cls, 'level': o.level}, {'win': 'a', 'loss': 'b'}.get(result, 'draw'))
        self.pvp_say('gg', foes[0])

    async def pvp_zone(self, io, m):
        hub = self.pvp_hub()
        st = hub.stats['zone']
        foe = m.get('foe')
        r = await io.request('pvpZone', 'enter', {'accept': True}, ['*'], TX.ANSWER)
        if r is None:
            return None
        s = await self.pvp_wait_inside(io, 'zone', PVP.ENTER_WAIT)
        if s is None:
            st['refused'] += 1
            self.results.log(self, 'pvp', 'the Marches refused: %s' % str(((r or {}).get('data') or {}).get('text', ''))[:80])
            return None
        st['entered'] += 1
        trace = await self.pvp_fight(io, 'zone', 'duel', foe, stop=lambda t: any(k['foe'] == foe for k in t['kills']))
        st['duels'] += 1 if foe in trace['foe_names'] else 0
        st['skirmishes'] += 1 if trace['foe_names'] - {foe} else 0
        won = any(k['foe'] == foe for k in trace['kills'])
        o = hub.bots().get(foe)
        if won or (m.get('leads') and not trace['ended']):
            PVP.record_result(hub.stats, self.cls, 'win' if won else 'draw')
            if o is not None:
                PVP.record_result(hub.stats, o.cls, 'loss' if won else 'draw')
                PVP.record_duel(hub.stats, 'zone', 'duel', {'name': self.name, 'cls': self.cls, 'level': self.level},
                                {'name': o.name, 'cls': o.cls, 'level': o.level}, 'a' if won else 'draw')
        self.pvp_say('gg', foe)
        if TX.pvp_inside(await io.helper('pvp state', 'pvp', TX.ANSWER) or {}, 'zone'):
            await self.pvp_leave_zone(io)
        await self.pvp_after(io, 'zone', trace, 0)
        return True

    async def pvp_leave_zone(self, io):
        """out of the Marches as a person: to the nearest safe exit the window named (its marks), stand in it; the helper's town last (counted)"""
        enter = io.last_message('pvpZone', 'enter') or {}
        exits = [k for k in enter.get('marks') or [] if isinstance(k, dict) and k.get('kind') == 'exit'
                 and all(isinstance(k.get(c), int) for c in 'xyz')]
        p = self.last_pos
        if exits and p:
            e = min(exits, key=lambda k: max(abs(k['x'] - p[0]), abs(k['y'] - p[1])) + (0 if k['z'] == p[2] else 999))
            self.pvp_live('walks to the safe exit of the Marches', 'leaving the Marches')
            if await self.walk_to('pos %d %d %d' % (e['x'], e['y'], e['z']), io.clock) == 'foot':
                await io.sleep(6.0)
                s = await io.helper('pvp state', 'pvp', TX.ANSWER)
                if isinstance(s, dict) and not TX.pvp_inside(s, 'zone'):
                    return True
        self.fallback('pvp: the walk out of the Marches did not arrive')
        await self.helper_says('town', 'town')
        return False

    async def pvp_bg(self, io, m):
        hub = self.pvp_hub()
        st = hub.stats['bg']
        q = await io.request('battleground', 'queue', {}, ['state'], TX.ANSWER)
        if q is None:
            return None
        st['queued'] += 1
        hub.bg_waiting.add(self.name)
        self.pvp_live('waits in the battleground queue (a call of testers)', 'battleground queue')
        s = await self.pvp_wait_inside(io, 'bg', PVP.BG_QUEUE_WAIT)
        # O997: the levels of the testers in the queue (a match forms per level bracket); one not in game counts at this bot's level
        mine = int(getattr(self, 'level', 0) or 0)
        waiting = [next((int(getattr(b, 'level', 0) or 0) for b in ONLINE.values() if b.name == n), 0) or mine for n in hub.bg_waiting]
        hub.bg_waiting.discard(self.name)
        if s is None:
            await io.request('battleground', 'leave', {}, ['state'], TX.ANSWER)
            st['left_queue'] += 1
            d = PVP.bg_stuck(waiting, hub.rule, mine) if mine else PVP.bg_stuck(len(waiting), hub.rule)
            if d:
                hub.finding('a battleground queue that never matched', self.name, d, self.last_pos)
            return None
        st['matches'] += 1
        trace = await self.pvp_fight(io, 'bg', 'bg')
        if trace['score']:
            st['scores'].append(trace['score'])
            del st['scores'][:-20]
        await self.pvp_after(io, 'bg', trace, hub.rule['bg']['endDelay'])
        return trace['ended']

    async def do_opcodes(self, clock):
        """a scenario of the coverage layer (tester_scenarios.py): its steps with a pause between them"""
        runner = getattr(self.args, 'scenarios_runner', None)
        steps = self.args.next_request(self) if self.args.next_request else None
        if not steps or not runner:
            return False

        def send_ext(op, payload):
            self.conn.send(b'\x32' + bytes([op]) + LT.string(payload))

        def use_hotkey(client_id):
            self.conn.send(b'\x82' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HBB', client_id, 0, 0))
            self.mark_act('use key %d' % client_id)

        for step in steps:
            if not self.alive or self.died or clock['stop']:
                break
            self.last = 'opcodes:' + ' '.join(str(x) for x in step)[:60]
            if step[0] == 'walk':
                await self.walk_to_place(step[1], clock)   # O589: on foot first, the helper's teleport only as the named fallback
                await asyncio.sleep(getattr(runner, 'pause', 1.5))
                continue
            if tuple(step) == TC.SCENARIO_HUNT:
                how = TC.scenario_hunt_step(bool(self.back_at), self.walking())   # O990: not back into the pack before the rest is over
                if how != 'say':
                    if how == 'walk':
                        self.want_back, self.hunt_since = True, None
                    continue
            runner.run_step(self, step, ONLINE, send_ext, self.say, use_hotkey)
            await self.conn.w.drain()
            await asyncio.sleep(getattr(runner, 'pause', 1.5))
        return True

    WALK_ROUNDS = 8      # asks for a path at most this many times (each answer holds up to 80 steps)
    WALK_BUDGET = 150.0  # seconds a walk to a place may take: then the helper's teleport is the fallback

    async def walk_to(self, args, clock):
        """O1053: a goal on another floor or in another region (a wall between, a cellar) goes by the bot map's plan first (the ways between floors in order, a way that did not move
        the bot left out for 10 minutes); a walk the engine path could not finish gets the door cascade once. Without the map, or
        when the plan gives up, the helper's own way (walk_to_plain) as before"""
        goal = NV_goal(args)
        here = TE.pos_of(getattr(self, 'last_pos', None))
        if goal and NAV.nav is not None and here and (here[2] != goal[2] or NAV.nav.comp(here) != NAV.nav.comp(goal)):
            why = await self.walk_planned(goal, clock)
            if why in ('foot', 'gone'):
                return why
        why = await self.walk_to_plain(args, clock)
        if why == 'blocked' and goal and NAV.nav is not None and await self.open_way(goal, clock):
            why = await self.walk_to_plain(args, clock)
        return why

    async def walk_planned(self, goal, clock):
        """the bot map's trip to goal: 'foot', 'gone' or None (no plan, stuck: the helper's way takes over)"""
        nav, here = NAV.nav, TE.pos_of(getattr(self, 'last_pos', None))
        trip = NV.Trip(nav, here, goal, self.nav_bl, self.nav_stats, time.monotonic(), seed=self.index)
        for _ in range(40):
            if not self.alive or self.died or clock['stop']:
                return 'gone'
            here = TE.pos_of(getattr(self, 'last_pos', None))
            if here is None:
                return None
            leg = trip.next_leg(here, time.monotonic())
            if leg is None:
                return 'foot'
            if leg[0] == 'stuck':
                self.results.log(self, 'walk', 'bot map: gives the plan to %s up (%s): the helper way' % (goal, leg[1]))
                return None
            if leg[0] == 'walk':
                p = leg[1]
                why = await self.walk_to_plain('pos %d %d %d' % p, clock)
                if why == 'blocked' and await self.open_way(p, clock):
                    why = await self.walk_to_plain('pos %d %d %d' % p, clock)
                if why == 'gone':
                    return why
            else:
                pt = leg[1]   # next to the way: the helper's floor change pick takes the one beside the bot
                await self.walk_to_plain('pos %d %d %d' % pt.land, clock)
            await self.helper_says('path near', 'path', 4.0)   # the answer's `pos` is where the bot stands now
        return None

    async def run_route(self, rows, clock, loop=False):
        """O1053: a route of a route CSV (tester_nav.load_routes) walked row by row: walk / hunt to the tile, portal by the way there, door
        and use through the door cascade, npc by walk_npc, wait SECONDS. A loop starts at the bot's own row (tester_nav.patrol_start).
        -> (rows done, the first row that failed or None)"""
        start = NV.patrol_start(len(rows), self.index) if loop else 0
        done = 0
        for r in rows[start:] + rows[:start]:
            if not self.alive or self.died or clock['stop']:
                return done, r
            p, kind = r['pos'], r['kind']
            if kind in ('walk', 'hunt'):
                ok = await self.walk_to('pos %d %d %d' % p, clock) == 'foot'
            elif kind == 'portal':
                land = next((pt.land for pt in (NAV.nav.portals if NAV.nav else ()) if NV.cheb(pt.pos, p) <= 1 and pt.pos[2] == p[2]), None)
                ok = land is not None and await self.walk_to('pos %d %d %d' % land, clock) == 'foot'
            elif kind in ('door', 'use'):
                ok = await self.open_way(p, clock)
            elif kind == 'npc':
                ok = await self.walk_npc(clock, r['arg'], p) in ('foot', 'helper')
            else:
                await asyncio.sleep(min(60, int(r['arg'] or 0)))
                ok = True
            if not ok:
                self.results.log(self, 'walk', 'route row %d (%s at %d,%d,%d) failed' % ((r['line'], kind) + tuple(p)))
                return done, r
            done += 1
        return done, None

    async def open_way(self, goal, clock):
        """the door cascade (tester_nav.door_steps): the door or blocker on the next tile, a closed door beside the bot, the nearest closed
        door on the map path; used through the helper's `tile` answer (the item a person clicks). -> True when something was used"""
        nav, here = NAV.nav, TE.pos_of(getattr(self, 'last_pos', None))
        if nav is None or here is None:
            return False
        path = NV.astar(nav, here, goal, seed=self.index) if here[2] == goal[2] else None
        for kind, p in NV.door_steps(nav, here, (path or [])[1:16])[:3]:
            if kind == 'walk_door':
                await self.walk_to_plain('pos %d %d %d' % p, clock)
            t = await self.helper_says('tile %d %d %d' % p, 'tile', 4.0)
            use = (t or {}).get('use') if isinstance(t, dict) else None
            if not isinstance(use, dict) or not use.get('cid'):
                continue
            await CheckIO(self, clock).use_at(p, use['cid'], use.get('stack') or 0)
            self.nav_stats.add('doors')
            self.results.log(self, 'walk', 'opens the way at %d,%d,%d (%s)' % (p + (kind,)))
            return True
        return False

    async def walk_to_plain(self, args, clock):
        """walks the engine path of `!tester path <args>`: 'foot' when the bot stands next to it, else the reason it did not
        arrive (the helper's own words: no path, another floor, no such place; or 'no answer', 'far', 'blocked').
        O840 follow-up: a goal on another floor (`path toward`, helper v58): the answer names the floor change on the way (`via` with `how`),
        the bot walks to it, takes it (a step onto a stair or a hole, a ladder or a grate used, the rope on a rope spot) and asks again on
        the new floor, as tester_checks.walk_by_path does; floor changes do not count as rounds (at most TX.FLOOR_CHANGES)"""
        t0, progress = time.monotonic(), TX.PathProgress()
        rounds, floors, misses, taken = 0, 0, 0, None
        while rounds < self.WALK_ROUNDS:
            if not self.alive or self.died or clock['stop']:
                return 'gone'
            r = await self.helper_says('path ' + args, 'path', 6.0)
            if not isinstance(r, dict):
                return 'no answer'
            if r.get('err'):
                return str(r['err'])[:40]
            here = TX.path_position(r)
            z = here[2] if here else None
            if taken is not None:
                misses = misses + 1 if z == taken else 0
                if misses >= TX.FLOOR_MISSES:
                    return 'a floor change did not move it'
                taken = None
            via = TX.path_via(r)
            if via:
                floors += 1
                act = TX.floor_action(via)
                if floors > TX.FLOOR_CHANGES:
                    return 'far'
                if act is None:
                    return 'no way to take the %s' % via.get('how')
                if await self.walk_path(TX.raid_path_steps(r.get('path'))):
                    await self.take_floor(act, clock)
                    taken = z
                    progress = TX.PathProgress()
                elif progress.stalled(here, TX.path_left(r)):
                    return 'blocked'
                await asyncio.sleep(1.0)
                continue
            rounds += 1
            dist = TX.path_left(r)
            if r.get('here') or (r.get('dist') is not None and r['dist'] <= 1):
                return 'foot'
            steps = TX.raid_path_steps(r.get('path'))
            if not steps:
                return 'an empty path'
            if progress.stalled(here, dist):
                return 'blocked'
            # O800: one step at a time with its own refusal window (was 3 s for a path of up to 80 steps: the later refusals counted
            # as plain "not possible"), and a refused step ends the round: the next path starts from where the bot really stands
            await self.ride_for(clock, 'route', dist if dist is not None else len(steps))   # O812: a long walk is ridden
            await self.walk_path(steps)
            if not self.alive or self.died or clock['stop']:
                return 'gone'
            if time.monotonic() - t0 > self.WALK_BUDGET:
                return 'far'
        return 'far'

    async def take_floor(self, act, clock):
        """O840 follow-up: one floor change of a walk (TX.floor_action): the step onto a stair or a hole, the use of a ladder or a grate,
        the rope used on a rope spot"""
        if act[0] == 'step':
            await self.walk_path(act[1])
        elif act[0] == 'use':
            await CheckIO(self, clock).use_at(act[1], act[2], act[3])
        elif act[0] == 'rope':
            await CheckIO(self, clock).use_item_with(act[1], act[2], act[3], act[4])

    def nav_heartbeat(self):
        """O1053: the bot's navigation counters for the live map and the report"""
        return self.nav_stats.heartbeat(time.monotonic())

    async def walk_to_place(self, args, clock):
        """a scenario's way to a place or an NPC: on foot; when that fails the helper's `enter` puts the bot there and its answer
        carries `fallback` (the reason), which the coverage counts and names. The answer is left in self.helper['enter'] for the
        `check` step, as the plain `enter` was"""
        why = await self.walk_to(args, clock)
        if why == 'gone':
            return False
        if why == 'foot':
            self.helper['enter'] = {'walked': True, 'kind': args.split(' ', 1)[0]}
            self.helper['walk'] = {'foot': True}
            return True
        r = await self.helper_says('enter ' + args, 'enter', 8.0)
        if isinstance(r, dict) and not r.get('err'):
            r['fallback'] = 'enter %s: %s' % (args, why)
        # a later step (the rift key, O592) replaces the answer in helper['enter']: the walk's own outcome is kept for it
        self.helper['walk'] = {'fallback': 'enter %s: %s' % (args, why)}
        return True

    async def do_keytest(self, clock):
        """the keystone and mastery scenario (tester_keystones.py): True when no node failed. The same KeyTest goes on
        after a death and a new login (a node cut off by it is done again); the bot waits in the temple, and walks to
        its hunt only for a keystone that needs hits. Done (keytest_done) when every node of its class has its result."""
        table = (getattr(self.args, 'keytest_table', None) or {})
        if not table.get('classes'):
            self.keytest_done = True
            return self.failed('keytest', {'err': 'no keytest section in the scenarios file (gen_tester_scenarios.py)'})
        first = self.keytest is None
        if first:
            self.keytest = TK.KeyTest(table, self.name, self.class_index)
        test = self.keytest
        io = KeyIO(self, clock)
        await asyncio.sleep(15 if first else 3)  # the helper's supplies; after a login the temple
        await io.go('town')
        # after a death the bot rests in the temple first (TC.death_rest, doubled per recent death), as a hunt would: the keystones
        # walked straight back to the hunt and a 21-class run had bots die 10-20 times in a row there (2026-12-01)
        while self.alive and (getattr(self, 'back_at', None) or 0) > time.monotonic():
            await asyncio.sleep(min(5.0, self.back_at - time.monotonic()))
        if not getattr(self.args, 'no_gear', False) and getattr(self, 'keytest_geared', None) != getattr(self, 'cid', None):
            # the checks' gear-up (O658) once per login, without its tree step (the keystones set the tree themselves): a bot with no
            # armour died in under 15 s at its hunt for every keystone that needs hits (local 21-class run, 2026-12-01)
            try:
                g = await TX.gear_up(CheckIO(self, clock), self.name, self.cls, self.level, tree=False)
                self.results.log(self, 'KEYTEST', 'gear-up %s: %s' % (g.status, g.detail))
            except Exception as e:  # noqa: BLE001 - a gear-up that breaks is logged, the keystones go on
                self.results.log(self, 'KEYTEST', 'gear-up broke: %s' % e)
            if self.alive:
                self.keytest_geared = getattr(self, 'cid', None)
        mark, rmark = len(test.results), len(test.resets)
        try:
            await test.run(io)
        finally:
            self.stay = False
            for r in test.results[mark:]:
                self.results.log(self, 'KEYTEST', '%s %s: %s' % (r['status'].upper(), r['what'], r['detail']))
        if test.finished:
            self.flush_keytest()
            return not any(r['status'] == TK.FAIL for r in test.results)
        return True  # cut off (died, left): the next pick continues; its results are kept in the KeyTest

    def flush_keytest(self, why=None):
        """the results of the KeyTest into the run's results, once; with why: the nodes it did not get to are not tested"""
        test = self.keytest
        if test is None or self.keytest_flushed:
            return
        if why and not test.finished:
            test.finish(why)
        if test.finished:
            self.keytest_flushed = self.keytest_done = True
            d = self.results.d
            d.setdefault('keytest', []).extend(test.results)
            d.setdefault('keytest_resets', []).extend(test.resets)

    async def do_checks(self, clock):
        """the system checks of the bot's class (tester_checks.py): True when none failed. Goes on after a death and a new
        login; a failed check is logged as a BUG line at once"""
        first = self.checks is None
        if first:
            closed = bool(getattr(self.args, 'closed', False))
            self.checks = TX.CheckRun(self.name, self.cls, self.level, closed=closed, gear=not getattr(self.args, 'no_gear', False),
                                      only=(([k for k in str(getattr(self.args, 'only', '') or '').split(',') if k] or None)   # O656: --only a,b runs just those checks
                                            if getattr(self.args, 'checks', False) else TX.CLOSED_KEYS))
        run = self.checks
        run.live = self.live_check   # O727
        io = CheckIO(self, clock)
        if not getattr(self, 'rift_attempt', None):
            await asyncio.sleep(10 if first else 3)
            await self.check_rest()   # O660: after a death the bot rests in the temple as long as the death rule says
        if self.checks_stay() and not getattr(self, 'rift_attempt', None):   # O660: a person does his errands in town; a check that needs the hunt asks for it (io.go('hunt'))
            self.stay = True
            await io.go('town')
        mark = len(run.results)
        try:
            await run.run(io)
        finally:
            self.stay = (self.checks_stay() and not run.finished) or self.video()   # O689: the video run stays in the temple for good; O660: stays in town between the passes of an unfinished check run
            for r in run.results[mark:]:
                self.results.log(self, 'CHECK', '%s %s%s' % (r.status.upper(), r.check, ': ' + r.detail if r.detail else ''))
                line = r.bug_line()
                if line:
                    self.results.log(self, 'BUG', line)
        if run.finished:
            self.flush_checks()
            if not self.video():
                # O800: the full run carries the checks now; after them the bot plays on like the others, from its hunt (it waited in town)
                self.back_at, self.rest_since = time.monotonic() + 1.0, None
            return not any(r.status == TX.FAIL for r in run.results)
        return True

    async def check_rest(self):
        """O660: a bot that died waits in the temple for the rest of the death rule (TC.death_rest: 20 s, doubling to 300) before the checks go
        on: a person does not walk back into the pack that just killed him. Only while the checks hold the bot in town (checks_stay)"""
        while self.checks_stay() and self.back_at and time.monotonic() < self.back_at and self.alive and not self.died:
            if self.walking():   # O803: the rest is a slow walk in the protection zone, not a stand
                await self.stroll(self.clock_ref(), min(10.0, self.back_at - time.monotonic()), 'rests in the temple before its checks go on')
            else:
                await asyncio.sleep(1.0)

    def checks_stay(self):
        """O660: true while this run still has system checks to do (not a journey, not a keystone round): the bot waits in the temple, as a
        person does between errands, instead of standing at its hunt spot until a monster pack kills a bot that has no gear"""
        a = self.args
        return bool((getattr(a, 'checks', False) or getattr(a, 'closed', False)) and not getattr(a, 'journey', False)
                    and not getattr(a, 'guided', False) and not getattr(a, 'worldwalk', False) and not self.checks_done and not (getattr(a, 'keystones', False) and not self.keytest_done))

    def flush_checks(self):
        run = self.checks
        if run is None or self.checks_flushed:
            return
        if run.finished:
            self.checks_flushed = self.checks_done = True
            self.results.d.setdefault('checks', []).extend(r.as_dict() for r in run.results)

    async def do_journey(self, clock):
        """the levelling journey of tester_journey.py (O654): the bot walks from the temple to the hunts of its level, hunts, moves on, goes
        back to town for the shops and the depot, dies and goes on. It goes on after a death and a new login (the Journey is kept); False
        only when the helper never answers `!tester journey` (an older helper file)"""
        first = getattr(self, 'journey', None) is None
        self.stay = True   # no helper walk back to a hunt spot: the bot walks, whatever the flee and the death do
        self.back_at = None
        if first:
            self.journey = TJ.Journey(self.name, self.cls, self.level, seed=self.index)
            self.journey.sink = lambda text: self.results.log(self, 'JOURNEY', text)
            self.live_set(goal='Journey')
            await asyncio.sleep(10)  # the helper's supplies, once
        else:
            await asyncio.sleep(3)
        j = self.journey
        io = JourneyIO(self, clock)
        fresh = [t for t in self.deaths_at if t > j.died_seen]
        if fresh:
            j.died_seen = max(fresh)
            j.deaths_seen(len(fresh), io.now())
        journeys = self.results.d.setdefault('journey', {})

        def emit(jj):
            journeys[self.name] = jj.as_dict(io.now())
            if self.results.live is not None:   # O727: what the journey knows, for the staff map
                v = BL.journey_view(jj, self.level, getattr(self.args, 'live_curve', None))
                self.results.live.set(self.name, cls=self.cls, level=jj.level, pos=jj.pos, goal=v['goal'], why=v['why'], spot=v['spot'], plan=v['plan'])
        try:
            why = await j.play(io, emit=emit)
        finally:
            emit(j)
        if why == 'no helper':
            return self.failed('journey', {'err': 'no answer to !tester journey (the helper file is older than v20)'})
        return True

    # ---------------------------------------------------------------- O805: the market and trades between bots (tester_trade.py)
    mk_wallet = None      # (monotonic time, bank) of the newest market `wallet` message
    mk_listed = None      # offer id -> monotonic time it was listed (this bot's own)
    mk_orders = None      # buy order id -> monotonic time it was posted
    mk_sold_seen = None   # ids of sold rows of My Offers whose tax was checked
    mk_closed_at = None
    mk_closed = None
    deal_closed_sent = False

    def thub(self):
        return trade_hub(self.results)

    def market_on(self):
        """closed test mode (data/chaos_testers_closed): the server takes a tester's list, buy, order and fill only while it is on; read at
        most every 30 s"""
        now = time.monotonic()
        if self.mk_closed_at is None or now - self.mk_closed_at > 30.0:
            sd = getattr(self.args, 'server_dir', '') or ''
            self.mk_closed = bool(sd) and bool(TCL.flag_on(sd))
            self.mk_closed_at = now
        return self.mk_closed

    async def mreq(self, action, data, expect, timeout=6.0, bot=None):
        """a market request (opcode `market`) of this bot or of `bot`; -> the answer's {action, data} or None"""
        b = bot or self
        return await KeyIO(b, b.clock_ref()).request('market', action, data, expect, timeout)

    def trade_fits(self):
        rules = getattr(self.args, 'trade_equip', None)
        return (lambda item, cls, level: TX.equip_fits(rules, item, cls, level)) if rules else None

    def bot_named(self, name):
        return self.hub().bots().get(name)

    def potions_low(self):
        p = (self.bag_report or {}).get('potions') or {}
        return bool(p) and min(int(p.get('health') or 0), int(p.get('mana') or 0)) < 10

    def trade_state(self, now):
        """the facts tester_trade.needs weighs"""
        h = self.thub()
        d = h.deal_of(self.name)
        st = {'deal_turn': d is not None, 'deal_label': d.label() if d is not None else '',
              'market_ok': (self.level or 0) >= h.rules['min_level'] and not self.stay,
              'since_market': (now - self.done_at['market']) if self.done_at and 'market' in self.done_at else None,
              'bag': TC.bag_fill(self.bag_report) if self.bag_report else 0.0, 'potions_low': self.potions_low(),
              'in_town': self.hunt_since is None}
        if d is not None or self.name in PARTY_BUSY:
            return st
        fits = self.trade_fits()
        rows = (self.bag_report or {}).get('rows') or []
        st['unusable'] = len([r for r in rows if r.get('s') and fits(r.get('id'), self.cls, self.level) is False]) if fits else 0
        near = [b for _, b in self.near_testers(TT.TRADE_NEAR) if b.social_free() and h.deal_of(b.name) is None]
        st['near'] = len(near) if h.may_deal(self.name, now) else 0
        g = self.group()
        if g is not None and st['near']:
            names = {b.name for b in near}
            short = [n for n in g.names() if n != self.name and n in names and now - h.short.get(n, -1e9) < 120.0]
            st['gift_to'] = short[0] if short else None
        return st

    def deal_say(self, d, kind, **kw):
        """a line of the deal to the partner: said when it stands near, else a private message; the run's chat cap holds it too"""
        if not self.conn:
            return None
        t, sh = self.talker_of(), self.hub()
        other = d.other(self.name)
        text = TT.deal_line(kind, t.lang, t.rng, **kw)
        now = time.monotonic()
        if not text or not sh.cap.take(now, text):
            return None
        ob = self.bot_named(other)
        dist = SOC.tiles(self.last_pos, getattr(ob, 'last_pos', None)) if ob is not None else None
        if dist is not None and dist <= TT.TRADE_NEAR:
            self.conn.send(SOC.pkt_say(text))
            ch = 'say'
        else:
            self.conn.send(SOC.pkt_pm(other, text))
            sh.deliveries.expect('pm', self.name, [other], text, now)
            ch = 'pm'
        sh.deliveries.spoke(self.name, ch, text, now)
        SOC.count(sh.stats['lines'], ch)
        t.last_line = (ch, text)
        self.results.log(self, 'trade', '%s%s: %s' % (ch, (' to ' + other) if ch == 'pm' else '', text))
        return text

    async def count_read(self, ids):
        """`!tester count` (helper v49): {id: n, 'money': gold carried, 'bank': bank} or None"""
        ids = [int(i) for i in ids if i]
        r = await self.helper_says(' '.join(['count'] + [str(i) for i in ids[:8]]), 'count', 6.0)
        if not isinstance(r, dict) or r.get('err'):
            return None
        out = {'money': int(r.get('money') or 0), 'bank': int(r.get('bank') or 0)}
        for row in r.get('n') or []:
            if isinstance(row, dict) and row.get('id'):
                out[int(row['id'])] = int(row.get('n') or 0)
        return out

    def trade_ext(self, op, msg):
        """O805: the market's wallet message (also the one a sale pushes to its seller) and the sale toast"""
        a = msg.get('action')
        if op == self.args.ops.get('market') and a == 'wallet':
            data = msg.get('data') or {}
            if isinstance(data.get('gold'), (int, float)):
                self.mk_wallet = (time.monotonic(), int(data['gold']))
        elif op == self.args.ops.get('notifications') and a == 'sale':
            self.thub().noticed(self.name)

    def trade_text_seen(self, text):
        """O805: a trade text of the server: the partner wants to trade, the window was cancelled, a sale line of the market"""
        r = TT.trade_text(text)
        if r is None:
            return
        h = self.thub()
        kind, who = r
        if kind == 'sold':
            if not h.noticed(self.name, text):
                h.noticed(self.name)
            return
        d = h.deal_of(self.name)
        if d is None:
            return
        if kind == 'wants' and who == d.other(self.name):
            d.wants_seen = time.monotonic()
        elif kind == 'cancelled':
            d.closed_at = d.closed_at or time.monotonic()
            if not self.deal_closed_sent:
                d.cancelled = True

    def trade_read(self, plain):
        """O805: the trade window packets of the bot's open deal (0x7D own offer, 0x7E the partner's, 0x7F closed)"""
        h = self.thub()
        d = h.deal_of(self.name)
        if d is None:
            return
        now = time.monotonic()
        other = d.other(self.name)
        for kind, name, _n, _cid in TT.parse_trade(plain, [self.name, other]):
            if kind == 'own' and name == self.name:
                d.window.setdefault(self.name, now)
            elif kind == 'counter' and name == other:
                d.counter.setdefault(self.name, now)
        if plain[:1] == b'\x7f' and d.state in ('countered', 'accepted'):
            d.closed_at = d.closed_at or now

    def trade_tick(self, now):
        """O805, once a second for the run: sale lines that never came, deals of a bot a check took, deals nobody plays"""
        h = self.thub()
        if now - h.tick_at < 1.0:
            return
        h.tick_at = now
        bots = self.hub().bots()
        for n in h.due_notices(now, lambda name: name in bots):
            h.finding('a sale notification not received', n['seller'], 'offer %s (%s) bought, no sale line or toast in %d s' % (
                n['offer'], n['name'], TT.NOTICE_WAIT))
        for name in list(h.of):
            if name in PARTY_BUSY:
                h.drop(name, now, 'a check took it')
            elif name not in bots:
                h.drop(name, now, 'logged out')
        for d in list(h.deals.values()):
            if d.is_open() and now - d.at > TT.DEAL_BUDGET * 2:
                h.end(d, 'failed', now, 'nobody played it')

    # -- the market
    async def do_market(self, clock):
        """O805: to the depot on foot (the market item is in the locker), the market window: the wallet, the Sell tab, a Browse page, My
        Offers; stale offers cancelled, 1 to 3 items listed at a price from the history, 1 or 2 wanted offers bought when fair, now and then
        a buy order for potions. -> True / False / None (not judged)"""
        h = self.thub()
        m = h.stats['market']
        R = h.rules
        rng = self.rng()
        if (self.level or 0) < R['min_level'] or self.name in PARTY_BUSY:
            return None
        self.live_set(goal='Market', why='the market at the depot locker (its market item), on foot', plan=[
            'Walk to the depot', 'Open the market', 'Cancel stale offers', 'List 1 to 3 items', 'Buy what it needs'])
        if not await self.walk_depot(clock):
            self.fallback('market: the walk to the depot did not arrive')
        m['visits'] += 1
        closed = self.market_on()
        h.stats['closed'] = bool(closed) if h.stats.get('closed') is not False else False
        if self.mk_listed is None:
            self.mk_listed, self.mk_orders, self.mk_sold_seen = {}, {}, set()
        await self.mreq('open', {}, ['meta'], 6.0)
        w = await self.mreq('wallet', {}, ['wallet'])
        bank = ((w or {}).get('data') or {}).get('gold')
        s = await self.mreq('sellable', {}, ['sellable'])
        sellable = ((s or {}).get('data') or {}).get('items') or []
        page = await self.mreq('browse', {'sort': 'new'}, ['page', 'error'])
        rows = ((page or {}).get('data') or {}).get('rows') or []
        m['browsed'] += 1 if page else 0
        h.learn_rows(rows)
        mine = await self.mreq('mine', {}, ['mine'])
        md = (mine or {}).get('data') or {}
        for row in md.get('closed') or []:   # sold rows of My Offers: the tax the server took
            if row.get('state') == 'sold' and row.get('id') not in self.mk_sold_seen:
                self.mk_sold_seen.add(row.get('id'))
                f = TT.tax_finding(row.get('paid'), row.get('tax'), R, row.get('cur') or 'gold')
                if f:
                    h.finding('a sales tax not as market_config says', self.name, f, self.last_pos)
        if s is None and page is None:
            return self.failed('market', {'err': 'no answer from the market window'})
        self.live_set(now='browsed %d offers, %d items it may sell' % (len(rows), len(sellable)))
        if not closed:
            TT.count(m['held'], 'closed test mode off (browse only)')
            return True
        now = time.monotonic()
        active = md.get('active') or []
        for oid in TT.stale(active, self.mk_listed, now, R)[:2]:
            if not h.cap.take(now):
                TT.count(m['held'], 'the run\'s write cap')
                break
            r = await self.mreq('cancel', {'id': oid}, ['done', 'error'])
            if r is not None and r.get('action') == 'done':
                m['cancelled'] += 1
                h.gone(oid)
                self.mk_listed.pop(oid, None)
                active = [o for o in active if o.get('id') != oid]
        for oid, at in list(self.mk_orders.items()):
            if now - at > TT.STALE_AGE and h.cap.take(now):
                r = await self.mreq('orderCancel', {'id': oid}, ['done', 'error'])
                if r is not None and r.get('action') == 'done':
                    m['order_cancels'] += 1
                self.mk_orders.pop(oid, None)
        bank = await self.market_sell(h, sellable, active, bank, rng)
        await self.market_buy(h, rows, bank, rng)
        return True

    async def market_sell(self, h, sellable, active, bank, rng):
        m, R = h.stats['market'], h.rules
        room = min(h.room(self.name), R['max_active'] - len(active))
        me = {'name': self.name, 'cls': self.cls, 'level': self.level}
        for row in TT.pick_listings(sellable, me, rng, room, self.trade_fits(), h.potion_ids):
            now = time.monotonic()
            pr = await self.mreq('prices', {'sid': row.get('sid'), 'rarity': row.get('rarity') or 0, 'ilvl': row.get('ilvl') or 0}, ['prices'])
            m['priced'] += 1 if pr else 0
            stats = ((pr or {}).get('data') or {}).get('gold')
            gold, why = TT.price_offer(stats, h.npc_sell.get(row.get('item')), rng, R, row.get('count') or 1)
            coins = 1 + int(rng.random() * 50) if rng.random() < 0.05 else 0   # now and then a coin price: the testers' book is gold only
            if not h.cap.take(now):
                TT.count(m['held'], 'the run\'s write cap')
                break
            data = {'ref': row.get('ref'), 'count': row.get('count') or 1, 'gold': gold, 'coins': coins, 'days': min(R['durations'])}
            r = await self.mreq('list', data, ['done', 'error'])
            rd = (r or {}).get('data') or {}
            if coins:
                m['coin_offers'] += 1
                if r is not None and r.get('action') == 'done':
                    h.finding('a coin price taken in the testers\' book', self.name, 'offer %s listed for %d coins' % (rd.get('id'), coins),
                              self.last_pos)
                    await self.mreq('cancel', {'id': rd.get('id')}, ['done', 'error'])
                continue
            if r is None or r.get('action') != 'done' or rd.get('what') != 'list':
                TT.count(m['refused'], 'list: ' + str(rd.get('text') or 'no answer')[:50])
                continue
            oid = rd.get('id')
            h.listed(oid, self.name, now, gold, row.get('name') or '', row.get('sid'))
            self.mk_listed[oid] = now
            self.results.log(self, 'market', 'listed %s x%s for %d gold (%s)' % (row.get('name'), row.get('count'), gold, why))
            w = await self.mreq('wallet', {}, ['wallet'])
            after = ((w or {}).get('data') or {}).get('gold')
            m['fees'] += TT.fee(R, gold)
            f = TT.fee_finding(bank, after, gold, R)
            if f:
                h.finding('a listing fee not as market_config says', self.name, f, self.last_pos)
            bank = after if after is not None else bank
            await asyncio.sleep(TT.BROWSE_WAIT)
            pg = await self.mreq('browse', {'sort': 'new'}, ['page', 'error'])
            if pg is not None and pg.get('action') == 'page':
                f = TT.browse_finding(oid, (pg.get('data') or {}).get('rows'), h.newer_than(oid), R['page_size'])
                if f:
                    h.finding('an offer listed but not in browse', self.name, f, self.last_pos)
            self.live_set(now='listed %s for %d gold' % (row.get('name'), gold))
        return bank

    async def market_buy(self, h, rows, bank, rng):
        m, R = h.stats['market'], h.rules
        if bank is None:
            return
        _, spend = TT.budget(bank, self.level)
        me = {'name': self.name, 'cls': self.cls, 'level': self.level, 'potions_low': self.potions_low(),
              'orbs': TT.orbs_used(self.index, h.orb_names)}
        fits = self.trade_fits()
        cache = {}
        for r in [r for r in rows if TT.wants(r, me, fits)][:4]:
            pr = await self.mreq('prices', {'id': r.get('id')}, ['prices'])
            m['priced'] += 1 if pr else 0
            cache[r.get('id')] = ((pr or {}).get('data') or {}).get('gold')
        now = time.monotonic()
        picks = TT.pick_buys(rows, me, h, spend, lambda r: cache.get(r.get('id')), lambda r: h.npc_buy.get(r.get('item')), fits, now, rng)
        bought_potion = False
        for row, why in picks:
            oid, price = row.get('id'), int(row.get('gold') or 0)
            if not h.claim(oid, self.name, now) or not h.cap.take(now):
                TT.count(m['held'], 'claimed by another bot or the write cap')
                continue
            seller = self.bot_named(row.get('seller'))
            sw = None
            if seller is not None:
                r0 = await self.mreq('wallet', {}, ['wallet'], bot=seller)
                sw = ((r0 or {}).get('data') or {}).get('gold')
                h.expect_notice(seller.name, oid, str(row.get('name') or ''), time.monotonic())   # before the buy: the line may come first
            t_buy = time.monotonic()
            r = await self.mreq('buy', {'id': oid, 'cur': 'gold'}, ['done', 'error'])
            rd = (r or {}).get('data') or {}
            if r is None or r.get('action') != 'done' or rd.get('what') != 'buy':
                h.notices = [n for n in h.notices if n['offer'] != oid]
                text = rd.get('text') or 'no answer'
                TT.count(m['refused'], 'buy: ' + str(text)[:50])
                f = TT.refused_finding(text, bank, price) if r is not None else None
                if f:
                    h.finding('a buy refused with gold enough', self.name, f, self.last_pos)
                continue
            m['bought'] += 1
            m['sold'] += 1
            m['gold_out'] += price
            tx, net = TT.tax(R, 'gold', price)
            m['taxes'] += tx
            m['gold_in'] += net
            h.gone(oid)
            bought_potion = bought_potion or TT.POTION_RE.search(str(row.get('name') or '')) is not None
            self.results.log(self, 'market', 'bought %s x%s for %d gold from %s (%s)' % (
                row.get('name'), row.get('count'), price, row.get('seller'), why))
            self.live_set(now='bought %s for %d gold' % (row.get('name'), price))
            w = await self.mreq('wallet', {}, ['wallet'])
            after = ((w or {}).get('data') or {}).get('gold')
            f = TT.buy_moved_finding(bank, after, price)
            if f:
                h.finding('gold not moved after a market buy', self.name, f, self.last_pos)
            bank = after if after is not None else (bank - price)
            if seller is not None and seller.alive and seller.cid in ONLINE:
                end = time.monotonic() + TT.WALLET_WAIT
                while time.monotonic() < end and not (seller.mk_wallet and seller.mk_wallet[0] > t_buy):
                    await asyncio.sleep(0.25)
                sa = seller.mk_wallet[1] if seller.mk_wallet and seller.mk_wallet[0] > t_buy else None
                f = TT.sale_moved_finding(sw, sa, price, R) if sw is not None else None
                if f:
                    h.finding('gold not moved to the seller after a sale', seller.name, f, getattr(seller, 'last_pos', None))
            before = cache.get(oid)
            if isinstance(before, dict):
                await asyncio.sleep(0.4)
                pr = await self.mreq('prices', {'id': oid}, ['prices'])
                f = TT.history_finding(before, ((pr or {}).get('data') or {}).get('gold') or {}) if pr is not None else None
                if f:
                    h.finding('price history not updated after a sale', self.name, '%s: %s' % (row.get('name'), f), self.last_pos)
        if me['potions_low'] and not bought_potion and len(self.mk_orders or {}) < TT.ORDER_MAX and rng.random() < TT.ORDER_P \
                and h.potion_names:
            cid = sorted(h.potion_names)[int(rng.random() * len(h.potion_names))]
            found = await self.mreq('orderFind', {'q': h.potion_names[cid]}, ['orderFind'])
            items = ((found or {}).get('data') or {}).get('items') or []
            _, spend = TT.budget(bank, self.level)
            plan = TT.order_plan(items[0] if items else None, h.npc_buy.get(cid), spend, rng, R)
            if plan is not None and h.cap.take(time.monotonic()):
                plan['filter'] = {}
                r = await self.mreq('orderPost', plan, ['done', 'error'])
                rd = (r or {}).get('data') or {}
                if r is not None and r.get('action') == 'done' and rd.get('what') == 'orderPost':
                    m['orders'] += 1
                    m['fees'] += TT.fee(R, plan['price'] * plan['quantity'])
                    self.mk_orders[rd.get('id')] = time.monotonic()
                    self.results.log(self, 'market', 'buy order: %dx %s at %d gold' % (plan['quantity'], h.potion_names[cid], plan['price']))
                else:
                    TT.count(m['refused'], 'orderPost: ' + str(rd.get('text') or 'no answer')[:50])

    # -- trades between two bots
    async def do_trade(self, clock):
        """O805: a trade with a tester near: its move in an open deal, else a new deal (a gift of potions to a party member that ran out, a
        piece its class cannot wear to a class that can, now and then a sale). -> True / False / None (not judged)"""
        if self.name in PARTY_BUSY or self.stay:
            return None
        h = self.thub()
        d = h.deal_of(self.name)
        if d is None:
            d = await self.deal_start(time.monotonic())
            if d is None:
                return None
        return await self.deal_play(d, clock)

    async def deal_start(self, now):
        h = self.thub()
        if not h.may_deal(self.name, now):
            return None
        rep = await self.helper_says('bag', 'bag', 6.0)
        if not isinstance(rep, dict) or rep.get('err'):
            return None
        self.bag_report = rep
        rows = rep.get('rows') or []
        fits = self.trade_fits()
        near = [b for _, b in self.near_testers(TT.TRADE_NEAR) if b.social_free() and h.deal_of(b.name) is None]
        if not near:
            return None
        rng = self.talker_of().rng
        g = self.group()
        names = {b.name for b in near}
        short = [n for n in (g.names() if g is not None else []) if n != self.name and n in names and now - h.short.get(n, -1e9) < 120.0]
        pots = [r for r in rows if r.get('k') == 'supply' and r.get('cid') in h.potion_ids] or [r for r in rows if r.get('k') == 'supply']
        if short and pots:
            d = h.start('gift', self.name, short[0], dict(pots[0], name='potions'), now)
            if d is not None:
                d.go('agreed', now)
                h.short.pop(short[0], None)
                self.deal_say(d, 'gift')
            return d
        others = [{'name': b.name, 'cls': b.cls, 'level': b.level, 'pos': b.last_pos, 'free': True} for b in near]
        me = {'name': self.name, 'cls': self.cls, 'level': self.level, 'pos': self.last_pos}
        for r in rows:
            if not r.get('s') or r.get('k') in ('supply', 'currency', 'container', 'locked'):
                continue
            to = TT.pick_receiver(r.get('id'), me, others, fits)
            if to:
                ask, _ = TT.price_offer(None, h.npc_sell.get(r.get('cid')), rng, h.rules, r.get('n') or 1)
                d = h.start('handoff', self.name, to, dict(r, name='item %s' % r.get('id')), now, ask)
                if d is not None:
                    self.deal_say(d, 'sell_offer', item=d.item_name)
                return d
        sell = [r for r in rows if r.get('k') == 'sell']
        trader = float(((self.persona or {}).get('mix') or {}).get('trader', 0.25))
        if sell and rng.random() < 0.3 + 0.7 * trader:
            r = rng.choice(sell)
            ask, _ = TT.price_offer(None, h.npc_sell.get(r.get('cid')), rng, h.rules, r.get('n') or 1)
            d = h.start('sale', self.name, rng.choice(near).name, dict(r, name='item %s' % r.get('id')), now, ask)
            if d is not None:
                self.deal_say(d, 'sell_offer', item=d.item_name)
            return d
        return None

    async def deal_play(self, d, clock):
        """this bot's moves in the deal `d` until it ends (its partner plays its own in its own act loop)"""
        h = self.thub()
        self.deal_closed_sent = False
        role = d.role(self.name)
        plan = {'seller': ['Offer the item in the trade window', 'Accept the partner\'s gold or item', 'Check what moved'],
                'buyer': ['Ask the price', 'Put gold or an item in the window', 'Accept', 'Check what moved']}.get(role, [])
        while d.is_open() and self.alive and not self.died and not clock['stop']:
            now = time.monotonic()
            self.live_set(goal='Trade', why='%s (%s, %s)' % (d.label(), role, d.state), plan=plan)
            if d.late(now):
                if (d.window or d.counter) and self.conn:
                    self.deal_closed_sent = True
                    self.conn.send(TT.PKT_CLOSE)
                h.end(d, 'failed', now, 'the deal took over %d s (%s)' % (TT.DEAL_BUDGET, d.state))
                break
            if self.bot_named(d.other(self.name)) is None:
                h.end(d, 'failed', now, 'the partner logged out')
                break
            if d.turn(self.name) or d.state == 'accepted':
                await self.deal_step(d, role, now)
            await asyncio.sleep(0.4)
        if d.state == 'done':
            return True
        return False if d.state == 'failed' else None

    async def deal_pay_row(self, d, gift):
        """the buyer's row for the window: coins worth the price, else its cheapest item (a gift: its cheapest item)"""
        rep = await self.helper_says('bag', 'bag', 6.0)
        if not isinstance(rep, dict) or rep.get('err'):
            return None, None
        rows = rep.get('rows') or []
        row, worth = (None, 0) if gift else TT.pay_stack(rows, d.ask)
        if row is None:
            row = TT.cheapest(rows, keep=(d.item_id,))
        if row is None:
            return None, rep
        d.pay_row, d.bag_cid = row, rep.get('bagClientId')
        if row.get('id') in TT.COINS:
            d.pay_gold = worth or TT.COINS[row['id']] * int(row.get('n') or 1)
        else:
            d.pay_item = row.get('id')
        return row, rep

    async def deal_step(self, d, role, now):
        h = self.thub()
        st = d.state
        other = self.bot_named(d.other(self.name))
        if other is None:
            return
        if st == 'proposed' and role == 'buyer':
            self.deal_say(d, 'ask_price')
            d.go('asked', now)
        elif st == 'asked' and role == 'seller':
            self.deal_say(d, 'price', price=d.ask)
            d.go('priced', now)
        elif st == 'priced' and role == 'buyer':
            row, rep = await self.deal_pay_row(d, False)
            value = h.npc_sell.get(d.item.get('cid'), 0) * d.count or None
            ok, why = TT.buyer_says_yes(d, TT.budget(int((rep or {}).get('gold') or 0), self.level)[1], value, self.talker_of().rng)
            if not ok or row is None:
                self.deal_say(d, 'no_deal')
                h.end(d, 'declined', now, why if not ok else 'nothing to pay with')
                return
            self.deal_say(d, 'deal')
            d.go('agreed', now)
        elif st == 'agreed' and role == 'seller':
            before = await self.count_read([d.item_id] + ([d.pay_item] if d.pay_item else []))
            if before is not None:
                d.before[self.name] = before
            await self.open_bag(self.bag_report or {})
            self.conn.send(TT.pkt_request(d.item.get('i', 0), d.item.get('cid', 0), other.cid))
            d.sent_at = time.monotonic()
            d.go('offered', d.sent_at)
        elif st == 'offered' and role == 'buyer':
            if not d.window.get(d.seller):
                if now - getattr(d, 'sent_at', now) > TT.WINDOW_WAIT:
                    h.finding('a trade window that never opened', d.seller, '%s: 0x7D sent, no own offer window in %d s' % (
                        d.label(), TT.WINDOW_WAIT))
                    h.end(d, 'failed', now, 'the window never opened')
                return
            if getattr(d, 'pay_row', None) is None:
                row, _ = await self.deal_pay_row(d, d.kind == 'gift')
                if row is None:
                    if other.conn:
                        other.deal_closed_sent = True
                        other.conn.send(TT.PKT_CLOSE)
                    h.end(d, 'declined', now, 'nothing to put in the window')
                    return
            before = await self.count_read([d.item_id] + ([d.pay_item] if d.pay_item else []))
            if before is not None:
                d.before[self.name] = before
            if d.pay_item and d.seller in d.before:   # the seller read before the buyer chose its item: its count of it is read now
                more = await other.count_read([d.pay_item])
                if more is not None:
                    d.before[d.seller][d.pay_item] = more.get(d.pay_item, 0)
            await self.open_bag({'bagClientId': getattr(d, 'bag_cid', None)})
            self.conn.send(TT.pkt_request(d.pay_row.get('i', 0), d.pay_row.get('cid', 0), other.cid))
            d.go('countered', time.monotonic())
        elif st == 'countered' and self.name not in d.accepted:
            if d.counter.get(self.name):
                self.conn.send(TT.PKT_ACCEPT)
                d.accepted[self.name] = time.monotonic()
                if len(d.accepted) == 2:
                    d.go('accepted', time.monotonic())
            elif now - d.moved_at > TT.WINDOW_WAIT:
                h.finding('a trade window that never opened', self.name, '%s: no counter offer window in %d s' % (d.label(), TT.WINDOW_WAIT))
                self.deal_closed_sent = True
                self.conn.send(TT.PKT_CLOSE)
                h.end(d, 'failed', now, 'the counter offer never showed')
        elif st == 'accepted' and self.name not in d.after:
            if d.cancelled:
                h.finding('a trade window that closed by itself', self.name, '%s: "Trade cancelled." after both accepted' % d.label())
                h.end(d, 'failed', now, 'cancelled by the server')
                return
            if not d.closed_at and now - d.moved_at < TT.CLOSE_WAIT:
                return
            if not d.closed_at:
                h.finding('a trade window that never closed', self.name, '%s: no close %d s after both accepted' % (d.label(), TT.CLOSE_WAIT))
            after = await self.count_read([d.item_id] + ([d.pay_item] if d.pay_item else []))
            d.after[self.name] = after if after is not None else {}
            if len(d.after) == 2:
                self.deal_judge(d)

    def deal_judge(self, d):
        """both sides read after the close: what moved against what was put (tester_trade.trade_findings)"""
        h = self.thub()
        d.before = {k: v for k, v in d.before.items() if v}
        d.after = {k: v for k, v in d.after.items() if v}
        bad = TT.trade_findings(d)
        for kind, detail in bad:
            h.finding(kind, self.name, detail, self.last_pos)
        moved = not any(k.startswith('an item not moved') or k.startswith('gold not moved') for k, _ in bad)
        h.end(d, 'done' if moved else 'failed', time.monotonic(), '' if moved else 'nothing moved')
        if moved:
            self.deal_say(d, 'thanks_trade')
            self.results.log(self, 'trade', 'done: ' + d.label())

    # ---------------------------------------------------------------- O810: crafting and professions (tester_craft.py)
    # A craft visit is one need of the walking run (`craft`, CR.needs): a look (its orbs, gems and pieces, its materials and professions, its
    # gold), then one step (CR.next_step): a gather by its profession, a sale, a recipe at a base crafting table, orbs and gems on its own pieces,
    # a salvage, a purchase at the Gambler, a fusion, an order at the Orb Exchange. The steps reuse the check functions of tester_checks.py
    # (gather_walk, flay_walk, angle_walk, chore_trade, chore_salvage, craft_found, the Bench) and read the windows' answers back.
    craft_mem = None

    def craft_stats(self):
        st = self.results.d.get('craft')
        if st is None:
            st = self.results.d['craft'] = CR.new_stats()
            st['source'] = craft_book()['source']
        return st

    def craft_me(self):
        m = self.craft_mem
        if m is None:
            if self.persona is None:
                self.persona = TE.personality(self.index)
            m = self.craft_mem = {'profs': CR.pick_professions(self.persona, self.index), 'budget': None, 'last': None, 'done': {},
                                  'gamble_at': None, 'facts': {}, 'refine_ok': True, 'plain': False, 'rng': random.Random(7877 * (self.index + 1))}
            CR.note_bot(self.craft_stats(), self.name, m['profs'])
        return m

    def craft_busy(self):
        """a check or a party check holds the bot (PARTY_BUSY, the checks of this run not done): no craft visit"""
        return self.name in PARTY_BUSY or self.checks_stay() or (self.checks is not None and not self.checks_done)

    def craft_state(self, now):
        m, f = self.craft_me(), (self.craft_mem or {}).get('facts') or {}
        rep = self.bag_report or {}
        return {'level': self.level, 'min_level': craft_book()['min_level'], 'busy': self.craft_busy(), 'party': self.group() is not None,
                'since': None if m['last'] is None else now - m['last'], 'held': f.get('held', 0), 'orbs': f.get('orbs', 0), 'junk': f.get('junk', 0),
                'plain': m['plain'], 'resting': bool(self.back_at), 'bag': TC.bag_fill(rep) if rep else 0.0}

    def craft_ready(self, now):
        m = self.craft_me()
        return {'craft'} if m['last'] is None or now - m['last'] >= CR.COOLDOWN else set()

    def craft_find(self, kind, detail):
        CR.add_finding(self.craft_stats(), kind, detail, self.name)
        self.results.log(self, 'BUG' if kind else 'do', 'craft finding: %s: %s' % (kind, detail))

    def craft_text(self, text):
        f = CR.text_finding(text)
        if f:
            self.craft_find(*f)

    async def craft_look(self, io):
        """the facts of a visit: `!tester found` (orbs, gems, runes, pieces), `!tester gather` (materials, professions, bank), `!tester craft`
        (gold, crafting skills). None when the helper is older than this need (no `craft` answer)"""
        m = self.craft_me()
        rep, _ = await TX.found_look(io)
        g = await io.helper('gather state', 'gather', TX.ANSWER)
        c = await io.helper('craft', 'craft', TX.ANSWER)
        if not isinstance(c, dict) or c.get('err'):
            CR.note_step(self.craft_stats(), 'look', 'no craft answer (helper older than O810)')
            return None
        g = g if isinstance(g, dict) else {}
        gold = int(c.get('money') or 0) + int(c.get('bank') or 0)
        if m['budget'] is None:
            m['budget'] = CR.Budget(self.level, gold)
        orbs, gems, runes = TX.found_totals(rep) if rep else ({}, 0, 0)
        junk = sum(1 for p in (rep or {}).get('pieces') or [] if int(p.get('chase') or 0) <= 0 and not p.get('unique'))
        levels = {k: int((v or {}).get('level') or 0) for k, v in (g.get('prof') or {}).items()}
        CR.note_bot(self.craft_stats(), self.name, m['profs'], {k: v for k, v in levels.items() if k in m['profs']})
        b = m['budget']
        f = {'profs': m['profs'] if g.get('levelOk', True) else [], 'held': int(g.get('held') or 0), 'refine_ok': m['refine_ok'],
             'orbs': sum(orbs.values()), 'gems': gems, 'runes': runes, 'junk': junk, 'plain': m['plain'], 'gold': gold,
             'budget': b.left('craft'), 'gamble_left': b.left('gamble'), 'gamble_due': CR.gamble_due(m['gamble_at'], time.monotonic()),
             'extra_orbs': sum(CR.extra_orbs(orbs).values()), 'done': m['done'], 'rep': rep, 'gather': g, 'craft': c}
        m['facts'] = {k: f[k] for k in ('held', 'orbs', 'junk')}
        return f

    async def do_craft(self, clock):
        """O810: one craft visit (tester_craft.py): the look, the step its facts and its personality pick, the step played and read back.
        None (not judged) when nothing was to do, a check holds the bot or the helper is older than this need"""
        if self.craft_busy() or not self.walking():
            return None
        m = self.craft_me()
        m['last'] = time.monotonic()
        st = self.craft_stats()
        ops = self.args.ops
        ops.setdefault('craftingTable', CR.BASE_CRAFT_OPCODE)   # the base crafting tables (no Chaos opcode name)
        ops.setdefault('itemFusion', CR.FUSION_OPCODE)
        io = CheckIO(self, clock)
        f = await self.craft_look(io)
        if f is None:
            return None
        step, why = CR.next_step(f, m['rng'], self.persona)
        if step is None:
            CR.note_step(st, 'none', 'nothing to do')
            return None
        self.results.log(self, 'do', 'craft: %s (%s)' % (step, why))
        if self.results.live is not None:
            v = BL.decision_view('craft', '%s: %s' % (step, why), None, steps=CR.live_steps(step, why))
            self.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])
        ok = await getattr(self, 'craft_' + step)(io, f)
        m['done'][step] = m['done'].get(step, 0) + 1
        CR.note_step(st, step, 'ok' if ok else 'not judged' if ok is None else 'failed')
        if step in CR.AWAY_STEPS and self.walking() and not self.craft_busy():
            self.want_back, self.hunt_since = True, None   # it walked to a table or an NPC: the walk back to its hunt is the next `back` need
        return ok

    def craft_result(self, res):
        """a Result of a reused check: its text read for nil / placeholders; True (pass), None (skip), False (fail)"""
        if res is None:
            return None
        self.craft_text(res.detail)
        return True if res.status == TX.PASS else None if res.status == TX.SKIP else False

    async def craft_gather(self, io, f):
        """a gather by one of its professions, at its hunt or at a ground of its tier near it; the materials and the profession read back"""
        m, st = self.craft_me(), self.craft_stats()
        prof = m['rng'].choice(f['profs'])
        here = tuple(self.last_pos) if self.last_pos else None
        spot = CR.spot_pick(prof, self.level, craft_book(), here, m['rng'], (self.persona or {}).get('mix', {}).get('explorer', 0.25))
        if self.results.live is not None:
            v = BL.decision_view('craft', 'gathers: %s, %s' % (prof, spot['why']), None, steps=CR.live_steps('gather ' + prof, spot['why'], spot))
            self.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])
        if spot['kind'] == 'area':
            r = {'name': self.name, 'lead': True, 'walker': TX.RaidWalker(), 'inside': False}
            how, _ = await TX.walk_by_path(io, r, 'path pos %d %d %d' % tuple(spot['pos']), 'path', 8)
            if how != 'foot':
                spot = {'kind': 'hunt', 'key': 'hunt', 'why': 'the ground was not reached on foot: at its hunt'}
        if spot['kind'] == 'hunt' and self.hunt_since is None:
            await io.go('hunt')
        a = await io.helper('gather state', 'gather', TX.ANSWER)
        res = await getattr(TX, 'check_' + CR.CHECK_OF[prof])(io, self.name, self.cls, self.level)
        b = await io.helper('gather state', 'gather', TX.ANSWER)
        note = CR.gather_note(st, prof, spot['key'], res.status, res.detail, self.name)
        if note:
            self.craft_find(*note)
        sk = CR.skill_finding(prof, a, b, res.status)
        if sk:
            self.craft_find(*sk)
        if isinstance(a, dict) and isinstance(b, dict):
            bought = [k for k, v in (b.get('tools') or {}).items() if v and not (a.get('tools') or {}).get(k)]
            price = {r_['id']: int(r_.get('price') or 0) for r_ in b.get('buy') or [] if isinstance(r_, dict)}
            for k in bought:
                CR.note_gold(st, 'tools', price.get(CR.TOOL_IDS.get(k), 0))
                m['budget'].spend('craft', price.get(CR.TOOL_IDS.get(k), 0))
        return self.craft_result(res)

    async def craft_sell(self, io, f):
        res = await TX.check_chore_trade(io, self.name, self.cls, self.level)
        CR.count(self.craft_stats()['sold'], res.status)
        return self.craft_result(res)

    async def craft_refine(self, io, f):
        """a recipe at a base crafting table (extended opcode 91): the crafting hall on foot, the table of the book its materials feed, the
        recipe list read, a recipe it can make and use, the craft, the materials, the product and the gold read back"""
        m, st, b = self.craft_me(), self.craft_stats(), self.craft_me()['budget']
        cats = []
        for p in f['profs'] or CR.PROFESSIONS:
            if CR.BOOK_OF.get(p) and CR.BOOK_OF[p] not in cats:
                cats.append(CR.BOOK_OF[p])
        cat = cats[0]
        r = {'name': self.name, 'lead': True, 'walker': TX.RaidWalker(), 'inside': False}
        how, _, note = await TX.walk_to_place(io, r, 'craft')
        if note:
            TE.note_fallback(self.world(), 'craft: ' + note)
        if how not in ('foot', 'helper'):
            return None
        how, got = await TX.walk_by_path(io, r, 'craft path ' + cat, 'craft', 1)
        if how != 'foot':
            m['refine_ok'] = False
            return None
        look = await io.helper('craft ' + cat, 'craft', TX.ANSWER)
        t = (look or {}).get('table') if isinstance(look, dict) else None
        if not t:
            return None
        n0, p = self.recent_n, t.get('pos') or {}
        await io.use_at((p.get('x'), p.get('y'), p.get('z')), t.get('clientId'), t.get('stackpos') or 1)   # the table marks the bot (5 min, 2 tiles)
        await io.sleep(1.0)
        for line in self.recent[-min(self.recent_n - n0, len(self.recent)):] if self.recent_n > n0 else []:
            self.craft_text(line)
        pages = await self.craft_pages(io, cat)
        if pages is None:
            return False
        crafts = CR.crafts_of(pages)
        skill = ((look or {}).get('skills') or {}).get(cat)
        money = int((look or {}).get('money') or 0)
        mats = set(craft_book()['materials'])
        recipe = CR.recipe_pick(crafts, skill, money, b.left('craft'), mats, m['rng'])
        if recipe is None:
            if CR.recipe_pick(crafts, skill, money, money, mats, m['rng']) is not None:
                st['budget_stops'] += 1
            m['refine_ok'] = False
            return None
        name = str(recipe.get('name') or recipe.get('id'))
        if self.results.live is not None:
            v = BL.decision_view('craft', 'crafts %s at the %s table' % (name, cat), None, steps=CR.live_steps('craft', cat, None, name))
            self.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])
        c0 = await io.helper('craft count %d' % int(recipe.get('id') or 0), 'craft', TX.ANSWER)
        replies = await io.collect('craftingTable', 'craft', [{'category': cat, 'craftId': int(recipe['index'])}], 3.0)
        after, broken = CR.join_all(replies)
        if broken:
            self.craft_find('a crafting window answered broken JSON', 'opcode %d: %s' % (CR.BASE_CRAFT_OPCODE, broken[:80]))
        if not after:
            after = await self.craft_pages(io, cat, quiet=True) or []
        c1 = await io.helper('craft count %d' % int(recipe.get('id') or 0), 'craft', TX.ANSWER)
        for msg in replies:
            if isinstance(msg, dict) and isinstance(msg.get('data'), dict):
                self.craft_text(msg['data'].get('text'))
        outcome, fs = CR.craft_findings(recipe, replies, crafts, CR.crafts_of(after),
                                        (c0 or {}).get('count') if isinstance(c0, dict) else None,
                                        (c1 or {}).get('count') if isinstance(c1, dict) else None, skill, money)
        for kind, detail in fs:
            self.craft_find(kind, detail)
        CR.count(st['crafts'].setdefault(name[:40], {}), outcome)
        if outcome in ('ok', 'fault'):
            b.spend('craft', recipe.get('cost'))
            CR.note_gold(st, 'recipes', recipe.get('cost'))
        return True if outcome == 'ok' else False if outcome == 'fault' else None

    async def craft_pages(self, io, cat, quiet=False):
        """every page of a category's recipe list (`fetch`, 10 a page, joined from its 512-byte pieces); None, with the finding, when the window
        did not answer twice or answered broken JSON"""
        for attempt in range(2):
            msgs = await io.collect('craftingTable', 'fetch', [{'category': cat, 'page': 1}], 2.0)
            pages, broken = CR.join_all(msgs)
            if broken:
                self.craft_find('a crafting window answered broken JSON', 'opcode %d fetch: %s' % (CR.BASE_CRAFT_OPCODE, broken[:80]))
                return None
            if pages:
                total = min(8, int(pages[-1].get('totalPages') or 1))
                if total > 1:
                    more = await io.collect('craftingTable', 'fetch', [{'category': cat, 'page': p} for p in range(2, total + 1)], 2.0)
                    extra, broken = CR.join_all(more)
                    pages += extra
                return pages
        if not quiet:
            self.craft_find('a crafting window did not answer', 'opcode %d: no recipe list for %s, asked twice' % (CR.BASE_CRAFT_OPCODE, cat))
        return None

    async def craft_orbs(self, io, f):
        """the orbs it holds on its own pieces (CR.orb_plan), each read back on the bench and the tooltip; another piece of the bag is
        looked at before and after each orb (an orb that changes the wrong item)"""
        m, st = self.craft_me(), self.craft_stats()
        rep = f.get('rep') or {}
        pieces = sorted((p for p in rep.get('pieces') or [] if not p.get('unique')), key=lambda p: -int(p.get('chase') or 0))[:TX.FOUND_PIECES]
        if not pieces:
            return None
        bench = TX.Bench(io, self.name, self.cls, 'craft_play')
        await io.open_bag(rep.get('bagClientId'))
        await io.sleep(1.0)
        others = [p for p in rep.get('pieces') or [] if p not in pieces[:1]]
        other = {'index': others[-1]['i'], 'id': others[-1]['id'], 'clientId': others[-1]['cid']} if others else None
        used_any = None
        for p in pieces:
            item = {'index': p['i'], 'id': p['id'], 'clientId': p['cid']}
            before, sti = await bench.view(item)
            if before is None:
                continue
            used = 0
            while True:
                plan = CR.orb_plan(sti, bench.counts, used, m['budget'])
                if plan is None:
                    break
                orb, label, _ = plan
                held0 = int(bench.counts.get(orb) or 0)
                other0 = await bench.tooltip(other) if other and other['index'] != item['index'] else None
                res = await bench.apply(orb, item, sti)
                if not isinstance(res, dict):
                    self.craft_find('a crafting window did not answer', 'no answer to the %s' % label)
                    return False
                if not res.get('ok'):
                    self.craft_text(res.get('text'))
                    break
                after, st2 = await bench.view(item)
                if after is None:
                    break
                other1 = await bench.tooltip(other) if other0 is not None else None
                problems = TX.orb_problems(orb, before, after)
                if TX.upheaval_count_only(orb, before, after, problems):
                    problems = [x for x in problems if 'a reroll keeps both' not in x]
                fs = CR.orb_findings(label, res, before['tip'], after['tip'], other0, other1, held0, bench.counts.get(orb), problems)
                for kind, detail in fs:
                    self.craft_find(kind, detail)
                CR.count(st['orbs'], label)
                m['budget'].orbs += 1
                used += 1
                used_any = (used_any is not False) and not fs
                before, sti = after, st2
        return used_any

    async def craft_gems(self, io, f):
        res = await TX.check_craft_found(io, self.name, self.cls, self.level)
        st = self.craft_stats()
        mg, mr = re.search(r'(\d+) gem', res.detail or ''), re.search(r'(\d+) rune', res.detail or '')
        if res.status == TX.PASS:
            st['gems'] += int(mg.group(1)) if mg else 0
            st['runes'] += int(mr.group(1)) if mr else 0
        elif res.status == TX.FAIL:
            self.craft_find('a gem, rune or orb did not do what its text says', res.detail)
        return self.craft_result(res)

    async def craft_salvage(self, io, f):
        res = await TX.check_chore_salvage(io, self.name, self.cls, self.level)
        st = self.craft_stats()
        CR.count(st['salvage'], res.status)
        sh = re.search(r'shards (\d+) -> (\d+)', res.detail or '')
        if res.status == TX.PASS and sh and int(sh.group(2)) <= int(sh.group(1)):
            self.craft_find('salvage giving nothing', res.detail)
            return False
        if res.status == TX.FAIL:
            self.craft_find('an item lost or duplicated in a salvage' if 'lists' in (res.detail or '') else 'salvage giving nothing', res.detail)
        return self.craft_result(res)

    async def craft_gamble(self, io, f):
        """the Gambler (Mordecai Ashwager): the cheapest sealed piece inside its gamble budget, bought by the window; the gold, the sold mark and
        the item count read back (tester_checks.gamble_verdict), an offer above its level or a unique from it are findings"""
        m, st, b = self.craft_me(), self.craft_stats(), self.craft_me()['budget']
        m['gamble_at'] = time.monotonic()
        why, _ = await TX.chore_walk(io, self.name, 'Mordecai Ashwager')
        if why:
            return None
        try:
            reply = await io.request('gamble', 'open', {}, ('state',), TX.ANSWER)
            a = (reply or {}).get('data') if isinstance(reply, dict) else None
            if not isinstance(a, dict):
                return None
            within = dict(a, money=min(int(a.get('money') or 0), b.left('gamble')))
            row = TX.gamble_pick(within)
            if row is None:
                if TX.gamble_pick(a) is not None:
                    st['budget_stops'] += 1
                return None
            bench0 = await io.request('crafting', 'open', {}, ('state',), TX.ANSWER)
            held0 = await TX.gamble_count(io, row)   # O821: the copies of the item by its id, not the backpack's used slots
            await io.sleep(TX.GAMBLE_GAP)
            bought = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('state', 'result'), TX.ANSWER)
            await io.sleep(1.0)
            again = await io.request('gamble', 'open', {}, ('state',), TX.ANSWER)
            held1 = await TX.gamble_count(io, row)
            bench1 = await io.request('crafting', 'open', {}, ('state',), TX.ANSWER)
            status, text = TX.gamble_verdict(row, a, (again or {}).get('data') if isinstance(again, dict) else None, held0, held1, bought)
            items = lambda x: (((x or {}).get('data') or {}).get('items') if isinstance(x, dict) else None) or []   # noqa: E731
            for kind, detail in CR.gamble_findings(self.level, a.get('items'), row if status == TX.PASS else None, items(bench0), items(bench1)):
                self.craft_find(kind, detail)
            if status == TX.FAIL:
                self.craft_find('an item lost or duplicated at the Gambler', text)
            if status == TX.PASS:
                b.spend('gamble', row['p'])
                st['gambles']['bought'] += 1
                st['gambles']['gold'] += int(row['p'])
                CR.note_gold(st, 'gamble', row['p'])
            return True if status == TX.PASS else False if status == TX.FAIL else None
        finally:
            await io.request('gamble', 'close', {}, [], TX.ANSWER)

    async def craft_raw(self, opname, payload, expect, timeout):
        """a window whose JSON is not {action, data} (the base item fusion: {action, items}): sent as it is, the first answer of `expect`"""
        op = self.args.ops.get(opname)
        if op is None or not self.alive:
            return None
        fut = asyncio.get_event_loop().create_future()
        waiter = (op, set(expect), fut)
        self.waiters.append(waiter)
        try:
            self.conn.send(b'\x32' + bytes([op]) + LT.string(json.dumps(payload, separators=(',', ':'))))
            await self.conn.w.drain()
            return await asyncio.wait_for(fut, timeout)
        except (asyncio.TimeoutError, ConnectionError, OSError):
            return None
        finally:
            if waiter in self.waiters:
                self.waiters.remove(waiter)

    async def craft_fuse(self, io, f):
        """the item fusion (opcode 67): three plain copies of a listed item (CR.fusion_pick: never a unique, set, locked or rolled copy); the
        bench's items before and after: the three copies gone, every kept piece still there"""
        m, st = self.craft_me(), self.craft_stats()
        pbp = {str(p['i']): p for p in (f.get('rep') or {}).get('pieces') or []}
        b0 = await io.request('crafting', 'open', {}, ('state',), TX.ANSWER)
        items0 = (((b0 or {}).get('data') or {}).get('items') if isinstance(b0, dict) else None) or []
        cid = CR.fusion_pick(items0, craft_allow(), pbp)
        m['plain'] = cid is not None
        if cid is None:
            CR.count(st['fusions'], 'nothing to fuse')
            return None
        reply = await self.craft_raw('itemFusion', {'action': 'fuse', 'items': [{'clientId': cid}] * CR.FUSE_COPIES},
                                     ('fused_success', 'invalid_item'), TX.ANSWER)
        await io.sleep(1.0)
        b1 = await io.request('crafting', 'open', {}, ('state',), TX.ANSWER)
        items1 = (((b1 or {}).get('data') or {}).get('items') if isinstance(b1, dict) else None) or []
        action = (reply or {}).get('action') if isinstance(reply, dict) else None
        CR.count(st['fusions'], action or 'no answer')
        self.craft_text((reply or {}).get('message') if isinstance(reply, dict) else None)
        fs = CR.fusion_findings(cid, True, reply, items0, items1, pbp)
        for kind, detail in fs:
            self.craft_find(kind, detail)
        m['plain'] = False
        return False if fs else (True if action == 'fused_success' else None)

    async def craft_exchange(self, io, f):
        """the Orb Exchange: one orb it holds more of than its plan needs, sold for gold when the bid is fair (CR.exchange_plan); the wallet read
        back (the orb in escrow). A tester's book is the testers' own (orbexchange.lua realmOf): a tester in a player's book is a finding"""
        st = self.craft_stats()
        meta = await io.request('orbExchange', 'open', {}, ('meta',), TX.ANSWER)
        d = (meta or {}).get('data') if isinstance(meta, dict) else None
        if not isinstance(d, dict):
            CR.count(st['exchange'], 'no window')
            return None
        if d.get('realmName') not in (None, 'Testers'):
            self.craft_find('a tester trades in a player book of the Orb Exchange', 'realm %s (%s)' % (d.get('realm'), d.get('realmName')))
            return False
        have = {str(k): int(v or 0) for k, v in (d.get('have') or {}).items()} if isinstance(d.get('have'), dict) else {}
        extra = CR.extra_orbs(have)
        if not extra:
            CR.count(st['exchange'], 'nothing to sell')
            return None
        key = sorted(extra, key=lambda k: (-extra[k], k))[0]
        bk = await io.request('orbExchange', 'book', {'base': key, 'quote': 'gold'}, ('book', 'error'), TX.ANSWER)
        order, why = CR.exchange_plan(extra, (bk or {}).get('data') if isinstance(bk, dict) else None, d.get('gold'))
        if order is None:
            CR.count(st['exchange'], 'looked (%s)' % ('not fair' if 'not fair' in why else 'no price'))
            return None
        done = await io.request('orbExchange', 'place', order, ('done', 'error'), TX.ANSWER)
        act = (done or {}).get('action') if isinstance(done, dict) else None
        self.craft_text(((done or {}).get('data') or {}).get('text') if isinstance(done, dict) else None)
        if act != 'done':
            CR.count(st['exchange'], 'refused' if act == 'error' else 'no answer')
            return None
        CR.count(st['exchange'], 'placed')
        w = await io.request('orbExchange', 'wallet', {}, ('wallet',), TX.ANSWER)
        h1 = (((w or {}).get('data') or {}).get('have') or {}) if isinstance(w, dict) else {}
        if isinstance(h1, dict) and key in have and int(h1.get(key) or 0) >= have[key]:
            self.craft_find('an orb not taken by an exchange order', '%s: %d held before, %s after an order of 1' % (key, have[key], h1.get(key)))
            return False
        return True

    # ---------------------------------------------------------------- O803: walk, explore, decide by needs
    clock = None
    explorer = None
    commute = None
    idle_watch = None
    want_back = False
    persona = None
    done_at = None
    route_hunt = None
    last_pos = None
    _rng = None

    def walking(self):
        """O803: the bot walks to its errands and hunts and decides by its needs; not in closed test mode, the journey or the video run (their own
        rules), not with --teleports (the run of before)"""
        a = getattr(self, 'args', None)
        return bool(getattr(a, 'walk', False) and not (getattr(a, 'closed', False) and not getattr(a, 'guided', False))   # O820: a guided run walks, closed or not
                    and not getattr(a, 'journey', False) and not getattr(a, 'video', False))

    def rng(self):
        if self._rng is None:
            self._rng = random.Random(15485863 * (self.index + 1))
        return self._rng

    def clock_ref(self):
        return self.clock if self.clock is not None else {'until': time.monotonic() + 3600.0, 'stop': False}

    def world(self):
        w = self.results.d.get('explore')
        if w is None:
            w = self.results.d['explore'] = TE.new_world()
        return w

    def moved(self):
        w = getattr(self, 'idle_watch', None)
        if w is not None:
            w.moved(time.monotonic(), self.last)

    def fallback(self, why):
        """a helper teleport in place of a walk: counted with its reason (the report's "helper teleports in place of walking")"""
        TE.note_fallback(self.world(), why)
        self.results.log(self, 'do', 'helper teleport in place of walking: ' + why)

    def need_state(self, now):
        rep = self.bag_report or {}
        g = self.hub().parties.group_of(self.name) if getattr(self, 'results', None) is not None else None
        resting = bool(self.back_at) or (g is not None and g.rest_until > now)   # O804: the party rests together after a flee or a death
        return {'health': self.health, 'resting': resting, 'back': bool(self.want_back),
                'at_hunt': self.hunt_since is not None and not resting and not self.want_back,
                'bag': TC.bag_fill(rep) if rep else 0.0, 'keep_due': bool(rep) and TC.keep_due(rep),
                'hunt_failing': TC.hunt_outcome(now, self.hunt_since, self.last_progress) == 'failed',
                'since': {k: now - t for k, t in (self.done_at or {}).items()},
                'unvisited': self.explorer.unvisited if self.explorer is not None else None,
                'others': max(0, len(ONLINE) - 1), 'kills': len(self.kills),
                'idle': self.idle_watch.idle(now) if self.idle_watch is not None else 0.0,
                'scenarios': bool(getattr(self.args, 'next_request', None))}

    def decide(self, now):
        """O803: the need with the best scores (tester_explore.needs, choose): -> (behaviour, why, score)"""
        if self.name in self.group_hub().held:   # O809: a member of another bot's run: its leader moves it
            return 'groupwait', 'in the group run of %s: its leader walks it and fights with it' % self.group_hub().held[self.name], None
        w = self.world()
        if self.persona is None:
            self.persona = TE.personality(self.index)
        if not self.__dict__.get('persona_counted'):
            self.persona_counted = True
            w['personas'][self.persona['main']] = w['personas'].get(self.persona['main'], 0) + 1
        scores = TE.needs(self.need_state(now), self.persona)
        soc = self.social_state(now)
        scores.update(SOC.needs(soc, self.persona))   # O804: party life and talk
        scores.update(TQ.needs(self.quest_state(now), self.persona))   # O806: quests and NPC talk
        scores.update(TH.needs(self.home_state(now), self.persona))   # O807: the bank and the house
        ready = self.sched.ready(now) | {'rest', 'back', 'hunt', 'wander', 'quest', 'npc'}
        scores.update(GC.needs(self.group_state(now), self.persona))   # O809: dungeons and raids (its own gap and caps, no cooldown of the scheduler)
        ready.add('grouprun')
        scores.update(STY.needs(self.style_state(now), self.persona, self.style_of()['taste']))   # O812: its look, its mount
        if self.style_ready(now):
            ready.add('style')
        scores.update(CR.needs(self.craft_state(now), self.persona))   # O810: crafting and professions
        ready |= self.craft_ready(now)   # O810: its own cooldown (CR.COOLDOWN), not the scheduler's
        scores.update(WG.needs(self.wager_state(now), self.persona))   # O816: the roulettes and the Gambler (closed test mode only)
        ready |= self.wager_ready(now)   # O816: its own gap (WG.WAGER_GAP)
        scores.update(self.codex_needs(now))   # O813: the Codex and the achievements (their own gaps)
        ready |= {'codex', 'achieve'}
        scores.update(self.shops_needs(now))   # O814: the NPC shops and the exchange NPCs (their own gaps)
        ready |= {'shops', 'exchange'}
        scores.update(self.event_needs(now))   # O817: an event it heard, the weekly windows (their own gaps)
        ready |= {'event', 'weekly'}
        scores.update(self.daily_needs(now))   # O818: the daily reward, the tasks of the day, the season pass
        ready.add('daily')
        if soc.get('role') or soc.get('invite_from'):
            ready.add('party')   # in a party (or an invite waits): no cooldown of the scheduler
        trade = self.trade_state(now)
        scores.update(TT.needs(trade, self.persona))   # O805: the market and trades with other bots
        if trade.get('deal_turn') or trade.get('gift_to'):
            ready.add('trade')   # a deal waits for its move: no cooldown of the scheduler
        scores.update(TG.needs(self.guild_state(now), self.persona))   # O808: guild life and wars (paced by tester_guild.GUILD_GAP)
        ready.add('guild')
        pvp = PVP.needs(self.pvp_state(now), self.persona, self.index)   # O811: PvP and the arena (tester_pvp.py)
        scores.update(pvp)
        ready |= set(pvp)
        scores.update(TA.needs(self.auction_state(now), self.persona))   # O815: the Character Bazaar and the market deeper (its own gaps)
        ready.add('auction')
        CDX.goal_boost(scores, self.codex_goal())   # O813: the need that works toward the achievement it chases
        DLY.task_boost(scores, self.daily_task())   # O818: the need that moves the task of the day it chases
        # O819: talk is said in passing, never a behaviour that holds the bot; a need that could not act waits its cool-off; the guards;
        # the time budget (field stints, town trips that bunch the errands)
        scores.pop('pm', None)
        ready -= self.tu_aside().blocked(now)
        guard = self.tu_guards(now)
        if guard is not None:
            return guard
        b = self.tu_budget()
        scores, ready = b.filter(scores, ready, now, want_back=bool(self.want_back))
        self.tu_errand = b.mode == 'trip' and b.town_due(scores, ready) is not None
        got = TE.choose(scores, ready, self.rng())
        if trade.get('deal_turn') and 'trade' in scores and not (got and got[0] == 'rest'):
            got = ('trade', scores['trade'][0], scores['trade'][1])   # O805: a deal waits for its move: the partner stands there waiting
        if got is None:
            return 'wander', 'nothing else is ready: a few steps; %s' % b.words(now), None
        name, score, why = got
        b.picked(name, now)   # O819: a field need taken in a town trip ends the trip
        why = '%s; %s' % (why, b.words(now))   # O819: the time-use bucket on the staff map
        self.tu_side_talk(now, name)
        if name in self.sched.table:
            self.sched.ready_at[name] = now + self.sched.table[name][1]
        if self.done_at is None:
            self.done_at = {}
        self.done_at[name] = now
        w['picks'][name] = w['picks'].get(name, 0) + 1
        return name, why, score

    # ---------------------------------------------------------------- O819: bots act like players (tester_timeuse.py)
    tu_b = None
    tu_a = None
    tu_s = None
    tu_errand = False
    tu_move = False
    tu_side_at = 0.0
    tu_crowd_at = 0.0
    tu_tick_at = None
    tu_pos_poll = 0.0

    def tu_stats(self):
        st = self.results.d.get('timeuse')
        if st is None:
            st = self.results.d['timeuse'] = TU.new_stats()
        return st

    def tu_budget(self):
        if self.tu_b is None:
            self.tu_b = TU.Budget(stats=self.tu_stats())
        return self.tu_b

    def tu_aside(self):
        if self.tu_a is None:
            self.tu_a = TU.Aside()
        return self.tu_a

    def tu_spot(self):
        if self.tu_s is None:
            self.tu_s = TU.SpotWatch()
        return self.tu_s

    def tu_greets(self):
        h = self.hub()
        g = h.__dict__.get('greets')
        if g is None:
            g = h.greets = TU.Greetings()
        return g

    def tu_at_hunt(self):
        return self.hunt_since is not None and not self.back_at and not self.want_back

    def tu_need_rest(self):
        """a rest it needs: after a flee or a death, low health, the party resting"""
        g = self.group() if self.walking() else None
        return bool(self.back_at) or int(self.health or 0) < 60 or (g is not None and g.rest_until > time.monotonic())

    def tu_guards(self, now):
        """O819: the idle guard (stood over IDLE limit outside a fight, a window, a group wait or a rest it needs: a finding, then the hunt) and
        the crowd guard (more than CROWD max testers in one temple area: the ones with no town errand leave first). -> a decision or None"""
        spot, st = self.tu_spot(), self.tu_stats()
        if spot.due() and not self.tu_need_rest():
            stood, at = round(spot.stood), spot.anchor
            goal = self.last or '-'
            where = '%d,%d,%d' % tuple(at)
            TE.add_finding(self.world(), 'a bot stood idle over %d s' % TU.IDLE['limit'], at,
                           'stood idle %d s at %s doing %s' % (stood, where, goal), self.name)
            TU.note_idle_spot(st, at, goal)
            st['guards']['idle'] += 1
            spot.reset()
            self.results.log(self, 'do', 'idle guard: stood %d s at %s doing %s: goes hunting' % (stood, where, goal))
            if self.tu_budget().mode == 'trip':
                self.tu_budget().end_trip(now, 'the idle guard sent it hunting')
            if self.tu_at_hunt():
                self.tu_move = True   # at its spot already: do_hunt walks on to another
                return 'hunt', 'idle guard: stood %d s at its hunt with no fight: walks on to another spot' % stood, None
            self.want_back = True
            return 'back', 'idle guard: stood %d s at %s doing %s: goes hunting' % (stood, where, goal), None
        if self.hunt_since is None and self.last_pos and now >= self.tu_crowd_at and not self.tu_need_rest():
            self.tu_crowd_at = now + TU.CROWD['every']
            rows = []
            for b in self.hub().bots().values():
                if getattr(b, 'hunt_since', 0) is None and getattr(b, 'last_pos', None):
                    stood = b.tu_s.stood if getattr(b, 'tu_s', None) is not None else 0.0
                    rows.append((b.name, b.last_pos, bool(getattr(b, 'tu_errand', False)), stood))
            crowd = TU.crowd_of(self.name, self.last_pos, rows)
            if self.name in TU.crowd_leavers([(r[0], r[2], r[3]) for r in crowd]):
                st['guards']['crowd'] += 1
                self.want_back = True
                if self.tu_budget().mode == 'trip':
                    self.tu_budget().end_trip(now, 'left a temple crowd')
                self.results.log(self, 'do', 'crowd guard: %d testers stand here, no town errand: leaves first' % len(crowd))
                return 'back', 'crowd guard: %d testers stand in this temple area and it has no town errand: leaves first' % len(crowd), None
        return None

    def tu_side_talk(self, now, name):
        """O819: a line in passing (on the walk, at the hunt, in the party) now and then; the send is at once, nothing waits for it"""
        if name == 'rest' or now < self.tu_side_at:
            return None
        t = self.talker_of()
        social = float(((self.persona or {}).get('mix') or {}).get('social', 0.25))
        if t.rng.random() >= TU.TALK['side_p'] * (0.5 + 2.0 * social):
            return None
        lo, hi = TU.TALK['side_every']
        self.tu_side_at = now + lo + (hi - lo) * t.rng.random()
        said = self.chat_word()
        if said:
            self.tu_stats()['side_lines'] += 1
        return said

    def tu_after(self, name, ok, why, t0, now):
        """O819: after a behaviour of the decide loop: a need that could not act is put aside (a cool-off growing on repeats, one report line);
        an errand of a town trip counted; a talk that held the bot noted"""
        a, st = self.tu_aside(), self.tu_stats()
        if name in TU.TALKING:
            st['talk_hold_max'] = round(max(float(st.get('talk_hold_max') or 0), now - t0), 2)
        if ok is True:
            a.ok(name)
        elif name not in TU.NEVER_ASIDE and not self.died and self.alive:
            reason = '%s: %s' % ('failed' if ok is False else 'nothing to do or refused', (why or '').split(';')[0][:60])
            if a.put(name, now, reason) is not None:
                TU.note_aside(st, name, reason)
        self.tu_budget().errand_done(name)

    def tu_tick(self, now):
        """O819, in the guard loop: the time of the bot into its bucket (field / town / talk / rest / idle), the spot it stands at, the position
        asked from the helper when the staff map does not ask it"""
        if not self.walking() or not self.alive or self.died:
            self.tu_tick_at = None
            return
        last, self.tu_tick_at = self.tu_tick_at, now
        spot = self.tu_spot()
        name = self.last or ''
        spot.feed(now, self.last_pos, fight=self.fighting(), hold=name in TU.HOLDS, need_rest=self.tu_need_rest())
        if last is not None:
            dt = min(5.0, now - last)
            bucket = 'idle' if spot.idle() else TU.bucket_of(name, self.tu_at_hunt())
            self.tu_budget().add(bucket, dt)
            TU.add_secs(self.tu_stats(), bucket, name if bucket != 'idle' else 'idle: ' + (name or '-'), dt)
        if self.results.live is None and self.cid and now - max(getattr(self, 'live_pos_at', 0.0), self.tu_pos_poll) >= TU.IDLE['poll']:
            self.tu_pos_poll = now
            self.say('!tester info')   # the position for the idle guard (the staff map asks it already when it runs)

    def route(self):
        """the walking route of the journey (tester_journey.Journey: the temple teleport, the hall's stairs, the hunt teleports, the Town Portal),
        kept per bot; its helper teleports are its counted fallbacks"""
        j = self.commute
        if j is None:
            j = self.commute = TJ.Journey(self.name, self.cls, self.level, seed=self.index)
            j.sink = lambda text: self.results.log(self, 'ROUTE', text)
        return j

    def route_mark(self, j):
        return sum(j.fallback_counts.values()), j.walks, j.steps

    def route_synced(self, j, mark):
        w = self.world()
        new = sum(j.fallback_counts.values()) - mark[0]
        for text in (j.fallbacks[-new:] if new > 0 else []):
            TE.note_fallback(w, 'route: ' + text)
        w['walks']['legs'] += max(0, j.walks - mark[1])
        w['walks']['steps'] += max(0, j.steps - mark[2])

    async def go_town(self, clock, why):
        """O803: to the temple as a person: the Town Portal (cast, then the step into it), the camp portal, the helper's `town` last (counted).
        -> True when the bot stands in the temple"""
        io = JourneyIO(self, clock)
        j = self.route()
        mark = self.route_mark(j)
        j.zone = None   # a new leg: an arrival in the temple is not a flee
        try:
            for _ in range(3):
                s = await j.look(io)
                if s is False or not io.alive():
                    return False
                if s is None:
                    continue
                if s.get('zone') == 'temple':
                    self.hunt_since = None
                    return True
                self.live_set(goal='Back to town', why=why, plan=['Cast the Town Portal and step into it', 'Else the camp portal of the hunt',
                                                                   "The helper's town teleport only when neither works (counted)"])
                await j.leave(io, s, why)
            return False
        finally:
            self.route_synced(j, mark)

    async def go_hunt(self, clock, why, budget=TE.COMMUTE_BUDGET):
        """O803: to a hunt on foot: its own hunt spot when it is near (`hunt where`), else the journey's route by the hall to a hunt of its level
        (the hunt spot is then where it arrived: `hunt here`); the helper's `hunt` after `budget` seconds, counted with the reason"""
        io = JourneyIO(self, clock)
        r = await self.helper_says('hunt where', 'hunt', 6.0)
        spot = TE.pos_of(r.get('spot')) if isinstance(r, dict) else None
        if spot and isinstance(r.get('dist'), int) and r['dist'] <= TE.SPOT_NEAR:
            self.live_set(goal='Walk to a hunt', why='%s: its hunt spot is %d tiles away' % (why, r['dist']),
                          plan=['Walk to its hunt spot by the engine path', 'Fight what comes'])
            if await self.walk_to('pos %d %d %d' % spot, clock) == 'foot':
                await self.helper_says('hunt here', 'hunt')
                self.want_back = False
                return True
        j = self.route()
        mark = self.route_mark(j)
        j.zone, j.hunt, j.target, j.todo, j.expect = None, None, None, [], None
        j.last_trip, j.sell_due = io.now(), False   # no town trip of the journey inside this walk
        t0 = io.now()
        arrived = False
        try:
            while io.alive() and io.now() - t0 < budget:
                s = await j.look(io)
                if s is False:
                    break
                if s is None:
                    continue
                if j.hunt is not None and s.get('zone') == 'other':
                    arrived = True
                    break
                v = BL.journey_view(j, self.level)
                self.live_set(goal=v['goal'], why=('%s; %s' % (why, v['why'])) if v['why'] else why, spot=v['spot'], plan=v['plan'])
                await j.act(io, s)
        finally:
            self.route_synced(j, mark)
        if not io.alive():
            return False
        self.want_back = False
        if arrived:
            self.route_hunt = j.hunt.get('id')
            self.route_hunt_name = j.hunt.get('n')
            r = await self.helper_says('hunt here', 'hunt')
            return bool(r and not r.get('err'))
        self.fallback('hunt: the walk by the hall did not arrive in %d s (%s)' % (budget, why))
        r = await self.helper_says('hunt', 'hunt')
        return bool(r and not r.get('err'))

    async def reach_hall(self, clock, why):
        """O803: into the teleport room on foot (the temple's teleport; the Town Portal first when the bot is out in the field)"""
        io = JourneyIO(self, clock)
        j = self.route()
        mark = self.route_mark(j)
        j.zone, j.hunt, j.target, j.todo = None, None, None, []
        try:
            for _ in range(6):
                s = await j.look(io)
                if s is False or not io.alive():
                    return False
                if s is None:
                    continue
                zone = s.get('zone')
                if zone == 'hall':
                    return True
                if zone == 'temple':
                    await j.take_gate(io, s)
                else:
                    await j.leave(io, s, why)
            return False
        finally:
            self.route_synced(j, mark)

    async def reach_npc(self, clock, name, why):
        """O803: next to a shop NPC of the hall on foot; the Go to NPC button of its window, the helper's `enter npc` last (counted).
        -> True when the bot stands at the NPC"""
        if not await self.reach_hall(clock, why):
            return False
        self.live_set(spot=name, plan=['Walk to %s' % name, 'hi, trade, bye'])
        how = await self.walk_to('npc ' + name, clock)
        if how == 'foot':
            return True
        if how == 'gone':
            return False
        key = dict(TJ.TRIP_NPCS).get(name)
        io = JourneyIO(self, clock)
        if key:
            await io.request('npcTravel', 'travel', {'k': key}, [], 0)
            await io.sleep(TJ.SETTLE)
            a = await self.helper_says('path npc ' + name, 'path', 6.0)
            if isinstance(a, dict) and (a.get('here') or (isinstance(a.get('dist'), int) and a['dist'] <= 2)):
                return True
        r = await self.helper_says('enter npc ' + name, 'enter', 8.0)
        if isinstance(r, dict) and not r.get('err'):
            self.fallback('%s: enter npc %s: %s' % (why, name, how))
            return True
        return False

    async def walk_depot(self, clock, io=None):
        """O803: the Town Portal, then the depot locker beside the temple on foot, opened. -> True when it was opened. O807: `io` a HomeIO, whose
        locker is the depot visit of tester_home.py"""
        if not await self.go_town(clock, 'the depot'):
            return False
        io = io or JourneyIO(self, clock)
        j = self.route()
        s = await j.look(io)
        if not isinstance(s, dict) or s.get('zone') != 'temple':
            return False
        before = self.results.d.get('keep', {}).get('journey_depot', 0)
        mark = self.route_mark(j)
        self.live_set(goal='Depot', why='the depot locker beside the temple, on foot', plan=['Walk to the locker', 'Open it, close it'])
        try:
            await j.depot(io, s)
        finally:
            self.route_synced(j, mark)
        return self.results.d.get('keep', {}).get('journey_depot', 0) > before

    async def hunt_move_walk(self, clock):
        """O803: no experience at the spot for a window: the bot walks on about 18 tiles in a direction of its own and hunts there (`hunt
        here`); the helper's `hunt move` only when it got nowhere (counted)"""
        rng = self.rng()
        here = self.last_pos
        if here:
            angle = rng.random() * 6.283
            goal = (here[0] + int(round(18 * math.cos(angle))), here[1] + int(round(18 * math.sin(angle))), here[2])
            self.live_set(goal='Hunt', why='no experience at its spot for %d s: walks on to another' % TC.HUNT_WINDOW,
                          plan=['Walk about 18 tiles on', 'Hunt there'])
            await self.walk_to('toward %d %d %d' % goal, clock)
            now_at = self.last_pos
            if now_at and now_at[2] == here[2] and max(abs(now_at[0] - here[0]), abs(now_at[1] - here[1])) >= 6:
                await self.helper_says('hunt here', 'hunt')
                return True
        self.fallback('hunt move: the walk to another spot got nowhere')
        await self.helper_says('hunt move', 'hunt')
        return False

    async def look_around(self, turns=2):
        """a person turns to look round (the turn packets)"""
        rng = self.rng()
        for d in rng.sample('nesw', max(1, min(4, turns))):
            if not self.alive or self.died:
                return
            self.conn.send(bytes([TE.TURN_BYTES[d]]))
            await self.conn.w.drain()
            await asyncio.sleep(0.3 + 0.5 * rng.random())

    def explorer_of(self):
        if self.explorer is None:
            self.explorer = TE.Explorer(self.name, self.index, max(1, int(self.results.d.get('bots') or 1)))
        return self.explorer

    async def stroll(self, clock, seconds, why):
        """O803: what a person does while it waits (a rest, the checks' rest): slow steps round where it stands, a look round, now and then an
        NPC in sight greeted; no stand of more than a few seconds"""
        rng = self.rng()
        end = time.monotonic() + max(0.0, seconds)
        greeted = False
        while time.monotonic() < end and self.alive and not self.died and not clock['stop']:
            if not greeted and rng.random() < 0.3:
                greeted = True
                a = await self.helper_says('explore 12', 'explore', 6.0)
                npcs = [n for n in (a.get('npcs') or []) if isinstance(n, dict) and n.get('n') and TE.pos_of(n)] if isinstance(a, dict) else []
                if npcs:
                    n = rng.choice(npcs)
                    if await self.walk_to('npc ' + n['n'], clock) == 'foot':
                        t = {'kind': 'npc', 'k': 'npc', 'n': n['n'], 'x': n['x'], 'y': n['y'], 'z': n['z']}
                        await TE.greet(ExploreIO(self, clock), self.explorer_of(), self.world(), t)
                    continue
            r = await self.helper_says('path near', 'path', 4.0)
            steps = TX.raid_path_steps(r.get('path')) if isinstance(r, dict) and not r.get('err') else None
            if steps:
                await self.walk_path(steps, pause=0.55 + 0.3 * rng.random())   # slow steps: a rest
            await self.look_around(rng.randint(1, 2))
            await asyncio.sleep(TE.human_pause(rng))
        return True

    async def do_rest(self, clock):
        """O803: the rest after a flee or a death (the O800 health rule): a slow walk in the protection zone, not a stand"""
        return await self.stroll(clock, 6 + 6 * self.rng().random(), 'rests in the temple')

    async def do_back(self, clock):
        """O803: the walk back to a hunt (its spot when near, else by the hall); O812: off the mount at the hunt"""
        ok = await self.go_hunt(clock, 'back to a hunt')
        await self.ride_for(clock, 'hunt', 0)
        return ok

    async def do_explore(self, clock):
        """O803: walk to a place no bot reached yet (tester_explore.explore_once) and note what is wrong on the way. True when it got there or
        there was nothing new near; not judged when the way did not take it there (the place is in the report's coverage)"""
        outcome, t = await TE.explore_once(ExploreIO(self, clock), self.explorer_of(), self.world())
        self.results.log(self, 'do', 'explore: %s%s' % (outcome, ' (%s)' % TE.label(t) if t else ''))
        if outcome == 'no answer':
            return self.failed('explore', {'err': 'no answer to !tester explore (the helper file is older than v48)'})
        if outcome in ('reached', 'missed'):
            self.hunt_since = None   # it walked off its spot: the walk back is the `back` need
        if outcome == 'nothing new':
            await self.stroll(clock, 4.0, 'nothing new near: a walk round')
        return None if outcome == 'missed' else True

    # ---------------------------------------------------------------- O809: dungeons, raids and the solo runs of a walking bot
    grun = None   # the run this bot is in now, shared by the bots of the run: experience, loot and reward lines, the attackers by bot

    def group_hub(self):
        hub = group_hub(self.results)
        if not getattr(hub, 'cfg_read', False):   # the installed server's own numbers when the run has its folder, else the repository's
            hub.cfg_read = True
            folder = os.path.join(str(getattr(self.args, 'server_dir', '') or ''), 'data', 'scripts', 'chaos')
            if getattr(self.args, 'server_dir', None) and os.path.isfile(os.path.join(folder, 'chaos_constants.lua')):
                hub.cfg = GC.read_config(folder)
        return hub

    def group_busy(self):
        """a bot a check, the keystones, the video, a party check or the raid's own rules hold: no group run takes it"""
        a = self.args
        return bool(self.name in PARTY_BUSY or self.stay or self.in_raid or self.video() or self.checks_stay()
                    or (getattr(a, 'keystones', False) and not self.keytest_done))

    def group_free_bots(self, min_level=0, max_level=None):
        """[{'name', 'level', 'cls', 'voc'}] of the walking testers in game a run may take: not held, not busy, not running one themselves"""
        hub = self.group_hub()
        out = []
        for b in self.hub().bots().values():
            if b is self or not getattr(b, 'cid', 0) or b.name in hub.held or getattr(b, 'grun', None) is not None:
                continue
            walking = getattr(b, 'walking', None)
            if walking is None or not walking() or b.group_busy() or getattr(b, 'last', None) == 'grouprun':
                continue
            lvl = int(getattr(b, 'level', 0) or 0)
            if lvl < int(min_level or 0) or (max_level is not None and lvl > max_level):
                continue
            out.append({'name': b.name, 'level': lvl, 'cls': b.cls, 'voc': getattr(b, 'vocation', None)})
        return out

    def group_state(self, now):
        """the facts tester_groupcontent.needs weighs"""
        hub = self.group_hub()
        row = hub.counts(self.name)
        if row['last'] is None:   # a person does not run a dungeon the minute he logs in: the first run of each bot falls somewhere in a gap
            row['last'] = now - random.Random(7919 * (self.index + 1)).random() * GC.GAP   # its own draw: the needs' rng stays as it was
        g = self.group()
        lo, hi = SOC.level_window(self.level, self.hub().rule)
        return {'health': self.health, 'resting': bool(self.back_at), 'held': self.name in hub.held,
                'member': g is not None and g.leader != self.name, 'since_run': now - row['last'],
                'done_day': row['day'], 'done_week': row['week'], 'level': self.level,
                'free_near': len(self.group_free_bots(lo, hi)), 'party': g.size() if g is not None and g.leader == self.name else 0,
                'busy': self.group_busy()}

    def group_text(self, kind, detail, text):
        """a server line of a bot in a run: its experience, loot, reward lines and the attackers before a death"""
        g = self.grun
        now = time.monotonic()
        if kind == 'xp' and isinstance(detail, int):
            g['xp'] += detail
        elif kind == 'loot':
            g['loot'] += 1
        line = str(text or '').strip()
        if GC.REWARD_RE.match(line):
            g['rewards'].setdefault(self.name, []).append((now - g['t0'], line[:120]))
        who = GC.attacker_of(line)
        if who:
            seen = g['attackers'].setdefault(self.name, [])
            seen.append(who)
            del seen[:-10]

    async def do_groupwait(self, clock):
        """a member of another bot's run: it waits where it is (the guard fights and heals) while its leader walks it, queues it and fights with
        it; free again when the run lets it go or its leader left the game"""
        hub = self.group_hub()
        while self.name in hub.held and self.alive and not self.died and not clock['stop'] and time.monotonic() < clock['until']:
            leader = hub.held.get(self.name)
            if leader not in self.hub().bots():
                hub.release([self.name])
                break
            await asyncio.sleep(1.0)
        return None

    async def group_watch(self, content, squad, run):
        """while the run goes: the hold of its bots kept (PARTY_BUSY frees a name after PARTY_HOLD_S), the leader's newest answer of the content
        read for the staff map (the room, the wave, the boss), the boss's health watched, the queue wait measured"""
        hub = self.group_hub()
        names = [r['name'] for r in squad]
        watch = GC.BossWatch()
        last_hold = 0.0
        try:
            while True:
                now = time.monotonic()
                if now - last_hold >= 30.0:
                    last_hold = now
                    PARTY_BUSY.update(names)
                a = self.helper.get(content)
                if isinstance(a, dict) and not a.get('err'):
                    if a.get('queued') and run['queued_at'] is None:
                        run['queued_at'] = now
                    if a.get('inside'):
                        if run['inside_at'] is None:
                            run['inside_at'] = now
                            r0 = a.get('run') if isinstance(a.get('run'), dict) else {}
                            run['first_killed'] = r0.get('killed')
                        r = a.get('run') if isinstance(a.get('run'), dict) else {}
                        alive = [n for n in names if n in self.hub().bots()]
                        f = watch.feed(now, r.get('bossHp'), fighting=self.fighting() or bool(r.get('unlocked')), wiped=not alive)
                        if f:
                            hub.finding(f[0], '%s: %s' % (GC.LABELS[content], f[1]), self.name)
                    stage = GC.stage_text(content, a)
                    if stage != run.get('stage'):
                        run['stage'] = stage
                        v = BL.group_run_view(GC.LABELS[content], run.get('title'), run.get('difficulty'), stage,
                                              GC.roles_text(squad) + ' (%s)' % ', '.join(names[1:]) if len(names) > 1 else None,
                                              None, run.get('why'))
                        self.live_set(goal=v['goal'], why=v['why'], spot='', plan=v['plan'])
                        for n in names[1:]:
                            b = self.hub().bots().get(n)
                            if b is not None:
                                m = BL.group_run_view(GC.LABELS[content], run.get('title'), run.get('difficulty'), stage, None, self.name)
                                b.live_set(goal=m['goal'], why=m['why'], spot='', plan=m['plan'])
                await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            pass

    async def group_gold(self, names):
        """{name: {'gold': bank + money, 'level'}} by `!tester gold` (no change: the plain look)"""
        out = {}
        for n in names:
            b = self.hub().bots().get(n)
            a = await b.helper_says('gold', 'gold', TX.HELPER_WAIT) if b is not None else None
            if isinstance(a, dict) and not a.get('err') and a.get('bank') is not None:
                out[n] = {'gold': int(a.get('bank') or 0) + int(a.get('money') or 0), 'level': a.get('level') or getattr(b, 'level', None)}
        return out

    async def do_grouprun(self, clock):
        """O809: one dungeon, raid or solo run as a player picks it (tester_groupcontent): the content of its level and caps, the group of its
        party or free testers with a tank and a healer, the checks' own loop to play it, then the result, the rewards and the findings. True
        when the run was played to its end (cleared, wiped or left by the rules), None when nothing was run (not judged)"""
        hub = self.group_hub()
        stats = hub.stats
        now = time.monotonic()
        rng = self.rng()
        row = hub.counts(self.name)
        left = GC.caps_left(row['day'], row['week'], self.persona)
        a_dg = await self.helper_says('dungeon state', 'dungeon', TX.ANSWER)
        if isinstance(a_dg, dict) and not a_dg.get('err'):
            hub.closed_on = bool(a_dg.get('on'))
            if a_dg.get('level'):
                self.level = int(a_dg['level'])
        raid_cfg = dict(hub.cfg.get('raid') or {})
        a_raid = None
        if hub.closed_on and self.level >= int(raid_cfg.get('minLevel') or 0):
            a_raid = await self.helper_says('raid state', 'raid', TX.ANSWER)
            if isinstance(a_raid, dict) and not a_raid.get('err'):
                raid_cfg['minLevel'] = int(a_raid.get('minLevel') or raid_cfg.get('minLevel') or 0)
                raid_cfg['minPlayers'] = int(a_raid.get('minPlayers') or raid_cfg.get('minPlayers') or 1)
        ladder = hub.ladder(self.name)
        dg_ok = isinstance(a_dg, dict) and not a_dg.get('err') and not a_dg.get('inside') and not a_dg.get('queued')
        dg, diff, dg_why = GC.pick_dungeon((a_dg or {}).get('list') if dg_ok else None, self.level, ladder,
                                           set(hub.dungeons) | set(TX.DUNGEON_BUSY), rng)
        free_raid = self.group_free_bots(int(raid_cfg.get('minLevel') or 0))
        state = {'closed_on': hub.closed_on, 'level': self.level, 'left': left, 'dungeon_fit': dg is not None, 'raid': raid_cfg,
                 'free_raid': len(free_raid), 'raid_busy': TX.RAID_TURN['by'] is not None or hub.raid_by is not None
                 or TX.raid_refusal(a_raid, self.level) is not None,
                 'solo_ok': hub.solo_ok(self.name, now)}
        content, why = GC.pick_content(state, self.persona, rng)
        if hub.closed_on is False:
            stats['closed_off'] += 1
        if content is None:
            GC.skip(stats, why)
            hub.tried(self.name)
            self.results.log(self, 'do', 'group run: nothing to run (%s)' % why)
            return None
        stats['picks'][content] = stats['picks'].get(content, 0) + 1
        # the group: its own party first, then free testers of the level, a tank and a healer when it has three places or more
        g = self.group()
        party = [n for n in g.names() if n != self.name] if g is not None and g.leader == self.name else []
        if content == 'dungeon':
            size, need = min(GC.group_aim(rng, len(party) + 1 if party else 0), max(1, int(dg.get('size') or 1))), int(dg.get('level') or 0)
            lo, hi = need, max(need, SOC.level_window(self.level, self.hub().rule)[1])
        elif content == 'raid':
            size, need = min(GC.RAID_BOTS, TX.RAID_PARTY), int(raid_cfg.get('minLevel') or 0)
            lo, hi = need, None
        else:
            size, need, lo, hi = 1, None, 0, None
        cands = self.group_free_bots(lo, hi) if size > 1 else []
        squad = GC.form_group({'name': self.name, 'level': self.level, 'cls': self.cls, 'voc': self.vocation}, cands, size, lo, hub.cfg, party)
        members = [r['name'] for r in squad[1:]]
        hub.hold(self.name, members)
        title = dg.get('title') if content == 'dungeon' else GC.LABELS[content]
        run = {'queued_at': None, 'inside_at': None, 'first_killed': None, 'stage': None, 'title': title,
               'difficulty': diff if content == 'dungeon' else None, 'why': why}
        v = BL.group_run_view(GC.LABELS[content], title, run['difficulty'], 'gathering the group', GC.roles_text(squad), None, why)
        self.live_set(goal=v['goal'], why=v['why'], spot='', plan=v['plan'])
        self.results.log(self, 'do', 'group run: %s%s with %s (%s)' % (title, ' at difficulty %d' % diff if content == 'dungeon' else '',
                                                                       ', '.join(members) or 'nobody', why))
        io = GroupIO(self, clock)
        res, watcher, t0 = None, None, time.monotonic()
        bots_of, before, deaths0 = {}, {}, {}
        try:
            # the members finish what they do and come (GATHER_WAIT); one that does not is left out
            end = time.monotonic() + GC.GATHER_WAIT
            while members and time.monotonic() < end and io.alive():
                bots = self.hub().bots()
                if all(getattr(bots.get(n), 'last', None) == 'groupwait' for n in members):
                    break
                await asyncio.sleep(1.0)
            bots = self.hub().bots()
            late = [n for n in members if getattr(bots.get(n), 'last', None) != 'groupwait']
            if late:
                hub.release(late)
                squad = [r for r in squad if r['name'] not in late]
                members = [r['name'] for r in squad[1:]]
            for r in squad:
                stats['roles'][r['role']] = stats['roles'].get(r['role'], 0) + 1
            if content == 'raid' and len(squad) < int(raid_cfg.get('minPlayers') or 1):
                GC.skip(stats, 'raid: %d bot(s) came, the raid needs %d' % (len(squad), int(raid_cfg.get('minPlayers') or 1)))
                return None
            bots_of = {n: self.hub().bots().get(n) for n in [self.name] + members}
            before = await self.group_gold(list(bots_of))
            deaths0 = {n: len(b.deaths_at) for n, b in bots_of.items() if b is not None}
            shared = {'t0': time.monotonic(), 'xp': 0, 'loot': 0, 'rewards': {}, 'attackers': {}}
            for b in bots_of.values():
                if b is not None:
                    b.grun = shared
            watcher = asyncio.ensure_future(self.group_watch(content, squad, run))
            t0 = time.monotonic()
            if content == 'dungeon':
                hub.dungeons.add(dg['id'])
                TX.DUNGEON_BUSY[dg['id']] = self.name
                for p in members:
                    TX.DUNGEON_MEMBERS[p] = self.name
                partners = list(members)
                try:
                    res = await TX.dungeon_play(io, self.name, self.cls, a_dg, dg, partners, key='closed_dungeon', difficulty=diff)
                finally:
                    TX.DUNGEON_BUSY.pop(dg['id'], None)
                    hub.dungeons.discard(dg['id'])
                    for p in list(partners):
                        TX.DUNGEON_MEMBERS.pop(p, None)
                        await io.party('leave', p)
                    io.raid_mode([self.name] + partners, False)
            elif content == 'raid':
                saved = dict(TX.RAID_TURN)   # the checks' one raid of a run is theirs: a walking run's raids do not use it up
                TX.RAID_TURN['by'], TX.RAID_TURN['done'] = self.name, None
                hub.raid_by = self.name
                partners = list(members)
                for p in partners:
                    TX.RAID_MEMBERS[p] = self.name
                try:
                    res = await TX.raid_play(io, self.name, self.cls, a_raid, partners)
                finally:
                    TX.RAID_TURN.update(saved)
                    hub.raid_by = None
                    await TX.raid_release(io, partners)
                    io.raid_mode([self.name] + partners, False)
            else:
                walk = {'rift': TX.check_rift_walk, 'tower': TX.check_tower_walk, 'descent': TX.check_descent_walk,
                        'pocket': TX.check_pocket_walk}[content]
                res = await walk(io, self.name, self.cls, self.level)
        finally:
            if watcher is not None:
                watcher.cancel()
            secs = time.monotonic() - (run['inside_at'] or t0)
            trace = getattr(io, 'run_trace', None)
            try:
                if bots_of:
                    await self.group_after(io, content, squad, dg, diff, res, trace, secs, run, bots_of, before, deaths0, need)
            finally:
                for b in bots_of.values():
                    if b is not None:
                        b.grun = None
                hub.release(members)
                for n in [self.name] + members:
                    PARTY_BUSY.discard(n)
                hub.done(self.name, content)
                for n in members:
                    hub.done(n, content)
                    b = self.hub().bots().get(n)
                    if b is not None:
                        b.want_back, b.hunt_since = True, None
                self.want_back, self.hunt_since = True, None   # the walk back to a hunt is the `back` need
        return res is not None and getattr(res, 'status', None) != TX.SKIP or None

    async def group_after(self, io, content, squad, dg, diff, res, trace, secs, run, bots_of, before, deaths0, need):
        """the result of one run: its outcome, deaths by cause, rewards before / after, the findings, the ladder, the report row"""
        hub = self.group_hub()
        stats = hub.stats
        g = self.grun or {'xp': 0, 'loot': 0, 'rewards': {}, 'attackers': {}}
        status = getattr(res, 'status', 'skip') if res is not None else 'skip'
        detail = str(getattr(res, 'detail', '') or '')
        trace = trace or {}
        causes = []
        for n, b in bots_of.items():
            if b is None:
                continue
            for _ in range(max(0, len(b.deaths_at) - deaths0.get(n, 0))):
                causes.append(GC.wipe_cause(g['attackers'].get(n), trace.get('boss')))
        inside = int(trace.get('members') or len(squad)) if trace else 0
        result = GC.outcome(content, status, trace if trace else None, len(causes), inside)
        if result == 'refused':
            if status == TX.SKIP and detail:
                GC.skip(stats, '%s: %s' % (content, detail[:70]))
                if 'refused' in detail or 'need' in detail:
                    hub.refused.setdefault(self.name, {})[content] = time.monotonic()
            f = GC.refusal_finding(detail + ' ' + TX.recent_text(io, 3), self.level, need, True, hub.closed_on)
            if f:
                hub.finding(f[0], f[1], self.name)
        band = GC.model_band(content, hub.cfg, diff or 1, rooms=trace.get('depth')) if trace else None
        after = await self.group_gold(list(bots_of))
        gold = sum(max(0, after[n]['gold'] - before[n]['gold']) for n in after if n in before)
        levels = sum(max(0, int(after[n].get('level') or 0) - int(before[n].get('level') or 0)) for n in after if n in before)
        wait = run['inside_at'] - run['queued_at'] if run['queued_at'] and run['inside_at'] else None
        GC.record_run(stats, content, diff if content == 'dungeon' else None, result, secs if trace else 0, band, causes,
                      {'gold': gold, 'xp': g['xp'], 'loot': g['loot'], 'levels': levels}, wait, run.get('title'))
        found = []
        if status == TX.FAIL:   # the checks' own verdict on the run (a bug line of theirs)
            found.append(('a fault of the run (the checks\' rules)', '%s: %s' % (content, detail[:100])))
        found += GC.member_findings(content, squad, trace)
        found += GC.stuck_findings(content, trace, progress_needed=(hub.cfg.get('dungeon') or {}).get('progressNeeded') or 85)
        found += GC.fault_findings(content, trace)
        found += GC.level_findings(content, [{'name': n, 'level': (after.get(n) or before.get(n) or {}).get('level')} for n in bots_of], need)
        lead_lines = g['rewards'].get(self.name) or []
        found += GC.reward_findings(content, result, before.get(self.name), after.get(self.name), g['xp'], g['loot'], lead_lines)
        for n in bots_of:
            found += GC.chest_findings(content, result, [t for _, t in g['rewards'].get(n) or []])
        f = GC.time_finding(content, secs, band, result)
        if f:
            found.append(f)
        if content == 'raid' and trace:
            f = GC.raid_week_finding(hub.raid_killed.get(self.name), run.get('first_killed'))
            if f:
                found.append(f)
            hub.raid_killed[self.name] = int(trace.get('killed') or 0)
        if content == 'dungeon' and result in ('wiped', 'abandoned') and io.alive():
            # the cooldown of a failed run: one queue try right after it, as a person presses the button again (a join is left at once)
            data = {'id': dg['id'], 'difficulty': diff}
            reply = await io.request('dungeons', 'queue', data, ['queue'], TX.ANSWER)
            joined = isinstance(reply, dict) and (reply.get('data') or {}).get('joined') is True
            if joined:
                await io.request('dungeons', 'queue', data, ['queue'], TX.ANSWER)
            text = TX.queue_refusal(reply) or TX.recent_text(io, 3)
            f = GC.cooldown_finding(result, joined, text, hub.cfg, beta=bool(hub.cfg.get('beta')))
            if f:
                found.append(f)
        for kind, text in found:
            hub.finding(kind, text, self.name)
        if content == 'dungeon' and result in ('cleared', 'wiped', 'abandoned'):
            ladder = hub.ladder(self.name)
            ladder.after(dg['id'], result)
            for n in bots_of:
                if n != self.name:
                    hub.ladder(n).after(dg['id'], result)
        self.results.log(self, 'do', 'group run: %s %s in %d s, %d death(s)%s' % (
            run.get('title'), result, int(secs), len(causes), ', ' + GC.left_why(trace) if result == 'abandoned' else ''))

    async def do_loot(self, clock):
        lf = self.args.ops.get('lootfilter')
        if self.kills and lf:
            k = self.kills.pop()
            for n, item in enumerate(k.get('items') or [], 1):
                msg = {'action': 'take', 'data': {'k': k.get('k'), 'n': item.get('n', n), 'id': item.get('id'), 'one': False}}
                self.conn.send(b'\x32' + bytes([lf]) + LT.string(json.dumps(msg, separators=(',', ':'))))
        # open the own backpack (use the item in the backpack slot)
        bp = self.args.backpack_client_id
        if bp:
            self.conn.send(b'\x82' + struct.pack('<HHB', 0xFFFF, 3, 0) + struct.pack('<HBB', bp, 0, 0))
        return True

    async def do_relog(self, clock):
        # O800: a person logs out in a safe place: the engine refuses a logout in a fight and keeps the character in the game after the
        # connection closes, so the old relog at the hunt came back into the same pack (11 deaths within 5 s of a login). The temple is
        # a protection zone, where a logout goes through at once; the next login is there and the bot goes back to its hunt
        if not self.stay and not self.video():
            if self.walking():
                r = {} if await self.go_town(clock, 'a logout in a safe place') else None   # O803: the Town Portal, the helper's `town` as the fallback
            else:
                r = await self.helper_says('town', 'town')
            if r is not None and not r.get('err'):
                self.logout_town = True
                await asyncio.sleep(TC.RELOG_TOWN_WAIT)
        self.conn.send(b'\x14')  # logout; act() ends, session() closes, run() logs in again
        await self.conn.w.drain()
        self.alive = False
        self.results.d['relogs'] += 1
        return True

    # ---------------------------------------------------------------- O806: quests and NPC talk (tester_quests.py)
    qlog = None          # tester_quests.QuestLog of the bot
    npc_listen = None    # the NPC the bot talks to now: its lines and windows are collected (quest_read)
    npc_lines = None
    npc_windows = None
    quest_live = None    # the quest step and the NPC in talk, for the staff map
    wallet = None        # the last `npcs wallet` answer

    def quests_world(self):
        w = self.results.d.get('quests')
        if w is None:
            w = self.results.d['quests'] = TQ.new_world()
        return w

    def qlog_of(self):
        if self.qlog is None:
            self.qlog = TQ.QuestLog(self.name, self.index)
        return self.qlog

    def quest_share(self):
        return TQ.share(self.quests_world(), self.index, max(1, int(self.results.d.get('bots') or 1)))

    def quest_state(self, now):
        """the facts tester_quests.needs weighs"""
        q = self.qlog_of()
        w = self.quests_world()
        g = self.group()
        return {'resting': bool(self.back_at), 'busy': self.name in PARTY_BUSY or bool(self.stay),
                'open': q.open_count(self.level, now), 'due': len([k for k in q.due() if q.available(k, self.level, now)]),
                'member': g is not None and g.leader != self.name,
                'since_quest': None if q.last is None else now - q.last, 'since_npc': None if q.last_npc is None else now - q.last_npc,
                'npcs_left': TQ.npcs_left(w, self.quest_share()) if w.get('npcs_all') else None}

    def quest_finding(self, kind, detail, pos=None):
        TE.add_finding(self.quests_world(), kind, pos or self.last_pos, detail, self.name)
        self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    def quest_read(self, plain):
        """the lines of the NPC in talk (0xAA by its name: its private answer or its say), any modal window, its trade window"""
        name = self.npc_listen
        if self.npc_lines is None or self.npc_windows is None:
            return
        try:
            if b'\xaa' in plain:
                for row in SOC.parse_talk(plain):
                    if row['name'] == name and row.get('text'):
                        self.npc_lines.append(row['text'])
            if b'\xfa' in plain:
                self.npc_windows.extend(TQ.parse_modals(plain))
            if b'\x7a' in plain and b'\x7a' + struct.pack('<H', len(name)) + name.encode('latin-1', 'replace') in plain:
                self.npc_windows.append({'trade': True})
        except (IndexError, struct.error, ValueError) as e:
            self.results.count('failures', 'npc talk: unreadable message (%s)' % type(e).__name__, self)
        del self.npc_lines[:-40]

    async def npcs_known(self):
        """the map's NPCs (the helper's `npcs list`, page by page) once for the run; a quest of the level whose NPC is not among them is a
        finding"""
        w = self.quests_world()
        now = time.monotonic()
        if w['npcs_all'] or now - float(w.get('asked_at') or -1e9) < 300.0:
            return
        w['asked_at'] = now
        rows, page, pages = [], 1, 1
        while page <= pages and page <= 12:
            a = await self.helper_says('npcs list %d' % page, 'npcs', 8.0)
            if not isinstance(a, dict) or a.get('err'):
                break
            rows += a.get('npcs') or []
            pages = int(a.get('pages') or 1)
            page += 1
        TQ.set_npcs(w, rows)
        seen = w.setdefault('missing', [])
        for key, npc in TQ.missing_npcs(self.level, list(w['npcs_all'])):
            if npc not in seen:
                seen.append(npc)
                self.quest_finding('a quest the level guide offers has no NPC on the map', '%s (%s)' % (npc, TQ.QUESTS[key][0]))

    async def wallet_look(self):
        a = await self.helper_says('npcs wallet', 'npcs', 6.0)
        if isinstance(a, dict) and a.get('wallet'):
            self.wallet = a
            return a
        return None

    async def npc_say(self, word, kind, wait=None):
        """one word to the NPC; -> (its lines, its windows) until it is quiet QUIET seconds after the first, or `wait` seconds"""
        n0, w0 = len(self.npc_lines), len(self.npc_windows)
        self.say(word, kind)
        await self.conn.w.drain()
        end = time.monotonic() + (TQ.ANSWER_WAIT if wait is None else wait)
        seen, quiet = (0, 0), None
        while time.monotonic() < end and self.alive and not self.died:
            await asyncio.sleep(0.2)
            now_n = (len(self.npc_lines) - n0, len(self.npc_windows) - w0)
            if now_n != seen:
                seen, quiet = now_n, time.monotonic() + TQ.QUIET
            elif quiet is not None and time.monotonic() >= quiet:
                break
        return list(self.npc_lines[n0:]), list(self.npc_windows[w0:])

    async def npc_windows_handle(self, talk, wins, purpose):
        """a window the NPC opened: read, judged (tester_quests.modal_finding), closed as a person closes it; one that comes back after it
        was closed MODAL_BACK times is a window that never closes"""
        w = self.quests_world()
        for win in wins:
            if win.get('trade'):
                self.conn.send(b'\x7c')   # the trade window: closed (the shops are the trader's errand)
                continue
            w['modals'] += 1
            f = TQ.modal_finding(win)
            if f:
                talk.findings.append(f)
            back = 0
            for _ in range(TQ.MODAL_BACK + 1):
                button, choice = TQ.modal_reply(win, self.qlog_of().rng, 'chat')
                n0 = len(self.npc_windows)
                self.conn.send(TC.modal_answer_packet(win['id'], button, choice))
                await self.conn.w.drain()
                await asyncio.sleep(1.5)
                if not any(x.get('id') == win['id'] for x in self.npc_windows[n0:]):
                    break
                back += 1
            if back >= TQ.MODAL_BACK:
                talk.findings.append(('a modal window that never closes', '%s (id %s), closed %d times' % (str(win.get('title'))[:40], win['id'], back)))

    async def npc_talk(self, clock, name, want=(), purpose='chat', pos=None):
        """O806: a talk with the NPC `name` the bot stands next to: hi (now and then oi), the keywords it offers followed, a question answered,
        a trip judged, bye (tester_quests.Talk). One bot at a time at one NPC (tester_checks.npc_talk_begin). -> the Talk"""
        io = CheckIO(self, clock)
        w = self.quests_world()
        talk = TQ.Talk(name, self.qlog_of().rng, want=want, trips=purpose == 'chat')
        await TX.npc_talk_begin(io, name)
        self.npc_listen, self.npc_lines, self.npc_windows = name, [], []
        self.live_set(spot=name, now='talking to %s' % name)
        try:
            word = talk.greet()
            w['greet'][word] = w['greet'].get(word, 0) + 1
            lines, wins = await self.npc_say(word, 1)
            if not lines and not wins and word == 'oi':   # the NPC library greets on hi: a person says it again
                w['greet']['oi_silent'] += 1
                w['greet']['hi'] += 1
                lines, wins = await self.npc_say('hi', 1)
            talk.hear(lines, None, bool(wins))
            if not talk.answered:
                ew = self.world()
                n = ew['npc_silent'][name] = ew['npc_silent'].get(name, 0) + 1
                if n == TE.NPC_SILENT_MIN:   # O803's rule: silent to two greetings (any bots)
                    TE.add_finding(ew, 'an NPC did not answer hi', pos or self.last_pos, name, self.name)
                return talk
            await self.npc_windows_handle(talk, wins, purpose)
            for _ in range(TQ.TURNS_MAX + 2):
                if not self.alive or self.died or clock['stop']:
                    break
                trip_q = talk.pending_q if talk.pending_q and TQ.TRIP_RE.search(talk.pending_q) else None
                if trip_q:
                    w['trips']['asked'] += 1
                    await self.wallet_look()
                word, why = talk.next_word(TQ.gold_of(self.wallet))
                if word is None:
                    break
                before = self.wallet if trip_q and word == 'yes' else None
                lines, wins = await self.npc_say(word, NPC_CHANNEL)
                talk.hear(lines, word, bool(wins))
                await self.npc_windows_handle(talk, wins, purpose)
                if before is not None:
                    w['trips']['taken'] += 1
                    await asyncio.sleep(TQ.SETTLE)
                    after = await self.wallet_look()
                    f = TQ.travel_finding(before, after, trip_q)
                    if f:
                        talk.findings.append(f)
                    a, b = TE.pos_of((before or {}).get('pos')), TE.pos_of((after or {}).get('pos'))
                    if a and b and (a[2] != b[2] or TE.cheb(a, b) > 3):
                        self.hunt_since = None
                        break   # the trip took the bot away: the talk is over
            return talk
        finally:
            if talk.answered and self.alive and not self.died:
                try:
                    self.say('bye', NPC_CHANNEL)
                    await self.conn.w.drain()
                except (ConnectionError, OSError):
                    pass
            self.npc_listen = None
            await TX.npc_talk_end(io, bye=False)
            q = self.qlog_of()
            q.mine.add(name)
            q.last_npc = time.monotonic()
            TQ.note_talk(w, talk, self.name, pos)
            for kind, detail in talk.findings:
                self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    async def walk_npc(self, clock, name, pos=None, quest=False):
        """O806: next to an NPC on foot: legs toward it when it is far on the same floor (tester_explore.walk_watch), then the engine path
        to it; a quest NPC also by the hall (reach_npc: its travel button, the helper's `enter npc` last, counted). -> 'foot', 'helper' or
        why not"""
        here, p = TE.pos_of(self.last_pos), TE.pos_of(pos)
        if p and here and here[2] == p[2] and TE.cheb(here, p) > 25:
            t = {'kind': 'mark', 'k': 'npc', 'n': name, 'x': p[0], 'y': p[1], 'z': p[2]}
            await TE.walk_watch(ExploreIO(self, clock), self.explorer_of(), self.world(), t, 4)
        how = await self.walk_to('npc ' + name, clock)
        if how not in ('foot', 'gone') and p and NAV.nav is not None:
            # O1053: the NPC's own tiles taken (a crowd, a counter): a free tile within 3 of it in line of sight, one no other bot holds
            spot = NAV.res.pick(self.name, NV.anchors(NAV.nav, p, TE.pos_of(self.last_pos)), time.monotonic())
            if spot and await self.walk_to('pos %d %d %d' % spot, clock) == 'foot':
                self.nav_stats.add('anchors')
                return 'foot'
        if how in ('foot', 'gone') or not quest:
            return how
        fb = self.world()['walks']['fallbacks']
        mark = sum(fb.values())
        if await self.reach_npc(clock, name, 'a quest at %s' % name):
            return 'helper' if sum(fb.values()) > mark else 'foot'
        return how

    async def quest_npc(self, clock, key, npc, step=''):
        """walks to the quest's NPC; a walk that did not arrive on foot is a finding. -> 'foot', 'helper' or None (put aside)"""
        self.quest_live = TQ.live_text(key, {'text': step}, npc)
        p = self.quests_world()['npcs_all'].get(npc)
        how = await self.walk_npc(clock, npc, (p['x'], p['y'], p['z']) if p else None, quest=True)
        if how not in ('foot', 'helper'):
            if how != 'gone':
                self.quest_finding('a quest NPC is unreachable on foot', '%s (%s): %s' % (npc, TQ.QUESTS[key][0], how))
            return None
        if how == 'helper':
            self.quest_finding('a quest NPC is unreachable on foot', '%s (%s): the helper put the bot there' % (npc, TQ.QUESTS[key][0]))
        return how

    async def quest_reward(self, before, what):
        after = await self.wallet_look()
        f = TQ.reward_finding(before, after, what)
        if f:
            self.quest_finding(*f)
        else:
            TQ.note_reward(self.quests_world(), *TQ.reward_seen(before, after))

    async def quest_main(self, clock, io, q):
        """the open step of the main quest as a player plays it (the step kinds of tester_checks.check_mainquest_walk): -> (outcome, kind, text, need)"""
        a = await TX.mq_look(io)
        if a is None:
            return 'aside', 'other', 'no answer to !tester mainquest', 0
        if not a.get('enabled', True):
            return 'aside', 'other', 'the main quest is switched off', 0
        if a.get('staff'):
            return 'done', '', 'a staff character walks no quest', 0
        if not a.get('active'):
            return ('done', '', 'the main quest is finished', 0) if a.get('done') else \
                ('aside', 'other', 'the main quest is not running (state %s)' % a.get('state'), 0)
        row = q.row('main')
        here, key = a.get('step'), a.get('key')
        if row['state'] == 'started' and row['step'] is not None and here != row['step']:
            row['killed'] = True   # the kill step it hunted for is over: its drops are in the bag for a bring step
            return 'step', '', 'step %s done by hunting' % row['step'], 0
        if not a.get('running'):
            return 'aside', 'level', 'step %s needs level %s' % (key, a.get('stepLevel')), int(a.get('stepLevel') or 0)
        plan = a.get('plan') or {}
        action = plan.get('action')
        text = 'step %s %s (%s)' % (here, key, action)
        self.quest_live = TQ.live_text('main', {'text': text})
        r = {'name': self.name, 'lead': True, 'walker': TX.RaidWalker(), 'inside': False}
        if action in ('talk', 'bring'):
            npc = plan.get('label') or TQ.QUESTS['main'][1]
            if await self.quest_npc(clock, 'main', npc, text) is None:
                return 'aside', 'place', '%s not reached on foot' % npc, 0
            before = await self.wallet_look()
            talk = await self.npc_talk(clock, npc, TQ.QUEST_WORDS['main'], 'quest')
            after = await TX.mq_wait_step(io, here)
            if not TX.mq_open(after, here):
                await self.quest_reward(before, 'main quest %s' % text)
                return ('finished' if after is not None and after.get('done') else 'step'), '', text, 0
            ready = action != 'bring' or bool(row.get('killed'))
            f = TQ.step_finding(action, talk.answered, False, ready)
            if f:
                self.quest_finding(f[0], 'main quest %s at %s' % (text, npc))
                return 'fail', 'other', f[0], 0
            if not ready:
                return 'aside', 'item', 'step %s: the drops of the kill step are not in the bag' % key, 0
            return 'aside', 'other', 'step %s: %s did not answer' % (key, npc), 0
        if action == 'visit':
            c = a.get('cond') or {}
            p = c.get('pos') or {}
            if not p:
                return 'aside', 'place', 'the visit step %s has no place' % key, 0
            how, got = await TX.walk_by_path(io, r, 'path pos %d %d %d' % (p['x'], p['y'], p['z']), 'path', max(1, int(c.get('radius') or 6) - 2))
            if how != 'foot':
                return 'aside', 'place', 'no way on foot to %s' % (c.get('label') or 'the place'), 0
            before = self.wallet or await self.wallet_look()
            after = await TX.mq_wait_step(io, here)
            if TX.mq_open(after, here):
                self.quest_finding('a quest step the NPC accepts and the quest state does not move', 'main quest %s: the bot stands at %s' % (
                    text, c.get('label') or 'the place'))
                return 'fail', 'other', 'the visit was not counted', 0
            await self.quest_reward(before, 'main quest %s' % text)
            return 'step', '', text, 0
        if action in ('kill', 'cast', 'hunt'):
            g = self.group()
            if g is not None and g.leader != self.name:
                return 'aside', 'other', 'a kill step: its party leader hunts where it likes', 0
            p = (a.get('where') or {}).get('pos') or {}
            if p:
                how, got = await TX.walk_by_path(io, r, 'path pos %d %d %d' % (p['x'], p['y'], p['z']), 'path', 6)
                if how != 'foot':
                    return 'aside', 'place', 'no way on foot to the place of step %s' % key, 0
            await self.helper_says('hunt here', 'hunt')   # its hunt spot is the step's place: the hunt need fights there
            if g is not None and g.members:
                self.quests_world()['together'] += 1   # the party follows its leader to the step (O804)
            row['base'] = a.get('progress') or 0
            return 'started', '', '%s: hunting at the place (%s/%s)' % (text, a.get('progress'), a.get('target')), 0
        if action in ('go', 'helper'):
            before = self.wallet or await self.wallet_look()
            await io.request('goals', 'mqGo' if action == 'go' else 'mqHelper', {'step': key} if action == 'go' else {}, ['welcome', 'mq'], TX.ANSWER)
            after = await TX.mq_wait_step(io, here, a.get('progress') or 0)
            if TX.mq_open(after, here, a.get('progress') or 0):
                self.quest_finding('a quest step the NPC accepts and the quest state does not move', 'main quest %s: the window was used' % text)
                return 'fail', 'other', 'the window step was not counted', 0
            await self.quest_reward(before, 'main quest %s' % text)
            return 'step', '', text, 0
        if action == 'daily':
            outcome, dtext = await TX.daily_claim_do(io)
            if outcome == 'fail':
                self.quest_finding('a quest step was credited and no reward came', 'the daily of main quest %s: %s' % (text, dtext))
                return 'fail', 'other', dtext[:60], 0
            return ('step', '', text, 0) if outcome == 'claimed' else ('aside', 'other', dtext[:70], 0)
        return 'aside', 'other', 'step %s: %s' % (key, plan.get('reason') or 'not played by the bots (%s)' % action), 0

    async def quest_spell(self, clock, io, q):
        """the line spell quest: its state read (`spellquest state`, nothing set), Archivist Odrenna asked about the quest; the hunt and the
        fragments come with the bot's own hunts"""
        a = await self.helper_says('spellquest state', 'spellquest', TX.QUEST_WAIT)
        if not isinstance(a, dict):
            return 'aside', 'other', 'no answer to !tester spellquest', 0
        if a.get('err'):
            return 'aside', 'other', str(a['err'])[:70], 0
        npc = TQ.QUESTS['spell'][1]
        if await self.quest_npc(clock, 'spell', npc, 'quest %s step %s' % (a.get('quest'), a.get('step'))) is None:
            return 'aside', 'place', '%s not reached on foot' % npc, 0
        before = await self.wallet_look()
        talk = await self.npc_talk(clock, npc, TQ.QUEST_WORDS['spell'], 'quest')
        b = await self.helper_says('spellquest state', 'spellquest', TX.QUEST_WAIT)
        if TQ.quest_moved(a, b):
            if int((b or {}).get('quest') or 0) > int(a.get('quest') or 0):
                await self.quest_reward(before, 'spell quest %s' % a.get('quest'))
                return 'finished' if not (b or {}).get('spell') else 'step', '', 'quest %s turned in' % a.get('quest'), 0
            return 'started', '', 'quest %s step %s: hunts for it' % ((b or {}).get('quest'), (b or {}).get('step')), 0
        if talk.yes_said and TQ.OFFER_RE.search(talk.yes_said):
            f = TQ.step_finding('spell quest', True, False)
            self.quest_finding(f[0], 'spell quest %s at %s: said yes to "%s"' % (a.get('quest'), npc, talk.yes_said[:60]))
            return 'fail', 'other', f[0], 0
        return 'aside', 'other', '%s gave no step now' % npc, 0

    async def quest_tales(self, clock, io, q):
        """a tale of Archivist Maelis, read in her window (tester_checks.check_tales_read)"""
        self.quest_live = TQ.live_text('tales', None, TX.TALES_NPC)
        res = await TX.check_tales_read(io, self.name, self.cls, self.level)
        if res.status == TX.PASS:
            return 'finished', '', res.detail[:70], 0
        if res.status == TX.FAIL:
            self.quest_finding('a tale window a person cannot use', res.detail[:110])
            return 'fail', 'other', res.detail[:60], 0
        return 'aside', 'other', res.detail[:70], 0

    async def quest_kill_task(self, clock, io, q):
        """a kill task of the Bestiary board: one taken and kept, its kills come with the bot's own hunts, looked at again later"""
        reply = await io.request('bestiary', 'board', {}, ('board',), TX.ANSWER)
        board = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(board, dict):
            return 'aside', 'other', 'no answer from the Bestiary board', 0
        held = [t for t in board.get('tasks') or [] if isinstance(t, dict) and t.get('key')]
        row = q.row('kill_task')
        if row['state'] == 'started' and row.get('task'):
            t = next((t for t in held if t.get('key') == row['task']), None)
            if t is None:
                done = row['task']
                row['task'] = None
                return 'finished', '', 'kill task %s over (gone from the list)' % done, 0
            prog = int(t.get('progress') or 0)
            moved = prog > int(row.get('prog') or 0)
            row['prog'] = prog
            return ('step' if moved else 'wait'), '', 'kill task %s: %s of %s' % (t['key'], prog, t.get('required')), 0
        if held:
            row['task'], row['prog'] = held[0]['key'], int(held[0].get('progress') or 0)
            return 'started', '', 'kill task %s held' % row['task'], 0
        offer = TX.kill_task_pick(board, self.level)
        if offer is None:
            return 'aside', 'other', 'no open kill task on the board', 0
        reply = await io.request('bestiary', 'accept', {'key': offer['key']}, ('board',), TX.ANSWER)
        after = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(after, dict) or not any(t.get('key') == offer['key'] for t in after.get('tasks') or [] if isinstance(t, dict)):
            return 'aside', 'other', 'the board did not take the task (a limit or the level)', 0
        row['task'], row['prog'] = offer['key'], 0
        return 'started', '', 'kill task %s (%s x%s)' % (offer['key'], str(offer.get('label'))[:30], offer.get('required')), 0

    async def quest_daily(self, clock, io, q):
        outcome, text = await TX.daily_claim_do(io)
        if outcome == 'claimed':
            return 'finished', '', text[:70], 0
        if outcome == 'taken':
            return 'done', '', text[:70], 0
        if outcome == 'fail':
            self.quest_finding('a quest step was credited and no reward came', 'the daily reward: ' + text[:100])
            return 'fail', 'other', text[:60], 0
        return 'aside', 'other', text[:70], 0

    async def quest_faction(self, clock, io, q):
        res = await TX.check_chore_faction(io, self.name, self.cls, self.level)
        if res.status == TX.PASS:
            if 'turned in' in res.detail:
                return 'finished', '', res.detail[:70], 0
            return 'aside', 'other', 'no faction tokens to turn in yet', 0
        if res.status == TX.FAIL:
            self.quest_finding('a quest step was credited and no reward came', 'faction turn-in: ' + res.detail[:100])
            return 'fail', 'other', res.detail[:60], 0
        return 'aside', 'level' if 'level' in res.detail else 'other', res.detail[:70], 0

    async def quest_ascension(self, clock, io, q):
        """the ascension as far as words take it (the Calling at the Ascendant Oracle); the trial and the choice are the check ascension_walk's"""
        a = await self.helper_says('ascend state', 'ascend', TX.ANSWER)
        refused = TX.ascension_refusal(a, self.level)
        if refused:
            text = refused[1]
            if 'needs level' in text:
                return 'aside', 'level', text[:70], int((a or {}).get('minLevel') or 0)
            if 'ascended class already' in text or 'done already' in text:
                return 'done', '', text[:70], 0
            return 'aside', 'other', text[:70], 0
        npc = TQ.QUESTS['ascension'][1]
        if await self.quest_npc(clock, 'ascension', npc, 'stage %s' % a.get('stage')) is None:
            return 'aside', 'place', '%s not reached on foot' % npc, 0
        talk = await self.npc_talk(clock, npc, TQ.QUEST_WORDS['ascension'], 'quest')
        b = await self.helper_says('ascend state', 'ascend', TX.ANSWER)
        if isinstance(b, dict) and int(b.get('stage') or 0) > int(a.get('stage') or 0):
            return 'step', '', 'stage %s -> %s' % (a.get('stage'), b.get('stage')), 0
        if talk.yes_said and TQ.OFFER_RE.search(talk.yes_said) and not TQ.quest_moved(a, b):
            self.quest_finding('a quest step the NPC accepts and the quest state does not move', 'ascension stage %s at %s' % (a.get('stage'), npc))
            return 'fail', 'other', 'the Oracle took a yes and the stage did not move', 0
        return 'aside', 'other', 'the next stage is a trial or a proof (the check ascension_walk plays it)', 0

    async def do_quest(self, clock):
        """O806: the next quest of the bot's log (tester_quests.QuestLog.pick by its level and personality), played on foot. True when it moved
        on (a step, a start, a turn-in, a look at a started one), None when it was put aside with its reason (not judged), False on a finding"""
        await self.npcs_known()
        q = self.qlog_of()
        now = time.monotonic()
        g = self.group()
        key = q.pick(self.level, self.persona, now, member=g is not None and g.leader != self.name)
        q.last = now
        if key is None:
            return None
        w = self.quests_world()
        row = q.row(key)
        was = row['state']
        self.quest_live = TQ.live_text(key, row)
        self.live_set(goal='Quest', why='%s (%s)' % (TQ.QUESTS[key][0], was), plan=['Walk to its NPC or open its window', 'Talk, do the step',
                                                                                      'Come back to turn it in'])
        io = CheckIO(self, clock)
        try:
            outcome, kind, text, need = await getattr(self, 'quest_' + key)(clock, io, q)
        finally:
            self.quest_live = None
        now = time.monotonic()
        if outcome == 'started':
            q.started(key, row.get('step') if key != 'main' else (self.helper.get('mainquest') or {}).get('step'), text, now)
            if was != 'started':
                TQ.note_quest(w, key, 'started')
        elif outcome == 'wait':
            q.wait(key, now, text)
        elif outcome == 'step':
            if was == 'open' and row['steps'] == 0:
                TQ.note_quest(w, key, 'started')
            q.stepped(key, None, text)
            TQ.note_quest(w, key, 'step')
        elif outcome == 'finished':
            if was == 'open' and row['steps'] == 0:
                TQ.note_quest(w, key, 'started')
            q.stepped(key, None, text)
            TQ.note_quest(w, key, 'step')
            TQ.note_quest(w, key, 'turned')
            if key in ('daily', 'tales', 'faction'):
                q.done(key, text)
            elif key == 'kill_task':
                row['state'] = 'open'
        elif outcome == 'done':
            q.done(key, text)
        else:   # aside / fail: with its reason, never tried again in a loop
            q.aside(key, text, now, kind or 'other', need)
            TQ.note_quest(w, key, 'aside', ('%s: %s' % (kind, text)) if kind == 'level' else text)
        self.results.log(self, 'do', 'quest %s: %s (%s)' % (key, outcome, text))
        if outcome in ('step', 'finished', 'started') and key != 'kill_task':
            self.hunt_since = None   # it walked off its spot: the walk back is the `back` need
        if outcome == 'fail':
            return False
        return None if outcome == 'aside' else True

    async def do_npc(self, clock):
        """O806: a talk with an NPC: one no bot talked to yet, in its own share of the map first (like the O803 regions), walked to on foot;
        with no list (an older helper) an NPC in sight. True when it answered, False when it was silent, None when none was reached"""
        await self.npcs_known()
        w = self.quests_world()
        q = self.qlog_of()
        t = TQ.pick_npc(w, self.last_pos, q.mine, self.quest_share(), q.rng)
        if t is None:
            a = await self.helper_says('explore 12', 'explore', 6.0)
            near = [n for n in (a.get('npcs') or []) if isinstance(n, dict) and n.get('n') and TE.pos_of(n)] if isinstance(a, dict) else []
            if not near:
                q.last_npc = time.monotonic()
                return None
            t = q.rng.choice(near)
        self.quest_live = 'talking to %s' % t['n']
        try:
            how = await self.walk_npc(clock, t['n'], (t['x'], t['y'], t['z']))
            if how != 'foot':
                fails = q.__dict__.setdefault('failed', {})
                fails[t['n']] = fails.get(t['n'], 0) + 1
                if fails[t['n']] >= 2:
                    q.mine.add(t['n'])   # tried twice: another NPC next time
                q.last_npc = time.monotonic()
                return None
            talk = await self.npc_talk(clock, t['n'], (), 'chat', (t['x'], t['y'], t['z']))
        finally:
            self.quest_live = None
        self.hunt_since = None
        return bool(talk.answered)

    # ---------------------------------------------------------------- O807: the depot, the bank and houses (tester_home.py)
    def home_state(self, now):
        """the facts tester_home.needs weighs"""
        rep = self.bag_report or {}
        home = TH.home_of(self.results)
        gold = (rep.get('gold') or 0) + (self.home_bank or 0)
        hh = self.home_house
        return {'carried': rep.get('gold') or 0, 'bank': self.home_bank, 'level': self.level, 'reason': self.home_reason,
                'since': {k: now - t for k, t in (self.done_at or {}).items() if k in ('bank', 'house')},
                'owns': hh is not None, 'leave_why': TH.leave_due(hh, now, self.clock_ref()) if hh else None,
                'candidate': TH.house_candidate(self.index, self.persona),
                'house_ok': TH.house_ok(self.level, gold, home.get('cheapest') or TH.HOUSE_PRICE_GUESS, home, self.name), 'busy': self.name in PARTY_BUSY,
                'resting': bool(self.back_at)}

    async def do_bank(self, clock):
        """O807: the banker on foot, one move a player makes, proved by the gold before and after"""
        if not self.walking() or self.name in PARTY_BUSY:
            return None
        return await TH.bank_visit(self, JourneyIO(self, clock), clock, ONLINE, PARTY_BUSY)

    async def do_house(self, clock):
        """O807: a house of its own: bought at the broker, used a while, left before the run ends"""
        if not self.walking() or self.name in PARTY_BUSY:
            return None
        return await TH.house_errand(self, JourneyIO(self, clock), clock, ONLINE, PARTY_BUSY)

    # ---------------------------------------------------------------- O812: mounts and cosmetics (tester_style.py)
    style = None

    def style_of(self):
        """the bot's look and mount as it knows them; kept over its sessions (the relog check compares the last one with the next)"""
        if self.style is None:
            self.style = {'taste': STY.taste(getattr(self, 'index', 0), self.persona), 'login_at': time.monotonic(), 'checked': False,
                          'last_change': None, 'events': {}, 'mounted': False, 'mount': None, 'mounts': [], 'outfit': None, 'outfit_name': None,
                          'mount_name': None, 'pieces': [], 'pet': None, 'rows': None, 'wardrobe': None, 'saved': None, 'toggle_at': -99.0,
                          'next_ok': 0.0, 'track': [], 'seen_outfit': None, 'window': None, 'window_asked': None, 'bought': 0,
                          'level_due': None, 'tick_at': None, 'counted': False, 'noted': set(), 'pz': None,
                          'view': STY.CosmeticView()}
        return self.style

    def style_stats(self):
        st = self.results.d.get('style')
        if st is None:
            st = self.results.d['style'] = STY.new_stats()
            st['pair'] = getattr(self.args, 'client_pair', None)
        return st

    def style_free(self):
        """the bot may ride and change its look: a walking bot no check, no party check, no keystone scenario and no raid holds"""
        a = getattr(self, 'args', None)
        return bool(self.walking() and self.alive and not self.died and self.name not in PARTY_BUSY and not self.stay
                    and not self.in_raid and not (getattr(a, 'checks', False) and not self.checks_done)
                    and not (getattr(a, 'keystones', False) and not self.keytest_done))

    def style_finding(self, kind, detail):
        s = self.style_of()
        key = (kind, str(detail)[:50])
        if key in s['noted']:
            return   # once per bot and detail: the same row of every wardrobe answer is one finding
        s['noted'].add(key)
        TE.add_finding(self.style_stats(), kind, getattr(self, 'last_pos', None), detail, self.name)
        self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    def style_login(self):
        s = self.style_of()
        s.update(login_at=time.monotonic(), checked=False, mounted=False, track=[], seen_outfit=None, window=None, level_due=None, pz=None)

    def style_state(self, now):
        s = self.style_of()
        g = self.group()
        if g is not None and g.size() >= 2 and s.get('party_seen') != g.leader:
            s['party_seen'] = g.leader
            s['events']['party'] = now
        return {'free': self.style_free(), 'fight': self.fighting(), 'since_login': now - s['login_at'], 'checked': s['checked'],
                'last_change': s['last_change'], 'events': s['events'], 'in_town': self.hunt_since is None and self.last == 'town',
                'resting': bool(self.back_at), 'now': now}

    def style_ready(self, now):
        return self.style_of()['next_ok'] <= now and self.style_free()

    def style_event(self, name):
        s, now = self.style_of(), time.monotonic()
        last = s['events'].get(name)
        s['events'][name] = now
        if name == 'level' and self.cid and (last is None or now - last > 4.5):   # levelwings_config.lua playerCooldownMs 4000: one in 4 s
            s['level_due'] = now + STY.LEVEL_WINGS_WAIT
            self.style_stats()['level_wings']['own'] += 1

    def style_ext(self, op, msg):
        """the level-up wings (`play` of opcode levelWings), the run's `looks` (its own footprint, outline, head piece, cape) and the
        dissolve kills (`kdis`) of the Cosmetics opcode"""
        ops = self.args.ops
        data = msg.get('data')
        s = self.style_of()
        if op == ops.get('levelWings') and msg.get('action') == 'play' and isinstance(data, dict):
            if data.get('id') == self.cid:
                s['level_due'] = None
            else:
                s['others_at'] = time.monotonic()
                self.style_stats()['level_wings']['seen'] += 1
        elif op == ops.get('cosmetics') and msg.get('action') == 'looks' and isinstance(data, dict):
            names = data.get('names') if isinstance(data.get('names'), dict) else {}
            if self.name in names:   # O822: judged against the rows that follow it (a select sends the look before its rows)
                s['view'].on_looks(names[self.name])
        elif op == ops.get('cosmetics') and msg.get('action') == 'state' and isinstance(data, dict) and isinstance(data.get('rows'), list):
            s['rows'] = data['rows']   # O822: every rows the server sends, also the ones a select sends unasked
            for kind, detail in s['view'].on_state(data['rows']):
                self.style_finding(kind, detail)
        elif op == ops.get('cosmetics') and msg.get('action') == 'kdis':
            for kind, detail in STY.dissolve_problems(data, self.style_stats().get('pair')):
                self.style_finding(kind, detail)

    def style_read(self, plain):
        s = self.style_of()
        o = STY.parse_outfit_change(plain, self.cid)
        if o is not None:
            s['seen_outfit'] = o
            s['mounted'] = bool(o.get('mount'))
        if s.get('window_asked') is not None and b'\xc8' in plain:
            win = STY.parse_outfit_window(plain)
            if win is not None:
                s['window'] = win

    def style_pos(self, p):
        s = self.style_of()
        s['track'].append((time.monotonic(), tuple(p), bool(s['mounted'])))
        del s['track'][:-60]
        STY.add_pace(self.style_stats(), STY.pace_samples(s['track'][-2:]))

    def style_tick(self, now):
        """in the guard loop: minutes mounted, off the mount when a fight starts on the way, the level-up wings that did not come"""
        if not self.walking() or not self.alive or self.died:
            return
        s = self.style_of()
        last, s['tick_at'] = s['tick_at'], now
        if last is not None and s['mounted']:
            self.style_stats()['mounts']['mounted_s'] += min(5.0, now - last)
        if s['level_due'] is not None and now > s['level_due']:
            busy = now - s.get('others_at', -99.0) < STY.LEVEL_WINGS_WAIT + 1.0   # viewerMax 3 a second: a crowd's plays may drop its own
            s['level_due'] = None
            if busy:
                return
            self.style_stats()['level_wings']['missing'] += 1
            self.style_finding('level-up wings not played', 'no `play` of the level-up wings for its own level up in %d s (level %s)' % (
                STY.LEVEL_WINGS_WAIT, self.level))
        if s['mounted'] and self.fighting() and self.style_free() and now - s['toggle_at'] >= STY.TOGGLE_GAP and self.conn:
            s['toggle_at'] = now
            self.conn.send(STY.pkt_mount(False))   # a person gets off when the monsters come (the 0x8E outfit says whether it went)
            self.style_stats()['mounts']['dismounts'] += 1
            self.results.log(self, 'style', 'off the mount: a fight on the way')

    async def ride_for(self, clock, place, tiles):
        """O812: on the mount for a long walk out of a protection zone, off it at the hunt or in a fight (tester_style.ride_rule); the toggle is
        the mount button's packet (0xD4) and `!tester mount state` the look before and after. A bot with no mount walks"""
        if self.style is None or not self.style_free():
            return
        s = self.style
        if not s['mounts']:
            if place == 'route' and int(tiles or 0) >= STY.RIDE_MIN and s['checked']:
                self.style_stats()['mounts']['walked_no_mount'] += 1
            return
        rule = {'owns': True, 'rider': s['taste']['rider'], 'mounted': s['mounted'], 'pz': False, 'kind': None, 'fight': self.fighting(),
                'tiles': tiles, 'place': place}
        want, why = STY.ride_rule(rule)
        if want == 'keep' or time.monotonic() - s['toggle_at'] < STY.TOGGLE_GAP:
            return
        before = await self.helper_says('mount state', 'mount', 4.0)
        if not isinstance(before, dict) or before.get('err'):
            return
        rule.update(pz=bool(before.get('pz')), mounted=bool(before.get('mounted')))
        s['mounted'], s['pz'] = rule['mounted'], rule['pz']
        want, why = STY.ride_rule(rule)
        if want == 'keep':
            return
        if want == 'on' and not before.get('current') and s.get('outfit') and s.get('mount'):
            o = dict(s['outfit'], mount=s['mount'][0])   # no current mount yet: the outfit window's mount first (the engine opens the window else)
            self.conn.send(STY.pkt_set_outfit(o))
            await asyncio.sleep(1.0)
            before = await self.helper_says('mount state', 'mount', 4.0) or before
        texts = await CheckIO(self, clock).toggle_mount(want == 'on', STY.MOUNT_WAIT)
        s['toggle_at'] = time.monotonic()
        after = await self.helper_says('mount state', 'mount', 4.0)
        if not isinstance(after, dict) or after.get('err'):
            return
        st = self.style_stats()
        STY.add_speed(st, bool(before.get('mounted')), before.get('speed'))
        STY.add_speed(st, bool(after.get('mounted')), after.get('speed'))
        STY.add_speed_pair(st, before, after)   # O822: the verdict of the report reads the same bot before and after its toggle
        for kind, detail in STY.mount_findings(before, after, want, texts):
            self.style_finding(kind, detail)
        s['mounted'] = bool(after.get('mounted'))
        if want == 'on':
            st['mounts']['rides' if s['mounted'] else 'refused'] += 1
        else:
            st['mounts']['dismounts' if not s['mounted'] else 'refused'] += 1
        self.results.log(self, 'style', '%s (%s): speed %s -> %s' % ('rides' if s['mounted'] else 'walks', why, before.get('speed'), after.get('speed')))

    async def ride_check_pz(self, clock):
        """O812: a bot that rode to the temple: the engine takes the mount off at a protection zone's edge"""
        s = self.style
        if s is None or not s['mounts'] or not self.style_free():
            return
        a = await self.helper_says('mount state', 'mount', 4.0)
        if isinstance(a, dict) and not a.get('err'):
            s['mounted'], s['pz'] = bool(a.get('mounted')), bool(a.get('pz'))
            for kind, detail in STY.mount_findings(None, a, None):
                self.style_finding(kind, detail)

    async def style_window(self):
        """the base outfit window (0xD2 asks, 0xC8 answers): what the engine lets the bot wear and ride; None when none came"""
        s = self.style_of()
        s['window'], s['window_asked'] = None, time.monotonic()
        self.conn.send(STY.PKT_OUTFIT_WINDOW)
        self.style_stats()['mounts']['windows'] += 1
        await self.wait_until(lambda: s['window'] is not None, STY.WINDOW_WAIT)
        s['window_asked'] = None
        return s['window']

    async def do_style(self, clock):
        """O812: a look at the wardrobe and the Cosmetics window, the relog check after a login, a new look by its taste (an outfit, its colours and
        addons, a mount, cosmetics it owns), shown to its party; now and then the outfit window, its pet, a store offer bought with test coins"""
        if not self.style_free():
            return None
        s, st, now = self.style_of(), self.style_stats(), time.monotonic()
        s['next_ok'] = now + 60.0
        io = CheckIO(self, clock)
        rng, t, pair = self.rng(), s['taste'], st.get('pair')
        w = await io.request('cosmetics', 'wardrobe', {}, ['wardrobe'], 8.0)
        if w is None:
            return self.failed('style', {'err': 'no answer to the wardrobe request'})
        data = w.get('data') if isinstance(w, dict) else None
        for kind, detail in STY.wardrobe_problems(data, pair):
            self.style_finding(kind, detail)
        if isinstance(data, dict):
            s['wardrobe'] = data
            s['mounts'] = STY.owned_mounts(data, pair)
            if not s['counted']:
                s['counted'] = True
                st['bots'] += 1
                for kind in ('outfit', 'mount', 'wings', 'aura', 'shader'):
                    STY.count(st['unlocks'], kind, sum(1 for r in data.get(kind) or [] if isinstance(r, dict) and r.get('o')))
                st['mounts']['owned'] += len(s['mounts'])
                st['mounts']['bots_owning'] += 1 if s['mounts'] else 0
        r = await io.request('cosmetics', 'state', {}, ['state'], 6.0)
        rows = ((r or {}).get('data') or {}).get('rows') if isinstance(r, dict) else None
        for kind, detail in STY.rows_problems(rows, pair, STY.pair_gates()):
            self.style_finding(kind, detail)
        if isinstance(rows, list):
            s['rows'] = rows
        if not s['checked']:   # in game again: is the look of the last session still on?
            s['checked'] = True
            win = await self.style_window()
            for kind, detail in STY.lost_after_relog(s.get('saved'), STY.worn(rows), win and win.get('current')) + \
                    STY.window_problems(win, data, pair):
                self.style_finding(kind, detail)
            if win and (win.get('current') or {}).get('type') and s.get('outfit') is None:
                s['outfit'] = dict(win['current'])
        due, why = STY.change_due(now, s['last_change'], t, s['events'], self.last == 'town')
        changed = []
        if due:
            changed = await self.style_change(io, data, rows, why)
        if t['buyer'] and s['bought'] < STY.BUY_MAX and rng.random() < 0.25:
            await self.style_buy(io)
        if rng.random() < 0.4:
            await self.style_pet(io)
        if rng.random() < 0.2 and not changed:
            await self.style_window()   # a person opens the outfit window now and then and closes it again
        s['saved'] = {'worn': {k: v[0] for k, v in STY.worn(s.get('rows')).items()}, 'outfit': s.get('outfit'),
                      'mount': s['mount'][0] if s.get('mount') else None}
        s['pieces'] = [v[1] for v in STY.worn(s.get('rows')).values()]
        return True

    async def style_change(self, io, wardrobe, rows, why):
        """a new look by the bot's taste: the outfit (0xD3, its own 0x8E outfit is the proof), a mount, cosmetics (`select`); -> what changed"""
        s, st, rng = self.style_of(), self.style_stats(), self.rng()
        t, pair = s['taste'], st.get('pair')
        changed = []
        mount = s.get('mount')
        if s['mounts'] and (mount is None or rng.random() < 0.4):
            new = STY.pick_mount(wardrobe, t, rng, mount[0] if mount else None, pair)
            if new and new != mount:
                s['mount'], s['mount_name'] = new, new[1]
                st['mounts']['changed'] += 1
                changed.append(('show_mount', new[1]))
        o = STY.pick_outfit(wardrobe, t, rng, (s.get('outfit') or {}).get('type'), pair, s['mount'][0] if s.get('mount') else 0)
        if o is not None:
            s['seen_outfit'] = None
            self.conn.send(STY.pkt_set_outfit(o))
            if await self.wait_until(lambda: STY.same_look(o, s.get('seen_outfit')), STY.OUTFIT_WAIT):
                s['outfit'], s['outfit_name'] = o, o['name']
                st['changes']['outfit'] += 1
                changed.append(('show_look', o['name']))
            else:
                st['changes']['refused'] += 1
                self.style_finding('an outfit refused although owned', '%s (look %d, addons %d) is owned by the wardrobe; no outfit of it came back in %d s (saw look %s)' % (
                    o['name'], o['type'], o['addons'], STY.OUTFIT_WAIT, (s.get('seen_outfit') or {}).get('type')))
        for kind, cid, name, line in STY.pick_cosmetics(rows, t, rng, pair, STY.pair_gates()):
            body = {'kind': kind, 'id': cid}
            if line:
                body['line'] = line
            res = await io.request('cosmetics', 'select', body, ['result'], 5.0)
            d = (res or {}).get('data') if isinstance(res, dict) else None
            if not isinstance(d, dict):
                continue
            if d.get('ok'):
                st['changes']['cosmetic'] += 1
                STY.count(st['worn'], kind)
                if cid:
                    changed.append(('show_piece', name))
            else:
                st['changes']['refused'] += 1
                self.style_finding('a cosmetic refused although unlocked', '%s %s (id %s): %s' % (kind, name, cid, str(d.get('text'))[:60]))
        if changed:
            s['last_change'] = time.monotonic()
            s['events'] = {}
            STY.count(st['changes']['by'], why.split(':')[0][:30])
            r = await io.request('cosmetics', 'state', {}, ['state'], 6.0)
            fresh = ((r or {}).get('data') or {}).get('rows') if isinstance(r, dict) else None
            if isinstance(fresh, list):
                s['rows'] = fresh
            kind, what = changed[-1]
            if self.talk_party_or(kind, 'say', what=what.lower()):
                st['shown'] += 1
            self.results.log(self, 'style', 'new look (%s): %s' % (why, ', '.join(w for _, w in changed)))
        return changed

    async def style_buy(self, io):
        """an offer of the Chaos store bought with the beta's test coins (beta_config.lua starterCoins; none at launch): the coins taken and
        the offer owned after it, else a finding"""
        s, st = self.style_of(), self.style_stats()
        r = await io.request('shop', 'init', {}, ['categories'], 8.0)
        if not isinstance(r, dict):
            return
        points = (r.get('status') or {}).get('points')
        pick = STY.store_category(r.get('data'), s['taste'])
        if not isinstance(points, int) or points <= 0 or pick is None:
            return
        cat, name = pick
        page = await io.request('shop', 'get_page', {'category': cat, 'page': 1}, ['category_page'], 6.0)
        offers = ((page or {}).get('data') or {}).get('offers') if isinstance(page, dict) else None
        got = STY.pick_store(offers, points, s['bought'], self.rng())
        if got is None:
            return
        i, offer = got
        msg = await io.request('shop', 'buy', {'category': cat, 'page': 1, 'offer': i, 'title': offer['title'], 'cost': offer['cost']},
                               ['message'], 8.0)
        after = ((msg or {}).get('status') or {}).get('points') if isinstance(msg, dict) else None
        page = await io.request('shop', 'get_page', {'category': cat, 'page': 1}, ['category_page'], 6.0)
        fresh = ((page or {}).get('data') or {}).get('offers') if isinstance(page, dict) else None
        owned = isinstance(fresh, list) and len(fresh) >= i and isinstance(fresh[i - 1], dict) and bool(fresh[i - 1].get('owned'))
        for kind, detail in STY.store_problems(points, after, offer['cost'], owned, (msg or {}).get('data') if isinstance(msg, dict) else None):
            self.style_finding(kind, '%s: %s' % (offer['title'], detail))
        if isinstance(after, int) and after < points:
            s['bought'] += 1
            st['store']['bought'] += 1
            st['store']['coins'] += points - after
            STY.count(st['unlocks'], 'store: ' + name)
            s['next_ok'] = 0.0   # the next look at the wardrobe wears it
            self.talk_party_or('show_buy', 'say', what=str(offer['title']).lower())
            self.results.log(self, 'style', 'bought %s (%s) for %d test coins' % (offer['title'], name, points - after))
        else:
            st['store']['refused'] += 1

    async def style_pet(self, io):
        """its pets window: one of its pets called out (summon), the state read back"""
        s, st = self.style_of(), self.style_stats()
        r = await io.request('pets', 'get', {}, ['state'], 5.0)
        d = (r or {}).get('data') if isinstance(r, dict) else None
        if not isinstance(d, dict):
            return
        if not s.get('pets_counted'):
            s['pets_counted'] = True
            st['pets']['owned'] += len([p for p in d.get('pets') or [] if isinstance(p, dict)])
        species = STY.pick_pet(d, s['taste'], self.rng())
        if species is None:
            return
        n0 = self.recent_n
        r = await io.request('pets', 'summon', {'species': species}, ['state'], 5.0)
        after = (r or {}).get('data') if isinstance(r, dict) else None
        new = min(self.recent_n - n0, len(self.recent))
        found = STY.pet_problems(species, after, list(self.recent[-new:]) if new > 0 else [])
        for kind, detail in found:
            self.style_finding(kind, detail)
        if isinstance(after, dict) and after.get('out'):
            st['pets']['summoned'] += 1
            s['pet'] = species
        elif not found:
            st['pets']['refused'] += 1


    # ---------------------------------------------------------------- O814: the NPC shops and the exchange NPCs (tester_shops.py)
    shops = None

    def shops_of(self):
        """what the bot knows of its potions, tools, empty slots and the exchange NPCs; kept over its sessions"""
        if self.shops is None:
            self.shops = {'shops_at': None, 'exchange_at': None, 'found_at': None, 'potions': None, 'tools': None, 'gaps': [],
                          'conquest': None, 'flask': None}
        return self.shops

    def shops_free(self):
        """the bot may walk to a shop: a walking bot no check, no party check, no keystone scenario, no raid and no fight holds"""
        a = getattr(self, 'args', None)
        return bool(self.walking() and self.alive and not self.died and self.name not in PARTY_BUSY and not self.stay
                    and not self.in_raid and not (getattr(a, 'checks', False) and not self.checks_done)
                    and not (getattr(a, 'keystones', False) and not self.keytest_done))

    def shops_facts(self):
        """the facts of SH.wants: the potions and tools it counted (`!tester count`: the bag report tops potions up), its empty slots, the bag"""
        rep, m = self.bag_report or {}, self.shops_of()
        return {'potions': m['potions'], 'tools': m['tools'], 'gaps': m['gaps'], 'level': self.level,
                'bag': TC.bag_fill(rep) if rep else 0.0, 'sells': int(rep.get('sell') or 0) if rep else 0}

    def shops_needs(self, now):
        m = self.shops_of()
        cmin = shop_data(getattr(self.args, 'server_dir', None))['cmin']
        due = SH.conquest_due(m['conquest'], self.level, m['gaps']) if m['conquest'] and int(self.level or 0) >= cmin else None
        ago = {k: (now - m[k + '_at']) if m[k + '_at'] is not None else None for k in ('shops', 'exchange')}
        return SH.needs({'free': self.shops_free() and not self.fighting(), 'busy': self.name in PARTY_BUSY, 'resting': bool(self.back_at),
                         'wants': SH.wants(self.shops_facts(), self.persona), 'since_shops': ago['shops'], 'since_exchange': ago['exchange'],
                         'level': self.level, 'exchange_due': due, 'exchange_min': min(cmin, SH.FLASK_MIN)}, self.persona)

    async def shops_look(self, now):
        """the potions and tools counted (`!tester count`, helper v49), the worn slots now and then (`!tester found`)"""
        m = self.shops_of()
        ids = [SH.POTIONS['health'][1], SH.POTIONS['mana'][1]] + sorted(SH.TOOLS)
        c = await SH.counts(self, ids)
        if c is not None:
            m['potions'] = {'health': c['n'].get(ids[0], 0), 'mana': c['n'].get(ids[1], 0)}
            m['tools'] = {t: c['n'].get(t, 0) for t in SH.TOOLS}
        if m['found_at'] is None or now - m['found_at'] >= SH.FOUND_EVERY:
            f = await self.helper_says('found', 'found', 6.0)
            if isinstance(f, dict) and not f.get('err'):
                m['found_at'] = now
                m['gaps'] = sorted(TX.slot_gaps(f).values())
        await self.npcs_known()
        return self.quests_world().get('npcs_all') or {}

    def shops_protect(self):
        """server ids no sale may take: crafting orbs, profession materials (O810), the items its market offers list (O805)"""
        out = set(getattr(self.args, 'orb_ids', None) or ())
        try:
            out |= set(craft_book()['materials'])
        except Exception:  # noqa: BLE001 - no professions file: the Loot Buyer refuses materials anyway
            pass
        h = self.thub()
        out |= {v.get('sid') for v in h.listings.values() if v.get('seller') == self.name and v.get('sid') is not None}
        return out

    def shops_reach_once(self, positions):
        """the hub shops against their temple (a static look, once a run)"""
        st = SH.stats_of(self.results)
        if st.get('reach_seen') or not positions:
            return
        st['reach_seen'] = True
        st['floor_rule'] = shop_data(getattr(self.args, 'server_dir', None))['floor']
        for kind, detail in SH.reach_findings(positions):
            SH.add_finding(st, kind, self.name, detail)

    async def do_shops(self, clock):
        """O814: an NPC shop on foot: the NPC its wants name (potions, a tool, a basic piece, loot to sell), hi, trade, buy, sell, bye"""
        if not self.shops_free():
            return None
        m, now = self.shops_of(), time.monotonic()
        m['shops_at'] = now
        why = (self.shops_needs(now).get('shops') or (0, ''))[1]
        positions = await self.shops_look(now)
        data = shop_data(getattr(self.args, 'server_dir', None))
        SH.stats_of(self.results)['floor_rule'] = data['floor']
        self.shops_reach_once(positions)
        ok = await SH.shop_errand(self, JourneyIO(self, clock), clock, self.shops_facts(), data['cat'], positions, self.shops_protect(), why)
        m['shops_at'] = time.monotonic()
        self.hunt_since = None
        return ok

    async def do_exchange(self, clock):
        """O814: an exchange NPC on foot: Iselde Varrow's window (Conquest Tokens, shards) or Veyra's Everfull flask upgrade"""
        if not self.shops_free():
            return None
        m, now = self.shops_of(), time.monotonic()
        m['exchange_at'] = now
        data = shop_data(getattr(self.args, 'server_dir', None))
        due = SH.conquest_due(m['conquest'], self.level, m['gaps']) if m['conquest'] else None
        npc = SH.exchange_pick(self.level, data['cmin'], self.persona, self.rng(), SH.CONQUEST if due else None)
        if npc is None:
            return None
        why = (self.shops_needs(now).get('exchange') or (0, ''))[1]
        positions = await self.shops_look(now)
        ok = await SH.exchange_errand(self, JourneyIO(self, clock), clock, npc, m['gaps'], None, m, data['cat'], positions, why)
        m['exchange_at'] = time.monotonic()
        self.hunt_since = None
        return ok
    # ---------------------------------------------------------------- O816: the roulettes and the Gambler (tester_wager.py)
    # A wager visit is one need of the walking run (`wager`, WG.needs, its own gap WG.WAGER_GAP): the tokens it carries for each roulette (its
    # bag look, then `!tester wager`), the spins its personality wants (WG.spins_wanted), the walk to the lever, the pulls, the prize of each
    # read back from the helper's record; or a visit to the Gambler with a budget of its own (WG.visit_budget), the slot it needs, an early
    # refresh now and then, the stock and the rarities watched. Only while closed test mode is on: a spin and a purchase change its items and
    # gold (the market's rule, O805).
    wager_mem = None

    def wager_stats(self):
        st = self.results.d.get('wager')
        if st is None:
            st = self.results.d['wager'] = WG.new_stats()
            st['source'] = ', '.join(sorted(r['file'] for r in wager_book()['roulettes'].values())) + ', ' + wager_book()['gamble'].get('source', '')
        return st

    def wager_me(self):
        m = self.wager_mem
        if m is None:
            if self.persona is None:
                self.persona = TE.personality(self.index)
            m = self.wager_mem = {'last': None, 'gamble_at': None, 'tokens': {}, 'free': {}, 'rng': random.Random(8161 * (self.index + 1))}
            self.wager_stats()['bots'][self.name] = {'keep': WG.keep_share(self.persona), 'bet': WG.bet(self.persona)}
        return m

    def wager_busy(self):
        """a check or a party check holds the bot, or it is not walking: no wager visit"""
        return self.name in PARTY_BUSY or self.checks_stay() or (self.checks is not None and not self.checks_done) or not self.walking()

    def wager_tokens(self):
        """{title: tokens held}: the newest of its bag look (top-level rows) and its last `!tester wager` answer"""
        m, out = self.wager_me(), {}
        rows = (self.bag_report or {}).get('rows') or []
        for title, r in wager_book()['roulettes'].items():
            n = sum(int(x.get('n') or 1) for x in rows if isinstance(x, dict) and int(x.get('id') or 0) == int(r.get('token') or -1))
            out[title] = max(n, int(m['tokens'].get(title) or 0))
        return out

    def wager_state(self, now):
        m = self.wager_me()
        books = wager_book()['roulettes']
        spins = {t: WG.spins_wanted(n, books[t]['need'], self.persona) for t, n in self.wager_tokens().items() if t in books}
        return {'closed': bool(self.market_on()), 'busy': self.wager_busy(), 'resting': bool(self.back_at), 'party': self.group() is not None,
                'since': None if m['last'] is None else now - m['last'], 'spins': spins, 'level': self.level,
                'min_level': wager_book()['gamble']['min_level'],
                'gamble_due': m['gamble_at'] is None or now - m['gamble_at'] >= WG.GAMBLE_GAP}

    def wager_ready(self, now):
        m = self.wager_me()
        return {'wager'} if m['last'] is None or now - m['last'] >= WG.WAGER_GAP else set()

    def wager_find(self, kind, detail):
        WG.add_finding(self.wager_stats(), kind, detail, self.name)
        self.results.log(self, 'BUG', 'wager finding: %s: %s' % (kind, detail))

    def wager_texts(self, lines):
        b = wager_book()
        for line in lines or []:
            for kind, detail in WG.text_findings(line, b['formats'], b['pt']):
                self.wager_find(kind, detail)

    def wager_live(self, step, why, title=None, extra=None):
        if self.results.live is not None:
            v = BL.decision_view('wager', '%s: %s' % (step, why), None, steps=WG.live_steps(step, why, title, extra))
            self.live_set(goal=v['goal'], why=v['why'], plan=v['plan'])

    async def wager_look(self, io):
        """`!tester wager` (helper v53): its tokens, the levers, its gold, the spins recorded. None when the helper is older"""
        r = await io.helper('wager', 'wager', TX.ANSWER)
        if not isinstance(r, dict) or r.get('err'):
            return None
        m = self.wager_me()
        m['tokens'] = {t: int((v or {}).get('n') or 0) for t, v in (r.get('tokens') or {}).items()}
        if r.get('v'):
            self.wager_stats()['helper'] = int(r['v'])   # the report names the helper version of the run
        return r

    async def do_wager(self, clock):
        """O816: one wager visit (tester_wager.py): the look, the step (spins of the roulette whose tokens it carries, or the Gambler), played
        and read back. None (not judged) when nothing was to do, closed mode is off or the helper is older than this need"""
        if self.wager_busy():
            return None
        m, st = self.wager_me(), self.wager_stats()
        m['last'] = time.monotonic()
        if not self.market_on():
            WG.note_step(st, 'none', 'closed mode off')
            return None
        io = ExploreIO(self, clock)   # its use_at reads the server's lines of a pull (a lever on the map)
        look = await self.wager_look(io)
        if look is None:
            WG.note_step(st, 'look', 'no wager answer (helper older than v53)')
            return None
        books = wager_book()['roulettes']
        f = {'spins': {t: WG.spins_wanted(m['tokens'].get(t, 0), books[t]['need'], self.persona) for t in books},
             'gamble_due': m['gamble_at'] is None or time.monotonic() - m['gamble_at'] >= WG.GAMBLE_GAP, 'level': self.level,
             'min_level': wager_book()['gamble']['min_level']}
        step, title, why = WG.next_step(f, m['rng'])
        if step is None:
            WG.note_step(st, 'none', why)
            return None
        self.results.log(self, 'do', 'wager: %s (%s)' % (step, why))
        self.wager_live(step, why, title)
        if step == 'spin':
            ok = await self.wager_spins(clock, io, look, title, f['spins'][title])
        else:
            ok = await self.wager_gamble(clock, io, look)
        WG.note_step(st, step, 'ok' if ok else 'not judged' if ok is None else 'failed')
        if self.walking() and not self.wager_busy():
            self.want_back, self.hunt_since = True, None   # it walked to a lever or the Gambler: the walk back to its hunt is the next `back` need
        return ok

    async def wager_walk(self, clock, lever, title):
        """next to a roulette lever on foot (legs toward it when it is far on its floor, the temple first from another floor); the helper's
        `wager go` last, counted. -> 'foot', 'helper' or why not"""
        p = lever.get('pos') or {}
        goal = (int(p.get('x') or 0), int(p.get('y') or 0), int(p.get('z') or 0))
        here = TE.pos_of(self.last_pos)
        if here and here[2] != goal[2]:
            await self.go_town(clock, 'the %s roulette is on another floor: from the temple' % title)
            here = TE.pos_of(self.last_pos)
        if here and here[2] == goal[2] and TE.cheb(here, goal) > 25:
            t = {'kind': 'mark', 'k': 'lever', 'n': '%s roulette' % title, 'x': goal[0], 'y': goal[1], 'z': goal[2]}
            await TE.walk_watch(ExploreIO(self, clock), self.explorer_of(), self.world(), t, 4)
        how = await self.walk_to('pos %d %d %d' % goal, clock)
        if how in ('foot', 'gone'):
            return how
        r = await self.helper_says('wager go %d' % int(lever.get('aid') or 0), 'wager', 6.0)
        if isinstance(r, dict) and r.get('go'):
            TE.note_fallback(self.world(), 'wager: the %s roulette lever: %s' % (title, how))
            self.wager_stats()['fallbacks'] += 1
            return 'helper'
        return how

    async def wager_pull(self, io, lever, title, wait):
        """one pull of the lever (0x82 on its tile, as a click) and the record of the spin: (record or None, tokens after, the text lines)"""
        p = lever.get('pos') or {}
        n0 = self.recent_n
        await io.use_at({'x': p.get('x'), 'y': p.get('y'), 'z': p.get('z')}, lever.get('clientId'), lever.get('stackpos') or 1)
        t0 = time.monotonic()
        rec, after = None, None
        aids = wager_book()['roulettes'][title]['aids']
        while time.monotonic() - t0 < wait and io.alive():
            await io.sleep(2.0)
            r = await io.helper('wager', 'wager', TX.ANSWER)
            if isinstance(r, dict) and not r.get('err'):
                after = int(((r.get('tokens') or {}).get(title) or {}).get('n') or 0)
                mine = [s for s in r.get('spins') or [] if isinstance(s, dict) and int(s.get('aid') or 0) in aids]
                if mine:
                    rec = mine[-1]
                    break
        new = min(self.recent_n - n0, len(self.recent))
        return rec, after, list(self.recent[-new:]) if new > 0 else []

    async def wager_spins(self, clock, io, look, title, n):
        """the spins of one roulette: the walk to its lever, `n` pulls with their prizes and findings, the token count read before and after
        each; after its last token, one more pull once per roulette and run (a spin without a token must be refused)"""
        st, m = self.wager_stats(), self.wager_me()
        roul = wager_book()['roulettes'][title]
        lever = next((l for l in look.get('levers') or [] if isinstance(l, dict) and int(l.get('aid') or 0) in roul['aids']), None)
        if lever is None:
            WG.note_step(st, 'spin', 'scan running' if look.get('scan') else 'no lever found')
            return None
        how = await self.wager_walk(clock, lever, title)
        if how not in ('foot', 'helper'):
            return None
        row = WG.roulette_row(st, title)
        held = int(m['tokens'].get(title) or 0)
        row['kept'] += max(0, held - n * roul['need'])
        done = 0
        for _ in range(n):
            if not io.alive():
                break
            before = held
            rec, after, lines = await self.wager_pull(io, lever, title, WG.SPIN_WAIT)
            self.wager_texts(lines)
            free = bool(m['free'].get(title))
            outcome, key, fs = WG.spin_findings(rec, roul, self.level, wager_book()['hunting'], before, after, free)
            for kind, detail in fs:
                self.wager_find(kind, detail)
            WG.note_spin(st, title, outcome, key, (before - after) if after is not None else 0)
            m['free'][title] = rec is not None and not rec.get('ok')
            if after is not None:
                held = m['tokens'][title] = after
            if outcome == 'refused':
                break
            done += 1
            self.wager_live('spin', '%d of %d at the %s roulette' % (done, n, title), title, 'Last prize: %s' % (key or outcome))
            self.results.log(self, 'do', 'wager: %s roulette: %s' % (title, key or outcome))
            await io.sleep(WG.SPIN_GAP)
        probes = st.setdefault('probed', [])
        if held < roul['need'] and title not in probes and not m['free'].get(title) and io.alive():
            probes.append(title)
            st['probes']['tried'] += 1
            rec, _, lines = await self.wager_pull(io, lever, title, WG.SPIN_WAIT / 2)
            self.wager_texts(lines)
            f = WG.probe_finding(rec, m['free'].get(title))
            if f:
                self.wager_find(*f)
            else:
                st['probes']['refused'] += 1
        return True if done else None

    async def wager_gamble(self, clock, io, look):
        """the Gambler: the visit's budget, the stock watched, the slot it needs (a gap first, then its worst piece), an early refresh when it
        likes to bet, each purchase read back (the gold, the reveal, the piece and its item level), the rarities counted against the window's odds"""
        st, m = self.wager_stats(), self.wager_me()
        g, book = st['gamble'], wager_book()
        m['gamble_at'] = time.monotonic()
        gold = int(look.get('money') or 0) + int(look.get('bank') or 0)
        budget = WG.visit_budget(self.persona, self.level, gold, book['hunting'])
        found, _ = await TX.found_look(io)
        why, _ = await TX.chore_walk(io, self.name, 'Mordecai Ashwager')
        if why:
            return None
        g['visits'] += 1
        try:
            reply = await io.request('gamble', 'open', {}, ('state',), TX.ANSWER)
            a = (reply or {}).get('data') if isinstance(reply, dict) else None
            if not isinstance(a, dict):
                return None
            f = book['watch'].note(self.name, a, getattr(self, 'logins_n', 0))
            if f:
                self.wager_find(*f)
            odds = WG.rarity_shares(a)
            if odds:
                g['odds'] = odds
            left, bought, refreshed, any_ok = budget, set(), False, None
            for _ in range(WG.PIECES_MAX + 1):
                row, why = WG.pick_piece(a.get('items'), found, left, bought)
                if row is None:
                    if WG.refresh_wanted(a, left, self.persona, refreshed):
                        refreshed = True
                        await io.sleep(TX.GAMBLE_GAP)
                        r = await io.request('gamble', 'reroll', {'w': a.get('w')}, ('result',), TX.ANSWER)
                        res = (r or {}).get('data') if isinstance(r, dict) else None
                        await io.sleep(TX.GAMBLE_GAP)
                        again = await io.request('gamble', 'open', {}, ('state',), TX.ANSWER)
                        b = (again or {}).get('data') if isinstance(again, dict) else None
                        for kind, detail in WG.refresh_findings(book['gamble'], a, b, res, a.get('money'), (b or {}).get('money')):
                            self.wager_find(kind, detail)
                        self.wager_texts([(res or {}).get('text')] if isinstance(res, dict) else [])
                        if isinstance(res, dict) and res.get('ok') and isinstance(b, dict):
                            spent = int(a.get('money') or 0) - int(b.get('money') or 0)
                            g['refresh']['n'] += 1
                            g['refresh']['gold'] += max(0, spent)
                            left -= max(0, spent)
                            book['watch'].note(self.name, b, getattr(self, 'logins_n', 0))
                            a = b
                            continue
                    elif WG.pick_piece(a.get('items'), found, gold, bought)[0] is not None:
                        g['stops'] += 1
                    break
                self.wager_live('gamble', why, None, '%s (%s) for %s gold' % (row.get('n'), row.get('sn'), row.get('p')))
                await io.sleep(TX.GAMBLE_GAP)
                r = await io.request('gamble', 'buy', {'i': row['i'], 'w': a.get('w'), 'id': row.get('id')}, ('result',), TX.ANSWER)
                res = (r or {}).get('data') if isinstance(r, dict) else None
                await io.sleep(TX.GAMBLE_GAP)
                again = await io.request('gamble', 'open', {}, ('state',), TX.ANSWER)
                b = (again or {}).get('data') if isinstance(again, dict) else None
                pc = await io.helper('wager piece %d' % int(row.get('id') or 0), 'wager', TX.ANSWER)
                pieces = pc.get('pieces') if isinstance(pc, dict) and isinstance(pc.get('pieces'), list) else None
                for kind, detail in WG.buy_findings(row, a, b, res, pieces):
                    self.wager_find(kind, detail)
                self.wager_texts([(res or {}).get('text')] if isinstance(res, dict) else [])
                ok = isinstance(res, dict) and bool(res.get('ok'))
                any_ok = bool(any_ok) or ok
                if ok:
                    g['pieces'] += 1
                    g['gold'] += int(row.get('p') or 0)
                    m['spent'] = int(m.get('spent') or 0) + int(row.get('p') or 0)
                    WG.count(g['slots'], str(row.get('s')))
                    WG.count(g['why'], why.split(':')[0])
                    rv = res.get('reveal') if isinstance(res.get('reveal'), dict) else {}
                    if rv.get('rn'):
                        WG.count(g['rarities'], str(rv['rn']))
                    left -= int(row.get('p') or 0)
                    bought.add(row.get('s'))
                    self.results.log(self, 'do', 'wager: the Gambler: %s %s for %s gold (%s)' % (rv.get('rn') or '?', row.get('n'), row.get('p'), why))
                if not isinstance(b, dict) or len(bought) >= WG.PIECES_MAX:
                    break
                a = b
            return any_ok
        finally:
            await io.request('gamble', 'close', {}, [], TX.ANSWER)

    # ---------------------------------------------------------------- O813: the Codex and the achievements (tester_codex.py)
    codex = None

    def codex_of(self):
        """what the bot knows of its Codex, Bestiary and achievements; kept over its sessions (the counters only go up)"""
        if self.codex is None:
            self.codex = {'book': CDX.AchBook(), 'beast': CDX.BestiaryWatch(), 'codex_at': None, 'ach_at': None, 'login_at': time.monotonic(),
                          'news': None, 'level_up': False, 'unlocked': False, 'read': [], 'seen_monsters': set(), 'item': None, 'monster': None,
                          'rows_ready': False, 'beast_ready': False, 'counted': False, 'noted': set(), 'entry': None}
        return self.codex

    def codex_stats(self):
        st = self.results.d.get('codex')
        if st is None:
            st = self.results.d['codex'] = CDX.new_stats()
        return st

    def codex_free(self):
        """the bot may open its windows: a walking bot no check, no party check, no keystone scenario and no raid holds"""
        a = getattr(self, 'args', None)
        return bool(self.walking() and self.alive and not self.died and self.name not in PARTY_BUSY and not self.stay
                    and not self.in_raid and not (getattr(a, 'checks', False) and not self.checks_done)
                    and not (getattr(a, 'keystones', False) and not self.keytest_done))

    def codex_finding(self, kind, detail):
        c = self.codex_of()
        key = (kind, str(detail)[:50])
        if key in c['noted']:
            return
        c['noted'].add(key)
        TE.add_finding(self.codex_stats(), kind, getattr(self, 'last_pos', None), detail, self.name)
        self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    def codex_goal(self):
        return self.codex['book'].goal if self.codex is not None else None

    def codex_pt(self):
        """the bot reads its windows in pt-BR when it talks pt-BR (O804's seeded language)"""
        return self.talker_of().lang == 'pt'

    def codex_event(self, name):
        if not self.walking():
            return
        c, now = self.codex_of(), time.monotonic()
        if name == 'level':
            c['book'].level_at.setdefault(int(self.level or 0), now)
            c['level_up'] = True
            c['news'] = c['news'] or 'system'
        elif name == 'death':
            c['book'].own['deaths'] += 1

    def codex_needs(self, now):
        c = self.codex_of()
        return CDX.needs({'free': self.codex_free(), 'fight': self.fighting(), 'now': now, 'since_login': now - c['login_at'],
                          'codex_at': c['codex_at'], 'ach_at': c['ach_at'], 'news': c['news'], 'level_up': c['level_up'],
                          'unlocked': c['unlocked'], 'has_codex': CDX.load_codex() is not None}, self.persona)

    def codex_ext(self, op, msg):
        """the achievements window (state, list chunks, unlock), the Bestiary window (list chunks, kill, entry) and its own kills (the loot
        filter's `kill` names the monster)"""
        ops, data, action = self.args.ops, msg.get('data'), msg.get('action')
        c, st, now = self.codex_of(), self.codex_stats(), time.monotonic()
        if op == ops.get('achievements'):
            book = c['book']
            if action == 'state':
                book.on_state(data)
            elif action == 'list':
                rows = book.on_list(data)
                if rows is not None:
                    c['rows_new'], c['rows_ready'] = rows, True
            elif action == 'unlock' and isinstance(data, dict):
                for kind, detail in book.on_unlock(data, max(0, self.recent_n - 3)):   # its text comes just before the push
                    self.codex_finding(kind, detail)
                st['ach']['earned'] += 1
                c['unlocked'], c['unlock_at'] = True, now
                self.results.log(self, 'codex', 'achievement unlocked: %s' % data.get('name'))
                if self.rng().random() < CDX.LINE_CHANCE and self.talk_party_or('ach_done', 'say', what=str(data.get('name') or '').lower()):
                    st['ach']['said'] += 1
        elif op == ops.get('bestiary'):
            beast = c['beast']
            if action == 'list':
                if beast.on_list(data):
                    c['beast_ready'] = True
            elif action == 'kill':
                n0 = beast.discovered
                for kind, detail in beast.on_push(data, now):
                    self.codex_finding(kind, detail)
                st['bestiary']['kills_seen'] += 1
                if beast.discovered > n0:
                    c['book'].own['bestiary_known'] += beast.discovered - n0
                    st['bestiary']['discovered'] += beast.discovered - n0
            elif action == 'entry' and isinstance(data, dict):
                c['entry'] = data
        elif op == ops.get('lootfilter') and action == 'kill' and isinstance(data, dict) and data.get('m'):
            m = str(data['m'])
            st['bestiary']['own_kills'] += 1
            c['beast'].on_own_kill(m, now)
            if CDX.is_goblin(m):   # the server's goblin_kills: the treasure goblins only, not a Mountain Goblin (O823)
                c['book'].own['goblin_kills'] += 1
            if m.lower() not in c['seen_monsters']:
                c['seen_monsters'].add(m.lower())
                c['news'], c['monster'] = 'monster', m
            items = [i.get('nm') for i in data.get('items') or [] if isinstance(i, dict) and i.get('nm')]
            if items and self.rng().random() < 0.2:
                c['news'], c['item'] = c['news'] or 'item', items[0]

    def codex_tick(self, now):
        """in the guard loop: the Bestiary kills that did not count, the reward texts after an unlock with a reward"""
        if self.codex is None or not self.walking():
            return
        c = self.codex
        for kind, detail in c['beast'].due(now):
            self.codex_finding(kind, detail)
        book = c['book']
        if book.reward_due and now - c.get('unlock_at', now) >= 3.0:
            due, book.reward_due = book.reward_due, []
            for i, name, n0 in due:
                new = min(self.recent_n - n0, len(self.recent))
                texts = list(self.recent[-new:]) if new > 0 else []
                bad = CDX.reward_problems(texts)
                for kind, detail in bad:
                    self.codex_finding(kind, '%s: %s' % (name, detail))
                if not bad and (getattr(self.args, 'ach_defs', None) or {}).get(i, {}).get('reward'):
                    self.codex_stats()['ach']['rewards'] += 1

    def codex_hello(self, lang):
        """the client's language hello (opcode displayScale, i18n.lua): a pt-BR bot reads its windows in pt-BR, English after"""
        op = self.args.ops.get('displayScale')
        if op is not None and self.conn is not None:
            self.conn.send(b'\x32' + bytes([op]) + LT.string(json.dumps({'action': 'hello', 'lang': lang}, separators=(',', ':'))))

    async def codex_bestiary(self, io):
        """the Bestiary list once a session (its rows name the monsters the kills are matched to)"""
        c = self.codex_of()
        if c['beast_ready']:
            return True
        await io.request('bestiary', 'list', {}, [], 4.0)
        return await self.wait_until(lambda: c['beast_ready'], CDX.LIST_WAIT)

    async def do_codex(self, clock):
        """O813: a look in the Codex: entries read by need (a new monster, the item it found, its class, a system), the Bestiary entry of a
        monster of its hunt; the texts and links checked"""
        if not self.codex_free():
            return None
        c, st, rng = self.codex_of(), self.codex_stats(), self.rng()
        c['codex_at'] = time.monotonic()
        news, c['news'] = c['news'], None
        io = CheckIO(self, clock)
        st['codex']['looks'] += 1
        need = {'monster': ('monster', c.get('monster')), 'item': ('item', c.get('item')), 'system': ('system', 'rift')}.get(news)
        if need is None:
            need = rng.choice([('class', self.cls), ('system', rng.choice(sorted(CDX.SYSTEM_TABS))), ('any', None), ('monster', c.get('monster'))])
        data = CDX.load_codex()
        entries = CDX.codex_entries(data) if data else []
        ids = {e['id'] for e in entries}
        keys = CDX.pt_keys(CDX.CLIENT_PT_FILE) if self.codex_pt() else None
        read = 0
        for _ in range(1 + int(rng.random() * CDX.READS_MAX)):
            e = CDX.codex_pick(entries, need, rng, c['read'])
            if e is None:
                break
            c['read'].append((e.get('tab'), e.get('id')))
            del c['read'][:-200]
            read += 1
            CDX.count(st['codex']['tabs'], str(e.get('tab')))
            found = CDX.codex_problems(e, ids) + (CDX.codex_pt_problems(e, keys) if keys is not None else [])
            for kind, detail in found:
                self.codex_finding(kind, detail)
            await asyncio.sleep(TE.human_pause(rng, 1.0, 4.0))   # a person reads the page
            need = ('any', None) if rng.random() < 0.3 else need
        st['codex']['entries'] += read
        CDX.count(st['codex']['by_need'], need[0])
        if c.get('monster') and await self.codex_bestiary(io):
            i = c['beast'].by_name.get(str(c['monster']).lower())
            if i is not None:
                c['entry'] = None
                r = await io.request('bestiary', 'entry', {'id': i}, ['entry'], 5.0)
                e = (r or {}).get('data') if isinstance(r, dict) else None
                st['bestiary']['looks'] += 1
                if isinstance(e, dict):
                    st['bestiary']['entries'] += 1
                    for field in ('name', 'diffName'):
                        b = CDX.broken(e.get(field))
                        if b or (field == 'name' and not e.get(field)):
                            self.codex_finding('a Bestiary entry with a template left in it', '%s: %s %r' % (c['monster'], field, e.get(field)))
                    for row in e.get('loot') or []:
                        nm = row.get('name') if isinstance(row, dict) else None
                        if isinstance(row, dict) and (not nm or CDX.broken(nm)):
                            self.codex_finding('a Bestiary entry that names something missing', '%s: a loot row %s' % (c['monster'], str(row)[:60]))
                            break
                elif r is None:
                    self.codex_finding('a Bestiary entry that does not answer', '%s (id %d): no `entry` in 5 s' % (c['monster'], i))
        if read and rng.random() < 0.15:
            self.talk_party_or('codex_read', 'say', what=str(need[1] or 'o jogo').lower())
        self.results.log(self, 'codex', 'read %d Codex entries (%s %s)' % (read, need[0], need[1] or ''))
        return True

    async def codex_rows(self, io, pt):
        """the achievement list (`get`: state, track, list chunks) -> {id: row} or None; a pt-BR bot asks in pt-BR"""
        c = self.codex_of()
        c['rows_ready'] = False
        if pt:
            self.codex_hello('pt-BR')
            await asyncio.sleep(0.3)
        try:
            await io.request('achievements', 'get', {}, ['state'], 6.0)
            ok = await self.wait_until(lambda: c['rows_ready'], CDX.LIST_WAIT)
        finally:
            if pt:
                self.codex_hello('en')   # the bot's other checks read the English texts
        return c.get('rows_new') if ok else None

    async def do_achieve(self, clock):
        """O813: a look at its achievements: the list against the last and its own counts, a near one to chase (its need scores more), the
        unlocks said in chat, a title it earned worn and read back"""
        if not self.codex_free():
            return None
        c, st, rng, now = self.codex_of(), self.codex_stats(), self.rng(), time.monotonic()
        book = c['book']
        c['ach_at'], c['level_up'], c['unlocked'] = now, False, False
        io = CheckIO(self, clock)
        book.level_at.setdefault(int(self.level or 0), now)
        await self.codex_bestiary(io)   # the kills of its hunts are matched to the Bestiary from now on
        pt = self.codex_pt()   # a pt-BR bot reads its achievements in pt-BR
        rows = await self.codex_rows(io, pt)
        if rows is None:
            return self.failed('achieve', {'err': 'no achievement list'})
        if not c['counted']:
            c['counted'] = True
            st['bots'] += 1
        st['ach']['looks'] += 1
        st['ach']['pt_reads'] += 1 if pt else 0
        prev = book.rows
        st['ach']['progressed'] += sum(1 for i, r in rows.items() if i in prev and (r.get('v') or 0) > (prev[i].get('v') or 0))
        defs = getattr(self.args, 'ach_defs', None) or {}
        pt_map = CDX.pt_keys(os.path.join(getattr(self.args, 'server_dir', None) or CDX.SERVER, CDX.SERVER_PT_FILE)) if pt else None
        for kind, detail in CDX.read_problems(book, rows, defs, time.monotonic(), self.level, pt, pt_map):
            self.codex_finding(kind, detail)
        old = book.goal
        book.goal = CDX.pick_goal(rows, defs, self.persona, rng, old)
        if book.goal and (old is None or old[0] != book.goal[0]):
            CDX.count(st['ach']['goals'], book.goal[1])
            self.results.log(self, 'codex', 'chases the achievement %s (%s/%s) by %s' % (book.goal[1], book.goal[3], book.goal[4], book.goal[2]))
        if book.goal and book.goal[4] and book.goal[3] >= 0.8 * book.goal[4] and rng.random() < 0.3:
            self.talk_party_or('ach_near', 'say', what=str(book.goal[1]).lower())
        if time.monotonic() - book.title_at >= CDX.TITLE_GAP and rng.random() < CDX.TITLE_CHANCE:
            await self.codex_title(io, rng)
        return True

    async def codex_title(self, io, rng):
        """a title it earned worn (`title`), read back from the state's activeTitle"""
        c, st = self.codex_of(), self.codex_stats()
        book = c['book']
        pick = CDX.title_pick(book.state, None, rng, book.title)
        if pick is None:
            return
        book.title_at = time.monotonic()
        n0 = self.recent_n
        await io.request('achievements', 'title', {'title': pick}, [], 4.0)
        await asyncio.sleep(1.0)
        book.state = None
        await io.request('achievements', 'get', {}, ['state'], 6.0)
        new = min(self.recent_n - n0, len(self.recent))
        texts = list(self.recent[-new:]) if new > 0 else []
        found = CDX.title_problems(pick, book.state, texts)
        for kind, detail in found:
            self.codex_finding(kind, detail)
        if found:
            st['titles']['refused'] += 1
            return
        if book.state is not None:
            book.title = pick
            st['titles']['worn'] += 1
            self.talk_party_or('title_on', 'say', what=pick)
            self.results.log(self, 'codex', 'wears the title %s' % pick)

    # ---------------------------------------------------------------- O818: the season pass and the daily rewards (tester_daily.py)
    daily = None

    def daily_of(self):
        """what the bot knows of its daily reward, its tasks and its season pass; the claim day and streak come from the run's state folder"""
        if self.daily is None:
            path = self.daily_book_path()
            if path not in DAILY_BOOKS:
                DAILY_BOOKS[path] = DLY.load_books(path) if path else {}
            self.daily = {'book': dict(DAILY_BOOKS[path].get(self.name) or DLY.new_book()), 'look_at': None, 'look_day': None,
                          'login_at': time.monotonic(), 'kills': 0, 'seen': set(), 'tier_chunks': [], 'tiers': {}, 'tiers_season': None,
                          'prev': None, 'prev_at': 0.0, 'prev_kills': 0, 'board': None, 'bwatch': {}, 'tasks': [], 'probed': False,
                          'twice_day': None, 'noted': set(), 'counted': False, 'static': False}
        return self.daily

    def daily_book_path(self):
        folder = getattr(getattr(self, 'args', None), 'state', '') or ''
        return os.path.join(folder, DLY.BOOK_FILE) if isinstance(folder, str) and folder else ''

    def daily_save(self):
        path = self.daily_book_path()
        books = DAILY_BOOKS.setdefault(path, {})
        books[self.name] = dict(self.daily_of()['book'])
        if path:
            try:
                write_private(path, json.dumps(books, indent=1, sort_keys=True))
            except OSError:
                pass

    def daily_stats(self):
        st = self.results.d.get('daily')
        if st is None:
            st = self.results.d['daily'] = DLY.new_stats()
        return st

    def daily_finding(self, kind, detail):
        c = self.daily_of()
        key = (kind, str(detail)[:50])
        if key in c['noted']:
            return
        c['noted'].add(key)
        TE.add_finding(self.daily_stats(), kind, getattr(self, 'last_pos', None), detail, self.name)
        self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    def daily_task(self):
        return self.daily['tasks'] if self.daily is not None else None

    def daily_needs(self, now):
        c = self.daily_of()
        return DLY.needs({'free': self.codex_free(), 'fight': self.fighting(), 'now': now, 'now_ts': time.time(), 'since_login': now - c['login_at'],
                          'look_at': c['look_at'], 'look_day': c['look_day'], 'level': self.level}, self.persona)

    def daily_ext(self, op, msg):
        """the tier rows of the pass (`tiers` chunks), the bounty progress pushes and its own kills (the loot filter's `kill` names the monster)"""
        ops, data, action = self.args.ops, msg.get('data'), msg.get('action')
        if not isinstance(data, dict):
            return
        c = self.daily_of()   # its kills count from the login on (a bounty of a monster it kills)
        if op == ops.get('seasonPass') and action == 'tiers':
            c['tier_chunks'].append(data)
        elif op == ops.get('bounty') and action == 'progress' and data.get('state') == 'done' and data.get('key') in c['bwatch']:
            c['bwatch'].pop(data['key'], None)
            self.daily_stats()['tasks']['bounties_done'] += 1
        elif op == ops.get('lootfilter') and action == 'kill' and data.get('m'):
            m = str(data['m']).lower()
            c['kills'] += 1
            c['seen'].add(m)
            for w in c['bwatch'].values():
                if w['name'] == m:
                    w['kills'] += 1

    async def do_daily(self, clock):
        """O818: the daily reward claimed in its window, the season pass read, claimed and held to the config, the bounty board read and a contract
        of a monster of its hunt taken; the tasks of the day picked by level and personality (their need scores more)"""
        if not self.codex_free():
            return None
        c, st, rng = self.daily_of(), self.daily_stats(), self.rng()
        now, ts = time.monotonic(), time.time()
        c['look_at'], c['look_day'] = now, DLY.day_key(ts)
        if not c['counted']:
            c['counted'] = True
            st['bots'] += 1
        sdir = getattr(self.args, 'server_dir', None) or DLY.SERVER
        if not c['static']:   # once a bot: the server texts this module reads and the challenge texts must have their pt-BR
            c['static'] = True
            for kind, detail in DLY.missing_pt(sdir, DLY.load_pass(sdir)):
                self.daily_finding(kind, detail)
        io = CheckIO(self, clock)
        pt = self.codex_pt()
        pmap = DLY.pt_map(sdir) if pt else None
        if pt:
            self.codex_hello('pt-BR')
            await asyncio.sleep(0.3)
        try:
            ok = await self.daily_reward(io, ts, pt, pmap, sdir)
            await self.daily_pass(io, ts, pt, pmap, sdir)
            await self.daily_bounty(io, ts, sdir)
        finally:
            if pt:
                self.codex_hello('en')   # the bot's other checks read the English texts
        old = c['tasks'][0][0] if c['tasks'] else None
        c['tasks'] = DLY.pick_tasks(c['prev'], self.persona, self.level, rng, has_bounty=bool(c['board']), cfg=DLY.load_pass(sdir))
        if c['tasks'] and c['tasks'][0][0] != old:
            DLY.count(st['tasks']['chased'], c['tasks'][0][0])
            self.results.log(self, 'daily', 'chases the %s' % DLY.task_words(c['tasks']))
        return ok

    def daily_texts(self, n0):
        new = min(self.recent_n - n0, len(self.recent))
        return list(self.recent[-new:]) if new > 0 else []

    async def daily_reward(self, io, ts, pt, pmap, sdir):
        c, st = self.daily_of(), self.daily_stats()
        cfg = DLY.load_daily(sdir) or {}
        today = DLY.day_key(ts)
        probe = await io.helper('daily state', 'daily', TX.ANSWER)   # the server's own day key (`!tester daily`, read only)
        if isinstance(probe, dict) and probe.get('today') and min(DLY.to_midnight(ts), 86400 - DLY.to_midnight(ts)) > DLY.RESET_SLACK:
            if int(probe['today']) != today:
                self.daily_finding('a reset at the wrong time', "the server's day is %s, Brasilia's %s" % (probe['today'], today))
        reply = await io.request('daily', 'open', {}, ['OpenDailyWindow'], TX.ANSWER)
        v = DLY.window_view((reply or {}).get('data') if isinstance(reply, dict) else None)
        if v is None:
            return self.failed('daily', {'err': 'no daily window'})
        st['daily']['looks'] += 1
        for kind, detail in DLY.window_problems(v, c['book'], today, ts, cfg):
            self.daily_finding(kind, detail)
        if v['taken']:
            st['daily']['taken'] += 1
            if not c['book'].get('last'):   # its first look: the window's streak is what it remembers from now on
                c['book'] = dict(DLY.book_after_claim(c['book'], today, v['streak'], v['slot']), claims=int(c['book'].get('claims') or 0))
                self.daily_save()
            if c['twice_day'] != today:   # once a day: the window's claim again (a person clicks twice): nothing may come
                c['twice_day'] = today
                st['daily']['twice_probes'] += 1
                n0 = self.recent_n
                await io.request('daily', 'calim', DLY.claim_value(v['slot']), ['OpenDailyWindow'], TX.ANSWER)
                await asyncio.sleep(1.0)
                for kind, detail in DLY.twice_problems(self.daily_texts(n0), pmap):
                    self.daily_finding(kind, detail)
        else:
            n0 = self.recent_n
            again = await io.request('daily', 'calim', DLY.claim_value(v['slot']), ['OpenDailyWindow'], TX.ANSWER)
            await asyncio.sleep(1.0)
            after = DLY.window_view((again or {}).get('data') if isinstance(again, dict) else None)
            if after is None or not after['taken']:
                reopen = await io.request('daily', 'open', {}, ['OpenDailyWindow'], TX.ANSWER)
                after = DLY.window_view((reopen or {}).get('data') if isinstance(reopen, dict) else None) or after
            found, paid = DLY.claim_problems(v, after, self.daily_texts(n0), cfg, pt, pmap)
            for kind, detail in found:
                self.daily_finding(kind, detail)
            if paid:
                st['daily']['claims'] += 1
                c['book'] = DLY.book_after_claim(c['book'], today, after['streak'], after['slot'])
                self.daily_save()
                DLY.count(st['daily']['streaks'], str(after['streak']))
                st['daily']['streak_max'] = max(st['daily']['streak_max'], after['streak'])
                self.results.log(self, 'daily', 'claimed day %d, streak %d' % (v['slot'], after['streak']))
                if self.rng().random() < 0.3:
                    self.talk_party_or('daily_claim', 'say', what=str(after['streak']))
            else:
                st['daily']['refused'] += 1
        await io.request('daily', 'closed', {}, [], 1.0)   # the window closed: the next login window may open
        return True

    async def daily_pass(self, io, ts, pt, pmap, sdir):
        c, st = self.daily_of(), self.daily_stats()
        cfg = DLY.load_pass(sdir)
        if cfg is None:
            return
        if int(self.level or 0) < cfg['minLevel']:
            st['pass']['below_level'] += 1
            return
        reply = await io.request('seasonPass', 'open', {}, ['state'], TX.ANSWER)
        a = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(a, dict) or not (a.get('season') or {}).get('id'):
            st['pass']['no_season'] += 1
            return
        now = time.monotonic()
        st['pass']['looks'] += 1
        for kind, detail in DLY.pass_problems(a, cfg, ts, pt, pmap):
            self.daily_finding(kind, detail)
        prev = c['prev']
        if prev is not None:
            own = {'kills': c['kills'] - c['prev_kills'], 'age': now - c['prev_at']}
            for kind, detail in DLY.progress_problems(prev, a, cfg, own, now):
                self.daily_finding(kind, detail)
            if (prev.get('season') or {}).get('id') == a['season']['id']:
                st['pass']['xp_gained'] += max(0, int(a.get('xp') or 0) - int(prev.get('xp') or 0))
                up = int(a.get('tier') or 0) - int(prev.get('tier') or 0)
                if up > 0:
                    st['pass']['level_ups'] += up
                    self.talk_party_or('pass_tier', 'say', what=str(a.get('tier')))
                r0 = DLY.challenge_rows(prev)
                for k, r in DLY.challenge_rows(a).items():
                    if r.get('done') and k in r0 and not r0[k].get('done'):
                        st['tasks']['done'] += 1
                        st['tasks']['counted_own'] += 1 if (cfg['challenges'].get(k) or {}).get('stat') == 'kill' else 0
                        self.results.log(self, 'daily', 'challenge done: %s' % r.get('text'))
                        if self.rng().random() < 0.4:
                            self.talk_party_or('task_done', 'say', what=str(r.get('text') or k).lower())
        if c['tiers_season'] != a['season']['id']:   # the tier rows once a season: what each claim must give
            c['tier_chunks'] = []
            await io.request('seasonPass', 'tiers', {'season': a['season']['id']}, ['tiers'], TX.ANSWER)
            await self.wait_until(lambda: any(int(ch.get('last') or 0) >= int(ch.get('total') or 0) for ch in c['tier_chunks']), 3.0)
            c['tiers'], c['tiers_season'] = DLY.tier_rows(c['tier_chunks']), a['season']['id']
        b = a
        if DLY.claimable(a, 0) or DLY.claimable(a, 1):
            n0 = self.recent_n
            await io.request('seasonPass', 'claimAll', {}, ['state'], TX.ANSWER)
            await asyncio.sleep(1.0)
            again = await io.request('seasonPass', 'open', {}, ['state'], TX.ANSWER)
            b = (again or {}).get('data') if isinstance(again, dict) else None
            texts = self.daily_texts(n0)
            st['pass']['claims'] += 1
            for track, key in ((0, 'tiers_claimed'), (1, 'premium_claimed')):
                found, got = DLY.pass_claim_problems(a, b, texts, c['tiers'], pt, pmap, track)
                for kind, detail in found:
                    self.daily_finding(kind, detail)
                st['pass'][key] += len(got)
            if not isinstance(b, dict):
                b = a
        reached = int(b.get('tier') or 0)
        if DLY.PREMIUM_PROBE and not b.get('premium') and reached >= 1 and not c['probed']:
            c['probed'] = True   # once a session: the premium reward of a reached tier, without the premium track, must be refused
            st['pass']['premium_probes'] += 1
            tier = 1 + self.rng().randrange(reached)
            again = await io.request('seasonPass', 'claim', {'tier': tier, 'track': 1}, ['state'], TX.ANSWER)
            after = (again or {}).get('data') if isinstance(again, dict) else None
            for kind, detail in DLY.premium_probe_problems(b, after, tier):
                self.daily_finding(kind, detail)
        DLY.count(st['pass']['tiers'], str(reached))
        c['prev'], c['prev_at'], c['prev_kills'] = b, now, c['kills']

    async def daily_bounty(self, io, ts, sdir):
        c, st = self.daily_of(), self.daily_stats()
        reply = await io.request('bounty', 'open', {}, ['board'], TX.ANSWER)
        board = (reply or {}).get('data') if isinstance(reply, dict) else None
        if not isinstance(board, dict):
            return
        now = time.monotonic()
        keys = {x['key']: x for x in DLY.board_contracts(board)}
        for key in list(c['bwatch']):   # a contract of an earlier day is gone with the roll; a finished one is counted
            x = keys.get(key)
            if x is None:
                c['bwatch'].pop(key, None)
            elif x.get('state') == 'done':
                c['bwatch'].pop(key, None)
                st['tasks']['bounties_done'] += 1
        for kind, detail in DLY.bounty_problems(board, c['bwatch'], now, ts, DLY.load_bounty(sdir)['rollHour']):
            self.daily_finding(kind, detail)
        c['board'] = board
        pick = DLY.pick_bounty(board, c['seen'], self.persona, self.level, self.rng())
        if pick is None:
            return
        again = await io.request('bounty', 'accept', {'key': pick['key']}, ['board'], TX.ANSWER)
        after = (again or {}).get('data') if isinstance(again, dict) else None
        took = next((x for x in DLY.board_contracts(after) if x['key'] == pick['key'] and x.get('state') == 'active'), None) if after else None
        if took is not None:
            c['bwatch'][pick['key']] = {'name': str(pick.get('name') or '').lower(), 'kills': 0, 'at': now}
            st['tasks']['bounties_taken'] += 1
            c['board'] = after
            self.results.log(self, 'daily', 'took the bounty %s x%s' % (pick.get('name'), pick.get('count')))


    # ---------------------------------------------------------------- O817: the events and the invasions (tester_events.py)
    events = None

    def event_of(self):
        """what the bot heard of the events and plays now; kept over its sessions"""
        if self.events is None:
            self.events = {'pending': None, 'cur': None, 'playing': False, 'kills': 0, 'rewards': [], 'weekly_at': None,
                           'login_at': time.monotonic(), 'counted': False, 'noted': set(), 'decided': {}}
        return self.events

    def event_stats(self):
        st = self.results.d.get('events')
        if st is None:
            st = self.results.d['events'] = EV.new_stats()
            st['pt_gaps'] = EV.pt_gaps(getattr(self.args, 'events_pt', None) or {})
        return st

    def event_finding(self, kind, detail):
        e = self.event_of()
        key = (kind, str(detail)[:50])
        if key in e['noted']:
            return
        e['noted'].add(key)
        TE.add_finding(self.event_stats(), kind, getattr(self, 'last_pos', None), detail, self.name)
        self.results.log(self, 'FINDING', '%s: %s' % (kind, detail))

    def event_cfg(self):
        return getattr(self.args, 'events_cfg', None) or {}

    def event_heard(self, text, kind, via):
        """a line of the server: an event line: counted, its text and schedule
        checked, the event pending for the bot's decision, the waves and the end of the one it plays, a reward line"""
        e = self.event_of()
        h = EV.hear(text, getattr(self.args, 'events_pt', None))
        if h is None:
            return
        st, now = self.event_stats(), time.monotonic()
        key = EV.note_heard(st, h, via, time.time(), self.name)
        for k, d in EV.text_problems(text, h):
            self.event_finding(k, d)
        f, k, ph = EV.facts(h), h['kind'], h['phase']
        row = st['events'].get(key) or {}
        if ph in ('start', 'open') and k in ('invasion', 'worldboss', 'xmas', 'harvest', 'minievent') and row.get('bots') == 1:
            bad = EV.schedule_problem(k, time.time(), self.event_cfg())   # the first bot that hears it checks the clock
            if bad:
                self.event_finding(*bad)
        if ph == 'reward':
            if via == 'text':   # the toast repeats the line
                e['rewards'].append(text)
                if not e['playing']:
                    for kk, d in EV.reward_problems(k, [text]):
                        self.event_finding(kk, d)
            return
        if ph == 'refused':
            EV.skip(st, k, 'turned back by the server: %s' % text[:60])
            return
        cur, pend = e['cur'], e['pending']
        if cur and cur.get('kind') == k and ph == 'wave':
            cur['wave'], cur['waves'] = f.get('wave'), f.get('waves')
        if ph in ('end', 'cancel', 'close'):
            if pend and (pend.get('kind') == k or (k == 'worldevent' and pend.get('kind') in ('storm', 'golden', 'merchant')
                                                   and pend.get('area') == f.get('area'))):
                e['pending'] = None
                EV.skip(st, pend['kind'], 'over before the bot was free')
            return
        if ph in ('warn', 'start', 'open') and k != 'worldevent' and not (cur and cur.get('kind') == k) \
                and not (pend and pend.get('kind') == k):
            e['pending'] = {'kind': k, 'phase': ph, 'area': f.get('area'), 'heard_at': now, 'sub': f.get('sub'),
                            'at': now + 60.0 * (f.get('minutes') or 0) if ph == 'warn' else now}

    def event_ext(self, op, msg):
        """the toasts of the notification opcode, the invasion HUD and its end, the upcoming events window, its kills at an event"""
        ops, data, action = self.args.ops, msg.get('data'), msg.get('action')
        e = self.event_of()
        if op == ops.get('notifications') and action in ('invasion', 'worldevent') and msg.get('message'):
            self.event_heard(str(msg['message']), None, 'toast')
        elif op == ops.get('invasion') and isinstance(data, dict):
            if action == 'hud':
                cur = e['cur']
                if cur and cur.get('kind') == 'invasion':
                    cur['wave'], cur['waves'] = data.get('wave'), data.get('waves')
                elif not e['pending'] and data.get('phase') == 'running' and data.get('area') and not e.get('hud_seen'):
                    e['hud_seen'] = True   # the HUD of a running invasion the bot heard no line of (it logged in during it)
                    EV.count(self.event_stats()['heard_by'], 'hud')
                    e['pending'] = {'kind': 'invasion', 'phase': 'start', 'area': data.get('area'), 'heard_at': time.monotonic(),
                                    'at': time.monotonic()}
            elif action == 'end':
                e['hud_seen'] = False
        elif op == ops.get('lootfilter') and action == 'kill' and e['playing']:
            e['kills'] += 1

    def event_needs(self, now):
        e = self.event_of()
        return EV.needs({'free': self.codex_free(), 'fight': self.fighting(), 'now': now, 'pending': e['pending'],
                         'since_login': now - e['login_at'], 'weekly_at': e['weekly_at']}, self.persona)

    def event_bot(self, kind):
        """the bot as tester_events.decide reads it: level, personality, what keeps it, its party and whether its leader went"""
        busy = None
        if self.grun is not None or self.name in self.group_hub().held:
            busy = 'in a group run'
        elif self.name in PARTY_BUSY:
            busy = 'held by a party check'
        elif self.thub().deal_of(self.name) is not None:
            busy = 'a trade in progress'
        party = None
        g = self.group()
        if g is not None:
            lead = self.hub().bots().get(g.leader)
            went = ((getattr(lead, 'events', None) or {}).get('decided') or {}).get(kind)
            party = {'leader': g.leader == self.name, 'leader_in': None if went is None else went == 'join'}
        return {'level': int(self.level or 0), 'mix': (self.persona or {}).get('mix') or {}, 'busy': busy, 'party': party}

    async def event_closed(self):
        a = await self.helper_says('closed', 'closed', TX.ANSWER)
        return bool(isinstance(a, dict) and a.get('on'))

    async def do_event(self, clock):
        """O817: an event the bot heard: its decision by level, personality, its party and the players there; an invasion played on foot,
        the testers' own goblin in closed mode, the reason it stays out of the others"""
        if not self.codex_free():
            return None
        e, st, rng, cfg = self.event_of(), self.event_stats(), self.rng(), self.event_cfg()
        ev, e['pending'] = e['pending'], None
        if not ev:
            return None
        if not e['counted']:
            e['counted'] = True
            st['bots'] += 1
        kind = ev['kind']
        info = {'kind': kind, 'closed': False, 'running': True}
        a, area = None, None
        if kind in ('invasion', 'goblin', 'minievent'):
            info['closed'] = await self.event_closed()
        if kind == 'minievent':   # O829: the kind from the line, its level from minievents_config.lua
            mc = cfg.get('minievent') or {}
            info.update(sub=ev.get('sub'), min_level=mc.get('ffaLevel', 150) if ev.get('sub') == 'ffa' else mc.get('minLevel', 20))
        if kind == 'invasion':
            a = await self.helper_says('invasion state', 'invasion', TX.ANSWER)
            if not isinstance(a, dict) or a.get('err'):
                EV.skip(st, kind, 'no answer to !tester invasion (old helper file)')
                return None
            ar = a.get('area') or {}
            area = EV.area_of(cfg, ar.get('name') or ev.get('area'))
            info.update(area_level=ar.get('level') or (area or {}).get('level'), min_level=(cfg.get('invasion') or {}).get('minLevel', 0),
                        players=a.get('players'), running=bool(a.get('running')))
        elif kind == 'worldboss':
            info['min_level'] = (cfg.get('worldboss') or {}).get('minLevel', 0)
        elif kind in ('storm', 'golden'):
            area = EV.area_of(cfg, ev.get('area'))
            p = getattr(self, 'last_pos', None)
            info['in_area'] = bool(area and p and p[2] == area['z'] and area['x1'] <= p[0] <= area['x2'] and area['y1'] <= p[1] <= area['y2'])
        verdict, why = EV.decide(info, self.event_bot(kind), rng)
        e['decided'][kind] = verdict
        self.results.log(self, 'event', '%s: %s (%s)' % (EV.LABELS.get(kind, kind), verdict, why))
        if verdict == 'back':
            st['stepped_back'] += 1
            EV.skip(st, kind, 'stepped back: real players at the event')
            return True
        if verdict == 'skip':
            EV.skip(st, kind, why)
            return True
        EV.count(st['joined'], kind)
        if kind == 'minievent':   # O829 (closed mode): it joins as a player does, by the HUD's Join; it plays on with its own loop
            self.conn.send(b'\x32' + bytes([self.args.ops.get('invasion') or 251])
                           + LT.string(json.dumps({'action': 'minijoin', 'data': {}})))
            return True
        if kind == 'invasion':
            return await self.event_invasion(CheckIO(self, clock), a, area, clock)
        if kind == 'goblin':   # closed mode: the testers' own goblin (`!tester goblin spawn`, TEST ONLY, O650)
            e['cur'] = {'kind': 'goblin', 'state': 'the chase'}
            try:
                res = await TX.check_goblin_walk(CheckIO(self, clock), self.name, self.cls, self.level)
            finally:
                e['cur'] = None
            st['goblin']['played'] += 1
            EV.count(st['goblin']['results'], str(getattr(res, 'status', 'none')))
            self.want_back, self.hunt_since = True, None
            return True
        return True   # a world event where it hunts: it hunts on

    async def event_invasion(self, io, a, area, clock):
        """an invasion on foot: the area's breach point by the engine path (from the temple when that fails), the checks' chase loop with
        its own rotation and the retreat rule, until the end or its budget; the waves, kills, deaths, time, the cancel rule and the reward"""
        e, st, rng, cfg = self.event_of(), self.event_stats(), self.rng(), self.event_cfg()
        inv = st['invasion']
        name = (a.get('area') or {}).get('name') or (area or {}).get('name') or '?'
        e['cur'] = {'kind': 'invasion', 'area': name, 'wave': a.get('wave'), 'waves': a.get('waves'), 'state': 'on the way'}
        self.live_goal('event', 'an invasion of its band: on foot to %s' % name)
        target = a.get('target') or (area or {}).get('target')
        try:
            if not (a.get('area') or {}).get('inArea') and isinstance(target, dict):
                where = 'pos %d %d %d' % (target['x'], target['y'], target.get('z', 7))
                how = await self.walk_to(where, clock)
                if how != 'foot' and 'no path' in how and await self.go_town(clock, 'the invasion of %s: the way from the temple' % name):
                    how = await self.walk_to(where, clock)
                if how != 'foot' and 'no path' in how:
                    inv['unreachable'] += 1
                    self.event_finding('an event announced and not reachable', 'the invasion of %s: no path from the temple to %s (%s)' % (
                        name, where[4:], how))
                    return False
            watch = EV.InvasionWatch(area, cfg, time.monotonic())
            r = {'name': self.name, 'lead': True, 'walker': TX.RaidWalker(), 'inside': False}
            trace = TX.new_trace(a, [], cancelled=0)
            e['playing'], kills0, deaths0, e['rewards'] = True, e['kills'], len(self.deaths_at), []
            e['cur']['state'] = 'the fight'
            self.talk_party_or('event_go', 'say', what=name)

            def look(s, t):
                done = watch.see(s, time.monotonic())
                t['cancelled'] = max(0, watch.cancelled)   # the hits cancelled at this invasion (the count is kept over the login)
                if isinstance(s.get('wave'), int):
                    e['cur']['wave'], e['cur']['waves'] = s['wave'], s.get('waves')
                return done
            t0 = time.monotonic()
            io.raid_mode([self.name], True, keep_flee=True)
            try:
                await TX.chase_play(io, r, trace, {'cmd': 'invasion', 'budget': EV.budget((self.persona or {}).get('mix'), rng), 'look': look})
            finally:
                io.raid_mode([self.name], False)
            if watch.ended:
                await asyncio.sleep(EV.REWARD_WAIT)   # the end's reward lines
            e['playing'] = False
            status, text = TX.invasion_walk_verdict(trace)
            if status == TX.FAIL and not trace.get('faults'):
                self.event_finding('a tester hit landed at a players\' event', text)
            for k, d in watch.findings + EV.reward_problems('invasion', e['rewards']):
                self.event_finding(k, d)
            if watch.ended and not e['rewards']:
                st['rewards']['none_due'] += 1
            st['rewards']['got'] += len(e['rewards'])
            inv['played'] += 1
            inv['waves'] += len(watch.seen_waves)
            inv['kills'] += e['kills'] - kills0
            inv['cancelled'] += max(0, watch.cancelled)
            inv['deaths'] += len(self.deaths_at) - deaths0
            inv['secs'] += int(time.monotonic() - t0)
            self.results.log(self, 'event', 'invasion of %s: %d wave(s) seen, %d kill(s), %d hit(s) cancelled, %d s%s' % (
                name, len(watch.seen_waves), e['kills'] - kills0, watch.cancelled, time.monotonic() - t0, ', it ended' if watch.ended else ''))
            if watch.ended:
                self.talk_party_or('event_done', 'say', what=name)
            return True
        finally:
            e['playing'], e['cur'] = False, None
            self.want_back, self.hunt_since = True, None   # the walk back to a hunt is the `back` need

    async def do_weekly(self, clock):
        """O817: the weekly windows a person looks at: the weekly chest (a tester is credited nothing), the weekly class board (no tester on
        it), the upcoming events; each reset time against its rule
        (Brasilia time); now and then the Weekly Challenge through the closed check's own play"""
        if not self.codex_free():
            return None
        e, st, rng, cfg = self.event_of(), self.event_stats(), self.rng(), self.event_cfg()
        e['weekly_at'] = time.monotonic()
        if not e['counted']:
            e['counted'] = True
            st['bots'] += 1
        wk = st['weekly']
        wk['looks'] += 1
        io = CheckIO(self, clock)
        hours = cfg.get('resetHour') or {}
        found = []
        got = await io.request('weeklyChest', 'open', {}, ['state'], EV.WINDOW_WAIT)
        await io.request('weeklyChest', 'close', {}, [], 1.0)
        if isinstance(got, dict) and isinstance(got.get('data'), dict):
            wk['chest'] += 1
            v = got['data']
            found += EV.chest_problems(v)
            found += [x for x in [EV.reset_problem('the weekly chest', v.get('endsIn'), time.time(), hours.get('chest', 6), weekly=True)] if x]
        got = await io.request('leaderboard', 'get', {'board': 'weekly_xp'}, ['board'], EV.WINDOW_WAIT)
        if isinstance(got, dict) and isinstance(got.get('data'), dict):
            wk['board'] += 1
            b = got['data']
            found += EV.board_problems(b, self.name)
            found += [x for x in [EV.reset_problem('the weekly class board', b.get('resetIn'), time.time(), hours.get('board', 6), weekly=True)] if x]
        got = await io.request('invasion', 'calendar', {'open': False}, ['calendar'], EV.WINDOW_WAIT)
        if isinstance(got, dict) and isinstance(got.get('data'), dict):
            EV.count(st['heard_by'], 'calendar')
            for row in got['data'].get('list') or []:
                if isinstance(row, dict) and row.get('kind') == 'invasion' and isinstance(row.get('at'), int) and row.get('when') != 'now':
                    bad = EV.schedule_problem('invasion', row['at'], cfg)
                    if bad:
                        found.append((bad[0], 'the events window: ' + bad[1]))
        for k, d in found:
            self.event_finding(k, d)
        if not e.get('challenge_done') and rng.random() < EV.CHALLENGE_CHANCE:   # the Weekly Challenge, once a run, by the closed check's play (O651)
            e['challenge_done'] = True
            e['cur'] = {'kind': 'weekly', 'area': 'the Weekly Challenge', 'state': 'the run'}
            try:
                res = await TX.check_weekly_challenge(io, self.name, self.cls, self.level)
            finally:
                e['cur'] = None
            status = str(getattr(res, 'status', 'none'))
            EV.count(wk['challenge'], status)
            if status == TX.FAIL:
                self.event_finding('a tester listed on a public board', 'the Weekly Challenge: %s' % str(getattr(res, 'text', ''))[:90])
            self.want_back, self.hunt_since = True, None
        return True

    # ---------------------------------------------------------------- O815: the Character Bazaar and the market deeper (tester_auction.py)
    ac_live = None   # the auction or market step in words, for the staff map (BL.decision_view auction=)

    def ahub(self):
        return auction_hub(self.results)

    def auction_state(self, now):
        """the facts tester_auction.needs weighs: walking runs only, closed test mode on, never a bot a check or a party run holds"""
        h = self.ahub()
        st = {'on': self.walking() and bool(self.market_on()) and (self.level or 0) >= int(h.market.get('min_level') or 8),
              'busy': self.name in PARTY_BUSY or bool(self.stay) or self.fighting(), 'in_town': self.hunt_since is None}
        if not st['on'] or st['busy']:
            return st
        if h.ring_failed is None and h.auction_due(now) and (not h.ring or self.name in h.ring):
            st['ring_open'] = True
        st['market_due'] = h.market_due(self.name, now)
        return st

    def auction_note(self, text):
        self.ac_live = text
        self.live_set(now=text)
        self.results.log(self, 'auction', text)

    async def bz(self, path, site, req):
        """one request to the bots' door to the bazaar (php CLI), off the event loop"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, bazaar_call, path, site, getattr(self.args, 'server_dir', '') or '', req)

    async def auction_probe(self, account, password, name, k, enter=True):
        return await ProbeBot(k, self.args, self.n, account, password, name).probe(enter)

    async def do_auction(self, clock):
        """O815: the Character Bazaar (a ring of throwaway tester accounts, a spare character listed and bid on, the settle) or one step of
        the market deeper (an undercut war, a buy order filled by another bot, expiry, cancel and relist, a coin offer). -> True / False /
        None (not judged)"""
        if not self.walking() or self.name in PARTY_BUSY or self.stay:
            return None
        h, now = self.ahub(), time.monotonic()
        closed = bool(self.market_on())
        h.stats['closed'] = closed if h.stats.get('closed') is not False else False
        if not closed:
            return None
        if h.ring_failed is None and h.auction_due(now) and (not h.ring or self.name in h.ring):
            return await self.auction_bazaar()
        step = h.market_due(self.name, now)
        if step is None:
            return None
        h.market_done(self.name, now)
        return await self.auction_market(clock, step)

    # -- the bazaar
    async def auction_bazaar(self):
        h = self.ahub()
        if h.rules.get('enabled') is False:
            # O868: characters are not sold, the bazaar is closed (bazaar_config.lua enabled = false): no ring, no listing
            why = 'the Character Bazaar is closed (bazaar_config.lua enabled = false, O868)'
            h.stats['site'], h.stats['site_why'] = False, why
            h.ring_failed = why
            return None
        site = getattr(self.args, 'site', '') or ''
        path, why = bazaar_cli(site)
        if path is None:
            h.stats['site'], h.stats['site_why'] = False, why
            h.ring_failed = why
            return None
        h.stats['site'] = True
        h.busy = self.name
        h.auction_at = time.monotonic()
        try:
            if not h.ring and not await self.auction_ring():
                return None
            return await self.auction_run(path, site)
        finally:
            h.busy = None
            self.ac_live = None

    async def auction_ring(self):
        """the ring: RING free walking bots, each with a throwaway tester account of its own and one spare character on it (the state first,
        as setup: a cleanup after a crash finds them by name), then each spare's first login"""
        h, b = self.ahub(), self.ahub().stats['bazaar']
        bots = self.hub().bots()
        names = TA.pick_ring([(n, (o.persona or {}).get('main') or '', o.social_free()) for n, o in bots.items()])
        if not names:
            TA.count(b['held'], 'fewer than %d free walking bots for the ring' % TA.RING)
            return False
        loop = asyncio.get_running_loop()
        taken = await loop.run_in_executor(None, sql_rows_try, ["SELECT `name` FROM `players` WHERE `name` LIKE 'Tester %';"])
        if taken is None:
            h.ring_failed = h.stats['ring_why'] = 'the database did not answer the name list'
            return False
        try:
            entries = spare_entries(TA.spare_names([r[0] for r in taken if r], len(names)), [bots[n].cls for n in names], self.args.server_dir)
        except OSError as e:
            entries = []
            h.stats['ring_why'] = 'vocations.xml or chaos_poi.lua not read: %s' % e
        if len(entries) != len(names):
            h.ring_failed = h.stats.get('ring_why') or 'no spare characters (class or temple missing)'
            return False
        stt = load_state(self.args.state)
        stt.setdefault('spares', []).extend({'account': e['account'], 'password': e['password'], 'name': e['name']} for e in entries)
        save_state(self.args.state, stt)
        stmts = spare_statements(entries, int(getattr(self.args, 'hash_iterations', 0) or 120000))
        if not await loop.run_in_executor(None, sql_try, stmts):
            h.ring_failed = h.stats['ring_why'] = 'the spare characters were not written'
            return False
        for n, e in zip(names, entries):
            h.ring[n] = {'account': e['account'], 'password': e['password'], 'spare': e['name']}
            h.owner[e['name']] = e['account']
        b['spares'] += len(entries)
        h.ring_at = time.monotonic()
        h.stats['ring_why'] = '%s, spares %s' % (', '.join(names), ', '.join(e['name'] for e in entries))
        for k, e in enumerate(entries):   # a player's first login: the beta's starter coins come to the account then (while the beta is on)
            p = await self.auction_probe(e['account'], e['password'], e['name'], k)
            TA.count(b['logins'], 'first login: ' + p['result'])
            b['first_logins'] += 1 if p['result'] == 'in' else 0
        await asyncio.sleep(TA.OFFLINE_WAIT / 2)
        return True

    async def auction_offline(self, path, site, spare):
        end = time.monotonic() + TA.OFFLINE_WAIT
        while time.monotonic() < end:
            s = await self.bz(path, site, {'action': 'state', 'players': [spare]})
            if s.get('ok') and not ((s.get('players') or {}).get(spare) or {}).get('online'):
                return True
            await asyncio.sleep(1.0)
        return False

    async def auction_run(self, path, site):
        """one auction: list, the lock, a bid under the minimum, the war, the test end, a late bid, the settle twice, the coins, the
        character's account"""
        h = self.ahub()
        b, R, rng = h.stats['bazaar'], h.rules, self.rng()
        k = h.auctions
        h.auctions += 1
        names = sorted(h.ring)
        holders = set(h.owner.values())
        sellers = [n for n in names if h.ring[n]['account'] in holders]
        if not sellers:
            TA.count(b['held'], 'no ring account holds a spare')
            return None
        seller = sellers[k % len(sellers)]
        sacc = h.ring[seller]['account']
        spare = sorted(s for s, acc in h.owner.items() if acc == sacc)[0]
        bidders = [n for n in names if n != seller]
        baccs = [h.ring[n]['account'] for n in bidders]
        accs = [h.ring[n]['account'] for n in names]
        pw = {h.ring[n]['account']: h.ring[n]['password'] for n in names}
        bots = self.hub().bots()

        def persona(n):
            return getattr(bots.get(n), 'persona', None)
        self.live_set(goal='Bazaar and auctions', why='the Character Bazaar: %s lists %s, %s bid' % (seller, spare, ' and '.join(bidders)),
                      plan=['List the spare', 'A login of it (the lock)', 'Bids of the others', 'End it (closed test mode)', 'Settle',
                            'Logins of the seller and the buyer'])
        await self.auction_offline(path, site, spare)
        s0 = await self.bz(path, site, {'action': 'state', 'accounts': accs, 'players': [spare]})
        if not s0.get('ok'):
            TA.count(b['held'], 'state: %s' % str(s0.get('refused') or s0.get('error'))[:50])
            return False
        start = s0.get('coins') or {}
        plan = TA.listing_plan(persona(seller), rng, R)
        r = await self.bz(path, site, {'action': 'list', 'seller': sacc, 'player': spare, 'min': plan['min'], 'buyout': 0, 'days': plan['days']})
        if not r.get('ok'):
            TA.count(b['held'], 'list refused: %s' % str(r.get('text') or r.get('refused') or r.get('error'))[:50])
            return False
        lid = r.get('id')
        b['listed'] += 1
        self.auction_note('%s listed %s (listing %s, minimum %d coins)' % (seller, spare, lid, plan['min']))
        s1 = await self.bz(path, site, {'action': 'state', 'listing': lid})
        f = TA.public_finding(dict(s1, id=lid)) if s1.get('ok') else None
        if f:
            h.finding('a tester listing on the public page', seller, f)
        p = await self.auction_probe(sacc, pw[sacc], spare, 0)   # the lock: the listed character must not enter the game
        b['lock_checks'] += 1
        TA.count(b['logins'], 'listed: ' + p['result'])
        f = TA.lock_finding(p)
        if f:
            h.finding('the bazaar lock not held', seller, f)
            await self.auction_offline(path, site, spare)
        lst = s1.get('listing') or {}
        minp, cur = int(lst.get('min_price') or plan['min']), int(lst.get('current_bid') or 0)
        low = TA.low_bid(cur, minp, R)
        r = await self.bz(path, site, {'action': 'bid', 'bidder': baccs[0], 'listing': lid, 'amount': low})
        b['low_bids'] += 1
        f = TA.bid_refusal_finding(r, low, 'under the minimum')
        if f:
            h.finding('a bid accepted under the minimum', bidders[0], f)
            cur = low
        budgets = {acc: TA.bid_budget(persona(n), (start or {}).get(acc, 0), rng) for n, acc in zip(bidders, baccs)}
        top = baccs[0] if f else None
        for turn in range(TA.BID_TURNS):
            n, acc = bidders[turn % len(bidders)], baccs[turn % len(baccs)]
            if acc == top:
                continue
            amount = TA.next_bid(cur, minp, R, budgets.get(acc, 0), rng, persona(n))
            if amount is None:
                TA.count(b['bids_refused'], 'over its budget (bidder)')
                if turn >= len(bidders) - 1:
                    break
                continue
            r = await self.bz(path, site, {'action': 'bid', 'bidder': acc, 'listing': lid, 'amount': amount})
            if r.get('ok'):
                b['bids'] += 1
                cur, top = amount, acc
                self.auction_note('%s bids %d coins on %s' % (n, amount, spare))
            else:
                TA.count(b['bids_refused'], str(r.get('text') or r.get('refused') or r.get('error'))[:40])
        r = await self.bz(path, site, {'action': 'shorten', 'listing': lid})
        if not r.get('ok'):
            TA.count(b['held'], 'the test end refused: %s' % str(r.get('refused') or r.get('error') or 'not active')[:40])
        late_acc = next((a for a in baccs if a != top), baccs[0])
        late = TA.min_next_bid(cur, minp, R)
        r = await self.bz(path, site, {'action': 'bid', 'bidder': late_acc, 'listing': lid, 'amount': late})
        b['late_bids'] += 1
        f = TA.bid_refusal_finding(r, late, 'after the end')
        if f:
            h.finding('a bid accepted after the end', bidders[baccs.index(late_acc)], f)
            top = late_acc
        await self.bz(path, site, {'action': 'settle', 'listing': lid})   # the worker's path (ChaosBazaar::settle)
        b['settles'] += 1
        s2 = await self.bz(path, site, {'action': 'state', 'accounts': accs, 'listing': lid})
        r2 = await self.bz(path, site, {'action': 'settle', 'listing': lid})
        s3 = await self.bz(path, site, {'action': 'state', 'accounts': accs, 'listing': lid})
        if s2.get('ok') and s3.get('ok'):
            f = TA.double_settle_finding(r2, s2.get('coins') or {}, s3.get('coins') or {})
            if f:
                h.finding('a double settlement', seller, f)
        lst = s2.get('listing') or {}
        status = lst.get('status')
        TA.count(b, {'sold': 'sold', 'expired': 'expired', 'cancelled': 'cancelled'}.get(status, 'failed'))
        winner = top if status == 'sold' else None
        if s2.get('ok'):
            for kind, d in TA.settle_findings(start, s2.get('coins') or {}, lst, R, sacc, winner, baccs, s2.get('escrow')):
                h.finding(kind, seller, d)
        if status != 'sold':
            self.auction_note('the auction of %s ended %s (%s)' % (spare, status, lst.get('reason') or 'no bid'))
            return True
        b['coins_paid'] += int(lst.get('current_bid') or 0)
        b['fees'] += int(lst.get('fee') or 0)
        self.auction_note('%s sold to %s for %d coins' % (spare, names[accs.index(winner)] if winner in accs else '?', int(lst.get('current_bid') or 0)))
        await self.auction_offline(path, site, spare)
        s4 = await self.bz(path, site, {'action': 'state', 'players': [spare]})
        owner = ((s4.get('players') or {}).get(spare) or {}).get('account') if s4.get('ok') else None
        sp = await self.auction_probe(sacc, pw[sacc], spare, 1, enter=False)
        bp = await self.auction_probe(winner, pw[winner], spare, 2)
        TA.count(b['logins'], 'seller after the sale: ' + sp['result'])
        TA.count(b['logins'], 'buyer after the sale: ' + bp['result'])
        for kind, d in TA.account_findings(owner, winner, sp, bp):
            h.finding(kind, seller, d)
        h.owner[spare] = owner if owner in pw else winner
        return True

    # -- the market deeper
    def auction_partner(self):
        """another walking bot that may trade now (not held by a check, a party run or a deal of O805)"""
        th, lo = self.thub(), int(self.ahub().market.get('min_level') or 8)
        for o in sorted(self.hub().bots().values(), key=lambda o: o.name):
            if o is not self and o.social_free() and (o.level or 0) >= lo and th.deal_of(o.name) is None and o.name not in self.ahub().ring:
                return o
        return None

    async def auction_market(self, clock, step):
        h = self.ahub()
        m, R = h.stats['market'], h.market
        self.live_set(goal='Bazaar and auctions', why='the market deeper: %s (the testers\' book, realm %d)' % (step, TA.REALM))
        self.ac_live = 'market: ' + step
        try:
            if not await self.walk_depot(clock):
                self.fallback('auction: the walk to the depot did not arrive')
            if await self.mreq('open', {}, ['meta'], 6.0) is None:
                return self.failed('auction', {'err': 'no answer from the market window'})
            return await getattr(self, 'auction_' + step)(h, m, R, self.rng())
        finally:
            self.ac_live = None

    async def auction_sellable(self, bot=None):
        s = await self.mreq('sellable', {}, ['sellable'], bot=bot)
        return [r for r in (((s or {}).get('data') or {}).get('items') or []) if isinstance(r, dict) and r.get('ref')]

    async def auction_mine(self, bot=None):
        r = await self.mreq('mine', {}, ['mine'], bot=bot)
        return (r or {}).get('data') if r is not None else None

    async def auction_list(self, m, row, gold, bot=None, coins=0):
        """an offer of one stack of `row` (O805's list request); -> its id or None (the refusal counted)"""
        R = self.ahub().market
        data = {'ref': row.get('ref'), 'count': row.get('count') or 1, 'gold': gold, 'coins': coins, 'days': min(R['durations'])}
        r = await self.mreq('list', data, ['done', 'error'], bot=bot)
        rd = (r or {}).get('data') or {}
        if r is None or r.get('action') != 'done' or rd.get('what') != 'list':
            TA.count(m['refused'], 'list: ' + str(rd.get('text') or 'no answer')[:50])
            return None
        return rd.get('id')

    async def auction_undercut(self, h, m, R, rng):
        """two bots list the same kind and undercut each other within the floor; the lowest offer is bought by the other (the history sees
        that one deal only), the rest cancelled"""
        other = self.auction_partner()
        if other is None:
            TA.count(m['held'], 'undercut: no partner free')
            return None
        mine, theirs = await self.auction_sellable(), await self.auction_sellable(other)
        kinds = {r.get('sid'): r for r in theirs}
        common = [(r, kinds[r.get('sid')]) for r in mine if r.get('sid') in kinds]
        if not common:
            TA.count(m['held'], 'undercut: no item kind both carry')
            return None
        a_row, b_row = common[int(rng.random() * len(common))]
        npc = self.thub().npc_sell.get(a_row.get('item'))
        floor = TA.floor_price(R, npc, max(int(a_row.get('count') or 1), int(b_row.get('count') or 1)))
        price = int(floor * (1.6 + 0.6 * rng.random()))
        m['wars'] += 1
        offers = []   # (id, seller bot, price)
        sides = [(self, a_row), (other, b_row)]
        for turn in range(TA.war_rounds(rng)):
            who, row = sides[turn % 2]
            if turn:
                price = TA.undercut(price, floor, rng)
                if price is None:
                    m['war_floor_stops'] += 1
                    break
            oid = await self.auction_list(m, row, price, bot=None if who is self else who)
            if oid is None:
                break
            offers.append((oid, who, price))
            m['war_listings'] += 1
            self.auction_note('%s lists %s for %d gold (undercut war)' % (who.name, row.get('name'), price))
            await asyncio.sleep(TT.BROWSE_WAIT)
            sides[turn % 2] = (who, next((r for r in await self.auction_sellable(None if who is self else who) if r.get('sid') == row.get('sid')),
                                         row))
        if not offers:
            return True
        oid, seller, price = offers[-1]
        buyer = other if seller is self else self
        bb = None if buyer is self else buyer
        p0 = await self.mreq('prices', {'id': oid}, ['prices'], bot=bb)
        r = await self.mreq('buy', {'id': oid, 'cur': 'gold'}, ['done', 'error'], bot=bb)
        if r is not None and r.get('action') == 'done':
            await asyncio.sleep(0.4)
            p1 = await self.mreq('prices', {'id': oid}, ['prices'], bot=bb)
            m['history_checks'] += 1
            f = TA.history_finding(((p0 or {}).get('data') or {}).get('gold'), ((p1 or {}).get('data') or {}).get('gold'), price)
            if f:
                h.finding('a price in the history from outside the testers\' book', buyer.name, f)
        else:
            TA.count(m['refused'], 'buy: ' + str(((r or {}).get('data') or {}).get('text') or 'no answer')[:50])
        for oid, who, _ in offers[:-1]:
            await self.auction_cancel_one(h, m, oid, None if who is self else who)
        return True

    async def auction_cancel_one(self, h, m, oid, bot=None):
        r = await self.mreq('cancel', {'id': oid}, ['done', 'error'], bot=bot)
        if r is None or r.get('action') != 'done':
            TA.count(m['refused'], 'cancel: ' + str(((r or {}).get('data') or {}).get('text') or 'no answer')[:50])
            return False
        m['cancels'] += 1
        await asyncio.sleep(1.0)
        md = await self.auction_mine(bot)
        if md is not None:
            f = TA.cancel_finding(TA.find_row(md.get('closed'), oid), md.get('owed'))
            if f:
                h.finding('a cancel losing the item', (bot or self).name, 'offer %s: %s' % (oid, f))
        return True

    async def auction_cancel(self, h, m, R, rng):
        """cancel and relist: one stack listed, cancelled (back in the stash or the inbox, nothing owed), listed again once it is back"""
        rows = await self.auction_sellable()
        if not rows:
            TA.count(m['held'], 'cancel: nothing to list')
            return None
        row = rows[int(rng.random() * len(rows))]
        gold = TA.floor_price(R, self.thub().npc_sell.get(row.get('item')), row.get('count')) * 3
        oid = await self.auction_list(m, row, gold)
        if oid is None:
            return True
        await self.auction_cancel_one(h, m, oid)
        again = next((r for r in await self.auction_sellable() if r.get('sid') == row.get('sid')), None)
        if again is None:
            TA.count(m['held'], 'relist: the item is in the stash, not the backpack')
            return True
        oid2 = await self.auction_list(m, again, gold)
        if oid2 is not None:
            m['relists'] += 1
            self.auction_note('cancelled and listed %s again' % row.get('name'))
            await self.auction_cancel_one(h, m, oid2)
        return True

    async def auction_expire(self, h, m, R, rng):
        """an offer and a buy order of its own expire now (`!tester auction expire`, helper v52); the market's own sweep closes them: the
        item and the escrow must come back"""
        rows = await self.auction_sellable()
        if rows:
            row = rows[int(rng.random() * len(rows))]
            oid = await self.auction_list(m, row, TA.floor_price(R, self.thub().npc_sell.get(row.get('item')), row.get('count')) * 3)
            if oid is not None:
                r = await self.helper_says('auction expire offer %d' % int(oid), 'auction', 6.0)
                if not isinstance(r, dict) or r.get('err'):
                    TA.count(m['held'], 'expire: %s' % ((r or {}).get('err') if isinstance(r, dict) else 'no helper answer (v52)'))
                    await self.auction_cancel_one(h, m, oid)
                else:
                    md = await self.auction_expiry_wait(oid)
                    m['expired'] += 1
                    f = TA.expiry_finding(TA.find_row((md or {}).get('closed'), oid), (md or {}).get('owed'))
                    if f:
                        h.finding(f[0], self.name, 'offer %s: %s' % (oid, f[1]))
        await self.auction_order_expire(h, m, R, rng)
        return True

    async def auction_expiry_wait(self, oid, order=False):
        end = time.monotonic() + float(TA.SWEEP_SLACK) + 60.0
        data = None
        while time.monotonic() < end and self.alive:
            await asyncio.sleep(10.0)
            if order:
                r = await self.mreq('myOrders', {}, ['myOrders'])
                data = (r or {}).get('data') if r is not None else data
                row = TA.find_row((data or {}).get('closed'), oid)
            else:
                data = await self.auction_mine() or data
                row = TA.find_row((data or {}).get('closed'), oid)
            if row is not None and (order or not (data or {}).get('owed')):
                break
        return data

    async def auction_order_expire(self, h, m, R, rng):
        rows = await self.auction_sellable()
        if not rows:
            return
        row = rows[0]
        price = int(R.get('price_min') or 100)
        r = await self.mreq('orderPost', {'sid': row.get('sid'), 'quantity': 1, 'price': price, 'cur': 'gold', 'days': min(R['durations']),
                                          'filter': {}}, ['done', 'error'])
        rd = (r or {}).get('data') or {}
        if r is None or r.get('action') != 'done' or rd.get('what') != 'orderPost':
            TA.count(m['refused'], 'orderPost: ' + str(rd.get('text') or 'no answer')[:50])
            return
        m['orders'] += 1
        w = await self.mreq('wallet', {}, ['wallet'])
        bank1 = ((w or {}).get('data') or {}).get('gold')
        a = await self.helper_says('auction expire order %d' % int(rd.get('id')), 'auction', 6.0)
        if not isinstance(a, dict) or a.get('err'):
            TA.count(m['held'], 'expire order: %s' % ((a or {}).get('err') if isinstance(a, dict) else 'no helper answer (v52)'))
            await self.mreq('orderCancel', {'id': rd.get('id')}, ['done', 'error'])
            return
        data = await self.auction_expiry_wait(rd.get('id'), order=True)
        w = await self.mreq('wallet', {}, ['wallet'])
        bank2 = ((w or {}).get('data') or {}).get('gold')
        m['order_expired'] += 1
        f = TA.order_expiry_finding(TA.find_row((data or {}).get('closed'), rd.get('id')), bank1, bank2, price)
        if f:
            h.finding(f[0], self.name, 'order %s: %s' % (rd.get('id'), f[1]))

    async def auction_fill(self, h, m, R, rng):
        """a buy order of another bot filled by this one: the order posted for a kind this bot carries, the fill, the seller paid"""
        other = self.auction_partner()
        rows = await self.auction_sellable()
        if other is None or not rows:
            TA.count(m['held'], 'fill: %s' % ('no partner free' if other is None else 'nothing to fill with'))
            return None
        row = rows[int(rng.random() * len(rows))]
        price = TA.floor_price(R, self.thub().npc_sell.get(row.get('item')), 1)
        r = await self.mreq('orderPost', {'sid': row.get('sid'), 'quantity': 1, 'price': price, 'cur': 'gold', 'days': min(R['durations']),
                                          'filter': {}}, ['done', 'error'], bot=other)
        rd = (r or {}).get('data') or {}
        if r is None or r.get('action') != 'done' or rd.get('what') != 'orderPost':
            TA.count(m['refused'], 'orderPost: ' + str(rd.get('text') or 'no answer')[:50])
            return True
        m['orders'] += 1
        oid = rd.get('id')
        fl = await self.mreq('fillable', {'id': oid}, ['fillable', 'error'])
        fd = (fl or {}).get('data') or {}
        item = next((i for i in fd.get('items') or [] if isinstance(i, dict) and not i.get('why')), None)
        if item is None:
            TA.count(m['held'], 'fill: no item of ours fits the order')
            await self.mreq('orderCancel', {'id': oid}, ['done', 'error'], bot=other)
            return True
        w = await self.mreq('wallet', {}, ['wallet'])
        bank0 = ((w or {}).get('data') or {}).get('gold')
        n = int(item.get('fill') or 1)
        r = await self.mreq('fill', {'id': oid, 'ref': item.get('ref'), 'sid': item.get('sid'), 'iid': item.get('iid'), 'count': n},
                            ['done', 'error'])
        if r is None or r.get('action') != 'done' or ((r.get('data') or {}).get('what') != 'fill'):
            TA.count(m['refused'], 'fill: ' + str(((r or {}).get('data') or {}).get('text') or 'no answer')[:50])
            await self.mreq('orderCancel', {'id': oid}, ['done', 'error'], bot=other)
            return True
        m['fills'] += 1
        await asyncio.sleep(1.0)
        w = await self.mreq('wallet', {}, ['wallet'])
        bank1 = ((w or {}).get('data') or {}).get('gold')
        mo = await self.mreq('myOrders', {}, ['myOrders'], bot=other)
        od = (mo or {}).get('data') or {}
        after = TA.find_row((od.get('active') or []) + (od.get('closed') or []), oid)
        for kind, d in TA.fill_findings(R, bank0, bank1, price, n, {'filled': 0}, after):
            h.finding(kind, self.name, 'order %s of %s: %s' % (oid, other.name, d))
        self.auction_note('filled the buy order of %s (%s)' % (other.name, row.get('name')))
        return True

    async def auction_coins(self, h, m, R, rng):
        """the testers' book is gold only: an offer priced in Chaos Coins must be refused"""
        rows = await self.auction_sellable()
        if not rows:
            TA.count(m['held'], 'coins: nothing to list')
            return None
        row = rows[int(rng.random() * len(rows))]
        m['coin_tries'] += 1
        data = {'ref': row.get('ref'), 'count': row.get('count') or 1, 'gold': 0, 'coins': 1 + int(rng.random() * 50), 'days': min(R['durations'])}
        r = await self.mreq('list', data, ['done', 'error'])
        f = TA.coin_finding(r, 'an offer')
        if f:
            h.finding('a coin offer taken in the testers\' book', self.name, f)
            await self.auction_cancel_one(h, m, ((r or {}).get('data') or {}).get('id'))
        return True

# ------------------------------------------------------------------------------------------------ the guided run (O820)
GUIDED = {'hub': None}   # the GuidedHub of a --guided run (tester_guided.py); None in every other run
GUIDED_STATUS = {TX.PASS: TGD.OK, TX.FAIL: TGD.FAIL, TX.SKIP: TGD.SKIP}
GUIDED_ANSWER_WAIT = 6.0   # seconds an opcode row waits for the server's answers after its last action
GUIDED_REST_MAX = 120.0    # seconds a bot that died rests in the temple (a slow walk) before its next row


def guided_free(name, asker):
    """io.partner: in a guided run a bot of the run is a partner only for the bot whose pair row holds it"""
    hub = GUIDED['hub']
    return True if hub is None else hub.free_for(name, asker)


class GuidedIO(CheckIO):
    """O820: what tester_guided.GuidedRun needs of a bot in game. A row is done by the step that already exists: a check of tester_checks.py
    (through the bot's own CheckRun, so the level gates, the gear-up, the town between checks and the room in the bag are the checks' own), one
    behaviour of the O804-O818 modules (do_<name>), the journey's walk (go_hunt / go_town), a helper probe or an opcode scenario. Every helper
    teleport in place of a walk is counted for the row"""

    def __init__(self, bot, clock):
        super().__init__(bot, clock)
        self.cls = bot.cls

    def level(self):
        return int(getattr(self.bot, 'level', 0) or 0)

    def now(self):
        return time.monotonic()

    def online(self, name):
        return any(b.name == name and b.alive and not b.died for b in ONLINE.values())

    def closed_on(self):
        a = self.bot.args
        return bool(getattr(a, 'closed', False)) and bool(TCL.flag_on(getattr(a, 'server_dir', '') or ''))

    def log(self, text):
        self.bot.results.log(self.bot, 'GUIDED', text)

    def show(self, row, last, todo):
        if self.bot.results.live is not None:
            v = BL.decision_view('guided', guided=(row, last, todo))
            self.bot.live_set(cls=self.bot.cls, level=self.bot.level, goal=v['goal'], why=v['why'], spot='', plan=v['plan'])

    def supplies_low(self):
        return bool(self.bot.potions_low())

    async def restock(self):
        r = await TX.gear_up(self, self.bot.name, self.bot.cls, self.level())
        return '%s %s' % (r.status, r.detail)

    async def short_hunt(self, seconds):
        if not await self.bot.go_hunt(self.clock, 'a short hunt the next row asks for', budget=TE.CHECK_COMMUTE):
            return 'no hunt reached'
        self.bot.stay = False
        await self.sleep(seconds)
        self.bot.stay = True
        return 'hunted %d s' % seconds

    async def timed_out(self, row):
        """a try cut by its time limit: what a check holds while it runs is let go (the next row starts clean)"""
        b = self.bot
        b.rotation_paused = False
        b.in_raid = False
        b.held = False   # O992
        b.heal_first = 0
        b.heal_at = TC.HEAL_AT
        release_party(b.name, *(row.get('partners') or []))
        b.stay = True

    def fb_count(self):
        return sum((self.bot.world()['walks']['fallbacks'] or {}).values())

    async def attempt(self, row):
        """one try of a row -> (status, reason, helper teleports)"""
        kind = row['via'][0]
        mark = self.fb_count()
        self.bot.stay = True
        step = {'check': self.attempt_check, 'behaviour': self.attempt_behaviour, 'walk': self.attempt_walk, 'probe': self.attempt_probe,
                'opcode': self.attempt_opcode}.get(kind)
        if step is None:
            return TGD.SKIP, 'no step: %s' % (row['via'][1:] or ('?',))[0], 0
        status, reason, fb = await step(row)
        self.bot.stay = True
        fb += self.fb_count() - mark
        if status not in (TGD.OK, TGD.SKIP) and not self.alive():
            return 'died', 'the bot died or left the game in the row', fb
        return status, reason, fb

    async def attempt_check(self, row):
        key = row['via'][1]
        run = self.bot.guided_checks
        run.only = {key}
        run.done.discard(key)
        n0 = len(run.results)
        await run.run(self)
        new = run.results[n0:]
        for r in new:
            if r.check == 'gear_up':
                self.log('gear-up before %s: %s %s' % (key, r.status.upper(), r.detail))
        mine = [r for r in new if r.check == key]
        if not mine:
            return ('died', 'the bot died in the check', 0) if not self.alive() else (TGD.FAIL, 'the check gave no result', 0)
        r = mine[-1]
        if r.status == TX.FAIL:
            self.bot.results.log(self.bot, 'BUG', r.bug_line())
        return GUIDED_STATUS.get(r.status, TGD.FAIL), r.detail, len(r.fallbacks)

    async def attempt_behaviour(self, row):
        name = row['via'][1]
        fn = getattr(self.bot, 'do_' + name, None)
        if fn is None:
            return TGD.SKIP, 'no step do_%s in this testers.py' % name, 0
        self.bot.stay = False   # the O804-O818 steps run only when no check holds the bot
        try:
            ok = await fn(self.clock)
        finally:
            self.bot.stay = True
        if ok is None:
            return TGD.SKIP, 'not judged: %s had nothing to do or its rule held it back (see its own report section)' % name, 0
        if ok:
            return TGD.OK, '', 0
        return TGD.FAIL, '%s said failed (its finding is in its own report section and the log)' % name, 0

    async def attempt_walk(self, row):
        where = row['via'][1]
        if where == 'town':
            ok = await self.bot.go_town(self.clock, 'the guided row %s' % row['key'])
        else:
            ok = await self.bot.go_hunt(self.clock, 'the guided row %s' % row['key'])
        return (TGD.OK, '', 0) if ok else (TGD.FAIL, 'did not arrive (%s)' % where, 0)

    async def attempt_probe(self, row):
        _, command, kind = row['via']
        r = await self.bot.helper_says(command, kind, TX.HELPER_WAIT)
        if not isinstance(r, dict):
            return TGD.FAIL, 'no helper answer to !tester %s in %d s' % (command, TX.HELPER_WAIT), 0
        if r.get('err'):
            return TGD.FAIL, 'the helper said: %s' % str(r['err'])[:100], 0
        if kind == 'info' and not (isinstance(r.get('level'), int) and r.get('pos')):
            return TGD.FAIL, 'the answer holds no level or position', 0
        return TGD.OK, '', 0

    async def attempt_opcode(self, row):
        bot, name = self.bot, row['via'][1]
        runner = getattr(bot.args, 'scenarios_runner', None)
        if runner is None:
            return TGD.SKIP, 'no --scenarios table (chaos-ctl.sh passes tester_scenarios.json)', 0
        num = runner.by_name.get(name)
        if num is None:
            return TGD.SKIP, 'the opcode %s is not in the installed constants' % name, 0
        fb = 0
        if row.get('place'):
            await bot.walk_to_place(row['place'], self.clock)
            if (bot.helper.pop('walk', None) or {}).get('fallback'):
                fb = 1
        prep = row.get('prep')
        if prep == 'bag':   # live run 2026-12-10: the container tidy peek names an open container: the backpack as container 0
            await bot.open_bag(await bot.keep_report() or {})
        elif prep == 'hunt':   # the monster bar's query names a monster in view: a fresh `!tester info` after the short hunt (helper v59 `monster`)
            await bot.helper_says('info', 'info', TX.HELPER_WAIT)
        key = runner.system_of(name)
        c = runner.cov(bot, key)
        ok0, ref0, tried0 = c['ok'], c['refused'], c['tried']

        def send_ext(op, payload):
            bot.conn.send(b'\x32' + bytes([op]) + LT.string(payload))

        def use_hotkey(client_id):
            bot.conn.send(b'\x82' + struct.pack('<HHB', 0xFFFF, 0, 0) + struct.pack('<HBB', client_id, 0, 0))

        for step in runner.opcode_steps(num, row.get('acts')):
            if not self.alive():
                break
            runner.run_step(bot, step, ONLINE, send_ext, bot.say, use_hotkey)
            await bot.conn.w.drain()
            await self.sleep(getattr(runner, 'pause', 1.5))
        end = time.monotonic() + GUIDED_ANSWER_WAIT
        while time.monotonic() < end and self.alive() and c['ok'] == ok0 and c['refused'] == ref0:
            await asyncio.sleep(0.3)
        if c['tried'] == tried0:
            return TGD.SKIP, 'nothing to ask yet (the payload needs a state the bot lacks)', fb
        if c['ok'] > ok0:
            return TGD.OK, '', fb
        if c['refused'] > ref0:
            ans = (runner.answers.get(bot.name, {}).get(num) or [None])[-1]
            return TGD.SKIP, 'refused: %s' % (json.dumps(ans)[:100] if ans is not None else 'a refusal'), fb
        if row.get('quiet'):   # O840: an answer only in a state the row does not make: the reason, not a fault
            return TGD.SKIP, 'no answer to %s: %s' % (name, row['quiet']), fb
        return TGD.FAIL, 'no answer to %s in %d s' % (name, GUIDED_ANSWER_WAIT), fb


def guided_setup(a, bots, results, clock):
    """O820: the checklist (tester_guided.build_checklist with the scenario table), split among the bots of the run; each bot gets its GuidedRun
    and a CheckRun of its own for the check rows; results.d['guided'] holds the plan, the rows no bot can test yet and every verdict"""
    table = {}
    if getattr(a, 'scenarios', ''):
        try:
            import tester_scenarios as TS
            table = TS.load(a.scenarios)
        except (OSError, ValueError) as e:
            print('guided run: no scenario table (%s): the opcode rows are left out' % e, flush=True)
    rows = TGD.build_checklist(table, TX.LEVEL_GATES, TX.CLOSED_KEYS)
    if getattr(a, 'only', ''):   # --only KEY,AREA: just those rows (the live tester run in CI)
        rows, unknown = TGD.select_rows(rows, a.only)
        if unknown:
            print('guided run: --only names no row or area: %s' % ', '.join(unknown), flush=True)
    plan =TGD.assign(rows, [{'name': b.name, 'cls': b.cls, 'level': b.level} for b in bots])
    hub = GUIDED['hub'] = TGD.GuidedHub([b.name for b in bots])
    st = results.d['guided'] = TGD.new_state(rows, plan, table)
    runs = []

    def sink(d):
        st['rows'].append(d)
        st['supplies'] = sum(g.supplies for g in runs)
        st['hunts'] = sum(g.hunts for g in runs)
        if hub.all_done():
            clock['stop'] = True   # every bot is through its list: the run ends and its report is written
    for b in bots:
        b.guided = TGD.GuidedRun(b.name, plan.get(b.name, []), hub, seed=b.index, sink=sink)
        b.guided_checks = TX.CheckRun(b.name, b.cls, b.level, only=['-'], closed=True, gear=not getattr(a, 'no_gear', False))
        runs.append(b.guided)
    print('guided run (O820): %d rows for %d bots (%s), %d with no test yet' % (
        len(TGD.runnable(rows)), len(bots), ', '.join('%s %d' % (n, len(rs)) for n, rs in plan.items()),
        len(rows) - len(TGD.runnable(rows))), flush=True)


def guided_end(bots, results):
    """O820: the rows no bot reached before the run ended are SKIP "not reached" (they show in the report, not silently missing)"""
    if results.d.get('guided') is None:
        return
    for b in bots:
        g = getattr(b, 'guided', None)
        if g is not None and not g.finished:
            g.finish('not reached: the run ended (its minutes were over or it was stopped)')
    GUIDED['hub'] = None


async def guided_do(self, clock):
    """O820: the guided run's behaviour: the bot's rows one after the other (tester_guided.GuidedRun); after a death it rests first. A bot
    through its list stays a partner for the others (a slow walk in the temple, never a stand) until every list is through"""
    g = self.guided
    hub = GUIDED['hub']
    if g is None or hub is None:
        self.guided_done = True
        return None
    self.stay = True
    if self.back_at and time.monotonic() < self.back_at:
        await self.stroll(clock, min(GUIDED_REST_MAX, self.back_at - time.monotonic()), 'rests in the temple before its next row')
    self.back_at, self.rest_since = None, None
    io = GuidedIO(self, clock)
    if not g.finished:
        if not await g.run(io):
            return True   # the bot left the game: the next login goes on with the same row
    if hub.all_done():
        self.guided_done = True
        self.stay = False
        return True
    if hub.held_by(self.name):
        await io.sleep(2.0)
    else:
        self.live_set(goal='Guided run', why='its list is through: waits as a partner for the others', plan=['Helps a pair row of another bot'])
        await self.stroll(clock, 10.0, 'its list is through: a partner for the others')
    return True


TesterBot.do_guided = guided_do      # O820: the behaviour `guided` of act()
TesterBot.guided = None              # its GuidedRun (tester_guided.py), set by guided_setup
TesterBot.guided_checks = None       # its CheckRun for the check rows (apart from self.checks: the O804-O818 steps run only while that is unset)
TesterBot.guided_done = False


# ------------------------------------------------------------------------------------------------ the whole-world walk (O985)
WORLDWALK = {'regions': {}, 'bots': set(), 'done': set()}   # the regions of a --worldwalk run by id, its bots, the bots through their list
WORLDWALK_REST = 20.0   # seconds a bot through its regions walks round its temple before it looks again whether the others are through


def worldwalk_setup(a, bots, results, clock):
    """O985: the campaign world of the server folder (tester_worldwalk.load_world), its plan split among the bots by region;
    results.d['worldwalk'] holds the plan, every row and the verdict's numbers"""
    world = TWW.load_world(a.server_dir)
    regions = TWW.plan(world) if world is not None else []
    a.foot_campaign = getattr(a, 'only', '') in ('foot', 'story')
    WORLDWALK['foot'] = {}
    if a.foot_campaign:
        # every bot walks the whole itinerary itself (its own state: rows, deaths, retries, the stuck watch); the run ends when all are through
        end = getattr(a, 'story_end', -1)
        for b in bots:
            mine = (TWW.story_plan(world, getattr(b, 'story_act', 0), None if end < 0 else end) if a.only == 'story'
                    else TWW.foot_plan(regions))
            if mine:
                WORLDWALK['foot'][b.name] = {'region': mine[0], 'state': TWW.new_state(mine, {b.name: [mine[0]['id']]}),
                                             'started': False, 'outcome': 'not started'}
        regions = []
    elif getattr(a, 'only', ''):   # --only REGION,KIND: those regions (city:ID, act:ID, stairs:ID) or kinds (city, act, stairs)
        want = {w.strip() for w in a.only.split(',') if w.strip()}
        regions = [r for r in regions if r['id'] in want or r['kind'] in want]
    split = TWW.assign(regions, [b.name for b in bots])
    st = results.d['worldwalk'] = TWW.new_state(regions, split)
    for b, mine in WORLDWALK['foot'].items():
        mine['state']['explore'] = st['explore']   # the findings on the way are the world's, one book for every bot
        st.setdefault('story_progress', {})[b] = mine['state'].setdefault('progress', {})   # live in run.json (story_walk)
        st['split'][b] = [mine['region']['id']]
        st['planned'] += mine['state']['planned']
    st['world'] = world['id'] if world is not None else None
    WORLDWALK['regions'] = {r['id']: r for r in regions}
    WORLDWALK['bots'] = {b.name for b in bots}
    WORLDWALK['done'] = set()
    WORLDWALK['ramped'] = None   # run_bots: when the last bot of the ramp started (story_all_through's login grace)
    WORLDWALK['clock'] = clock
    WORLDWALK['order'] = [r['id'] for r in regions]
    TWW.ROUTES['router'] = None
    if world is not None and (regions or WORLDWALK['foot']):   # O988: the way on the map the server runs (tester_worldroute.py); None: the plain legs
        TWW.ROUTES['router'] = TWR.Router.load(a.server_dir, world['id'], log=lambda m: print(m, flush=True))
        if getattr(a, 'only', '') == 'story' and TWW.ROUTES['router'] is not None:
            TWW.ROUTES['router'].prefer_quiet_roads(TWW.spawn_monsters(world['spawn']))
        print('world walk (O988): map routes %s' % ('on' if TWW.ROUTES['router'] is not None else 'off (the plain legs)'), flush=True)
    if world is None:
        print('world walk (O985): no generated world installed in %s (data/world/chaos_world.json naming the mapName of config.lua): '
              'nothing to walk' % a.server_dir, flush=True)
    print('world walk (O985): world %s, %d regions, %d targets, %d bots (%s)' % (
        st['world'], len(regions) or len(WORLDWALK['foot']), st['planned'], len(bots),
        ', '.join('%s %d' % (n, len(r)) for n, r in st['split'].items())), flush=True)


def worldwalk_end(bots, results):
    """O985: the targets no bot reached before the run ended are rows 'skip' with "not reached" (INCOMPLETE in the verdict)"""
    st = results.d.get('worldwalk')
    if st is None:
        return
    foot = WORLDWALK.get('foot') or {}
    by_name = {b.name: b for b in bots}
    for name, mine in sorted(foot.items()):
        bot = by_name.get(name)
        if mine.get('outcome') == 'interrupted':   # cut and never back before the end: its target failed, not "not reached"
            TWW.story_cut(mine['state'], mine['region'], name)
            mine['outcome'] = 'cut'
        # the numbers at the story's end (worldwalk_do), else the bot's now: a wait after the story is not the story's
        deaths = mine.get('deaths', getattr(bot, 'deaths_total', len(getattr(bot, 'deaths_at', None) or [])))
        # run 50965396987: the story's deaths beside every death of the session, the bag's full refusals and the potion use packets
        tally = getattr(bot, 'tally', None) or {}
        extra = {'deaths_session': getattr(bot, 'deaths_total', deaths), 'room_fails': getattr(bot, 'room_fails_total', 0),
                 'potions_sent': [tally.get('potion:health', 0), tally.get('potion:mana', 0)],
                 'flask_sent': [tally.get('flask:health', 0), tally.get('flask:mana', 0)],
                 'low': {k: n for k, n in (getattr(bot, 'low_rec', None) or {}).items() if k != 'open'}} if bot is not None else None
        if extra is not None and mine['region']['id'] == 'story':
            extra['class'] = getattr(bot, 'cls', None)
            extra['end_stock'] = TWW.own_stock(bot) if TWW.OWN_GOLD[0] else getattr(bot, 'stock_seen', None)   # O1266: {hp, mp, gold} at its last look, seconds before the end
            extra['fight_aim'] = TC.aim_shares(getattr(bot, 'fight_log', None))
            extra['start_weapon'] = (getattr(bot, 'supply', None) or {}).get('weapon')
            extra['own_gold'] = (TWW.own_books(bot) or {'missing': True}) if TWW.OWN_GOLD[0] else None
            extra['start_set'] = getattr(bot, 'start_set', None)
            extra['test_gold'] = TWW.test_gold(getattr(bot, 'story_gold', 0), getattr(bot, 'supply', None))
        TWW.story_fold(st, mine, name, deaths, mine.get('level', getattr(bot, 'level', None)), extra)
    WORLDWALK['foot'] = {}
    TWW.not_reached(st, list(WORLDWALK['regions'].values()))
    v, why = TWW.verdict(st)
    st['verdict'], st['why'] = v, why
    WORLDWALK['regions'] = {}


OWN_PURSE_EVERY, OWN_LAST_WAIT = 10.0, 15   # O1308: seconds between two reads of the purse, and the longest wait for the last one
LOGIN_TOLD_WAIT = 90.0   # O1303: seconds in the game without the helper's first answer (it comes after 1.5 s)
NO_UNIQUE_EXIT = 7       # O1303: --need-unique and a bot without the expected unique in its hand, or --need-kit and a piece missing (O1307); tools/ci/live_testers.sh names it
STORY_LOGIN_GRACE = 180.0   # seconds after the last bot of the ramp started: a story bot not logged in by then holds no one


def story_all_through(now=None):
    """every planned story bot is through: in WORLDWALK['done'], or its walk was cut (outcome 'interrupted': a death or a disconnect
    during the walk; its next login only marks it cut, worldwalk_end does it for one that never came back). A bot that never logged
    in holds the others only until STORY_LOGIN_GRACE after the ramp (WORLDWALK['ramped'], run_bots): the first bot through ends
    nothing while the others are still walking or logging in"""
    foot = WORLDWALK.get('foot') or {}
    if not foot:
        return WORLDWALK['done'] >= WORLDWALK['bots']
    now = time.monotonic() if now is None else now
    ramped = WORLDWALK.get('ramped')
    logins_open = ramped is None or now - ramped < STORY_LOGIN_GRACE
    left = [n for n, m in foot.items() if n not in WORLDWALK['done'] and m.get('outcome') != 'interrupted'
            and (m.get('started') or logins_open)]
    return not left and any(m.get('started') for m in foot.values())


async def worldwalk_do(self, clock):
    """O985: the bot's regions one after the other (tester_worldwalk.walk_region): every target on foot, judged there; the act gates
    open for it first (`campaign open`, TEST ONLY), so the walk crosses every act. A bot that left the game goes on with the same target
    after its next login. O988: through its list, it walks the whole world again (round 2, 3, ... from its own index on) until the
    run's minutes are over; the run ends early only when no region was planned"""
    st = self.results.d.get('worldwalk')
    if st is None:
        return None
    self.stay = True
    io = ExploreIO(self, clock)
    ex = self.explorer_of()
    if getattr(self.args, 'foot_campaign', False):
        mine = WORLDWALK['foot'].get(self.name)
        retry = mine is not None and mine['outcome'] == 'recovering'
        if mine is not None and (not mine['started'] or retry):
            mine['started'] = True
            region, sub = mine['region'], mine['state']
            self.live_set(goal='Story walk', why='%s on foot, acts %s' % (region['name'], '-'.join(map(str, region.get('acts') or []))),
                          plan=['Every quest step on foot', 'A target with no progress in %d min is stuck' % (TWW.STORY_STUCK // 60)])
            if not retry and region['id'] == 'story' and not await TWW.story_open(io, sub, (region.get('acts') or [0])[0]):
                mine['outcome'] = 'refused'
                TWW.story_refused(sub, region, self.name)   # a fail row: FAIL in the verdict, the reason in the report
                self.results.count('failures', 'story walk: `!tester campaign act %d` refused (%s)' % (
                    region['acts'][0], (sub.get('errors') or ['?'])[-1]), self)
            else:
                mine['outcome'] = 'walking'
                try:
                    mine['outcome'] = await TWW.story_walk(io, ex, sub, region)
                    if mine['outcome'] == 'recovering':
                        return None   # normal death relog, still pending in story_all_through
                except BaseException:
                    mine['outcome'] = 'interrupted'   # a death or a disconnect cut the walk (the task cancelled or the link lost)
                    raise
        elif mine is not None and mine['outcome'] == 'interrupted':
            TWW.story_cut(mine['state'], mine['region'], self.name, io)   # the target the cut walk was on: failed, not "not reached"
            mine['outcome'] = 'cut'
        if mine is not None and 'deaths' not in mine:
            mine['deaths'], mine['level'] = getattr(self, 'deaths_total', len(self.deaths_at)), getattr(self, 'level', None)
        WORLDWALK['done'].add(self.name)
        # every bot's own story verdict, not only the last one's (run 50917783128 counted "14 ok / 1 failed" with 15 of 15 failed),
        # once a bot: the waits in the temple after it are not judged (None), else each one counted the verdict again (review of #826)
        outcome = None
        if not getattr(self, 'story_reported', False):
            self.story_reported = True
            outcome = TWW.foot_outcome(mine['state']) if mine else True
        if story_all_through():
            clock['stop'] = True   # every bot is through its story: the run ends
            return outcome
        if mine is not None and not mine.get('home'):
            # a bot whose story ended waits in the temple (a protection zone), not in the boss room or at the spot it was stuck on
            mine['home'] = await self.go_town(clock, TWW.story_end_note(mine['outcome']) + ': waits in the temple')
        await self.stroll(clock, WORLDWALK_REST, TWW.story_end_note(mine and mine['outcome']) + ': waits for the other bots')
        return outcome
    if not getattr(self, 'worldwalk_opened', False):
        r = await io.helper('campaign open', 'campaign', TWW.ANSWER)
        if not isinstance(r, dict) or r.get('err'):
            why = r.get('err') if isinstance(r, dict) else 'no answer'
            st.setdefault('errors', []).append('%s: campaign open: %s' % (self.name, why))
            self.results.count('failures', 'world walk: `!tester campaign open` refused: %s (helper v68 and closed test mode)' % why, self)
            WORLDWALK['done'].add(self.name)
            self.worldwalk_refused = True
        else:
            self.worldwalk_opened = True
    if self.name not in WORLDWALK['done']:
        for rid in st['split'].get(self.name, []):
            region = WORLDWALK['regions'].get(rid)
            if region is None:
                continue
            self.live_set(goal='World walk', why='walks %s on foot (%s)' % (region['name'], rid),
                          plan=['Every target of the region on foot', 'At each: hi to the NPC, the hole, the portal, the gate sealed and open'])
            if not await TWW.walk_region(io, ex, st, region):
                return True   # the bot left the game: the next login goes on with the same target
        WORLDWALK['done'].add(self.name)
        self.results.log(self, 'do', 'world walk: its regions are through')
    order = WORLDWALK.get('order') or []
    if not order and WORLDWALK['done'] >= WORLDWALK['bots']:
        clock['stop'] = True   # nothing to walk at all: the run ends and its report says why
        return True
    if not order or self.worldwalk_refused:
        await self.stroll(clock, WORLDWALK_REST, 'nothing (more) to walk: waits for the run to end')
        return True
    # O1240: first the places round 1 skipped (its own and the other bots'), then again before each region of a later round
    regions = [WORLDWALK['regions'][rid] for rid in order if rid in WORLDWALK['regions']]
    if not await TWW.recheck_skips(io, ex, st, regions):
        return True
    # O988: a later round over the whole world, every target on foot again
    rnd = self.worldwalk_round = max(2, getattr(self, 'worldwalk_round', 0) or 2)
    keys = self.worldwalk_keys
    if keys is None:
        keys = self.worldwalk_keys = set()
        self.worldwalk_round_t0 = time.monotonic()
    index = sorted(WORLDWALK['bots']).index(self.name) if self.name in WORLDWALK['bots'] else 0
    for rid in TWW.round_order(order, index * max(1, len(order) // max(1, len(WORLDWALK['bots'])))):
        region = WORLDWALK['regions'].get(rid)
        if region is None or all(t['key'] in keys for t in region['targets']):
            continue
        self.live_set(goal='World walk', why='round %d: walks %s again (%s)' % (rnd, region['name'], rid),
                      plan=['Every target of the region on foot again', 'A result that differs from round 1 is reported'])
        if not await TWW.walk_region(io, ex, st, region, again=rnd, keys=keys):
            return True
        if not await TWW.recheck_skips(io, ex, st, regions):
            return True
    st.setdefault('rounds', {})[self.name] = rnd
    self.results.log(self, 'do', 'world walk: round %d is through' % rnd)
    took = time.monotonic() - (self.worldwalk_round_t0 or time.monotonic())
    self.worldwalk_round = rnd + 1
    self.worldwalk_keys = None
    if took < TWW.SHORT_ROUND:
        await self.stroll(clock, TWW.REST, 'a round went by in %d s: rests before the next' % took)
    return True


TesterBot.do_worldwalk = worldwalk_do   # O985: the behaviour `worldwalk` of act()
TesterBot.worldwalk_opened = False
TesterBot.world_guard = False   # O1240: this bot takes no damage now (`!tester campaign guard on`, TEST ONLY)
TesterBot.worldwalk_refused = False
TesterBot.story_reported = False   # review of #826: the story verdict is counted once a bot, not at every wait after it
TesterBot.worldwalk_round = 0     # O988: the later round the bot walks (2, 3, ...)
TesterBot.worldwalk_keys = None    # the targets done in that round
TesterBot.worldwalk_round_t0 = 0.0


# ------------------------------------------------------------------------------------------------ run
CHI_HEALS = {'Kindled Breath'}   # monk_chi_core.lua finishers among the heals: refused with "You have no chi." at 0 chi


def class_spells(spells, model, vocation, level, auto=None):
    """{'rotation': attack and support spells (loadtest.rotation_for), 'heal': the best healing spell (or None)}. `auto` (O663): (the Auto setup table of
    autorotation_data.lua, {spell id: name}): the attack spells are then the preset of the class and level, as a player with Auto setup casts them"""
    rot = LT.rotation_for(spells, model, vocation, level)
    if auto and auto[0]:
        if len(auto) > 2 and auto[2] is not None:   # O665: the rotation the button writes (top-up to five, area first), not the bare preset
            rot = TC.helper_rotation(auto[0].get(vocation), level, auto[1], {s['name']: s for s in spells}, rot, auto[2])
        else:
            rot = TC.preset_rotation(auto[0].get(vocation), level, auto[1], {s['name']: s for s in spells}, rot)
    heals = [s for s in spells if s['group'] == 'healing' and s['level'] <= level and not s['needlearn']
             and not s['params'] and (not s['vocations'] or vocation in s['vocations'])]
    # F2: a chi finisher heals nothing at 0 chi (run 50880851331: 33 Monk heal_spell failed): any other heal of the class first
    heals.sort(key=lambda s: (s.get('name') in CHI_HEALS, -s['level'], s['words']))
    return {'rotation': rot, 'heal': heals[0] if heals else None,
            'all': [s for s in spells if s['level'] <= level and (not s['vocations'] or vocation in s['vocations'])]}


def load_ops(server_dir):
    path = os.path.join(server_dir, 'data', 'scripts', 'chaos', 'chaos_constants.lua')
    out = {}
    try:
        text = LT.read_text(path)
    except OSError:
        return out
    m = re.search(r'ChaosOpcodes = \{(.*?)\n\}', text, re.S)
    for k, v in re.findall(r'^\s*(\w+) = (\d+)', m.group(1) if m else '', re.M):
        out[k] = int(v)
    for k, v in re.findall(r'^ChaosOpcodes\.(\w+) = (\d+)', text, re.M):
        out[k] = int(v)
    return out


async def run_bots(a, entries):
    n = LT.modulus_from_pem(a.rsa_key) if a.rsa_key else LT.OT_RSA_N
    data = os.path.join(a.server_dir, 'data')
    spells_text = LT.read_text(os.path.join(data, 'spells', 'spells.xml'))
    spells = LT.parse_spells(spells_text)
    a.held_new_spells = TX.held_new_spells(spells_text)   # O998: the new spells waiting for chaosWideSpellIds
    # F2: with chaosWideSpellIds on the bots send the markers and capability bit 6 at login, so the server sends 16-bit 0xA4 (src-patch 0079)
    cfg = os.path.join(a.server_dir, 'config.lua')
    a.wide_spell_ids = os.path.isfile(cfg) and LT.wide_spell_ids_on(LT.read_text(cfg))
    if a.held_new_spells:
        print('new spells: %d (ids %d-%d) wait for chaosWideSpellIds in spells.xml (config.lua false)' % (
            len(a.held_new_spells), a.held_new_spells[0], a.held_new_spells[-1]))
    vocs = LT.parse_vocations(LT.read_text(os.path.join(data, 'XML', 'vocations.xml')))
    by_id = {v['id']: name for name, v in vocs.items()}
    model_path = os.path.join(HERE, '..', 'data', 'spells', 'rotation_model.csv')
    model = LT.parse_rotation_model(LT.read_text(model_path)) if os.path.exists(model_path) else {}
    results = Results(len(entries), a.activity)
    if a.server_dir and not getattr(a, 'no_nav', False):   # O1053: the bot map and the fight book
        NAV.start(a.server_dir, TWW.map_name(a.server_dir), a.state, log=lambda m: print(m, flush=True))
        FIGHT['book'] = FT.load_resists([os.path.join(a.server_dir, 'data', 'monster')])
    FIGHT['on'] = not getattr(a, 'no_nav', False)
    FIGHT['data'] = FT.load_spell_data(os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'game_chaosspells', 'spelldata.lua'))
    board = open_board(a)
    results.live = board
    clock = {'until': time.monotonic() + a.minutes * 60, 'stop': False}
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: clock.update(stop=True))
        except (NotImplementedError, RuntimeError):
            pass
    bots = []
    seen_class = {}
    a.rotation_ctx = (spells, model, by_id, (getattr(a, 'auto_table', None), getattr(a, 'auto_names', None) or {}, getattr(a, 'auto_area', None)))   # O665
    for i, e in enumerate(entries):
        bots.append(TesterBot(i, e, a, n, results, class_spells(spells, model, by_id.get(e['vocation'], ''), e['level'],
                                                               (getattr(a, 'auto_table', None), getattr(a, 'auto_names', None) or {},
                                                                getattr(a, 'auto_area', None)))))
        bots[-1].class_index = seen_class.get(e.get('class'), 0)
        seen_class[e.get('class')] = bots[-1].class_index + 1
    if getattr(a, 'guided', False):
        guided_setup(a, bots, results, clock)   # O820: the checklist split among the bots
    if getattr(a, 'worldwalk', False):
        worldwalk_setup(a, bots, results, clock)   # O985: the campaign world's regions split among the bots
    saver = asyncio.ensure_future(save_results_loop(a, results))
    liver = asyncio.ensure_future(live_loop(board)) if board is not None else None
    tasks = []
    for bot in bots:
        if clock['stop']:
            break
        tasks.append(asyncio.ensure_future(bot.run(clock)))
        if bot is not bots[-1]:
            await asyncio.sleep(ramp_pause(a.ramp))
    WORLDWALK['ramped'] = time.monotonic()
    await asyncio.gather(*tasks)
    guided_end(bots, results)   # O820: the rows no bot reached are SKIP "not reached"
    worldwalk_end(bots, results)   # O985: the targets no bot reached, and the verdict
    for bot in bots:
        bot.flush_keytest('the run ended before the bot was through: it was out of the game or dead')
        if bot.checks is not None and not bot.checks_flushed:
            bot.checks_flushed = True   # what it got through is kept; the rest was not run
            results.d.setdefault('checks', []).extend(r.as_dict() for r in bot.checks.results)
    saver.cancel()
    if liver is not None:
        liver.cancel()
        board.close()
    nav_total, fight_total = NV.NavStats(), {}
    for bot in bots:   # O1053: the bot map's and the fight's counters of the run
        nav_total.merge(bot.nav_stats)
        for k, v in (getattr(bot, 'tally', None) or {}).items():
            if k in FIGHT_TALLIES:
                fight_total[k] = fight_total.get(k, 0) + v
    results.d['nav'] = dict(nav_total.n, map=NAV.why, regions=NAV.nav.comps if NAV.nav else None,
                            ways=len(NAV.nav.portals) if NAV.nav else None, fight=fight_total)
    results.d['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
    save_results(a, results)
    a.no_unique = results.d.get('no_unique', 0)
    results.close()
    # the report of the run, written next to its activity log (the server log is read up to now)
    try:
        write_private(a.activity[:-len('.log')] + '-report.txt', report_text(a))
    except Exception as e:  # noqa: BLE001 - the run itself is over and saved; the owner can still run report
        print('report file not written: %s' % e, flush=True)
    print('run over: %d logins, %d deaths, %d kicks kinds; report: testers.py report' % (
        results.d['logins'], results.d['deaths'], len(results.d['kicks'])), flush=True)
    for name, v in sorted((results.d.get('shield') or {}).items()):   # O983: the mana shield on the console too
        print('mana shield %s: %d cast(s), %d confirmed, %d not confirmed, %d flee(s) on mana' % (
            name, v.get('cast', 0), v.get('up', 0), v.get('unheard', 0), v.get('flee', 0)), flush=True)


ONLINE_FRESH = 90  # seconds: an older online count in run.json is from a run that is no longer saving (status says 0)


def save_results(a, results):
    n = len(ONLINE)
    results.d['online'] = n
    results.d['online_at'] = int(time.time())
    results.d['online_peak'] = max(n, results.d.get('online_peak', 0))
    write_private(os.path.join(a.state, 'run.json'), json.dumps(results.d, indent=1, sort_keys=True))


def open_board(a):
    """O727: the live board of the run (the staff map, server/README.md "Bot live map (O727)"), None with --no-live or when the folder cannot be made.
    The files of an earlier run are removed first; a journey run also loads the model's minutes per level, for the exp an hour of its hunts"""
    folder = getattr(a, 'live_dir', '') or ''
    if getattr(a, 'no_live', False) or not folder:
        return None
    try:
        board = BL.BotBoard(folder)
        board.clear_folder()
    except OSError as e:
        print('live map off: cannot use %s (%s)' % (folder, e), flush=True)
        return None
    a.live_curve = None
    if getattr(a, 'journey', False):
        try:
            a.live_curve = TJ.curve_for(2200)
        except Exception:  # noqa: BLE001 - no Lua installed: the hunts' why has no exp an hour
            a.live_curve = None
    print('live map: the bots publish their state in %s' % folder, flush=True)
    return board


async def live_loop(board):
    while True:
        await asyncio.sleep(LIVE_EVERY)
        board.flush()


async def save_results_loop(a, results):
    tick = 0
    while True:
        await asyncio.sleep(15)
        save_results(a, results)
        tick += 1
        if tick % 4 == 0:  # once a minute the activity log gets the count too
            results.log(None, 'online', '%d testers in game (peak %d)' % (results.d['online'], results.d['online_peak']))


def run(a):
    if a.count is not None and not 1 <= a.count <= TC.MAX_BOTS:
        sys.exit('--count 1..%d' % TC.MAX_BOTS)
    if not 1 <= a.minutes <= 24 * 60:
        sys.exit('--minutes 1..1440')
    cfg_path = os.path.join(a.server_dir, 'config.lua')
    cfg = LT.read_text(cfg_path) if os.path.exists(cfg_path) else ''
    if dev_key_allowed(cfg):
        sys.exit('config.lua has clientGuardAllowDevKey = true: never on the live server; the testers refuse to run')
    if a.host.startswith('127.') and binds_only_global(cfg):
        sys.exit('config.lua has bindOnlyGlobalAddress = true: the bots cannot connect over 127.x (give --host)')
    TWW.OWN_GOLD[0], TWW.OWN_LOOT[0] = bool(getattr(a, 'own_gold', False)), bool(getattr(a, 'own_loot', False))   # O1308
    TWW.OWN_FLEE[0] = getattr(a, 'own_flee', None) or 'act'
    a.guard_key = read_key_file(a.key_file)
    a.client_build = guard_build(cfg, lambda path: LT.read_text(os.path.join(a.server_dir, path)))
    print('client build %d (clientGuardBuilds / min_package of clientGuardManifest)' % a.client_build, flush=True)
    a.client_id = LT.GUARD_TAG << 16 | a.client_build
    a.no_source_ips = False
    a.game_port = 0
    a.login_timeout = 30.0
    a.ops = load_ops(a.server_dir)
    a.orb_ids = TH.load_orb_ids(a.server_dir)   # O807: crafting orbs go to the depot
    a.client_pair = STY.live_pair(cfg)   # O812: the pair the shipped client is on (the looks the bots may wear)
    a.ach_defs = CDX.load_achievements(a.server_dir)   # O813: the achievement list of the server (stat, target, English texts)
    a.events_cfg, a.events_pt = EV.load_config(a.server_dir), EV.load_pt(a.server_dir)   # O817: the event rules and their pt-BR lines
    a.next_request = None
    a.on_answer = None
    a.scenarios_runner = None
    a.keytest_table = {}
    a.checks_rotation = None
    a.checks_spells = {}
    a.checks_equip = None
    a.checks_weapons = None   # O665
    a.auto_table, a.auto_names = None, {}   # O663: the Auto setup rotation the bots cast (autorotation_data.lua), set below
    a.checks_timers = None
    if a.checks or getattr(a, 'guided', False):   # O820: the guided run plays the checks as rows
        rot = os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'game_helperrotation', 'autorotation_data.lua')
        if os.path.exists(rot):
            a.checks_rotation = TX.load_table(rot)
        sup = os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'game_helpersupport', 'supportspells.lua')
        if os.path.exists(sup):
            a.checks_timers = TX.load_timer_ids(sup)
        vocs = LT.parse_vocations(LT.read_text(os.path.join(a.server_dir, 'data', 'XML', 'vocations.xml')))
        a.checks_spells = load_check_spells(a.server_dir, vocs)
    if a.checks or getattr(a, 'guided', False) or getattr(a, 'worldwalk', None):   # the story bot buys its own weapon too (story_weapon)
        a.checks_equip = TX.load_equip_rules(a.server_dir)   # O663: the weapons a class may wear
        a.checks_weapons = TW.load_weapon_stats(a.server_dir) or None   # O665: what a weapon is worth to the class's spells
    rot663 = os.path.join(HERE, '..', '..', 'client', 'overlay', 'modules', 'game_helperrotation', 'autorotation_data.lua')
    if os.path.exists(rot663) and a.server_dir:   # O663: the bots cast the preset of Auto setup, like the player the balance models measured
        try:
            a.auto_table = TX.load_table(rot663)
            a.auto_area = TC.load_area(rot663)   # O665: which spells the button puts first
            a.auto_names = {sid: s['name'] for sid, s in load_check_spells(
                a.server_dir, LT.parse_vocations(LT.read_text(os.path.join(a.server_dir, 'data', 'XML', 'vocations.xml')))).items()}
        except (OSError, ValueError):
            a.auto_table, a.auto_names = None, {}
    a.trade_equip = None
    if getattr(a, 'walk', False) and not a.closed and not getattr(a, 'journey', False) and not getattr(a, 'video', False):
        a.trade_equip = TX.load_equip_rules(a.server_dir)   # O805: which class may wear a piece a bot trades away
    a.backpack_client_id = 0
    a.after_login = ''
    a.closed_plan = {'guilds': [], 'of': {}}
    if a.scenarios:
        import tester_scenarios as TS  # the coverage layer (server/tools/tester_scenarios.py)
        TS.attach(a, a.scenarios)
        a.keytest_table = TS.load(a.scenarios).get('keytest') or {}
    if a.keystones and not a.scenarios:
        sys.exit('--keystones needs --scenarios tester_scenarios.json (the table of keystones and masteries)')
    st = load_state(a.state)
    entries = [b for b in st.get('bots', []) if b.get('player_id') and safe_name(b['name']) and safe_account(b['account'])]
    if not entries:
        sys.exit('no testers in %s: run setup first' % state_path(a.state))
    entries = entries[:min(a.count or len(entries), TC.MAX_BOTS)]
    if a.closed:
        closed_start(a, entries, st)
    guild_finish(a, entries, 'start')   # O808: tester guilds left by an older walking run
    if a.rsa_key == '':
        # the login key the server really uses (rsaKeyFile, patch 0046), not key.pem: with another key every login block
        # is unreadable and the server closes the connection without a word
        path, configured = login_key_file(cfg, a.server_dir)
        if os.path.exists(path):
            a.rsa_key = path
        elif configured:
            sys.exit('the login key of rsaKeyFile is missing: %s' % path)
    print('login key %s' % (a.rsa_key or 'the standard open-server key'), flush=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    a.activity = os.path.join(a.state, 'runs', 'run-%s.log' % stamp)
    prune_runs(os.path.join(a.state, 'runs'), KEEP_RUNS - 1)
    st['run'] = {'started': int(time.time()), 'minutes': a.minutes, 'count': len(entries), 'log': a.log,
                 'activity': a.activity,
                 'log_offset': os.path.getsize(a.log) if a.log and os.path.exists(a.log) else 0,
                 'scenarios': os.path.abspath(a.scenarios) if a.scenarios else ''}
    save_state(a.state, st)
    print('%d testers for %d minutes (Ctrl+C or SIGTERM ends early)' % (len(entries), a.minutes), flush=True)
    try:
        asyncio.run(run_bots(a, entries))
    finally:
        if a.closed:
            closed_finish(a, entries)
        elif getattr(a, 'walk', False):
            market_finish(a)
        guild_finish(a, entries)   # O808: the run's tester guilds and wars
        if getattr(a, 'pvp_played', False):
            pvp_finish(a, entries)   # O811: the walking run's tester arena records, ratings, honor and Marches rows
    if getattr(a, 'no_unique', 0):
        sys.exit(NO_UNIQUE_EXIT)   # O1303: after the report and the clean-up


# ------------------------------------------------------------------------------------------------ report
def read_log_since(path, offset):
    if not path or not os.path.exists(path):
        return []
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        if offset <= size:
            f.seek(offset)
        return f.read().decode('utf-8', 'replace').splitlines()


KEEP_RUNS = 20  # runs kept in runs/ (activity log and report each)


def prune_runs(folder, keep):
    """keep the newest `keep` runs of runs/ (run-<stamp>.log and run-<stamp>-report.txt)"""
    try:
        names = os.listdir(folder)
    except OSError:
        return
    stamps = sorted({n[4:19] for n in names if re.match(r'^run-\d{8}-\d{6}(\.log|-report\.txt)$', n)})
    for old in stamps[:max(0, len(stamps) - keep)]:
        for n in ('run-%s.log' % old, 'run-%s-report.txt' % old):
            try:
                os.remove(os.path.join(folder, n))
            except OSError:
                pass


def report(a):
    sys.stdout.write(report_text(a))


def previous_report(state, activity):
    """(text, ' of <stamp>') of the newest report file in runs/ that is older than the run of `activity` (O584: the diff); ('', '')
    when there is none"""
    folder = os.path.join(state, 'runs')
    mine = re.search(r'run-(\d{8}-\d{6})', activity or '')
    try:
        names = os.listdir(folder)
    except OSError:
        return '', ''
    stamps = sorted(n[4:19] for n in names if re.match(r'^run-\d{8}-\d{6}-report\.txt$', n)
                    and (not mine or n[4:19] < mine.group(1)))
    if not stamps:
        return '', ''
    try:
        with open(os.path.join(folder, 'run-%s-report.txt' % stamps[-1]), encoding='utf-8', errors='replace') as f:
            return f.read(), ' of ' + stamps[-1]
    except OSError:
        return '', ''


def report_text(a):
    st = load_state(a.state)
    r = st.get('run') or {}
    try:
        with open(os.path.join(a.state, 'run.json')) as f:
            res = json.load(f)
    except (OSError, ValueError):
        res = {}
    log = a.log or r.get('log') or ''
    lines = read_log_since(log, int(r.get('log_offset', 0)))
    parsed = TC.parse_log(lines)
    table = a.scenarios or r.get('scenarios') or ''
    if table and os.path.exists(table):
        import tester_scenarios as TS  # the per-system coverage: tried, ok, refused, log errors, never reached and why
        res['coverage'] = TS.merge(TS.load(table), res.get('coverage') or {}, parsed, res.get('checks'))
    prev, prev_title = previous_report(a.state, r.get('activity'))
    text = TC.build_report(res, parsed, prev, prev_title)
    if res.get('journey'):   # O654: minutes per level against tools/progression_model.lua --curve-json
        try:
            top = max(int(j.get('level') or 1) for j in res['journey'].values()) + 1
            text += '\n'.join(TJ.report_lines(res['journey'], TJ.curve_for(top))) + '\n'
        except (ValueError, TypeError, OSError, AttributeError) as e:
            text += '(journey section not written: %s)\n' % e
    if res.get('nav'):   # O1053: the bot map and the fight as a good player plays it
        text += '\n'.join(nav_report_lines(res['nav'])) + '\n'
    if res.get('shield'):   # O983: the mana shield casts, the casts the server confirmed, the flees on mana
        text += '\n'.join(TC.shield_report_lines(res['shield'])) + '\n'
    if res.get('explore'):   # O803: the walks, the decisions, the map coverage and the exploration findings
        text += '\n'.join(TE.report_lines(res['explore'])) + '\n'
    if res.get('timeuse'):   # O819: field / town / talk / rest / idle, the idle spots, the needs put aside, the guards
        text += '\n'.join(TU.report_lines(res['timeuse'])) + '\n'
    if res.get('social'):   # O804: parties, shared experience, lines said and heard, the findings of both
        text += '\n'.join(SOC.report_lines(res['social'])) + '\n'
    if res.get('quests'):   # O806: the NPCs talked to, the keywords, the quests and their findings
        text += '\n'.join(TQ.report_lines(res['quests'])) + '\n'
    if res.get('trade'):   # O805: the market and the trades between bots, the findings of both
        text += '\n'.join(TT.report_lines(res['trade'])) + '\n'
    if res.get('home'):   # O807: depot visits, bank moves proved, houses
        text += '\n'.join(TH.report_lines(res['home'])) + '\n'
    if res.get('guilds'):   # O808: tester guilds, ranks, the bank, the hall, wars and their findings
        text += '\n'.join(TG.report_lines(res['guilds'])) + '\n'
    if res.get('groupruns'):   # O809: dungeons, raids and the solo runs, their times against the models, deaths, rewards, findings
        text += '\n'.join(GC.report_lines(res['groupruns'])) + '\n'
    if res.get('pvp'):   # O811: matches, results against pvp_model.py, time to kill, ratings, findings
        pv = res['pvp']
        model, why = PVP.model_rows() if pv.get('duels') or pv.get('kills') else (None, 'no duel or kill to compare')
        text += '\n'.join(PVP.report_lines(pv, model, why)) + '\n'
    if res.get('style'):   # O812: mounts ridden, the speed check, looks and cosmetics worn, unlocks, the findings
        text += '\n'.join(STY.report_lines(res['style'])) + '\n'
    if res.get('craft'):   # O810: professions, gathers, crafts, orbs, salvage, gambles, fusions, the exchange, gold, findings
        text += '\n'.join(CR.report_lines(res['craft'])) + '\n'
    if res.get('shops'):   # O814: visits per shop NPC, bought / sold and gold, the exchanges, the findings
        text += '\n'.join(SH.report_lines(res['shops'])) + '\n'
    if res.get('wager'):   # O816: spins per roulette, prizes and shares against the weights, the Gambler's gold, pieces and rarities, findings
        text += '\n'.join(WG.report_lines(res['wager'], wager_book()['roulettes'])) + '\n'
    if res.get('codex'):   # O813: Codex entries read, Bestiary unlocks seen, achievements progressed / earned, titles, the findings
        text += '\n'.join(CDX.report_lines(res['codex'])) + '\n'
    if res.get('events'):   # O817: events heard, joined, skipped with the reason, waves, kills, deaths, rewards, the findings
        text += '\n'.join(EV.report_lines(res['events'])) + '\n'
    if res.get('auction'):   # O815: the Character Bazaar (spares, the lock, bids, the settle, the accounts) and the market deeper, findings
        text += '\n'.join(TA.report_lines(res['auction'])) + '\n'
    if res.get('guided'):   # O820: the checklist of the guided run: FAIL rows first, the table, the totals
        text += '\n'.join(TGD.report_lines(res['guided'])) + '\n'
    if res.get('worldwalk'):   # O985: the whole-world walk: verdict, targets by kind, FAIL rows, the split
        text += '\n'.join(TWW.report_lines(res['worldwalk'])) + '\n'
    if res.get('daily'):   # O818: daily claims and streaks, pass tiers and claims, tasks done and counted, the findings
        text += '\n'.join(DLY.report_lines(res['daily'])) + '\n'
    if not log:
        text += '(no server log given: --log)\n'
    if r.get('activity'):
        text += 'every action and error of the run: %s (chaos-ctl.sh testers log)\n' % r['activity']
    return text


def status(a):
    """key=value lines for chaos-ctl.sh testers status: testers in the state, the last run's numbers"""
    st = load_state(a.state)
    r = st.get('run') or {}
    try:
        with open(os.path.join(a.state, 'run.json')) as f:
            res = json.load(f)
    except (OSError, ValueError):
        res = {}
    print('bots=%d' % len([b for b in st.get('bots', []) if b.get('player_id')]))
    print('minutes=%s' % r.get('minutes', ''))
    fresh = time.time() - int(res.get('online_at', 0) or 0) <= ONLINE_FRESH
    print('online=%d' % (int(res.get('online', 0) or 0) if fresh else 0))
    print('online_peak=%s' % res.get('online_peak', 0))
    print('logins=%s' % res.get('logins', 0))
    print('deaths=%s' % res.get('deaths', 0))


# ------------------------------------------------------------------------------------------------ main
class Args:
    pass


def parse(argv):
    if not argv or argv[0] not in ('setup', 'run', 'report', 'cleanup', 'status'):
        print(__doc__)
        sys.exit(2)
    a = Args()
    a.cmd = argv[0]
    defaults = {'--count': TC.DEFAULT_BOTS if a.cmd == 'setup' else None, '--state': DEFAULT_STATE, '--server-dir': '',
                '--levels': ','.join(str(v) for v in LEVELS), '--classes': 'auto', '--hash-iterations': 120000, '--town': 1,
                '--minutes': TC.DEFAULT_MINUTES, '--host': '127.0.0.1', '--port': 7171, '--log': '',
                '--key-file': '', '--rsa-key': '', '--scenarios': '', '--ramp': 1.0, '--kick-wait': KICK_WAIT, '--only': '', '--retreat-at': 0, '--prep-minutes': 0, '--live-dir': '',
                '--boss': '', '--own-flee': '', '--story-act': -1, '--story-end': -1,
                '--site': os.environ.get('CHAOS_SITE_DIR') or '/var/www/chaos'}
    types = {'--count': int, '--hash-iterations': int, '--town': int, '--minutes': int, '--port': int, '--ramp': float, '--kick-wait': int, '--retreat-at': int, '--prep-minutes': int,
             '--story-act': int, '--story-end': int}
    vals = dict(defaults)
    flags = {'--yes': False, '--dry-run': False, '--keystones': False, '--checks': False, '--closed': False, '--journey': False, '--no-gear': False, '--video': False, '--no-live': False, '--no-nav': False, '--teleports': False, '--guided': False, '--worldwalk': False, '--need-unique': False, '--need-kit': False, '--own-gold': False, '--own-loot': False}
    i = 1
    while i < len(argv):
        k = argv[i]
        if k in flags:
            flags[k] = True
        elif k in vals and i + 1 < len(argv):
            try:
                vals[k] = types.get(k, str)(argv[i + 1])
            except ValueError:
                sys.exit('%s: not a number' % k)
            i += 1
        elif k in ('--client-key', '--dev-key'):
            sys.exit('%s: the testers read the key only from --key-file (a root-only file), never the command line' % k)
        else:
            sys.exit('unknown option %s' % k)
        i += 1
    for k, v in vals.items():
        setattr(a, k.lstrip('-').replace('-', '_'), v)
    a.yes, a.dry, a.keystones, a.checks = flags['--yes'], flags['--dry-run'], flags['--keystones'], flags['--checks']
    a.closed = flags['--closed']
    a.journey = flags['--journey']
    a.video = flags['--video']
    a.no_live = flags['--no-live']
    a.no_nav = flags['--no-nav']   # O1053: no bot map (the bots walk on the helper's paths only)
    a.walk = not flags['--teleports']   # O803: the bots walk and decide by their needs; --teleports is the run of before (helper teleports, fixed weights)
    if a.cmd == 'run' and not a.live_dir and a.server_dir:
        a.live_dir = os.path.join(a.server_dir, 'data', 'chaos_botlive')   # O727: where the staff page reads (website botmap_lib.php)
    if a.video and not (a.checks and a.closed and a.only == 'pinnacle_party'):
        sys.exit('--video is the run of the boss video: with --checks --closed --only pinnacle_party (server/README.md "Malgrath fight video (O689)")')
    if not 0 <= a.prep_minutes <= 1440:
        sys.exit('--prep-minutes 1..1440 (0 or no option is 120)')
    TX.set_video(a.video, a.prep_minutes)   # O689: the retry, the wait for members, no hunt
    if not 0 <= a.retreat_at <= 99:
        sys.exit('--retreat-at 1..99 (percent health; 0 or no option is the usual 30)')
    TX.set_retreat_at(a.retreat_at)   # O662: the scenario of a second retreat (0 = the usual 30 percent)
    try:
        TX.set_boss(a.boss)   # O981 b: boss_copy_walk asks for that boss by name (an act boss too)
    except ValueError as e:
        sys.exit(str(e))
    a.guided = flags['--guided']   # O820: 4 bots (or --count N) walk the checklist of tester_guided.py
    if a.guided and (a.journey or a.keystones or a.video or a.checks):
        sys.exit('--guided is a run of its own: not with --journey, --keystones, --video or --checks (it plays the checks as rows; '
                 'server/README.md "Guided tester run (O820)")')
    if a.guided and a.cmd == 'run' and a.count is None:
        a.count = TGD.BOTS
    a.worldwalk = flags['--worldwalk']   # O985: the bots walk the whole campaign world by region (tester_worldwalk.py)
    if a.worldwalk and (a.guided or a.journey or a.keystones or a.video or a.checks):
        sys.exit('--worldwalk is a run of its own: not with --guided, --journey, --keystones, --video or --checks '
                 '(server/README.md "Whole-world walk of the campaign map (O985)")')
    if a.worldwalk and a.cmd == 'run' and not a.closed:
        sys.exit('--worldwalk needs --closed (its gate test and its steps to a region are TEST ONLY)')
    if a.worldwalk and a.cmd == 'run' and a.count is None:
        a.count = TWW.BOTS
    if a.story_act >= 0 and not (a.cmd == 'setup' and a.worldwalk):
        sys.exit('--story-act N is a setup option of a world walk: setup --worldwalk --story-act N (0 the prologue .. 6 Act VI)')
    if a.story_end >= 0 and not (a.cmd == 'run' and a.worldwalk and a.only == 'story'):
        sys.exit('--story-end N is a run option of the story walk: run --worldwalk --only story --story-end N')
    a.need_unique = flags['--need-unique']   # O1303: Act I of the campaign: a bot without its first unique in the hand ends the run at once
    if a.need_unique and not (a.cmd == 'run' and a.worldwalk and a.only == 'story'):
        sys.exit('--need-unique is a run option of the story walk: run --worldwalk --only story --need-unique')
    a.own_gold = flags['--own-gold']   # O1308: Act I on what a player has after the prologue: setup gives its pay, run keeps the purse rules (TWW.OWN_GOLD)
    if a.own_gold and not (a.worldwalk and (a.cmd == 'setup' and a.story_act == 1 or a.cmd == 'run' and a.only == 'story')):
        sys.exit('--own-gold goes with Act I: setup --worldwalk --story-act 1 --own-gold, then run --worldwalk --only story --own-gold')
    a.own_loot = flags['--own-loot']   # O1308: the loot filter of a player who loots everything and sells it, for a comparison
    if a.own_loot and not (a.own_gold and a.cmd == 'run'):
        sys.exit('--own-loot goes with run ... --own-gold')
    if a.own_flee not in ('', 'act', 'note') or a.own_flee and not (a.own_gold and a.cmd == 'run'):   # O1311
        sys.exit('--own-flee act | note goes with run ... --own-gold')
    a.need_kit = flags['--need-kit']   # O1307: Acts II to VI: a bot that does not wear every piece of its act's set ends the run at once
    if a.need_kit and not (a.cmd == 'run' and a.worldwalk and a.only == 'story'):
        sys.exit('--need-kit is a run option of the story walk: run --worldwalk --only story --need-kit')
    a.no_gear = flags['--no-gear']   # O658: no gear-up before the hard checks (the old gearless run, for a comparison)
    if a.journey and (a.keystones or a.checks or a.closed):
        sys.exit('--journey is a run of its own: not with --keystones, --checks or --closed (server/README.md "The levelling journey on foot (O654)")')
    if a.journey and a.cmd == 'setup':
        a.town = TJ.TOWN   # the teleport room and its hunts are Cinderhold's
    if a.hash_iterations < 1:
        sys.exit('--hash-iterations: at least 1 (as the server passwordHashIterations); testers never use SHA-1')
    if a.cmd in ('setup', 'run') and not a.server_dir:
        sys.exit('--server-dir SERVER (the installed server folder) is required')
    if a.cmd == 'run' and not a.key_file:
        sys.exit('--key-file FILE is required (server/README.md "Tester bots")')
    return a


def main(argv):
    a = parse(argv)
    {'setup': setup, 'run': run, 'report': report, 'cleanup': cleanup, 'status': status}[a.cmd](a)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
