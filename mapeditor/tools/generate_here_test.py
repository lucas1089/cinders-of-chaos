#!/usr/bin/env python3
"""Test of the map editor's "Generate here (Gerar aqui)" (O861, patch 0101; phase 2 O862, patch 0104; phase 3 O865,
patch 0105).
mapeditor/tools/generate_here_vectors.json
is written by genhere_core_test.cpp --write from the core editor/core/cindersgenhere.h: the grade tables of the three
layouts and the plans of a row of forms. Here, with the real area planner:

- every cell of the grade tables is laid out again (area_plan_core.layout, seeds 1, 5, 99 and 12345, biome cave): the
  grade the core picks fits the box, so a form the core accepts never fails in the planner's placement;
- every plan validates with no error, has the default origin and no spawns, and compiles with no QA error; its tiles
  lie inside the box at the origin on its floor; the same plan compiles to the same bytes twice;
- phase 2 (O862, "phase2" of the vectors): each option alone and all at once (spawns of the pool, a lake, a plateau,
  buildings with floors above, a second floor) validates and compiles through server/tools/generate_here.py (seed
  retries, the spawns) with no QA error; the parts are in the compile (spawn points of pool monsters in the band, a
  lake, a plateau top one floor up, the buildings, tiles on the floor below), the tiles stay inside the box, the tool's
  own main writes the OTBM, the spawn file and the plan used, and the same plan gives the same bytes twice;
- phase 3 (O865, "phase3" of the vectors): a plateau of height 1 or 2 in each layout (its top on the floor or two
  floors up, a ramp to each tier), 1-3 lakes (as many lakes in the compile, their centres 8 tiles apart or more), a
  village of 2-4 houses in its hunt zone, and all of it with spawns, a camp house and a second floor in the Loop;
  each compiles through generate_here.py with no QA error inside the box.

Needs luajit or lua5.3 (the area generator).

usage: python3 -I mapeditor/tools/generate_here_test.py
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import generate_here as GH  # noqa: E402
import world_gen as WG  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


vectors = json.load(open(os.path.join(HERE, 'generate_here_vectors.json'), encoding='utf-8'))
plans = vectors['plans']
sides = vectors['sides']
cat = C.catalogue(False)
GRADES = ['small', 'medium', 'large', 'huge']
ok(len(plans) >= 6, 'six plans or more')
ok(set(vectors['tables']) == {'loop', 'chain', 'open'}, 'three layouts')

# the shape of each layout, taken from a plan of the vectors (the core writes the zones and paths)
shapes = {}
for plan in plans:
    ids = tuple(z['id'] for z in plan['zones'])
    layout = {('camp', 'ridge', 'heart', 'hollow'): 'loop', ('camp', 'middle', 'far'): 'chain', ('camp', 'field'): 'open'}.get(ids)
    ok(layout is not None, '%s: a known layout %s' % (plan['id'], ids))
    if layout and layout not in shapes:
        shapes[layout] = plan
ok(set(shapes) == {'loop', 'chain', 'open'}, 'a plan of every layout')


def laid_out(base, W, H, grade):
    p = copy.deepcopy(base)
    p['biome'] = 'cave'
    p['size'] = [W, H]
    for z in p['zones']:
        if z['id'] != 'camp':
            z['size'] = GRADES[grade]
    if [i for i in C.validate(p, cat) if i.level == 'ERROR']:
        return False
    for seed in (1, 5, 99, 12345):
        p['seed'] = seed
        try:
            C.layout(p, cat)
        except Exception:
            return False
    return True


for name, table in sorted(vectors['tables'].items()):
    if name not in shapes:
        continue
    bad = []
    for r, H in enumerate(sides):
        for c, W in enumerate(sides):
            g = table[r][c]
            if g >= 0 and not laid_out(shapes[name], W, H, g):
                bad.append((W, H, g))
    ok(not bad, '%s: every grade of the table fits (%d do not, e.g. %s)' % (name, len(bad), bad[:3]))

for plan in plans:
    pid = plan['id']
    issues = C.validate(plan, cat)
    errs = [i for i in issues if i.level == 'ERROR']
    ok(not errs, '%s validates: %s' % (pid, '; '.join('%s %s' % (i.path, i.message) for i in errs)))
    ok(plan['origin']['x'] == 14800 and plan['origin']['y'] == 14800, '%s: the default origin' % pid)
    ok('spawns' not in plan, '%s: no spawns' % pid)
    if errs:
        continue
    res = PC.compile_plan(plan, pair24=False, cat=cat)
    qa_err = [m for lvl, m in res['qa'] if lvl == 'ERROR']
    ok(not qa_err, '%s: no QA error: %s' % (pid, qa_err[:3]))
    ok(len(res['otbm']) > 100, '%s: an OTBM' % pid)
    ox, oy, oz = plan['origin']['x'], plan['origin']['y'], plan['origin']['z']
    W, H = plan['size']
    outside = [p for p in res['tiles'] if not (ox <= p[0] < ox + W and oy <= p[1] < oy + H and p[2] == oz)]
    ok(not outside, '%s: every tile inside the box on its floor (%d outside, e.g. %s)' % (pid, len(outside), outside[:2]))
    # rock is no tile: the editor empties the box before the import (clearBox)
    ok(len(res['tiles']) >= W * H // 5, '%s: a fifth of the box or more has tiles (%d of %d)' % (pid, len(res['tiles']), W * H))

first = PC.compile_plan(plans[0], pair24=False, cat=cat)
again = PC.compile_plan(plans[0], pair24=False, cat=cat)
ok(again['otbm'] == first['otbm'], 'the same bytes twice')

# ------------------------------------------------------------------------------------------------ phase 2 (O862)
phase2 = vectors.get('phase2', [])
ok(len(phase2) >= 8, 'eight phase 2 plans or more')
quiet = lambda *_a: None


def run_main(args):
    with contextlib.redirect_stdout(io.StringIO()):
        return GH.main(args)

seen = set()
for raw in phase2:
    plan = copy.deepcopy(raw)
    spawns = plan.pop('x_spawns')
    pid = plan['id']
    ok(plan['origin']['x'] == 14800 and plan['origin']['y'] == 14800 and 'spawns' not in plan, '%s: default origin, no spawns' % pid)
    errs = C.errors(C.validate(plan, cat))
    ok(not errs, '%s validates: %s' % (pid, errs[:2]))
    if errs:
        continue
    if spawns:
        seen.add('spawns')
        plan, mons = GH.add_spawns(plan)
        lo, hi = plan['level']
        _t, plo, phi = C.tier_window(lo, hi)
        pool = {mm['name']: mm for mm in C.monsters().values()}
        ok(len(mons) == 2 and all(m in pool and plo <= pool[m]['level'] <= phi for m in mons), '%s: two pool monsters of the band %s' % (pid, mons))
        hunts = [z['id'] for z in plan['zones'] if z.get('role') != 'camp' and not z.get('pz')]
        ok(sorted(sp['zone'] for sp in plan['spawns']) == sorted(hunts), '%s: a spawn on every hunt zone' % pid)
        ok(not C.errors(C.validate(plan, cat)), '%s: the plan with spawns validates' % pid)
    used, res = GH.compile_tries(plan, GH.TRIES, quiet, pair24=False, cat=cat)
    ok(used is not None, '%s: a seed of %d compiles with no QA error: %s' % (pid, GH.TRIES, res if used is None else ''))
    if used is None:
        continue
    ok(not PC.qa_errors(res), '%s: no QA error' % pid)
    m = res['manifest']
    ox, oy, oz = plan['origin']['x'], plan['origin']['y'], plan['origin']['z']
    Wd, Ht = plan['size']
    zs = {t[2] for t in res['tiles']}
    outside = [t for t in res['tiles'] if not (ox <= t[0] < ox + Wd and oy <= t[1] < oy + Ht)]
    ok(not outside, '%s: every tile inside the box (%d outside)' % (pid, len(outside)))
    if spawns:
        ok(m['spawns'] >= len(plan['spawns']) and all(n in res['spawn_xml'] for n in mons), '%s: the spawn file names the monsters' % pid)
    if plan.get('water'):
        seen.add('water')
        ok(m['stats']['water']['lakes'] == 1 and m['stats']['water']['deep'] > 0, '%s: a lake' % pid)
    if plan.get('plateaus'):
        seen.add('plateau')
        pl = m['stats'].get('plateaus') or []
        ok(len(pl) == 1 and pl[0]['top'][0]['z'] == oz - 1 and pl[0]['ramps'], '%s: a plateau with a ramp, its top one floor up' % pid)
    if plan.get('buildings'):
        seen.add('buildings')
        ok(len(m.get('buildings', [])) == len(plan['buildings']), '%s: %d buildings' % (pid, len(plan['buildings'])))
        up = plan['buildings'][0]['floors_above']
        if up:
            seen.add('floors_above_%d' % up)
            ok(oz - up in zs, '%s: tiles %d floor(s) up' % (pid, up))
    if plan['floors'] == 2:
        seen.add('floors')
        ok(oz + 1 in zs and len([t for t in res['tiles'] if t[2] == oz + 1]) >= 40, '%s: the floor below has tiles' % pid)
        ok(any(lk.get('kind') in ('stairs', 'ladder', 'hole', 'ramp') or 'from' in lk for lk in m['links']) or m['stats']['transitions'],
           '%s: a way down' % pid)
    else:
        ok(oz + 1 not in zs, '%s: nothing below with one floor' % pid)
ok(seen >= {'spawns', 'water', 'plateau', 'buildings', 'floors_above_1', 'floors_above_2', 'floors'}, 'every option has a vector: %s' % sorted(seen))

# the tool's own main on the last vector (every option): the files the editor imports and the plan used
last = copy.deepcopy(phase2[-1])
last.pop('x_spawns')
tmp = tempfile.mkdtemp(prefix='genhere-')
try:
    with open(os.path.join(tmp, 'plan.json'), 'w', encoding='utf-8') as f:
        json.dump(last, f)
    out = os.path.join(tmp, 'out')
    code = run_main([os.path.join(tmp, 'plan.json'), out, '--spawns'])
    ok(code == 0, 'generate_here.py main: exit 0 (%s)' % code)
    pid = last['id']
    for name in (pid + '.otbm', pid + '-spawn.xml', pid + '-plan-used.json'):
        ok(os.path.isfile(os.path.join(out, name)), 'generate_here.py wrote %s' % name)
    if os.path.isfile(os.path.join(out, pid + '-plan-used.json')):
        used = json.load(open(os.path.join(out, pid + '-plan-used.json'), encoding='utf-8'))
        ok(used.get('spawns') and used['seed'] >= 1, 'the plan used carries the spawns and the seed')
        first_bytes = open(os.path.join(out, pid + '.otbm'), 'rb').read()
        out2 = os.path.join(tmp, 'out2')
        run_main([os.path.join(tmp, 'plan.json'), out2, '--spawns'])
        ok(open(os.path.join(out2, pid + '.otbm'), 'rb').read() == first_bytes, 'generate_here.py: the same bytes twice')
    with open(os.path.join(tmp, 'bad.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(last, level=[2600, 2700]), f)
    ok(run_main([os.path.join(tmp, 'bad.json'), os.path.join(tmp, 'out3')]) == 1, 'generate_here.py refuses a bad plan')
    ok(run_main([]) == 2, 'generate_here.py: usage')
finally:
    shutil.rmtree(tmp, ignore_errors=True)
# ------------------------------------------------------------------------------------------------ phase 3 (O865)
phase3 = vectors.get('phase3', [])
ok(len(phase3) >= 10, 'ten phase 3 plans or more')
seen3 = set()
for raw in phase3:
    plan = copy.deepcopy(raw)
    spawns = plan.pop('x_spawns')
    pid = plan['id']
    errs = C.errors(C.validate(plan, cat))
    ok(not errs, '%s validates: %s' % (pid, errs[:2]))
    if errs:
        continue
    if spawns:
        plan, _mons = GH.add_spawns(plan)
    used, res = GH.compile_tries(plan, GH.TRIES, quiet, pair24=False, cat=cat)
    ok(used is not None, '%s: a seed of %d compiles with no QA error: %s' % (pid, GH.TRIES, res if used is None else ''))
    if used is None:
        continue
    m = res['manifest']
    ox, oy, oz = plan['origin']['x'], plan['origin']['y'], plan['origin']['z']
    Wd, Ht = plan['size']
    outside = [t for t in res['tiles'] if not (ox <= t[0] < ox + Wd and oy <= t[1] < oy + Ht)]
    ok(not outside, '%s: every tile inside the box (%d outside)' % (pid, len(outside)))
    layout = {'ridge': 'loop', 'middle': 'chain', 'field': 'open'}[plan['zones'][1]['id']]
    if plan.get('plateaus'):
        h = plan['plateaus']['height']
        seen3.add('plateau_%s_%d' % (layout, h))
        pl = m['stats'].get('plateaus') or []
        ok(len(pl) == 1 and pl[0]['zone'] == plan['plateaus']['zones'][0] and pl[0]['height'] == h, '%s: one plateau of height %d in its zone' % (pid, h))
        if pl:
            tops = sorted(t['z'] for t in pl[0]['top'] if t['walkable'])
            ok(tops == list(range(oz - h, oz)), '%s: walkable tops on floors %s (%s)' % (pid, list(range(oz - h, oz)), tops))
            ok(len(pl[0]['ramps']) >= h, '%s: a ramp to every tier' % pid)
    if plan.get('water'):
        lakes = plan['water']['lakes']
        seen3.add('lakes_%d' % len(lakes))
        ok(m['stats']['water']['lakes'] == len(lakes) and m['stats']['water']['deep'] > 0, '%s: %d lakes' % (pid, len(lakes)))
        wd = PC.water_def(used, C.layout(used, cat))['lakes']
        near = [(a['x'], a['y'], b['x'], b['y']) for i, a in enumerate(wd) for b in wd[i + 1:]
                if (a['x'] - b['x']) ** 2 + (a['y'] - b['y']) ** 2 < 64]
        ok(not near, '%s: the lakes stand 8 tiles apart or more (%s)' % (pid, near))
    village = [b for b in plan.get('buildings', []) if b['zone'] != 'camp']
    if village:
        seen3.add('village_%s' % layout)
        got = [b for b in m.get('buildings', []) if b['zone'] != 'camp']
        ok(len(got) == len(village) and all(b['zone'] == village[0]['zone'] for b in got),
           '%s: %d houses in %s (%d)' % (pid, len(village), village[0]['zone'], len(got)))
    if plan['floors'] == 2:
        seen3.add('floors')
        ok(len([t for t in res['tiles'] if t[2] == oz + 1]) >= 40, '%s: the floor below has tiles' % pid)
ok(seen3 >= {'plateau_loop_2', 'plateau_chain_1', 'plateau_chain_2', 'plateau_open_2', 'lakes_2', 'lakes_3', 'village_loop', 'village_chain',
             'village_open', 'floors'}, 'every phase 3 option has a vector: %s' % sorted(seen3))

ok(GH.seeds(10, 3) == [10, 10 + 7919 + 1, 10 + 2 * 7919 + 1], 'seed retries as world_gen')
ok(GH.theme_words('lava') == list(WG.THEMES['hell']['words']) or GH.theme_words('lava') == list(WG.THEMES['earth']['words']), 'theme words')

print('generate here: %d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
