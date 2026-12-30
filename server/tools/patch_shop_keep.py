#!/usr/bin/env python3
"""The common NPC shops keep items of rarity Magic or above and uniques with the player (O1328; server/README.md "Common shops keep
rare items (O1328)").

usage: python3 -I patch_shop_keep.py DATA_DIR [--dry-run]

Every sale that pays gold asks data/lib/chaos_shop_keep.lua how many copies it may take, and takes only those:
  npc/lib/npc.lua                  loads the library for the NPC state; doPlayerSellItem, the removal of the sale by chat
  npc/lib/npcsystem/modules.lua    ShopModule:callbackOnSell, the trade window; ShopModule.onConfirm, the "yes" of the sale by chat
  npc/scripts/*.lua                the scripts with a trade window of their own (the ones patch_npc_gold.py knows)
Prices do not change. Without the library the shops sell as before. Every changed file carries a marker; a second run changes nothing;
LF and CRLF. A library file without the stock lines is reported (exit 1) and nothing is written. install_all.py step `shopkeep`.
"""
import os
import re
import sys

MARK = '-- Chaos: shops keep rare items (patch_shop_keep.py, O1328)'
LOAD = ('if not ChaosShopKeep then pcall(dofile, "data/lib/chaos_shop_keep.lua") end ' + MARK,
        'if not (ChaosShopKeep and ChaosShopKeep.take) then',
        '\tChaosShopKeep = {part = function(_, _, n) return n end, take = function(p, ...) return p:removeItem(...) end}',
        'end')
CHAT = re.compile(r'(function doPlayerSellItem\(.*?\n[ \t]*if )player:removeItem\(itemid, count\)( then)', re.S)
WINDOW = re.compile(r'(function ShopModule:callbackOnSell\((?:(?!\n\t?function ).)*?\n)([ \t]*)(local player = Player\(cid\)[ \t]*\r?\n)'
                    r'((?:(?!\n\t?function ).)*?\n[ \t]*if )player:removeItem\((itemid, amount, subType, ignoreEquipped)\)( then)', re.S)
CONFIRM = re.compile(r'(function ShopModule\.onConfirm\((?:(?!\n\t?function ).)*?\n)([ \t]*)(local player = Player\(cid\)[ \t]*\r?\n)', re.S)
SCRIPT = re.compile(r'^([ \t]*)(if items\[item\]\.sellPrice then[ \t]*(\r?\n)[ \t]*return[ \t]*\r?\n[ \t]*)player:removeItem\((items\[item\]\.itemId), amount, -1, '
                    r'ignoreEquipped\) and', re.M)


def newline(text):
    return '\r\n' if '\r\n' in text else '\n'


def lines(indent, nl, *rows):
    return ''.join(indent + r + nl for r in rows)


def patch_npc(text):
    """npc/lib/npc.lua: (new text, status 'patched' | 'already' | 'nothing')"""
    if MARK in text:
        return text, 'already'
    text, n = CHAT.subn(r'\1ChaosShopKeep.take(player, itemid, count)\2', text)
    if n != 1:
        return text, 'nothing'
    nl = newline(text)
    return nl.join(LOAD) + nl + text, 'patched'


def patch_modules(text):
    if MARK in text:
        return text, 'already'
    nl = newline(text)

    def window(m):
        return m.group(1) + m.group(2) + m.group(3) + lines(
            m.group(2), nl, 'amount = ChaosShopKeep.part(player, itemid, amount, subType, ignoreEquipped) ' + MARK,
            'if amount < 1 then', '\tself.npcHandler.talkStart[cid] = os.time()', '\treturn false', 'end'
        ) + m.group(4) + 'ChaosShopKeep.take(player, %s)' % m.group(5) + m.group(6)

    def confirm(m):
        return m.group(1) + m.group(2) + m.group(3) + lines(
            m.group(2), nl, 'if shop_eventtype[cid] == SHOPMODULE_SELL_ITEM then ' + MARK,
            '\tshop_amount[cid] = ChaosShopKeep.part(player, shop_itemid[cid], shop_amount[cid])',
            '\tif shop_amount[cid] < 1 then', '\t\tmodule.npcHandler:resetNpc(cid)', '\t\treturn true', '\tend', 'end')
    text, a = WINDOW.subn(window, text)
    text, b = CONFIRM.subn(confirm, text)
    return text, 'patched' if a == b == 1 else 'nothing'


def patch_script(text):
    if MARK in text:
        return text, 'already'

    def sale(m):
        pad, nl = m.group(1), m.group(3)
        head = 'if items[item].sellPrice then' + nl
        body = m.group(2)[m.group(2).index('\n') + 1:]
        return pad + head + lines(pad + '\t', nl, 'amount = ChaosShopKeep.part(player, %s, amount, -1, ignoreEquipped) %s' % (m.group(4), MARK),
                                  'if amount < 1 then return true end') + body + 'ChaosShopKeep.take(player, %s, amount, -1, ignoreEquipped) and' % m.group(4)
    new, n = SCRIPT.subn(sale, text)
    return new, 'patched' if n else 'nothing'


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    npc = os.path.join(args[0], 'npc')
    files = [(os.path.join(npc, 'lib', 'npc.lua'), patch_npc), (os.path.join(npc, 'lib', 'npcsystem', 'modules.lua'), patch_modules)]
    folder = os.path.join(npc, 'scripts')
    if os.path.isdir(folder):
        files += [(os.path.join(folder, n), patch_script) for n in sorted(os.listdir(folder)) if n.endswith('.lua')]
    out, bad, tally = [], [], {'patched': 0, 'already': 0}
    for path, fn in files:
        if not os.path.isfile(path):
            bad.append('%s is missing' % os.path.basename(path))
            continue
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            new, status = fn(f.read())
        if status == 'nothing':
            if fn is not patch_script:
                bad.append('%s: the stock sale was not found' % os.path.basename(path))
            continue
        tally[status] += 1
        if status == 'patched':
            out.append((path, new))
    if bad:
        print('shop keep: WARNING: %s; nothing changed' % '; '.join(bad))
        return 1
    if not dry:
        for path, new in out:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
    print('shop keep: %d file(s) patched, %d already%s' % (tally['patched'], tally['already'], ' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
