#!/usr/bin/env python3
"""Tester bots use the season pass and the daily rewards like players (O818, server/README.md "Bots use the season pass and the daily
rewards (O818)").

Pure logic, seeded, no network: testers.py calls it from a walking bot (not --teleports, closed test mode, the journey or the video run;
never a bot a check or PARTY_BUSY holds).

  * Daily reward (opcode daily, daily.lua): on login and after the daily reset (server midnight, Brasilia time: daily_core.lua keys the day
    with os.date on a server set to America/Sao_Paulo, `chaos-ctl.sh timezone`) a bot opens the window (`open`), claims the day with the
    number the window itself sends (`calim`, the client's map of the slot), reads the window back and remembers its claim day and streak in
    the run's state folder (daily_book.json), so a run that spans days, or the next run, knows what the streak must be.
  * Tasks of the day: the season pass challenges (daily and weekly, seasonpass_config.lua `challenges`) and the bounty board (opcode
    bounty, bounty.lua). The bot picks the ones it can do by level and personality (a kill / experience task by hunting, a bounty of a
    monster it already kills at its hunt, a rift or a boss task by a group run) and works them with what the other needs already do: the
    need that moves the task scores TASK_BONUS more. Its own acts are counted (its kills from the loot filter's `kill`, by monster).
  * Season pass (opcode seasonPass, seasonpass.lua): the state (tier, pass XP, the claimed strings of both tracks, challenges, source caps),
    the tier rows (`tiers`), claimAll of the free track (and the premium one only when the tester already owns it: the bots never buy it;
    the beta's test coins are spent by O812 only), the level before and after against the pass XP the config gives.
  * Findings: a claim refused when due, a claim given twice, a streak reset early or not reset after a missed day, a reset at the wrong time
    (the window's NextIn, the challenges' resetIn, the bounty roll, the server's day key against Brasilia time), a task done by the bot's own
    count and not counted, pass experience different from the config (tier / into / need against tierXp, a challenge's XP), a reward shown
    different from given, a premium reward claimable without the premium track, texts with nil / %s / {name} or without pt-BR.

What stays out of public view: no season pass or daily list is public (the pass has no ranking; the season ladders already skip testers,
season.lua); the login streak title broadcast of a tester is not sent (daily.lua, O818); tier and challenge texts go to the account's own
characters only. The rows of the bots (chaos_daily_account, chaos_seasonpass*, chaos_bounty) go with `testers.py cleanup`.
"""
import datetime
import json
import os
import re

import tester_codex as CDX
import tester_social as SOC

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, '..')
PASS_FILE = os.path.join('data', 'scripts', 'chaos', 'seasonpass_config.lua')
DAILY_FILE = os.path.join('data', 'scripts', 'chaos', 'daily_config.lua')
CONST_FILE = os.path.join('data', 'scripts', 'chaos', 'chaos_constants.lua')
BOUNTY_FILE = os.path.join('data', 'scripts', 'chaos', 'bounty_config.lua')
SERVER_PT_FILE = os.path.join('data', 'scripts', 'chaos', 'i18n_strings.lua')
CLIENT_PT_FILE = CDX.CLIENT_PT_FILE
BOOK_FILE = 'daily_book.json'   # in the run's state folder: the bots' claim days and streaks across runs

UTC_OFFSET = -3 * 3600   # Brasilia: no daylight saving since 2019
FIRST_AFTER = 20.0       # the first look this long after the login (the login windows of the server open first)
PASS_GAP = 900.0         # seconds between two looks at the pass and the board of a bot with nothing due
RESET_SLACK = 180.0      # seconds a reset time may differ from Brasilia midnight (the window's own count, the way there)
COUNT_GRACE = 30.0       # a task counted by the bot and not by the server: a finding only after this long (flush, the next read)
COUNT_SLACK = 2          # kills the server may be behind the bot's own count (a kill of the last second, a shown name)
TASK_BONUS = 6.0         # what a chased task adds to the score of the need that moves it
TASKS_MAX = 3            # tasks a bot chases at once
PREMIUM_PROBE = True     # one premium claim per session of a bot without the premium track (it must be refused)
BROKEN = CDX.BROKEN

# the need of the bot that moves a challenge stat (seasonpass_config.lua `challenges`) or a bounty contract type
STAT_NEEDS = {'kill': 'hunt', 'exp': 'hunt', 'goblin': 'hunt', 'invasion': 'hunt', 'bounty': 'hunt', 'rift': 'grouprun',
              'rift8': 'grouprun', 'boss': 'grouprun'}
PERSONA_LIKES = {'hunter': ('kill', 'exp', 'bounty', 'boss', 'rift', 'rift8'), 'explorer': ('exp', 'goblin', 'kill'),
                 'trader': ('bounty', 'kill'), 'social': ('rift', 'boss', 'invasion', 'kill')}

LINES = {
    'daily_claim': {'pt': ['peguei o diario, {what} dias seguidos', 'recompensa diaria ok ({what} dias)'],
                    'en': ['daily reward in, {what} days in a row', 'got my daily ({what} days)']},
    'pass_tier': {'pt': ['subi pro tier {what} do passe', 'passe da temporada: tier {what}'],
                  'en': ['season pass tier {what}', 'hit tier {what} on the pass']},
    'task_done': {'pt': ['desafio feito: {what}', 'terminei {what}'], 'en': ['challenge done: {what}', 'finished {what}']},
}
for _k, _v in LINES.items():   # the talk of O804 says them (its pace, the run's cap, no repeat)
    SOC.LINES.setdefault(_k, _v)

# the English texts of the server that this module reads (daily.lua, seasonpass.lua, bounty.lua): each must have its pt-BR
TEXTS = {
    'daily_paid': 'Daily reward (day %d, streak %d): %dx %s.',
    'daily_taken': "Your account already collected today's daily reward.",
    'daily_room': 'You do not have enough room or capacity for the reward.',
    'pass_tier': 'Season pass tier %d (%s): %s.',
    'pass_all': 'Season pass: claimed %d reward%s: %s.',
    'pass_done_d': 'Daily challenge done: %s (+%d pass XP).',
    'pass_done_w': 'Weekly challenge done: %s (+%d pass XP).',
    'bounty_paid': 'Bounty completed: %s. Reward: %s.%s',
    'bounty_accept': 'Bounty accepted: %s. It expires at the next roll.',
}


# ------------------------------------------------------------------------------------------------ data
_CACHE = {}


def _table(path, anchor=r'\nreturn\s*\{'):
    if path in _CACHE:
        return _CACHE[path]
    text = CDX._read(path) or ''
    v = CDX.lua_table(text, anchor)
    _CACHE[path] = v if isinstance(v, dict) else None
    return _CACHE[path]


def _lst(v):
    return CDX._list(v)


def load_pass(server_dir=SERVER):
    """seasonpass_config.lua -> {tierXp, maxTier, minLevel, dailyXp, weeklyXp, challenges {key: {stat, target, text, kind}}, sources} or None"""
    t = _table(os.path.join(server_dir or SERVER, PASS_FILE))
    if not t or not isinstance(t.get('tierXp'), dict):
        return None
    ch = t.get('challenges') or {}
    rows = {}
    for kind in ('daily', 'weekly'):
        for slot in _lst(ch.get(kind)):
            for c in _lst(slot):
                if isinstance(c, dict) and c.get('key'):
                    rows[c['key']] = {'stat': c.get('stat'), 'target': c.get('target'), 'text': c.get('text'), 'kind': kind}
    return {'tierXp': t['tierXp'], 'maxTier': int(t.get('maxTier') or 50), 'minLevel': int(t.get('minLevel') or 1),
            'dailyXp': ch.get('dailyXp'), 'weeklyXp': ch.get('weeklyXp'), 'challenges': rows, 'sources': t.get('sources') or {}}


def load_daily(server_dir=SERVER):
    """daily_config.lua and Chaos.daily of chaos_constants.lua -> {graceMax, graceMaxMissed, graceEvery, rewards [{itemId, count}] x7,
    milestones [days]} or None"""
    t = _table(os.path.join(server_dir or SERVER, DAILY_FILE))
    if not t:
        return None
    c = _table(os.path.join(server_dir or SERVER, CONST_FILE), r'\nChaos\.daily\s*=\s*\{') or {}
    return {'graceMax': t.get('graceMax', 2), 'graceMaxMissed': t.get('graceMaxMissed', 1), 'graceEvery': t.get('graceEvery', 7),
            'rewards': [r for r in _lst(c.get('rewards')) if isinstance(r, dict)],
            'milestones': [m.get('days') for m in _lst(t.get('milestones')) if isinstance(m, dict)]}


def load_bounty(server_dir=SERVER):
    t = _table(os.path.join(server_dir or SERVER, BOUNTY_FILE), r'\nreturn\s*\{') or _table(os.path.join(server_dir or SERVER, BOUNTY_FILE), r'return\s*\{')
    return {'rollHour': int((t or {}).get('rollHour') or 6), 'maxActive': int((t or {}).get('maxActive') or 3)}


def pt_map(server_dir=SERVER):
    """the English keys with pt-BR of the server and the client (the window texts come from either)"""
    key = ('pt', server_dir)
    if key not in _CACHE:
        m = dict(CDX.pt_keys(CLIENT_PT_FILE) or {})
        m.update(CDX.pt_keys(os.path.join(server_dir or SERVER, SERVER_PT_FILE)) or {})
        _CACHE[key] = m
    return _CACHE[key]


def missing_pt(server_dir=SERVER, pass_cfg=None):
    """[(kind, detail)]: the server texts this module reads and the challenge texts of the pass without a pt-BR"""
    pt = pt_map(server_dir)
    out = []
    if not pt:
        return out
    for name, eng in sorted(TEXTS.items()):
        if eng not in pt:
            out.append(('a text without pt-BR', '%s: "%s"' % (name, eng[:60])))
    for k, c in sorted(((pass_cfg or {}).get('challenges') or {}).items()):
        if c.get('text') and c['text'] not in pt:
            out.append(('a text without pt-BR', 'challenge %s: "%s"' % (k, c['text'][:60])))
    return out


# ------------------------------------------------------------------------------------------------ time (Brasilia)
def brt(ts):
    return datetime.datetime.fromtimestamp(int(ts) + UTC_OFFSET, datetime.timezone.utc)


def day_key(ts):
    """YYYYMMDD of the Brasilia day of a Unix time"""
    return int(brt(ts).strftime('%Y%m%d'))


def day_number(key):
    try:
        k = int(key)
        return datetime.date(k // 10000, k // 100 % 100, k % 100).toordinal()
    except (TypeError, ValueError):
        return None


def day_gap(last, today):
    a, b = day_number(last), day_number(today)
    return None if a is None or b is None else b - a


def to_midnight(ts):
    """seconds from a Unix time to the next Brasilia midnight"""
    d = brt(ts)
    return 86400 - (d.hour * 3600 + d.minute * 60 + d.second)


def to_monday(ts):
    """seconds to the next Monday 00:00 in Brasilia (the weekly challenges' reset)"""
    d = brt(ts)
    return to_midnight(ts) + 86400 * ((7 - d.weekday() - 1) % 7)


def to_roll(ts, hour):
    """seconds to the next bounty roll (rollHour Brasilia)"""
    d = brt(ts)
    s = d.hour * 3600 + d.minute * 60 + d.second
    left = hour * 3600 - s
    return left if left > 0 else left + 86400


def reset_problems(name, shown, want):
    """[(kind, detail)] when a reset shown in seconds is off the Brasilia one by more than RESET_SLACK (a full day off counts too)"""
    try:
        shown = float(shown)
    except (TypeError, ValueError):
        return []
    diff = abs(shown - want)
    if diff > RESET_SLACK:
        return [('a reset at the wrong time', '%s in %d s, Brasilia midnight in %d s (%+d min)' % (name, shown, want, round((shown - want) / 60)))]
    return []


# ------------------------------------------------------------------------------------------------ texts
def fmt_regex(fmt):
    """a format of the server (%d, %s, %%) as a regex: %d -> (-?\\d+), %s -> (.*?)"""
    out, i = [], 0
    while i < len(fmt):
        c = fmt[i]
        if c == '%' and i + 1 < len(fmt):
            n = fmt[i + 1]
            out.append('(-?\\d+)' if n == 'd' else '(.*?)' if n == 's' else re.escape(n))
            i += 2
            continue
        out.append(re.escape(c))
        i += 1
    return re.compile('^' + ''.join(out) + '$')


def match_text(texts, name, pt=None):
    """[(lang, groups)] of the texts that are the server text `name` in English or in its pt-BR"""
    eng = TEXTS[name]
    pats = [('en', fmt_regex(eng))]
    if pt and pt.get(eng):
        pats.append(('pt', fmt_regex(pt[eng])))
    out = []
    for t in texts or []:
        for lang, rx in pats:
            m = rx.match(str(t).strip())
            if m:
                out.append((lang, m.groups()))
                break
    return out


def broken(v):
    return CDX.broken(v)


def text_problems(texts, lang_pt, pt, names):
    """[(kind, detail)] of server texts after a claim: a template left in it; an English text of `names` to a pt-BR bot"""
    out = []
    for t in texts or []:
        b = broken(t)
        if b:
            out.append(('a text with a template left in it', '%r in "%s"' % (b, str(t)[:70])))
    if lang_pt and pt:
        for name in names:
            if pt.get(TEXTS[name]) and any(lang == 'en' for lang, _ in match_text(texts, name, pt)):
                out.append(('a pt-BR text shown in English', '%s: "%s"' % (name, TEXTS[name][:50])))
    return out


# ------------------------------------------------------------------------------------------------ the daily reward
def new_book():
    return {'last': 0, 'streak': 0, 'claims': 0}


def slot_of(streak):
    return ((max(1, int(streak or 1)) - 1) % 7) + 1


def claim_value(slot):
    """the number the window's own claim request sends for a slot (the client's map {6, 7, 1, 2, 3, 4, 5}; daily.lua inverts it)"""
    return ((int(slot) + 4) % 7) + 1


def window_view(win):
    """the OpenDailyWindow data -> {taken, slot, streak (shown), next (after today's claim), broken, grace, grace_use, next_in} or None"""
    if not isinstance(win, dict) or 'Day' not in win:
        return None
    try:
        slot = int(win.get('Day')) + 2
        streak = int(win.get('Streak') or 0)
    except (TypeError, ValueError):
        return None
    taken = int(win.get('TakenReward') or 0) == 1
    return {'taken': taken, 'slot': slot, 'streak': streak, 'next': streak if taken else streak + 1, 'broken': int(win.get('Broken') or 0) == 1,
            'grace': int(win.get('Grace') or 0), 'grace_use': int(win.get('GraceUse') or 0), 'next_in': win.get('NextIn'),
            'rewards': [r for r in (win.get('DAILY_REWARDS') or []) if isinstance(r, dict)]}


def wall_expected(v, book, gap):
    """the reward wall day (O929) the window should show, from the bot's own memory, or None when it cannot know: the day after its last
    claim's wall day, day 1 after day 7 and after ANY missed Brasilia day (a grace charge keeps the streak, not the wall); a fresh or
    broken streak is on day 1"""
    wall = int((book or {}).get('wall') or 0)
    if gap is not None and wall > 0 and int((book or {}).get('streak') or 0) > 0:
        if gap == 0:
            return wall if v['taken'] else None
        if gap == 1:
            return wall % 7 + 1
        return 1 if gap > 1 else None
    if not v['taken'] and (v['broken'] or v['streak'] == 0):
        return 1
    return None


def window_problems(v, book, today, now_ts, cfg):
    """[(kind, detail)] of an opened daily window against the bot's own memory (book: its last claim day and streak) and Brasilia time"""
    out = []
    if v is None:
        return [('a daily window that does not answer', 'no OpenDailyWindow data')]
    out += reset_problems('the daily window NextIn', v['next_in'], to_midnight(now_ts))
    gap = day_gap((book or {}).get('last'), today)
    mine = int((book or {}).get('streak') or 0)
    want = wall_expected(v, book, gap)
    if want is not None and v['slot'] != want:
        out.append(('a reward wall day out of order', 'wall day %d shown, the bot\'s claims say day %d' % (v['slot'], want)))
    if gap is None or mine <= 0:
        return out
    if gap == 0 and not v['taken']:
        out.append(('a claim given twice', 'the bot claimed day %s today (streak %d), the window offers it again' % (book.get('last'), mine)))
    elif gap == 1 and not v['taken'] and (v['broken'] or v['streak'] < mine):
        out.append(('a streak reset early', 'claimed yesterday with streak %d, the window shows %d%s' % (mine, v['streak'], ' (broken)' if v['broken'] else '')))
    elif gap and gap > 1 and not v['taken']:
        missed = gap - 1
        keep = missed <= int((cfg or {}).get('graceMaxMissed', 1)) and missed <= v['grace'] + v['grace_use']
        if not keep and not v['broken'] and v['streak'] >= mine:
            out.append(('a streak not reset after a missed day', '%d day(s) missed after streak %d, grace %d: the window keeps %d' % (
                missed, mine, v['grace'], v['streak'])))
        elif keep and (v['broken'] or v['streak'] < mine):
            out.append(('a streak reset early', '%d day(s) missed with a grace charge, the window shows %d' % (missed, v['streak'])))
    return out


def claim_problems(before, after, texts, cfg, lang_pt=False, pt=None):
    """[(kind, detail)] of a claim: the window before (v) and after it, the server texts in between. -> (findings, paid)"""
    out = []
    if after is None:
        return [('a daily window that does not answer', 'no window after the claim')], False
    room = any(TEXTS['daily_room'] in t or (pt and pt.get(TEXTS['daily_room']) and pt[TEXTS['daily_room']] in t) for t in texts or [])
    if not after['taken']:
        if not room:
            out.append(('a claim refused when due', 'day %d (value %d sent): the window still offers it' % (before['slot'], claim_value(before['slot']))))
        return out, False
    if after['streak'] != before['next']:
        out.append(('a streak different after a claim', 'day %d claimed: streak %d, it should be %d' % (before['slot'], after['streak'], before['next'])))
    paid = match_text(texts, 'daily_paid', pt)
    rewards = (cfg or {}).get('rewards') or []
    if paid:
        lang, g = paid[-1]
        day, streak, count = int(g[0]), int(g[1]), int(g[2])
        want = rewards[before['slot'] - 1] if 0 < before['slot'] <= len(rewards) else None
        shown = before['rewards'][before['slot'] - 1] if 0 < before['slot'] <= len(before['rewards']) else None
        if day != before['slot'] or streak != after['streak']:
            out.append(('a reward shown different from given', 'the window offered day %d (streak %d), the text says day %d streak %d' % (
                before['slot'], after['streak'], day, streak)))
        if want and count != int(want.get('count') or 0):
            out.append(('a reward shown different from given', 'day %d: %d given, the config says %s' % (day, count, want.get('count'))))
        if shown and count != int(shown.get('Count') or 0):
            out.append(('a reward shown different from given', 'day %d: the window showed %s, the text says %d' % (day, shown.get('Count'), count)))
    out += text_problems(texts, lang_pt, pt, ('daily_paid', 'daily_taken'))
    return out, True


def book_after_claim(book, today, streak, wall=None):
    b = dict(book or new_book())
    b['last'], b['streak'], b['claims'] = int(today), int(streak), int(b.get('claims') or 0) + 1
    if wall is not None:
        b['wall'] = int(wall)
    return b


def twice_problems(texts, pt=None):
    """a second claim of a taken day: no reward text may follow it"""
    if match_text(texts, 'daily_paid', pt):
        return [('a claim given twice', 'a second claim of the same day paid the reward again')]
    return []


# ------------------------------------------------------------------------------------------------ the season pass
def xp_for_tier(cfg, t):
    t = max(0, min(cfg['maxTier'], int(t)))
    base, step = cfg['tierXp'].get('base', 1000), cfg['tierXp'].get('step', 0)
    return t * base + step * (t - 1) * t // 2


def tier_of(cfg, xp):
    """(tier, into, need) of a pass XP, as seasonpass_core.lua P.tierOf"""
    xp = max(0, int(xp or 0))
    t = 0
    while t < cfg['maxTier'] and xp >= xp_for_tier(cfg, t + 1):
        t += 1
    if t >= cfg['maxTier']:
        return cfg['maxTier'], 0, 0
    return t, xp - xp_for_tier(cfg, t), cfg['tierXp'].get('base', 1000) + cfg['tierXp'].get('step', 0) * t


def claimed_list(st, track):
    s = ((st or {}).get('claimed') or ['', ''])
    s = s[track] if isinstance(s, list) and len(s) > track else ''
    return str(s or '')


def claimable(st, track=0):
    """the tiers reached and not claimed on a track: [tier]"""
    if not isinstance(st, dict) or not (st.get('season') or {}).get('id'):
        return []
    c = claimed_list(st, track)
    return [t for t in range(1, int(st.get('tier') or 0) + 1) if t <= len(c) and c[t - 1] == '0']


def challenge_rows(st):
    """{key: row} of the daily and weekly challenge lists of an active pass state, each with its kind"""
    out = {}
    for kind in ('daily', 'weekly'):
        for r in ((st or {}).get(kind) or {}).get('list') or []:
            if isinstance(r, dict) and r.get('key'):
                out[r['key']] = dict(r, kind=kind)
    return out


def pass_problems(st, cfg, now_ts, lang_pt=False, pt=None):
    """[(kind, detail)] of one pass state against the config: tier / into / need, the challenge rows (target, text, XP), the resets, caps, texts"""
    out = []
    if not isinstance(st, dict) or not (st.get('season') or {}).get('id') or not cfg:
        return out
    if st.get('maxTier') is not None and int(st['maxTier']) != cfg['maxTier']:
        out.append(('pass experience different from the config', 'maxTier %s, the config %d' % (st['maxTier'], cfg['maxTier'])))
    if st.get('xp') is not None:
        t, into, need = tier_of(cfg, st['xp'])
        shown = (int(st.get('tier') or 0), int(st.get('into') or 0), int(st.get('need') or 0))
        if shown != (t, into, need):
            out.append(('pass experience different from the config', '%s pass XP: tier %d (%d of %d) shown, the config gives %d (%d of %d)' % (
                st['xp'], shown[0], shown[1], shown[2], t, into, need)))
    rows = challenge_rows(st)
    for k, r in sorted(rows.items()):
        c = cfg['challenges'].get(k)
        want_xp = cfg['dailyXp'] if r['kind'] == 'daily' else cfg['weeklyXp']
        if c is None:
            out.append(('a challenge not in the config', '%s "%s"' % (k, str(r.get('text'))[:40])))
            continue
        if r.get('target') != c.get('target') or r.get('text') != c.get('text'):
            out.append(('a reward shown different from given', 'challenge %s shows %s "%s", the config %s "%s"' % (
                k, r.get('target'), str(r.get('text'))[:30], c.get('target'), str(c.get('text'))[:30])))
        if want_xp is not None and r.get('xp') != want_xp:
            out.append(('pass experience different from the config', 'challenge %s gives %s pass XP, the config %s' % (k, r.get('xp'), want_xp)))
        if int(r.get('progress') or 0) > int(r.get('target') or 0):
            out.append(('a task counted past its target', '%s: %s of %s' % (k, r.get('progress'), r.get('target'))))
        b = broken(r.get('text'))
        if b:
            out.append(('a text with a template left in it', 'challenge %s: %r' % (k, b)))
        if lang_pt and pt is not None and r.get('text') and r['text'] not in pt:
            out.append(('a text without pt-BR', 'challenge %s: "%s"' % (k, str(r['text'])[:50])))
    if (st.get('season') or {}).get('status') == 'active':
        if isinstance(st.get('daily'), dict):
            out += reset_problems('the daily challenges', st['daily'].get('resetIn'), to_midnight(now_ts))
        if isinstance(st.get('weekly'), dict):
            out += reset_problems('the weekly challenges', st['weekly'].get('resetIn'), to_monday(now_ts))
    for s in st.get('sources') or []:
        if isinstance(s, dict) and int(s.get('today') or 0) > int(s.get('cap') or 0):
            out.append(('pass experience different from the config', 'source %s: %s today over its cap %s' % (s.get('key'), s.get('today'), s.get('cap'))))
    return out


def progress_problems(prev, cur, cfg, own, now):
    """[(kind, detail)] of two pass states of the same bot: backwards, a challenge done without its XP, the bot's own count ahead of the
    server's. own: {'kills': [(t, n)]...} -> uses own['since'](t0, t1) = the bot's kills between the reads"""
    out = []
    if not isinstance(prev, dict) or not isinstance(cur, dict) or not cfg:
        return out
    if (prev.get('season') or {}).get('id') != (cur.get('season') or {}).get('id'):
        return out
    xp0, xp1 = int(prev.get('xp') or 0), int(cur.get('xp') or 0)
    if xp1 < xp0:
        out.append(('progress going backwards', 'pass XP %d after %d' % (xp1, xp0)))
    r0, r1 = challenge_rows(prev), challenge_rows(cur)
    gain = 0
    for k, r in r1.items():
        p = r0.get(k)
        if p is None:
            continue   # a new day or week: other challenges
        if r.get('done') and not p.get('done'):
            gain += int(r.get('xp') or 0)
        elif not r.get('done') and int(r.get('progress') or 0) < int(p.get('progress') or 0):
            out.append(('progress going backwards', 'challenge %s: %s after %s' % (k, r.get('progress'), p.get('progress'))))
    if gain and xp1 < min(xp0 + gain, xp_for_tier(cfg, cfg['maxTier'])):
        out.append(('pass experience different from the config', 'challenges done for %d pass XP, the pass moved %d' % (gain, xp1 - xp0)))
    for k, r in r1.items():   # kills: its own count against a kill challenge of the same period
        p = r0.get(k)
        c = cfg['challenges'].get(k) or {}
        if p is None or c.get('stat') != 'kill' or p.get('done'):
            continue
        mine = int((own or {}).get('kills') or 0)
        theirs = (int(r.get('target') or 0) if r.get('done') else int(r.get('progress') or 0)) - int(p.get('progress') or 0)
        if mine - theirs > COUNT_SLACK and (own or {}).get('age', 0) >= COUNT_GRACE:
            out.append(('a task done but not counted', 'challenge %s: the bot killed %d since its last look, the pass counted %d' % (k, mine, theirs)))
    return out


def tier_rows(chunks):
    """the `tiers` chunks of one season -> {tier: {'free': text, 'premium': text}}"""
    out = {}
    for ch in chunks or []:
        for r in (ch or {}).get('rows') or []:
            if isinstance(r, dict) and r.get('tier'):
                out[int(r['tier'])] = {'free': ((r.get('free') or {}).get('text')), 'premium': ((r.get('premium') or {}).get('text'))}
    return out


def pass_claim_problems(before, after, texts, rows, lang_pt=False, pt=None, track=0):
    """[(kind, detail)] of a claimAll: what was reachable on the track and is still open after it, the reward names in the claim text
    against the tier rows (English bot), templates and pt-BR. -> (findings, claimed tiers)"""
    if track == 1 and not (before or {}).get('premium'):
        return [], []   # the bots never buy the premium track: its tiers stay open
    todo = claimable(before, track)
    if not todo:
        return [], []
    left = claimable(after, track) if isinstance(after, dict) else todo
    got = [t for t in todo if t not in left]
    out = []
    held = any(w in t for t in texts or [] for w in ('room', 'espaço', 'capacidade', 'season character', 'personagem de temporada'))
    if not got and not held and isinstance(after, dict):
        out.append(('a claim refused when due', 'claimAll left %d reachable %s tier(s) open: %s' % (len(todo), 'premium' if track else 'free', todo[:6])))
    said = match_text(texts, 'pass_all', pt)
    if said and got:
        lang, g = said[-1]
        try:
            n = int(g[0])
        except (TypeError, ValueError):
            n = -1
        if n >= 0 and n < len(got):
            out.append(('a reward shown different from given', 'the claim text names %d reward(s), %d tier(s) were claimed' % (n, len(got))))
        if lang == 'en' and rows:
            names = str(g[2])
            want = [rows.get(t, {}).get('premium' if track else 'free') for t in got]
            miss = [w for w in want if w and w not in names]
            if miss:
                out.append(('a reward shown different from given', 'tier reward "%s" not in the claim text "%s"' % (miss[0][:40], names[:60])))
    out += text_problems(texts, lang_pt, pt, ('pass_all', 'pass_tier'))
    return out, got


def premium_probe_problems(before, after, tier):
    """a claim of the premium track without it: the claimed string must stay '0' at that tier"""
    if not isinstance(before, dict) or before.get('premium') or not tier or not isinstance(after, dict):
        return []
    c = claimed_list(after, 1)
    if tier <= len(c) and c[tier - 1] == '1':
        return [('a premium reward claimable without the premium track', 'tier %d premium claimed by a bot without the premium pass' % tier)]
    return []


# ------------------------------------------------------------------------------------------------ the bounty board
def board_contracts(board):
    """the contracts of the board the bot sees: [contract dict with band]"""
    out = []
    for b in (board or {}).get('bands') or []:
        for c in b.get('contracts') or []:
            if isinstance(c, dict) and c.get('key'):
                out.append(dict(c, own_band=bool(b.get('own'))))
    return out


def bounty_problems(board, watch, now, now_ts, roll_hour):
    """[(kind, detail)] of a board read: the roll time, and every contract the bot watches (accepted, own kills counted since) whose progress
    is behind its own count after COUNT_GRACE"""
    out = reset_problems('the bounty roll', (board or {}).get('nextIn'), to_roll(now_ts, roll_hour)) if board else []
    by = {c['key']: c for c in board_contracts(board)}
    for key, w in list((watch or {}).items()):
        c = by.get(key)
        if c is None:
            continue
        prog = int(c.get('progress') or 0)
        if c.get('state') == 'done':
            continue
        if w['kills'] - prog > COUNT_SLACK and now - w['at'] >= COUNT_GRACE:
            out.append(('a task done but not counted', 'bounty %s (%s): the bot killed %d, the board counts %d of %s' % (
                key, c.get('name'), w['kills'], prog, c.get('count'))))
            w['at'] = now + 1e9   # once
    return out


def pick_bounty(board, seen, persona, level, rng):
    """a contract to accept: open, in the bot's own band, of a monster it already kills at its hunt (it can do it), a hunt contract (an elite
    or a boss only for a hunter); None when the board is full or nothing fits"""
    if not isinstance(board, dict) or int(board.get('active') or 0) >= int(board.get('maxActive') or 3):
        return None
    main = (persona or {}).get('main')
    seen = {str(s).lower() for s in seen or ()}
    cands = []
    for c in board_contracts(board):
        if c.get('state') != 'open' or not c.get('own_band'):
            continue
        if str(c.get('name') or '').lower() not in seen:
            continue
        if c.get('type') not in ('hunt',) and not (main == 'hunter' and c.get('type') == 'elite'):
            continue
        cands.append(c)
    if not cands:
        return None
    cands.sort(key=lambda c: (int(c.get('count') or 0), c['key']))
    return cands[0] if rng.random() < 0.7 else rng.choice(cands)


# ------------------------------------------------------------------------------------------------ the tasks it chases
def pick_tasks(st, persona, level, rng, has_bounty=False, cfg=None):
    """[(key, text, need, progress, target)] of open challenges the bot can do, liked first, nearest first; at most TASKS_MAX"""
    liked = PERSONA_LIKES.get((persona or {}).get('main'), ())
    cands = []
    for k, r in challenge_rows(st).items():
        if r.get('done'):
            continue
        stat = r.get('stat') or (((cfg or {}).get('challenges') or {}).get(k) or {}).get('stat') or _stat_of(k)
        need = STAT_NEEDS.get(stat)
        if need is None:
            continue
        if stat in ('rift', 'rift8', 'boss') and int(level or 0) < 50:
            continue   # no group run below 50 (tester_groupcontent)
        if stat == 'bounty' and not has_bounty:
            continue
        t = max(1, int(r.get('target') or 1))
        share = min(1.0, float(r.get('progress') or 0) / t)
        w = 0.3 + share * 2.0 + (1.0 if stat in liked else 0.0) + (0.5 if r['kind'] == 'daily' else 0.0)
        cands.append((w + rng.random() * 0.3, k, r, need))
    cands.sort(key=lambda c: (-c[0], c[1]))
    return [(k, r.get('text') or k, need, int(r.get('progress') or 0), int(r.get('target') or 0)) for _, k, r, need in cands[:TASKS_MAX]]


def _stat_of(key):
    """the stat of a challenge key when the row has none (d_kill300 -> kill, w_rift8_3 -> rift8)"""
    m = re.match(r'^[dw]_([a-z]+\d?)', str(key))
    s = m.group(1) if m else ''
    for stat in ('rift8', 'kill', 'exp', 'bounty', 'rift', 'boss', 'goblin', 'invasion'):
        if s.startswith(stat):
            return stat
    return None


def task_boost(scores, tasks):
    """the need that moves the first task scores TASK_BONUS more (its why names it); scores is changed in place"""
    if not tasks:
        return scores
    k, text, need, p, t = tasks[0]
    if need in scores:
        score, why = scores[need]
        scores[need] = (round(score + TASK_BONUS, 2), '%s; toward the task %s (%s/%s)' % (why, text, p, t))
    return scores


def task_words(tasks):
    """the task chased in words for the staff map"""
    if not tasks:
        return None
    k, text, need, p, t = tasks[0]
    return 'task %s (%s/%s, by %s)' % (text, p, t, need)


# ------------------------------------------------------------------------------------------------ when
def needs(state, persona=None):
    """{'daily': (score, why)} added to tester_explore.needs. state: free, fight, now, now_ts, since_login, look_at (monotonic of the last
    look), look_day (the Brasilia day of the last look), level"""
    s = dict(state or {})
    if not s.get('free', True) or s.get('fight'):
        return {}
    now = float(s.get('now') or 0.0)
    last = s.get('look_at')
    today = day_key(s.get('now_ts') or 0)
    m = (persona or {}).get('mix') or {}
    if last is None:
        if float(s.get('since_login') or 0.0) >= FIRST_AFTER:
            return {'daily': (55.0, 'in game: the daily reward, the tasks of the day and the season pass')}
        return {}
    if s.get('look_day') and s['look_day'] != today:
        return {'daily': (60.0, 'a new day (Brasilia midnight): the daily reward and the new tasks')}
    if now - last >= PASS_GAP * (1.0 - 0.4 * float(m.get('hunter', 0.25))):
        return {'daily': (round(6.0 + 12.0 * float(m.get('hunter', 0.25)), 2), 'a look at its tasks and the season pass now and then')}
    return {}


# ------------------------------------------------------------------------------------------------ book across runs
def load_books(path):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------------------------------------ the report
def new_stats():
    return {'bots': 0, 'daily': {'looks': 0, 'claims': 0, 'taken': 0, 'refused': 0, 'streak_max': 0, 'streaks': {}, 'twice_probes': 0},
            'pass': {'looks': 0, 'claims': 0, 'tiers_claimed': 0, 'premium_claimed': 0, 'premium_probes': 0, 'level_ups': 0, 'xp_gained': 0,
                     'below_level': 0, 'no_season': 0, 'tiers': {}},
            'tasks': {'chased': {}, 'done': 0, 'counted_own': 0, 'bounties_taken': 0, 'bounties_done': 0},
            'findings': {}}


def count(d, key, n=1):
    d[key] = d.get(key, 0) + n


def report_lines(st):
    """the section "Season pass and daily rewards (O818)" of the report (st: run.json `daily`)"""
    if not st:
        return []
    d, p, t = st.get('daily') or {}, st.get('pass') or {}, st.get('tasks') or {}
    out = ['== Season pass and daily rewards (O818)']
    sk = d.get('streaks') or {}
    out.append('  daily: %d bots, %d looks; claims %d, already taken %d, refused %d, second claims tried %d; longest streak %d; streaks: %s' % (
        st.get('bots', 0), d.get('looks', 0), d.get('claims', 0), d.get('taken', 0), d.get('refused', 0), d.get('twice_probes', 0),
        d.get('streak_max', 0), ', '.join('%s %d' % (k, sk[k]) for k in sorted(sk, key=lambda k: int(k))) or '-'))
    tiers = p.get('tiers') or {}
    out.append('  season pass: %d looks; tiers claimed %d (free) and %d (premium, owned only); level ups seen %d, pass XP seen %d; '
               'premium claims tried without it %d; below its level %d, no season %d' % (
                   p.get('looks', 0), p.get('tiers_claimed', 0), p.get('premium_claimed', 0), p.get('level_ups', 0), p.get('xp_gained', 0),
                   p.get('premium_probes', 0), p.get('below_level', 0), p.get('no_season', 0)))
    out.append('  pass tiers of the bots: %s' % (', '.join('%s %d' % (k, tiers[k]) for k in sorted(tiers, key=lambda k: int(k))) or '-'))
    ch = t.get('chased') or {}
    out.append('  tasks: chased %s; done %d (challenges), bounties taken %d / done %d; own kills counted %d' % (
        ', '.join('%s %d' % (k, ch[k]) for k in sorted(ch, key=lambda k: (-ch[k], k))[:8]) or 'none', t.get('done', 0),
        t.get('bounties_taken', 0), t.get('bounties_done', 0), t.get('counted_own', 0)))
    fs = st.get('findings') or {}
    out.append('  findings (%d kinds)%s' % (len(fs), '' if fs else ': none'))
    for kind in sorted(fs, key=lambda k: (-fs[k].get('n', 0), k)):
        f = fs[kind]
        first = f.get('first') or {}
        out.append('%5dx %s; first: %s: %s' % (f.get('n', 0), kind, first.get('bot') or '?', first.get('detail') or ''))
        for e in f.get('examples') or []:
            out.append('        also: %s: %s' % (e.get('bot') or '?', e.get('detail') or ''))
    return out
