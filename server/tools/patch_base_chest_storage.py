#!/usr/bin/env python3
"""A base quest chest whose unique id is also a ship storage gets a storage of its own (O1038), idempotent.
install_all.py step `cheststorage`.

usage: python3 -I patch_base_chest_storage.py DATA_DIR [--dry-run]

DATA_DIR is the base server's data folder. actions/scripts/quests/system.lua (action id 2000, the base quest chests) keeps
"looted" in the player storage named by the chest's unique id. One chest of the base map has unique id 37121, and 37121 is
also the storage of a ship item (data/scripts/chaos/badges_core.lua K.SHIPS, the base storages.lua): a character who owns
that ship finds the chest empty, and a character who loots the chest is counted as owning the ship. The patch makes the
script keep that chest's mark in 7101090 (chaos_constants.lua Chaos.storage.chestRemap, server/README.md "Storage keys"),
right after the unique id is read. Marker: `-- Chaos: chest storages of their own (patch_base_chest_storage.py)`.
A second run changes nothing. A character that looted the chest before the patch may loot it once more.
"""
import os
import sys

MARKER = "-- Chaos: chest storages of their own (patch_base_chest_storage.py)"
TARGET = os.path.join('actions', 'scripts', 'quests', 'system.lua')
REMAP = {37121: 7101090}

ANCHOR = '''		storage = item.uid
		if storage > 65535 then
			return false
		end
'''


def insert():
    lines = ['\t\t' + MARKER]
    for uid, key in sorted(REMAP.items()):
        lines.append('\t\tif storage == %d then\n\t\t\tstorage = %d\n\t\tend' % (uid, key))
    return '\n'.join(lines) + '\n'


def patch(text):
    """(new text, [change, ...])"""
    if MARKER in text:
        return text, []
    if text.count(ANCHOR) != 1:
        return text, ['REFUSED: expected code not found (the unique id storage of the quest chest script)']
    return text.replace(ANCHOR, ANCHOR + insert()), ['chest unique id 37121 keeps its mark in 7101090']


def main(argv):
    args = [a for a in argv if a != '--dry-run']
    dry = '--dry-run' in argv
    if len(args) != 1 or args[0].startswith('-'):
        print(__doc__)
        return 1
    path = os.path.join(args[0], TARGET)
    name = TARGET.replace(os.sep, '/')
    if not os.path.isfile(path):
        print('%s: not found (skipped)' % name)
        return 0
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    crlf = '\r\n' in text
    new, changes = patch(text.replace('\r\n', '\n'))
    if changes and changes[0].startswith('REFUSED'):
        print('%s: %s' % (name, changes[0]))
        return 1
    if not changes:
        print('chest storages: nothing to change')
        return 0
    if crlf:
        new = new.replace('\n', '\r\n')
    if not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('%s: %s' % (name, ', '.join(changes)))
    print('chest storages: 1 file %s' % ('would change' if dry else 'changed'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
