#!/usr/bin/env python3
"""The throwing star of Saelith (25526) gets a level and an attack of its own (O1107, server/README.md "Five base weapons nobody gave").

usage: python3 -I patch_saelith_star.py DATA_DIR [--dry-run]      (install_all.py step `saelithstar`)

The base item has attack 250 and no level, so a level 8 character could throw it. It drops from the Umbral Devourer now
(forge_loot_config.lua), so it asks for LEVEL and hits as a weapon of that level does: ATTACK is 0.67 of the level 2160 bow's 245, a
thrown weapon attacks every 2 s and a bow every 3 s.

items.xml: the attack of the item. movements.xml and weapons.xml: the level, set on the entry the base has for the id (the first tag that is
no DeEquip), else in a marked block of our own (install_fist_weapons.py replace_block). Idempotent."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_fist_weapons import replace_block  # noqa: E402

ITEM, LEVEL, ATTACK = 25526, 2400, 165
BEGIN, END = '\t<!-- chaos saelith star begin (patch_saelith_star.py) -->\n', '\t<!-- chaos saelith star end -->\n'
MOVES = ('\t<movevent event="Equip" itemid="%d" slot="hand" level="%d" function="onEquipItem" />\n'
         '\t<movevent event="DeEquip" itemid="%d" slot="hand" function="onDeEquipItem" />\n' % (ITEM, LEVEL, ITEM))
WEAPON = '\t<distance id="%d" level="%d" breakchance="0" />\n' % (ITEM, LEVEL)


def patch_items(text):
    """(new text, note); an item that is missing or has no attack is a warning"""
    m = re.search(r'<item\s[^>]*\bid="%d"[^>]*(?<!/)>.*?</item>' % ITEM, text, re.S)
    if not m:
        return text, 'items.xml: WARNING: no item %d' % ITEM
    new, n = re.subn(r'(<attribute\s+key="attack"\s+value=")\d+(")', r'\g<1>%d\2' % ATTACK, m.group(0), count=1, flags=re.I)
    if not n:
        return text, 'items.xml: WARNING: item %d has no attack' % ITEM
    return text[:m.start()] + new + text[m.end():], 'items.xml: attack %d%s' % (ATTACK, '' if new != m.group(0) else ' already')


def block(text, body, root, what):
    """the level on the base's own entry of the id, or our block when it has none"""
    if BEGIN not in text:
        for m in re.finditer(r'<\w+\s[^>]*\b(?:item)?id="%d"[^>]*>' % ITEM, text):
            tag = m.group(0)
            if 'event="DeEquip"' in tag:
                continue
            if re.search(r'\blevel="\d+"', tag):
                new = re.sub(r'\blevel="\d+"', 'level="%d"' % LEVEL, tag)
            else:
                new = re.sub(r'(\s*/?>)$', r' level="%d"\1' % LEVEL, tag)
            return text[:m.start()] + new + text[m.end():], '%s: level %d on the base entry%s' % (what, LEVEL, '' if new != tag else ' already')
    new, note = replace_block(text, BEGIN, END, BEGIN + body + END, root, [ITEM], what)
    return new, note.replace('fist weapon block', 'Saelith star block')


def main(argv):
    args = [a for a in argv if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 2
    plan = []
    for rel, fn in (('items/items.xml', patch_items),
                    ('movements/movements.xml', lambda t: block(t, MOVES, '</movements>', 'movements.xml')),
                    ('weapons/weapons.xml', lambda t: block(t, WEAPON, '</weapons>', 'weapons.xml'))):
        path = os.path.join(args[0], rel)
        if not os.path.isfile(path):
            print('not found:', path)
            return 1
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            old = f.read()
        new, note = fn(old)
        print(note)
        plan.append((path, old, new))
    if '--dry-run' in argv:
        print('dry run: nothing written')
        return 0
    for path, old, new in plan:
        if new != old:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
