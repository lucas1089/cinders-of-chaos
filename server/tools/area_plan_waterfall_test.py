#!/usr/bin/env python3
"""Tests of the waterfalls of the area planner (O943, area_plan_waterfall.py, server/README.md "Waterfalls (O943)"): the
config reader against areagen_config.lua, the Python stack held equal to areagen_core.lua A.waterfallStack (luajit and,
when there, lua5.3) for every set, heading and height, the set by biome, the validator, the pair gate (below client pair
116, or with no pair, a plan with waterfalls compiles to the bytes of the plan without them; every held plan keeps its
bytes), the example examples/waterfall_highland.json at pair 116 (a waterfall down each of its three plateaus: no QA error
or warning, every piece where the stack puts it, the falls on blocking face tiles, the pool and the stream as walkable as
their set, every walkable tile reached over every floor, no new border gap, the map tile audit and the look audit clean,
the same bytes twice), the other biomes' sets (glacial, jade, night, the sky's night glow on the kit's cliff blocks, the
curtain) and the QA cases (a fall taken away, a pool ground changed). Needs luajit (the generator) and numpy (the map tile
audit; skipped without it).

usage: python3 -I server/tools/area_plan_waterfall_test.py
"""
import copy
import hashlib
import json
import os
import subprocess
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import area_plan_compile as PC  # noqa: E402
import area_plan_core as C  # noqa: E402
import area_plan_plateau as PL  # noqa: E402
import area_plan_waterfall as WF  # noqa: E402
import client_pair  # noqa: E402

fails = 0
checks = 0


def ok(cond, what):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


EX = os.path.join(HERE, 'areaplan', 'examples')


def load(name):
    with open(os.path.join(EX, name + '.json'), encoding='utf-8') as f:
        return json.load(f)


def digest(r):
    return hashlib.sha256(r['otbm'] + r['frame_otbm'] + r['spawn_xml'].encode()).hexdigest()


def errors(r):
    return [m for l, m in r['qa'] if l == 'ERROR']


def warns(r):
    return [m for l, m in r['qa'] if l == 'WARN']


# ------------------------------------------------------------------------------------------------ the config
W = WF.config()
ok(W['pair'] == 116 == client_pair.PAIR_WATERFALLS, 'the waterfall sets ride with client_pair.PAIR_WATERFALLS 116')
ok(sorted(W['sets']) == ['classic', 'curtain', 'glacial', 'jade', 'night', 'nightglow', 'swamp'], 'the seven sets')
ok(W['default'] == 'classic' and W['heights'] == [1, 4], 'default set and heights')
ok(W['sets']['jade']['s']['lips'] == [] and W['sets']['classic']['s']['lips'] == [52424, 52424], 'lists read as lists')
ok('e' not in W['sets']['curtain'] and W['sets']['curtain']['s']['falls'] == [52432, 52433, 52434], 'the curtain: south, 1 x 1')
ok(not WF.on(None) and not WF.on(115) and WF.on(116) and WF.on(130), 'on from pair 116')
ok(WF.pick_set(W, 'forest') == 'classic' and WF.pick_set(W, 'ice') == 'glacial' and WF.pick_set(W, 'swamp') == 'swamp'
   and WF.pick_set(W, 'swamp_bog') == 'jade' and WF.pick_set(W, 'cave') == 'nightglow' and WF.pick_set(W, 'sky_ruin') == 'nightglow'
   and WF.pick_set(W, 'ice', 'night') == 'night' and WF.pick_set(W, 'ice', 'nowhere') == 'glacial', 'the set by biome')
ids_text = open(os.path.join(SERVER, 'data', 'lib', 'chaos_library_waterfalls_ids.lua'), encoding='utf-8').read()
for name in W['sets']:
    g, items, block = WF.set_ids(W, name)
    for i in items | (g if name != 'swamp' else set()):
        ok(('id = %d,' % i) in ids_text, '%s: id %d is a waterfall id of pair 116' % (name, i))
    ok(block <= items and block, '%s: the falls block' % name)

# ------------------------------------------------------------------------------------------------ the stack, Python and Lua
LUA = r'''
dofile("data/scripts/chaos/areagen_core.lua")
local A = ChaosAreaGenCore
local W = A.waterfallsOn(dofile("data/scripts/chaos/areagen_config.lua"), {clientPair = 116})
local names = {}
for n in pairs(W.sets) do names[#names + 1] = n end
table.sort(names)
for _, n in ipairs(names) do
  for _, h in ipairs({"s", "e"}) do
    for height = 1, 4 do
      for src = 0, 1 do
        local L = A.waterfallStack(W, n, h, 300 + height, 700 - height, 9, height, src == 1)
        if L then
          for _, e in ipairs(L) do
            io.write(string.format("%s %s %d %d %d %d %d %d %s\n", n, h, height, src, e.x, e.y, e.z, e.id, e.part))
          end
        end
      end
    end
  end
end
'''


def py_lines():
    out = []
    for n in sorted(W['sets']):
        for h in ('s', 'e'):
            for height in range(1, 5):
                for src in (0, 1):
                    try:
                        L = WF.stack(W, n, h, 300 + height, 700 - height, 9, height, source=bool(src))
                    except WF.WaterfallError:
                        continue
                    out += ['%s %s %d %d %d %d %d %d %s' % (n, h, height, src, x, y, z, i, p) for x, y, z, i, p in L]
    return out


want = py_lines()
ok(len(want) > 500, 'the Python stacks: %d lines' % len(want))
for lua in ('luajit', 'lua5.3'):
    if not testskip.which(lua):
        print('  (%s missing: the stack is not held to it)' % lua)
        continue
    got = subprocess.run([lua, '-'], input=LUA, cwd=SERVER, capture_output=True, text=True, check=True).stdout.split('\n')[:-1]
    ok(got == want, 'the Python stack is the Lua stack (%s): %d lines, first difference %s' % (
        lua, len(got), next(((a, b) for a, b in zip(got, want) if a != b), None)))
for bad in (('nowhere', 's', 1), ('curtain', 'e', 1), ('classic', 's', 0), ('classic', 's', 5)):
    try:
        WF.stack(W, bad[0], bad[1], 1, 1, 7, bad[2])
        ok(False, 'refused: %s' % (bad,))
    except WF.WaterfallError:
        ok(True, 'refused')

# ------------------------------------------------------------------------------------------------ the validator
cat = C.catalogue(False)


def vmsgs(plan):
    return [str(i) for i in C.validate(plan, cat) if i.level == 'ERROR']


wh = load('waterfall_highland')
ok(not vmsgs(wh), 'waterfall_highland validates: %s' % vmsgs(wh))
p = copy.deepcopy(wh)
del p['plateaus']
ok(any('no plateaus' in m for m in vmsgs(p)), 'validator: waterfalls need plateaus')
p = copy.deepcopy(wh)
p['waterfalls']['set'] = 'lava'
ok(any('no waterfall set lava' in m for m in vmsgs(p)), 'validator: an unknown set')
p = copy.deepcopy(wh)
p['waterfalls'].update(set='curtain', heading='e')
ok(any('no heading e' in m for m in vmsgs(p)), 'validator: the curtain falls south only')
p = copy.deepcopy(wh)
p['waterfalls']['height'] = 2
ok(vmsgs(p), 'validator: unknown keys refused by the schema')
p = copy.deepcopy(wh)
p['waterfalls']['count'] = 5
ok(vmsgs(p), 'validator: at most 4')

# ------------------------------------------------------------------------------------------------ the gate, held bytes
HELD = {'river_hunt': '3c8b41129c07fc74fe8dad82817ded54dab3f5a9bbd3dcced4c7fa8f3e48b824'}     # area_plan_plateau_test.py
for name, d in HELD.items():
    ok(digest(PC.compile_plan(load(name))) == d, '%s keeps its held bytes' % name)
    ok(digest(PC.compile_plan(load(name), client_pair=116)) == d, '%s keeps its held bytes at pair 116 (no plateau)' % name)
bare = copy.deepcopy(wh)
del bare['waterfalls']
for cp in (None, 115):
    rb, rw = PC.compile_plan(bare, client_pair=cp), PC.compile_plan(wh, client_pair=cp)
    ok(digest(rb) == digest(rw) and not rw['waterfalls'], 'pair %s: the waterfalls lay nothing, the bytes of the plan without them' % cp)
    ok(any(l == 'INFO' and m.startswith('waterfalls: the waterfall sets ride with client pair 116') for l, m in rw['qa']),
       'pair %s: one INFO line says why' % cp)
hh = load('highland_hunt')
h0 = digest(PC.compile_plan(hh, client_pair=116))
hz = copy.deepcopy(hh)
hz['waterfalls'] = {'count': 0}
ok(digest(PC.compile_plan(hz, client_pair=116)) == h0, 'count 0: the same bytes at pair 116')

# ------------------------------------------------------------------------------------------------ the example at pair 116
r0 = PC.compile_plan(bare, client_pair=116)
r = PC.compile_plan(wh, client_pair=116)
ok(not errors(r) and not warns(r), 'waterfall_highland at 116: no QA error or warning %s %s' % (errors(r)[:3], warns(r)[:3]))
recs = r['waterfalls']
ok(len(recs) == 3 and [w['plateau'] for w in recs] == ['p1', 'p2', 'p3'], 'a waterfall down each plateau %s'
   % [(w['plateau'], w['heading']) for w in recs])
ok({w['set'] for w in recs} == {'classic'} and {w['heading'] for w in recs} == {'s', 'e'},
   'the forest\'s classic set, south and east faces')
tiles, walk = r['tiles'], r['walk']
pl = {p_['id']: p_ for p_ in r['plateaus']}
for w in recs:
    lab = 'waterfall %s' % w['id']
    x, y, z = w['face']
    ok(w['lay'] == WF.stack(W, 'classic', w['heading'], x, y, z, 1, source=True), '%s: the stack of its face' % lab)
    ok(z == pl[w['plateau']]['z'] and w['face'] in set(pl[w['plateau']]['base']['solid']), '%s: on the cliff face' % lab)
    for x_, y_, z_, i, part in w['lay']:
        t = (x_, y_, z_)
        T = tiles[t]
        if part in ('pool', 'source'):
            ok(T['ground'] == i and t in walk and not T['items'] or (part == 'pool' and [j for j, _a in T['items']] == [W['sets']['classic'][w['heading']]['foam']]),
               '%s: %s %s a walkable pool ground' % (lab, part, t))
        else:
            ok(i in [j for j, _a in T['items']], '%s: %s %d at %s' % (lab, part, i, t))
        if part == 'fall':
            ok(t not in walk and [j for j, _a in T['items']][-1] == i, '%s: the fall on a blocking face tile, drawn last' % lab)
        if part == 'lip':
            ok(z_ == z - 1 and t not in walk, '%s: the lip on the lip tile of the top' % lab)
edges = [e for l in r['links'] for e in l['edges']] + [(t['at'], t['to']) for t in r['teleports']] + r['plateau_edges']
dist = C.tile_reach(walk, r['arrival'], (), edges)
out = [t for t in walk if t not in dist]
ok(not out, 'every walkable tile on every floor is reached (first %s)' % (sorted(out)[:1],))
changed = (set(walk) | r['dresser'].blocked) ^ (set(r0['walk']) | r0['dresser'].blocked)     # before the decoration
laid = {(x_, y_, z_) for w in recs for x_, y_, z_, _i, part in w['lay'] if part in ('pool', 'source')}
ok(changed <= laid, 'only the pools and streams change the walkable tiles (%d: %s)' % (len(changed), sorted(changed - laid)[:3]))
ok(set(PL.border_gaps(r)) == set(PL.border_gaps(r0)), 'no ground contact in view loses its border')
taken = {(s['x'], s['y'], s['z']) for s in r['spawns']} | {c['at'] for c in r['chests']}
ok(not taken & {(x_, y_, z_) for w in recs for x_, y_, z_, _i, _p in w['lay']}, 'no spawn or chest on a waterfall tile')
ok(not [q for q in r['dresser'].placed if q[0] in laid], 'no decoration in the water')
man = r['manifest']['stats'].get('waterfalls')
ok(man and len(man) == 3 and all(m['set'] == 'classic' and m['pool_walkable'] for m in man), 'the manifest lists them')
ok('waterfalls' not in r0['manifest']['stats'], 'no manifest entry without them')
info = [m for l, m in r['qa'] if l == 'INFO' and m.startswith('waterfall:')]
ok(len(info) == 3, 'one INFO line per waterfall')
ok(digest(PC.compile_plan(load('waterfall_highland'), client_pair=116)) == digest(r), 'the same bytes twice')
try:
    import numpy  # noqa: F401
    import audit_map_plans as AMP
    import audit_map_tiles as AMT
    for cp in (None, 116):
        fa = AMP.audit_plan(os.path.join(EX, 'waterfall_highland.json'), log=lambda *_a: None, client_pair=cp)[1]
        ok(not {c: fa.count(c) for c in AMT.CODES if fa.count(c)}, 'pair %s: the map tile audit is clean %s'
           % (cp, {c: fa.count(c) for c in AMT.CODES if fa.count(c)}))
except ImportError:
    testskip.skip('numpy', 'the map tile audit of the example')
import audit_plan_look as APL  # noqa: E402
for cp in (None, 116):
    ok(not APL.audit_plan(os.path.join(EX, 'waterfall_highland.json'), client_pair=cp)[1], 'pair %s: the look audit is clean' % cp)
print('  waterfall_highland at 116: %s' % '; '.join('%s %s %s at %s' % (w['id'], w['set'], w['heading'], w['face']) for w in recs))

# ------------------------------------------------------------------------------------------------ the QA cases


def qa_of(tiles_, walk_):
    got = []
    WF.qa(recs, tiles_, walk_, C.tile_reach(walk_, r['arrival'], (), edges), got.append)
    return got


ok(not qa_of(tiles, walk), 'QA: the example is clean')
fall = next(q for q in recs[0]['lay'] if q[4] == 'fall')
t2 = copy.deepcopy(tiles)
t2[fall[:3]]['items'] = [it for it in t2[fall[:3]]['items'] if it[0] != fall[3]]
ok(any('lost its piece' in m for m in qa_of(t2, walk)), 'QA: a fall taken away')
pool = next(q for q in recs[0]['lay'] if q[4] == 'pool')
t3 = copy.deepcopy(tiles)
t3[pool[:3]]['ground'] = 103
ok(any('lost its ground' in m for m in qa_of(t3, walk)), 'QA: a pool ground changed')
ok(any('walkable' in m for m in qa_of(tiles, set(walk) - {pool[:3]})), 'QA: a pool that no longer walks')
t4 = copy.deepcopy(tiles)
w4 = set(walk) | {fall[:3]}
ok(any('walkable tile' in m for m in qa_of(t4, w4)), 'QA: a fall on a walkable tile')

# ------------------------------------------------------------------------------------------------ the other sets
for biome, set_, count, want in (('ice', 'auto', 3, 'glacial'), ('forest', 'jade', 3, 'jade'), ('forest', 'night', 3, 'night'),
                                 ('sky_isle', 'auto', 3, 'nightglow'), ('forest', 'curtain', 2, 'curtain')):
    q = copy.deepcopy(wh)
    q['biome'] = biome
    q['waterfalls'].update(set=set_, count=count)
    rq = PC.compile_plan(q, client_pair=116)
    lab = '%s / %s' % (biome, set_)
    ok(not errors(rq) and not warns(rq), '%s: no QA error or warning %s %s' % (lab, errors(rq)[:2], warns(rq)[:2]))
    ok(len(rq['waterfalls']) == count and {w['set'] for w in rq['waterfalls']} == {want}, '%s: %d of the set %s' % (lab, count, want))
    S = W['sets'][want]
    for w in rq['waterfalls']:
        pw = [(x_, y_, z_) for x_, y_, z_, _i, part in w['lay'] if part in ('pool', 'source')]
        ok(all((t in rq['walk']) == S['poolWalk'] for t in pw), '%s: the pool walks as the set says' % lab)
    dq = C.tile_reach(rq['walk'], rq['arrival'], (), [e for l in rq['links'] for e in l['edges']] + rq['plateau_edges']
                      + [(t['at'], t['to']) for t in rq['teleports']])
    ok(not [t for t in rq['walk'] if t not in dq], '%s: every walkable tile reached' % lab)
    if biome == 'sky_isle':
        ok(all(rq['plateaus'][0]['kit'] and not [q_ for q_ in w['lay'] if q_[4] in ('lip', 'source')] for w in rq['waterfalls']),
           'sky: on the kit\'s cliff blocks, no lip and no stream (the block\'s rim is the lip)')

print('area_plan_waterfall_test: %d checks, %d failed' % (checks, fails))
sys.exit(1 if fails else 0)
