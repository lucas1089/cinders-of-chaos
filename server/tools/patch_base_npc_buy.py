#!/usr/bin/env python3
"""A second purchase within 0.8 s is refused with a word, and 0.8 s are 0.8 s (O1267; server/README.md "Two purchases in a row (O1267)").

usage: python3 -I patch_base_npc_buy.py DATA_DIR [--dry-run]

The base data/npc/lib/npcsystem/npchandler.lua holds back a purchase in the trade window that comes less than `duration` (0.8 s) after
the last one. It compares two os.time() values, whole seconds, so what it did was: one purchase in each second of the clock. A second
purchase in the same second was dropped without a word (nothing charged, nothing given), and one 0.1 s later passed when the second
had just turned.

NpcHandler:onBuy now reads os.mtime() (milliseconds; os.time() * 1000 on an engine without it) and keeps the time of each character's
last purchase in memory, not in a storage. A purchase that comes too early is still refused, and the NPC says so, in the player's
language (ChaosI18n.npcText), at most every 250 ms. A clock set back never locks a character out. NpcHandler:onSell has no such wait:
it is not touched. The changed block carries a marker; a second run changes nothing; LF and CRLF. A file without the stock block is
reported and left alone. install_all.py step `npcbuy`.
"""
import os
import re
import sys

MARKER = '-- Chaos (patch_base_npc_buy.py, O1267)'
FILE = ('npc', 'lib', 'npcsystem', 'npchandler.lua')
WORDS = 'One purchase at a time. Try again in a moment.'
LOCALS = re.compile(r'^([ \t]*)local storage, duration = [\d.]+, ([\d.]+)[ \t]*(?=\r?\n)', re.M)
GATE = re.compile(r'^([ \t]*)if \(os\.time\(\) - getPlayerStorageValue\(cid, storage\)\) >= duration then[ \t]*\r?\n'
                  r'[ \t]*PlayerSetStorageValue\(cid, storage, os\.time\(\)\)[^\r\n]*(?=\r?\n)', re.M)
REFUSED = re.compile(r'^([ \t]*)else[ \t]*\r?\n([ \t]*)return false(?=\r?\n)', re.M)
HELPERS = '''{i}{marker}: the wait between two purchases in milliseconds, in memory
{i}local duration, noteEvery = {ms}, 250
{i}local lastBuy, lastNote, buyers = {{}}, {{}}, 0
{i}local function buyClock()
{i}	return os.mtime and os.mtime() or os.time() * 1000
{i}end
{i}-- true when the purchase may go: none by this character in the last `duration` ms (a clock set back counts as none)
{i}local function mayBuy(cid, now)
{i}	local last = lastBuy[cid]
{i}	if last and now >= last and now - last < duration then
{i}		return false
{i}	end
{i}	if not last then
{i}		buyers = buyers + 1
{i}		if buyers > 500 then -- a creature id is new at every login: the old ones go
{i}			lastBuy, lastNote, buyers = {{}}, {{}}, 1
{i}		end
{i}	end
{i}	lastBuy[cid] = now
{i}	return true
{i}end
{i}local function sayTooSoon(cid, now)
{i}	local last = lastNote[cid]
{i}	if last and now >= last and now - last < noteEvery then
{i}		return
{i}	end
{i}	lastNote[cid] = now
{i}	local text = "{words}"
{i}	if ChaosI18n and ChaosI18n.npcText then
{i}		local ok, res = pcall(ChaosI18n.npcText, cid, text)
{i}		text = ok and res or text
{i}	end
{i}	selfSay(text, cid, false)
{i}end'''


def patch(text):
    """(new text, status): 'patched', 'already' or 'nothing' (the stock block is not there)"""
    if MARKER in text:
        return text, 'already'
    first, gate = LOCALS.search(text), GATE.search(text)
    no = REFUSED.search(text, gate.end()) if gate else None
    if not first or not gate or not no or first.start() > gate.start() or no.group(1) != gate.group(1):
        return text, 'nothing'
    if re.search(r'\bfunction\b', text[gate.end():no.start()]):   # the else of another function
        return text, 'nothing'
    nl = '\r\n' if '\r\n' in text else '\n'
    head = HELPERS.format(i=first.group(1), marker=MARKER, ms=round(float(first.group(2)) * 1000), words=WORDS).replace('\n', nl)
    i, deep = gate.group(1), no.group(2)
    return (text[:first.start()] + head + text[first.end():gate.start()]
            + nl.join((i + 'local now = buyClock()', i + 'if mayBuy(cid, now) then'))
            + text[gate.end():no.start()] + nl.join((i + 'else', deep + 'sayTooSoon(cid, now)', deep + 'return false')) + text[no.end():]), 'patched'


def main(argv):
    args = list(argv)
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 1
    path = os.path.join(args[0], *FILE)
    if not os.path.isfile(path):
        print('%s: no %s' % (args[0], '/'.join(FILE)))
        return 1
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        text = f.read()
    new, status = patch(text)
    if status == 'patched' and not dry:
        with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.write(new)
    print('npchandler.lua: %s%s' % ({'patched': 'two purchases 0.8 s apart go through, one that comes sooner is refused with a word',
                                     'already': 'already patched',
                                     'nothing': 'WARNING: the stock wait of onBuy was not found, nothing changed'}[status],
                                    ' (dry run)' if dry and status == 'patched' else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
