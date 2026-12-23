#!/usr/bin/env python3
"""Guard for engine src-patch 0103: a field one can walk through lies under the items of its tile (Discord bug 6).

server/README.md "Fields under the pile (src-patch 0103)". Tile::addThing put a new magic field on top of the pile, so a
fire, poison or energy field cast on loot covered it: the client drew the field over the items and every look, use and
move took the field. This test reads the patch and checks that
  * it is the only patch numbered 0103 and touches src/tile.cpp only,
  * the one removed line is the stock insert at the top of the down items, and the new branch puts a magic field that
    is not blockSolid at getEndDownItem (the bottom), every other down item where it went before,
  * the down item count still grows by one and onAddTileItem still follows (the stack position the client gets),
  * every hunk has as many context lines before as after, and no later patch removes a line of it,
  * it applies with patch -p1 --fuzz=0 to a tree rebuilt from its own context (SRC_TREE=DIR: a dry run on a real source
    tree with 0001-0102 applied),
  * a model of the pile, with the insert rule read from the code before and after the patch: loot then a fire field
    gives the field as the top item before (the bug) and the loot after; a magic wall stays on top; a later drop goes on
    top; the client's draw order (bottom first) draws the loot last.
Run: python3 -I server/tools/field_under_pile_patch_test.py (standard library; the apply step needs the patch tool)."""
import os
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'src-patches')
NAME = '0103-fields-under-the-pile.patch'
FILES = ['src/tile.cpp']
STOCK = 'items->insert(items->getBeginDownItem(), item);'
COND = 'if (itemType.isMagicField() && !itemType.blockSolid) {'
BOTTOM = 'items->insert(items->getEndDownItem(), item);'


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


def context_sides(text):
    """(lines before the first change, lines after the last change) of every hunk"""
    sides, body = [], None
    for line in text.splitlines() + ['@@']:
        if line.startswith('@@') or line.startswith('--- '):
            if body:
                kinds = [l[:1] if l else ' ' for l in body]
                if any(k in '+-' for k in kinds):
                    first = next(i for i, k in enumerate(kinds) if k in '+-')
                    last = max(i for i, k in enumerate(kinds) if k in '+-')
                    sides.append((first, len(kinds) - 1 - last))
            body = [] if line.startswith('@@') else None
        elif body is not None:
            body.append(line)
    return sides


def insert_rule(code):
    """the place a new down item goes, read from the code of the down item branch: 'top' or 'bottom' for a walkable
    magic field, and the place of any other down item"""
    lines = [l.strip() for l in code]
    if COND in lines:
        i = lines.index(COND)
        field = 'bottom' if BOTTOM in lines[i + 1:i + 6] else 'top'
        other = 'top' if STOCK in lines[i + 1:] else 'bottom'
        return field, other
    return ('top', 'top') if STOCK in lines else (None, None)


class Pile:
    """the down items of a tile, top first (TileItemVector from getBeginDownItem to getEndDownItem)"""

    def __init__(self, rule):
        self.field_at, self.other_at = rule
        self.down = []

    def add(self, name, field=False, solid=False):
        if field and not solid:
            at = self.field_at
        else:
            at = self.other_at
        if at == 'bottom':
            self.down.append(name)
        else:
            self.down.insert(0, name)

    def top(self):
        """getTopDownItem: what a look, a use and a move of the tile take"""
        return self.down[0] if self.down else None

    def drawn_last(self):
        """the client draws the common items bottom first, so the top one is drawn last (over the others)"""
        return list(reversed(self.down))[-1] if self.down else None


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    names = sorted(os.listdir(PATCHES))
    mine = [n for n in names if n.startswith('0103-')]
    check(mine == [NAME], 'one patch 0103: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    check(removed == [STOCK], 'only the stock insert goes: %r' % removed)
    h = hunks(text)
    check(len(h.get('src/tile.cpp', [])) == 1, 'one hunk in tile.cpp')
    old, new = h['src/tile.cpp'][0]
    stripped = [l.strip() for l in new]
    check(COND in stripped, 'the new branch asks for a magic field that is not solid')
    check(stripped.count(BOTTOM) == 1 and stripped.count(STOCK) == 1, 'a field at the bottom, the rest as before')
    check(stripped.index(BOTTOM) < stripped.index(STOCK), 'the bottom insert is the field branch')
    for keep in ('items = makeItemList();', 'items->addDownItemCount(1);', 'onAddTileItem(item);'):
        check(keep in stripped and keep in [l.strip() for l in old], 'kept: ' + keep)
    check(stripped.index('items->addDownItemCount(1);') > stripped.index(STOCK), 'the count grows after the insert')
    check(text.count('Chaos (patch 0103') >= 1, 'the change carries a patch 0103 comment')
    for before, after in context_sides(text):
        check(before == after and before >= 3, 'symmetric hunk context: %d before, %d after' % (before, after))
    for n in names:
        if n > NAME:
            body = open(os.path.join(PATCHES, n), encoding='utf-8').read()
            gone = [l[1:].strip() for l in body.splitlines() if l.startswith('-') and not l.startswith('---')]
            check(BOTTOM not in gone and COND not in gone, 'no later patch removes it: ' + n)

    # the insert rule before and after the patch, read from the code
    stock_rule, patched_rule = insert_rule(old), insert_rule(new)
    check(stock_rule == ('top', 'top'), 'stock: a field goes on top like any item: %r' % (stock_rule,))
    check(patched_rule == ('bottom', 'top'), 'patched: a walkable field at the bottom, the rest on top: %r' % (patched_rule,))

    # the bug: loot of a kill, then a fire field cast on the tile
    stock = Pile(stock_rule)
    stock.add('loot bag')
    stock.add('gold coin')
    stock.add('fire field', field=True)
    check(stock.top() == 'fire field' and stock.drawn_last() == 'fire field',
          'stock: the field covers the loot and every click takes it (the bug)')
    patched = Pile(patched_rule)
    patched.add('loot bag')
    patched.add('gold coin')
    patched.add('fire field', field=True)
    check(patched.top() == 'gold coin' and patched.drawn_last() == 'gold coin',
          'patched: the loot stays on top of the field: %r' % patched.down)
    check(patched.down[-1] == 'fire field', 'patched: the field is the bottom down item')
    patched.add('sword')
    check(patched.top() == 'sword', 'patched: an item dropped later goes on top')
    wall = Pile(patched_rule)
    wall.add('gold coin')
    wall.add('magic wall', field=True, solid=True)
    check(wall.top() == 'magic wall', 'patched: a magic wall (solid) still goes on top')
    alone = Pile(patched_rule)
    alone.add('poison field', field=True)
    check(alone.top() == 'poison field', 'patched: a field on an empty tile is the top item (look still finds it)')

    # apply on a tree rebuilt from the patch's own context (the base tree is not in the repository)
    if testskip.which('patch'):
        tmp = tempfile.mkdtemp(prefix='p0103_')
        try:
            for f, hs in h.items():
                path = os.path.join(tmp, f)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w', encoding='utf-8') as out:
                    for o, _ in hs:
                        out.write('// filler\n' * 40)
                        out.write('\n'.join(o) + '\n')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-i', os.path.join(PATCHES, NAME)], cwd=tmp,
                               capture_output=True, text=True)
            check(r.returncode == 0, 'applies with --fuzz=0 to a tree rebuilt from its context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                body = open(os.path.join(tmp, 'src/tile.cpp'), encoding='utf-8').read()
                check(insert_rule(body.splitlines()) == ('bottom', 'top'), 'the applied tree has the new rule')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        tree = testskip.given('SRC_TREE', 'the run on the real server tree')
        if tree:
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=tree,
                               capture_output=True, text=True)
            check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)
    if failures:
        return 1
    print('field under pile patch test OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
