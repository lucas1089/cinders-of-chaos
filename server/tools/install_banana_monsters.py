#!/usr/bin/env python3
"""The O948 hunt monsters (the Crimson Lich, the Stormguard) join their hunts once the client has pair 118. install_all.py step
`bananamonsters`.

usage: python3 -I install_banana_monsters.py DATA_DIR [--dry-run] [--looks-only] [--swaps CSV] [--map CSV] [--spawn PATH]

Client pair 118 holds their outfits 3764-3765 (client/tools/sprites/gen_banana_monsters.py, README "Crimson Lich and Stormguard (O948)"),
redrawn from our own O847 monster art. Their monster files are ours (data/monster/monsters/chaos, registered by the `monsters` step) and
keep a stand-in look of pair 117 in the repository (server/data/monster/monster_banana_looks.csv: monster, stand-in look, new look); they
spawn nowhere until this step runs. server/data/monster/banana_hunt_swaps.csv names, per hunt plan, a monster of that hunt, the new
monster that takes its packs and the share of its packs that move (0 to 1): the Crimson Lich (1050) takes every pack of the Acid Hydra
(930) in Shroudhallow Tomb (900-1100), the Stormguard (1240) every pack of the Wan Sentry (1240) in Vespergloom Halls (1150-1300); their
other hunts (Mirefang Basin, Cinderglass Sanctum) keep them. The spawn points do not move, only the names, so the hunt keeps its
density and its tiles.

The rule is the one of install_pack_monsters.py (O909) and install_apex_hunts.py (O763), with its own mark. This step runs after
`packmonsters` (after `contentareas`, which writes each plan's spawn blocks, marked chaoscontent="PLAN") and does, only when config.lua
chaosClientPair is 118 or more (client_pair.PAIR_BANANA_MONSTERS, README "Client pair guard"):
  * in the spawn file of the loaded map (DATA_DIR/world/<mapName>-spawn.xml, or --spawn), among the blocks of the plan whose creatures are
    all the old monster (or that this step moved before: attribute chaosbanana="OLD"), the i-th block (0-based, file order) moves when
    floor((i + 1) * share) > floor(i * share): its monsters get the new name and the block the attribute chaosbanana="OLD". A block of
    another monster, of a mixed pack or that another swap step marked is never touched. Rerun after `contentareas` wrote the blocks
    again, it moves the same blocks;
  * the `<look type="STAND-IN">` of each new monster's file under DATA_DIR/monster becomes its new look (outfit 3764 and on);
  * in DATA_DIR/scripts/chaos/bounty_pool.lua, every monster the swaps name gets its spawn count from the spawn file (the rule of
    gen_bounty_pool.py), and a new monster without a row gets one (level the middle of its <level>, experience, health of its file, its
    new look), a row of a new monster gets its new look, in the order of the pool (level, then name).
A swap whose plan has no block in the spawn file, or a new monster without a file or with a look that is neither of its map row, stops
the step (exit 1). Below pair 118 the step prints a WARNING line and changes nothing; a second run changes nothing. --dry-run writes nothing.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client_pair  # noqa: E402
import install_apex_hunts as X  # noqa: E402

REPO = X.REPO
SWAPS = os.path.join(REPO, 'server', 'data', 'monster', 'banana_hunt_swaps.csv')
MAP = os.path.join(REPO, 'server', 'data', 'monster', 'monster_banana_looks.csv')
LATER_MAP = None                    # no later step moves these monsters on
MARK = 'chaosbanana'
STEP = 'bananamonsters'


def read_later(path=LATER_MAP):
    """{monster: the look a later step gives it} (empty when the map is missing)"""
    if not path or not os.path.exists(path):
        return {}
    return {name: nl for name, (_o, nl) in X.read_map(path).items()}


def read_swaps(path=SWAPS):
    """[(plan, old, new, share)]"""
    return X.read_swaps(path)


def read_map(path=MAP):
    """{monster: (stand-in look, new look)}"""
    return X.read_map(path)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry-run' in args
    looks_only = '--looks-only' in args   # a generated world (install_apex_hunts.py, O1083)
    opts = {}
    for k in ('--swaps', '--spawn', '--map', '--later'):
        if k in args:
            i = args.index(k)
            opts[k] = args[i + 1]
            del args[i:i + 2]
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    ok, why = client_pair.allows(data_dir, client_pair.PAIR_BANANA_MONSTERS, STEP)
    print(why)
    if not ok:
        return 0
    if looks_only:
        return X.run_looks(data_dir, read_map(opts.get('--map', MAP)), read_later(opts.get('--later', LATER_MAP)), dry, opts.get('--spawn'))
    swaps = read_swaps(opts.get('--swaps', SWAPS))
    sp = opts.get('--spawn') or X.spawn_file(data_dir)
    if not sp or not os.path.exists(sp):
        print('ERROR spawn file %s is missing' % sp)
        return 1
    with open(sp, encoding='latin-1', newline='') as f:
        text = f.read()
    new_text, counts, bad = X.swap_text(text, swaps, MARK)
    looks = read_map(opts.get('--map', MAP))
    later = read_later(opts.get('--later', LATER_MAP))
    stats, wears, writes, moved = {}, {}, [], 0
    for new in sorted({n for _p, _o, n, _s in swaps}):
        p = X.monster_path(data_dir, new)
        if p is None or new not in looks:
            bad.append('%s: no monster file of ours under %s%s' % (new, X.MONSTER_DIR, '' if new in looks else ' or no row of the look map'))
            continue
        with open(p, encoding='utf-8', newline='') as f:
            mt = f.read()
        out, state = X.retype(mt, {looks[new][0]}, looks[new][1])
        cur = re.search(r'<look\s+type="(\d+)"', mt)
        wear = looks[new][1]
        if state == 'other' and cur and int(cur.group(1)) == later.get(new):
            wear = later[new]   # a later map (--later) moved it on: a second run keeps that look, in the pool too
            state = 'done'
        if state == 'other':
            bad.append('%s: %s has a look that is neither %d nor %d' % (new, os.path.relpath(p, data_dir), looks[new][0], looks[new][1]))
        elif state == 'moved':
            moved += 1
            writes.append((p, out))
        st = X.monster_file(data_dir, new)
        stats[new] = st and st[:3] + (wear,)
        wears[new] = wear
    for line in bad:
        print('ERROR', line)
    if bad:
        return 1
    print('monster files: %d moved to their new look, %d already there' % (moved, len(stats) - moved))
    for (plan, old, new), (mv, total) in sorted(counts.items()):
        print('%s: %s -> %s: %d pack(s) moved now, %d in all' % (plan, old, new, mv, total))
    if new_text != text:
        writes.append((sp, new_text))
    pool = os.path.join(data_dir, X.POOL)
    if os.path.exists(pool):
        with open(pool, encoding='utf-8', newline='') as f:
            ptext = f.read()
        names = {o for _p, o, _n, _s in swaps} | {n for _p, _o, n, _s in swaps}
        out, set_, added = X.pool_text(ptext, names, X.spawn_counts(new_text), stats, wears)
        print('bounty_pool.lua: %d spawn counts set, %d rows added' % (set_, added))
        if out != ptext:
            writes.append((pool, out))
    else:
        print('bounty_pool.lua: not installed, skipped')
    if dry:
        print('dry run: nothing written (%d files would change)' % len(writes))
        return 0
    for p, t in writes:
        if p.endswith('-spawn.xml'):
            X.write(p, t)
        else:
            with open(p + '.tmp', 'w', encoding='utf-8', newline='') as f:
                f.write(t)
            os.replace(p + '.tmp', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
