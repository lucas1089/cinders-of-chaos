#!/usr/bin/env python3
"""The base NPC scripts with a trade window of their own trade through data/lib/chaos_shop_trade.lua (O1329; server/README.md "NPC
scripts with their own trade window (O1329)").

usage: python3 -I patch_shop_trade.py DATA_DIR [--dry-run | --check]

Fifteen base scripts carried their own copies of a purchase and a sale. Their `openShopWindow(cid, list, onBuy, onSell)` becomes
`ChaosShopTrade.open(cid, list, currency, style[, npcHandler])`; the old functions stay in the file, unused. Prices, lists and words do not
change: `style` names the words and rules of the old functions (STYLES below, read from their text).
Two phases: every script is read and changed in memory first. When one of them is not as expected, it is named, nothing is written and
the exit code is 1: a script that opens a window with trade functions of its own (a new NPC, or a base script that changed), or one that
still has the stock currency lines (without npccurrency before this step its window would trade in gold).
--check looks only. Without the library the window does not open. Marker at the top of a changed file; a second run changes nothing; LF and
CRLF. install_all.py step `shoptrade`, after `npcgold` and `npccurrency`.
"""
import os
import re
import shutil
import sys

MARK = 'Chaos: shop trade (patch_shop_trade.py, O1329)'
LOAD = ('if not ChaosShopTrade then pcall(dofile, "data/lib/chaos_shop_trade.lua") end '
        'if not ChaosShopTrade then ChaosShopTrade = {open = function() return false end} end -- ' + MARK)
OPEN = re.compile(r'openShopWindow\(cid, *(?P<list>shop|getTable\((?:player)?\)), *(?:ChaosNpcCurrency\.wrap\(onBuy, *(?P<spec>chaosCurrency)\), *'
                  r'ChaosNpcCurrency\.wrap\(onSell, *chaosCurrency\)|onBuy, *onSell)\)')
CALL = re.compile(r'\bopenShopWindow\s*\(')
COMMENT = re.compile(r'--\[\[.*?\]\]|--[^\n]*', re.S)
OWN = re.compile(r'\bfunction\s+(?:onBuy|onSell)\b|\b(?:onBuy|onSell)\s*=\s*function\b')
# (style, does the window name a currency, a word of the old functions)
STYLES = (('town', True, re.compile(r'''You don't have enough [a-z]+ coins\."''')), ('azure', True, re.compile(r"You don't have enough Azure Coins\.")),
          ('silver', True, re.compile(r"You don't have enough Silver Tokens\.")), ('sweets', True, re.compile(r"\bitemTypeID = 28697\b")),
          ('gnome', False, re.compile(r"'Bought %dx %s for %d gold\.'")), ('gold', False, re.compile(r"'You sold '\.\.amount\.\.'x '")))


def style_of(text, spec):
    found = [name for name, currency, words in STYLES if currency == bool(spec) and words.search(text)]
    return found[0] if len(found) == 1 else None


def patch(text):
    """(new text, windows changed); a window whose style is not known stays as it is"""
    def window(m):
        style = style_of(text, m.group('spec'))
        if not style:
            return m.group(0)
        return 'ChaosShopTrade.open(cid, %s, %s, "%s"%s)' % (m.group('list'), m.group('spec') or 'nil', style, ', npcHandler' if style == 'gnome' else '')
    new = OPEN.sub(window, text)
    if new == text:
        return text, 0
    if MARK not in text:
        new = LOAD + ('\r\n' if '\r\n' in text else '\n') + new
    return new, 1


def wrong(text):
    """why this script may not stay so, or None (a window without any trade function is dead: nothing can be bought or sold)"""
    code = COMMENT.sub('', text)
    if 'ServerOpcodes.currencyType' in code and (CALL.search(code) or 'ChaosShopTrade.open' in code):
        return 'its currency is not known, run patch_npc_currency.py first'
    m = CALL.search(code)
    if m and (OWN.search(code) or re.search(r'function\s*\(', code[m.end():m.end() + 400])):
        return 'opens a trade window with functions of its own, use ChaosShopTrade.open'
    return None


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
            why = wrong(new)
            if why:
                bad.append('%s: %s' % (name, why))
    if bad:
        print('shop trade: WARNING: nothing changed. %s' % '; '.join(bad))
        return 1
    if not dry:
        for path, new in changed:   # beside the file first: a write that breaks off leaves the old script whole
            with open(path + '.new', 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
            shutil.copymode(path, path + '.new')
        for path, _ in changed:
            os.replace(path + '.new', path)
    print('shop trade: %d script(s) changed, %d already%s' % (len(changed), already, ' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
