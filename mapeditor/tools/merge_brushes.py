#!/usr/bin/env python3
"""Merge our brushes and palettes into the editor's data folder (O514).

    python3 -I mapeditor/tools/merge_brushes.py DATA_DIR [--fragments DIR]

DATA_DIR is the editor's data/1098 folder (brushes.json, tilesets.json). --fragments is the folder with
cinders_brushes.json and cinders_tilesets.json (default: mapeditor/data/1098/cinders, written by
server/tools/gen_editor_brushes.py).

The editor reads one brushes.json and one tilesets.json per client version and has no include for a second file, so
our entries go into them (no change of the editor's program):
  - "borders" and "grounds" of the fragment are set by key / name; an entry of an earlier run is replaced, stock
    entries are never touched or removed
  - each palette of the fragment's tilesets is set by category and name
It stops (exit 1, nothing written) when one of our grounds lists an item id that a stock ground already owns, when
a key of ours is a stock key we did not write (no "cinders" prefix), or when a file is missing or not JSON.
The scenario panel's concept table (cinders_scenarios.json of the fragments folder, O824, written by
server/tools/gen_editor_scenarios.py) is copied as it is to DATA_DIR/cinders/cinders_scenarios.json, where the patched
editor reads it; it must be a JSON object with a "concepts" list. A fragments folder without it copies nothing.
The theme palettes (cinders_themes.json of the fragments folder, O836, also written by gen_editor_scenarios.py) go
into tilesets.json by category and name; every palette named "Cinders theme: ..." is dropped first, so a theme
removed from the table leaves nothing behind. A fragments folder without the file merges no theme.
The rule files of the editor's rule tools (O839) are copied as they are to DATA_DIR/cinders/ too: the auto rules
(cinders_autorules.json, schema "cinders-autorules/1") and the colour sketch palette (cinders_sketch.json, schema
"cinders-sketch/1") of the fragments folder, and the area planner's decoration kits for Furnish room (--kits, default
server/tools/areaplan/decor_kits.json, a "kits" object), and the waterfall sets of the Waterfall tool (O943,
cinders_waterfalls.json of the fragments folder, schema "cinders-waterfalls/1", written by
server/tools/gen_editor_brushes.py). Each is checked first (exit 1, nothing written, on a bad
file); a file that is not there is skipped with a line, so an editor folder away from the repository still merges.
Idempotent: a second run changes nothing. The build workflow runs it on the release folder (so the self-updater's zip
carries it) and the Windows package runs it again on whatever editor it unpacks. Test: merge_brushes_test.py."""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FRAGMENTS = os.path.join(os.path.dirname(HERE), 'data', '1098', 'cinders')
KITS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'server', 'tools', 'areaplan', 'decor_kits.json')


def check_autorules(data):
    return data.get('schema') == 'cinders-autorules/1' and isinstance(data.get('groups'), (list, dict))


def check_sketch(data):
    return data.get('schema') == 'cinders-sketch/1' and isinstance(data.get('colours'), list) and bool(data['colours'])


def check_kits(data):
    return isinstance(data.get('kits'), dict) and bool(data['kits'])


def check_waterfalls(data):
    return data.get('schema') == 'cinders-waterfalls/1' and isinstance(data.get('sets'), list) and bool(data['sets'])


# (source, name in DATA_DIR/cinders, check, what it is)
def rule_files(fragments, kits):
    return [(os.path.join(fragments, 'cinders_autorules.json'), 'cinders_autorules.json', check_autorules, 'auto rules'),
            (os.path.join(fragments, 'cinders_sketch.json'), 'cinders_sketch.json', check_sketch, 'sketch palette'),
            (kits, 'decor_kits.json', check_kits, 'decoration kits'),
            (os.path.join(fragments, 'cinders_waterfalls.json'), 'cinders_waterfalls.json', check_waterfalls, 'waterfall sets')]


def read_rule_files(fragments, kits):
    """[(name, text)] of the rule tools' files that are there, each checked; SystemExit on a bad file"""
    found = []
    for src, name, check, what in rule_files(fragments, kits):
        if not os.path.exists(src):
            print('cinders/%s skipped: %s not found' % (name, src))
            continue
        if not check(load(src)):
            raise SystemExit('%s: not a valid %s file' % (src, what))
        with open(src, encoding='utf-8') as f:
            found.append((name, f.read()))
    return found


def write_rule_files(data_dir, found):
    for name, text in found:
        os.makedirs(os.path.join(data_dir, 'cinders'), exist_ok=True)
        changed = write_if_changed(os.path.join(data_dir, 'cinders', name), text)
        print('cinders/%s %s' % (name, 'changed' if changed else 'unchanged'))
PREFIXES = ('cinders ', 'cinders_')


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit('%s: %s' % (path, e))
    if not isinstance(data, dict):
        raise SystemExit('%s: not a JSON object' % path)
    return data


def merge_brushes(stock, ours):
    """the merged brushes object; raises SystemExit on a clash with a stock entry"""
    out = dict(stock)
    borders = dict(stock.get('borders', {}))
    grounds = dict(stock.get('grounds', {}))
    owned = {}
    for name, g in grounds.items():
        if name.startswith(PREFIXES[0]):
            continue
        for item in g.get('items', []):
            owned.setdefault(int(item[0]), name)
        if g.get('lookid'):
            owned.setdefault(int(g['lookid']), name)
    for key, arr in ours.get('borders', {}).items():
        if key in borders and not key.startswith(PREFIXES[1]):
            raise SystemExit('border set %r is a stock key' % key)
        borders[key] = arr
    for name, g in ours.get('grounds', {}).items():
        if name in grounds and not name.startswith(PREFIXES[0]):
            raise SystemExit('ground %r is a stock ground' % name)
        ids = [int(i[0]) for i in g.get('items', [])] + [int(g.get('lookid', 0))]
        for i in ids:
            if i in owned:
                raise SystemExit('ground %r: item %d already belongs to the stock ground %r' % (name, i, owned[i]))
        for b in g.get('borders', []):
            if b['border'] not in borders:
                raise SystemExit('ground %r: border set %r is not defined' % (name, b['border']))
        grounds[name] = g
    out['borders'] = borders
    out['grounds'] = grounds
    return out


def merge_tilesets(stock, ours):
    out = {cat: dict(v) if isinstance(v, dict) else v for cat, v in stock.items()}
    for cat, palettes in ours.items():
        if not isinstance(out.get(cat), dict):
            out[cat] = {}
        for name, ids in palettes.items():
            out[cat][name] = ids
    return out


THEME_PREFIX = 'Cinders theme: '


def merge_themes(tilesets, themes):
    """tilesets with the theme palettes of cinders_themes.json (O836): every palette of ours named "Cinders theme: ..."
    is dropped first (a theme gone from the table leaves no stale palette), then the table's are set"""
    out = {cat: dict(v) if isinstance(v, dict) else v for cat, v in tilesets.items()}
    for cat, palettes in themes.items():
        if not isinstance(palettes, dict):
            raise SystemExit('cinders_themes.json: category %r is not an object' % cat)
        for name, ids in palettes.items():
            if not name.startswith(THEME_PREFIX):
                raise SystemExit('cinders_themes.json: palette %r is not named %r...' % (name, THEME_PREFIX))
            if not isinstance(ids, list) or not all(isinstance(i, int) and i > 0 for i in ids):
                raise SystemExit('cinders_themes.json: palette %r is not a list of server ids' % name)
    for cat, v in out.items():
        if isinstance(v, dict):
            out[cat] = {n: ids for n, ids in v.items() if not n.startswith(THEME_PREFIX)}
    for cat, palettes in themes.items():
        if not isinstance(out.get(cat), dict):
            out[cat] = {}
        out[cat].update(palettes)
    return out


def dump(obj):
    return json.dumps(obj, separators=(',', ':'), ensure_ascii=True)


def write_if_changed(path, text):
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    os.replace(tmp, path)
    return True


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('data_dir')
    ap.add_argument('--fragments', default=FRAGMENTS)
    ap.add_argument('--kits', default=KITS, help='decor_kits.json of the area planner (Furnish room, O839)')
    a = ap.parse_args(argv)
    sb, st = os.path.join(a.data_dir, 'brushes.json'), os.path.join(a.data_dir, 'tilesets.json')
    brushes = merge_brushes(load(sb), load(os.path.join(a.fragments, 'cinders_brushes.json')))
    tilesets = merge_tilesets(load(st), load(os.path.join(a.fragments, 'cinders_tilesets.json')))
    themes_path = os.path.join(a.fragments, 'cinders_themes.json')
    themes = load(themes_path) if os.path.exists(themes_path) else {}
    tilesets = merge_themes(tilesets, themes)
    rules = read_rule_files(a.fragments, a.kits)
    ch = [write_if_changed(sb, dump(brushes)), write_if_changed(st, dump(tilesets))]
    scen = os.path.join(a.fragments, 'cinders_scenarios.json')
    if os.path.exists(scen):
        data = load(scen)
        if not isinstance(data.get('concepts'), list) or not data['concepts']:
            raise SystemExit('%s: no "concepts" list' % scen)
        os.makedirs(os.path.join(a.data_dir, 'cinders'), exist_ok=True)
        with open(scen, encoding='utf-8') as f:
            text = f.read()
        changed = write_if_changed(os.path.join(a.data_dir, 'cinders', 'cinders_scenarios.json'), text)
        print('cinders/cinders_scenarios.json %s (%d concepts)' % ('changed' if changed else 'unchanged',
                                                                 len(data['concepts'])))
    write_rule_files(a.data_dir, rules)
    print('brushes.json %s, tilesets.json %s (%d of our grounds, %d theme palettes)' % (
        'changed' if ch[0] else 'unchanged', 'changed' if ch[1] else 'unchanged',
        sum(1 for n in brushes['grounds'] if n.startswith(PREFIXES[0])),
        sum(len(v) for v in themes.values())))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
