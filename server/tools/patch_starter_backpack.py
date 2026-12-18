#!/usr/bin/env python3
"""Starter backpack capacity in items.xml (idempotent): sets containerSize of newplayer_config.lua common.backpackId.

usage: python3 -I patch_starter_backpack.py DATA_DIR [--dry-run] [--config FILE] [--check]

Reads `backpackId` and `backpackSlots` from server/data/scripts/chaos/newplayer_config.lua (defaults: item 1988, 50
slots) and updates that single `<item id="...">` entry in `DATA_DIR/items/items.xml`. Preserves all other attributes
and line endings. A second run changes nothing. --check compares only (exit 1 when the file differs).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, '..', 'data', 'scripts', 'chaos', 'newplayer_config.lua')


def read_config(text):
    """Return (backpack_id, slots) from newplayer_config.lua."""
    m_id = re.search(r'^\s*backpackId\s*=\s*(\d+)', text, re.M)
    m_slots = re.search(r'^\s*backpackSlots\s*=\s*(\d+)', text, re.M)
    if not m_id:
        raise ValueError('newplayer_config.lua has no backpackId')
    if not m_slots:
        raise ValueError('newplayer_config.lua has no backpackSlots')
    bid, slots = int(m_id.group(1)), int(m_slots.group(1))
    if not (1 <= slots <= 255):
        raise ValueError('backpackSlots must be 1..255, got %d' % slots)
    return bid, slots


def set_attr(body, key, value, nl='\n'):
    pat = re.compile(r'(<attribute\s+key="%s"\s+value=")[^"]*("\s*/>)' % re.escape(key), re.I)
    if pat.search(body):
        return pat.sub(lambda m: m.group(1) + str(value) + m.group(2), body, count=1)
    stripped = body.rstrip()
    tail = body[len(stripped):] or (nl + '\t')
    return stripped + nl + '\t\t<attribute key="%s" value="%s" />' % (key, value) + tail


def patch_text(text, backpack_id, slots):
    """Return (new_text, changed) with containerSize set on backpack_id."""
    for m in re.finditer(r'<item\b[^>]*\bfromid="(\d+)"[^>]*\btoid="(\d+)"', text):
        if int(m.group(1)) <= backpack_id <= int(m.group(2)):
            raise ValueError('items.xml: item %d is inside range %s..%s' % (backpack_id, m.group(1), m.group(2)))
    m = re.search(r'<item\s+id="%d"([^>]*)>(.*?)</item>' % backpack_id, text, re.S)
    if not m:
        raise ValueError('items.xml has no single <item id="%d"> entry' % backpack_id)
    nl = '\r\n' if '\r\n' in text else '\n'
    head, body = m.group(1), m.group(2)
    new_body = set_attr(body, 'containerSize', slots, nl)
    new_entry = '<item id="%d"%s>%s</item>' % (backpack_id, head, new_body)
    out = text[:m.start()] + new_entry + text[m.end():]
    return out, out != text


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    check = '--check' in args
    cfg_path = CONFIG
    rest = []
    i = 0
    while i < len(args):
        if args[i] in ('--dry-run', '--check'):
            i += 1
        elif args[i] == '--config' and i + 1 < len(args):
            cfg_path = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    if len(rest) != 1:
        sys.stderr.write('usage: patch_starter_backpack.py DATA_DIR [--dry-run] [--config FILE] [--check]\n')
        return 2
    data_dir = rest[0]
    with open(cfg_path, encoding='utf-8') as f:
        bid, slots = read_config(f.read())
    xml_path = os.path.join(data_dir, 'items', 'items.xml')
    with open(xml_path, encoding='utf-8') as f:
        before = f.read()
    after, changed = patch_text(before, bid, slots)
    if check:
        if changed:
            print('items.xml: starter backpack %d does not have %d slots' % (bid, slots))
            return 1
        print('items.xml: starter backpack %d has %d slots' % (bid, slots))
        return 0
    if changed and not dry:
        with open(xml_path, 'w', encoding='utf-8', newline='') as f:
            f.write(after)
    state = 'would patch' if (changed and dry) else ('patched' if changed else 'already')
    print('items.xml: starter backpack %d -> %d slots (%s)' % (bid, slots, state))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
