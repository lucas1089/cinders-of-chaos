#!/usr/bin/env python3
"""Eleven monsters drawn at the game's angle (O847): the monsters move to their outfits 3748-3758 once the client has pair 96.
install_all.py step `obliquemonsters`.

usage: python3 -I install_monster_oblique_looks.py DATA_DIR [--dry-run] [--map CSV]

Owner 2026-12-04: "coloque os novos monstros no jogo". Client pair 96 holds eleven outfits of our own PixelLab drawings from words, drawn at
the oblique view (client/tools/sprites/gen_oblique_monsters.py, README "Oblique monster looks (O847)"): nine hunt monsters (Fury, Elite
Ice Witch, Greater Death Minion, Cobra Assassin, Lizard Magistrate, Ironbound Troll, Ghoul Shaman, Ice Lich, Plague Warbringer, 3x3) and
two world bosses (Kaelgor the Infernal Warlord, Nyxareth the Void Archon, 4x4). server/data/monster/monster_oblique_looks.csv names, for
each, its old look (the one its file in the repository has, or for a base server monster the one the committed bounty pool gives it) and
its new look. The step knows a monster that wears the look an earlier pair's step gave it (a row of monster_recolour_looks.csv,
monster_donor_looks.csv, monster_wst_looks.csv, monster_creature_looks.csv, monster_o619_looks.csv, monster_pixellab_looks.csv,
monster_drive_looks.csv, monster_relook_looks.csv, monster_apex_looks.csv or monster_owner_looks.csv): the new look replaces it. Today
the Ironbound Troll wears its recolour copy 3390 (pair 69), Kaelgor 3345 and Nyxareth 3296 (look swaps of pair 73), the Ghoul Shaman
the owner's 3747 (pair 94).

The repository and base files keep the old look, so a server whose client is on an older pair draws what it always did. This step runs
right after `ownermonsters` (the last step that sets a look of these monsters: it gives the Ghoul Shaman its outfit 3747 and its pool row)
and does, only when config.lua chaosClientPair is 96 or more (client_pair.py PAIR_OBLIQUE_MONSTERS, README "Client pair guard"):
  * the `<look type="OLD">` of the monster's XML file, or the `lookType = OLD` of its Lua file (`monster.outfit`), anywhere under
    DATA_DIR/monster becomes NEW. The colour fields stay: the new outfits have no colour mask and ignore them;
  * the row of the monster in DATA_DIR/scripts/chaos/bounty_pool.lua (`look = OLD`, or an earlier pair's look) becomes `look = NEW`; a
    world boss has no row, and the Ghoul Shaman has one only once `ownermonsters` gave it one (a missing row is passed over).
A monster with no file, or whose look is none of the old one, an earlier pair's look and the new one, stops the step (exit 1). Below pair
96 the step prints a WARNING line and changes nothing; a second run changes nothing. --dry-run writes nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_monster_creature_looks as C  # noqa: E402
import install_monster_donor_looks as D  # noqa: E402
import install_monster_recolour as R  # noqa: E402
import install_monster_relook_looks as L  # noqa: E402
import install_monster_wst_looks as P  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
MAP_DIR = os.path.join(REPO, 'server', 'data', 'monster')
MAP = os.path.join(MAP_DIR, 'monster_oblique_looks.csv')
POOL = R.POOL
MONSTERS = os.path.join('monster')
STEP = 'obliquemonsters'
# the maps of the pairs before: a monster of one of them wears that look when this step meets it
EARLIER = L.EARLIER + (L.MAP, os.path.join(MAP_DIR, 'monster_apex_looks.csv'), os.path.join(MAP_DIR, 'monster_owner_looks.csv'))


def read_map(path=MAP):
    """[(monster, old look, new look)]"""
    return R.read_map(path)


def earlier_looks(paths=EARLIER):
    """{monster: {looks an earlier pair's step gave it}}"""
    return C.earlier_looks(paths)


def later_looks(path=MAP):
    """{monster: new look} of this map: an earlier step that meets it on a second run counts the monster as done"""
    return {name: new for name, _old, new in read_map(path)} if path and os.path.exists(path) else {}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    path = MAP
    if '--map' in args:
        i = args.index('--map')
        path = args[i + 1]
        del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_OBLIQUE_MONSTERS, STEP)
    print(why)
    if not ok:
        return 0
    rows = read_map(path)
    earlier = earlier_looks()
    files = D.definitions(os.path.join(data_dir, MONSTERS), {r[0] for r in rows})
    bad, moved, done, writes = [], 0, 0, []
    for name, old, new in rows:
        if name not in files:
            bad.append('%s: no monster file under %s' % (name, MONSTERS))
            continue
        olds = {old} | earlier.get(name, set())
        for p, kind in files[name]:   # a name defined twice (ours and the base's) moves in both
            with open(p, encoding='utf-8', errors='surrogateescape', newline='') as f:
                text = f.read()
            out, state = (P.retype_xml if kind == 'xml' else P.retype_lua)(text, olds, new)
            if state == 'other':
                m = (R.LOOK_TAG if kind == 'xml' else D.LUA_OUTFIT).search(text)
                bad.append('%s: %s has look %s, the map knows %d and %d' % (name, os.path.relpath(p, data_dir),
                                                                           m.group(2) if m else None, old, new))
            elif state == 'moved':
                moved += 1
                writes.append((p, out))
            else:
                done += 1
    print('monster files: %d moved to their new look, %d already there' % (moved, done))
    pool = os.path.join(data_dir, POOL)
    if os.path.exists(pool):
        with open(pool, encoding='utf-8', errors='surrogateescape', newline='') as f:
            text = f.read()
        out, pm, pd = C.retype_pool(text, rows, earlier)
        print('bounty_pool.lua: %d rows moved to their new look, %d already there' % (pm, pd))
        if out != text:
            writes.append((pool, out))
    else:
        print('bounty_pool.lua: not installed, skipped')
    for line in bad:
        print('ERROR', line)
    if bad:
        return 1
    if dry:
        print('dry run: nothing written (%d files would change)' % len(writes))
        return 0
    for p, text in writes:
        R.write(p, text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
