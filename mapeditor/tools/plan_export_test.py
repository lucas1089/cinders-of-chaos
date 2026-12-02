#!/usr/bin/env python3
"""The map editor's plan export (O837, cinderspath.h of mapeditor/patches/0046-path-brush-plan-export-core.patch)
against the area planner: every plan of mapeditor/tools/plan_export_vectors.json (written by path_core_test.cpp
--write, which also holds the file to the C++ export) passes server/tools/area_plan_core.validate with no ERROR and the
planner lays its zones out (area_plan_core.layout). The wrapper carries the region, and the plan's origin is the
region's corner when it has one. Needs luajit or lua5.3 (the planner's catalogue).

usage: python3 -I mapeditor/tools/plan_export_test.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'server', 'tools'))

import area_plan_core as C  # noqa: E402

checks = fails = 0


def ok(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print('FAIL', what)


def main():
    data = json.load(open(os.path.join(HERE, 'plan_export_vectors.json'), encoding='utf-8'))
    cases = data['cases']
    ok(len(cases) >= 3, 'three exported plans')
    cat = C.catalogue(False)
    for case in cases:
        name = case['name']
        doc = case['export']
        ok(set(doc) == {'region', 'plan'}, name + ': the wrapper holds region and plan')
        region, plan = doc['region'], doc['plan']
        ok(plan['size'] == [region['w'], region['h']], name + ': the plan is the region\'s size')
        if 'origin' in plan:
            ok(plan['origin'] == {'x': region['x'], 'y': region['y'], 'z': region['z']}, name + ': the origin is the region\'s corner')
        issues = C.validate(plan, cat)
        errs = C.errors(issues)
        ok(not errs, '%s: the validator accepts it: %s' % (name, '; '.join('%s %s' % (i.path, i.msg) for i in errs)))
        if not errs:
            try:
                C.layout(plan, cat)
                laid = True
            except C.LayoutError as e:
                laid = False
                print('  layout:', e)
            ok(laid, name + ': the planner lays the zones out')
    # a broken export is caught: the validator is not a rubber stamp
    bad = json.loads(json.dumps(cases[0]['export']['plan']))
    bad['entry'] = {'zone': 'nowhere'}
    ok(C.errors(C.validate(bad, cat)), 'an entry naming no zone is an ERROR')
    print('plan export: %d checks, %d failed' % (checks, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
