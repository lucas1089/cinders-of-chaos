#!/usr/bin/env python3
"""The common NPC shops keep items of rarity Magic or above and uniques with the player (O1328; server/README.md "Common shops keep
rare items (O1328)").

usage: python3 -I patch_shop_keep.py DATA_DIR [--dry-run]

Every sale that pays gold asks data/lib/chaos_shop_keep.lua how many copies it may take, and takes only those:
  npc/lib/npc.lua                  loads the library for the NPC state; doPlayerSellItem, the removal of the sale by chat
  npc/lib/npcsystem/modules.lua    ShopModule:callbackOnSell, the trade window; ShopModule.onConfirm, the "yes" of the sale by chat
The scripts with a trade window of their own sell through data/lib/chaos_shop_trade.lua (step shoptrade), which asks the same library.
The library also answers every sale of every trade window with a receipt for the client.
Prices do not change. Without the library the shops sell as before. Every changed file carries a marker; a second run changes nothing,
and reads whether a marked file still is what this tool writes (exit 1 if not); LF and CRLF. A library file without the stock lines is reported (exit 1) and nothing is written. install_all.py step `shopkeep`.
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


PART = ('amount = ChaosShopKeep.part(player, itemid, amount, subType, ignoreEquipped) ' + MARK,
        'if amount < 1 then', '\tself.npcHandler.talkStart[cid] = os.time()', '\treturn false', 'end')
YES = ('if shop_eventtype[cid] == SHOPMODULE_SELL_ITEM then ' + MARK,
       '\tshop_amount[cid] = ChaosShopKeep.part(player, shop_itemid[cid], shop_amount[cid])',
       '\tif shop_amount[cid] < 1 then', '\t\tmodule.npcHandler:resetNpc(cid)', '\t\treturn true', '\tend', 'end')


def newline(text):
    return '\r\n' if '\r\n' in text else '\n'


def lines(indent, nl, *rows):
    return ''.join(indent + r + nl for r in rows)


def cut(text, rows):
    """the text without the block `rows` that lines() wrote, whatever its indent"""
    return re.sub(r'(?m)^([ \t]*)' + r'\r?\n\1'.join(re.escape(r) for r in rows) + r'\r?\n', '', text)


def still(text, stock, patch, load=()):
    """'already' when patching the stock text again gives this text (the block `load` once, on any line), else 'changed': a marked file that
    somebody edited"""
    new, status = (None, None) if MARK in stock else patch(stock)
    if load and status == 'patched' and text.count(MARK) == new.count(MARK):
        text, new = cut(text, load), cut(new, load)
    return 'already' if status == 'patched' and new == text else 'changed'


def patch_npc(text):
    """npc/lib/npc.lua: (new text, status 'patched' | 'already' | 'changed' | 'nothing')"""
    if MARK in text:
        stock = cut(text, LOAD).replace('ChaosShopKeep.take(player, itemid, count)', 'player:removeItem(itemid, count)')
        return text, still(text, stock, patch_npc, LOAD)
    text, n = CHAT.subn(r'\1ChaosShopKeep.take(player, itemid, count)\2', text)
    if n != 1:
        return text, 'nothing'
    nl = newline(text)
    return nl.join(LOAD) + nl + text, 'patched'


def patch_modules(text):
    if MARK in text:
        stock = cut(cut(text, PART), YES).replace('ChaosShopKeep.take(player, itemid, amount, subType, ignoreEquipped)',
                                                  'player:removeItem(itemid, amount, subType, ignoreEquipped)')
        return text, still(text, stock, patch_modules)
    nl = newline(text)

    def window(m):
        return m.group(1) + m.group(2) + m.group(3) + lines(m.group(2), nl, *PART) + m.group(4) + 'ChaosShopKeep.take(player, %s)' % m.group(5) + m.group(6)

    def confirm(m):
        return m.group(1) + m.group(2) + m.group(3) + lines(m.group(2), nl, *YES)
    text, a = WINDOW.subn(window, text)
    text, b = CONFIRM.subn(confirm, text)
    return text, 'patched' if a == b == 1 else 'nothing'


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    npc = os.path.join(args[0], 'npc')
    files = [(os.path.join(npc, 'lib', 'npc.lua'), patch_npc), (os.path.join(npc, 'lib', 'npcsystem', 'modules.lua'), patch_modules)]
    out, bad, tally = [], [], {'patched': 0, 'already': 0}
    for path, fn in files:
        if not os.path.isfile(path):
            bad.append('%s is missing' % os.path.basename(path))
            continue
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            new, status = fn(f.read())
        if status == 'nothing':
            bad.append('%s: the stock sale was not found' % os.path.basename(path))
            continue
        if status == 'changed':
            bad.append('%s: marked as patched, but not as this tool writes it' % os.path.basename(path))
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
