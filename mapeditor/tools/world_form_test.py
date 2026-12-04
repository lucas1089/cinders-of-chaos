#!/usr/bin/env python3
"""The world specs of the map editor's File > New world (O856) against the world generator (O855).

mapeditor/tools/world_form_vectors.json is written by worldgen_core_test.cpp --write from the editor's core
(editor/core/cindersworldgen.h of patch 0096). Every spec passes world_gen.spec_errors (the schema and its own rules),
the medium three realms are the example three_realms.json (but for the notes), and the small three-realm case builds
a world with no QA error and a clean map and house audit. Needs luajit and numpy; about ten seconds.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import world_gen as WG  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print('FAIL ' + what)


vec = json.load(open(os.path.join(HERE, 'world_form_vectors.json'), encoding='utf-8'))
cases = {c['name']: json.loads(c['spec']) for c in vec['cases']}
ok(len(cases) == 6, 'six cases')
for name, spec in sorted(cases.items()):
    ok(WG.spec_errors(spec) == [], '%s: the generator takes the spec: %s' % (name, WG.spec_errors(spec)[:3]))

example = json.load(open(os.path.join(ROOT, 'server', 'tools', 'areaplan', 'world', 'examples', 'three_realms.json')))
three = dict(cases['three_realms_medium'])
ok({k: v for k, v in three.items() if k not in ('notes', 'id', 'name')}
   == {k: v for k, v in example.items() if k not in ('notes', 'id', 'name')},
   'the medium three realms are the example three_realms.json')
ok([c['id'] for c in cases['terra_inferno']['continents']] == ['terra', 'inferno'], 'Terra and Inferno')
ok([c['id'] for c in cases['sky_alone']['continents']] == ['ceu'] and cases['sky_alone']['name'] == 'Céu sozinho',
   'the Sky alone, its name in UTF-8')
ok(all(c['hunts']['count'] == 16 and c['city']['houses'] == 8 for c in cases['large_terra']['continents'])
   and cases['large_terra']['id'] == 'big_terra', 'the form\'s own counts and id')

small = cases['small_three_hunts']
ok(small['id'] == 'mundo_pequeno' and len(small['continents']) == 3, 'the small case')
w = WG.build_world(small, log=lambda *_a: None)
with tempfile.TemporaryDirectory(prefix='world_form_test_') as tmp:
    paths, _data = WG.write_world(w, tmp, log=print)
    errs = [m for l, m in w['qa'] if l == 'ERROR']
    ok(not errs and w['audit'] == {}, 'the small three realms build clean: %s %s' % (errs[:3], w['audit']))
    ok(all(os.path.isfile(paths[k]) for k in ('otbm', 'spawn', 'house', 'manifest', 'notes')), 'every file written')
    ok(sum(len(r['hunts']) for r in w['conts']) == 9 and len(w['houses']) == 6, '9 hunts and 6 houses')

if FAILS:
    print('%d FAILED' % len(FAILS))
    sys.exit(1)
print('world_form_test: all passed')
