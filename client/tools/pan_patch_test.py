#!/usr/bin/env python3
"""Guard for client base patch 0278: a panel is dragged with no layout pass (O1233; client/BASE.md "0278").

Checks that one patch has the number, touches only its three files and only adds lines, with the hunk counts right; compiles
UIWidget::panTo and translateTree out of the patch with stubs and runs them: the rects of the whole tree after a pan are
the ones a full layout gives, hidden widgets too, the margins are the new ones, no move does nothing, the hover is looked
up once. Then it applies the patch to a tree rebuilt from its own context with patch -p1 --fuzz=0. With
BASE_TREE=<client source root with the patches before it applied> it also runs patch --dry-run on the real tree.
Run: python3 -I client/tools/pan_patch_test.py (standard library only; g++ for the run)."""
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
NAME = '0278-pan-without-layout.patch'
FILES = ['src/framework/luafunctions.cpp', 'src/framework/ui/uiwidget.cpp', 'src/framework/ui/uiwidget.h']
fails = 0

STUB = r'''
#include <memory>
#include <vector>
#include <cstdio>
struct Point { int x, y; Point(int a = 0, int b = 0) : x(a), y(b) {} };
struct Rect { int x1, y1, x2, y2;
  void translate(const Point& p) { x1 += p.x; y1 += p.y; x2 += p.x; y2 += p.y; }
  bool contains(const Point& p) const { return p.x >= x1 && p.x <= x2 && p.y >= y1 && p.y <= y2; }
  bool operator==(const Rect& o) const { return x1 == o.x1 && y1 == o.y1 && x2 == o.x2 && y2 == o.y2; } };
struct Edge { int left = 0, top = 0; };
struct Window { Point getMousePosition() { return Point(50, 50); } } g_window;
struct Ui { int hovers = 0; void updateHoveredWidget() { ++hovers; } } g_ui;
struct UIWidget; using UIWidgetPtr = std::shared_ptr<UIWidget>;
struct UIWidget { Rect m_rect{0, 0, 0, 0}; Edge m_margin; bool m_destroyed = false; int w = 10, h = 10;
  std::vector<UIWidgetPtr> m_children;
  bool containsPoint(const Point& p) { return m_rect.contains(p); }
  void panTo(int left, int top); void translateTree(const Point& delta);
  // the full layout: centred in the parent, moved by the margins
  void layout(const Rect& in) { int x = in.x1 + (in.x2 - in.x1) / 2 - w / 2 + m_margin.left, y = in.y1 + (in.y2 - in.y1) / 2 - h / 2 + m_margin.top;
    m_rect = Rect{x, y, x + w - 1, y + h - 1}; for (auto& c : m_children) c->layout(m_rect); } };
'''
MAIN = r'''
static void rects(const UIWidgetPtr& w, std::vector<Rect>& out) { out.push_back(w->m_rect); for (auto& c : w->m_children) rects(c, out); }
int main() {
  auto panel = std::make_shared<UIWidget>(); panel->w = 800; panel->h = 700;
  for (int i = 0; i < 40; ++i) { auto n = std::make_shared<UIWidget>(); n->m_margin.left = i * 17 - 300; n->m_margin.top = 200 - i * 9;
    auto in = std::make_shared<UIWidget>(); in->w = 4; n->m_children.push_back(in); panel->m_children.push_back(n); }
  const Rect view{0, 0, 639, 479};
  panel->layout(view);
  const int moves[][2] = {{30, -20}, {-2000, 1750}, {0, 0}, {7, 0}, {7, 3}};
  for (auto& m : moves) {
    panel->panTo(m[0], m[1]);
    std::vector<Rect> a, b; rects(panel, a); panel->layout(view); rects(panel, b);
    if (!(a == b)) { std::puts("rects differ from a layout"); return 1; }
    if (panel->m_margin.left != m[0] || panel->m_margin.top != m[1]) { std::puts("margins"); return 1; }
  }
  g_ui.hovers = 0; panel->panTo(7, 3); if (g_ui.hovers) { std::puts("no move, no work"); return 1; }
  panel->panTo(8, 4); if (g_ui.hovers != 1) { std::puts("the hover once"); return 1; }
  const Rect r = panel->m_rect; panel->m_destroyed = true; panel->panTo(100, 100);
  if (!(r == panel->m_rect)) { std::puts("a destroyed widget stays"); return 1; }
  return 0;
}
'''


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def sections(text):
    """[(file, [[old start, old count, new start, new count, [lines]]])]"""
    res, hunk = [], None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            res.append((line[6:], []))
            hunk = None
        elif line.startswith('--- '):
            hunk = None
        elif line.startswith('@@'):
            hunk = [int(v) for v in re.match(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', line).groups()] + [[]]
            res[-1][1].append(hunk)
        elif hunk is not None:
            hunk[4].append(line)
    return res


def patch(root, *more):
    return subprocess.run(['patch', '-p1', '--fuzz=0', *more, '-d', root, '-i', os.path.join(PATCHES, NAME)],
                          capture_output=True, text=True)


def main():
    same = [p for p in os.listdir(PATCHES) if p.startswith('0278-')]
    check(same == [NAME], 'one patch numbered 0278: %s' % same)
    with open(os.path.join(PATCHES, NAME), encoding='utf-8') as fh:
        secs = sections(fh.read())
    check([s[0] for s in secs] == FILES, 'touches only %s' % FILES)
    added = {}
    for fname, hunks in secs:
        for start, oc, _, nc, body in hunks:
            check(not any(ln.startswith('-') for ln in body), '%s only adds lines' % fname)
            check(sum(ln[:1] != '+' for ln in body) == oc and len(body) == nc, '%s @%d: hunk counts' % (fname, start))
            added[fname] = added.get(fname, '') + '\n'.join(ln[1:] for ln in body if ln.startswith('+')) + '\n'
    check('("panTo", &UIWidget::panTo)' in added.get(FILES[0], ''), 'Lua has UIWidget:panTo')
    code = added.get(FILES[1], '')
    check(not re.search(r'updateLayout|updateParentLayout|addEvent|callLua|setRect', re.sub(r'//.*', '', code)),
          'the pan runs no layout, no event and no Lua')

    tmp = tempfile.mkdtemp(prefix='pan-')
    try:
        if testskip.which('g++'):
            src = os.path.join(tmp, 't.cpp')
            with open(src, 'w', encoding='utf-8') as fh:
                fh.write(STUB + code + MAIN)
            r = subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', src, '-o', src + '.out'],
                               capture_output=True, text=True)
            check(r.returncode == 0, 'compiles: ' + r.stderr[-600:])
            if r.returncode == 0:
                r = subprocess.run([src + '.out'], capture_output=True, text=True)
                check(r.returncode == 0, 'runs: ' + r.stdout.strip())
        if testskip.which('patch'):
            tree = os.path.join(tmp, 'tree')
            for fname, hunks in secs:
                lines = []
                for start, _, _, _, body in hunks:
                    while len(lines) < start - 1:
                        lines.append('// filler %d' % len(lines))
                    lines += [ln[1:] for ln in body if ln[:1] != '+']
                path = os.path.join(tree, fname)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write('\n'.join(lines) + '\n')
            r = patch(tree)
            check(r.returncode == 0, 'applies to its own context: ' + (r.stdout + r.stderr)[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
    if base:
        r = patch(base, '--dry-run')
        check(r.returncode == 0, 'dry run on BASE_TREE: ' + (r.stdout + r.stderr)[-200:])
    print('pan_patch_test: %s' % ('ok' if not fails else '%d failure(s)' % fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
