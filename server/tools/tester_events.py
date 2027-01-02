#!/usr/bin/env python3
"""Tester bots take part in the events and the invasions like players (O817, server/README.md "Bots in events and invasions (O817)").

Pure logic, seeded, no network: testers.py calls it from a walking bot (not --teleports, closed test mode, the journey or the video run;
never a bot a check or PARTY_BUSY holds).

  * Hearing: the bot learns of an event the way a person does: the broadcast lines (EVENT_ADVANCE, STATUS_WARNING), the toasts of the
    notification opcode (action `invasion` / `worldevent`), the invasion HUD (opcode invasion `hud`) and the upcoming events window
    (opcode invasion `calendar`). `hear` reads a line in English or pt-BR by the templates of the event files (TEMPLATES, held to the Lua
    sources by the test) and names the event, its phase and its facts (area, minutes, wave).
  * Deciding (`decide`): by level (the event's minimum, the invasion's band around its area level), personality (a hunter drops a hunt for
    an invasion of its band, a social one goes with its O804 party, a trader seldom), and what it is doing (a group run, a duel, a deal keep
    it). An event the server keeps the testers out of (the world boss, the Haunted Harvest, the Christmas tree, a world goblin: their
    rewards are the players') is heard and skipped with that reason. An event whose reward the players share (an invasion, a goblin) is
    left to them while a real player is there (the invasion probe's `players`), unless closed test mode is on: the bot steps back (counted).
  * Invasions: the bot walks to the area on foot (the engine path; no path even from the temple: a finding), fights with its own rotation
    by the checks' chase loop (tester_checks.chase_play: the guide, the retreat rule of O658 / O659), stays until the end or its budget and
    keeps the waves, kills, time and deaths (InvasionWatch). Its hits on an invader are cancelled (O650): it is in no contribution book and
    the server gives it no reward.
  * Weekly things (`do_weekly` in testers.py): the weekly chest window (a tester is credited nothing), the weekly class board (no tester on
    it), each reset time against its rule in Brasilia time; the Weekly Challenge through the closed check's own play (tester_checks.check_weekly_challenge, O651).
  * Findings: an event announced and not reachable, a reward to a tester or a reward given twice, a wave that never ends or never comes,
    an invader outside its area, a start outside the schedule (Brasilia time), event text with nil / %s / {name} or without pt-BR, a weekly
    reset not at its time, a tester credited or listed where the players compete.

Public results stay the players': the invasion book and its HUD top, the world boss arena, the harvest, the Christmas tree, the goblin
board, the weekly chest, the Weekly Challenge and weekly class boards, the season ladders, the records and the Chronicle leave testers out
(O650 / O651, Chaos.isTester); O817 adds the community goal (community.lua: no points, no top place) and the invasion's wave size (the
testers near an area no longer make the waves and the boss bigger).

The season pass and the daily rewards are O818 (tester_daily.py), not this module.

O829, the scheduled mini-events (minievents.lua): heard from the broadcasts and the toasts (warn 10 and 1 minutes before, start, skip,
end, reward); the names of the eight kinds keep a line of another event from being read as one. They are the players': the server
refuses a tester's join outside closed test mode, so the bot skips them with that reason; in closed mode it decides by level (the free-
for-all needs level 150) and personality (a hunter takes the Ember Rush, the Champion Hunt and the free-for-all, a trader or an explorer
the Gathering Race; the Profession Surge needs no joining, the three arena games of O1349 are left to the players) and joins by the HUD's Join (opcode 251 `minijoin`). A start is checked against the slots of
minievents_config.lua in Brasilia time.
"""
import calendar
import os
import re
import time

import tester_codex as CDX
import tester_social as SOC

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..')
CHAOS = os.path.join('data', 'scripts', 'chaos')
PT_FILE = os.path.join(CHAOS, 'i18n_strings.lua')

BRT = -3 * 3600             # Brasilia time: UTC-3, no summer time (xmas_decor_config.lua utcOffsetHours; the server's zone, O439)
START_SLACK = 5 * 60        # a scheduled start may be heard this long after its minute
RESET_SLACK = 180           # seconds a reset time of a window may differ from its rule
WAVE_GRACE = 90             # seconds past maxWaveSeconds / firstWaveSeconds before a wave is judged stuck or missing
AREA_MARGIN = 3             # tiles an invader may stand outside its area (the edge rows, a step)
BUDGET = (240.0, 600.0)     # seconds a bot stays at an invasion: a trader's short look .. a hunter's whole fight
WEEKLY_GAP = 1800.0         # seconds between two looks at the weekly windows
WEEKLY_FIRST = 240.0        # the first look this long after the login
JOIN_EARLY = 60.0           # a warned invasion: the bot sets off this long before the start
REWARD_WAIT = 3.0           # seconds the bot waits for the reward lines after an end
WINDOW_WAIT = 4.0           # seconds a weekly window may take to answer
CHALLENGE_CHANCE = 0.25     # the share of weekly looks that play the Weekly Challenge (once a run per bot)

# (kind, phase, English template): the event lines of the server (held to the Lua files by tester_events_test.py)
TEMPLATES = (
    ('invasion', 'warn', 'The %s gathers: %s will be invaded in %d minute%s!'),
    ('invasion', 'warn', 'The %s and the %s gather: both will fall on %s in %d minute%s!'),
    ('invasion', 'start', 'INVASION! The %s attacks %s! Defend %s: %d waves in %d minutes, the last one led by their warlord.'),
    ('invasion', 'start', 'CLASH! The %s and the %s both march on %s and fight each other on the way! Defend %s: %d waves in %d minutes, '
                          'each horde led by its warlord.'),
    ('invasion', 'wave', 'Wave %d of %d: %d %s reach %s!'),
    ('invasion', 'wave', 'Wave %d of %d: %s leads the last assault on %s!'),
    ('invasion', 'wave', 'Wave %d of %d: %s and %s lead the last assault on %s!'),
    ('invasion', 'end', 'VICTORY! %s held: the %s is broken in %s. Top defenders: %s.'),
    ('invasion', 'end', 'VICTORY! %s held: the %s and the %s are broken in %s. Top defenders: %s.'),
    ('invasion', 'end', 'DEFEAT! %s %s. The %s occupies it for %d minutes: slay the occupiers to free it.'),
    ('invasion', 'end', '%s is liberated! The last occupier is slain (%d defender%s rewarded).'),
    ('invasion', 'end', 'The %s withdraws from %s.'),
    ('invasion', 'cancel', 'The invasion of %s was called off.'),
    ('invasion', 'cancel', 'The %s turns back from %s: too few defenders are awake to make a fight of it.'),
    ('invasion', 'reward', 'Invasion reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s'),
    ('invasion', 'reward', 'Liberation reward (rank %d, %d%% of the defence): %d gold to your bank%s%s.%s'),
    ('worldboss', 'warn', 'A world boss awakens in %d minute(s)%s! Portals will open in the main city.'),
    ('worldboss', 'start', 'WORLD BOSS: %s Portals are open in the main city for %d minutes (level %d+). The boss appears in %d seconds.'),
    ('worldboss', 'boss', '%s has appeared in the world boss arena! You have %d minutes to bring it down.'),
    ('worldboss', 'end', '%s has been slain by %d champion(s) in %dm %02ds! %s Everyone inside returns home in %d seconds.'),
    ('worldboss', 'end', '%s was not defeated in time and withdraws. The world boss event is over.'),
    ('worldboss', 'end', 'The world boss event was stopped by the staff.'),
    ('worldboss', 'cancel', 'The world boss could not appear. The event is cancelled.'),
    ('worldboss', 'refused', "The world boss is the players' event: the testers do not enter it."),
    ('goblin', 'start', 'A %s appears!'),
    ('harvest', 'open', 'The Haunted Harvest has begun! Harvest Portals stand in the main city.'),
    ('harvest', 'close', 'The Haunted Harvest is over. The village sleeps until next year.'),
    ('harvest', 'refused', "The Haunted Harvest is the players' event: the testers stay out of it."),
    ('xmas', 'open', "The Christmas event has begun! Use the great Christmas tree near the temple of %s for a daily gift."),
    ('xmas', 'close', 'The Christmas event is over. Merry Christmas, and see you next year!'),
    ('xmas', 'refused', "The Christmas event is the players' event: the testers stay out of it."),
    ('carnaval', 'open', 'The Ember Carnival has begun! Masked revelers roam the hunts, and a parade leaves every temple at 20:00.'),
    ('carnaval', 'close', 'The Ember Carnival is over. The masks come off until next year.'),
    ('carnaval', 'refused', "The Ember Carnival is the players' event: the testers stay out of it."),
    ('storm', 'start', 'A Chaos Storm rages over %s until %s: magic, rare and legendary monsters appear %s times as often there.'),
    ('golden', 'start', 'Golden Hour in %s until %s: +%d%% loot from every monster there.'),
    ('merchant', 'start', 'A Wandering Merchant has set up shop somewhere in %s until %s: orbs and rare goods at a good price. Find him!'),
    ('merchant', 'start', 'The Wandering Merchant has set up shop somewhere in %s until %s: orbs and rare goods, one of each per customer. '
                          'Find him!'),
    ('worldevent', 'end', 'The %s in %s is over.'),
    # O829: the scheduled mini-events (minievents.lua); hear() takes them only when the first %s is a mini-event name (MINI_KINDS)
    ('minievent', 'warn', '%s in %d minute%s! %s Join from its window or walk in.'),
    ('minievent', 'warn', '%s in %d minute%s! %s Wait in a protection zone: the door is open for one minute.'),
    ('minievent', 'start', '%s has begun! %s'),
    ('minievent', 'end', 'The %s is over. Top: %s. Players rewarded: %d.'),
    ('minievent', 'end', 'The %s is over.'),
    ('minievent', 'cancel', 'The %s was stopped.'),
    ('minievent', 'cancel', 'The %s is skipped: %s is running. The next one comes as planned.'),
    ('minievent', 'reward', '%s reward (rank %d, %d%% of the score): %d gold to your bank%s%s.'),
    ('minievent', 'refused', "The mini-events are the players': the testers stay out of them."),
)
# O829: the names of the mini-event kinds (minievents_config.lua kinds[*].name; proper names, the same in pt-BR) -> the kind
MINI_KINDS = {'Ember Rush': 'emberrush', 'Champion Hunt': 'champion', 'Gathering Race': 'gathering', 'Arena Free-for-all': 'ffa',
              'Profession Surge': 'surge', 'Soot Swarm': 'survival', 'Safe Ground': 'safetiles', 'Fire Rain': 'firerain'}
MINI_ARENA = ('survival', 'safetiles', 'firerain')   # O1349: games of quick steps on a screen, which a bot does not play
# the share of each personality's pull toward a kind (decide): the fight kinds pull a hunter, the race a trader and an explorer
MINI_PULL = {'emberrush': {'hunter': 0.6, 'social': 0.3, 'explorer': 0.2, 'trader': 0.1},
             'champion': {'hunter': 0.7, 'social': 0.35, 'explorer': 0.15, 'trader': 0.0},
             'gathering': {'hunter': 0.05, 'social': 0.15, 'explorer': 0.45, 'trader': 0.6},
             'ffa': {'hunter': 0.55, 'social': 0.35, 'explorer': 0.05, 'trader': 0.0}}
# the events the server keeps the testers out of (O595 / O650): heard, skipped with the server's own reason
PLAYERS_ONLY = {
    'worldboss': "the world boss is the players' event: its portal turns a tester back (worldboss.lua, O595)",
    'harvest': "the Haunted Harvest is the players' event: every use refuses a tester (harvest_event.lua, O650)",
    'xmas': "the Christmas tree's gift and exchange are the players': they refuse a tester (xmas_event.lua); its monsters are fought "
            'in the hunts',
    'carnaval': "the Ember Carnival's parade gift, King Momo's exchange and the revelers' confete are the players': they refuse or skip "
                'a tester (carnaval.lua, O923); its revelers are fought in the hunts',
    'goblin': "a goblin of the world is the players' (a tester's hit is cancelled, O650); the testers' own goblin is the closed mode's",
}
SKIP_ONLY = {
    'merchant': 'the Wandering Merchant is a shop (one of each per customer): the shop errands are not this module\'s',
    'siege': "the guild siege of the players takes no tester: the testers' own siege is the closed check closed_siege (O592)",
}
# O829: a mini-event is the players' outside closed test mode (minievents.lua V.join refuses a tester)
MINI_PLAYERS = "the mini-events are the players': the server refuses a tester's join outside closed test mode (minievents.lua, O829)"
LABELS = {'invasion': 'Invasion', 'worldboss': 'World boss', 'goblin': 'Treasure goblin', 'harvest': 'Haunted Harvest', 'xmas': 'Christmas', 'carnaval': 'Ember Carnival',
          'storm': 'Chaos Storm', 'golden': 'Golden Hour', 'merchant': 'Wandering Merchant', 'worldevent': 'World event', 'siege': 'Guild siege',
          'weekly': 'Weekly windows', 'minievent': 'Mini-event'}

LINES = {
    'event_go': {'pt': ['bora defender {what}', 'invasao em {what}, to indo', 'partiu {what}'],
                 'en': ['heading to defend {what}', 'invasion at {what}, on my way', 'off to {what}']},
    'event_done': {'pt': ['{what} acabou', 'voltei de {what}'], 'en': ['{what} is over', 'back from {what}']},
}
for _k, _v in LINES.items():   # the talk of O804 says them (its pace, the run's cap, no repeat)
    SOC.LINES.setdefault(_k, _v)


def _token_re(part):
    if part == '%%':
        return '%'
    if part == '%s':
        return '(.*?)'   # a %s may be empty (an optional part such as the boss name)
    return r'(\d+)'


def template_re(template):
    """a compiled regex of a Lua format template: %s -> any text, %d / %02d -> digits, %% -> %; the whole line"""
    parts = re.split(r'(%%|%0?\d*d|%s)', template)
    out = []
    for p in parts:
        if re.fullmatch(r'%%|%0?\d*d|%s', p or ''):
            out.append(_token_re(p))
        else:
            out.append(re.escape(p))
    return re.compile('^' + ''.join(out) + '$')


_COMPILED = {}


def compiled(pt_map=None):
    """[(kind, phase, template, lang, regex)] of every template and its pt-BR translation (pt_map: {English: pt-BR})"""
    key = id(pt_map)
    if key in _COMPILED:
        return _COMPILED[key]
    rows = []
    for kind, phase, t in TEMPLATES:
        rows.append((kind, phase, t, 'en', template_re(t)))
        pt = (pt_map or {}).get(t)
        if pt:
            rows.append((kind, phase, t, 'pt', template_re(pt)))
    _COMPILED[key] = rows
    return rows


def load_pt(server_dir=SERVER):
    return CDX.pt_keys(os.path.join(server_dir, PT_FILE))


def pt_gaps(pt_map):
    """the event templates with no pt-BR line in i18n_strings.lua: a pt-BR player reads them in English"""
    return [t for _, _, t in TEMPLATES if t not in (pt_map or {})]


def hear(text, pt_map=None):
    """a line of the server -> {'kind', 'phase', 'args', 'lang', 'template'} when it is an event line, else None"""
    t = str(text or '').strip()
    if not t or t.startswith('[tester-'):
        return None
    for kind, phase, tpl, lang, rx in compiled(pt_map):
        m = rx.match(t)
        if m and kind == 'goblin' and 'goblin' not in m.group(1).lower():
            continue   # "A %s appears!" names other monsters too
        if m and kind == 'minievent' and phase != 'refused' and m.group(1) not in MINI_KINDS:
            continue   # "%s has begun! %s" and "The %s is over." would read other lines too: only the five names
        if m:
            return {'kind': kind, 'phase': phase, 'args': list(m.groups()), 'lang': lang, 'template': tpl}
    return None


def facts(heard):
    """the facts of a heard line: area, minutes, wave, waves (whatever it names)"""
    if not heard:
        return {}
    k, ph, a, tpl = heard['kind'], heard['phase'], heard['args'], heard['template']
    out = {}

    def num(i):
        try:
            return int(a[i])
        except (IndexError, TypeError, ValueError):
            return None
    if k == 'invasion':
        if ph == 'warn':
            out['area'] = a[1] if tpl.startswith('The %s gathers') else a[2]
            out['minutes'] = num(2) if tpl.startswith('The %s gathers') else num(3)
        elif ph == 'start':
            out['area'] = a[1] if tpl.startswith('INVASION') else a[2]
            out['waves'] = num(3) if tpl.startswith('INVASION') else num(4)
        elif ph == 'wave':
            out['wave'], out['waves'] = num(0), num(1)
            out['area'] = a[-1]
        elif ph in ('end', 'cancel') and a:
            out['area'] = a[1] if tpl.startswith('The %s ') else a[0]
    elif k == 'worldboss' and ph == 'warn':
        out['minutes'] = num(0)
    elif k in ('storm', 'golden', 'merchant'):
        out['area'] = a[0]
    elif k == 'worldevent':
        out['area'] = a[1]
    elif k == 'minievent' and ph != 'refused' and a:
        out['sub'] = MINI_KINDS.get(a[0])
        if ph == 'warn':
            out['minutes'] = num(1)
    return out


# ------------------------------------------------------------------------------------------------ the server's rules (read from the files)
def _read(server_dir, *parts):
    try:
        with open(os.path.join(server_dir, *parts), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return ''


def _num(text, rx, default):
    m = re.search(rx, text)
    return int(m.group(1)) if m else default


def load_config(server_dir=SERVER):
    """the rules a person can know of the events: the invasion schedule, random window, areas and waves (invasion_config.lua), the world
    boss hours and level (chaos_constants.lua Chaos.worldBoss), the Christmas and harvest windows, the reset hours of the weekly windows"""
    inv = {}
    try:
        inv = CDX.lua_table(_read(server_dir, CHAOS, 'invasion_config.lua')) or {}
    except Exception:   # a config the reader cannot take: the rules stay unknown (no finding from them)
        inv = {}
    areas = {}
    for a in inv.get('areas') or []:
        if isinstance(a, dict) and a.get('name') and isinstance(a.get('from'), dict) and isinstance(a.get('to'), dict):
            areas[str(a['name']).lower()] = {'key': a.get('key'), 'name': a['name'], 'level': int(a.get('level') or 0),
                                              'x1': int(a['from']['x']), 'y1': int(a['from']['y']), 'x2': int(a['to']['x']),
                                              'y2': int(a['to']['y']), 'z': int(a.get('z') or 7), 'target': a.get('target'),
                                              'enabled': a.get('enabled') is not False}
    const = _read(server_dir, CHAOS, 'chaos_constants.lua')
    wb = const[const.find('Chaos.worldBoss = {'):] if 'Chaos.worldBoss = {' in const else ''
    xmas = _read(server_dir, CHAOS, 'xmas_decor_config.lua')
    harvest = _read(server_dir, CHAOS, 'harvest_event_config.lua')
    m = re.search(r'C\.window\s*=\s*\{\s*from\s*=\s*\{\s*month\s*=\s*(\d+),\s*day\s*=\s*(\d+)\s*\},\s*to\s*=\s*\{\s*month\s*=\s*(\d+),\s*day\s*=\s*(\d+)',
                  harvest)
    mini = _read(server_dir, CHAOS, 'minievents_config.lua')
    mslots = re.search(r'\bslots\s*=\s*\{([^}]*)\}', mini)
    mffa = re.search(r'\bffa\s*=\s*\{[^\n]*minLevel\s*=\s*(\d+)', mini)
    return {
        'minievent': {'slots': re.findall(r'"(\d\d):(\d\d)"', mslots.group(1)) if mslots else [],
                      'minLevel': _num(mini, r'\n\tminLevel\s*=\s*(\d+)', 20), 'ffaLevel': int(mffa.group(1)) if mffa else 150},
        'invasion': {'schedule': inv.get('schedule') or [], 'random': inv.get('random') or {}, 'minLevel': int(inv.get('minLevel') or 0),
                     'firstWave': int(inv.get('firstWaveSeconds') or 30), 'maxWave': int((inv.get('waves') or {}).get('maxWaveSeconds') or 150),
                     'areas': areas},
        'worldboss': {'interval': _num(wb, r'intervalHours\s*=\s*(\d+)', 6), 'offset': _num(wb, r'offsetHours\s*=\s*(\d+)', 3),
                      'minLevel': _num(wb, r'minLevel\s*=\s*(\d+)', 300)},
        'xmas': (_num(xmas, r'fromMonth\s*=\s*(\d+)', 12), _num(xmas, r'fromDay\s*=\s*(\d+)', 1), _num(xmas, r'toMonth\s*=\s*(\d+)', 1),
                 _num(xmas, r'toDay\s*=\s*(\d+)', 6)),
        'harvest': tuple(int(x) for x in m.groups()) if m else (10, 25, 11, 5),
        'carnaval': _carnaval_window(_read(server_dir, CHAOS, 'carnaval_config.lua')),
        'resetHour': {'chest': _num(_read(server_dir, CHAOS, 'weeklychest_config.lua'), r'resetHour\s*=\s*(\d+)', 6),
                      'board': _num(_read(server_dir, CHAOS, 'leaderboard_config.lua'), r'resetHour\s*=\s*(\d+)', 6)},
    }


def area_of(cfg, name):
    return ((cfg or {}).get('invasion') or {}).get('areas', {}).get(str(name or '').lower())


# ------------------------------------------------------------------------------------------------ Brasilia time
def local(t):
    """a struct_time of the unix time t in Brasilia time"""
    return time.gmtime(t + BRT)


def _local_unix(y, mo, d, h=0, mi=0):
    return calendar.timegm((y, mo, d, h, mi, 0, 0, 0, 0)) - BRT


def next_reset(t, hour=0, weekly=False):
    """the unix time of the next reset after t: the next day at `hour`, or the next Monday at `hour` (Brasilia time)"""
    lt = local(t)
    base = _local_unix(lt.tm_year, lt.tm_mon, lt.tm_mday, hour)
    if weekly:
        base -= lt.tm_wday * 86400   # Monday of this week at `hour`
        while base <= t:
            base += 7 * 86400
        return base
    while base <= t:
        base += 86400
    return base


def reset_problem(name, ends_in, t, hour=0, weekly=False):
    """(kind, detail) when a window's `resetIn` / `endsIn` does not end at its rule, else None"""
    if ends_in is None:
        return None
    want = next_reset(t, hour, weekly) - t
    try:
        got = int(ends_in)
    except (TypeError, ValueError):
        return 'a weekly reset not at its time', '%s: resetIn %r is not a number' % (name, ends_in)
    if abs(got - want) > RESET_SLACK:
        return 'a weekly reset not at its time', '%s resets in %d s, its rule says %d s (%s %02d:00 Brasilia)' % (
            name, got, want, 'Monday' if weekly else 'every day', hour)
    return None


def easter(year):
    """(month, day) of Easter Sunday, the anonymous Gregorian rule (data/lib/chaos_easter.lua ChaosEaster.date)"""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    return (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1


def _carnaval_window(text):
    """carnaval_config.lua C.window: days and hours from Carnival Tuesday (Easter - 47 days), Brasilia time"""
    return (_num(text, r'startDays\s*=\s*(-?\d+)', -4), _num(text, r'startHour\s*=\s*(\d+)', 0), _num(text, r'endDays\s*=\s*(-?\d+)', 1),
            _num(text, r'endHour\s*=\s*(\d+)', 14))


def carnaval_range(year, window=(-4, 0, 1, 14)):
    """(from, to) unix times of the year's Ember Carnival: the window's days and hours from Carnival Tuesday, Brasilia time"""
    mo, d = easter(year)
    tuesday = calendar.timegm((year, mo, d, 0, 0, 0, 0, 0, 0)) - 47 * 86400 - BRT
    sd, sh, ed, eh = window
    return tuesday + sd * 86400 + sh * 3600, tuesday + ed * 86400 + eh * 3600


def _in_window(lt, window):
    fm, fd, tm, td = window
    md, a, b = (lt.tm_mon, lt.tm_mday), (fm, fd), (tm, td)
    return a <= md <= b if a <= b else (md >= a or md <= b)


def schedule_problem(kind, t, cfg):
    """(kind, detail) when an event started (or opened) at unix time t outside its schedule in Brasilia time, else None. A staff start
    (/invasion start, /worldboss start, /natal on, /harvest on, /carnaval on) explains such a start: the detail says so"""
    lt = local(t)
    clock = '%04d-%02d-%02d %02d:%02d Brasilia' % (lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, lt.tm_min)
    if kind == 'invasion':
        c = (cfg or {}).get('invasion') or {}
        lua_wday = (lt.tm_wday + 1) % 7 + 1   # Lua: 1 = Sunday
        minute = lt.tm_hour * 60 + lt.tm_min
        for s in c.get('schedule') or []:
            days = s.get('weekdays')
            if days and lua_wday not in days:
                continue
            at = int(s.get('hour') or 0) * 60 + int(s.get('minute') or 0)
            if 0 <= minute - at <= START_SLACK // 60:
                return None
        r = c.get('random') or {}
        if r.get('hours'):
            if lt.tm_hour in r['hours'] and lt.tm_min <= START_SLACK // 60 and lua_wday not in (r.get('skipWeekdays') or []):
                return None
            return ('an event started outside its schedule', 'an invasion at %s: no schedule row and not an hour of the surprise one, %s '
                    '(a staff /invasion start?)' % (clock, ' '.join('%s:00' % h for h in r['hours'])))
        if r and int(r.get('fromHour', 0)) <= lt.tm_hour <= int(r.get('toHour', 23)):
            return None
        return ('an event started outside its schedule', 'an invasion at %s: no schedule row and outside the random window %s-%s h '
                '(a staff /invasion start?)' % (clock, r.get('fromHour'), r.get('toHour')))
    if kind == 'worldboss':
        c = (cfg or {}).get('worldboss') or {}
        if (lt.tm_hour - c.get('offset', 3)) % max(1, c.get('interval', 6)) == 0 and lt.tm_min <= START_SLACK // 60:
            return None
        return ('an event started outside its schedule', 'the world boss portals at %s: its hours are every %dh from %02d:00 (a staff '
                '/worldboss start?)' % (clock, c.get('interval', 6), c.get('offset', 3)))
    if kind == 'minievent':
        slots = ((cfg or {}).get('minievent') or {}).get('slots') or []
        minute = lt.tm_hour * 60 + lt.tm_min
        for h, mi in slots:
            if 0 <= minute - (int(h) * 60 + int(mi)) <= START_SLACK // 60:
                return None
        if not slots:
            return None
        return ('an event started outside its schedule', 'a mini-event at %s: its slots are %s Brasilia (a staff /minievent start?)' % (
            clock, ' '.join('%s:%s' % x for x in slots)))
    if kind == 'carnaval':
        window = (cfg or {}).get('carnaval') or (-4, 0, 1, 14)
        a, b = carnaval_range(lt.tm_year, window)
        if a <= t <= b:
            return None
        return ('an event started outside its schedule', 'the Ember Carnival opened at %s, outside its window %s to %s Brasilia (a staff '
                '/carnaval on?)' % (clock, time.strftime('%Y-%m-%d %H:%M', local(a)), time.strftime('%Y-%m-%d %H:%M', local(b))))
    if kind in ('xmas', 'harvest'):
        if _in_window(lt, (cfg or {}).get(kind) or ((12, 1, 1, 6) if kind == 'xmas' else (10, 25, 11, 5))):
            return None
        return ('an event started outside its schedule', '%s opened at %s, outside its window %s (a staff switch?)' % (
            LABELS[kind], clock, (cfg or {}).get(kind)))
    return None


# ------------------------------------------------------------------------------------------------ deciding
def band(area_level):
    """the levels an invasion of an area of `area_level` is fought at: the server pulls its level toward the median online, up to 2x"""
    lv = max(1, int(area_level or 1))
    return int(lv * 0.5), int(lv * 4)


def decide(ev, bot, rng):
    """('join' | 'skip' | 'back', reason). ev: kind, area_level, min_level, players (real players at the event, None unknown), closed (the
    closed switch is on), running. bot: level, mix (persona shares), busy (what keeps it, or None), party ({'leader': bool, 'leader_in':
    True / False / None})"""
    kind = ev.get('kind')
    if kind == 'minievent':
        return decide_mini(ev, bot, rng)
    if kind in PLAYERS_ONLY and not (kind == 'goblin' and ev.get('closed')):
        return 'skip', PLAYERS_ONLY[kind]
    if kind in SKIP_ONLY:
        return 'skip', SKIP_ONLY[kind]
    level = int(bot.get('level') or 0)
    need = int(ev.get('min_level') or 0)
    if level < need:
        return 'skip', 'below the event level (%d < %d)' % (level, need)
    if kind in ('storm', 'golden', 'worldevent'):
        if ev.get('in_area'):
            return 'join', 'the %s is where it hunts: it hunts on there' % LABELS.get(kind, kind)
        return 'skip', 'its hunt is elsewhere (a hunt of its level is the journey\'s pick, not the area of the %s)' % LABELS.get(kind, kind)
    if bot.get('busy'):
        return 'skip', 'busy: %s' % bot['busy']
    if kind == 'invasion':
        lo, hi = band(ev.get('area_level'))
        if level < lo:
            return 'skip', 'below the event level (level %d, the band of the area is %d-%d)' % (level, lo, hi)
        if level > hi:
            return 'skip', 'above the band (level %d, the area is %d-%d): a hunt of its level pays more' % (level, lo, hi)
        if not ev.get('running', True):
            return 'skip', 'the event is not running when the bot is free'
    if (ev.get('players') or 0) > 0 and not ev.get('closed') and kind in ('invasion', 'goblin'):
        return 'back', '%d real player(s) at the event: their reward, the bot steps back' % ev['players']
    party = bot.get('party') or {}
    if party and not party.get('leader'):
        if party.get('leader_in'):
            return 'join', 'its party leader went: it goes with its party'
        if party.get('leader_in') is False:
            return 'skip', 'its party stays: it stays with its party'
    m = bot.get('mix') or {}
    p = 0.25 + 0.6 * float(m.get('hunter', 0.25)) + 0.35 * float(m.get('social', 0.25)) + 0.2 * float(m.get('explorer', 0.25)) \
        - 0.2 * float(m.get('trader', 0.25))
    if rng.random() < min(0.95, max(0.05, p)):
        if float(m.get('hunter', 0)) >= max(m.values() or [0]):
            return 'join', 'a hunter drops its hunt for an event of its band'
        return 'join', 'an event of its band: it goes (chance %d %% by its personality)' % round(100 * p)
    return 'skip', 'its personality keeps it to its own plans (chance %d %%)' % round(100 * p)


def decide_mini(ev, bot, rng):
    """O829: ('join' | 'skip', reason) for a mini-event. ev: sub (the kind, MINI_KINDS), min_level,
    closed; bot as decide reads it"""
    if not ev.get('closed'):
        return 'skip', MINI_PLAYERS
    sub = ev.get('sub')
    if sub == 'surge':
        return 'skip', 'the Profession Surge needs no joining: its gathers count double where it gathers anyway'
    if sub in MINI_ARENA:
        return 'skip', 'an arena game of quick steps: a bot does not play it'
    if sub not in MINI_PULL:
        return 'skip', 'a mini-event it cannot name (no kind in the line)'
    level, need = int(bot.get('level') or 0), int(ev.get('min_level') or 0)
    if level < need:
        return 'skip', 'below the event level (%d < %d)' % (level, need)
    if bot.get('busy'):
        return 'skip', 'busy: %s' % bot['busy']
    party = bot.get('party') or {}
    if party and not party.get('leader') and party.get('leader_in') is not None:
        return ('join', 'its party leader went: it goes with its party') if party['leader_in'] else \
            ('skip', 'its party stays: it stays with its party')
    m = bot.get('mix') or {}
    pull = MINI_PULL[sub]
    p = 0.1 + sum(pull[k] * float(m.get(k, 0.25)) for k in pull)
    p = min(0.95, max(0.05, p))
    if rng.random() < p:
        return 'join', 'a %s suits it (chance %d %% by its personality)' % (LABELS.get('minievent'), round(100 * p))
    return 'skip', 'its personality keeps it to its own plans (chance %d %%)' % round(100 * p)


def budget(mix, rng):
    """seconds the bot stays at an invasion at most: its hunter share and a draw"""
    h = float((mix or {}).get('hunter', 0.25))
    lo, hi = BUDGET
    return round(lo + (hi - lo) * min(1.0, 0.4 * h + 0.6 * rng.random()), 1)


# ------------------------------------------------------------------------------------------------ an invasion watched
class InvasionWatch:
    """what a bot sees of one invasion through its probe (`!tester invasion state`): waves, invaders, its book, the time"""

    def __init__(self, area=None, cfg=None, t0=0.0):
        c = (cfg or {}).get('invasion') or {}
        self.area = area
        self.first_wave = int(c.get('firstWave') or 30)
        self.max_wave = int(c.get('maxWave') or 150)
        self.t0 = t0
        self.wave = None
        self.wave_at = t0
        self.waves = 0
        self.seen_waves = set()
        self.alive = 0
        self.findings = []
        self.noted = set()
        self.cancelled0 = None
        self.cancelled = 0
        self.credited = False
        self.ended = False
        self.looks = 0

    def note(self, kind, detail):
        key = (kind, detail[:40])
        if key not in self.noted:
            self.noted.add(key)
            self.findings.append((kind, detail))

    def see(self, s, now):
        """one probe; -> True when the invasion is over for the bot (not running)"""
        if not isinstance(s, dict):
            return False
        self.looks += 1
        if self.cancelled0 is None:
            self.cancelled0 = int(s.get('cancelled') or 0)
        self.cancelled = int(s.get('cancelled') or 0) - self.cancelled0
        if s.get('credited'):
            self.credited = True
            self.note('a tester credited at a players\' event', 'the invasion book holds the bot (it would take a share of the players)')
        if not s.get('running'):
            self.ended = True
            return True
        w = s.get('wave')
        if isinstance(w, int):
            if w != self.wave:
                self.wave, self.wave_at = w, now
                if w > 0:
                    self.seen_waves.add(w)
            self.waves = int(s.get('waves') or self.waves or 0)
        self.alive = int(s.get('alive') or 0)
        if self.wave == 0 and now - self.wave_at > self.first_wave + WAVE_GRACE:
            self.note('a wave that never spawns', 'wave 0 for %d s after the start (first wave due after %d s)' % (now - self.wave_at, self.first_wave))
        elif self.wave and self.alive > 0 and now - self.wave_at > self.max_wave + WAVE_GRACE:
            self.note('a wave that never ends', 'wave %d of %d stayed %d s with %d invader(s) left (the next comes after %d s)' % (
                self.wave, self.waves, now - self.wave_at, self.alive, self.max_wave))
        inv = s.get('invader')
        a = self.area
        if isinstance(inv, dict) and a and inv.get('x') is not None:
            out = inv.get('z') != a['z'] or not (a['x1'] - AREA_MARGIN <= inv['x'] <= a['x2'] + AREA_MARGIN
                                                  and a['y1'] - AREA_MARGIN <= inv['y'] <= a['y2'] + AREA_MARGIN)
            if out:
                self.note('monsters out of the event area', '%s at (%s, %s, %s), outside %s (%d-%d, %d-%d)' % (
                    inv.get('name'), inv['x'], inv['y'], inv.get('z'), a['name'], a['x1'], a['x2'], a['y1'], a['y2']))
        return False


def reward_problems(kind, heard_rewards, players_event=True):
    """[(kind, detail)] of the reward lines a tester got at the end of an event: at a players' event none is due (a share of theirs); two
    for one event is a reward given twice"""
    out = []
    n = len(heard_rewards or [])
    if n and players_event:
        out.append(('a reward to a tester at a players\' event', '%s: %s' % (LABELS.get(kind, kind), str(heard_rewards[0])[:90])))
    if n > 1:
        out.append(('a reward given twice', '%s: %d reward lines for one event' % (LABELS.get(kind, kind), n)))
    return out


def text_problems(text, heard, pt_bot=False):
    """[(kind, detail)] of one event line: a Lua value or an unfilled placeholder, or an English line to a pt-BR bot"""
    out = []
    if CDX.broken(text):
        out.append(('event text with nil / %s / {name}', str(text)[:100]))
    if pt_bot and heard and heard.get('lang') == 'en':
        out.append(('event text without pt-BR', str(text)[:100]))
    return out


# ------------------------------------------------------------------------------------------------ the weekly windows
def chest_problems(view):
    """[(kind, detail)] of the weekly chest window of a tester: it is credited nothing (weeklychest.lua W.credit)"""
    if not isinstance(view, dict):
        return []
    done = [a.get('k') for a in view.get('acts') or [] if isinstance(a, dict) and a.get('done')]
    if int(view.get('got') or 0) > 0 or done:
        return [('a tester credited at a players\' event', 'the weekly chest counts %s activity(ies) of a tester: %s' % (
            view.get('got') or len(done), ', '.join(str(x) for x in done[:4])))]
    return []


def board_problems(board, name):
    """[(kind, detail)] of a public board answer (leaderboard `board`) that lists a tester or ranks the bot"""
    if not isinstance(board, dict):
        return []
    out = []
    names = [r.get('name') for r in (board.get('rows') or []) + (board.get('champions') or []) if isinstance(r, dict)]
    listed = [n for n in names if isinstance(n, str) and n.startswith('Tester ')]
    if listed:
        out.append(('a tester listed on a public board', '%s lists %s' % (board.get('key'), ', '.join(listed[:3]))))
    if board.get('own'):
        out.append(('a tester listed on a public board', '%s ranks %s (own row %s)' % (board.get('key'), name, board.get('own'))))
    return out


# ------------------------------------------------------------------------------------------------ when
def needs(state, persona=None):
    """{'event': (score, why), 'weekly': (score, why)} added to tester_explore.needs. state: free, fight, now, pending (an event heard to
    decide: {'kind', 'at'}), since_login, weekly_at"""
    s = dict(state or {})
    if not s.get('free', True):
        return {}
    m = (persona or {}).get('mix') or {}
    now = float(s.get('now') or 0.0)
    out = {}
    ev = s.get('pending')
    if ev and now >= float(ev.get('at') or 0.0) - JOIN_EARLY and not s.get('fight'):
        out['event'] = (round(45.0 + 30.0 * float(m.get('hunter', 0.25)) + 15.0 * float(m.get('social', 0.25)), 2),
                        'heard: %s: to it, or a reason to stay' % LABELS.get(ev.get('kind'), ev.get('kind')))
    last = s.get('weekly_at')
    if not s.get('fight'):
        if last is None and float(s.get('since_login') or 0.0) >= WEEKLY_FIRST:
            out['weekly'] = (20.0, 'in game: a look at its weekly chest and the weekly board')
        elif last is not None and now - last >= WEEKLY_GAP:
            out['weekly'] = (round(6.0 + 6.0 * float(m.get('hunter', 0.25)), 2), 'the weekly windows now and then')
    return out


def live_words(cur):
    """the event on the staff map: 'Invasion of Cinderhold, wave 2/5' (cur: kind, area, wave, waves, state)"""
    if not cur:
        return None
    w = '%s%s' % (LABELS.get(cur.get('kind'), cur.get('kind')), ' of %s' % cur['area'] if cur.get('area') else '')
    if cur.get('wave'):
        w += ', wave %s/%s' % (cur['wave'], cur.get('waves') or '?')
    if cur.get('state'):
        w += ' (%s)' % cur['state']
    return 'event: ' + w


# ------------------------------------------------------------------------------------------------ the report
def new_stats():
    return {'bots': 0, 'heard': {}, 'heard_by': {}, 'events': {}, 'joined': {}, 'skipped': {}, 'stepped_back': 0,
            'invasion': {'played': 0, 'waves': 0, 'kills': 0, 'cancelled': 0, 'deaths': 0, 'secs': 0, 'unreachable': 0},
            'goblin': {'played': 0, 'results': {}}, 'weekly': {'looks': 0, 'chest': 0, 'board': 0, 'challenge': {}},
            'rewards': {'got': 0, 'none_due': 0}, 'pt_gaps': [], 'findings': {}}


def count(d, key, n=1):
    d[key] = d.get(key, 0) + n


def note_heard(st, heard, via, at, bot):
    """counts a heard line once per event instance (kind, phase, area, minute) and the bots that heard it"""
    f = facts(heard)
    lt = local(at)
    key = '%s %s %s %02d:%02d' % (heard['kind'], heard['phase'], f.get('area') or '-', lt.tm_hour, lt.tm_min)
    e = st['events'].get(key)
    if e is None:
        if len(st['events']) >= 200:
            return key
        e = st['events'][key] = {'kind': heard['kind'], 'phase': heard['phase'], 'area': f.get('area'), 'bots': 0, 'via': {}}
        count(st['heard'], heard['kind'])
    e['bots'] += 1
    count(e['via'], via)
    count(st['heard_by'], via)
    return key


def skip(st, kind, reason):
    count(st['skipped'], '%s: %s' % (LABELS.get(kind, kind), reason[:90]))


def report_lines(st):
    """the section "Events and invasions (O817)" of the report (st: run.json `events`)"""
    if not st:
        return []
    out = ['== Events and invasions (O817)']
    h, by = st.get('heard') or {}, st.get('heard_by') or {}
    out.append('  heard: %s; by: %s; %d bot(s) took part in the loop' % (
        ', '.join('%s %d' % (LABELS.get(k, k), h[k]) for k in sorted(h, key=lambda k: (-h[k], k))) or 'none',
        ', '.join('%s %d' % (k, by[k]) for k in sorted(by)) or '-', st.get('bots', 0)))
    j = st.get('joined') or {}
    out.append('  joined: %s; stepped back for the players: %d' % (
        ', '.join('%s %d' % (LABELS.get(k, k), j[k]) for k in sorted(j)) or 'none', st.get('stepped_back', 0)))
    inv = st.get('invasion') or {}
    out.append('  invasions: %d played, %d wave(s) seen, %d kill(s), %d hit(s) cancelled (O650), %d death(s), %d s, %d not reachable' % (
        inv.get('played', 0), inv.get('waves', 0), inv.get('kills', 0), inv.get('cancelled', 0), inv.get('deaths', 0), inv.get('secs', 0),
        inv.get('unreachable', 0)))
    gb = st.get('goblin') or {}
    if gb.get('played'):
        out.append('  testers\' own goblins (closed mode): %d, %s' % (gb['played'], ', '.join('%s %d' % kv for kv in sorted((gb.get('results') or {}).items()))))
    rw = st.get('rewards') or {}
    out.append('  rewards: %d reward line(s) to a tester, %d event(s) ended with none due (a tester takes no share)' % (
        rw.get('got', 0), rw.get('none_due', 0)))
    wk = st.get('weekly') or {}
    ch = wk.get('challenge') or {}
    out.append('  weekly: %d look(s): chest %d, weekly class board %d; Weekly Challenge %s' % (
        wk.get('looks', 0), wk.get('chest', 0), wk.get('board', 0),
        ', '.join('%s %d' % kv for kv in sorted(ch.items())) or 'not played'))
    sk = st.get('skipped') or {}
    out.append('  skipped (%d reasons)%s' % (len(sk), '' if sk else ': none'))
    for k in sorted(sk, key=lambda k: (-sk[k], k))[:12]:
        out.append('%7dx %s' % (sk[k], k))
    gaps = st.get('pt_gaps') or []
    if gaps:
        out.append('  event lines with no pt-BR in i18n_strings.lua: %d (%s)' % (len(gaps), '; '.join(g[:50] for g in gaps[:3])))
    fs = st.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
