#!/usr/bin/env python3
"""Install the tree jewel items into a base server (O949; README "Tree jewels (O949)").

usage: python3 -I install_tree_jewels.py DATA_DIR [--dry-run]

Everything is read from server/data/scripts/chaos/tree_jewels_config.lua, the file the Lua side uses
(tree_jewels_core.lua): `firstItem`, `grades` ({name, minLevel}) and `kinds` ({key, name, stats, look}).
Item id = firstItem + (kind - 1) x grades + (grade - 1): 60401..60412, a Chipped and a Flawless jewel of every kind.

1. data/items/items.otb: per item a copy of the stock node `look` of its grade (a pair 113 gem icon of install step
   looticons2) with the new server id, pickupable and moveable; the client id stays the stock one, so the client needs
   no new sprite (no new art). The node work is install_craftlayer.py's (patch_otb, verify_otb: appended at the end of
   the root, the same bytes left alone, other bytes replaced, a server id of another client id stops the script, a
   missing stock node skips that item with a warning: the Lua side never drops it, tree_jewels.lua X.installed).
   items.otb.bak keeps the original the first time; the written file is parsed again and the nodes checked.
2. data/items/items.xml: the entries (article, name, plural, description with the stats, weight) between two marker
   comments before </items>, rewritten when the config changed. An id that already has an entry outside the block stops
   the script.

Idempotent: a second run changes nothing.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from install_gems import xml_escape  # noqa: E402
import install_craftlayer as L  # noqa: E402

SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'tree_jewels_config.lua')
XML_BEGIN = '\t<!-- Chaos tree jewels (server/tools/install_tree_jewels.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos tree jewels -->\n'
FIRST, LAST = 60401, 60499
# the words of the stats in the description (the tree's own names, passivetree_stats_config.lua)
STAT_WORDS = {
    'vitality': 'vitality', 'strength': 'strength', 'intelligence': 'intelligence', 'dexterity': 'dexterity',
    'spirit': 'spirit', 'absorbPhysical': '% physical damage reduction', 'absorbAllElements': '% elemental damage reduction',
    'incrementPhysical': '% physical damage', 'multiIncrement': '% damage of every element',
    'attackSpeed': '% attack speed', 'incrementHealth': '% healing',
}


def _table(text, start):
    """the text of the balanced {...} that opens at text[start]"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError('unbalanced table')


def stat_text(stats):
    parts = []
    for key, value in stats:
        word = STAT_WORDS.get(key, key)
        parts.append(('+%d%s' if word.startswith('%') else '+%d %s') % (value, word))
    return ', '.join(parts)


def read_config(path=CONFIG):
    """the jewel items: [{key, id, sourceId, name, plural, description, weight, kind}]"""
    text = open(path, encoding='utf-8').read()
    first = int(re.search(r'\bfirstItem\s*=\s*(\d+)', text).group(1))
    gpos = re.search(r'\bgrades\s*=\s*\{', text).end() - 1
    grades = re.findall(r'\{name = "(\w+)", minLevel = (\d+)\}', _table(text, gpos))
    kpos = re.search(r'\bkinds\s*=\s*\{', text).end() - 1
    kinds_text = _table(text, kpos)
    kinds = []
    for m in re.finditer(r'\{key = "(\w+)", name = "([^"]+)", stats = ', kinds_text):
        spos = m.end()
        stats_text = _table(kinds_text, spos)
        per_grade = [re.findall(r'(\w+) = (\d+)', g) for g in re.findall(r'\{([^{}]*)\}', stats_text[1:-1])]
        rest = kinds_text[spos + len(stats_text):]
        look = [int(x) for x in re.search(r'look = \{([\d, ]+)\}', rest).group(1).split(',')]
        kinds.append((m.group(1), m.group(2), per_grade, look))
    assert len(grades) == 2 and len(kinds) >= 1, 'tree_jewels_config.lua: grades or kinds missing'
    out = []
    for ki, (key, name, per_grade, look) in enumerate(kinds):
        assert len(per_grade) == len(grades) and len(look) == len(grades), 'tree_jewels_config.lua: %s per grade' % key
        for gi, (grade, min_level) in enumerate(grades):
            stats = [(k, int(v)) for k, v in per_grade[gi]]
            out.append({'key': '%s_%d' % (key, gi + 1), 'kind': 'jewel', 'id': first + ki * len(grades) + gi,
                        'sourceId': look[gi], 'name': '%s %s' % (grade.lower(), name.lower()),
                        'plural': '%s %ss' % (grade.lower(), name.lower()), 'weight': 50,
                        'description': ('A tree jewel: %s. Set it in an allocated jewel socket of the passive tree '
                                        '(right-click the socket). It drops from monsters of level %d or more.'
                                        % (stat_text(stats), int(min_level)))})
    ids = [t['id'] for t in out]
    assert len(set(ids)) == len(ids), 'tree_jewels_config.lua: item ids must differ'
    assert all(FIRST <= i <= LAST for i in ids), 'tree_jewels_config.lua: ids outside %d..%d' % (FIRST, LAST)
    return out


def xml_block(items):
    body = ''
    for cfg in items:
        body += ('\t<item id="%d" article="a" name="%s" plural="%s">\n'
                 '\t\t<attribute key="description" value="%s" />\n'
                 '\t\t<attribute key="weight" value="%d" />\n'
                 '\t</item>\n' % (cfg['id'], xml_escape(cfg['name']), xml_escape(cfg['plural']),
                                  xml_escape(cfg['description']), cfg['weight']))
    return XML_BEGIN + body + XML_END


def patch_xml(text, items):
    block = xml_block(items)
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: tree jewels start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for cfg in items:
        sid = cfg['id']
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the tree jewels block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: tree jewels block up to date'
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: tree jewels block rewritten'
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: tree jewels block added (%d items)' % len(items)


def run(data_dir, dry=False, items=None):
    items = items or read_config()
    otb = os.path.join(data_dir, 'items', 'items.otb')
    xml = os.path.join(data_dir, 'items', 'items.xml')
    if not os.path.exists(otb) or not os.path.exists(xml):
        print('items.otb / items.xml not found in', os.path.join(data_dir, 'items'))
        return 1
    raw = open(otb, 'rb').read()
    new, notes, wanted, skipped = L.patch_otb(raw, items)
    n = L.verify_otb(new, items, wanted)
    for note in notes:
        print(note.replace('never drops', 'never drops a jewel'))
    print('items.otb: verified (%d item nodes; tree jewels %d items, %d skipped)' % (n, len(wanted), len(skipped)))
    kept = [t for t in items if t['id'] not in skipped]
    text = open(xml, encoding='utf-8', errors='surrogateescape').read()
    new_text, xnote = patch_xml(text, kept)
    print(xnote)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            open(otb + '.bak', 'wb').write(raw)
        open(otb, 'wb').write(new)
    if new_text != text:
        open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new_text)
    return 0


def main():
    args = sys.argv[1:]
    dry = '--dry-run' in args
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    return run(args[0], dry)


if __name__ == '__main__':
    sys.exit(main())
