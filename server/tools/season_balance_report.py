#!/usr/bin/env python3
"""Bottom-up season balance of builds (O873 item 8; server/README.md "Build diversity (O873)"): chaos-ctl.sh season-builds.

The season patch lifts what nobody plays instead of cutting what everyone plays. This report lists:
  keystones  per class line, the share of the line's characters whose build holds each keystone the line may hold (the
             newest daily snapshot of chaos_build_trends, build_trends.lua: the most played keystone builds of every line).
             A keystone under `low` (5%) is a buff candidate: +10% to +20% of its gain, more where the keystone viability
             model (data/spells/keystone_model.csv, tools/keystone_model.py) already rates it low. A keystone over `top`
             (40% of the line) is touched only when the model rates it above +25%; otherwise it is kept (the top rule).
  spells     per class, the attack spells no named rotation uses (data/spells/rotation_named.csv: best, default,
             single, pack, alt, alt2 at levels 500 and 1000), utility spells of spell_viability.csv apart: +10% to +20%
             (spell_factor_config.lua bySpell, held by rotation_sim.py --spells --check and class_dps_model.py).
  diversity  per line the builds played and the share of the most played one (chaos_build_diversity, target under 40%).
Counts and shares only: no name, account or id is read.

  season_balance_report.py sql                        the SELECT script (one mysql call, rows tagged)
  season_balance_report.py report [--pt] [--json] [--notes] < rows      the report (--notes: a patch notes draft too)
  season_balance_report.py report --error CODE        {"ok": false, "error": CODE} (--json) or the text of the error
Run with python3 -I. Reads only the repository and the rows on stdin; writes nothing.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)

PASSIVE_DATA = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'passivetree_data.lua')
KEYSTONE_CSV = os.path.join(SERVER, 'data', 'spells', 'keystone_model.csv')
NAMED_CSV = os.path.join(SERVER, 'data', 'spells', 'rotation_named.csv')
VIABILITY_CSV = os.path.join(SERVER, 'data', 'spells', 'spell_viability.csv')

LOW = 0.05          # a build under 5% of its line is a buff candidate (the plan of O873)
TOP = 0.40          # the most played build of a line should stay under 40% (the target of O873)
TOP_RULE = 1.25     # the top is touched only above +25% (keystone_balance_config.lua topRule)
BUFF = (0.10, 0.20)  # the buff band of the season patch
LEVELS = (500, 1000)
ROTATIONS = ('best', 'default', 'single', 'pack', 'alt', 'alt2')

# class lines: the base vocation id that build_trends.lua keeps (class_base), the line name, its three class keys
LINES = [
    (4, 'Warrior', ['warrior', 'juggernaut', 'berserker']),
    (3, 'Ranger', ['ranger', 'deadeye', 'beastmaster']),
    (1, 'Mystic', ['mystic', 'elementalist', 'illusionist']),
    (11, 'Thief', ['thief', 'ninja', 'samurai']),
    (17, 'Monk', ['monk', 'shadowfist', 'ironsage']),
    (20, 'Necromancer', ['necromancer', 'lich', 'bonelord']),
    (23, 'Templar', ['templar', 'inquisitor', 'sentinel']),
]
VOC = {4: 'warrior', 8: 'juggernaut', 14: 'berserker', 3: 'ranger', 7: 'deadeye', 15: 'beastmaster', 1: 'mystic',
       5: 'elementalist', 10: 'illusionist', 11: 'thief', 12: 'ninja', 13: 'samurai', 17: 'monk', 18: 'shadowfist',
       19: 'ironsage', 20: 'necromancer', 21: 'lich', 22: 'bonelord', 23: 'templar', 24: 'inquisitor', 25: 'sentinel'}
VARIANT = {'warrior': 'knight', 'ranger': 'paladin', 'mystic': 'sorcerer', 'elementalist': 'sorcerer'}
NAMES = {'bonelord': 'Bone Lord', 'ironsage': 'Iron Sage'}

WORDS = {
    'en': {
        'title': 'Season balance of builds (bottom-up)',
        'snapshot': 'Snapshot of %s: %d characters counted (level 100+, active in the last 7 days).',
        'nosnap': 'No build snapshot yet (build_trends.lua writes one a day): the keystone part is empty.',
        'rule': 'Rule: buff what is under %d%% of its line by %d-%d%%; touch the top only above +%d%% in the model.',
        'keystones': 'Keystones under %d%% of their line',
        'krow': '- %s, %s: %s of the line; model %s. Suggestion: +%d%% to its gain (%s)',
        'knone': '- none',
        'tops': 'Most played keystones (over %d%% of the line)',
        'top_cut': '- %s, %s: %s of the line; model %s, above +%d%%. Suggestion: -10%% (%s)',
        'top_keep': '- %s, %s: %s of the line; model %s, under +%d%%: kept (the top rule)',
        'spells': 'Attack spells no rotation uses (suggestion: +15% each in spell_factor_config.lua bySpell, inside 10-20%, '
                  'held by rotation_sim.py --spells --check)',
        'srow': '- %s: %s',
        'kstrong': '- %s, %s: %s of the line; model %s, already strong: no buff, look at why it is not taken (tooltip, path)',
        'diversity': 'Diversity per line',
        'drow': '- %s: %d builds for %d characters, the most played %s; %d builds make half, %d make 80%%%s',
        'over': ' (over the %d%% target)',
        'notes': 'Patch notes draft',
        'nrow_k': '- %s: %s is stronger (+%d%%).',
        'nrow_s': '- %s: %s hit harder (+15%%).',
        'nmodel': 'unrated',
        'error': {'no-table': 'no build snapshot table yet: the server creates it at startup (build_trends.lua)',
                  'database': 'the database did not answer'},
    },
    'pt': {
        'title': 'Equilíbrio de builds da temporada (de baixo para cima)',
        'snapshot': 'Retrato de %s: %d personagens contados (nível 100+, ativos nos últimos 7 dias).',
        'nosnap': 'Ainda não há retrato das builds (o build_trends.lua grava um por dia): a parte de keystones fica vazia.',
        'rule': 'Regra: fortalecer o que está abaixo de %d%% da linha em %d-%d%%; mexer no topo só acima de +%d%% no modelo.',
        'keystones': 'Keystones abaixo de %d%% da linha',
        'krow': '- %s, %s: %s da linha; modelo %s. Sugestão: +%d%% no ganho (%s)',
        'knone': '- nenhuma',
        'tops': 'Keystones mais jogadas (acima de %d%% da linha)',
        'top_cut': '- %s, %s: %s da linha; modelo %s, acima de +%d%%. Sugestão: -10%% (%s)',
        'top_keep': '- %s, %s: %s da linha; modelo %s, abaixo de +%d%%: mantida (a regra do topo)',
        'spells': 'Magias de ataque que nenhuma rotação usa (sugestão: +15% cada no spell_factor_config.lua bySpell, dentro de '
                  '10-20%, conferido pelo rotation_sim.py --spells --check)',
        'srow': '- %s: %s',
        'kstrong': '- %s, %s: %s da linha; modelo %s, já forte: sem reforço, ver por que não é escolhida (texto, caminho)',
        'diversity': 'Diversidade por linha',
        'drow': '- %s: %d builds para %d personagens, a mais jogada %s; %d builds fazem metade, %d fazem 80%%%s',
        'over': ' (acima da meta de %d%%)',
        'notes': 'Rascunho das notas do patch',
        'nrow_k': '- %s: %s ficou mais forte (+%d%%).',
        'nrow_s': '- %s: %s bate mais forte (+15%%).',
        'nmodel': 'sem nota',
        'error': {'no-table': 'ainda não existe a tabela do retrato das builds: o servidor a cria ao iniciar (build_trends.lua)',
                  'database': 'o banco de dados não respondeu'},
    },
}


def name(key):
    return NAMES.get(key, key.capitalize())


# ------------------------------------------------------------------------------------------------ repository data
def _braces(text, start):
    """the index just past the brace block that opens at text[start] == '{'"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError('unbalanced braces')


def _field(body, key):
    """the brace block of `key={...}` at the top level of a node body, or None"""
    depth, i = 0, 0
    while i < len(body):
        ch = body[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif depth == 0 and body.startswith(key + '={', i) and (i == 0 or body[i - 1] in ',{'):
            j = i + len(key) + 1
            return body[j + 1:_braces(body, j) - 1]
        i += 1
    return None


def _top_items(block):
    """{key: inner text} of `key={...}` entries and set of bare `key=1` / `key=true` names at the top level"""
    out, depth, i = {}, 0, 0
    while i < len(block):
        if block[i] in ' ,':
            i += 1
            continue
        j = block.index('=', i)
        key = block[i:j]
        if block[j + 1] == '{':
            end = _braces(block, j + 1)
            out[key] = block[j + 2:end - 1]
            i = end
        else:
            end = block.find(',', j)
            end = len(block) if end < 0 else end
            out[key] = block[j + 1:end]
            i = end
    del depth
    return out


def holdings(path=PASSIVE_DATA):
    """{class key: set(keystone flags)} read from passivetree_data.lua without Lua (the VPS has none): the same rule as
    tools/keystone_numbers.lua (a node's class list `c`, the variant of the class's keystone key, else its own stats)"""
    text = open(path, encoding='utf-8').read()
    nodes = []
    for line in text.splitlines():
        if line.startswith('[') and ']={' in line:
            body = line[line.index(']={') + 3:line.rstrip().rstrip(',').rindex('}')]
            s = _field(body, 's')
            v = _field(body, 'v')
            c = _field(body, 'c')
            nodes.append((_top_items(s) if s else None, _top_items(v) if v else None,
                          set(_top_items(c)) if c is not None else None))
    out = {}
    for cls in VOC.values():
        vkey = VARIANT.get(cls, cls)
        got = set()
        for s, v, c in nodes:
            if c is not None and cls not in c:
                continue
            stats = _top_items(v[vkey]) if v and vkey in v else s
            for key in (stats or {}):
                if len(key) > 2 and key[:2] in ('ks', 'ar') and key[2].isupper():
                    got.add(key)
        out[cls] = got
    return out


def keystone_model(path=KEYSTONE_CSV):
    """({(class, flag): value at level 1000}, {flag: config file})"""
    vals, src = {}, {}
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if int(r['level']) == max(LEVELS):
                vals[(r['class'], r['keystone'])] = float(r['value'])
            src[r['keystone']] = r['config']
    return vals, src


def unused_spells(named=NAMED_CSV, viability=VIABILITY_CSV):
    """{class name: [spell names]} of the attack spells (up to level 1000, no ultimate, no utility row of
    spell_viability.csv) that no named rotation of the class uses at levels 500 and 1000"""
    import rotation_sim as R
    used = {}
    with open(named, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if int(r['level']) in LEVELS and r['rotation'] in ROTATIONS:
                used.setdefault(r['class'], set()).update(x for x in r['spells'].split(';') if x)
    utility = {}
    with open(viability, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            utility.setdefault(r['words'], set()).add(r['class'])
    spells, _ = R.load_all()
    out = {}
    for cls in sorted(used):
        names = []
        for s in R.class_spells(spells, cls, max(LEVELS)):
            u = utility.get(s['words'], set())
            if s.get('ultimate') or '*' in u or cls in u:
                continue
            if s['name'] not in used[cls] and s['name'] not in names:
                names.append(s['name'])
        if names:
            out[cls] = sorted(names)
    return out


# ------------------------------------------------------------------------------------------------ rows and the report
def sql():
    """one mysql script, every row tagged (mysql -N -B: tab separated)"""
    return ('SELECT \'trend\', `snapshot`, `class_base`, `signature`, `count`, `total`, `share` FROM `chaos_build_trends` '
            'WHERE `snapshot` = (SELECT MAX(`snapshot`) FROM `chaos_build_trends`);\n'
            'SELECT \'div\', `snapshot`, `class_base`, `total`, `builds`, `top_share`, `n50`, `n80` FROM `chaos_build_diversity` '
            'WHERE `snapshot` = (SELECT MAX(`snapshot`) FROM `chaos_build_diversity`);\n')


def parse_rows(text):
    """{'snapshot': int, 'trend': {base: {'total': n, 'builds': [(flags, count, share)]}}, 'div': {base: {...}}}"""
    out = {'snapshot': 0, 'trend': {}, 'div': {}}
    for line in text.splitlines():
        f = line.rstrip('\r').split('\t')
        try:
            if f[0] == 'trend' and len(f) >= 7:
                base, total = int(f[2]), int(f[5])
                flags = [x for x in f[3].split('+') if x and x != 'NULL']
                t = out['trend'].setdefault(base, {'total': total, 'builds': []})
                t['total'] = max(t['total'], total)
                t['builds'].append((flags, int(f[4]), int(f[6])))
                out['snapshot'] = max(out['snapshot'], int(f[1]))
            elif f[0] == 'div' and len(f) >= 8:
                out['div'][int(f[2])] = {'total': int(f[3]), 'builds': int(f[4]), 'top': int(f[5]), 'n50': int(f[6]),
                                         'n80': int(f[7])}
                out['snapshot'] = max(out['snapshot'], int(f[1]))
        except ValueError:
            continue
    return out


def line_of(base):
    """(line name, class keys) of a class_base (a line's base vocation, or any class of it)"""
    cls = VOC.get(base)
    for lid, lname, keys in LINES:
        if base == lid or cls in keys:
            return lname, keys
    return None, []


def keystone_shares(rows, holds):
    """{line name: {flag: share 0..1}} for every keystone the line may hold (0 when no listed build holds it)"""
    out = {}
    for base, t in rows['trend'].items():
        lname, keys = line_of(base)
        if not lname or not t['total']:
            continue
        flags = set()
        for k in keys:
            flags |= holds.get(k, set())
        share = {fl: 0.0 for fl in flags}
        for fls, count, _ in t['builds']:
            for fl in fls:
                if fl in share:
                    share[fl] += count / float(t['total'])
        out[lname] = share
    return out


def line_value(model, keys, flag):
    """the keystone model's mean value over the line's classes that hold it (None when none is rated)"""
    vals = [model[(k, flag)] for k in keys if (k, flag) in model]
    return sum(vals) / len(vals) if vals else None


STRONG = 1.10     # the keystone model's band top (keystone_balance_config.lua band.high): no buff from there on


def buff_for(value):
    """the suggested buff of an underplayed keystone: +20% when the model rates it at -5% or lower, +15% under 0, +10% up to
    the band top, 0 (no buff: it is strong already, the reason it is not taken is elsewhere) from +10% on"""
    if value is not None and value >= STRONG:
        return 0
    if value is not None and value <= 0.95:
        return 20
    if value is not None and value < 1.0:
        return 15
    return 10


def analyse(rows, holds=None, model=None, unused=None):
    holds = holds if holds is not None else holdings()
    vals, src = model if model is not None else keystone_model()
    unused = unused if unused is not None else unused_spells()
    shares = keystone_shares(rows, holds)
    low, tops = [], []
    for lid, lname, keys in LINES:
        for flag, sh in sorted(shares.get(lname, {}).items()):
            v = line_value(vals, keys, flag)
            item = {'line': lname, 'keystone': flag, 'share': round(sh, 4), 'model': None if v is None else round(v, 3),
                    'config': src.get(flag, '')}
            if sh < LOW:
                item['buff'] = buff_for(v)
                low.append(item)
            elif sh > TOP:
                item['cut'] = v is not None and v > TOP_RULE
                tops.append(item)
    div = []
    for lid, lname, keys in LINES:
        d = rows['div'].get(lid)
        if d:
            div.append(dict(d, line=lname))
    lad = rows['div'].get(0)
    return {'snapshot': rows['snapshot'], 'total': lad['total'] if lad else sum(t['total'] for t in rows['trend'].values()),
            'low': low, 'tops': tops, 'spells': unused, 'diversity': div}


def pct(x):
    return '%d%%' % round(100 * x)


def mpct(v, w):
    return w['nmodel'] if v is None else '%+d%%' % round(100 * (v - 1))


def text(res, lang='en', notes=False):
    import time
    w = WORDS[lang]
    out = ['# ' + w['title'], '']
    if res['snapshot']:
        out.append(w['snapshot'] % (time.strftime('%Y-%m-%d', time.gmtime(res['snapshot'])), res['total']))
    else:
        out.append(w['nosnap'])
    out.append(w['rule'] % (round(100 * LOW), BUFF[0] * 100, BUFF[1] * 100, round(100 * (TOP_RULE - 1))))
    out += ['', '## ' + w['keystones'] % round(100 * LOW)]
    for r in res['low']:
        if r['buff']:
            out.append(w['krow'] % (r['line'], r['keystone'], pct(r['share']), mpct(r['model'], w), r['buff'], r['config']))
        else:
            out.append(w['kstrong'] % (r['line'], r['keystone'], pct(r['share']), mpct(r['model'], w)))
    if not res['low']:
        out.append(w['knone'])
    out += ['', '## ' + w['tops'] % round(100 * TOP)]
    for r in res['tops']:
        if r['cut']:
            out.append(w['top_cut'] % (r['line'], r['keystone'], pct(r['share']), mpct(r['model'], w),
                                       round(100 * (TOP_RULE - 1)), r['config']))
        else:
            out.append(w['top_keep'] % (r['line'], r['keystone'], pct(r['share']), mpct(r['model'], w),
                                        round(100 * (TOP_RULE - 1))))
    if not res['tops']:
        out.append(w['knone'])
    out += ['', '## ' + w['spells']]
    for cls, names in sorted(res['spells'].items()):
        out.append(w['srow'] % (cls, ', '.join(names)))
    if not res['spells']:
        out.append(w['knone'])
    out += ['', '## ' + w['diversity']]
    for d in res['diversity']:
        over = w['over'] % round(100 * TOP) if d['top'] > 1000 * TOP else ''
        out.append(w['drow'] % (d['line'], d['builds'], d['total'], pct(d['top'] / 1000.0), d['n50'], d['n80'], over))
    if not res['diversity']:
        out.append(w['knone'])
    if notes:
        out += ['', '## ' + w['notes']]
        for r in res['low']:
            if r['buff']:
                out.append(w['nrow_k'] % (r['line'], r['keystone'], r['buff']))
        for cls, names in sorted(res['spells'].items()):
            out.append(w['nrow_s'] % (cls, ', '.join(names)))
    return '\n'.join(out) + '\n'


def main(argv):
    if not argv or argv[0] not in ('sql', 'report'):
        print(__doc__)
        return 2
    if argv[0] == 'sql':
        sys.stdout.write(sql())
        return 0
    lang = 'pt' if '--pt' in argv else 'en'
    if '--error' in argv:
        code = argv[argv.index('--error') + 1] if argv.index('--error') + 1 < len(argv) else 'database'
        code = code if code in WORDS['en']['error'] else 'database'
        if '--json' in argv:
            print(json.dumps({'ok': False, 'error': code}))
        else:
            print('season-builds: %s: %s' % (code, WORDS[lang]['error'][code]))
        return 1
    res = analyse(parse_rows(sys.stdin.read()))
    if '--json' in argv:
        print(json.dumps(dict(res, ok=True), sort_keys=True))
    else:
        sys.stdout.write(text(res, lang, '--notes' in argv))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
