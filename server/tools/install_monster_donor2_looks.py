#!/usr/bin/env python3
"""Seventeen hunt monsters of a second donated client, recoloured to our look (O1062): the monsters move to their outfits 3779-3795 once
the client has pair 122. install_all.py step `monsterdonor2looks`.

usage: python3 -I install_monster_donor2_looks.py DATA_DIR [--dry-run] [--map CSV]

Owner 2026-12-21: "Pode colocar os melhores monstros no jogo, substituindo alguns e mudando as cores deles". Client pair 122 holds the
seventeen outfits of client/tools/sprites/gen_donor2_monsters.py (README "Donor monsters of pair 122 (O1062)"): Metal Gargoyle, Demon
Outcast, Grim Reaper, Bone Knight, Minotaur Hunter, Behemoth, Thornback Tortoise, Rage Squid, Blood Crab, Giant Spider, Venom Spider,
Troll Legionnaire, Swamp Troll, Bonebeast, Lancer Beetle, Stone Golem and Worker Golem. server/data/monster/monster_donor2_looks.csv
names, for each, its old look (the one the committed bounty pool gives it) and its new look. The step knows a monster that wears the
look an earlier pair's step gave it (a row of any earlier look map, EARLIER): the new look replaces it. Today none of the seventeen is in
an earlier map.

The repository and base files keep the old look, so a server whose client is on an older pair draws what it always did. This step runs
right after `campaignbossart`, the last look step, and does, only when config.lua chaosClientPair is 122 or more (client_pair.py
PAIR_DONOR2, README "Client pair guard"):
  * the `<look type="OLD">` of the monster's XML file, or the `lookType = OLD` of its Lua file (`monster.outfit`), anywhere under
    DATA_DIR/monster becomes NEW. The colour fields stay: the new outfits have no colour mask and ignore them;
  * the row of the monster in DATA_DIR/scripts/chaos/bounty_pool.lua (`look = OLD`, or an earlier pair's look) becomes `look = NEW`.
A monster with no file, or whose look is none of the old one, an earlier pair's look and the new one, stops the step (exit 1). Below pair
122 the step prints a WARNING line and changes nothing; a second run changes nothing. --dry-run writes nothing.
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
import install_monster_oblique_looks as Q  # noqa: E402
import install_monster_wst_looks as P  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
MAP_DIR = os.path.join(REPO, 'server', 'data', 'monster')
MAP = os.path.join(MAP_DIR, 'monster_donor2_looks.csv')
POOL = R.POOL
MONSTERS = os.path.join('monster')
STEP = 'monsterdonor2looks'
# the maps of the pairs before: a monster of one of them wears that look when this step meets it
EARLIER = Q.EARLIER + (Q.MAP,) + tuple(os.path.join(MAP_DIR, f) for f in (
    'monster_pack_looks.csv', 'monster_banana_looks.csv', 'monster_realmwar_looks.csv'))


def read_map(path=MAP):
    """[(monster, old look, new look)]"""
    return R.read_map(path)


def earlier_looks(paths=EARLIER):
    """{monster: {looks an earlier pair's step gave it}}"""
    return C.earlier_looks(paths)


def later_looks(path=MAP):
    """{monster: new look} of this map: an earlier step that meets it on a second run counts the monster as done"""
    return {name: new for name, _old, new in read_map(path)} if path and os.path.exists(path) else {}


def main(argv=None, path=MAP, need=client_pair.PAIR_DONOR2, step=STEP, before=EARLIER, doc=__doc__):
    """the step; install_monster_redraw_looks.py runs it with its own map, pair and earlier maps"""
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    if '--map' in args:
        i = args.index('--map')
        path = args[i + 1]
        del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(doc)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, need, step)
    print(why)
    if not ok:
        return 0
    rows = read_map(path)
    earlier = earlier_looks(before)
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
