#!/usr/bin/env python3
"""Guard for engine src-patch 0122: private creatures, seen by chosen players and staff only (O1354).

Always: the patch applies on its own context, its header keeps the rules of chaosviewers_test.cpp, every door of the engine has its
check, and a model of two clients is replayed: one that holds the creature and one that does not.
With SRC_TREE=DIR (a base server folder with every src-patch applied, job live-pair) the whole engine is built, without optimising and
in a temporary folder, and private_creatures_world_test.cpp plays on it: the real map, players, packets, combat and Lua functions.
That takes a few minutes of g++, one on each core, and needs the engine's libraries.
Run: python3 -I server/tools/private_creatures_patch_test.py"""
import concurrent.futures
import glob
import os
import random
import subprocess
import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

PATCH = '0122-private-creatures.patch'

# the doors, by file: what the patch must add there (a door left out is a leak or a fight)
DOORS = {
    'src/player.cpp': ['if (!chaosMeets(creature)) {', 'creature->isPassable() || !chaosMeets(creature)'],
    'src/protocolgame.cpp': ['if (!canSee(pos) || !player->chaosMeets(creature))', '!canSee(pos) || !player->chaosMeets(creature) ||'],
    'src/map.cpp': ['if (!spectator->chaosMeets(&creature))'],
    'src/spawn.cpp': ['tile->getPublicCreatureCount() != 0'],
    'src/monster.h': ['!isChaosPrivate() && mType->info.isAttackable'],
    'src/npc.h': ['!isChaosPrivate() && attackable'],
}
# how often a file asks (a count that falls lost a door)
ASKS = {'src/game.cpp': 14, 'src/combat.cpp': 5, 'src/monster.cpp': 5, 'src/npc.cpp': 3, 'src/tile.cpp': 9, 'src/protocolgame.cpp': 5,
        'src/luascript.cpp': 5}
LIBS = ('-lluajit-5.1 -lmariadb -lpugixml -lfmt -lcryptopp -lboost_iostreams -lboost_filesystem -lboost_system -lboost_date_time '
        '-lz -lpthread').split()


def server_index(client, first, creatures, hidden):
    """chaosviewers.h serverIndex"""
    return client if client < first + creatures - hidden else client + hidden


def model(seed, translate=server_index):
    """Random play on one tile. The server keeps the truth; each client keeps what its packets told it. After every step the client's
    tile is the server's without what it does not see, each creature packet of it found its creature, and the item a client uses is
    the one it means. Answers the first thing that is wrong, or None."""
    rng = random.Random(seed)
    top, creatures, down = ['ground', 'sign'], [], ['coin', 'chest']      # creatures: the newest first, as the client draws them
    hidden_from, number = {}, 0       # private creature -> the players that are no viewers of it
    players = ('viewer', 'stranger')

    def sees(player, c):
        return player not in hidden_from.get(c, ())

    def view(player):
        return top + [c for c in creatures if sees(player, c)] + down
    client = {p: view(p) for p in players}

    def appear(player, c):
        client[player].insert(view(player).index(c), c)

    for _ in range(60):
        act = rng.choice(('public', 'private', 'leave', 'show', 'hide', 'drop', 'take'))
        if act in ('public', 'private') and len(creatures) < 6:
            number += 1
            c = '%s %d' % (act, number)
            creatures.insert(0, c)
            if act == 'private':
                hidden_from[c] = {'stranger'}
            for p in players:
                if sees(p, c):
                    appear(p, c)
        elif act == 'leave' and creatures:
            c = rng.choice(creatures)
            for p in players:
                if sees(p, c):
                    if c not in client[p]:
                        return 'a removal by id misses at %s' % p
                    client[p].remove(c)
            creatures.remove(c)
            hidden_from.pop(c, None)
        elif act == 'show' and any(hidden_from.values()):
            c = rng.choice([c for c in creatures if hidden_from.get(c)])
            hidden_from[c] = set()
            appear('stranger', c)
        elif act == 'hide' and set() in hidden_from.values():
            c = rng.choice([c for c in creatures if hidden_from.get(c) == set()])
            hidden_from[c] = {'stranger'}
            client['stranger'].remove(c)
        elif act == 'drop' and len(down) < 6:
            number += 1
            down.insert(0, 'item %d' % number)
            for p in players:
                client[p].insert(view(p).index(down[0]), down[0])
        elif act == 'take' and len(down) > 1:
            item = rng.choice(down)
            for p in players:
                del client[p][view(p).index(item)]
            down.remove(item)
        server = top + creatures + down
        for p in players:
            if client[p] != view(p):
                return '%s holds %s, the server means %s' % (p, client[p], view(p))
            hidden = sum(not sees(p, c) for c in creatures)
            for i, thing in enumerate(client[p]):
                if thing not in creatures and server[translate(i, len(top), len(creatures), hidden)] != thing:
                    return '%s uses %s, the server takes %s' % (p, thing, server[translate(i, len(top), len(creatures), hidden)])
    return None


def world(t):
    """The whole engine of SRC_TREE with the world test in place of its main()"""
    gxx = epc.testskip.which('g++', part='the whole engine')
    if not gxx:
        return
    src = os.path.join(os.path.abspath(t.tree), 'src')
    mysql = [d for d in ('/usr/include/mariadb', '/usr/include/mysql') if os.path.isdir(d)][:1]
    flags = [gxx, '-std=c++17', '-O0', '-w', '-c', '-I', src, '-I', '/usr/include/luajit-2.1'] + ['-I' + d for d in mysql]
    with tempfile.TemporaryDirectory() as tmp:
        def build(name):
            out = os.path.join(tmp, os.path.basename(name)[:-4] + '.o')
            more = ['-fno-access-control'] if not name.startswith(src) else ['-include', os.path.join(src, 'otpch.h')]
            if os.path.basename(name) == 'otserv.cpp':
                more.append('-Dmain=engine_main')
            r = subprocess.run(flags + more + [name, '-o', out], capture_output=True, text=True)
            return out, '' if r.returncode == 0 else '%s\n%s' % (name, r.stderr[:3000])
        files = [os.path.join(epc.HERE, 'private_creatures_world_test.cpp')] + sorted(glob.glob(os.path.join(src, '*.cpp')))
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 2) as pool:
            built = list(pool.map(build, files))
        errors = [e for _, e in built if e]
        t.check(not errors, 'the engine does not compile: ' + '\n'.join(errors[:3]))
        if errors:
            return
        exe = os.path.join(tmp, 'world')
        r = subprocess.run([gxx, '-o', exe] + [o for o, _ in built] + LIBS, capture_output=True, text=True)
        t.check(r.returncode == 0, 'the engine does not link: ' + r.stderr[-3000:])
        if r.returncode:
            return
        os.makedirs(os.path.join(tmp, 'data', 'npc'))    # the test writes its one NPC there
        r = subprocess.run([exe], cwd=tmp, capture_output=True, text=True, timeout=120)
        t.check(r.returncode == 0 and 'world_test: OK' in r.stdout, 'the world test (exit %d)\n%s' % (r.returncode, r.stdout + r.stderr))


def main():
    t = epc.Test(PATCH, epc.testskip.given('SRC_TREE', 'the whole engine (job live-pair)'))
    for name, lines in DOORS.items():
        added = '\n'.join(epc.added_blocks(t.text)[name])
        for line in lines:
            t.check(line in added, '%s: %s' % (name, line))
    for name, least in ASKS.items():
        added = '\n'.join(epc.added_blocks(t.text)[name])
        n = sum(added.count(w) for w in ('chaosMeets(', 'isChaosPrivate()', 'getServerIndex('))
        t.check(n >= least, '%s asks %d times, at least %d' % (name, n, least))

    with open(os.path.join(epc.HERE, 'chaosviewers_test.cpp'), encoding='utf-8') as f:
        t.program('the rules', f.read(), {'chaosviewers.h': epc.new_file(PATCH, 'src/chaosviewers.h')})

    wrong = [w for w in (model(seed) for seed in range(400)) if w]
    t.check(not wrong, 'the model: %s' % wrong[:1])
    # the index as the client sent it, the way before the patch: the model must catch it
    old = [w for w in (model(seed, lambda client, *_: client) for seed in range(400)) if w]
    t.check(any('stranger uses' in w for w in old) and not any('viewer uses' in w for w in old),
            'the model finds the wrong item of a client that does not see the creature, and only there')

    if t.tree:
        world(t)
    return t.done()


if __name__ == '__main__':
    sys.exit(main())
