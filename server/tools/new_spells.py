#!/usr/bin/env python3
"""The reservation of the new spells of every class (O982, docs/NOVAS_MAGIAS.md), read from
server/data/scripts/chaos/new_spells_config.lua for the Python tools: the id block of each class, the slot of an id, the cooldown
rungs, the levels, the art blocks of each line. One source: the Lua file; this module only reads it (its one-line rows).

  python3 -I server/tools/new_spells.py            prints the blocks
  python3 -I server/tools/new_spells.py --check    exits 1 when the file breaks a rule of the reservation (blocks inside 256-444,
                                                   no overlap, 9 a class, the effect and missile blocks in order and apart)
Used by tools/ci/check_attack_counts.py, rotation_sim.py --ladder, patch_spell_cap_test.py, register_spells.py and
client/tools/sprites/gen_new_spell_fx.py.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'new_spells_config.lua')

_CLASS = re.compile(r'^\s*\["([^"]+)"\]\s*=\s*\{first = (\d+), line = "([^"]+)", tier = "(start|advanced)", voc = (\d+)\},\s*$', re.M)
_LINE = re.compile(r'^\s*\["([^"]+)"\]\s*=\s*\{lot = (\d+), key = "([a-z]+)", fx = \{(\d+), (\d+)\}, missiles = \{(\d+), (\d+)\}, '
                   r'shift = "([a-z]+)"\},\s*$', re.M)
_NUM = r'C\.%s = (\d+)'


def _num(text, name):
    m = re.search(_NUM % name, text)
    if not m:
        raise ValueError('new_spells_config.lua: no C.%s' % name)
    return int(m.group(1))


def _table(text, name):
    """C.NAME = {k = v, ...} on one line -> dict (numbers)"""
    m = re.search(r'C\.%s = \{([^\n]*)\}' % name, text)
    if not m:
        raise ValueError('new_spells_config.lua: no C.%s' % name)
    return {k: int(v) for k, v in re.findall(r'(\w+) = (\d+)', m.group(1))}


def load(path=CONFIG):
    text = open(path, encoding='utf-8').read()
    slots = re.search(r'C\.SLOTS = \{([^}]*)\}', text)
    levels = {}
    for tier in ('start', 'advanced'):
        m = re.search(r'^\s*%s = \{([^}]*)\},?\s*$' % tier, text, re.M)
        levels[tier] = {k: int(v) for k, v in re.findall(r'(\w+) = (\d+)', m.group(1))}
    cfg = {
        'first_id': _num(text, 'FIRST_ID'), 'last_id': _num(text, 'LAST_ID'), 'per_class': _num(text, 'PER_CLASS'),
        'slots': re.findall(r'"([^"]+)"', slots.group(1)),
        'rungs': _table(text, 'RUNGS'), 'levels': levels,
        'pair': _num(text, 'PAIR'), 'fx_before': _num(text, 'FX_BEFORE'), 'missiles_before': _num(text, 'MISSILES_BEFORE'),
        'sub_base': _num(text, 'SUB_BASE'),
        'classes': {}, 'lines': {},
    }
    for name, first, line, tier, voc in _CLASS.findall(text):
        cfg['classes'][name] = {'first': int(first), 'line': line, 'tier': tier, 'voc': int(voc)}
    for name, lot, key, f0, f1, m0, m1, shift in _LINE.findall(text):
        cfg['lines'][name] = {'lot': int(lot), 'key': key, 'fx': (int(f0), int(f1)), 'missiles': (int(m0), int(m1)), 'shift': shift}
    order = re.search(r'C\.LINE_ORDER = \{([^}]*)\}', text)
    cfg['line_order'] = re.findall(r'"([^"]+)"', order.group(1))
    return cfg


CFG = load()

# the spec rows of a line lot's config (data/scripts/chaos/new_spells_<key>_config.lua): one row a spell, opened on one line as
# `["<spell key>"] = {id = <id>, ...`; the rest of the row is free
_SPEC = re.compile(r'^\s*\["(\w+)"\]\s*=\s*\{id = (\d+),', re.M)


def line_config(line, cfg=None):
    cfg = cfg or CFG
    return os.path.join(os.path.dirname(CONFIG), 'new_spells_%s_config.lua' % cfg['lines'][line]['key'])


def specs(cfg=None):
    """{spell key: id} of every line config present (none before the lots)"""
    cfg = cfg or CFG
    out = {}
    for line in cfg['line_order']:
        path = line_config(line, cfg)
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as f:
                text = f.read()
            for k, i in _SPEC.findall(text):
                out[k] = int(i)
    return out


def bar_keys(cfg=None):
    """the buff bar keys (and "buff:<name>" icons) the new spells add to chaos_buffs.lua: "ns_<key>" of every buff and aura"""
    return {'ns_' + k for k, i in specs(cfg).items() if class_of(i, cfg or CFG)[1] in ('buff', 'aura')}


def class_of(spell_id, cfg=CFG):
    """(class name, slot) of a spell id of the reserved blocks, else (None, None)"""
    try:
        i = int(spell_id)
    except (TypeError, ValueError):
        return None, None
    for name, c in cfg['classes'].items():
        if c['first'] <= i < c['first'] + cfg['per_class']:
            return name, cfg['slots'][i - c['first']]
    return None, None


def is_new(spell_id, cfg=CFG):
    return class_of(spell_id, cfg)[0] is not None


def id_of(cls, slot, cfg=CFG):
    return cfg['classes'][cls]['first'] + cfg['slots'].index(slot)


def block(cls, cfg=CFG):
    first = cfg['classes'][cls]['first']
    return range(first, first + cfg['per_class'])


def start_of(cls, cfg=CFG):
    """the starting class of a class (itself for a starting class)"""
    return cfg['classes'][cls]['line']


def disabled_lines():
    """Release selection shared by server installation and client assembly."""
    with open(os.path.join(HERE, 'disabled_spell_lines.txt'), encoding='utf-8') as f:
        keys = {row.partition('#')[0].strip() for row in f} - {''}
    unknown = keys - {line['key'] for line in CFG['lines'].values()}
    if unknown:
        raise ValueError('disabled_spell_lines.txt: unknown lines: ' + ', '.join(sorted(unknown)))
    return keys


def disabled_ids(keys):
    return {sid for cls in CFG['classes'] if CFG['lines'][start_of(cls)]['key'] in keys for sid in block(cls)}


def server_filters(keys):
    """Overwrite old revscripts too. The engine loads them independently of the registry."""
    filters = {}
    for key in keys:
        hook = 'necro' if key == 'necromancer' else key
        for suffix in (key + '_config', hook):
            filters['scripts/chaos/new_spells_%s.lua' % suffix] = lambda text: '-- O982: disabled for this release\n'
    if keys:
        ids = {str(i) for i in disabled_ids(keys)}

        def filter_table(text):
            return ''.join(row for row in text.splitlines(True) if row.partition(',')[0] not in ids)

        filters['spells/forms.csv'] = filters['spells/awakened.csv'] = filter_table
    return filters


def level_of(spell_id, cfg=CFG):
    cls, slot = class_of(spell_id, cfg)
    return cfg['levels'][cfg['classes'][cls]['tier']][slot] if cls else None


def rung_of(spell_id, cfg=CFG):
    """the fixed cooldown (ms) of a new attack id, None for the other slots and the old spells"""
    _, slot = class_of(spell_id, cfg)
    return cfg['rungs'].get(slot) if slot else None


def is_ultimate(spell_id, cfg=CFG):
    return class_of(spell_id, cfg)[1] == 'A5'


def problems(cfg=CFG):
    bad = []
    if len(cfg['slots']) != cfg['per_class']:
        bad.append('%d slots, %d spells a class' % (len(cfg['slots']), cfg['per_class']))
    if len(cfg['classes']) != 21:
        bad.append('%d classes, 21 expected' % len(cfg['classes']))
    ids = []
    for name, c in cfg['classes'].items():
        ids.extend(block(name, cfg))
        if c['line'] not in cfg['lines']:
            bad.append('%s: line %s has no row' % (name, c['line']))
        if c['tier'] == 'start' and c['line'] != name:
            bad.append('%s: a starting class is its own line' % name)
    if sorted(ids) != list(range(cfg['first_id'], cfg['last_id'] + 1)):
        bad.append('the class blocks do not tile %d-%d once each' % (cfg['first_id'], cfg['last_id']))
    if cfg['first_id'] <= 255:
        bad.append('the blocks start at %d, a one-byte id' % cfg['first_id'])
    fx_next, mi_next = cfg['fx_before'] + 1, cfg['missiles_before'] + 1
    for line in cfg['line_order']:
        r = cfg['lines'][line]
        if r['fx'][0] != fx_next or r['fx'][1] < r['fx'][0]:
            bad.append('%s: effect block %s does not follow %d' % (line, r['fx'], fx_next - 1))
        if r['missiles'][0] != mi_next or r['missiles'][1] < r['missiles'][0]:
            bad.append('%s: missile block %s does not follow %d' % (line, r['missiles'], mi_next - 1))
        fx_next, mi_next = r['fx'][1] + 1, r['missiles'][1] + 1
    if set(cfg['rungs']) != {'A1', 'A2', 'A3', 'A4', 'A5'}:
        bad.append('rungs for %s, A1-A5 expected' % sorted(cfg['rungs']))
    return bad


def main(argv):
    if '--check' in argv:
        bad = problems()
        for b in bad:
            print('FAIL', b)
        if bad:
            return 1
        print('new_spells: %d classes, ids %d-%d, effects %d-%d, missiles %d-%d, pair %d' % (
            len(CFG['classes']), CFG['first_id'], CFG['last_id'], CFG['fx_before'] + 1,
            CFG['lines'][CFG['line_order'][-1]]['fx'][1], CFG['missiles_before'] + 1,
            CFG['lines'][CFG['line_order'][-1]]['missiles'][1], CFG['pair']))
        return 0
    for name, c in CFG['classes'].items():
        print('%-13s %-12s %-8s %d-%d' % (name, c['line'], c['tier'], c['first'], c['first'] + CFG['per_class'] - 1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
