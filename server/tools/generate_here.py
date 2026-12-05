#!/usr/bin/env python3
"""Compile the plan of the map editor's "Generate here (Gerar aqui)" (O861 patch 0101; phase 2 O862 patch 0104; phase 3
O865 patch 0105; mapeditor/README.md "Generate here phase 2 (O862)", "Follow-ups 3 (O865)").

The editor's core (editor/core/cindersgenhere.h) writes an area plan for the selection's box: the zones and paths of a
layout, and from phase 2 a lake (water, O739), a plateau (O744), buildings with floors above (O740) and a second floor;
from phase 3 a plateau of height 2 in any layout, 1-3 lakes and a village of houses in a hunt zone.
This tool compiles it like `area_planner.py compile PLAN OUT` and adds two things the editor cannot do alone:

- --spawns: monsters of our bounty pool for the plan's level band, themed by the biome (world_gen.pick_monsters with
  the words of the world generator's theme that uses the biome), on every hunt zone the way world_gen.hunt_plan
  spreads them (max(2, zone tiles / 45) a zone, packs of 2 from 4 on, respawn 90 s);
- seed retries: a seed whose compile the planner refuses (an outline, a building or a plateau with no room) is not
  taken; the next seeds (seed + 7919 k, as world_gen.compile_or_fail) are tried, at most --tries in all (12: a plateau
  of height 2 needs a clear middle that some seeds' routes cross, O865), and the seed kept is printed. The same plan
  gives the same bytes.

It writes what area_planner.py compile writes into OUT_DIR (the OTBM, the spawn file, the view frame...) and
<id>-plan-used.json, the plan as compiled (its spawns and its seed).

usage: python3 -I server/tools/generate_here.py PLAN.json OUT_DIR [--spawns] [--tries N]
"""
import copy
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import world_gen as W  # noqa: E402

TRIES = 12
SPAWN_NOTE = 'Made by the map editor\'s Generate here (O861, O862): monsters of the bounty pool for its level band.'


def theme_words(biome):
    """the monster words of the world generator's theme whose hunts use the biome (earth first); [] for none"""
    for key in ('earth', 'hell', 'sky'):
        th = W.THEMES[key]
        arts = th.get('art') or []
        arts = arts if isinstance(arts, list) else [arts]      # O863: a list of art gates by pair
        if biome in th['hunts'] or any(biome in a.get('hunts', ()) for a in arts):
            return list(th['words'])
    return []


def zone_tiles(z, biome_kind):
    s = z.get('size', 'medium')
    if isinstance(s, list):
        return s[0] * s[1]
    w, h = C.SIZES[s]
    return w * h


def add_spawns(plan):
    """the plan with spawns of two pool monsters on every hunt zone (no camp, no pz); raises W.WorldError when the
    band has too few monsters"""
    p = copy.deepcopy(plan)
    rng = random.Random(p['seed'])
    mons = W.pick_monsters(list(p['level']), theme_words(p['biome']), rng, k=2)
    spawns = []
    hunts = [z for z in p['zones'] if z.get('role') not in ('camp', 'boss') and not z.get('pz')]
    for i, z in enumerate(hunts):
        per = max(2, zone_tiles(z, None) // 45)
        spawns.append(dict(zone=z['id'], monster=mons[i % len(mons)], count=per, pack=2 if per >= 4 else 1,
                           respawn=90, spread=True))
    p['spawns'] = spawns
    p['notes'] = SPAWN_NOTE
    return p, mons


def seeds(seed, tries):
    out = [seed]
    for k in range(1, tries):
        out.append((seed + 7919 * k) % 1999999999 + 1)
    return out


def compile_tries(plan, tries=TRIES, log=print, **kw):
    """-> (plan as compiled, result) of the first seed the planner takes, or (None, last reasons); kw go to
    area_plan_compile.compile_plan"""
    last = []
    for s in seeds(plan['seed'], tries):
        p = dict(plan, seed=s)
        try:
            res = PC.compile_plan(p, **kw)
        except PC.CompileError as e:
            last = str(e).splitlines()[:2]
            log('seed %d refused: %s' % (s, '; '.join(last)))
            continue
        errs = PC.qa_errors(res)
        if not errs:
            return p, res
        last = errs[:2]
        log('seed %d refused: %s' % (s, '; '.join(last)))
    return None, last


def main(argv):
    args = list(argv)
    spawns = '--spawns' in args
    if spawns:
        args.remove('--spawns')
    tries = TRIES
    if '--tries' in args:
        i = args.index('--tries')
        tries = max(1, int(args[i + 1]))
        del args[i:i + 2]
    if len(args) != 2:
        print(__doc__)
        return 2
    with open(args[0], encoding='utf-8') as f:
        plan = json.load(f)
    out = args[1]
    errs = C.errors(C.validate(plan))
    if errs:
        for e in errs:
            print('ERROR %s' % e)
        return 1
    if spawns:
        try:
            plan, mons = add_spawns(plan)
        except W.WorldError as e:
            print('ERROR %s' % e)
            return 1
        print('monsters: %s' % ', '.join(mons))
        errs = C.errors(C.validate(plan))
        if errs:
            for e in errs:
                print('ERROR %s' % e)
            return 1
    used, res = compile_tries(plan, tries)
    if used is None:
        print('ERROR no seed of %d compiles cleanly: %s' % (tries, '; '.join(res)))
        return 1
    for lvl, m in res['qa']:
        print('%s %s' % (lvl, m))
    os.makedirs(out, exist_ok=True)
    for p in PC.write_outputs(res, out):
        print(p)
    path = os.path.join(out, '%s-plan-used.json' % used['id'])
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(used, f, indent=1, sort_keys=True)
    print(path)
    print('kept seed %d' % used['seed'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
