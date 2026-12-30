#!/usr/bin/env python3
"""The base NPC scripts with a trade window of their own trade through data/lib/chaos_shop_trade.lua (O1329; server/README.md "NPC
scripts with their own trade window (O1329)").

usage: python3 -I patch_shop_trade.py DATA_DIR [--dry-run | --check]

Fifteen base scripts carried their own copies of a purchase and a sale. Their `openShopWindow(cid, list, onBuy, onSell)` becomes
`ChaosShopTrade.open(cid, list[, currency])`; the old functions stay in the file, unused. Prices and lists do not change.
Without the library the window does not open. Marker at the top of a changed file; a second run changes nothing; LF and CRLF.
--check (and every run, after the change): no script in npc/scripts opens a window with trade functions of its own; one that does is
named (exit 1). install_all.py step `shoptrade`, after `npccurrency` and `npcgold`.
"""
import os
import re
import sys

MARK = 'Chaos: shop trade (patch_shop_trade.py, O1329)'
LOAD = ('if not ChaosShopTrade then pcall(dofile, "data/lib/chaos_shop_trade.lua") end '
        'if not ChaosShopTrade then ChaosShopTrade = {open = function() return false end} end -- ' + MARK)
OPEN = re.compile(r'openShopWindow\(cid, *(shop|getTable\((?:player)?\)), *(?:ChaosNpcCurrency\.wrap\(onBuy, *(chaosCurrency)\), *'
                  r'ChaosNpcCurrency\.wrap\(onSell, *chaosCurrency\)|onBuy, *onSell)\)')
CALL = re.compile(r'\bopenShopWindow\s*\(')
COMMENT = re.compile(r'--\[\[.*?\]\]|--[^\n]*', re.S)
OWN = re.compile(r'\bfunction\s+(?:onBuy|onSell)\b|\b(?:onBuy|onSell)\s*=\s*function\b')


def patch(text):
    """(new text, windows changed)"""
    new, n = OPEN.subn(lambda m: 'ChaosShopTrade.open(cid, %s%s)' % (m.group(1), ', chaosCurrency' if m.group(2) else ''), text)
    if n and MARK not in text:
        new = LOAD + ('\r\n' if '\r\n' in text else '\n') + new
    return new, n


def own_window(text):
    """a window opened with trade functions of the script itself (a window without any is dead: nothing can be bought or sold)"""
    code = COMMENT.sub('', text)
    m = CALL.search(code)
    return bool(m and (OWN.search(code) or re.search(r'function\s*\(', code[m.end():m.end() + 400])))


def main(argv):
    dry, check = '--dry-run' in argv, '--check' in argv
    args = [a for a in argv if a not in ('--dry-run', '--check')]
    folder = os.path.join(args[0], 'npc', 'scripts') if len(args) == 1 else ''
    if not os.path.isdir(folder):
        print(__doc__ if len(args) != 1 else 'shop trade: WARNING: no npc/scripts in %s' % args[0])
        return 1
    changed, already, bad = [], 0, []
    for base, dirs, names in os.walk(folder):
        dirs.sort()
        for name in sorted(names):
            if not name.endswith('.lua'):
                continue
            path = os.path.join(base, name)
            with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
                text = f.read()
            new, n = (text, 0) if check else patch(text)
            already += MARK in text
            if n:
                changed.append((path, new))
            if own_window(new):
                bad.append(name)
    if not dry:
        for path, new in changed:
            with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
    print('shop trade: %d script(s) changed, %d already%s' % (len(changed), already, ' (dry run)' if dry else ''))
    if bad:
        print('shop trade: WARNING: opens a trade window with functions of its own, use ChaosShopTrade.open: %s' % ', '.join(bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
