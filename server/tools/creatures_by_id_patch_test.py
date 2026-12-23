#!/usr/bin/env python3
"""Guard for engine src-patch 0100: creatures are moved, turned and removed by id on the wire (owner report 2026-12-08).

The owner's video: the client drew the own character on one tile while the monsters struck a tile about 3 east and
3 south of it, and the view stopped following. The base engine addressed the moving creature of a 0x6D by its old tile
and its stack position on the server's tile (below index 10). The client looks that index up in its own copy of the
tile; when the copies differ by one thing (O352) the index names an item, the client drops the move ("no creature found
to move"), the map rows of the same packet move its map centre on with the server and the character stays behind for
good. This test
  * replays that on a model of the client (its tile lists, its lookup by stack position or by id, the map centre the
    rows move, the stock repair of Map::setCentralPosition) with the 0x6D form read from the engine code before and
    after the patch: before, the own character is left 3 tiles behind after a few steps over one mismatched tile;
    after, it stands on the server's tile after every step;
  * reads the patch: the only patch numbered 0100, src/protocolgame.cpp only, every removed line is a stack position
    branch of a creature packet, every change carries a patch 0100 comment, no later patch takes it back;
  * applies it with patch -p1 --fuzz=0 to a tree rebuilt from its own context and checks the result: both 0x6D
    writes, the 0x6B turn and the 0x6C creature removal write 0xFFFF and the id, no creature packet writes a position
    and a stack position any more, the canSee rule of a removal below index 10 stays;
  * SRC_TREE=DIR: a dry run on a real source tree with 0001-0099 applied.
Run: python3 -I server/tools/creatures_by_id_patch_test.py (standard library; the apply step needs the patch tool)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0100-creatures-by-id-on-the-wire.patch'
FILES = ['src/protocolgame.cpp']


def hunks(text):
    """{file: [(old lines, new lines)]} from a unified diff"""
    out, cur, old, new = {}, None, None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:].split()[0]
            out[cur] = []
            old = new = None
        elif line.startswith('@@'):
            old, new = [], []
            out[cur].append((old, new))
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff '):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


def own_move_by_id(code):
    """True when the own character's 0x6D (the else branch after the 7 -> 8 floor check) is written by id only"""
    i = code.find('RemoveTileCreature(msg, creature, oldPos, oldStackPos);')
    j = code.find('msg.addPosition(newPos);', i)
    if i < 0 or j < 0:
        return None
    block = code[i:j]
    return 'msg.addPosition(oldPos);' not in block and 'msg.add<uint32_t>(creature->getID());' in block


# ------------------------------------------------------------------ a model of the client
class Client:
    """the client's tiles (lists of things, stack order), its creatures by id, the map centre the rows move, the own
    character's position; parse_move is ProtocolGame::parseCreatureMove, check_centre the stock repair of
    Map::setCentralPosition (only when the character is off its tile)"""

    def __init__(self, tiles, me, pos):
        self.tiles = {p: list(t) for p, t in tiles.items()}
        self.me = me
        self.pos = {me: pos}
        self.centre = pos
        self.dropped = 0

    def thing_at(self, p, stackpos):
        t = self.tiles.get(p, [])
        return t[stackpos] if 0 <= stackpos < len(t) else None

    def parse_move(self, addr, new):
        if addr[0] == 'id':
            thing = addr[1] if addr[1] in self.pos else None
        else:
            thing = self.thing_at(addr[1], addr[2])
        if thing is None or not thing.startswith('creature:'):
            self.dropped += 1  # "no creature found to move"
            return
        self.tiles[self.pos[thing]].remove(thing)
        self.tiles.setdefault(new, []).append(thing)
        self.pos[thing] = new

    def rows(self, new):
        self.centre = new  # 0x65-0x68 move the centre one step with the server

    def check_centre(self):
        p = self.pos[self.me]
        if p != self.centre and self.me not in self.tiles.get(p, []):
            self.tiles.setdefault(self.centre, []).append(self.me)
            self.pos[self.me] = self.centre


def replay(by_id):
    """the owner's case: the character steps south-east 3 times from a tile the client holds one thing more on"""
    me = 'creature:me'
    start = (100, 100, 7)
    # the server's tile: ground, a blood splash, the character (stack position 2); the client also holds a loot item
    # there in front of the character (a thing it stacks in another order, O352), so its stack position 2 is the item
    server_tile = ['ground', 'splash', me]
    client_tiles = {start: ['ground', 'splash', 'item:loot', me]}
    for k in range(1, 4):
        client_tiles[(100 + k, 100 + k, 7)] = ['ground']
    c = Client(client_tiles, me, start)
    server_pos = start
    for k in range(1, 4):
        new = (100 + k, 100 + k, 7)
        stackpos = server_tile.index(me) if server_pos == start else 1
        addr = ('id', me) if by_id else ('pos', server_pos, stackpos)
        c.parse_move(addr, new)
        c.rows(new)
        c.check_centre()
        server_pos = new
    return c, server_pos


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    names = sorted(os.listdir(PATCHES))
    mine = [n for n in names if n.startswith('0100-')]
    check(mine == [NAME], 'one patch 0100: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    h = hunks(text)
    before = '\n'.join('\n'.join(old) for old, _ in h.get('src/protocolgame.cpp', []))
    after = '\n'.join('\n'.join(new) for _, new in h.get('src/protocolgame.cpp', []))

    # the reproduction: the form of the own move read from the code before and after
    form_before, form_after = own_move_by_id(before), own_move_by_id(after)
    check(form_before is False, 'before the patch the own 0x6D is written by stack position below 10')
    check(form_after is True, 'after the patch the own 0x6D is written by id')
    c, server_pos = replay(bool(form_before))
    check(c.pos[c.me] != server_pos and c.dropped >= 1,
          'before: the client drops the move and keeps the character behind (%s vs %s)' % (c.pos[c.me], server_pos))
    check(c.pos[c.me] == (100, 100, 7) and server_pos == (103, 103, 7),
          'before: drawn on the start tile, the server 3 east and 3 south (the video)')
    check(c.centre == server_pos, 'before: the map centre went on with the server')
    c, server_pos = replay(bool(form_after))
    check(c.pos[c.me] == server_pos and c.dropped == 0,
          'after: the character stands on the server tile (%s vs %s)' % (c.pos[c.me], server_pos))

    # the patch text
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    allowed = {'if (stackPos >= 10) {', 'if (stackpos < 10) {', 'if (oldStackPos < 10) {', '} else {', '}', '',
               'msg.add<uint16_t>(0xFFFF);', 'msg.add<uint32_t>(creature->getID());',
               'msg.addPosition(creature->getPosition());', 'msg.addByte(stackPos);', 'msg.addPosition(oldPos);',
               'msg.addByte(oldStackPos);', 'if (!canSee(pos)) {', 'return;', 'NetworkMessage msg;',
               'RemoveTileThing(msg, pos, stackpos);', 'writeToOutputBuffer(msg);'}
    check(all(l in allowed for l in removed), 'only stack position branches removed: %r' % [l for l in removed if l not in allowed])
    check(text.count('patch 0100') >= 5, 'every change carries a patch 0100 comment')
    for n in names:
        if n > NAME:
            other = open(os.path.join(PATCHES, n), encoding='utf-8').read()
            gone = [l for l in other.splitlines() if l.startswith('-') and not l.startswith('---')]
            check(not any('patch 0100' in l for l in gone), 'no later patch removes it: ' + n)

    def check_result(pg, where):
        for m in re.finditer(r'msg\.addByte\(0x6D\);', pg):
            tail = [l.strip() for l in pg[m.end():m.end() + 600].splitlines() if l.strip() and not l.strip().startswith('//')]
            check(tail[:2] == ['msg.add<uint16_t>(0xFFFF);', 'msg.add<uint32_t>(creature->getID());'],
                  where + ': a 0x6D by id: %r' % tail[:2])
        check(len(re.findall(r'msg\.addByte\(0x6D\);', pg)) == 2, where + ': both 0x6D writes')
        turn = pg[pg.find('msg.addByte(0x6B);'):]  # the first 0x6B of the file is the turn (sendCreatureTurn)
        turn = turn[:turn.find('msg.add<uint16_t>(0x63);')]
        check('msg.add<uint16_t>(0xFFFF);' in turn and 'addPosition' not in turn, where + ': the turn by id')
        rtc = pg[pg.find('void ProtocolGame::RemoveTileCreature'):]
        rtc = rtc[:rtc.find('\n}\n')]
        check('RemoveTileThing' not in rtc and 'msg.add<uint32_t>(creature->getID());' in rtc,
              where + ': a creature removal by id')
        srm = pg[pg.find('void ProtocolGame::sendRemoveTileCreature'):]
        srm = srm[:srm.find('\n}\n')]
        check('if (stackpos < 10 && !canSee(pos)) {' in srm and 'RemoveTileThing' not in srm,
              where + ': the removal keeps the canSee rule below index 10, by id')

    if testskip.which('patch'):
        tmp = tempfile.mkdtemp(prefix='p0100_')
        try:
            for f, hs in h.items():
                path = os.path.join(tmp, f)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w', encoding='utf-8') as out:
                    for old, _ in hs:
                        out.write('// filler\n' * 40)
                        out.write('\n'.join(old) + '\n')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                               capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                check_result(open(os.path.join(tmp, 'src/protocolgame.cpp'), encoding='utf-8').read(), 'rebuilt tree')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        tree = testskip.given('SRC_TREE', 'the run on the real server tree')
        if tree:
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-s', '-i', os.path.join(PATCHES, NAME)],
                               cwd=tree, capture_output=True, text=True)
            check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)

    if failures:
        print('%d failure(s)' % len(failures))
        return 1
    print('creatures by id patch (0100): ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
