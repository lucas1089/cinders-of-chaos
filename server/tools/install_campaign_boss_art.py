#!/usr/bin/env python3
"""The seven act bosses of the campaign (O966): O Carniçal do Poço, Grael, Velkara, Ithrael, Malchior, Thraxas and Caelith move to
their own outfits 3766-3772 once the client has pair 120.
install_all.py step `campaignbossart`.

usage: python3 -I install_campaign_boss_art.py DATA_DIR [--dry-run] [--map CSV]

Client pair 120 holds seven 4x4 outfits of our own PixelLab drawings from words, drawn at the oblique view
(client/tools/sprites/gen_campaign_bosses.py, README "Act bosses of the campaign (O966)"). server/data/monster/monster_campaign_looks.csv
names, for each, its stand-in look (the worn boss look its file in the repository has) and its new look. The repository files keep the
stand-in, so a server whose client is on an older pair draws what it always did. Only when config.lua chaosClientPair is 120 or more
(client_pair.py PAIR_CAMPAIGN_BOSSES) the `<look type="OLD">` of the boss's XML file under DATA_DIR/monster becomes NEW. The step reads
the act bosses by name; a world boss that shares a stand-in look keeps it (only the files that define an act boss's name move). The
bosses have no bounty pool row. A boss with no file, or whose look is neither the old nor the new one, stops the step (exit 1). Below
pair 120 the step prints a WARNING line and changes nothing; a second run changes nothing. --dry-run writes nothing.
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
MAP = os.path.join(MAP_DIR, 'monster_campaign_looks.csv')
POOL = R.POOL
MONSTERS = os.path.join('monster')
STEP = 'campaignbossart'
# the maps of the pairs before: a monster of one of them wears that look when this step meets it
EARLIER = ()   # the act bosses are new in O966: no earlier pair's step gave them a look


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
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_CAMPAIGN_BOSSES, STEP)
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
