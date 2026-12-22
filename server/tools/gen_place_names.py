#!/usr/bin/env python3
"""English names of the campaign's places (O1064; server/README.md "Campaign place names in English (O1064)").

Owner 2026-12-22, option A: a player who reads English sees the cities, zones and acts of the campaign in English. The
pt-BR name of campaign_world.json stays the key everywhere (map, ids, saved progress, signs, house names); only the text
sent to an English player changes, a pt-BR player reads what the world says.

The table is server/data/lib/campaign_place_names_en.csv (name, en, why), written by hand. From it this script writes
  server/data/lib/chaos_place_names.lua      (ChaosI18n.placeName / placeText, Chaos.placeNames)

Which places: every city, zone and act label of server/tools/areaplan/world/examples/campaign_world.json. Every one needs a
row; every row names one. The towns of the installed map carry the name without accents (world_gen.py ascii_name), so the
Lua table holds that form too.

  python3 -I server/tools/gen_place_names.py --check    # rows complete, no stray row, texts clean, the Lua table current
  python3 -I server/tools/gen_place_names.py --write    # writes the Lua table from the csv
  python3 -I server/tools/gen_place_names.py --missing  # the places without a row (to write by hand)
"""
import csv
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
WORLD = os.path.join(HERE, 'areaplan', 'world', 'examples', 'campaign_world.json')
CSV_PATH = os.path.join(ROOT, 'server', 'data', 'lib', 'campaign_place_names_en.csv')
LUA_PATH = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_place_names.lua')

# plain text: no em or en dash, no markup, no quote, no % (a name is an argument of string.format patterns)
BAD_TEXT = re.compile(r'[\u2013\u2014"\\<>{}%\n]')
SAME = 'same in both languages'  # how `why` starts on a row whose two names are equal


def ascii_name(name):
    """the town name of the installed map (world_gen.py)"""
    s = unicodedata.normalize('NFKD', name)
    return ''.join(c for c in s if not unicodedata.combining(c))


def collect(world):
    """{name: what it is} of every city, zone and act label of the campaign"""
    out = {}
    for cont in world['campaign']['continents']:
        for act in cont['acts']:
            out.setdefault(act['name'], 'act ' + act['id'])
            if act.get('city'):
                out.setdefault(act['city']['name'], 'city ' + act['city']['id'])
            for zone in act['zones']:
                out.setdefault(zone['name'], 'zone ' + zone['id'])
    return out


def read_world(path=WORLD):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def read_rows(path=CSV_PATH):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


def holds(text, name):
    """does text hold name as whole words (the rule of ChaosI18n.placeText)?"""
    return re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', text) is not None


def problems(rows, places):
    out = []
    seen, shown = set(), {}
    for i, r in enumerate(rows, 2):
        name, en, why = (r.get('name') or ''), (r.get('en') or ''), (r.get('why') or '')
        if not name.strip() or not en.strip() or not why.strip():
            out.append('line %d: name, en and why are all needed' % i)
            continue
        if name in seen:
            out.append('line %d: %s has two rows' % (i, name))
        seen.add(name)
        if name not in places:
            out.append('line %d: %s is no city, zone or act of campaign_world.json' % (i, name))
        if en in shown and shown[en] != name:
            out.append('line %d: %s has the English name of %s (%s): two places would read the same' % (i, name, shown[en], en))
        shown.setdefault(en, name)
        if en == name and not why.startswith(SAME):
            out.append('line %d: %s has no English name (a name kept on purpose says "%s" in why)' % (i, name, SAME))
        if BAD_TEXT.search(name) or BAD_TEXT.search(en):
            out.append('line %d: %s: a dash, quote, percent sign or markup in the text' % (i, name))
        if name != name.strip() or en != en.strip() or '  ' in name + en:
            out.append('line %d: %s: stray spaces' % (i, name))
    for name, what in places.items():
        if name not in seen:
            out.append('%s (%s) has no English name: add a row to server/data/lib/campaign_place_names_en.csv' % (name, what))
    # a text goes through the table more than once: an English name must not hold another place's name
    for r in rows:
        for other in rows:
            if other['name'] != other['en'] and holds(r['en'], other['name']):
                out.append('%s: its English name holds the place %s and would change again' % (r['name'], other['name']))
    keys = {}
    for r in rows:
        for key in {r['name'], ascii_name(r['name'])}:
            if keys.setdefault(key, r['en']) != r['en']:
                out.append('%s: two places share this form of the name' % key)
    if [r['name'].lower() for r in rows] != sorted(r['name'].lower() for r in rows):
        out.append('the rows are not sorted by name (lower case)')
    return out


def lua_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def render(rows):
    lines = [
        '-- Generated by server/tools/gen_place_names.py from server/data/lib/campaign_place_names_en.csv: do not edit (O1064).',
        '-- The English names of the cities, zones and acts of the campaign, keyed by the pt-BR name of the world data and by',
        '-- its form without accents (the town names of the map). UTF-8. ChaosI18n.placeName / placeText read it.',
        'return {',
    ]
    for r in rows:
        name = r['name']
        for key in [name] + ([ascii_name(name)] if ascii_name(name) != name else []):
            lines.append('\t[%s] = %s,' % (lua_str(key), lua_str(r['en'])))
    lines.append('}')
    return '\n'.join(lines) + '\n'


def main(argv, world=WORLD, table=CSV_PATH, lua=LUA_PATH):
    rows = read_rows(table)
    places = collect(read_world(world))
    if '--missing' in argv:
        have = {r['name'] for r in rows}
        for name, what in places.items():
            if name not in have:
                print('%s,%s' % (name, what))
        return 0
    if '--write' in argv:
        with open(lua, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(render(rows))
        print('place names: %d rows written' % len(rows))
    errs = problems(rows, places)
    text = ''
    if os.path.exists(lua):
        with open(lua, encoding='utf-8') as fh:
            text = fh.read()
    if text != render(rows):
        errs.append('chaos_place_names.lua is stale: run python3 -I server/tools/gen_place_names.py --write')
    for e in errs:
        print('FAIL ' + e)
    if errs:
        return 1
    print('place names: %d cities, zones and acts, every one with an English name' % len(places))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
