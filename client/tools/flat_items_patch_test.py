#!/usr/bin/env python3
"""Guard for client base patch 0276: an item that lies flat on the floor is drawn under every creature (O1216, client/BASE.md
"0276").

Checks that one patch has the number, touches only map.h, luafunctions_client.cpp and tile.cpp of src/client, only adds lines,
with the counts right, and binds the three g_map functions. Then it applies it with patch -p1 --fuzz=0 to a tree rebuilt from its
own context. Then it draws: the added lines of tile.cpp are compiled with stubs and a 3 x 3 seal held by the south east tile is
drawn with a creature on every one of its nine tiles; the seal must come after the ground and before every creature when its id
is a ground item, and over the creature on its middle when it is not (the fault). With BASE_TREE=<client source root with
0001-0274 applied> the same picture is drawn by the real Tile::drawGround and Tile::drawBottom, patched, and the patch is dry-run
on that tree.
Run: python3 -I client/tools/flat_items_patch_test.py (standard library; the drawing needs g++)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(os.path.dirname(HERE), 'base-patches')
NAME = '0276-flat-items-under-creatures.patch'
FILES = ['src/client/luafunctions_client.cpp', 'src/client/map.h', 'src/client/tile.cpp']
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def read(path):
    with open(path, encoding='utf-8', errors='replace') as fh:
        return fh.read()


def sections(text):
    """[(file, [(old start, old count, new start, new count, [lines])])]"""
    res, cur, hunk = [], None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = (line[6:], [])
            res.append(cur)
            hunk = None
        elif line.startswith('--- '):
            hunk = None
        elif line.startswith('@@'):
            m = re.match(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@', line)
            hunk = [int(g) for g in m.groups()] + [[]]
            cur[1].append(hunk)
        elif hunk is not None:
            hunk[4].append(line)
    return res


STUBS = r'''
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <unordered_set>
#include <vector>
typedef unsigned int uint;
struct Point { int x, y; Point(int a = 0, int b = 0) : x(a), y(b) {}
  Point operator+(const Point& o) const { return Point(x + o.x, y + o.y); } Point operator-(int n) const { return Point(x - n, y - n); }
  Point operator-(const Point& o) const { return Point(x - o.x, y - o.y); } };
struct LightView { void addLight(const Point&, int, int) {} };
struct Rect { Rect(const Point&, int, int) {} };
struct Color { int v = 0; static Color alpha; bool operator!=(const Color& o) const { return v != o.v; } };
Color Color::alpha;
struct Otc { enum { MAX_ELEVATION = 24, GameMapDrawGroundFirst = 1, GameMapIgnoreCorpseCorrection = 2 }; };
std::vector<std::string> drawn;
struct Thing { int id; char kind; std::string name;   // g ground, c creature, i common item
  bool isGround() const { return kind == 'g'; } bool isGroundBorder() const { return false; } bool isOnBottom() const { return false; }
  bool isOnTop() const { return false; } bool isCreature() const { return kind == 'c'; } bool isHidden() const { return false; }
  bool isLyingCorpse() const { return false; } int getElevation() const { return 0; } int getWidth() const { return kind == 'i' ? 3 : 1; }
  int getHeight() const { return getWidth(); } bool hasDisplacement() const { return false; } uint32_t getId() const { return id; }
  void draw(const Point&, bool, LightView*) { drawn.push_back(name); } };
typedef std::shared_ptr<Thing> ThingPtr;
struct NegativeOffset { static bool useGroundFirstPass(bool f, bool) { return f; }
  static bool isFlatGround(bool g, int, int, bool) { return g; } };
struct Game { bool getFeature(int) { return true; } } g_game;
struct Sprites { int spriteSize() { return 32; } float getOffsetFactor() { return 1; } } g_sprites;
struct Queue { void addFilledRect(const Rect&, Color) {} };
Queue queue_, *g_drawQueue = &queue_;
struct Position { int x = 0, y = 0, z = 0; Position translated(int, int) const { return *this; } };
struct Tile; typedef std::shared_ptr<Tile> TilePtr;
struct Map { std::unordered_set<int> m_groundItems; TilePtr getTile(const Position&) { return nullptr; }
@MAP@
} g_map;
struct Tile { std::vector<ThingPtr> m_things; int m_topDraws = 0; uint8_t m_drawElevation = 0; Color m_fill; Position m_position;
  bool hasTranslucentLight() { return false; } void drawTop(const Point&, LightView*) {}
  void drawCreatures(const Point&, LightView*) { for (auto& t : m_things) if (t->isCreature()) drawn.push_back(t->name); }
  void drawGround(const Point& dest, LightView* lightView, const bool negativeOffsetPass);
  void drawBottom(const Point& dest, LightView* lightView, const bool negativeOffsetPass); };
@TILE@
int main() {
  for (int on = 0; on < 2; ++on) {
    drawn.clear(); g_map.clearGroundItems(); g_map.setGroundItem(33985, on == 1);
    std::vector<Tile> tiles(9);
    for (int i = 0; i < 9; ++i) {
      tiles[i].m_things.push_back(ThingPtr(new Thing{100, 'g', "ground"}));
      tiles[i].m_things.push_back(ThingPtr(new Thing{1, 'c', "creature" + std::to_string(i)}));
    }
    tiles[8].m_things.push_back(ThingPtr(new Thing{33985, 'i', "seal"}));
    tiles[8].m_things.push_back(ThingPtr(new Thing{3031, 'i', "coin"}));
    for (auto& t : tiles) t.drawGround(Point(), nullptr, false);
    for (auto& t : tiles) { t.drawBottom(Point(), nullptr, false); t.drawCreatures(Point(), nullptr); }
    for (auto& s : drawn) printf("%s ", s.c_str());
    printf("\n");
  }
}
'''
# what stands round the added lines, for a run without the client's source
FRAME = '''void Tile::drawGround(const Point& dest, LightView* lightView, const bool negativeOffsetPass)
{
    (void)negativeOffsetPass;
    m_drawElevation = 0;
    for (const ThingPtr& thing : m_things)
        if (thing->isGround()) thing->draw(dest, true, lightView);
%s
}
void Tile::drawBottom(const Point& dest, LightView* lightView, const bool negativeOffsetPass)
{
    (void)negativeOffsetPass;
    for (auto it = m_things.rbegin(); it != m_things.rend(); ++it) {
        const ThingPtr& thing = *it;
        if (thing->isGround() || thing->isCreature()) break;
%s
        thing->draw(dest, true, lightView);
    }
}
'''


def picture(gpp, map_part, tile_part, what):
    d = tempfile.mkdtemp()
    try:
        src = os.path.join(d, 't.cpp')
        with open(src, 'w', encoding='utf-8') as fh:
            fh.write(STUBS.replace('@MAP@', map_part).replace('@TILE@', tile_part))
        r = subprocess.run([gpp, '-std=c++17', '-o', os.path.join(d, 't'), src], capture_output=True, text=True)
        check(r.returncode == 0, '%s compiles: %s' % (what, r.stderr[:1500]))
        if r.returncode:
            return
        off, on = [ln.split() for ln in subprocess.run([os.path.join(d, 't')], capture_output=True, text=True).stdout.splitlines()]
        people = ['creature%d' % i for i in range(9)]
        check(off.count('seal') == on.count('seal') == 1, '%s: the seal is drawn once' % what)
        check(off.index('seal') > off.index('creature4'), '%s: the fault, a plain item covers the creature on its middle' % what)
        check(all(on.index('seal') < on.index(p) for p in people), '%s: every creature is above the seal: %s' % (what, on))
        check(on.index('seal') > max(i for i, n in enumerate(on) if n == 'ground'), '%s: the seal is above all nine grounds' % what)
        check(on.count('coin') == 1 and on.index('coin') > on.index('creature7'), '%s: any other item keeps its place' % what)
    finally:
        shutil.rmtree(d)


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def main():
    numbered = [n for n in os.listdir(PATCHES) if n.startswith('0276-')]
    check(numbered == [NAME], 'one patch numbered 0276: %s' % numbered)
    path = os.path.join(PATCHES, NAME)
    secs = sections(read(path))
    check([f for f, _ in secs] == FILES, 'files %s' % [f for f, _ in secs])
    added = {}
    for f, hunks in secs:
        for _os, oc, _ns, nc, body in hunks:
            plus = [ln[1:] for ln in body if ln.startswith('+')]
            check(not any(ln.startswith('-') for ln in body), '%s only adds lines' % f)
            check(len(body) - len(plus) == oc and len(body) == nc, '%s: hunk counts' % f)
            added.setdefault(f, []).append('\n'.join(plus))
    for fn in ('setGroundItem', 'isGroundItem', 'clearGroundItems'):
        check('"g_map", "%s", &Map::%s' % (fn, fn) in '\n'.join(added[FILES[0]]), 'g_map.%s is bound' % fn)

    tmp = tempfile.mkdtemp()
    try:
        for f, hunks in secs:
            lines = ['// filler %d' % i for i in range(max(h[0] + h[1] for h in hunks) + 5)]
            for start, oc, _ns, _nc, body in hunks:
                lines[start - 1:start - 1 + oc] = [ln[1:] for ln in body if not ln.startswith('+')]
            os.makedirs(os.path.dirname(os.path.join(tmp, f)), exist_ok=True)
            with open(os.path.join(tmp, f), 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines) + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-d', tmp, '-i', path], capture_output=True, text=True)
        check(r.returncode == 0, 'patch applies with --fuzz=0: %s %s' % (r.stdout, r.stderr))
    finally:
        shutil.rmtree(tmp)

    map_part = added[FILES[1]][0]
    gpp = testskip.which('g++', 'clang++')
    if gpp:
        picture(gpp, map_part, FRAME % tuple(added[FILES[2]]), 'the added lines')
    base = testskip.given('BASE_TREE', 'the real Tile functions')
    if base:
        tmp = tempfile.mkdtemp()
        try:
            for f in FILES:
                os.makedirs(os.path.dirname(os.path.join(tmp, f)), exist_ok=True)
                shutil.copy(os.path.join(base, f), os.path.join(tmp, f))
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-s', '-d', tmp, '-i', path], capture_output=True, text=True)
            check(r.returncode == 0, 'patch on BASE_TREE: %s %s' % (r.stdout, r.stderr))
            tile = read(os.path.join(tmp, FILES[2]))
            if gpp and r.returncode == 0:
                picture(gpp, map_part, function(tile, 'void Tile::drawGround(') + function(tile, 'void Tile::drawBottom('),
                        'the real functions')
        finally:
            shutil.rmtree(tmp)
    print('flat_items_patch_test: %s' % ('ok' if fails == 0 else '%d failures' % fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
