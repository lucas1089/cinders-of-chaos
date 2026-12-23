#!/usr/bin/env python3
"""Guard for engine src-patch 0101: freestep (O1004), walk through players outside PvP and the diagonal step.

server/README.md "Freestep (O1004)". This test reads the patch and checks that
  * 0101 is the only server patch of its number and touches the files of FILES only (the new src/chaosfreestep.h last),
  * the only removed lines are the two 7/5 diagonal lines of patch 0018 in creature.cpp, both now asking
    ChaosFreestep::playerDiagonalStep with configKeys PLAYER_DIAGONAL_SAME_STEP; a monster's diagonal stays the stock one,
  * the two config.lua keys chaosFreestep and playerDiagonalSameStep default to true and are Lua config keys,
  * canWalkthrough and canWalkthroughEx both ask the same chaosFreestepPass before the stock protection zone rule, so the
    client's prediction (the unpassable byte) and the server's step agree; the own-summon rule of patch 0055 stays first,
  * the walk-through byte is sent again on setFreestep, on a zone change and on a step onto or off a tile the others may
    not share; player:setFreestep / getFreestep are registered,
  * every hunk has as many context lines before as after,
  * no later patch removes a line of it,
  * the patch applies with patch -p1 --fuzz=0 to a tree rebuilt from its own context (SRC_TREE=DIR: a dry run on a
    real source tree with 0001-0100 applied).
The header's rules: server/tools/chaosfreestep_test.cpp (cut from the patch by ci.yml); the Lua side:
tests/freestep_test.lua. Run: python3 -I server/tools/freestep_patch_test.py (standard library; the apply step needs patch)."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0101-freestep.patch'
FILES = ['src/configmanager.cpp', 'src/configmanager.h', 'src/creature.cpp', 'src/luascript.cpp', 'src/luascript.h',
         'src/player.cpp', 'src/player.h', 'src/chaosfreestep.h']
REMOVED = ['stepDuration = stepDuration * PLAYER_DIAGONAL_STEP_NUM / PLAYER_DIAGONAL_STEP_DEN; // Chaos (patch 0018)',
           'return stepDuration * PLAYER_DIAGONAL_STEP_NUM / PLAYER_DIAGONAL_STEP_DEN;']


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
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff ') \
                and not line.startswith('new file'):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


def context_sides(text):
    """(lines before the first change, lines after the last change) of every hunk of an existing file"""
    sides, body = [], None
    for line in text.splitlines() + ['@@']:
        if line.startswith('@@') or line.startswith('--- ') or line.startswith('new file'):
            if body:
                kinds = [l[:1] if l else ' ' for l in body]
                if any(k in '+-' for k in kinds) and not all(k == '+' for k in kinds):
                    first = next(i for i, k in enumerate(kinds) if k in '+-')
                    last = max(i for i, k in enumerate(kinds) if k in '+-')
                    sides.append((first, len(kinds) - 1 - last))
            body = [] if line.startswith('@@') else None
        elif body is not None:
            body.append(line)
    return sides


def function_body(lines, signature):
    """the lines of a function from its signature to the first line that is a lone closing brace"""
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith(signature))
    except StopIteration:
        return ''
    out = []
    for l in lines[i:]:
        out.append(l)
        if l == '}':
            break
    return '\n'.join(out)


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    names = sorted(os.listdir(PATCHES))
    mine = [n for n in names if n.startswith('0101-')]
    check(mine == [NAME], 'one patch 0101: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    check(removed == REMOVED, 'only the two 7/5 lines of patch 0018 go: %r' % removed)
    added = [l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++')]
    joined = '\n'.join(added)
    check(joined.count('ChaosFreestep::playerDiagonalStep(stepDuration, g_config.getBoolean(ConfigManager::PLAYER_DIAGONAL_SAME_STEP)') == 2,
          'both diagonal places ask the key')
    check('boolean[CHAOS_FREESTEP] = getGlobalBoolean(L, "chaosFreestep", true);' in joined, 'chaosFreestep defaults to true')
    check('boolean[PLAYER_DIAGONAL_SAME_STEP] = getGlobalBoolean(L, "playerDiagonalSameStep", true);' in joined,
          'playerDiagonalSameStep defaults to true')
    for key in ('CHAOS_FREESTEP', 'PLAYER_DIAGONAL_SAME_STEP'):
        check('registerEnumIn("configKeys", ConfigManager::%s)' % key in joined, 'Lua config key ' + key)
    for m in ('setFreestep', 'getFreestep'):
        check('registerMethod("Player", "%s"' % m in joined, 'Lua method ' + m)

    # the patched functions, read from a tree rebuilt from the context
    h = hunks(text)
    tmp = tempfile.mkdtemp(prefix='p0101_')
    try:
        for f, hs in h.items():
            if f == 'src/chaosfreestep.h':
                continue
            path = os.path.join(tmp, f)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as out:
                for k, (old, _) in enumerate(hs):
                    out.write(''.join('// filler %d.%d\n' % (k, j) for j in range(8)))
                    out.write('\n'.join(old) + '\n')
        if testskip.which('patch'):
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                               capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                player = open(os.path.join(tmp, 'src/player.cpp'), encoding='utf-8').read().splitlines()
                rules = ['\n'.join(new) for _, new in h['src/player.cpp'] if any('chaosFreestepPass(creature);' in l for l in new)]
                check(len(rules) == 2, 'two walk-through checks ask the rule: %d' % len(rules))
                owns = ['if (creature->getMaster() == this) {',
                        'if (group->access || creature->isPassable() || creature->getMaster() == this) {']
                for own, body in zip(owns, rules):
                    i_rule = body.find('chaosFreestepPass(creature)')
                    i_stock = body.find('ALLOW_WALKTHROUGH')
                    check(0 <= i_rule < i_stock, 'the freestep rule before the stock rule after: ' + own)
                    check(0 <= body.find(own) < i_rule, 'the own summons (patch 0055) stay first: ' + own)
                full = '\n'.join(player)
                check('sendChaosWalkthroughView();\n' in full and 'void Player::sendChaosWalkthroughView()' in full,
                      'the own view is sent again')
                setter = function_body(player, 'void Player::setChaosFreestep(')
                check('g_game.updateCreatureWalkthrough(this);' in setter and 'sendChaosWalkthroughView();' in setter,
                      'setFreestep resends both ways')
                check(setter.find('return;') < setter.find('updateCreatureWalkthrough'), 'nothing is sent without a change')
                creature = open(os.path.join(tmp, 'src/creature.cpp'), encoding='utf-8').read()
                check('stepDuration *= 1.5;' in creature, "a monster's diagonal stays the stock one")
                check(os.path.exists(os.path.join(tmp, 'src/chaosfreestep.h')), 'the header is written')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tree = testskip.given('SRC_TREE', 'the run on the real server tree')
    if tree and testskip.which('patch'):
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)

    for before, after in context_sides(text):
        check(before == after, 'symmetric hunk context (%d before, %d after)' % (before, after))
    check(text.count('patch 0101') >= 8, 'the changes carry a patch 0101 comment')
    for n in names:
        if n > NAME:
            other = open(os.path.join(PATCHES, n), encoding='utf-8').read()
            gone = [l for l in other.splitlines() if l.startswith('-') and not l.startswith('---')]
            check(not any('Freestep' in l or 'DIAGONAL_SAME_STEP' in l for l in gone), 'no later patch removes it: ' + n)

    if failures:
        print('freestep_patch: %d failure(s)' % len(failures))
        return 1
    print('freestep_patch: all checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
