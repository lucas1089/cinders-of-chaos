#!/usr/bin/env python3
"""Launch check (O440): are the launch switches of the INSTALLED server right? `chaos-ctl.sh launch-check [--json]`.

Reads the installed server folder, the env files, the backup folder, the checkout and counts from the database. Changes
NOTHING. One line per check: OK, WARN or FAIL, a short name and one sentence; the last line sums them up. Exit 1 when any
check is FAIL, else 0. A check that cannot run (a file is missing, the database is down, a Lua config does not read) is a
FAIL that says why, never a crash and never a silent OK. The Lua configs are read with a small tolerant reader (a regex on
the known keys); what it cannot read is "cannot read", never a guess. The key of the client guard is only tested for
presence: it is never printed, logged or hashed.

Checks (name: FAIL / WARN rule), server/README.md "Launch check (O440)":
  beta_config     beta_config.lua enabled: FAIL when true (unless --beta) or unreadable
  beta_mode       beta_mode_config.lua enabled (beta test mode, file only: it is read at the start): FAIL when true
  beta_cron       /etc/cron.d/chaos-beta-coins (docs/BETA.md section 4): FAIL when the file exists, also with --beta
  payments        payments env: FAIL on a mock provider; WARN with no live provider (Mercado Pago, PayPal) or a test token
  test_files      zz_* / ztest* under data/scripts, ztest* in the server folder: FAIL, at most 5 listed
  timezone        chaos_timezone.py: FAIL when the machine is not on America/Sao_Paulo (UTC-3), or CHAOS_TIMEZONE
  max_players     config.lua maxPlayers: WARN "owner decision: 300 or 400"; with --beta defaults to 300 (B4);
                  with --max-players N: FAIL when different
  wide_spell_ids  config.lua chaosWideSpellIds: FAIL when false, missing or unreadable (new spells need 16-bit ids)
  launch_date     launch_config.lua (O463, the one launch value): "open" = WARN "no launch date is set" (the owner's hold of
                  2026-11-10; the checks below still run, those that need the date say what they skip); a date = OK; FAIL when
                  unreadable, not a date, off the hour, or different from --launch
  dates_season    season_config.lua Season 1: the start is the launch. Open: OK (it waits, no start in the file); a date: OK;
                  FAIL when the file has its own date that is not the launch, or follows another value than the launch
  dates_pvp       battleground_config.lua PvP season epoch: the same rule, WARN where season is FAIL
  dates_founder   founder_config.lua window: the same rule as the season (FAIL); open = the pack is not on sale
  dates_creator   creator_codes_config.lua launch bonus window: the same rule as PvP (WARN); open = the bonus is off
  client_guard    config.lua clientGuardMode and the key (CHAOS_CLIENT_KEY of the env file, clientGuardKey, a key file):
                  FAIL without a key, with mode off or a dev key allowed; WARN in log mode
  world_pvp       config.lua worldType and protectionLevel, pvp_optin_config.lua enabled (F4 of docs/BETA_READINESS.md,
                  owner 2026-12-15): OK for "pvp" with PvP by choice on and protectionLevel exactly 50 (prod_config.py,
                  O370); WARN for "no-pvp" (the contingency); FAIL for open PvP ("pvp" with enabled = false, or
                  "pvp-enforced"), another value, protectionLevel other than 50, or unreadable. Config only: the OK and the WARN
                  name the engine they need, built with server/src-patches/0102-pvp-optin.patch (the binary is not read)
  patch_notes     data/patchnotes/LAUNCHDATE.md and .pt-br.md: WARN when missing; OK "not checked" while no launch date is set
  database        counts only: players, accounts, accounts with coins, players_online, chaos_beta_testers: WARN when
                  there are players or coins (expected before the wipe, not after it)
  house_store     the last chaos-ctl.sh house-store-check (data/chaos_house_store_check.json, O953): WARN when it never ran,
                  when the world map is newer than that run, or when rows of tile_store point at houses or tiles the map no
                  longer has; FAIL when the file does not read
  backup          newest database dump of the backup folder (db/chaos-db-*.sql.gz; a .partial or the data archive does
                  not count): FAIL when none, WARN when 24 hours old or more
  offsite         the copy off this machine (B13 of docs/BETA_READINESS.md), the same with and without --beta: FAIL when the env
                  file names no target (backup_offsite.sh then logs "offsite: not configured", which proves nothing), when no
                  send ever ended (.offsite_last of the backup folder, written with the log's "offsite: done"), when the last one
                  held no database dump or is older than 26 hours; WARN when the copy is not encrypted
  checkout        git checkout the server was installed from: WARN when dirty or not on main
  mc_salt         CHAOS_MC_SALT of the env file, the salt of the /ipallow hashes (server/README.md "Multi-client"): FAIL
                  when missing, empty or below 32 characters (every allowance would end at the next restart); only its
                  length is read, the value is never printed

The shell tool feeds the facts it can only get as root, on stdin, tab separated: `db NAME COUNT|ERR:reason` (one query
per count) and `pay NAME VALUE` (the pay-status lines). Nothing here runs SQL or reads the payment env itself.

usage: python3 -I server/deploy/launch_check.py --server DIR [--env-file F] [--backup-dir D] [--repo D] [--cron-file F]
           [--launch "YYYY-MM-DD HH:MM"] [--max-players N] [--env-file F] [--json] < facts
The launch is read from launch_config.lua of the server folder; --launch only overrides it (a moved date to check against).
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True   # read only: no __pycache__ in the checkout
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import chaos_timezone  # noqa: E402

# The launch is NOT a constant here (O463): it is the one value of launch_config.lua in the server folder, "open" or
# "YYYY-MM-DD HH:MM" (local time of the server, Brasilia, UTC-3). --launch overrides it. These are the days from the launch to
# the moments worked out from it, as launch_config.lua `offsets` (read from the file when it has them).
OFFSETS = {'freeze': -5, 'wipe': -2, 'rehearsal': -1, 'founderEnd': 28}
SEASON1_DAYS = 91   # season_config.lua lengthDays (Season 1 ends that many days after the launch)
LAUNCH_FILE = 'launch_config.lua'
BACKUP_MAX_HOURS = 24
OFFSITE_MAX_HOURS = 26   # chaos_health.py: the copy is sent every 6 hours
OFFSITE_KEYS = ('CHAOS_BACKUP_REMOTE', 'CHAOS_BACKUP_RSYNC')   # backup_offsite.sh: either is a target
LIST_MAX = 5
MC_SALT_MIN = 32   # multiclient.lua SALT_MIN: a shorter CHAOS_MC_SALT is ignored by the server
BETA_MAX_PLAYERS = 300   # docs/BETA_READINESS.md B4 (owner decision 2026-12-22): beta cap is 300
PROTECTION_LEVEL = 50   # prod_config.py protectionLevel (O370): the Arena's entry level, no PvP below it
ENGINE_PVP_PATCH = '0102-pvp-optin'   # server/src-patches/: F4 needs it in the engine as well as pvp_optin.lua
CRON_FILE = '/etc/cron.d/chaos-beta-coins'
DB_COUNTS = ('players', 'accounts', 'accounts_with_coins', 'players_online', 'beta_testers')


# ------------------------------------------------------------------ a small tolerant Lua reader
def cut_line_comment(line):
    """The line without its `--` comment (quotes respected)."""
    q = None
    i = 0
    while i < len(line):
        c = line[i]
        if q:
            if c == '\\':
                i += 2
                continue
            if c == q:
                q = None
        elif c in '"\'':
            q = c
        elif line.startswith('--', i):
            return line[:i]
        i += 1
    return line


def strip_comments(text):
    text = re.sub(r'--\[(=*)\[.*?\]\1\]', '', text, flags=re.S)
    return '\n'.join(cut_line_comment(line) for line in text.split('\n'))


SCALAR = r'(true|false|-?\d+(?:\.\d+)?|"[^"\n]*"|\'[^\'\n]*\')(?=\s*(?:[,;}]|$))'


def scalar(token):
    if token == 'true':
        return True
    if token == 'false':
        return False
    if token[0] in '"\'':
        return token[1:-1]
    return float(token) if '.' in token else int(token)


def lua_value(text, key, start=0):
    """The first `key = scalar` (bool, int, float or string) at or after `start`, or None. A key that follows a dot or a
    word character is another key. Comments are not part of `text` (strip_comments first)."""
    m = re.compile(r'(?<![\w.])%s\s*=\s*%s' % (re.escape(key), SCALAR), re.M).search(text, start)
    return scalar(m.group(1)) if m else None


def lua_table(text, key):
    """The text of the first `key = { ... }` (balanced braces, strings skipped), or None."""
    m = re.compile(r'(?<![\w.])%s\s*=\s*\{' % re.escape(key)).search(text)
    if not m:
        return None
    depth = 0
    q = None
    i = m.end() - 1
    start = i
    while i < len(text):
        c = text[i]
        if q:
            if c == '\\':
                i += 1
            elif c == q:
                q = None
        elif c in '"\'':
            q = c
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    return None


def to_datetime(v, hour=0):
    """A Lua date value as a naive local datetime: YYYYMMDD at `hour`, "YYYY-MM-DD [HH:MM]", or a unix time (local
    time of this machine). None when it is none of these."""
    try:
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, int):
            if 19000101 <= v <= 99991231:
                return datetime.datetime(v // 10000, v // 100 % 100, v % 100, int(hour or 0), 0)
            if v >= 10 ** 9:
                return datetime.datetime.fromtimestamp(v)
            return None
        if isinstance(v, str):
            m = re.match(r'^(\d{4})-(\d{2})-(\d{2})(?: (\d{1,2}):(\d{2}))?$', v.strip())
            if m:
                h = int(m.group(4)) if m.group(4) is not None else int(hour or 0)
                return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), h,
                                         int(m.group(5) or 0))
    except (ValueError, OverflowError, OSError):
        return None
    return None


def fmt(dt):
    return dt.strftime('%Y-%m-%d %H:%M')


def parse_launch(s):
    return datetime.datetime.strptime(s.strip(), '%Y-%m-%d %H:%M')


OPEN = 'open'


def read_launch_config(text):
    """launch_config.lua (O463) -> {'launch': None | datetime, 'open': bool, 'raw': str | None, 'offsets': {...}} or None when
    the text is None. A value that is not "open" and not a date has launch None, open False and its text in 'raw': the caller
    reports it. The one value must be on one line in double quotes."""
    if text is None:
        return None
    t = strip_comments(text)
    raw = lua_value(t, 'launch')
    raw = raw if isinstance(raw, str) else None
    offsets = dict(OFFSETS)
    block = lua_table(t, 'offsets')
    if block:
        for k in OFFSETS:
            v = lua_value(block, k)
            if isinstance(v, int) and not isinstance(v, bool):
                offsets[k] = v
    launch = None
    if raw is not None and raw != OPEN:
        try:
            launch = parse_launch(raw)
        except ValueError:
            launch = None
    return {'launch': launch, 'open': raw == OPEN, 'raw': raw, 'offsets': offsets}


def launch_text(launch):
    return 'open (no date)' if launch is None else fmt(launch)


def env_has(text, key):
    """True when the env file's text sets KEY to a non-empty value. The value is never returned."""
    value = chaos_timezone.env_file_value(text, key)
    return bool(value.strip())


# ------------------------------------------------------------------ the facts of the shell tool
def parse_facts(text):
    """{'db': {name: int | 'ERR:reason'}, 'pay': {name: value}} from the shell tool's tab separated lines."""
    facts = {'db': {}, 'pay': {}}
    for line in (text or '').splitlines():
        p = line.rstrip('\r\n').split('\t')
        if len(p) < 3 or p[0] not in facts:
            continue
        name, value = p[1].strip(), p[2].strip()
        if p[0] == 'db':
            facts['db'][name] = int(value) if re.fullmatch(r'\d{1,12}', value) else (
                value if value.startswith('ERR:') else 'ERR:database')
        else:
            facts['pay'][name] = value
    return facts


# ------------------------------------------------------------------ one function per check: inputs in, (status, name, text) out
def ok(name, text):
    return ('OK', name, text)


def warn(name, text):
    return ('WARN', name, text)


def fail(name, text):
    return ('FAIL', name, text)


def unreadable(name, what):
    return fail(name, 'cannot read %s' % what)


def check_beta_config(text, path='beta_config.lua', beta=False):
    name = 'beta_config'
    if text is None:
        return unreadable(name, path)
    v = lua_value(strip_comments(text), 'enabled')
    if v is True:
        if beta:
            return ok(name, '%s enabled = true: free starter coins for beta only.' % path)
        return fail(name, '%s has enabled = true: every new account gets free starter coins. Set enabled = false.' % path)
    if v is False:
        return ok(name, '%s enabled = false: no free starter coins.' % path)
    return unreadable(name, "'enabled' in %s" % path)


def check_beta_mode(text, path='beta_mode_config.lua'):
    name = 'beta_mode'
    if text is None:
        return unreadable(name, path)
    v = lua_value(strip_comments(text), 'enabled')
    if v is True:
        return fail(name, '%s has enabled = true: the weekly and daily gameplay limits are lifted. '
                    'chaos-ctl.sh beta-mode off, then restart.' % path)
    if v is False:
        return ok(name, '%s enabled = false: the gameplay limits hold (read at the start of the scripts).' % path)
    return unreadable(name, "'enabled' in %s" % path)


def check_beta_cron(exists, path=CRON_FILE):
    name = 'beta_cron'
    if exists:
        return fail(name, '%s exists: it refills every account with coins every minute. Remove it (docs/BETA.md section 4).' % path)
    return ok(name, 'no beta coins cron (%s).' % path)


def check_payments(pay):
    name = 'payments'
    if not pay or 'pix_provider' not in pay or 'paypal_provider' not in pay:
        return fail(name, 'cannot read the payments status (chaos-ctl.sh pay-status gave nothing)')
    pix, ppl = pay.get('pix_provider', 'off'), pay.get('paypal_provider', 'off')
    if pay.get('mock') == 'yes' or pix == 'mock' or ppl == 'mock':
        return fail(name, 'a mock payment provider is on: it approves every donation for free. Use mercadopago, paypal or off.')
    live = []
    if pix == 'mercadopago':
        live.append('Pix (Mercado Pago)')
    if ppl == 'paypal':
        live.append('PayPal')
    if not live:
        return warn(name, 'no live payment provider (Pix %s, PayPal %s): donations are off. Fine only if that is the plan.' % (pix, ppl))
    if pix == 'mercadopago' and pay.get('mp_token') == 'test':
        return warn(name, 'Pix is on, but the Mercado Pago token is a TEST token.')
    return ok(name, 'live provider: %s, no mock.' % ', '.join(live))


def find_test_files(server):
    """Relative paths of zz_* and ztest* files under data/scripts, and ztest* entries in the server folder."""
    found = []
    base = os.path.join(server, 'data', 'scripts')
    for root, _dirs, files in os.walk(base):
        for f in files:
            if f.startswith('zz_') or f.startswith('ztest'):
                found.append(os.path.relpath(os.path.join(root, f), server))
    try:
        for entry in os.listdir(server):
            if entry.startswith('ztest'):
                found.append(entry)
    except OSError:
        pass
    return sorted(found)


def check_test_files(server):
    name = 'test_files'
    if not os.path.isdir(os.path.join(server, 'data', 'scripts')):
        return unreadable(name, '%s (no data/scripts)' % server)
    found = find_test_files(server)
    if not found:
        return ok(name, 'no zz_* or ztest* file in data/scripts or the server folder.')
    shown = ', '.join(found[:LIST_MAX])
    more = ' and %d more' % (len(found) - LIST_MAX) if len(found) > LIST_MAX else ''
    return fail(name, '%d test only file(s): %s%s. Remove them (docs/LAUNCH.md section 11).' % (len(found), shown, more))


def check_timezone(names, offset, zone, exp_offset):
    r = chaos_timezone.evaluate(names, offset, zone, exp_offset)
    if r['ok']:
        return ok('timezone', r['detail'] + '.')
    return fail('timezone', r['detail'])


def check_max_players(text, want, path='config.lua', beta=False):
    name = 'max_players'
    if text is None:
        return unreadable(name, path)
    v = lua_value(strip_comments(text), 'maxPlayers')
    if not isinstance(v, int) or isinstance(v, bool):
        return unreadable(name, "'maxPlayers' in %s" % path)
    if want is None and beta:
        want = BETA_MAX_PLAYERS
    if want is None:
        return warn(name, 'maxPlayers = %d (owner decision: 300 or 400).' % v)
    if v != want:
        return fail(name, 'maxPlayers = %d, expected %d.' % (v, want))
    return ok(name, 'maxPlayers = %d, as expected.' % v)


def check_wide_spell_ids(text, path='config.lua'):
    name = 'wide_spell_ids'
    if text is None:
        return unreadable(name, path)
    v = lua_value(strip_comments(text), 'chaosWideSpellIds')
    if v is True:
        return ok(name, 'chaosWideSpellIds = true: 16-bit spell ids are on (new spells work).')
    remedy = ('Run chaos-ctl.sh widespellids-on, re-run register_spells.py '
              '(or Atualizar servidor / install_all.py --only spells) to uncomment the new spells, then restart.')
    if v is False:
        return fail(name, 'chaosWideSpellIds = false: new spells need 16-bit spell ids. ' + remedy)
    return fail(name, 'chaosWideSpellIds is not set or unreadable in %s: engine defaults to false and new spells fail. %s'
                % (path, remedy))


def check_launch_date(text, given, path=LAUNCH_FILE):
    """text: launch_config.lua or None; given: the --launch datetime or None. Returns the check."""
    name = 'launch_date'
    if text is None:
        return unreadable(name, path)
    c = read_launch_config(text)
    if c['raw'] is None:
        return unreadable(name, "'launch' in %s (one line: launch = \"open\" or \"YYYY-MM-DD HH:MM\")" % path)
    if not c['open'] and c['launch'] is None:
        return fail(name, '%s: launch = "%s" is neither "open" nor a real "YYYY-MM-DD HH:MM". Fix it (docs/LAUNCH.md).' % (path, c['raw']))
    if c['launch'] is not None and c['launch'].minute != 0:
        return fail(name, '%s: launch %s is not on the hour: Season 1, PvP season 1 and the Tower season start at an hour.'
                    % (path, fmt(c['launch'])))
    if c['launch'] is None:
        if given is None:
            return warn(name, 'no launch date is set (launch = "open" in %s, owner hold of 2026-11-10). Nothing starts by itself on a '
                        'launch date; the checks that need the date are skipped. Set it: docs/LAUNCH.md "Launch date: on hold".' % path)
        return warn(name, '%s is open (no launch date) but --launch %s was given: the date checks compare the configs with %s.'
                    % (path, fmt(given), fmt(given)))
    if given is not None and given != c['launch']:
        return fail(name, '%s says the launch is %s, --launch says %s.' % (path, fmt(c['launch']), fmt(given)))
    return ok(name, 'the launch is %s (server local time), the one value of %s.' % (fmt(c['launch']), path))


def effective_launch(text, given):
    """The launch the date checks use: --launch when given, else the one value of launch_config.lua (None = open). And the
    launch the config itself says (None = open or unreadable)."""
    c = read_launch_config(text)
    cfg_launch = c['launch'] if c else None
    return (given if given is not None else cfg_launch), cfg_launch


SAME = object()


def follows_launch(t):
    """True when a config reads the one launch value (launch_core.lua) instead of holding its own date (comments cut)."""
    return 'launch_core.lua' in t


def _follow(name, severity, what, launch, cfg_launch, derived):
    """The decision of a config that reads the one launch value. `derived` = text for a set launch (derived dates)."""
    bad = fail if severity == 'FAIL' else warn
    if cfg_launch is SAME:
        cfg_launch = launch
    if cfg_launch != launch:
        return bad(name, '%s follows launch_config.lua, which says %s, not %s.' % (what, launch_text(cfg_launch), launch_text(launch)))
    if launch is None:
        return ok(name, '%s waits for the launch date: it follows launch_config.lua (open), no date in the file.' % what)
    return ok(name, '%s follows launch_config.lua: %s.' % (what, derived))


def check_dates_season(text, launch, path='season_config.lua', cfg_launch=SAME, offsets=None):
    name = 'dates_season'
    if text is None:
        return unreadable(name, path)
    t = strip_comments(text)
    offsets = offsets or OFFSETS
    if follows_launch(t):
        derived = ''
        if launch is not None:
            days = lua_value(t, 'lengthDays')
            days = days if isinstance(days, int) and not isinstance(days, bool) else SEASON1_DAYS
            derived = 'Season 1 runs %s to %s' % (fmt(launch), fmt(launch + datetime.timedelta(days=days)))
        return _follow(name, 'FAIL', 'Season 1', launch, cfg_launch, derived)
    block = lua_table(t, 'seasons')
    chunk = None
    if block:
        ids = [m for m in re.finditer(r'(?<![\w.])id\s*=\s*(\d+)', block)]
        for i, m in enumerate(ids):
            if int(m.group(1)) == 1:
                chunk = block[m.end():ids[i + 1].start() if i + 1 < len(ids) else len(block)]
                break
    if chunk is None:
        return unreadable(name, 'Season 1 in %s' % path)
    hour = lua_value(chunk, 'hour')
    hour = hour if isinstance(hour, int) and not isinstance(hour, bool) else 0
    start = to_datetime(lua_value(chunk, 'start'), hour)
    finish = to_datetime(lua_value(chunk, 'finish'), hour)
    if start is None or finish is None:
        return unreadable(name, 'start and finish of Season 1 in %s' % path)
    if launch is None:
        return fail(name, 'Season 1 has its own date (%s to %s) in %s while the launch is open: it would start by itself. '
                    'Read the one launch value (launch_core.lua).' % (fmt(start), fmt(finish), path))
    text_ = 'Season 1 runs %s to %s (server local time).' % (fmt(start), fmt(finish))
    if start != launch:
        return fail(name, 'Season 1 starts %s, not at the launch %s. Season 1 to %s (server local time).'
                    % (fmt(start), fmt(launch), fmt(finish)))
    return ok(name, text_)


def check_dates_pvp(text, launch, path='battleground_config.lua', cfg_launch=SAME, offsets=None):
    name = 'dates_pvp'
    if text is None:
        return unreadable(name, path)
    t = strip_comments(text)
    season = lua_table(t, 'season')
    if follows_launch(t):
        derived = ''
        weeks = lua_value(season, 'weeks') if season else None
        if launch is not None:
            end = ''
            if isinstance(weeks, int) and not isinstance(weeks, bool) and weeks > 0:
                end = ' to %s' % fmt(launch + datetime.timedelta(weeks=weeks))
            derived = 'PvP Season 1 runs %s%s' % (fmt(launch), end)
        return _follow(name, 'WARN', 'PvP Season 1', launch, cfg_launch, derived)
    epoch = lua_table(season, 'epoch') if season else None
    weeks = lua_value(season, 'weeks') if season else None
    if not epoch:
        return unreadable(name, 'the PvP season epoch in %s' % path)
    parts = {k: lua_value(epoch, k) for k in ('year', 'month', 'day', 'hour')}
    try:
        start = datetime.datetime(parts['year'], parts['month'], parts['day'], parts['hour'] or 0, 0)
    except (TypeError, ValueError):
        return unreadable(name, 'the PvP season epoch in %s' % path)
    end = ''
    if isinstance(weeks, int) and not isinstance(weeks, bool) and weeks > 0:
        end = ' to %s' % fmt(start + datetime.timedelta(weeks=weeks))
    if launch is None:
        return warn(name, 'PvP Season 1 has its own epoch (%s) in %s while the launch is open. Read the one launch value.'
                    % (fmt(start), path))
    if start != launch:
        return warn(name, 'PvP Season 1 starts %s%s, not at the launch %s.' % (fmt(start), end, fmt(launch)))
    return ok(name, 'PvP Season 1 runs %s%s (server local time).' % (fmt(start), end))


def check_dates_founder(text, launch, path='founder_config.lua', cfg_launch=SAME, offsets=None):
    name = 'dates_founder'
    if text is None:
        return unreadable(name, path)
    t = strip_comments(text)
    offsets = offsets or OFFSETS
    if follows_launch(t):
        derived = ''
        if launch is not None:
            derived = 'the Founder Pack is on sale %s to %s' % (fmt(launch), fmt(launch + datetime.timedelta(days=offsets['founderEnd'])))
        r = _follow(name, 'FAIL', 'the Founder Pack', launch, cfg_launch, derived)
        if r[0] == 'OK' and launch is None:
            return ok(name, 'the Founder Pack is not on sale: it follows launch_config.lua (open), no sale window.')
        return r
    m = re.search(r'(?m)^[ \t]*local[ \t]+START[ \t]*=[ \t]*"([^"\n]*)"', t)
    sv = m.group(1) if m else lua_value(t, 'start')
    m = re.search(r'(?m)^[ \t]*local[ \t]+END[ \t]*=[ \t]*"([^"\n]*)"', t)
    ev = m.group(1) if m else lua_value(t, 'end')
    start, end = to_datetime(sv), to_datetime(ev)
    if start is None or end is None:
        return unreadable(name, 'the Founder Pack window in %s' % path)
    if launch is None:
        return fail(name, 'the Founder Pack has its own window (%s to %s) in %s while the launch is open: it would go on sale by '
                    'itself. Read the one launch value.' % (fmt(start), fmt(end), path))
    if start != launch:
        return fail(name, 'the Founder Pack starts %s, not at the launch %s (ends %s).' % (fmt(start), fmt(launch), fmt(end)))
    return ok(name, 'the Founder Pack is on sale %s to %s (server local time).' % (fmt(start), fmt(end)))


def check_dates_creator(text, launch, path='creator_codes_config.lua', cfg_launch=SAME, offsets=None):
    name = 'dates_creator'
    if text is None:
        return unreadable(name, path)
    t = strip_comments(text)
    days = lua_value(t, 'launchBonusDays')
    if follows_launch(t):
        if not isinstance(days, int) or isinstance(days, bool):
            return unreadable(name, 'launchBonusDays in %s' % path)
        derived = ''
        if launch is not None:
            derived = 'the creator launch bonus runs %s to %s' % (fmt(launch), fmt(launch + datetime.timedelta(days=days)))
        r = _follow(name, 'WARN', 'the creator launch bonus', launch, cfg_launch, derived)
        if r[0] == 'OK' and launch is None:
            return ok(name, 'the creator launch bonus is off: it follows launch_config.lua (open), no window.')
        return r
    start = to_datetime(lua_value(t, 'launchBonusStart'))
    if start is None or not isinstance(days, int) or isinstance(days, bool):
        return unreadable(name, 'the creator launch bonus window in %s' % path)
    end = start + datetime.timedelta(days=days)
    if launch is None:
        return warn(name, 'the creator launch bonus has its own start (%s) in %s while the launch is open. Read the one launch value.'
                    % (fmt(start), path))
    if start != launch:
        return warn(name, 'the creator launch bonus starts %s, not at the launch %s (%d days).' % (fmt(start), fmt(launch), days))
    return ok(name, 'the creator launch bonus runs %s to %s (server local time).' % (fmt(start), fmt(end)))


def check_client_guard(config_text, env_text, key_file_ok, path='config.lua'):
    """config_text: config.lua or None; env_text: the env file or None; key_file_ok: the clientGuardKeyFile exists and
    is not empty. The key value is never looked at beyond "is something there"."""
    name = 'client_guard'
    if config_text is None:
        return unreadable(name, path)
    t = strip_comments(config_text)
    mode = lua_value(t, 'clientGuardMode')
    if mode is None:
        return fail(name, "clientGuardMode is not set in %s: the engine default is off, anyone's client may play." % path)
    if not isinstance(mode, str):
        return unreadable(name, "'clientGuardMode' in %s" % path)
    if lua_value(t, 'clientGuardAllowDevKey') is True:
        return fail(name, 'clientGuardAllowDevKey = true: the public development key would be accepted.')
    literal = lua_value(t, 'clientGuardKey')
    env_key = env_text is not None and env_has(env_text, 'CHAOS_CLIENT_KEY')
    key_set = (isinstance(literal, str) and literal != '') or env_key or key_file_ok
    if mode.lower() == 'off':
        return fail(name, 'clientGuardMode = "off": any client may play. Use "enforce".')
    if not key_set:
        return fail(name, 'no client key (CHAOS_CLIENT_KEY of the env file, clientGuardKey or clientGuardKeyFile): every login would fail.')
    if mode.lower() == 'log':
        return warn(name, 'clientGuardMode = "log": the guard only logs. Use "enforce" for the launch.')
    return ok(name, 'clientGuardMode = "%s", a client key is set.' % mode)


def check_world_pvp(config_text, optin_text, path='config.lua', optin_path='pvp_optin_config.lua'):
    """F4 (docs/BETA_READINESS.md, owner 2026-12-15): the beta opens with worldType "pvp" and PvP by choice
    (pvp_optin_config.lua enabled = true: a player fights a player only when both turned their PvP on). "no-pvp" is the
    contingency. Open PvP never. The engine reads worldType in any case. Both modes need the engine built with
    ENGINE_PVP_PATCH: pvp_optin.lua (onTargetCombat) alone leaves fields, damage conditions and doTargetCombat from Lua
    open, and without it the no-pvp arena floor is not a PvP tile. The binary has no mark of its patches, so the line
    names the requirement instead of checking it."""
    name = 'world_pvp'
    if config_text is None:
        return unreadable(name, path)
    wt = lua_value(strip_comments(config_text), 'worldType')
    if not isinstance(wt, str):
        return unreadable(name, "'worldType' in %s" % path)
    wt = wt.lower()
    if wt in ('pvp', 'no-pvp'):
        prot = lua_value(strip_comments(config_text), 'protectionLevel')
        if not isinstance(prot, int) or isinstance(prot, bool):
            return unreadable(name, "'protectionLevel' in %s" % path)
        if prot != PROTECTION_LEVEL:
            return fail(name, 'protectionLevel = %d: expected exactly %d (prod_config.py).' % (prot, PROTECTION_LEVEL))
    if wt == 'no-pvp':
        return warn(name, 'worldType = "no-pvp": the contingency of F4, no PvP but the arena. The plan is "pvp" with PvP by choice. '
                    'pvp_optin.lua turns PvP by choice off in this world (no toggle, no mark, whatever %s says). '
                    'The arena needs the engine built with %s.' % (optin_path, ENGINE_PVP_PATCH))
    if wt != 'pvp':
        return fail(name, 'worldType = "%s": PvP would be open to everyone. Use "pvp" with PvP by choice, or "no-pvp".' % wt)
    if optin_text is None:
        return unreadable(name, optin_path)
    v = lua_value(strip_comments(optin_text), 'enabled')
    if v is True:
        return ok(name, 'worldType = "pvp", %s enabled = true, protectionLevel = %d: PvP only between players who turned it on. '
                  'Config only: the rule is pvp_optin.lua (onTargetCombat) with the engine built with %s (fields, conditions, '
                  'doTargetCombat from Lua).' % (optin_path, prot, ENGINE_PVP_PATCH))
    if v is False:
        return fail(name, 'worldType = "pvp" with %s enabled = false: PvP is open to everyone. Set enabled = true, '
                    'or worldType = "no-pvp".' % optin_path)
    return unreadable(name, "'enabled' in %s" % optin_path)


def patch_note_names(launch):
    d = launch.strftime('%Y-%m-%d')
    return ['%s.md' % d, '%s.pt-br.md' % d]


def check_patch_notes(server, launch):
    name = 'patch_notes'
    if launch is None:
        return ok(name, 'not checked: no launch date is set, so there is no launch patch note to look for.')
    folder = os.path.join(server, 'data', 'patchnotes')
    names = patch_note_names(launch)
    missing = [n for n in names if not os.path.isfile(os.path.join(folder, n))]
    if missing:
        return warn(name, 'missing in data/patchnotes: %s.' % ', '.join(missing))
    return ok(name, 'data/patchnotes has %s.' % ' and '.join(names))


def check_database(db):
    name = 'database'
    if not db:
        return fail(name, 'cannot read the database (no counts from chaos-ctl.sh)')
    bad = [k for k in DB_COUNTS if not isinstance(db.get(k), int)]
    if bad:
        reasons = []
        for k in bad:
            v = db.get(k)
            reasons.append('%s (%s)' % (k, v[4:] if isinstance(v, str) and v.startswith('ERR:') else 'missing'))
        return fail(name, 'cannot read: %s.' % ', '.join(reasons))
    line = 'players %d, accounts %d, accounts with coins %d, online %d, beta testers %d' % tuple(db[k] for k in DB_COUNTS)
    if db['players'] > 0 or db['accounts_with_coins'] > 0:
        return warn(name, line + ' (counts only). Expected before the wipe, not after it.')
    return ok(name, line + ' (counts only).')


def is_dump_name(f):
    """backup.sh's finished dump: db/chaos-db-<name>-YYYYmmdd-HHMMSS.sql.gz (its .partial is renamed only when checked)"""
    return f.startswith('chaos-db-') and f.endswith('.sql.gz')


def newest_dump(folder):
    """(mtime, relative path) of the newest finished database dump in folder/db, or None. Only the dump name counts, as in
    chaos_health.py: a .partial left by a killed run, the data archive or any other file is no backup."""
    best = None
    db = os.path.join(folder, 'db')
    try:
        names = os.listdir(db)
    except OSError:
        return None
    for f in names:
        if not is_dump_name(f):
            continue
        p = os.path.join(db, f)
        try:
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            m = os.path.getmtime(p)
        except OSError:
            continue
        if best is None or m > best[0]:
            best = (m, os.path.join('db', f))
    return best


def check_backup(folder, now, max_hours=BACKUP_MAX_HOURS):
    name = 'backup'
    if not folder or not os.path.isdir(folder):
        return fail(name, 'cannot read the backup folder %s' % (folder or '(none)'))
    best = newest_dump(folder)
    if best is None:
        return fail(name, 'no database dump (db/chaos-db-*.sql.gz) in %s. Run chaos-ctl.sh backup.' % folder)
    hours = (now - best[0]) / 3600.0
    if hours >= max_hours:
        return warn(name, 'the newest backup is %.1f hours old (limit %d). Run chaos-ctl.sh backup.' % (hours, max_hours))
    return ok(name, 'the newest backup is %.1f hours old.' % max(hours, 0.0))


def check_offsite(folder, env_text, now, max_hours=OFFSITE_MAX_HOURS):
    """B13: did a dump leave this machine? Reads the stamp backup_offsite.sh writes just before it logs "offsite: done": the
    time, `encryption=X remote=... rsync=...`, then the file names. The target itself is not asked and never printed."""
    name = 'offsite'
    if env_text is None:
        return fail(name, 'cannot read the env file, so the off-site target is unknown.')
    if not any(env_has(env_text, k) for k in OFFSITE_KEYS):
        return fail(name, 'no off-site copy: %s are empty. A backup on this disk dies with it (docs/LAUNCH.md section 7).'
                    % ' and '.join(OFFSITE_KEYS))
    path = os.path.join(folder or '', '.offsite_last')
    text = read_text(path)
    if text is None:
        return fail(name, 'a target is set, but no copy was ever sent (no "offsite: done"). Run systemctl start chaos-backup, '
                    'then read /var/log/chaos/backup.log.')
    lines = text.split('\n')
    try:
        sent = datetime.datetime.fromisoformat(lines[0].strip()).timestamp()
    except ValueError:
        return fail(name, 'cannot read %s' % path)
    if not any(is_dump_name(x.strip()) for x in lines[2:]):
        return fail(name, 'the last off-site copy held no database dump.')
    hours = (now - sent) / 3600.0
    if hours >= max_hours:
        return fail(name, 'the last off-site copy is %.1f hours old (limit %d). Read /var/log/chaos/backup.log.' % (hours, max_hours))
    m = re.match(r'encryption=(\S+)', lines[1])
    if not m or m.group(1) == 'none':
        return warn(name, 'the off-site copy is not encrypted, and the dump holds password hashes (docs/LAUNCH.md section 7).')
    return ok(name, 'the last off-site copy is %.1f hours old, encrypted (%s).' % (max(hours, 0.0), m.group(1)))


HOUSE_STORE_FILE = 'chaos_house_store_check.json'   # written by server/tools/house_store_check.py (O953)


def world_map(server):
    """the world map of the server folder: config.lua mapName under data/world, else the one .otbm there, else None"""
    world = os.path.join(server, 'data', 'world')
    text = read_text(os.path.join(server, 'config.lua')) or ''
    m = re.search(r'^\s*mapName\s*=\s*"([^"]+)"', text, re.M)
    if m and os.path.isfile(os.path.join(world, m.group(1) + '.otbm')):
        return os.path.join(world, m.group(1) + '.otbm')
    try:
        maps = sorted(n for n in os.listdir(world) if n.endswith('.otbm'))
    except OSError:
        return None
    return os.path.join(world, maps[0]) if len(maps) == 1 else None


def check_house_store(server):
    """O953: the last house_store_check.py run. WARN when it never ran, when the map is newer than the run, or when rows of
    the house item store point at houses or tiles the map no longer has; FAIL only when the status file does not read."""
    name = 'house_store'
    path = os.path.join(server, 'data', HOUSE_STORE_FILE)
    if not os.path.exists(path):
        return warn(name, 'the house item store was never checked against this map. Run chaos-ctl.sh house-store-check.')
    try:
        with open(path, encoding='utf-8') as f:
            st = json.load(f)
        t, orphans, items = int(st['time']), int(st['orphans']), int(st.get('orphanItems', 0))
    except (OSError, ValueError, KeyError, TypeError):
        return fail(name, 'cannot read %s' % path)
    mp = world_map(server)
    try:
        newer = mp is not None and os.path.getmtime(mp) > t
    except OSError:
        newer = False
    if newer:
        return warn(name, 'the map changed after the last house item store check. Run chaos-ctl.sh house-store-check.')
    if orphans:
        return warn(name, '%d row(s) of the house item store (%d item(s)) point at houses or tiles the map no longer has: '
                    'chaos-ctl.sh house-store-check --rescue before the first start.' % (orphans, items))
    return ok(name, 'every row of the house item store is on a house tile of the map.')


def git_facts(repo, run):
    """{branch, commit, dirty, on_main, describe} of the checkout, or None. run(args) -> (code, stdout)."""
    g = ['git', '-C', repo, '-c', 'safe.directory=' + repo]
    code, out = run(g + ['rev-parse', '--short', 'HEAD'])
    if code != 0 or not out.strip():
        return None
    commit = out.strip()
    code, out = run(g + ['symbolic-ref', '--short', '-q', 'HEAD'])
    branch = out.strip() if code == 0 and out.strip() else ''
    code, out = run(g + ['status', '--porcelain', '--untracked-files=all'])
    if code != 0:
        return None
    dirty = len([line for line in out.splitlines() if line.strip()])
    head = run(g + ['rev-parse', 'HEAD'])[1].strip()
    on_main = branch == 'main'
    if not on_main and head:
        for ref in ('refs/heads/main', 'refs/remotes/origin/main'):
            code, out = run(g + ['rev-parse', '-q', '--verify', ref])
            if code == 0 and out.strip() == head:
                on_main = True
    code, out = run(g + ['describe', '--tags', '--always'])
    return {'branch': branch, 'commit': commit, 'dirty': dirty, 'on_main': on_main,
            'describe': out.strip() if code == 0 else commit}


def check_checkout(facts, repo=''):
    name = 'checkout'
    if facts is None:
        return fail(name, 'cannot read the git checkout %s' % (repo or '(none)'))
    where = ('branch %s' % facts['branch']) if facts['branch'] else 'detached at %s' % facts['describe']
    line = '%s, commit %s' % (where, facts['commit'])
    problems = []
    if facts['dirty']:
        problems.append('dirty (%d changed or untracked file(s))' % facts['dirty'])
    if not facts['on_main']:
        problems.append('not on main')
    if problems:
        return warn(name, '%s: %s.' % (line, ' and '.join(problems)))
    return ok(name, '%s, clean, on main.' % line)


# ------------------------------------------------------------------ the whole run
def check_mc_salt(env_text, path='the env file'):
    """/ipallow keeps salted hashes of the addresses (server/README.md "Multi-client"). The salt is CHAOS_MC_SALT of the env
    file only; without it the server makes one per run and every allowance ends at the next restart (the daily save).
    Only the length is read: the value is never returned or printed."""
    name = 'mc_salt'
    if env_text is None:
        return unreadable(name, path)
    n = len(chaos_timezone.env_file_value(env_text, 'CHAOS_MC_SALT').strip())
    fix = 'chaos_update.sh makes it once at the next update, or docs/LAUNCH.md section 3'
    if n == 0:
        return fail(name, 'no CHAOS_MC_SALT in %s: every /ipallow ends at the next restart (%s).' % (path, fix))
    if n < MC_SALT_MIN:
        return fail(name, 'CHAOS_MC_SALT in %s is shorter than %d characters: the server ignores it and every /ipallow ends at '
                    'the next restart (%s).' % (path, MC_SALT_MIN, fix))
    return ok(name, 'CHAOS_MC_SALT is set: /ipallow allowances outlive a restart.')


def read_text(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


def git_runner(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ''


def run_all(opts, facts, now, zone_info=None, runner=None):
    """Every check, in order, as a list of (status, name, text). zone_info: {'names', 'offset'} (the machine's)."""
    cfg = os.path.join(opts.server, 'data', 'scripts', 'chaos')
    launch_text_ = read_text(os.path.join(cfg, LAUNCH_FILE))
    given = parse_launch(opts.launch) if opts.launch else None
    launch, cfg_launch = effective_launch(launch_text_, given)
    offsets = (read_launch_config(launch_text_) or {}).get('offsets') or OFFSETS
    env_text = read_text(opts.env_file) if opts.env_file else None
    config_text = read_text(os.path.join(opts.server, 'config.lua'))
    res = [
        check_beta_config(read_text(os.path.join(cfg, 'beta_config.lua')), beta=opts.beta),
        check_beta_mode(read_text(os.path.join(cfg, 'beta_mode_config.lua'))),
        check_beta_cron(os.path.exists(opts.cron_file), opts.cron_file),
        check_payments(facts['pay']),
        check_test_files(opts.server),
    ]
    zone = chaos_timezone.expected_zone(env_text=env_text or '')
    if zone_info is None:
        zone_info = {'names': chaos_timezone.read_zone_names(), 'offset': chaos_timezone.local_offset(now)}
    res.append(check_timezone(zone_info['names'], zone_info['offset'], zone, chaos_timezone.expected_offset(zone, now)))
    res.append(check_max_players(config_text, opts.max_players, beta=opts.beta))
    res.append(check_wide_spell_ids(config_text))
    res.append(check_launch_date(launch_text_, given))
    res.append(check_dates_season(read_text(os.path.join(cfg, 'season_config.lua')), launch, cfg_launch=cfg_launch, offsets=offsets))
    res.append(check_dates_pvp(read_text(os.path.join(cfg, 'battleground_config.lua')), launch, cfg_launch=cfg_launch, offsets=offsets))
    res.append(check_dates_founder(read_text(os.path.join(cfg, 'founder_config.lua')), launch, cfg_launch=cfg_launch, offsets=offsets))
    res.append(check_dates_creator(read_text(os.path.join(cfg, 'creator_codes_config.lua')), launch, cfg_launch=cfg_launch, offsets=offsets))
    key_file_ok = False
    if config_text is not None:
        kf = lua_value(strip_comments(config_text), 'clientGuardKeyFile')
        if isinstance(kf, str) and kf:
            p = kf if os.path.isabs(kf) else os.path.join(opts.server, kf)
            key_file_ok = os.path.isfile(p) and os.path.getsize(p) > 0
    res.append(check_client_guard(config_text, env_text, key_file_ok))
    res.append(check_world_pvp(config_text, read_text(os.path.join(cfg, 'pvp_optin_config.lua'))))
    res.append(check_patch_notes(opts.server, launch))
    res.append(check_database(facts['db']))
    res.append(check_house_store(opts.server))
    res.append(check_backup(opts.backup_dir, now))
    res.append(check_offsite(opts.backup_dir, env_text, now))
    res.append(check_checkout(git_facts(opts.repo, runner or git_runner) if opts.repo else None, opts.repo))
    res.append(check_mc_salt(env_text, opts.env_file or 'the env file (--env-file)'))
    return res


def counts(results):
    return {s: sum(1 for r in results if r[0] == s) for s in ('FAIL', 'WARN', 'OK')}


def exit_code(results):
    return 1 if any(r[0] == 'FAIL' for r in results) else 0


def summary_line(results):
    c = counts(results)
    return 'launch check: %d FAIL, %d WARN, %d OK' % (c['FAIL'], c['WARN'], c['OK'])


def report_text(results):
    lines = ['%-4s %-14s %s' % (s, n, t) for s, n, t in results]
    lines.append(summary_line(results))
    return '\n'.join(lines)


def report_json(results, launch):
    """launch: the launch text ("YYYY-MM-DD HH:MM"), or None while no launch date is set (O463)."""
    c = counts(results)
    return json.dumps({'ok': c['FAIL'] == 0, 'launch': launch, 'launchOpen': launch is None, 'fail': c['FAIL'], 'warn': c['WARN'], 'okCount': c['OK'],
                       'checks': [{'status': s, 'name': n, 'text': t} for s, n, t in results]}, ensure_ascii=False)


def parse_args(argv):
    p = argparse.ArgumentParser(description='Launch check (O440): the installed server against the launch list. Read only.')
    p.add_argument('--server', required=True, help='the installed server folder (config.lua, data/)')
    p.add_argument('--env-file', default='', help='the game env file (/etc/chaos/chaos.env)')
    p.add_argument('--backup-dir', default='/var/backups/chaos')
    p.add_argument('--repo', default='', help='the checkout the server was installed from')
    p.add_argument('--cron-file', default=CRON_FILE)
    p.add_argument('--launch', default='', help='the launch, server local time "YYYY-MM-DD HH:MM". Default: the one value of '
                   'launch_config.lua in the server folder ("open" = no date)')
    p.add_argument('--max-players', type=int, default=None, help='the maxPlayers the owner decided: FAIL when config.lua differs')
    p.add_argument('--beta', action='store_true', help='allow free starter coins during beta only')
    p.add_argument('--json', action='store_true')
    a = p.parse_args(argv)
    if a.launch:
        try:
            parse_launch(a.launch)
        except ValueError:
            p.error('--launch must be "YYYY-MM-DD HH:MM"')
    return a


def main(argv, stdin_text=None, now=None, zone_info=None, runner=None):
    opts = parse_args(argv)
    if stdin_text is None:
        stdin_text = '' if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    now = time.time() if now is None else now
    results = run_all(opts, parse_facts(stdin_text), now, zone_info, runner)
    launch, _ = effective_launch(read_text(os.path.join(opts.server, 'data', 'scripts', 'chaos', LAUNCH_FILE)),
                                 parse_launch(opts.launch) if opts.launch else None)
    print(report_json(results, fmt(launch) if launch else None) if opts.json else report_text(results))
    return exit_code(results)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
