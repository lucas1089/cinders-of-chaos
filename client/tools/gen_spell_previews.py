#!/usr/bin/env python3
"""Spell preview data of the Spellbook (O890; client game_spellbook spellpreview.lua, spellpreview_core.lua; client/MANIFEST.md
"Spell previews (O890)").

The Spellbook plays a short loop of each spell on a tiny stage: a few floor tiles, the caster, a target, and the spell's own
effects and projectiles from the client's sprite pair, at the tiles and times the real spell script sends them. Nothing is
recorded and no video or picture is committed: this script runs every chaos spell script of server/data/spells/chaos with
the recording mock engine of tools/ci/check_spell_fx.py (tools/ci/spell_fx_probe.lua, lua5.3), with the target DIST tiles
east of the caster, and writes what it sent as plain numbers:

  client/overlay/modules/game_spellbook/spellpreview_data.lua
    ChaosSpellPreviewData = { d = DIST, spells = { [spell id] = { {'e', effect, x, y, ms}, {'m', missile, fx, fy, tx, ty, ms},
                                                                   {'a', effect, ms}, ... }, ... } }
  'e' an effect on tile (x, y) from the caster, 'm' a projectile from (fx, fy) to (tx, ty), 'a' the area effect of a combat
  object: the engine sends it on every tile of the spell's area (the Spellbook has the real matrix from the server), the
  probe records only that it was sent. ms: the delay after the cast (addEvent).

A spell that cancels with the target DIST tiles away (range) is run again with the target next to the caster, as
check_spell_fx.py does; the shorter run is kept only when it sent more. A cancel puff (effect 3 after the cancel) is not a
cast effect. At most MAX_STEPS steps a spell, tiles within REACH of the caster. The probe runs without a config.lua, so the
effect swaps behind a client pair gate keep their stock effects: the preview shows the base look of the spell, every id of
which is in every later pair.

Usage: python3 -I client/tools/gen_spell_previews.py [--check]   (needs lua5.3)
  --check: the committed data file is what the probe gives now (exit 1 when not); nothing is written.
"""
import concurrent.futures
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'ci'))
import check_spell_fx as fx  # noqa: E402

OUT = os.path.join(ROOT, 'client', 'overlay', 'modules', 'game_spellbook', 'spellpreview_data.lua')
DIST = 3          # the target this many tiles east of the caster (spellpreview_core.lua P.DIST)
NEAR = 1          # the second run of a spell that cancelled
MAX_STEPS = 40
REACH = 7


def parse(lines, dist):
    """probe lines -> steps (see the docstring); the second value: the run cancelled"""
    steps, seen = [], set()
    cancel = False
    for line in lines:
        p = line.split('\t')
        kind = p[0]
        if kind == 'CANCEL':
            cancel = True
            continue
        try:
            if kind == 'ME' and len(p) >= 7:
                eid = int(p[1])
                if eid <= 0 or (cancel and eid == 3):
                    continue
                ms, via = int(float(p[6])), p[7] if len(p) > 7 else ''
                if via.startswith('combat_area_'):
                    step = ('a', eid, ms)
                else:
                    x, y = int(p[4]), int(p[5])
                    if abs(x) > REACH or abs(y) > REACH:
                        continue
                    step = ('e', eid, x, y, ms)
            elif kind == 'ANI' and len(p) >= 9:
                mid = int(p[1])
                if mid <= 0:
                    continue
                ms, via = int(float(p[8])), p[9] if len(p) > 9 else ''
                if via == 'combat_distance':
                    fx0, fy0, tx0, ty0 = 0, 0, dist, 0
                else:
                    fx0, fy0, tx0, ty0 = int(p[2]), int(p[3]), int(p[4]), int(p[5])
                if max(abs(fx0), abs(fy0), abs(tx0), abs(ty0)) > REACH:
                    continue
                step = ('m', mid, fx0, fy0, tx0, ty0, ms)
            else:
                continue
        except ValueError:
            continue
        if step not in seen:
            seen.add(step)
            steps.append(step)
    return steps[:MAX_STEPS], cancel


def probe(root, spell):
    vocs = [v for v in spell['vocs'] if v in fx.VOC]
    if not vocs:
        return None
    voc = vocs[0]
    steps, cancel = parse(fx.run_probe(root, spell, voc, DIST), DIST)
    if cancel or not steps:
        near, _ = parse(fx.run_probe(root, spell, voc, NEAR), NEAR)
        if len(near) > len(steps):
            return {'d': NEAR, 's': near}
    return {'d': DIST, 's': steps} if steps else None


def collect():
    spells = fx.chaos_spells()
    root = fx.make_root()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            res = list(ex.map(lambda s: probe(root, s), spells))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return {s['id']: (s['name'], r) for s, r in zip(spells, res) if r}


def render(data):
    out = ['-- GENERATED by client/tools/gen_spell_previews.py from the chaos spell scripts (tools/ci/spell_fx_probe.lua). Do not edit.',
           '-- spells[id] = {d = the target tiles east of the caster, s = steps}: {"e", effect, x, y, ms} an effect on a tile from the',
           '-- caster, {"m", missile, fx, fy, tx, ty, ms} a projectile, {"a", effect, ms} the area effect on every tile of the spell area.',
           'ChaosSpellPreviewData = {',
           '  dist = %d,' % DIST,
           '  spells = {']
    for sid in sorted(data):
        name, r = data[sid]
        parts = []
        for st in r['s']:
            parts.append('{ "%s", %s }' % (st[0], ', '.join(str(v) for v in st[1:])))
        out.append('    [%d] = { d = %d, s = { %s } }, -- %s' % (sid, r['d'], ', '.join(parts), name))
    out += ['  },', '}', 'return ChaosSpellPreviewData', '']
    return '\n'.join(out)


def main(argv):
    if shutil.which('lua5.3') is None:
        print('gen_spell_previews: lua5.3 not found')
        return 1
    data = collect()
    text = render(data)
    if '--check' in argv:
        have = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
        if have != text:
            print('gen_spell_previews --check: %s is stale (run client/tools/gen_spell_previews.py)' % os.path.relpath(OUT, ROOT))
            import difflib
            for line in list(difflib.unified_diff(have.splitlines(), text.splitlines(), 'committed', 'probed', n=0, lineterm=''))[:20]:
                print('  ' + line[:300])
            return 1
        print('gen_spell_previews --check: %d spells up to date' % len(data))
        return 0
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(text)
    print('gen_spell_previews: %d spells -> %s' % (len(data), os.path.relpath(OUT, ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
