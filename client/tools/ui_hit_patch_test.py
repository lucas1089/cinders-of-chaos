#!/usr/bin/env python3
"""Guard for client base patches 0261 (a child takes the mouse where it is drawn) and 0264 (the mana shield arc only while
the shield is up); client/BASE.md "0261", "0264".

Checks that
  * each number has one patch, and each touches only its files,
  * 0261 adds UIWidget::containsChildPoint (padding rect while clipping, own rect otherwise) and the five mouse lookups of
    uiwidget.cpp (propagateOnMouseEvent, propagateOnMouseMove, getChildByPos, recursiveGetChildByPos,
    recursiveGetChildrenByPos) use it, and nothing else of the file changes,
  * 0264 drops "or remainingShield > 0" from game_healthcircle's shield test and keeps useMagicShield(),
  * every hunk has its line counts right,
and applies each patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With BASE_TREE=<client source root
with the patches before each applied> it also runs patch --dry-run on the real tree.
Run: python3 -I client/tools/ui_hit_patch_test.py (standard library only)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
SPECS = {
    '0261-title-bar-clicks.patch': ['src/framework/ui/uiwidget.h', 'src/framework/ui/uiwidget.cpp'],
    '0264-mana-shield-arc.patch': ['modules/game_healthcircle/game_healthcircle.lua'],
}
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def sections(text):
    """[(file, [[old start, old count, new start, new count, [lines]]])]"""
    res, cur, hunk = [], None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = (line[6:].split('\t')[0], [])
            res.append(cur)
            hunk = None
        elif line.startswith('--- '):
            hunk = None
        elif line.startswith('@@'):
            m = re.match(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', line)
            hunk = [int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), []]
            cur[1].append(hunk)
        elif hunk is not None:
            hunk[4].append(line)
    return res


def rebuild(secs, root):
    """the files as the hunks' old side shows them, padded with filler lines where the patch shows nothing"""
    for name, hunks in secs:
        lines = []
        for start, count, _, _, body in hunks:
            while len(lines) < start - 1:
                lines.append('// filler %d' % len(lines))
            lines += [l[1:] for l in body if l[:1] in (' ', '-')]
        path = os.path.join(root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('\n'.join(lines) + '\n')


for name, files in SPECS.items():
    num = name[:4]
    same = [p for p in os.listdir(PATCHES) if p.startswith(num + '-')]
    check(same == [name], '%s: one patch numbered %s (%s)' % (name, num, same))
    with open(os.path.join(PATCHES, name), encoding='utf-8') as fh:
        text = fh.read()
    secs = sections(text)
    check([s[0] for s in secs] == files, '%s: touches only %s' % (name, files))
    for fname, hunks in secs:
        for start, oc, ns, nc, body in hunks:
            old = sum(1 for l in body if l[:1] in (' ', '-'))
            new = sum(1 for l in body if l[:1] in (' ', '+'))
            check(old == oc and new == nc, '%s %s @%d: hunk counts' % (name, fname, start))
    added = [l[1:] for _, hunks in secs for h in hunks for l in h[4] if l.startswith('+')]
    removed = [l[1:] for _, hunks in secs for h in hunks for l in h[4] if l.startswith('-')]
    check(all(l.startswith('--- a/') for l in text.splitlines() if '--- a/' in l),
          name + ': every --- a/ header starts its own line (git apply)')
    if num == '0261':
        joined = '\n'.join(added)
        check('bool containsChildPoint(const Point& point) { return m_clipping ? containsPaddingPoint(point) : containsPoint(point); }'
              in joined, '0261: containsChildPoint keeps the padding rect only while clipping')
        cpp = [h for f, hs in secs if f.endswith('.cpp') for h in hs]
        heads = ['propagateOnMouseEvent', 'propagateOnMouseMove', 'getChildByPos', 'recursiveGetChildByPos',
                 'recursiveGetChildrenByPos']
        for head in heads:
            check(any(any(head + '(' in l for l in h[4]) for h in cpp), '0261: %s uses containsChildPoint' % head)
        cpp_added = [l for h in cpp for l in h[4] if l.startswith('+')]
        cpp_removed = [l for h in cpp for l in h[4] if l.startswith('-')]
        check(len(cpp_added) == 5 and len(cpp_removed) == 5, '0261: five lines of uiwidget.cpp, nothing else')
        check(all('containsChildPoint' in l for l in cpp_added) and all('containsPaddingPoint' in l for l in cpp_removed),
              '0261: each changed line only swaps the test')
        check(not any('recursiveGetChildrenByMarginPos' in l for h in cpp for l in h[4] if l[:1] in '+-'),
              '0261: the margin lookup (drag and drop) unchanged')
    else:
        check(any('or remainingShield > 0' in l for l in removed), '0264: the mana as a shield is gone')
        check(any(l.strip() == "local hasManaShield = type(player.useMagicShield) == 'function' and player:useMagicShield()"
                  for l in added), '0264: the shield state decides')
    tmp = tempfile.mkdtemp(prefix='uihit-')
    try:
        rebuild(secs, tmp)
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp, '-i', os.path.join(PATCHES, name)],
                           capture_output=True, text=True)
        check(r.returncode == 0, '%s: applies to its own context (%s)' % (name, (r.stdout + r.stderr).strip()[-200:]))
    except FileNotFoundError:
        testskip.skip('patch', 'the apply on its own context')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if base:
        r = subprocess.run(['patch', '-p1', '--dry-run', '--fuzz=0', '-d', base, '-i', os.path.join(PATCHES, name)],
                           capture_output=True, text=True)
        check(r.returncode == 0, '%s: dry run on BASE_TREE' % name)

if fails:
    print('ui_hit_patch_test: %d failure(s)' % fails)
    sys.exit(1)
print('ui_hit_patch_test: ok')
