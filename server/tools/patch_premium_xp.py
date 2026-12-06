#!/usr/bin/env python3
"""Take the Premium experience bonus out of the base server (O868, owner 2026-12-05: free to play, no experience sold).

usage: python3 -I patch_premium_xp.py DATA_DIR [--dry-run]

DATA_DIR is the server's data folder. The stock Player:onGainExperience (data/events/scripts/player.lua) gave a premium
account x1.5 experience while its stamina was green (above 2400 minutes in the base server, 40 hours; any threshold is found):

    if staminaMinutes > 2340 and self:isPremium() then
        exp = exp * 1.5
    elseif staminaMinutes <= 840 then
        exp = exp * 0.5
    end

Premium is sold in the store, so that bonus was experience for money. This turns the premium branch off
(`if false and staminaMinutes > 2340 ...`, with a marker comment) and leaves the low stamina branch (x0.5 at 14 hours
or less) as it was, for every account. Premium keeps its comfort perks (outfits, mounts, houses, offline training, the
depot room). Either order of the two tests is found. A player.lua without the premium bonus is left alone ("nothing to
do"); any other unexpected text is an error. Idempotent: a second run changes nothing. install_all.py step
`premiumxp` (server/README.md "Free to play store (O868)").
"""
import os
import re
import sys

MARKER = '-- Chaos: no premium experience bonus, free to play (patch_premium_xp.py, O868)'
COND = re.compile(
    r'^(?P<ind>[ \t]*)if[ \t]+(?P<cond>(?:staminaMinutes[ \t]*>[ \t]*\d+[ \t]+and[ \t]+self:isPremium\(\))'
    r'|(?:self:isPremium\(\)[ \t]+and[ \t]+staminaMinutes[ \t]*>[ \t]*\d+))[ \t]+then(?P<eol>\r?)$', re.M)


def patch(text):
    """(new text, status): status 'patched', 'already', 'none' (no premium bonus) or an error message"""
    if MARKER in text:
        return text, 'already'
    start = text.find('function Player:onGainExperience(')
    if start < 0:
        return text, 'Player:onGainExperience not found'
    end = text.find('\nend', start)
    if end < 0:
        end = len(text)
    found = list(COND.finditer(text, start, end))
    if not found:
        if 'isPremium' in text[start:end]:
            return text, 'unexpected Player:onGainExperience (isPremium without the stock stamina bonus)'
        return text, 'none'
    if len(found) > 1:
        return text, 'unexpected Player:onGainExperience (the premium stamina bonus found %d times)' % len(found)
    m = found[0]
    ind, eol = m.group('ind'), m.group('eol')
    new = ind + MARKER + eol + '\n' + ind + 'if false and ' + m.group('cond') + ' then' + eol
    return text[:m.start()] + new + text[m.end():], 'patched'


def main(argv):
    args = list(argv)
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    path = os.path.join(args[0], 'events', 'scripts', 'player.lua')
    if not os.path.isfile(path):
        print('%s: no events/scripts/player.lua' % args[0])
        return 1
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    new, status = patch(text)
    if status == 'already':
        print('player.lua: the premium experience bonus is off already')
        return 0
    if status == 'none':
        print('player.lua: no premium experience bonus, nothing to do')
        return 0
    if status != 'patched':
        print('player.lua: %s' % status)
        return 1
    if not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('player.lua: the premium x1.5 experience on green stamina is off%s' % (' (dry run)' if dry else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
