#!/usr/bin/env python3
"""Guard for engine src-patch 0097: the timed switch "testers count as players" (O797, server/README.md "Tester bots").

Patch 0059 leaves the tester bots out of every online count. Patch 0097 lets the owner count them as players for a run,
while the file data/chaos_testers_counted holds an end time ahead (chaos-ctl.sh testers counted on). This test reads the
patch text and checks that
  * it is the only patch numbered 0097 and touches exactly the header, game.h, luascript.cpp, player.cpp, player.h and
    protocolstatus.cpp (never game.cpp: the players record, never protocolgame.cpp: the waiting list),
  * the only removed lines are the 0059 lines of the status protocol and of the players_online inserts,
  * every new count asks chaosTestersCounted / chaosHiddenFromCounts, getPlayersVisible is only read by the status
    protocol, and 0059's getPlayersCounted still drives checkPlayersRecord and clientLogin,
  * no later patch removes the switch,
  * it applies with patch -p1 --fuzz=0 to a tree rebuilt from its own context (SRC_TREE=DIR: a dry run on a real
    source tree with 0001-0096 applied).
Run: python3 -I server/tools/testers_counted_patch_test.py (standard library; the apply step needs the patch tool)."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0097-testers-counted-switch.patch'
BASE = '0059-tester-bots-not-counted.patch'
FILES = ['src/chaostesterscounted.h', 'src/game.h', 'src/luascript.cpp', 'src/player.cpp', 'src/player.h',
         'src/protocolstatus.cpp']
REMOVED = [
    'if (!player->isChaosTester()) { // Chaos (patch 0059)',
    'if (!isChaosTester()) { // Chaos (patch 0059): a tester bot is never in players_online',
    'players.append_attribute("online") = std::to_string(g_game.getPlayersCounted()).c_str(); // Chaos (patch 0059)',
    'output->add<uint32_t>(g_game.getPlayersCounted()); // Chaos (patch 0059): no tester bots',
    '// Chaos (patch 0059): the online list leaves the tester bots out',
    'auto isTester = [](const Player* p) { return p->isChaosTester(); };',
    'if (named != nullptr && !named->isChaosTester()) { // Chaos (patch 0059)',
]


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


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    names = sorted(os.listdir(PATCHES))
    mine = [n for n in names if n.startswith('0097-')]
    check(mine == [NAME], 'one patch 0097: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    check(removed == REMOVED, 'removes only the 0059 status and players_online lines: %r' % removed)
    h = hunks(text)
    header = '\n'.join(new for _, ns in h.get('src/chaostesterscounted.h', []) for new in ns)
    check('"data/chaos_testers_counted"' in header, 'the switch file is data/chaos_testers_counted')
    check('CHAOS_TESTERS_COUNTED_TTL = 5;' in header, 'read at most every 5 s (no restart)')
    check('CHAOS_TESTERS_COUNTED_MAX = 13 * 3600;' in header, 'an end more than 13 h ahead is off')

    def added(path):
        return [l.strip() for _, ns in h.get(path, []) for l in ns]

    st = '\n'.join(added('src/protocolstatus.cpp'))
    check(st.count('g_game.getPlayersVisible()') == 2, 'XML online and 0x20 read getPlayersVisible')
    check('chaosHiddenFromCounts(p->isChaosTester(), countedOn)' in st, '0x21 asks the switch')
    check('chaosHiddenFromCounts(named->isChaosTester(), chaosTestersCounted())' in st, '0x22 asks the switch')
    check('getPlayersRecord()' in st, 'the peak attribute is still the record')
    for path in ('src/player.cpp', 'src/luascript.cpp'):
        check(any('chaosHiddenFromCounts(' in l and 'chaosTestersCounted()' in l for l in added(path)),
              path + ': the players_online insert asks the switch')
    gh = '\n'.join(added('src/game.h'))
    check('return chaosTestersCounted() ? players.size() : getPlayersCounted();' in gh, 'getPlayersVisible')
    check('getPlayersVisible' not in '\n'.join(added('src/player.cpp') + added('src/luascript.cpp')),
          'getPlayersVisible only in the status protocol')
    check(text.count('Chaos (patch 0059, 0097)') >= 3 and text.count('0097') >= 8,
          'the changes carry a patch 0097 comment')

    # 0059 still keeps the record and the waiting list on the counted players, and nothing later changes that
    base = open(os.path.join(PATCHES, BASE), encoding='utf-8').read()
    check('const size_t playersOnline = getPlayersCounted(); // Chaos (patch 0059): tester bots never make a record' in base,
          '0059: checkPlayersRecord reads getPlayersCounted')
    check(base.count('g_game.getPlayersCounted() < maxPlayers') == 1 and 'g_game.getPlayersCounted() + currentSlot' in base,
          '0059: clientLogin reads getPlayersCounted')
    for n in names:
        if n > NAME or (n > BASE and n < NAME):
            body = open(os.path.join(PATCHES, n), encoding='utf-8').read()
            gone = [l for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
            check(not any('getPlayersCounted' in l for l in gone), 'no other patch removes a counted-players line: ' + n)
            if n > NAME:
                check(not any('chaosTestersCounted' in l or 'getPlayersVisible' in l for l in gone),
                      'no later patch removes the switch: ' + n)

    if testskip.which('patch'):
        tmp = tempfile.mkdtemp(prefix='p0097_')
        try:
            for f, hs in h.items():
                if f == 'src/chaostesterscounted.h':
                    continue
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
                body = open(os.path.join(tmp, 'src/protocolstatus.cpp'), encoding='utf-8').read()
                check('getPlayersCounted' not in body, 'the status protocol no longer reads getPlayersCounted')
                check(os.path.exists(os.path.join(tmp, 'src/chaostesterscounted.h')), 'the header is created')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        tree = testskip.given('SRC_TREE', 'the run on the real server tree')
        if tree:
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                               capture_output=True, text=True)
            check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)

    if failures:
        return 1
    print('testers counted patch test OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
