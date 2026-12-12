#!/usr/bin/env python3
"""Every class has the same number of attack spells (owner 2026-10-23: "devem ter a mesma quantidade").

Rule of the count: an attack spell is an <instant group="attack"> of server/data/spells/chaos/spells_chaos.xml or a row
of server/data/spells/stock_spells.csv with group attack, once for every vocation that lists it. It is the group the
cooldown ladder, the rotation model, the helper and the spellbook already use, so it counts the snares, Feral
Command, Corpse Explosion and the strikes that carry a debuff. Minions, supports and healing are not counted.

Checks:
 - every one of the 21 vocations has exactly ATTACK_SPELLS (13) attack spells outside the new spell blocks of O982,
   except the classes named in EXCEPTIONS (the Beastmaster, 14, with the owner's reason);
 - O982 (docs/NOVAS_MAGIAS.md, ids 256-444 of server/data/scripts/chaos/new_spells_config.lua): a class's own block holds
   0 or NEW_ATTACKS (5) attack spells, the five in its slots A1-A5; a starting class's five are listed for its two
   ascensions too, and an ascension's own five only for itself. So a class ends at 13, 18 or 23 (the Beastmaster
   one more), and the lots add the blocks one line at a time with CI green between them. With --complete (the switch
   of lot 8) every block must be full: 18 for a starting class, 23 for an ascension;
 - the three classes of a line (a base class and its two ascensions) have the same count once the named exception is
   taken off, and every line the same as the others (this names the line that is off);
 - every attack spell has a vocation list and no vocation outside the 21.
usage: python3 -I tools/ci/check_attack_counts.py [--table] [--complete]   (--table prints the count of every class)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, 'server', 'tools'))
import rotation_sim as R  # noqa: E402
import new_spells as N  # noqa: E402

ATTACK_SPELLS = 13
# The one named exception to the rule (data, so a second one cannot slip in without a reason): class -> (count, reason).
EXCEPTIONS = {
    'Beastmaster': (14, 'owner 2026-11-10: the Beastmaster holds the mines as an extra attack spell, no trade (O455)'),
}


NEW_ATTACKS = 5   # O982: slots A1-A5 of a class block are attack spells


def want_for(cls, want=ATTACK_SPELLS):
    """the attack spell count a class needs: ATTACK_SPELLS, or its named exception"""
    return EXCEPTIONS[cls][0] if want == ATTACK_SPELLS and cls in EXCEPTIONS else want


def counts(spells, new=None):
    """{class: [names of its attack spells]} for the 21 classes of rotation_sim.CLASSES; new=False leaves the O982
    blocks out, new=True keeps only them, None counts all"""
    out = {cls: [] for cls, _, _ in R.CLASSES}
    for s in spells:
        if s['group'] != 'attack':
            continue
        if new is not None and N.is_new(s.get('id')) != new:
            continue
        for v in s['vocations']:
            if v in out:
                out[v].append(s['name'])
    return out


def block_problems(spells, complete=False):
    """O982: the attack spells of the class blocks 256-444 (see the module text)"""
    bad = []
    owners = {}   # block class -> its attack spell rows
    for s in spells:
        cls, slot = N.class_of(s.get('id'))
        if cls is None:
            continue
        if s['group'] == 'attack':
            if slot not in N.CFG['rungs']:
                bad.append('%s (id %d): an attack spell in slot %s of the %s block, attacks are A1-A5' % (
                    s['name'], s['id'], slot, cls))
            owners.setdefault(cls, []).append(s)
        elif slot in N.CFG['rungs']:
            bad.append('%s (id %d): slot %s of the %s block is an attack spell, not %s' % (
                s['name'], s['id'], slot, cls, s['group']))
        meant = {cls} | {c for c, r in N.CFG['classes'].items() if r['line'] == cls and N.CFG['classes'][cls]['tier'] == 'start'}
        for v in s['vocations']:
            if v not in meant:
                bad.append('%s (id %d) of the %s block is listed for %s' % (s['name'], s['id'], cls, v))
        for v in sorted(meant - set(s['vocations'])):
            bad.append('%s (id %d) of the %s block is not listed for %s' % (s['name'], s['id'], cls, v))
    for cls in N.CFG['classes']:
        n = len(owners.get(cls, []))
        if n not in (0, NEW_ATTACKS) or (complete and n != NEW_ATTACKS):
            bad.append('the %s block holds %d attack spells, it needs %s%d' % (
                cls, n, '' if complete else '0 or ', NEW_ATTACKS))
    return bad


def new_want(cls, spells):
    """the O982 attack spells a class should have from the blocks present: its line's starting block, and its own"""
    have = {N.class_of(s.get('id'))[0] for s in spells if s['group'] == 'attack' and N.is_new(s.get('id'))}
    start = N.start_of(cls)
    want = NEW_ATTACKS if start in have else 0
    if start != cls and cls in have:
        want += NEW_ATTACKS
    return want


def problems(spells, want=ATTACK_SPELLS, complete=False):
    """the failures of a list of spell rows (rotation_sim.load_chaos() + load_stock()), as strings"""
    bad = block_problems(spells, complete)
    known = {cls for cls, _, _ in R.CLASSES}
    for s in spells:
        if s['group'] != 'attack':
            continue
        if not s['vocations']:
            bad.append('%s: an attack spell with no vocation' % s['name'])
        for v in s['vocations']:
            if v not in known:
                bad.append('%s: unknown vocation %s' % (s['name'], v))
    have = counts(spells)
    old = counts(spells, new=False)
    for cls, names in have.items():
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            bad.append('%s lists %s twice' % (cls, ', '.join(dup)))
        need = want_for(cls, want)
        if len(old[cls]) != need:
            bad.append('%s has %d attack spells, it needs %d' % (cls, len(old[cls]), need))
        extra = new_want(cls, spells)
        if len(names) != need + extra:
            bad.append('%s has %d attack spells with the new blocks, it needs %d' % (cls, len(names), need + extra))
    lines = {}
    for cls, line, _ in R.CLASSES:
        lines.setdefault(line, []).append(len(old[cls]) - (want_for(cls, want) - want))
    for line, ns in lines.items():
        if len(set(ns)) != 1:
            bad.append('the %s line differs between its base class and its ascensions: %s' % (line, ns))
    return bad


def main(argv):
    spells = R.load_chaos() + R.load_stock()
    if '--table' in argv:
        have, new = counts(spells), counts(spells, new=True)
        for cls, line, _ in R.CLASSES:
            print('%-13s %-12s %2d (new %d)' % (cls, line, len(have[cls]), len(new[cls])))
    bad = problems(spells, complete='--complete' in argv)
    for b in bad:
        print('FAIL', b)
    if bad:
        return 1
    print('check_attack_counts: all %d classes have %d attack spells%s' % (len(R.CLASSES), ATTACK_SPELLS,
          ''.join(', %s %d (%s)' % (c, n, why) for c, (n, why) in sorted(EXCEPTIONS.items()))))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
