#!/usr/bin/env python3
"""Base global events check for a missing tile before they index it (idempotent). install_all.py step `tileguards`.

usage: python3 -I patch_base_tile_guards.py DATA_DIR [--dry-run]

DATA_DIR is the base server's data folder. With the generated world campaign_world installed (campaign_20261218) the
server log had three "attempt to index a nil value" errors: base global events call Tile(pos):... at fixed base map
positions, and on a generated world those tiles do not exist. Step worldscripts (patch_world_base_scripts.py --off)
turns these events off on a generated world; this guard keeps them quiet when they run anyway (an install that skipped
that step, a map without the tile). On the base map nothing changes: the tile exists and the script does what it did.

Files (each a marker line `-- Chaos: nil tile guard (patch_base_tile_guards.py)` on top; a second run changes nothing;
a file whose code is not the expected text is refused, exit 1, nothing written; a missing file is skipped):
  globalevents/scripts/others/griffinclawFlower.lua               onStartup -> bloom (line 16) and decayFlower (line 4)
  globalevents/scripts/worldchanges/yasir.lua                     onStartup: ends when the town's first removeItems tile is missing (no
                                                                  loadMap, no NPC), and removeItems (line 84)
  globalevents/scripts/wrath of the emperor quest/spyHoles.lua    onThink every 5 s (line 18)
"""
import os
import sys

MARKER = '-- Chaos: nil tile guard (patch_base_tile_guards.py)'
NOTE = ' -- Chaos: nil tile guard'

FLOWER = [
    ('\tlocal item = Tile(flowerPosition):getItemById(5659)\n',
     '\tlocal tile = Tile(flowerPosition)' + NOTE + '\n\tlocal item = tile and tile:getItemById(5659)\n'),
    ('\tlocal item = Tile(flowerPosition):getItemById(5687)\n',
     '\tlocal tile = Tile(flowerPosition)' + NOTE + '\n\tlocal item = tile and tile:getItemById(5687)\n'),
]

YASIR = [
    # no Yasir town on this map: stop before the base town's map part is loaded and the NPC made there. The anchor is a tile
    # the base text indexes unchecked (the first removeItems, else fromPosition), so it exists on the base map; the Yasir
    # tile itself may come only with the town part loaded below
    ('\t\t\tlocal randTown = config[math.random(#config)]\n',
     '\t\t\tlocal randTown = config[math.random(#config)]\n'
     '\t\t\tlocal anchor = randTown.removeItems and randTown.removeItems[1].position or randTown.fromPosition' + NOTE + '\n'
     '\t\t\tif not Tile(anchor) then return true end' + NOTE + '\n'),
    ('\t\t\t\t\titem = Tile(randTown.removeItems[i].position):getItemById(randTown.removeItems[i].itemId)\n',
     '\t\t\t\t\tlocal tile = Tile(randTown.removeItems[i].position)' + NOTE + '\n'
     '\t\t\t\t\titem = tile and tile:getItemById(randTown.removeItems[i].itemId)\n'),
]

SPYHOLES = [
    ('\t\titem = Tile(positions[i]):getThing(1)\n',
     '\t\tlocal tile = Tile(positions[i])' + NOTE + '\n\t\titem = tile and tile:getThing(1)\n'),
]

FILES = [
    ('globalevents/scripts/others/griffinclawFlower.lua', FLOWER),
    ('globalevents/scripts/worldchanges/yasir.lua', YASIR),
    ('globalevents/scripts/wrath of the emperor quest/spyHoles.lua', SPYHOLES),
]


def patch(text, edits):
    """(new text, changed, error); text with LF line ends"""
    if MARKER in text:
        return text, False, None
    for old, new in edits:
        if text.count(old) != 1:
            return text, False, 'REFUSED: expected code found %d times, want once' % text.count(old)
        text = text.replace(old, new)
    return MARKER + '\n' + text, True, None


def main(argv):
    args = [a for a in argv if a != '--dry-run']
    dry = '--dry-run' in argv
    if len(args) != 1 or args[0].startswith('-'):
        print(__doc__)
        return 1
    plans = []
    for rel, edits in FILES:
        path = os.path.join(args[0], *rel.split('/'))
        if not os.path.isfile(path):
            print('%s: not found (skipped)' % rel)
            continue
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            text = f.read()
        crlf = '\r\n' in text
        new, changed, err = patch(text.replace('\r\n', '\n'), edits)
        if err:
            print('%s: %s (nothing written)' % (rel, err))
            return 1
        if changed:
            plans.append((rel, path, new.replace('\n', '\r\n') if crlf else new))
    for rel, path, new in plans:
        if not dry:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
        print('%s: a missing tile is skipped' % rel)
    print('tile guards: %d file(s) %s' % (len(plans), 'would change' if dry else 'changed') if plans
          else 'tile guards: nothing to change')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
