#!/usr/bin/env python3
"""Boss names in pt-BR (O1045; server/README.md "Boss names in pt-BR (O1045)", client/MANIFEST.md client_chaos_locale).

Owner 2026-12-16 "Pode criar pra todos os bosses": every boss of ours has a pt-BR display name. The English name stays
the monster's name everywhere the game keys by it (bestiary kills, boss points, loot tables, the engine); only what a
pt-BR player reads changes: the name over its head (client base patch 0258), the boss windows of the client and the
server texts that name it (ChaosI18n).

The table is server/data/monster/boss_names_pt.csv (name, pt, why), written by hand. From it this script writes
  server/data/lib/chaos_boss_names.lua                                   (the server: ChaosI18n, the look text)
  client/overlay/modules/client_chaos_locale/boss_names_data.lua         (the client: ChaosLocale.bossName, patch 0258)

Which bosses: the guard collects them from the monster files and the boss configs (SOURCES below):
  * every monster file of server/data/monster with <flag isboss="1"/>;
  * the boss lists of the configs (the Boss Spawns tracker, boss points, invasion bosses and their titles, Infinity
    Tower bosses, world event bosses, dungeon bosses, the bounty pool's boss list, Trial guardians, Vael Ashmourn, the
    rift guardians' theme names).
A name from a config counts only when it is ours: a monster file of ours, a base monster we renamed
(data/monster/base_monster_names.csv), or a display name a config gives (a title, a Trial guardian, a rift theme name).
A stock base boss under its own name is left alone. Every collected boss needs a row; every row names a collected boss.

  python3 -I server/tools/gen_boss_names.py --check    # rows complete, no stray row, texts clean, both Lua files current
  python3 -I server/tools/gen_boss_names.py --write    # writes both Lua files from the csv
  python3 -I server/tools/gen_boss_names.py --missing  # the collected bosses without a row (to write by hand)
"""
import csv
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
SERVER = os.path.join(ROOT, 'server')
DATA = os.path.join(SERVER, 'data')
SCRIPTS = os.path.join(DATA, 'scripts', 'chaos')
CSV_PATH = os.path.join(DATA, 'monster', 'boss_names_pt.csv')
BASE_NAMES = os.path.join(DATA, 'monster', 'base_monster_names.csv')
SERVER_LUA = os.path.join(DATA, 'lib', 'chaos_boss_names.lua')
CLIENT_LUA = os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_locale', 'boss_names_data.lua')

# (file under data/scripts/chaos, regex with one group: the name, block regex or None, always ours)
# `block`: the names are read only inside the text the block regex matches (group 1)
SOURCES = [
    ('bossspawns_config.lua', r'monster = "([^"]+)"', None, False),
    ('bosspoints_config.lua', r'\{id = \d+, name = "([^"]+)"', None, False),
    ('invasion_config.lua', r'\{name = "([^"]+)", level = \d+', r'bosses = \{(.*?)\}\}', False),
    ('invasion_config.lua', r'rename = "([^"]+)"', r'bosses = \{(.*?)\}\}', True),
    ('infinitytower_balance_config.lua', r'name = "([^"]+)"', r'\n\tbosses = \{(.*?)\n\t\}', False),
    ('chaos_constants.lua', r'"([^"]+)"', r'\n\tbosses = \{("[^}]*)\}', False),
    ('chaos_constants.lua', r'bossName = "([^"]+)"', None, False),
    ('bounty_pool.lua', r'name = "([^"]+)"', r'\n\tbosses = \{(.*?)\n\t\}', False),
    ('trials_config.lua', r'boss = \{name = "([^"]+)"', None, True),
    ('mainquest_config.lua', r'tier = "mq", minLevel = \d+, name = "([^"]+)"', None, True),
    ('rift_config.lua', r'guardian = "([^"]+)"', None, True),
    ('harvest_event_config.lua', r'C\.boss = \{name = "([^"]+)"', None, True),
    ('campaign_bosses_config.lua', r'\{name = "([^"]+)", file = ', None, True),
]

# names a boss list holds that are no boss: kept English (the reason)
NOT_BOSSES = {
    'treasure goblin': 'a rare spawn of the Boss Spawns window, not a boss; its texts name it as a creature',
}

# a pt-BR name is plain text: no em or en dash, no markup, no quote that would break the Lua tables
BAD_TEXT = re.compile(r'[\u2013\u2014"\\<>{}\n]')


def monster_files():
    """{lower name: (name, is boss)} of every monster file of ours"""
    out = {}
    for f in sorted(glob.glob(os.path.join(DATA, 'monster', '**', '*.xml'), recursive=True)):
        text = open(f, encoding='utf-8', errors='replace').read()
        m = re.search(r'<monster name="([^"]+)"', text)
        if m:
            boss = re.search(r'<flag isboss="1"\s*/>', text) is not None
            prev = out.get(m.group(1).lower())
            out[m.group(1).lower()] = (m.group(1), boss or (prev[1] if prev else False))
    for f in sorted(glob.glob(os.path.join(DATA, 'monster', '**', '*.lua'), recursive=True)):
        text = open(f, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'Game\.createMonsterType\("([^"]+)"\)', text):
            out.setdefault(m.group(1).lower(), (m.group(1), 'isBoss = true' in text))
    return out


def base_names():
    """{lower name: name} of the base monsters we renamed"""
    out = {}
    with open(BASE_NAMES, encoding='utf-8') as fh:
        for row in csv.DictReader(fh):
            if row['kind'] == 'monster':
                out[row['name'].lower()] = row['name']
    return out


def collect(scripts=SCRIPTS):
    """{lower name: (name, where)} of every boss of ours"""
    files = monster_files()
    base = base_names()
    found = {}
    for low, (name, boss) in files.items():
        if boss:
            found[low] = (name, 'monster file')
    for fname, pat, block, always in SOURCES:
        path = os.path.join(scripts, fname)
        if not os.path.exists(path):
            continue
        text = open(path, encoding='utf-8').read()
        parts = [m.group(1) for m in re.finditer(block, text, re.S)] if block else [text]
        for part in parts:
            for m in re.finditer(pat, part):
                raw = m.group(1)
                low = raw.lower()
                if low in found or low in NOT_BOSSES:
                    continue
                if low in files:
                    found[low] = (files[low][0], fname)
                elif low in base:
                    found[low] = (base[low], fname)
                elif 'the ' + low in base:
                    # a config that drops the base name's article ("The Rootmaw" for "the Rootmaw")
                    found[low] = (raw, fname)
                elif always:
                    found[low] = (raw, fname)
    return found


def read_rows(path=CSV_PATH):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


def problems(rows, bosses):
    out = []
    seen = set()
    shown = {}
    for i, r in enumerate(rows, 2):
        name, pt, why = (r.get('name') or '').strip(), (r.get('pt') or '').strip(), (r.get('why') or '').strip()
        if not name or not pt or not why:
            out.append('line %d: name, pt and why are all needed' % i)
            continue
        low = name.lower()
        if low in seen:
            out.append('line %d: %s has two rows' % (i, name))
        seen.add(low)
        if pt.lower() in shown and shown[pt.lower()] != low:
            out.append('line %d: %s has the pt-BR name of %s (%s): two bosses would read the same' % (i, name, shown[pt.lower()], pt))
        shown.setdefault(pt.lower(), low)
        if low not in bosses:
            out.append('line %d: %s is not a boss of ours (no monster file with the boss flag, no boss config row)' % (i, name))
        if BAD_TEXT.search(pt) or BAD_TEXT.search(name):
            out.append('line %d: %s: a dash, quote or markup in the text' % (i, name))
        if pt != pt.strip() or '  ' in pt:
            out.append('line %d: %s: stray spaces in the pt-BR name' % (i, name))
    for low, (name, where) in sorted(bosses.items()):
        if low not in seen:
            out.append('%s (%s) has no row in %s' % (name, where, os.path.relpath(CSV_PATH, ROOT)))
    if [r['name'].lower() for r in rows] != sorted(r['name'].lower() for r in rows):
        out.append('the rows are not sorted by name (lower case)')
    return out


def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def entries(rows):
    return [(r['name'].strip().lower(), r['pt'].strip()) for r in rows]


def render_server(rows):
    lines = [
        '-- Generated by server/tools/gen_boss_names.py from server/data/monster/boss_names_pt.csv: do not edit (O1045).',
        '-- The pt-BR display names of our bosses, keyed by the lower-case English name. UTF-8 (the client turns it into',
        '-- cp1252). ChaosI18n (i18n_core.lua) swaps a boss name argument of a pt-BR text, look_i18n_core.lua the look text.',
        'return {',
    ]
    for low, pt in entries(rows):
        lines.append('\t[%s] = %s,' % (lua_str(low), lua_str(pt)))
    lines.append('}')
    return '\n'.join(lines) + '\n'


def render_client(rows):
    lines = [
        '-- Generated by server/tools/gen_boss_names.py from server/data/monster/boss_names_pt.csv: do not edit (O1045).',
        '-- The pt-BR display names of our bosses, keyed by the lower-case English name (UTF-8; locale_core.lua',
        '-- L.prepareBossNames makes it cp1252). ChaosLocale.bossName reads it, and the names over the heads (base patch 0258).',
        'ChaosBossNames = {',
    ]
    for low, pt in entries(rows):
        lines.append('  [%s] = %s,' % (lua_str(low), lua_str(pt)))
    lines.append('}')
    return '\n'.join(lines) + '\n'


def main(argv):
    rows = read_rows()
    bosses = collect()
    if '--missing' in argv:
        have = {r['name'].lower() for r in rows}
        for low, (name, where) in sorted(bosses.items()):
            if low not in have:
                print('%s,%s' % (name, where))
        return 0
    if '--write' in argv:
        for path, text in ((SERVER_LUA, render_server(rows)), (CLIENT_LUA, render_client(rows))):
            with open(path, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(text)
        print('boss names: %d rows written' % len(rows))
    errs = problems(rows, bosses)
    for path, text in ((SERVER_LUA, render_server(rows)), (CLIENT_LUA, render_client(rows))):
        if not os.path.exists(path) or open(path, encoding='utf-8').read() != text:
            errs.append('%s is stale: run python3 -I server/tools/gen_boss_names.py --write' % os.path.relpath(path, ROOT))
    for e in errs:
        print('FAIL ' + e)
    if errs:
        return 1
    print('boss names: %d bosses, every one with a pt-BR name' % len(rows))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
