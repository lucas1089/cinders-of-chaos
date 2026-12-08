#!/usr/bin/env python3
"""Install the boss trophy items into a base server (O932; README "Boss trophies (O932)").

usage: python3 -I install_trophies.py DATA_DIR [--dry-run]

Everything is read from server/data/scripts/chaos/trophies_config.lua, the file the Lua side uses (trophies_core.lua):
`firstItem`, `grades` and `bosses` ({key, stat, boss, stockId}). Item id = firstItem + (boss - 1) x grades + (grade - 1):
60301..60342, a Bronze, a Silver and a Gold trophy of every boss of the hideout's trophy decorations.

1. data/items/items.otb: per item a copy of the stock node `stockId` (the decoration's own look: a statue, a crystal or a
   head on the wall) with the new server id, pickupable and moveable; the client id stays the stock one, so the client
   needs no new sprite (no new art). The three grades share the look; the name tells them apart. The node work is
   install_craftlayer.py's (patch_otb, verify_otb: appended at the end of the root, the same bytes left alone, other bytes
   replaced, a server id of another client id stops the script, a missing stock node skips that item with a warning).
   items.otb.bak keeps the original the first time; the written file is parsed again and the nodes checked.
2. data/items/items.xml: the entries (article, name, plural, description, weight) between two marker comments before
   </items>, rewritten when the config changed. An id that already has an entry outside the block stops the script.

Idempotent: a second run changes nothing.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from install_gems import scan, xml_escape  # noqa: E402
import install_craftlayer as L  # noqa: E402

SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'trophies_config.lua')
XML_BEGIN = '\t<!-- Chaos boss trophies (server/tools/install_trophies.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos boss trophies -->\n'
DESCRIPTION = {
    1: 'A boss trophy. Three Bronze trophies of one boss and gold make a Silver one in the Trophies tab of the hideout; '
       'given to the hideout, its decoration shows the grade.',
    2: 'A boss trophy. Three Silver trophies of one boss and gold make a Gold one in the Trophies tab of the hideout; '
       'given to the hideout, its decoration shows the grade.',
    3: 'A boss trophy of the highest grade. Given to the hideout, its decoration shows it in gold.',
}


def read_config(path=CONFIG):
    """the trophy items: [{key, id, sourceId, name, plural, description, weight, kind}]"""
    text = open(path, encoding='utf-8').read()
    first = int(re.search(r'\bfirstItem\s*=\s*(\d+)', text).group(1))
    grades = re.findall(r'"(\w+)"', re.search(r'\bgrades\s*=\s*\{([^}]*)\}', text).group(1))
    bosses = re.findall(r'\{key = "(\w+)", stat = "(\w+)", boss = "([^"]+)", stockId = (\d+)\}', text)
    assert len(grades) == 3 and len(bosses) >= 1, 'trophies_config.lua: grades or bosses missing'
    out = []
    for bi, (key, _stat, boss, stock) in enumerate(bosses):
        for gi, grade in enumerate(grades):
            out.append({'key': '%s_%d' % (key, gi + 1), 'kind': 'trophy', 'id': first + bi * len(grades) + gi,
                        'sourceId': int(stock), 'name': '%s trophy of %s' % (grade.lower(), boss),
                        'plural': '%s trophies of %s' % (grade.lower(), boss), 'weight': 2000,
                        'description': DESCRIPTION[gi + 1]})
    ids = [t['id'] for t in out]
    assert len(set(ids)) == len(ids), 'trophies_config.lua: item ids must differ'
    assert all(60301 <= i <= 60399 for i in ids), 'trophies_config.lua: ids outside 60301..60399'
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
            raise SystemExit('items.xml: boss trophies start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for cfg in items:
        sid = cfg['id']
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the boss trophies block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: boss trophies block up to date'
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: boss trophies block rewritten'
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: boss trophies block added (%d items)' % len(items)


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
        print(note.replace('never drops', 'never drops a trophy'))
    print('items.otb: verified (%d item nodes; boss trophies %d items, %d skipped)' % (n, len(wanted), len(skipped)))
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
