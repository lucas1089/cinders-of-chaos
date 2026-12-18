#!/usr/bin/env python3
"""Map audit fixes of 2026-12-16 on the base map (server/README.md "Map audit fixes (O1043)"), idempotent.

usage: python3 -I server/tools/patch_map_audit_fixes.py DATA_DIR [--dry-run] [--map FILE] [--out FILE] [--rows FILE]

tools/map_audit_fixes.csv lists each change (x, y, z, action, item, with, text, why). Three actions, each on one tile:
  add     the item goes on top of the tile, which must hold the item `with` (the wall a sign hangs on, the floor a lamp
          stands on); `text` gives it a text attribute (a sign that names the shop). A tile that holds `item` already is
          left as it is.
  remove  every copy of `item` on the tile goes (an invisible blocker over a walkway); a copy with an attribute (action id,
          unique id, text, anything) is refused. A tile without the item is left as it is.
  swap    the one copy of `with` on the tile becomes `item` in its place, its attributes kept byte for byte (a closed door
          that a ramp lands on becomes the open door of its pair). A tile that holds `item` and no `with` is left.
The rows may name house tiles: the tile is rewritten in the map bytes, its house id, flags and every other item untouched.
The tool refuses the whole run (nothing written) when a tile is not what its row expects: no tile, `with` missing or twice
for a swap, an add or swap that puts a door, teleport or floor change on the map, a blocking add on a walkable tile that is
a spawn centre or a creature's place, or that cuts the walk (the walkable neighbours must stay joined through the 7 x 7
tiles around it with every listed blocking add in the way), a text that is not Latin-1 or over 200 characters.
DATA_DIR is the server's data folder (world/<map>.otbm, items/items.otb, items/items.xml). Install step `auditfixes`,
after `decorflamesmap`; a base map step (skipped on a generated world). The map goes through <map>.otbm.tmp and the map
write guard (map_write_guard.py, README "Map write guard (O512)": only the listed tiles may differ, each exactly the bytes
the tool meant), <map>.otbm.bak is written first when missing. --dry-run lists and writes nothing; --out writes the new map
there. Exit 0 on success, 1 on a refusal.
Python 3 and numpy (tools/map/otbm.py). Test: tools/patch_map_audit_fixes_test.py (synthetic map, a guard refusal case).
"""
import csv
import os
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
ROOT = os.path.dirname(SERVER)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'map'))

import map_write_guard as MG  # noqa: E402

ROWS = os.path.join(HERE, 'map_audit_fixes.csv')
ACTIONS = ('add', 'remove', 'swap')
T_AREA, T_TILE, T_HOUSETILE, T_ITEM = 4, 5, 14, 6
A_TEXT = 6
TEXT_MAX = 200
BOX = 3
STEPS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


class AuditFixError(Exception):
    pass


class Kinds:
    """grounds (otb group 1), blocking items (flag block solid), and the ids a row never puts on the map: doors,
    teleports, floor changes"""

    def __init__(self, grounds, solid, banned, names=None):
        self.grounds, self.solid, self.banned = set(grounds), set(solid), set(banned)
        self.names = names or {}

    def name(self, i):
        return self.names.get(i) or 'item %d' % i

    @classmethod
    def from_data(cls, data_dir):
        import numpy as np
        from itemdb import ItemDB, C
        otb = os.path.join(data_dir, 'items', 'items.otb')
        xml = os.path.join(data_dir, 'items', 'items.xml')
        if not os.path.isfile(otb):
            raise AuditFixError('no %s' % otb)
        db = ItemDB(otb, xml if os.path.isfile(xml) else None)
        banned = set(int(i) for i in np.flatnonzero((db.group == 7) | (db.cls == C['door']) | (db.cls == C['floorchg'])))
        banned |= set(int(i) for i in np.flatnonzero(db.floorchange))
        names = {i: db.name[i] for i in range(len(db.name)) if db.name[i]}
        return cls((int(i) for i in np.flatnonzero(db.group == 1)), (int(i) for i in np.flatnonzero(db.flags & 1)),
                   banned, names)


def read_rows(path=ROWS):
    """[dict(pos, action, item, with_, text, why)] of tools/map_audit_fixes.csv (lines starting with # are notes)"""
    out, seen = [], set()
    with open(path, encoding='utf-8') as f:
        for r in csv.DictReader(line for line in f if not line.startswith('#')):
            try:
                pos = (int(r['x']), int(r['y']), int(r['z']))
                item = int(r['item'])
                w = int(r['with']) if (r.get('with') or '').strip() else None
            except (KeyError, ValueError, TypeError):
                raise AuditFixError('map_audit_fixes.csv: bad row %s' % dict(r))
            act = (r.get('action') or '').strip()
            text = (r.get('text') or '').strip()
            if act not in ACTIONS:
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: action %r is not one of %s' % (pos + (act, ', '.join(ACTIONS))))
            if (act == 'remove') != (w is None):
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: an add or swap names `with`, a remove does not' % pos)
            if text and act != 'add':
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: only an add carries a text' % pos)
            if len(text) > TEXT_MAX:
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: the text is over %d characters' % (pos + (TEXT_MAX,)))
            try:
                text.encode('latin-1')
            except UnicodeEncodeError:
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: the text is not Latin-1' % pos)
            if (pos, item) in seen:
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d item %d is named twice' % (pos + (item,)))
            if not (r.get('why') or '').strip():
                raise AuditFixError('map_audit_fixes.csv: %d,%d,%d: say why' % pos)
            seen.add((pos, item))
            out.append(dict(pos=pos, action=act, item=item, with_=w, text=text, why=r['why'].strip()))
    return out


def spawn_spots(data_dir, map_path):
    """{(x, y, z)} of the spawn file: every spawn centre and every creature's place (monsters and NPCs)"""
    import xml.etree.ElementTree as ET
    base = os.path.splitext(os.path.basename(map_path))[0]
    path = os.path.join(os.path.dirname(map_path), base + '-spawn.xml')
    if not os.path.isfile(path):
        return set()
    out = set()
    for sp in ET.parse(path).getroot().iter('spawn'):
        try:
            cx, cy, cz = int(sp.get('centerx')), int(sp.get('centery')), int(sp.get('centerz'))
        except (TypeError, ValueError):
            continue
        out.add((cx, cy, cz))
        for c in sp:
            try:
                out.add((cx + int(c.get('x')), cy + int(c.get('y')), int(c.get('z', cz))))
            except (TypeError, ValueError):
                pass
    return out


# ---------------------------------------------------------------- the map bytes

def _unesc(b):
    out, i = bytearray(), 0
    while i < len(b):
        if b[i] == MG.FD:
            i += 1
        out.append(b[i])
        i += 1
    return bytes(out)


def _esc(b):
    return b.replace(b'\xfd', b'\xfd\xfd').replace(b'\xfe', b'\xfd\xfe').replace(b'\xff', b'\xfd\xff')


def tile_spans(data, positions):
    """{pos: (start, end)} of the tile nodes (plain and house tiles) at `positions`; end is the index of its closing FF"""
    import numpy as np
    want = set(positions)
    if not want:
        return {}
    a = np.frombuffer(data, np.uint8)
    mk, _esc_at = MG._markers(a)
    mk = mk[mk >= 4]
    is_start = a[mk] == MG.FE
    depth = np.cumsum(np.where(is_start, 1, -1))
    bases = {(x & 0xFF00, y & 0xFF00, z) for x, y, z in want}
    s4 = np.flatnonzero(is_start & (depth == 4))
    e4 = np.flatnonzero(~is_start & (depth == 3))
    e3 = np.flatnonzero(~is_start & (depth == 2))
    out = {}
    for k in np.flatnonzero(is_start & (depth == 3)).tolist():
        off = int(mk[k])
        if a[off + 1] != T_AREA:
            continue
        head = MG._unesc_head(data, off + 2, 5)
        if len(head) < 5:
            continue
        bx, by, bz = struct.unpack('<HHB', bytes(head))
        if (bx, by, bz) not in bases:
            continue
        end = e3[np.searchsorted(e3, k)]
        for j in s4[np.searchsorted(s4, k):np.searchsorted(s4, end)].tolist():
            s = int(mk[j])
            if int(a[s + 1]) not in (T_TILE, T_HOUSETILE):
                continue
            xy = MG._unesc_head(data, s + 2, 2)
            pos = (bx + xy[0], by + xy[1], bz)
            if pos in want:
                out[pos] = (s, int(mk[e4[np.searchsorted(e4, j)]]))
    return out


def split_tile(raw):
    """a tile node's bytes (escaped, FE .. FF) -> (head bytes up to the first child, [child node bytes], b'\\xff')"""
    kids, depth, i, head_end, start = [], 0, 0, None, None
    while i < len(raw):
        c = raw[i]
        if c == MG.FD:
            i += 2
            continue
        if c == MG.FE:
            depth += 1
            if depth == 2:
                start = i
                if head_end is None:
                    head_end = i
        elif c == MG.FF:
            depth -= 1
            if depth == 1:
                kids.append(raw[start:i + 1])
            elif depth == 0:
                if i != len(raw) - 1:
                    raise AuditFixError('a tile node ends before its last byte')
                if head_end is None:
                    head_end = i
                return raw[:head_end], kids, raw[i:]
        i += 1
    raise AuditFixError('a tile node is not closed')


def kid_payload(kid):
    """(unescaped item payload: 06 id attrs, the rest of the node after the payload: its own children and FF)"""
    i = 1
    while i < len(kid) and kid[i] not in (MG.FE, MG.FF):
        i += 2 if kid[i] == MG.FD else 1
    return _unesc(kid[1:i]), kid[i:]


def kid_id(kid):
    pl, _rest = kid_payload(kid)
    if len(pl) < 3 or pl[0] != T_ITEM:
        return None
    return struct.unpack_from('<H', pl, 1)[0]


def kid_plain(kid):
    pl, rest = kid_payload(kid)
    return len(pl) == 3 and rest == b'\xff'


def inline_ground(head):
    """the ground id a tile keeps in its own attributes (A_ITEM), or None"""
    pl = _unesc(head[1:])
    q = 3 + (4 if pl[0] == T_HOUSETILE else 0)
    while q < len(pl):
        if pl[q] == 3 and q + 5 <= len(pl):
            q += 5
        elif pl[q] == 9 and q + 3 <= len(pl):
            return struct.unpack_from('<H', pl, q + 1)[0]
        else:
            return None
    return None


def new_item(item, text=''):
    pl = bytes([T_ITEM]) + struct.pack('<H', item)
    if text:
        t = text.encode('latin-1')
        pl += bytes([A_TEXT]) + struct.pack('<H', len(t)) + t
    return b'\xfe' + _esc(pl) + b'\xff'


def apply_rows(raw, rows):
    """the tile node bytes with the rows of one tile applied in order; -> (new bytes, [why refused], [kept rows])"""
    head, kids, tail = split_tile(raw)
    ground = inline_ground(head)
    bad, kept = [], []
    for r in rows:
        ids = [kid_id(k) for k in kids]
        item, w = r['item'], r['with_']
        if r['action'] == 'add':
            if item in ids:
                kept.append(r)
            elif w not in ids and w != ground:
                bad.append('the tile holds no %d to put %d on' % (w, item))
            else:
                kids.append(new_item(item, r['text']))
        elif r['action'] == 'remove':
            at = [j for j, i in enumerate(ids) if i == item]
            if not at and item == ground:
                bad.append('the %d is the tile\'s own ground' % item)
            elif not at:
                kept.append(r)
            elif any(not kid_plain(kids[j]) for j in at):
                bad.append('a %d on the tile carries attributes or items' % item)
            else:
                kids = [k for j, k in enumerate(kids) if j not in set(at)]
        else:
            at = [j for j, i in enumerate(ids) if i == w]
            if not at and w == ground:
                bad.append('the %d is the tile\'s own ground' % w)
            elif not at and item in ids:
                kept.append(r)
            elif len(at) != 1:
                bad.append('the tile holds %d of %d, not one' % (len(at), w))
            else:
                pl, rest = kid_payload(kids[at[0]])
                kids[at[0]] = b'\xfe' + _esc(pl[:1] + struct.pack('<H', item) + pl[3:]) + rest
    return head + b''.join(kids) + tail, bad, kept


# ---------------------------------------------------------------- checks on the parsed map

def walkable(stack, kinds):
    return bool(stack) and stack[0] in kinds.grounds and not any(i in kinds.solid for i in stack)


def walk_cut(stacks, p, kinds, blocked):
    """why a blocking item on walkable tile p cuts the walk, or None: its walkable neighbours stay joined around it"""
    x0, y0, z = p
    box = {(x0 + dx, y0 + dy, z) for dx in range(-BOX, BOX + 1) for dy in range(-BOX, BOX + 1)}
    ok = {q for q in box if q not in blocked and walkable(stacks(q) or [], kinds)}
    ends = [(x0 + dx, y0 + dy, z) for dx, dy in STEPS4 if (x0 + dx, y0 + dy, z) in ok]
    if len(ends) < 2:
        return None if ends else 'no walkable neighbour'
    seen, todo = {ends[0]}, [ends[0]]
    while todo:
        x, y, _z = todo.pop()
        for dx, dy in STEPS4:
            q = (x + dx, y + dy, z)
            if q in ok and q not in seen:
                seen.add(q)
                todo.append(q)
    lost = [q for q in ends if q not in seen]
    return ('the way past it is cut (%d,%d,%d)' % lost[0]) if lost else None


def check_rows(stacks, rows, kinds, spots):
    """why each row cannot go on the map as the parsed tiles are now: [(row, why)]"""
    bad = []
    blocked = {r['pos'] for r in rows if r['action'] == 'add' and r['item'] in kinds.solid}
    for r in rows:
        p, st = r['pos'], stacks(r['pos'])
        if st is None:
            bad.append((r, 'no tile'))
            continue
        if r['action'] in ('add', 'swap') and r['item'] in kinds.banned and r['item'] not in st:
            if not (r['action'] == 'swap' and r['with_'] in kinds.banned):
                bad.append((r, 'it would put a door, teleport or floor change on the map'))
                continue
        if r['action'] == 'add' and r['item'] in kinds.solid and r['item'] not in st and walkable(st, kinds):
            if p in spots:
                bad.append((r, "a spawn centre or a creature's place"))
                continue
            why = walk_cut(stacks, p, kinds, blocked)
            if why:
                bad.append((r, why))
    return bad


def plan(data, stacks, rows, kinds, spots, log):
    """-> (new map bytes, {pos: new raw tile node}, dict(done, kept)); raises AuditFixError naming every refused row"""
    bad = ['%d,%d,%d %s %d: %s' % (r['pos'] + (r['action'], r['item'], why)) for r, why in check_rows(stacks, rows, kinds, spots)]
    by_pos = {}
    for r in rows:
        by_pos.setdefault(r['pos'], []).append(r)
    spans = tile_spans(data, by_pos)
    cuts, expect, res = [], {}, dict(done=0, kept=0)
    for p, prow in sorted(by_pos.items()):
        if p not in spans:
            if not any(b.startswith('%d,%d,%d ' % p) for b in bad):
                bad.append('%d,%d,%d: no tile node in the map file' % p)
            continue
        s, e = spans[p]
        raw = data[s:e + 1]
        new, why, kept = apply_rows(raw, prow)
        bad += ['%d,%d,%d: %s' % (p + (w,)) for w in why]
        res['kept'] += len(kept)
        for r in prow:
            if r not in kept and not why:
                res['done'] += 1
                log('%d,%d,%d: %s %s%s - %s' % (p + (r['action'], kinds.name(r['item']),
                                                     (' "%s"' % r['text']) if r['text'] else '', r['why'])))
        if new != raw:
            cuts.append((s, e, new))
            expect[p] = new
    if bad:
        raise AuditFixError('%d row(s) are not what the map holds; nothing written: %s' % (len(bad), '; '.join(bad)))
    return splice(data, cuts), expect, res


def splice(data, cuts):
    """the map bytes with each (start, end, new tile node) put in place of data[start:end + 1]"""
    out, at = bytearray(), 0
    for s, e, raw in sorted(cuts):
        out += data[at:s] + raw
        at = e + 1
    out += data[at:]
    return bytes(out)


def map_stacks(m):
    """a function pos -> [item ids] of the parsed map (None when there is no tile)"""
    def stacks(p):
        i = m.find(*p)
        if i is None or i < 0:
            return None
        return [int(a) for a in m.stack(i)]
    return stacks


def run(data_dir, dry=False, map_path=None, out=None, rows_path=ROWS, kinds=None, log=print):
    if map_path is None:
        import patch_base_towns
        map_path = patch_base_towns.map_path(data_dir)
    if not map_path or not os.path.isfile(map_path):
        raise AuditFixError('no world map in %s/world' % data_dir)
    data = open(map_path, 'rb').read()
    if data[:2] == b'\x1f\x8b':
        raise AuditFixError('the world map is compressed; unpack it first')
    if kinds is None:
        kinds = Kinds.from_data(data_dir)
    rows = read_rows(rows_path)
    import otbm
    m = otbm.load_otbm(map_path)
    new, expect, res = plan(data, map_stacks(m), rows, kinds, spawn_spots(data_dir, map_path), log)
    log('map audit fixes: %d done, %d there already (%d rows)' % (res['done'], res['kept'], len(rows)))
    if not expect:
        log('map audit fixes: nothing to do')
        return res
    if dry and not out:
        log('dry run: nothing written')
        return res
    target = out or map_path
    tmp = target + '.tmp'
    with open(tmp, 'wb') as fh:
        fh.write(new)
    MG.verify(AuditFixError, map_path, tmp, log=log, change=set(expect), expect=expect)
    if not out:
        bak = map_path + '.bak'
        if not os.path.exists(bak):
            shutil.copyfile(map_path, bak)
            log('backup %s' % bak)
    os.replace(tmp, target)
    log('map audit fixes: %d tile(s) written to %s' % (len(expect), target))
    return res


def main(argv):
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a == '--dry-run':
            opts[a] = True
        elif a in ('--map', '--out', '--rows'):
            if i + 1 >= len(argv):
                print('%s needs a value' % a)
                return 1
            opts[a] = argv[i + 1]
            i += 1
        elif a in ('-h', '--help'):
            print(__doc__)
            return 0
        elif a.startswith('-'):
            print('unknown option %s' % a)
            return 1
        else:
            pos.append(a)
        i += 1
    if len(pos) != 1:
        print(__doc__)
        return 1
    try:
        run(pos[0], dry=opts.get('--dry-run', False), map_path=opts.get('--map'), out=opts.get('--out'),
            rows_path=opts.get('--rows', ROWS))
    except (AuditFixError, OSError) as e:
        print('refused: %s' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
