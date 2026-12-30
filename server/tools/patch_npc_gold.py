#!/usr/bin/env python3
"""The base NPC shops tell the balance telemetry what they pay for items (O1312; server/README.md "NPC sales in the telemetry (O1312)").

usage: python3 -I patch_npc_gold.py DATA_DIR [--dry-run]

Every shop that pays gold for an item gets one call of ChaosNpcGold.sold (data/lib/chaos_npc_gold.lua) with the amount it just paid:
  npc/lib/npc.lua                  loads the library for the NPC state; doPlayerSellItem, the sale by chat
  npc/lib/npcsystem/modules.lua    ShopModule:callbackOnSell, the sale of the trade window
  npc/scripts/*.lua                the scripts with a trade window of their own that pay `items[item].sellPrice * amount` in gold
Prices, messages and items do not change. Every changed file carries a marker; a second run changes nothing; LF and CRLF. A library
file without the stock lines is reported (exit 1) and nothing is written. install_all.py step `npcgold`, after `occupiedprices`,
which writes the price expression the call repeats.
"""
import os
import re
import sys

MARK = '-- Chaos: npc gold (patch_npc_gold.py, O1312)'
LOAD = ('if not ChaosNpcGold then pcall(dofile, "data/lib/chaos_npc_gold.lua") end ' + MARK,
        'ChaosNpcGold = ChaosNpcGold or {sold = function() return true end}')
CHAT = re.compile(r"(function doPlayerSellItem\(.*?\n([ \t]*)if not player:addMoney\(cost\) then[ \t]*\r?\n[^\n]*\n\2end[ \t]*\r?\n)", re.S)
WINDOW = re.compile(r'^([ \t]*)player:addMoney\((amount \* [^\r\n]+)\)[ \t]*(\r?\n)', re.M)
SCRIPT = re.compile(r'^([ \t]*)player:addMoney\((items\[item\]\.sellPrice \* amount)\) and[ \t]*(\r?\n)', re.M)


def newline(text):
    return '\r\n' if '\r\n' in text else '\n'


def patch_npc(text):
    """npc/lib/npc.lua: (new text, status 'patched' | 'already' | 'nothing')"""
    if MARK in text:
        return text, 'already'
    nl, hits = newline(text), CHAT.findall(text)
    if len(hits) != 1:
        return text, 'nothing'
    text = CHAT.sub(lambda m: m.group(1) + m.group(2) + 'ChaosNpcGold.sold(player, cost)' + nl, text)
    return nl.join(LOAD) + nl + text, 'patched'


def patch_window(text):
    if MARK in text:
        return text, 'already'
    start = text.find('function ShopModule:callbackOnSell(')
    hits = [m for m in WINDOW.finditer(text) if m.start() > start]
    if start < 0 or len(hits) != 1:
        return text, 'nothing'
    m = hits[0]
    return text[:m.end()] + '%sChaosNpcGold.sold(player, %s) %s%s' % (m.group(1), m.group(2), MARK, m.group(3)) + text[m.end():], 'patched'


def patch_script(text):
    if MARK in text:
        return text, 'already'
    new, n = SCRIPT.subn(lambda m: m.group(0) + '%sChaosNpcGold.sold(player, %s) and %s%s' % (m.group(1), m.group(2), MARK, m.group(3)), text)
    return new, 'patched' if n else 'nothing'


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    npc = os.path.join(args[0], 'npc')
    lib = [(os.path.join(npc, 'lib', 'npc.lua'), patch_npc), (os.path.join(npc, 'lib', 'npcsystem', 'modules.lua'), patch_window)]
    folder = os.path.join(npc, 'scripts')
    scripts = [(os.path.join(folder, n), patch_script) for n in sorted(os.listdir(folder)) if n.endswith('.lua')] if os.path.isdir(folder) else []
    out, bad, tally = [], [], {'patched': 0, 'already': 0}
    for path, fn in lib + scripts:
        if not os.path.isfile(path):
            bad.append('%s is missing' % os.path.basename(path))
            continue
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            text = f.read()
        new, status = fn(text)
        if status == 'nothing':
            if fn is not patch_script:
                bad.append('%s: the stock sale was not found' % os.path.basename(path))
            continue
        tally[status] += 1
        if status == 'patched':
            out.append((path, new))
    if bad:
        print('npc gold: WARNING: %s; nothing changed' % '; '.join(bad))
        return 1
    if not dry:
        for path, new in out:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
    print('npc gold: %d file(s) patched, %d already%s' % (tally['patched'], tally['already'], ' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
