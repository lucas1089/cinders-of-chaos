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
--dry-run writes nothing. --write-facts reads the live dat and writes, for every new look of the table, whether it moves while it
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
HEADER = ['npc', 'old_look', 'look', 'head', 'body', 'legs', 'feet', 'addons', 'pair', 'group', 'reason']
FACTS_HEADER = ['look', 'idle', 'phases', 'frames', 'how', 'layers', 'addon_patterns']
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


def write_facts(dat_path, rows, path=FACTS):
    sys.path.insert(0, os.path.join(REPO, 'client', 'tools', 'sprites'))
    from datspr import Dat
    import audit_idle_looks as A
    d = Dat(dat_path)
    listed = A.client_list()
    looks = sorted({r['look'] for r in rows})
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(FACTS_HEADER)
        for lk in looks:
            t = d.outfit(lk)
            if t is None:
                continue
            idle, phases, frames, how = A.idle_info(t, listed)
            w.writerow([lk, 'yes' if idle else 'no', phases, frames, how, t.layers, t.py])
    return len(looks)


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
    print('%s: %d NPC files %s, %d already on their new look, %d rows' % (
        STEP, len(changed), 'would change' if dry else 'changed', len(done), len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
