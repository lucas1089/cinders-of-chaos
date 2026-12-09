#!/usr/bin/env python3
"""season_powers_model.py (O873 item 10): the config reader, the underplayed rule, the factor, the class cap and the shipped
season passing --check.

usage: python3 -I server/tools/season_powers_model_test.py
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import season_powers_model as S

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)


cfg = S.config()
check(cfg['enabled'] is True, 'the powers are on (owner 2026-12-09)')
check(cfg['cap'] == 10 and cfg['classCap'] == 8 and cfg['maxPowers'] == 3, 'caps read')
check(1 in cfg['seasons'] and len(cfg['seasons'][1]) >= 1, 'season 1 read')
check(all(p['kind'] in ('element', 'spells') for p in cfg['seasons'][1]), 'kinds read')

text = '''\tenabled = true,
\tcap = 10,
\tclassCap = 8,
\tmaxPowers = 3,
\tseasons = {
\t\t[4] = {
\t\t\t{key = "x", kind = "element", target = "ice", bonus = 5, name = "X"},
\t\t\t{key = "y", kind = "spells", spells = {1, 2}, bonus = 7, name = "Y"},
\t\t},
\t},
'''
c = S.config(text)
check(c['enabled'] and c['seasons'][4][0]['target'] == 'ice' and c['seasons'][4][1]['spells'] == [1, 2], 'synthetic config')

check(S.underplayed_elements({'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5}) == {'a', 'b', 'c'}, 'lower half with the middle')
check(S.underplayed_elements({'a': 0, 'b': 0, 'c': 9, 'd': 9}) == {'a', 'b', 'c', 'd'}, 'ties at the cut join')
counts = S.element_counts()
check(set(counts) == set(S.ELEMENTS), 'counts per element')
check(counts['physical'] > counts['energy'], 'physical is played more than energy')

pw = [{'kind': 'element', 'target': 'fire', 'bonus': 6, 'spells': []}, {'kind': 'spells', 'target': None, 'spells': [9], 'bonus': 20}]
check(abs(S.factor_of(pw, 'fire', 9, 10) - 1.06 * 1.10) < 1e-9, 'factor multiplies and clamps to cap')
check(S.factor_of(pw, 'ice', 1, 10) == 1.0, 'no match')

check(S.problems() == [], 'the shipped season passes --check: %s' % S.problems())
strong = {'cap': 10, 'classCap': 8, 'maxPowers': 3, 'enabled': False,
          'seasons': {1: [{'key': 'p', 'kind': 'element', 'target': 'physical', 'bonus': 10, 'spells': []}]}}
bad = S.problems(strong)
check(any('not underplayed' in b for b in bad), 'a played element is refused')

if fails:
    for f in fails:
        print('FAIL ' + f)
    sys.exit(1)
print('season_powers_model_test: OK')
