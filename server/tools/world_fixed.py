#!/usr/bin/env python3
"""The fixed areas every campaign world carries (O1290; server/README.md "Fixed areas of a generated world (O1290)").

Some systems send a player to a small planned area at a position of its own, read from their config: the plaza of the Ember Memorial, the two
areas the Ashen Chronicle opens, the Idle Hall. On the base map the install step `contentareas` puts these plans on the map. That step is for the
base map only, so a generated world had the portals and nothing behind them. world_gen.py calls `join` after the campaign world is written: each
plan of FIXED is compiled by the area planner and laid at its own origin, with its view frame and its monsters. The way out of each is the plan's
exit portal (areagen.lua, action id 47951). The configs keep their positions; install_world.py lets these boxes, and nothing else, lie in the
instance grids. Test: world_fixed_test.py.
"""
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_content_areas as CA  # noqa: E402
from install_world import FIXED, fixed_box, fixed_plan, in_boxes  # noqa: E402


class FixedError(ValueError):
    pass


def compiled(name, folder):
    """(plan, {position: tile}, [spawn blocks], manifest) of a plan; its frame only where the area has no tile"""
    path, plan = fixed_plan(name)
    out = os.path.join(folder, plan['id'])
    CA.compile_plan(path, out)
    tiles, man, frame = CA.read_area(out, plan['id'])
    for p, t in frame.items():
        tiles.setdefault(p, t)
    with open(os.path.join(out, plan['id'] + '-spawn.xml'), encoding='utf-8') as f:
        spawns = f.read().splitlines()[2:-1]
    return plan, tiles, spawns, man


def join(world, paths, log=print):
    """the fixed areas put into the files world_gen.py wrote -> how many"""
    import world_gen as WG
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=2) as pool:
        try:
            areas = list(pool.map(lambda n: compiled(n, tmp), FIXED))
        except CA.InstallError as e:
            raise FixedError(str(e))
    tiles, spawns, rows = {}, [], []
    for plan, own, blocks, man in areas:
        out = [p for p in own if not in_boxes(p[0], p[1], [fixed_box(plan)])]
        if out:
            raise FixedError('%s: %d tiles outside its box (first %s)' % (plan['id'], len(out), min(out)))
        twice = own.keys() & (tiles.keys() | world['tiles'].keys())
        if twice:
            raise FixedError('%s lies on another area at %s' % (plan['id'], min(twice)))
        tiles.update(own)
        spawns += blocks
        rows.append(dict(id=plan['id'], arrival=man['arrival'], exit=man['exit']['at'], tiles=len(own), monsters=man['spawns']))
        log('fixed area %s: %d tiles, %d monsters, arrival %s' % (plan['id'], len(own), man['spawns'], ','.join(map(str, man['arrival']))))
    # the areas go in before the town list, the first node after the tiles
    mine = WG.world_otbm(tiles, {}, {}, [], '', '', '')
    none = WG.world_otbm({}, {}, {}, [], '', '', '')
    cut = none.index(bytes([0xFE, WG.T_TOWNS]))
    if not mine.startswith(none[:cut]) or not mine.endswith(none[cut:]):
        raise FixedError('the areas do not stand alone in their map file')
    nodes = mine[cut:len(mine) - len(none) + cut]
    towns = WG.world_otbm({}, {}, {}, world['towns'], '', '', '')
    tail = towns[towns.index(bytes([0xFE, WG.T_TOWNS])):]
    with open(paths['otbm'], 'r+b') as f:
        f.seek(-len(tail), os.SEEK_END)
        if f.read() != tail:
            raise FixedError('the map file of the world does not end in its town list')
        f.seek(-len(tail), os.SEEK_END)
        f.write(nodes + tail)
    with open(paths['spawn'], encoding='utf-8') as f:
        text = f.read()
    end = text.rindex('</spawns>')
    with open(paths['spawn'], 'w', encoding='utf-8') as f:
        f.write(text[:end] + ''.join(s + '\n' for s in spawns) + text[end:])
    with open(paths['manifest'], encoding='utf-8') as f:
        man = json.load(f)
    man['fixed'] = rows
    with open(paths['manifest'], 'w', encoding='utf-8') as f:
        f.write(json.dumps(man, indent=1, sort_keys=True) + '\n')
    return len(rows)
