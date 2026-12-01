#!/usr/bin/env python3
"""The look a character chose stays on after a relog (O822; server/README.md "The chosen look survives a relog (O822)").

usage: python3 -I patch_base_login_look.py DATA_DIR [--dry-run]

The base data/creaturescripts/scripts/logout.lua writes the worn look into the storages 709919-709923 (look type, addons,
wings, aura, shader), the boat (scripts/customs/boat/boat_navigation.lua) writes them when a character boards a ship, and
the base login.lua put the stored look back at EVERY login. A death, a kick or a dropped connection runs no logout event,
so the storages kept the look of an older session: the login then swapped the look type the engine had saved for that
old one, colours kept (tester report 2026-11-30: 51 characters back in look 128 after a relog). The look type and its
colours are saved by the engine itself (IOLoginData::savePlayer: defaultOutfit), so the stored look is needed only when
the saved look is one the character cannot wear (a ship look after a crash or a death aboard).

The condition of the login's restore becomes: the stored look type is set, the character cannot wear the saved one
(player:hasOutfit) and can wear the stored one. Nothing else of the file changes (the boat's own step-out restore, the
logout writes, the outfit columns of patch_base_save.py). The changed line carries a marker; a second run changes
nothing; LF and CRLF. A file without the stock line is reported and left alone. install_all.py step `loginlook`.
"""
import os
import re
import sys

MARKER = '-- Chaos (patch_base_login_look.py, O822)'
STOCK = re.compile(r'^([ \t]*)if storedLookType > 0 or storedLookAddons > 0 or storedLookWings > 0 or storedLookAura > 0 or '
                   r'storedLookShader > 0 then[ \t]*(\r?\n)', re.M)
NEW = ('{i}%s: the stored look comes back only when the saved look cannot be worn (a ship look after a\n'
       '{i}-- crash or a death aboard); a death runs no logout, so the storages may hold the look of an older session\n'
       '{i}local chaosSavedLook = player:getOutfit()\n'
       '{i}if storedLookType > 0 and not player:hasOutfit(chaosSavedLook.lookType) and player:hasOutfit(storedLookType) then\n') % MARKER


def patch(text):
    """(new text, status): 'patched', 'already' or 'nothing' (the stock restore line is not there)"""
    if MARKER in text:
        return text, 'already'
    m = STOCK.search(text)
    if not m:
        return text, 'nothing'
    new = NEW.format(i=m.group(1))
    if m.group(2) == '\r\n':
        new = new.replace('\n', '\r\n')
    return text[:m.start()] + new + text[m.end():], 'patched'


def main(argv):
    args = list(argv)
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    path = os.path.join(args[0], 'creaturescripts', 'scripts', 'login.lua')
    if not os.path.isfile(path):
        print('%s: no creaturescripts/scripts/login.lua' % args[0])
        return 1
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    new, status = patch(text)
    if status == 'patched' and not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('login.lua: %s%s' % ({'patched': 'the stored look comes back only for a look the character cannot wear',
                                'already': 'already patched',
                                'nothing': 'WARNING: the stored-look restore line was not found, nothing changed'}[status],
                               ' (dry run)' if dry and status == 'patched' else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
