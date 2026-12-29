#!/usr/bin/env python3
"""The portal check of a dropped item no longer stops on a tile without an item list (O1271; server/README.md "Dropping on a tile without an item list (O1271)").

usage: python3 -I patch_base_drop_tile.py DATA_DIR [--dry-run]

The base data/events/scripts/player.lua refuses an item dropped on a waystone portal pad: Player:onMoveItem asks tileHasPad(tile),
which walks ipairs(tile:getItems()). The engine's Tile:getItems() answers nil, not an empty list, for a tile without an item list
(iomap.cpp StaticTile: a blocking ground such as a mountain; also a tile a script makes with
Game.createTile(pos) without isDynamic), so the script stopped with "bad argument #1 to 'ipairs' (table expected, got nil)" and the
engine refused the move (RETURNVALUE_NOTPOSSIBLE): the item stayed where it was. The engine's own rule decides there now: a mountain
still refuses the item, a floor takes it.

That one loop now reads (tile:getItems() or {}). The refusal on a pad, as the ground or as an item, is as it was. A second run changes
nothing; LF and CRLF. A file without the loop is reported and left alone. install_all.py step `droptile`.
"""
import os
import re
import sys

FILE = ('events', 'scripts', 'player.lua')
BODY = re.compile(r'^local function tileHasPad\(tile\)[ \t]*\r?\n.*?^end\b', re.M | re.S)
LOOP = re.compile(r'\bipairs\(\s*tile:getItems\(\)\s*(or\s*\{\s*\}\s*)?\)')


def patch(text):
    """(new text, status): 'patched', 'already' or 'nothing' (tileHasPad or its loop is not there)"""
    body = BODY.search(text)
    loop = LOOP.search(text, body.start(), body.end()) if body else None
    if not loop:
        return text, 'nothing'
    if loop.group(1):
        return text, 'already'
    return text[:loop.start()] + 'ipairs(tile:getItems() or {})' + text[loop.end():], 'patched'


def main(argv):
    args = list(argv)
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    path = os.path.join(args[0], *FILE)
    if not os.path.isfile(path):
        print('%s: no %s' % (args[0], '/'.join(FILE)))
        return 1
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    new, status = patch(text)
    if status == 'patched' and not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('player.lua: %s%s' % ({'patched': 'the portal check of a dropped item works on a tile without an item list',
                                 'already': 'already patched',
                                 'nothing': 'WARNING: the loop of tileHasPad was not found, nothing changed'}[status],
                                ' (dry run)' if dry and status == 'patched' else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
