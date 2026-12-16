#!/usr/bin/env python3
"""New looks of the base NPCs (O1035): town NPCs that move while they stand and do not look like monsters. install_all.py step
`npclooks`.

usage: python3 -I install_npc_looks.py DATA_DIR [--table CSV] [--dry-run]
       python3 -I install_npc_looks.py --write-facts TIBIA.DAT [--table CSV]   # server/data/npc/npc_look_facts.csv

Owner 2026-12-16: "Pode trocar os looks dos NPCs." The base NPCs stood on stock outfits without an idle animation, on the looks of
hunt monsters (a monk, a witch, a necromancer in town), on imported looks that lean hard, or on an item (a skull for a rune vendor).
server/data/npc/npc_looks.csv names, for each NPC by the name players see (the Chaos name, so the step runs after `npcnames`), the look
it has in the base data (`old_look`: a look type, or `item:ID` for an NPC drawn as an item) and the new one: a player outfit with a
moving idle group at the client pair of the row (`pair`, 0 for every pair), with its head, body, legs and feet colours and addons. The
colours differ per town: no two NPCs of one town wear the same look in the same colours. The `reason` column says what the NPC is and
why the look fits.

For every NPC file of DATA_DIR/npc whose <npc name="..."> is a row (the files this repository installs, server/data/npc, are ours and
are skipped: their looks are set in the repository):
  * the first <look .../> element becomes <look type="NEW" head=".." body=".." legs=".." feet=".." addons=".." />, its indentation
    kept, when the file wears the row's old look;
  * a file that already wears the new look is left alone (a second run changes nothing);
  * a file that wears some other look is left alone and listed (another step or a hand changed it: the row needs a look);
  * a row with no NPC file is listed (WARNING), as is a row whose pair is above config.lua chaosClientPair.
After the rows, every NPC file of DATA_DIR/npc (ours too) is read again with its new look: two NPCs of different names on one
full look (type, colours, addons, mount) are listed as WARNING, unless the look is a row of npc_look_same.csv (a race or
creature look with no colour mask, where colours cannot tell two NPCs apart). Owner 2026-12-16: "Alguns estão repetidos. Se
assegure de não fazer 2 iguais."
--dry-run writes nothing. --write-base DATA_DIR writes npc_look_base.csv from an installed base (sha256 of each shown NPC name and
its full look, no name in clear), so npc_looks_test.py holds the whole set of NPCs to that rule in CI. --write-facts reads the live dat and writes, for every new look of the table, whether it moves while it
stands (audit_idle_looks.idle_info), its layers and addon patterns: npc_looks_test.py holds the table to those facts and keeps every
new look off the hunt monsters (README "NPC looks (O1035)").
"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import base_rename_lib as L  # noqa: E402
import client_pair  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
TABLE = os.path.join(REPO, 'server', 'data', 'npc', 'npc_looks.csv')
FACTS = os.path.join(REPO, 'server', 'data', 'npc', 'npc_look_facts.csv')
BASE_LOOKS = os.path.join(REPO, 'server', 'data', 'npc', 'npc_look_base.csv')
SAME = os.path.join(REPO, 'server', 'data', 'npc', 'npc_look_same.csv')
BASE_HEADER = ['name_sha256', 'look', 'head', 'body', 'legs', 'feet', 'addons', 'mount']
HEADER = ['npc', 'old_look', 'look', 'head', 'body', 'legs', 'feet', 'addons', 'pair', 'group', 'reason']
FACTS_HEADER = ['look', 'idle', 'phases', 'frames', 'how', 'layers', 'addon_patterns', 'mask_head', 'mask_body', 'mask_legs',
                'mask_feet']
STEP = 'npclooks'
NAME = re.compile(r'<npc\b[^>]*?\bname="([^"]*)"', re.I)
LOOK = re.compile(r'<look\b[^>]*?/>', re.I)
ATTR = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
FIELDS = ('head', 'body', 'legs', 'feet', 'addons')


def read_table(path=TABLE):
    """[row dict] with ints for the look fields"""
    out = []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            row = dict(r)
            for k in ('look',) + FIELDS + ('pair',):
                row[k] = int(r[k])
            out.append(row)
    return out


def look_of(text):
    """the old_look form of the first <look> of an NPC file: '128', 'item:2229' or None"""
    m = LOOK.search(text)
    if not m:
        return None
    a = dict((k.lower(), v) for k, v in ATTR.findall(m.group(0)))
    if a.get('type') and a['type'] != '0':
        return a['type']
    if a.get('typeex'):
        return 'item:' + a['typeex']
    return a.get('type')


def wears(text, row):
    """True when the first <look> already is the row's new look with its colours and addons"""
    m = LOOK.search(text)
    if not m:
        return False
    a = dict((k.lower(), v) for k, v in ATTR.findall(m.group(0)))
    want = dict(type=str(row['look']), **{k: str(row[k]) for k in FIELDS})
    return all(a.get(k) == v for k, v in want.items()) and not a.get('typeex')


def full_look(text):
    """the full look of the first <look> of an NPC file: (type, head, body, legs, feet, addons, mount) as ints, or
    ('item:ID',) for an NPC drawn as an item, or None"""
    m = LOOK.search(text)
    if not m:
        return None
    a = dict((k.lower(), v) for k, v in ATTR.findall(m.group(0)))
    if a.get('typeex') and a.get('type', '0') in ('', '0'):
        return ('item:' + a['typeex'],)

    def num(k):
        try:
            return int(a.get(k) or 0)
        except ValueError:
            return 0
    return tuple(num(k) for k in ('type', 'head', 'body', 'legs', 'feet', 'addons', 'mount'))


APART = 90   # RGB distance of two outfit colours a player tells apart on a small part of the map (40 / 41 are 32, the greys
#              114 / 95 are 62, 121 / 123 are 85, 114 / 76 are 126)
FULL = 150   # a part counts all its pixels from this distance on
SEEN = 90    # mask pixels (south idle frame) whose colour must change for two NPCs on one look to read as two
_FACTS = {}


def rgb(c):
    """the client's outfit colour (id 0..132) as RGB (compose_outfit.outfit_colour)"""
    if c >= 19 * 7:
        c = 0
    if c % 19:
        h = c % 19 / 18.0
        s, v = {0: (0.25, 1.0), 1: (0.25, 0.75), 2: (0.5, 0.75), 3: (0.667, 0.75), 4: (1.0, 1.0), 5: (1.0, 0.75),
                6: (1.0, 0.5)}[c // 19]
    else:
        h, s, v = 0.0, 0.0, 1 - c / 19 / 7
    if v == 0:
        return (0, 0, 0)
    if s == 0:
        g = int(v * 255)
        return (g, g, g)
    if h < 1 / 6:
        r, b = v, v * (1 - s); g = b + (v - b) * 6 * h
    elif h < 2 / 6:
        g, b = v, v * (1 - s); r = g - (v - b) * (6 * h - 1)
    elif h < 3 / 6:
        g, r = v, v * (1 - s); b = r + (v - r) * (6 * h - 2)
    elif h < 4 / 6:
        b, r = v, v * (1 - s); g = b - (v - r) * (6 * h - 3)
    elif h < 5 / 6:
        b, g = v, v * (1 - s); r = g + (v - g) * (6 * h - 4)
    else:
        r, g = v, v * (1 - s); b = r - (v - g) * (6 * h - 5)
    return (int(r * 255), int(g * 255), int(b * 255))


def colour_gap(a, b):
    ra, rb = rgb(a), rgb(b)
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** 0.5


def apart(a, b, same=None, facts=None, need=SEEN):
    """True when two full looks read as two NPCs: another look type (or item), other addons or mount, or colours a player
    sees. Colours count by the mask pixels of each part (npc_look_facts.csv mask_*, the south idle frame): a part whose
    colour moves by APART or more counts its pixels, scaled up to a full count at FULL; two NPCs are apart at `need` (SEEN)
    pixels or more (the Everblight hood is 98 pixels, its body 41: a new body colour alone does not tell two hooded merchants
    apart, nor a hood one grey step darker). A look of
    `same` (no colour mask): colours do not count. A look without facts: the body APART away or two parts"""
    if a is None or b is None or a[0] != b[0]:
        return True
    if len(a) < 7 or len(b) < 7:
        return a != b
    if a[5:] != b[5:]:
        return True
    if same is not None and str(a[0]) in same:
        return False
    if facts is None:
        if not _FACTS:
            _FACTS.update(load_facts())
        facts = _FACTS
    gaps = [colour_gap(x, y) for x, y in zip(a[1:5], b[1:5])]
    f = facts.get(a[0])
    if f is None or not f.get('mask_body'):
        hits = [g >= APART for g in gaps]
        return hits[1] or sum(hits) >= 2
    seen = sum(int(f[k]) * min(g, FULL) / FULL for k, g in zip(('mask_head', 'mask_body', 'mask_legs', 'mask_feet'), gaps)
               if g >= APART)
    return seen >= need


def clashes(entries, same=None):
    """[(name, name, look, look)] of two NPCs of different names whose looks are not apart (looks of `same` left out: they
    may repeat); a name met twice counts once"""
    same = read_same() if same is None else same
    by_type = {}
    seen = set()
    for name, lk in entries:
        if lk is None or (name.lower(), lk) in seen:
            continue
        seen.add((name.lower(), lk))
        by_type.setdefault(lk[0], []).append((name, lk))
    out = []
    for t, items in sorted(by_type.items(), key=lambda kv: str(kv[0])):
        if str(t) in same:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (na, la), (nb, lb) = items[i], items[j]
                if na.lower() != nb.lower() and not apart(la, lb):
                    out.append((na, nb, la, lb))
    return out


def read_same(path=SAME):
    """{look: reason} of the looks two NPCs may share (no colour mask): a look type '66' or an item look 'item:14898'"""
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, newline='', encoding='utf-8')):
            out[r['look']] = r['reason']
    return out


def duplicates(entries, same=None):
    """entries [(name, full look)] -> [(look, [names])] of the looks two or more NPCs of different names share; a name
    met twice (one NPC in several files) counts once; looks of `same` are left out"""
    same = read_same() if same is None else same
    by = {}
    for name, lk in entries:
        if lk is None:
            continue
        names = by.setdefault(lk, [])
        if name.lower() not in [n.lower() for n in names]:
            names.append(name)
    return sorted(((lk, sorted(v)) for lk, v in by.items() if len(v) > 1 and str(lk[0]) not in same),
                  key=lambda kv: str(kv[0]))


def final_entries(data_dir, rows, pair=None):
    """[(shown name, full look)] of every NPC file of DATA_DIR/npc once the rows are applied (in memory: the dry run sees
    the same set)"""
    have_pair = client_pair.recorded(data_dir) if pair is None else pair
    by_name = {r['npc'].lower(): r for r in rows if not r['pair'] or (have_pair is not None and have_pair >= r['pair'])}
    own = L.own_npc_files()
    npc_dir = os.path.join(data_dir, 'npc')
    out = []
    if not os.path.isdir(npc_dir):
        return out
    for f in sorted(os.listdir(npc_dir)):
        if not f.endswith('.xml'):
            continue
        text = L.read(os.path.join(npc_dir, f))
        m = NAME.search(text)
        if not m:
            continue
        row = by_name.get(m.group(1).lower())
        if row and f not in own:
            text = rewrite(text, row)[0]
        out.append((m.group(1), full_look(text)))
    return out


def name_hash(name):
    import hashlib
    return hashlib.sha256(name.lower().encode('utf-8')).hexdigest()


def write_base(data_dir, path=BASE_LOOKS):
    """npc_look_base.csv from an installed base: every NPC file but ours, its shown name hashed"""
    own = L.own_npc_files()
    rows = set()
    npc_dir = os.path.join(data_dir, 'npc')
    for f in sorted(os.listdir(npc_dir)):
        if not f.endswith('.xml') or f in own:
            continue
        text = L.read(os.path.join(npc_dir, f))
        m = NAME.search(text)
        lk = full_look(text) if m else None
        if lk is None:
            continue
        if isinstance(lk[0], str):
            lk = lk + (0,) * 6
        rows.add((name_hash(m.group(1)),) + tuple(str(x) for x in lk))
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(BASE_HEADER)
        for r in sorted(rows):
            w.writerow(r)
    return len(rows)


def read_base(path=BASE_LOOKS):
    """[(name sha256, full look)] of npc_look_base.csv"""
    out = []
    for r in csv.DictReader(open(path, newline='', encoding='utf-8')):
        if r['look'].startswith('item:'):
            lk = (r['look'],)
        else:
            lk = tuple(int(r[k]) for k in BASE_HEADER[1:])
        out.append((r['name_sha256'], lk))
    return out


def new_look(row):
    return '<look type="%d" head="%d" body="%d" legs="%d" feet="%d" addons="%d" />' % (
        row['look'], row['head'], row['body'], row['legs'], row['feet'], row['addons'])


def rewrite(text, row):
    """(new text, state): state 'done' (already the new look), 'changed', 'other:<look>' or 'nolook'"""
    if wears(text, row):
        return text, 'done'
    have = look_of(text)
    if have is None:
        return text, 'nolook'
    if have != row['old_look'] and have != str(row['look']):
        return text, 'other:' + have
    m = LOOK.search(text)
    return text[:m.start()] + new_look(row) + text[m.end():], 'changed'


def npc_files(npc_dir):
    """{shown name lower: [paths]} of the NPC files that are not ours"""
    own = L.own_npc_files()
    out = {}
    if not os.path.isdir(npc_dir):
        return out
    for f in sorted(os.listdir(npc_dir)):
        if not f.endswith('.xml') or f in own:
            continue
        p = os.path.join(npc_dir, f)
        m = NAME.search(L.read(p))
        if m:
            out.setdefault(m.group(1).lower(), []).append(p)
    return out


def install(data_dir, rows, dry=False, pair=None):
    """-> (changed, done, notes)"""
    have_pair = client_pair.recorded(data_dir) if pair is None else pair
    files = npc_files(os.path.join(data_dir, 'npc'))
    changed, done, notes = [], [], []
    for row in rows:
        if row['pair'] and (have_pair is None or have_pair < row['pair']):
            notes.append('WARNING: %s: its look %d needs client pair %d (recorded %s), left as it is' % (
                row['npc'], row['look'], row['pair'], have_pair))
            continue
        paths = files.get(row['npc'].lower())
        if not paths:
            notes.append('WARNING: %s: no NPC file with that name in data/npc' % row['npc'])
            continue
        for p in paths:
            text = L.read(p)
            new, state = rewrite(text, row)
            if state == 'changed':
                changed.append(p)
                if not dry:
                    with open(p, 'w', encoding='utf-8', newline='') as f:
                        f.write(new)
            elif state == 'done':
                done.append(p)
            else:
                notes.append('WARNING: %s (%s): wears %s, not the old look %s: left as it is' % (
                    row['npc'], os.path.basename(p), state.split(':', 1)[-1], row['old_look']))
    return changed, done, notes


def mask_areas(t, spr):
    """pixels of the head / body / legs / feet colours in the colour mask of an outfit's south idle frame"""
    g = t.groups[0]
    w, h, _e, layers, px, py, pz = g[:7]
    sprites = g[8]
    out = [0, 0, 0, 0]
    if layers < 2:
        return out
    for hh in range(h):
        for ww in range(w):
            a = spr.sprite(sprites[((((0 * pz) * py * px + (2 if px >= 4 else 0)) * layers + 1) * h + hh) * w + ww])
            if a is None:
                continue
            for y in range(a.shape[0]):
                for x in range(a.shape[1]):
                    r, gg, b, al = (int(v) for v in a[y][x])
                    if not al:
                        continue
                    r, gg, b = r > 128, gg > 128, b > 128
                    k = 0 if (r and gg and not b) else 1 if (r and not gg and not b) else 2 if (gg and not r and not b) \
                        else 3 if (b and not r and not gg) else None
                    if k is not None:
                        out[k] += 1
    return out


def fact_looks(rows):
    """the looks npc_look_facts.csv covers: the table's, our NPC files', the base NPCs' of npc_look_base.csv"""
    looks = {r['look'] for r in rows}
    npc_dir = os.path.join(REPO, 'server', 'data', 'npc')
    for f in L.own_npc_files():
        if f.endswith('.xml') and '/' not in f:
            lk = full_look(L.read(os.path.join(npc_dir, f)))
            if lk and isinstance(lk[0], int):
                looks.add(lk[0])
    if os.path.exists(BASE_LOOKS):
        looks |= {lk[0] for _h, lk in read_base() if isinstance(lk[0], int)}
    return sorted(looks)


def write_facts(dat_path, rows, path=FACTS):
    sys.path.insert(0, os.path.join(REPO, 'client', 'tools', 'sprites'))
    from datspr import Dat, Spr
    import audit_idle_looks as A
    d = Dat(dat_path)
    spr = Spr(os.path.join(os.path.dirname(os.path.abspath(dat_path)), 'Tibia.spr'))
    listed = A.client_list()
    n = 0
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(FACTS_HEADER)
        for lk in fact_looks(rows):
            t = d.outfit(lk)
            if t is None:
                continue
            idle, phases, frames, how = A.idle_info(t, listed)
            w.writerow([lk, 'yes' if idle else 'no', phases, frames, how, t.layers, t.py] + mask_areas(t, spr))
            n += 1
    return n


def load_facts(path=FACTS):
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, newline='', encoding='utf-8')):
            out[int(r['look'])] = r
    return out


def main(argv):
    args = list(argv)
    table = TABLE
    if '--table' in args:
        i = args.index('--table')
        table = args[i + 1]
        del args[i:i + 2]
    if '--write-base' in args:
        i = args.index('--write-base')
        print('npc_look_base.csv: %d NPC looks' % write_base(args[i + 1]))
        return 0
    if '--write-facts' in args:
        i = args.index('--write-facts')
        print('npc_look_facts.csv: %d looks' % write_facts(args[i + 1], read_table(table)))
        return 0
    dry = '--dry-run' in args
    args = [a for a in args if a != '--dry-run']
    if len(args) != 1:
        print(__doc__)
        return 2
    rows = read_table(table)
    changed, done, notes = install(args[0], rows, dry)
    for n in notes:
        print(n)
    for na, nb, la, lb in clashes(final_entries(args[0], rows)):
        print('WARNING: %s %s and %s %s look alike (give one a row of npc_looks.csv, or the look a row of npc_look_same.csv)'
              % (na, la, nb, lb))
    print('%s: %d NPC files %s, %d already on their new look, %d rows' % (
        STEP, len(changed), 'would change' if dry else 'changed', len(done), len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
