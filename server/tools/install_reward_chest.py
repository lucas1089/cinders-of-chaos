#!/usr/bin/env python3
"""Install the Reward Chest's own look into a base server (server/README.md "Reward chests").

usage: python3 -I install_reward_chest.py DATA_DIR [--dry-run]

Every chest a player takes a reward from (the rift's, the Descent's treasure room, the quest chests of the planned areas
and of the base server's quests) used the stock reward chest (server 21584, client 19250: a gold chest on a stone plinth).
Pair 45 appends a look of its own (client id 38657, client/MANIFEST.md "Reward Chest look"); this step makes the server
item that wears it: server id 32310, "reward chest" (2 x 2 tiles).

A third item, server id 32312 "sealed coffer" (O315), wears the same 2 x 2 art (client id 38657) for the rift's Sealed Coffer.
It is not a reward chest: rift_config.lua `coffer.itemId`, action id 47403, never `chest.legacyItemIds` (32310), which the map
step moves to 32311. Two server ids share one client id; the coffer is never traded or sold, and rift.lua sets its name and description.

A second look, one tile big, is installed the same way: pair 47 appends client id 38758 (client/MANIFEST.md "Reward Chest
look, one tile"), server id 32311, also named "reward chest" with the same attributes. Pair 53 redraws client 38758 in place
as a new front-facing chest (client/MANIFEST.md "Reward Chest, front look"): the id stays, so a server that has 32311 needs
nothing new here. Every reward chest is 32311 now (rift, Descent, planned areas, the base map's quest chests and boxes:
rift_config.lua `chest.itemId`); 32310 stays installed as a legacy item type, and tools/patch_reward_chests.py moves the
chests of it that an earlier run put on the map to 32311.

1. data/items/items.otb: a copy of the node of server 21584 (group container, flags, every attribute) with server id 32310
   and client id 38657, another one with server id 32311 and client id 38758 and the coffer's 32312 / 38657 (all: LOOKS). Appended at the end of the root; a node already there with the same bytes is left alone, one with
   other bytes is replaced, a server id that belongs to another client id stops the script (nothing is written).
   items.otb.bak keeps the original the first time; the written file is parsed again and the node checked.
2. data/items/items.xml: their entries of the three items (article "a", name "reward chest", the attributes of 21584's entry: description,
   container size 32, not pickupable, not moveable) between two marker comments before </items>, rewritten when it
   changed. An id with an entry outside the block stops the script.

The ids come from the free block 32310-32319 (32301-32309 are the charms, 32351-32399 the professions). The configs
(rift_config.lua chest, descent_config.lua objects) fall back to 21584 while the id is not installed; the map step
`rewardchests` (patch_reward_chests.py) refuses to run until both ids are in items.otb. A client on a pair before 45 draws
nothing for client id 38657, one before 47 nothing for 38758: ship pair 47 before this step.

O1032 (client pair 122): a fourth item, server id 32313 "reward chest", is the event reward chest: the rift chest and the Descent's
chest (rift_config.lua chest.eventItemId, descent_config.lua objects.chest), so they can wear another look than the quest chests.
Below pair 122 it wears the one-tile look 38758 like 32311. From client_pair.PAIR_CHEST_LOOKS (config.lua chaosClientPair 122 or
more) the nodes take the chest looks of client/tools/sprites/gen_chest_looks.py: 32311 (every quest chest of the map, the planned
areas and the base) the gilded quest chest 48483, the coffer 32312 and 32313 the rune-bound event chest 48484. A node that wears
either look of its id is updated in place, so the step moves a server both ways when the recorded pair changes; the map is not
touched (the chests keep their server ids).

2026-12-17 (owner "no lugar dos que a gente já usa"): the owner's five elemental chests take the place of the O1032 looks.
A fifth item, server id 32314 "reward chest", is the Descent's own chest (descent_config.lua objects.chest; chestOld 32313
then the older ones while it is not installed). From pair 122: 32311 the verdant treasure chest 48487, 32312 the frost chest
48486, 32313 the void crystal chest 48485, 32314 the ember chest 48489 (the shadow chest 48488 is the Cursed Chest's,
install_cursed_chest.py). They are animated: their nodes carry FLAG_ANIMATION, the others do not.

Idempotent: a second run changes nothing.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from install_gems import scan, escape, attr, xml_escape, START, END, A_SERVERID, A_CLIENTID  # noqa: E402
import client_pair  # noqa: E402

STOCK_SID = 21584                # the stock reward chest: container, blocks, not moveable, 2x2
RANGE = (32310, 32319)           # reserved for these items
LOOK = (32310, 38657)            # (server id, client id): pair 45, art_import/reward_chest.csv (2 x 2); a legacy look since pair 53
LOOK_SMALL = (32311, 38758)      # pair 47, art_import/reward_chest_small.csv (1 x 1), redrawn in place by pair 53 (reward_chest_front.csv)
LOOK_COFFER = (32312, 38657)     # the Sealed Coffer (O315): the 2 x 2 art of pair 45 again, an item of its own so the rift's reward chest
                                 # rules (rift_config.lua chest, patch_reward_chests.py legacy 32310) never see a coffer
LOOK_EVENT = (32313, 38758)      # the event reward chest (O1032): the rift chest and the Descent's (rift_config.lua chest.eventItemId,
                                 # descent_config.lua objects.chest); the one-tile look of the quest chests until pair 122
LOOK_DESCENT = (32314, 38758)    # the Descent's own reward chest (2026-12-17): the one-tile look until pair 122, the ember chest from it
LOOKS = (LOOK, LOOK_SMALL, LOOK_COFFER, LOOK_EVENT, LOOK_DESCENT)
# client pair 122 (client_pair.PAIR_CHEST_LOOKS): the owner's elemental chests (client/tools/sprites/gen_elemental_chests.py,
# owner 2026-12-17 "no lugar dos que a gente já usa") - the quest chests (32311) the verdant treasure chest 48487, the Sealed
# Coffer the frost chest 48486, the rift chest the void crystal chest 48485, the Descent's chest the ember chest 48489. They
# replace the two chest looks of O1032 (48483, 48484), which stay in the pair unused. Each is a 2 x 2 idle loop of 12 phases.
CHEST_LOOKS = {32311: 48487, 32312: 48486, 32313: 48485, 32314: 48489}
O1032_LOOKS = {32311: 48483, 32312: 48484, 32313: 48484}   # the first pair 122 looks: a node on one of them is moved on
ANIMATED = set(CHEST_LOOKS.values())   # these nodes carry FLAG_ANIMATION: the server sends the phase byte the client reads
FLAG_ANIMATION = 1 << 24
NAME = 'reward chest'
NAMES = {LOOK_COFFER[0]: 'sealed coffer'}                                       # the other looks are named NAME
DESCRIPTIONS = {LOOK_COFFER[0]: 'A coffer sealed by the rift. Breaking the seal wakes its guards.'}
DEFAULT_ATTRS = (('description', 'This chest contains your rewards earned in battles.'), ('containersize', '32'),
                 ('pickupable', '0'), ('moveable', '0'))
XML_BEGIN = '\t<!-- Chaos Reward Chest look (server/tools/install_reward_chest.py, do not edit by hand) -->\n'
XML_END = '\t<!-- end of the Chaos Reward Chest look -->\n'


def looks(new_looks):
    """((server id, client id), ...) of every look: the pair 122 chest looks when the recorded client pair has them"""
    return tuple((sid, CHEST_LOOKS.get(sid, cid) if new_looks else cid) for sid, cid in LOOKS)


def allowed_clients(sid):
    """the client ids a node of `sid` may wear: its look before pair 122 and the one from it (a server moves both ways)"""
    base = dict(LOOKS)[sid]
    return {base, CHEST_LOOKS.get(sid, base), O1032_LOOKS.get(sid, base)}


def flags_of(stock_flags, cid):
    """the stock flags, with FLAG_ANIMATION for an animated look and without it for a still one"""
    return stock_flags | FLAG_ANIMATION if cid in ANIMATED else stock_flags & ~FLAG_ANIMATION


def node(stock, sid, cid):
    """a copy of the stock node (group, flags, every attribute) with the new server and client id"""
    _s, _e, _sid, _cid, group, flags, attrs = stock
    flags = flags_of(flags, cid)
    body = struct.pack('<I', flags)
    for k, v in attrs:
        if k == A_SERVERID:
            v = struct.pack('<H', sid)
        elif k == A_CLIENTID:
            v = struct.pack('<H', cid)
        body += attr(k, v)
    return bytes([START]) + escape(bytes([group])) + escape(body) + bytes([END])


def patch_otb(data, new_looks=False):
    """(new bytes, notes, [wanted node of each look])"""
    LOOKS = looks(new_looks)
    kids, root_end = scan(data)
    by_sid = {k[2]: k for k in kids}
    stock = by_sid.get(STOCK_SID)
    if stock is None:
        raise SystemExit('items.otb: no stock node %d (the reward chest); nothing written' % STOCK_SID)
    # check every look before anything is changed: a taken id stops the script with nothing written
    for sid, cid in LOOKS:
        assert RANGE[0] <= sid <= RANGE[1], sid
        k = by_sid.get(sid)
        if k is not None and k[3] not in allowed_clients(sid):
            raise SystemExit('items.otb: server id %d already belongs to client id %s, not %d; nothing written'
                             % (sid, k[3], cid))
    notes, wants = [], []
    buf = bytearray(data)
    add = b''
    for sid, cid in LOOKS:
        want = node(stock, sid, cid)
        wants.append(want)
        k = by_sid.get(sid)
        if k is None:
            add += want
            notes.append('items.otb: %s added (server id %d, client id %d)' % (NAME, sid, cid))
        elif data[k[0]:k[1]] != want:
            notes.append('items.otb: %s %d updated' % (NAME, sid))
        else:
            notes.append('items.otb: %s %d present' % (NAME, sid))
    # replace stale nodes from the back so the offsets stay valid, then append the new ones at the end of the root
    for (sid, _cid), want in sorted(zip(LOOKS, wants), key=lambda t: -(by_sid[t[0][0]][0] if t[0][0] in by_sid else -1)):
        k = by_sid.get(sid)
        if k is not None and data[k[0]:k[1]] != want:
            buf[k[0]:k[1]] = want
    if add:
        # root_end moves when a stale node changed its length; both are in `buf`, so find the end again
        _kids, root_end = scan(bytes(buf))
        buf[root_end:root_end] = add
    return bytes(buf), notes, wants


def verify_otb(data, wants, new_looks=False):
    LOOKS = looks(new_looks)
    kids, _ = scan(data)
    by_sid = {k[2]: k for k in kids}
    stock = by_sid[STOCK_SID]
    for (sid, cid), want in zip(LOOKS, wants):
        k = by_sid.get(sid)
        assert k and k[3] == cid and data[k[0]:k[1]] == want, 'reward chest node %d' % sid
        assert k[4] == stock[4] and k[5] == flags_of(stock[5], cid), 'reward chest %d keeps the stock group and flags' % sid
    sids = [x[2] for x in kids]
    assert len(sids) == len(set(sids)), 'duplicate server ids in items.otb'
    return len(kids)


def stock_attrs(text):
    """[(key, value)] of the stock entry's attributes (id= or fromid= / toid= form), else the defaults"""
    for m in re.finditer(r'<item\s+(?:id="(\d+)"|fromid="(\d+)"\s+toid="(\d+)")[^>]*?(?:/>|>(.*?)</item>)', text, re.S):
        if m.group(1) and int(m.group(1)) == STOCK_SID or m.group(2) and int(m.group(2)) <= STOCK_SID <= int(m.group(3)):
            found = re.findall(r'<attribute\s+key="([^"]*)"\s+value="([^"]*)"', m.group(4) or '')
            if found:
                return found
    return list(DEFAULT_ATTRS)


def xml_block(attrs):
    body = ''
    for sid, _cid in LOOKS:
        body += '\t<item id="%d" article="a" name="%s">\n' % (sid, xml_escape(NAMES.get(sid, NAME)))
        for k, v in attrs:
            if k == 'description' and sid in DESCRIPTIONS:
                v = xml_escape(DESCRIPTIONS[sid])
            body += '\t\t<attribute key="%s" value="%s" />\n' % (k, v)
        body += '\t</item>\n'
    return XML_BEGIN + body + XML_END


def patch_xml(text):
    s = text.find(XML_BEGIN)
    if s >= 0:
        e = text.find(XML_END, s)
        if e < 0:
            raise SystemExit('items.xml: Reward Chest start marker without end marker')
        outside = text[:s] + text[e + len(XML_END):]
    else:
        outside = text
    block = xml_block(stock_attrs(outside))
    ranges = [(int(a), int(b)) for a, b in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', outside)]
    for sid, _cid in LOOKS:
        if re.search(r'<item\s+id="%d"' % sid, outside) or any(a <= sid <= b for a, b in ranges):
            raise SystemExit('items.xml: id %d already has an entry outside the Reward Chest block; nothing written' % sid)
    if s >= 0:
        if text[s:e + len(XML_END)] == block:
            return text, 'items.xml: Reward Chest block up to date'
        return text[:s] + block + text[e + len(XML_END):], 'items.xml: Reward Chest block rewritten'
    end = text.rfind('</items>')
    if end < 0:
        raise SystemExit('items.xml: no </items>')
    return text[:end] + block + text[end:], 'items.xml: Reward Chest block added'


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    otb = os.path.join(args[0], 'items', 'items.otb')
    xml = os.path.join(args[0], 'items', 'items.xml')
    if not os.path.exists(otb) or not os.path.exists(xml):
        print('items.otb / items.xml not found in', args[0])
        return 1
    new_looks, why = client_pair.allows(args[0], client_pair.PAIR_CHEST_LOOKS, 'rewardchest chest looks (O1032)')
    print(why if new_looks else 'rewardchest: the quest and event chests keep the reward chest looks (the chest looks of O1032 '
          'need client pair %d)' % client_pair.PAIR_CHEST_LOOKS)
    raw = open(otb, 'rb').read()
    new, notes, wants = patch_otb(raw, new_looks)
    n = verify_otb(new, wants, new_looks)
    for note in notes:
        print(note)
    print('items.otb: verified (%d item nodes)' % n)
    text = open(xml, encoding='utf-8', errors='surrogateescape').read()
    new_text, xnote = patch_xml(text)
    print(xnote)
    if dry:
        print('dry run: nothing written')
        return 0
    if new != raw:
        if not os.path.exists(otb + '.bak'):
            open(otb + '.bak', 'wb').write(raw)
        open(otb, 'wb').write(new)
    if new_text != text:
        open(xml, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new_text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
