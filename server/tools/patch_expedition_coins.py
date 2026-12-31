#!/usr/bin/env python3
"""The base expedition NPCs pay into the balance they read (O1331; server/README.md "Expedition rewards (O1331)").

usage: python3 -I patch_expedition_coins.py DATA_DIR [--dry-run]

Twenty-four base scripts end an expedition with
    local NAME = player:getStorageValue(READ)   ...   player:setStorageValue(WRITTEN, NAME + reward)
for the town's reputation (343585 .. 343589) and its coins (48076 .. 48080). In seven of them READ and WRITTEN are two towns, so one balance
was overwritten with another one plus the reward. In all of them a balance never set (-1) lost 1. Afterwards the reward is added to the
balance it is written to, and a balance never set counts as 0:
    player:setStorageValue(TOWN, math.max(0, player:getStorageValue(TOWN)) + reward)
TOWN is the one the script pays, and for the two halves of one reward the town must be the same: two scripts paid the right coins and
another town's reputation, which goes to the town of the coins. Rewards do not change; no player's balance is touched by this tool.
All scripts are read first; one whose reward cannot be read is named and nothing is written (exit 1). Marker; a second run changes
nothing; LF and CRLF. install_all.py step `expeditioncoins`.
"""
import os
import re
import shutil
import sys

MARK = '-- Chaos: expedition coins (patch_expedition_coins.py, O1331)'
TOWN = {'48076': '343585', '48077': '343586', '48078': '343587', '48079': '343588', '48080': '343589'}   # coins: reputation
PAID = re.compile(r'player:setStorageValue\((48076|48077|48078|48079|48080|34358[5-9]), *([A-Za-z_]\w*) *\+ *(\d+)\)')
KEY = re.compile(r'setStorageValue\((?:4807[6-9]|48080|34358[5-9])\b')
SIGN = re.compile(r'\bplaySoundPlayer\(player, "expedition_complete\.ogg"\)')


def patch(text):
    """(new text, rewards changed, why not or None)"""
    if MARK in text or not (SIGN.search(text) and KEY.search(text)):
        return text, 0, None
    rows = list(PAID.finditer(text))
    coins = {m.group(1) for m in rows if m.group(1) in TOWN}
    if len(rows) != 2 or len(coins) != 1:
        return text, 0, 'its reward was not found'
    coin = coins.pop()

    def reward(m):
        key = coin if m.group(1) in TOWN else TOWN[coin]
        return 'player:setStorageValue(%s, math.max(0, player:getStorageValue(%s)) + %s) %s' % (key, key, m.group(3), MARK)
    return PAID.sub(reward, text), 2, None


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if a != '--dry-run']
    folder = os.path.join(args[0], 'npc', 'scripts') if len(args) == 1 else ''
    if not os.path.isdir(folder):
        print(__doc__ if len(args) != 1 else 'expedition coins: WARNING: no npc/scripts in %s' % args[0])
        return 1
    changed, already, bad = [], 0, []
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.lua'):
            continue
        path = os.path.join(folder, name)
        with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
            text = f.read()
        already += MARK in text
        new, n, why = patch(text)
        if why:
            bad.append('%s: %s' % (name, why))
        elif n:
            changed.append((path, new))
    if bad:
        print('expedition coins: WARNING: nothing changed. %s' % '; '.join(bad))
        return 1
    if not dry:
        for path, new in changed:
            with open(path + '.new', 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                f.write(new)
            shutil.copymode(path, path + '.new')
        for path, _ in changed:
            os.replace(path + '.new', path)
    print('expedition coins: %d script(s) changed, %d already%s' % (len(changed), already, ' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
