#!/usr/bin/env python3
"""Tests of season_balance_report.py (O873 item 8): the rows reader, the shares, the bottom-up rules, the holdings read
without Lua (equal to tools/keystone_numbers.lua when luajit is there), the spells no rotation uses, the texts.
usage: python3 -I server/tools/season_balance_report_test.py"""
import json
import os
import subprocess
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import season_balance_report as S  # noqa: E402

fails = 0


def ok(cond, msg):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + msg)


ROWS = '\n'.join([
    'trend\t1765000000\t4\tksBulwark+ksCleavingArc\t60\t100\t600',
    'trend\t1765000000\t4\tarRampage\t30\t100\t300',
    'trend\t1765000000\t4\t\t4\t100\t40',
    'trend\t1765000000\t20\tksGraveCovenant+ksReapersToll\t90\t100\t900',
    'trend\tbad\trow',
    'div\t1765000000\t4\t100\t12\t600\t1\t4',
    'div\t1765000000\t0\t200\t30\t450\t3\t9',
    'other\t1\t2',
])

# ---- rows
rows = S.parse_rows(ROWS)
ok(rows['snapshot'] == 1765000000, 'the snapshot time')
ok(rows['trend'][4]['total'] == 100 and len(rows['trend'][4]['builds']) == 3, 'three Warrior line builds')
ok(rows['trend'][4]['builds'][2][0] == [], 'the no-keystone build has no flags')
ok(rows['div'][0]['total'] == 200 and rows['div'][4]['top'] == 600, 'diversity rows, the ladder is class 0')
ok(S.parse_rows('') == {'snapshot': 0, 'trend': {}, 'div': {}}, 'no rows')
ok(S.line_of(4) == ('Warrior', ['warrior', 'juggernaut', 'berserker']) and S.line_of(22)[0] == 'Necromancer',
   'a line by its base or by any class of it')
ok(S.line_of(999) == (None, []), 'an unknown class')

# ---- the SQL: read-only, both tables, the newest snapshot
q = S.sql()
ok('chaos_build_trends' in q and 'chaos_build_diversity' in q and 'MAX(`snapshot`)' in q, 'the SQL reads both tables')
ok(not any(w in q.upper() for w in ('INSERT', 'UPDATE', 'DELETE', 'DROP', 'NAME', 'ACCOUNT')), 'the SQL only reads counts')

# ---- holdings without Lua
holds = S.holdings()
ok(len(holds) == 21, '21 classes')
ok({'ksCleavingArc', 'ksBulwark'} <= holds['warrior'] and 'ksImmovable' in holds['juggernaut'], 'variants by keystone key')
ok('arOpenHand' not in holds['monk'] and 'ksArcaneEcho' in holds['mystic'], 'class lists')
lua = testskip.which('luajit', 'lua5.3')
if lua:
    out = subprocess.run([lua, 'tools/keystone_numbers.lua'], cwd=S.SERVER, check=True, capture_output=True,
                         text=True).stdout
    kh = {}
    for line in out.splitlines():
        f = line.split('\t')
        if f[0] == 'hold':
            kh.setdefault(f[1], set()).add(f[2])
    ok(kh == holds, 'the Python reader equals tools/keystone_numbers.lua')

# ---- shares and rules on a synthetic model
shares = S.keystone_shares(rows, holds)
ok(abs(shares['Warrior']['ksBulwark'] - 0.6) < 1e-9 and abs(shares['Warrior']['arRampage'] - 0.3) < 1e-9, 'shares')
ok(shares['Warrior']['arCascade'] == 0.0, 'a keystone in no listed build: 0')
ok(set(shares['Warrior']) == holds['warrior'] | holds['juggernaut'] | holds['berserker'], 'every keystone of the line')
ok(S.buff_for(0.90) == 20 and S.buff_for(0.97) == 15 and S.buff_for(1.05) == 10 and S.buff_for(None) == 10,
   'buff +20 / +15 / +10 by the model')
ok(S.buff_for(1.12) == 0, 'no buff for a keystone the model rates strong')
model = ({('warrior', 'ksBulwark'): 1.30, ('juggernaut', 'ksBulwark'): 1.30, ('warrior', 'ksCleavingArc'): 1.05,
          ('berserker', 'ksCleavingArc'): 1.05, ('warrior', 'arCascade'): 0.90},
         {'ksBulwark': 'data/scripts/chaos/passivetree_keystones.lua'})
res = S.analyse(rows, holds, model, {'Warrior': ['Bonebreaker']})
low = {(r['line'], r['keystone']): r for r in res['low']}
tops = {(r['line'], r['keystone']): r for r in res['tops']}
ok(low[('Warrior', 'arCascade')]['buff'] == 20, 'an unplayed keystone rated -10%: +20%')
ok(('Warrior', 'arRampage') not in low and ('Warrior', 'arRampage') not in tops, 'between 5% and 40%: nothing')
ok(tops[('Warrior', 'ksBulwark')]['cut'] is True, 'over 40% and above +25%: cut')
ok(tops[('Warrior', 'ksCleavingArc')]['cut'] is False, 'over 40% and under +25%: kept (the top rule)')
ok(tops[('Necromancer', 'ksGraveCovenant')]['model'] is None, 'no model row: unrated')
ok(res['total'] == 200 and res['diversity'][0]['line'] == 'Warrior', 'ladder total and diversity')

# ---- texts
en = S.text(res, 'en', notes=True)
pt = S.text(res, 'pt', notes=True)
ok('arCascade' in en and '+20%' in en and 'Bonebreaker' in en and 'over the 40% target' in en, 'English text')
ok('Sugestão' in pt and 'acima da meta de 40%' in pt and 'Rascunho das notas do patch' in pt, 'pt-BR text')
ok('mantida (a regra do topo)' in pt and 'Sugestão: -10%' in pt, 'pt-BR top rows')
ok('Retrato de 2025-12-06' in pt, 'the snapshot date')
nosnap = S.text(S.analyse(S.parse_rows(''), holds, model, {}), 'pt')
ok('Ainda não há retrato' in nosnap, 'no snapshot yet')
for lang in ('en', 'pt'):
    ok(set(S.WORDS[lang]) == set(S.WORDS['en']), 'the same words in %s' % lang)

# ---- the repository data
vals, src = S.keystone_model()
ok(len(vals) > 200 and src.get('arCinderSigil') == 'data/scripts/chaos/archetypes_config.lua', 'keystone_model.csv')
un = S.unused_spells()
ok(isinstance(un, dict) and all(isinstance(v, list) and v for v in un.values()), 'spells no rotation uses, per class')

# ---- the command line
env = dict(os.environ)
p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'season_balance_report.py'), 'report', '--json'],
                   input=ROWS, capture_output=True, text=True, env=env)
ok(p.returncode == 0 and json.loads(p.stdout)['ok'] is True, 'report --json')
p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'season_balance_report.py'), 'report', '--error', 'no-table',
                    '--json'], capture_output=True, text=True)
ok(p.returncode == 1 and json.loads(p.stdout) == {'ok': False, 'error': 'no-table'}, 'an error as JSON')
p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'season_balance_report.py'), 'report', '--error', 'x;rm'],
                   capture_output=True, text=True)
ok(p.returncode == 1 and 'database' in p.stdout, 'an unknown error code is "database"')
p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'season_balance_report.py')], capture_output=True, text=True)
ok(p.returncode == 2, 'no command: usage')

print('season_balance_report_test: %s' % ('%d failure(s)' % fails if fails else 'ok'))
sys.exit(1 if fails else 0)
