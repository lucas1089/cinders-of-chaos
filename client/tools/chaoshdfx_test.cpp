// Unit test of the HD effects maths (base patch 0220, client/BASE.md "0220", O801).
//   d=$(mktemp -d); cut chaoshdfx.h out of base patch 0220 into $d (CLAUDE.md line), then
//   g++ -std=c++17 -I $d client/tools/chaoshdfx_test.cpp -o t
// Checks: keys and rows refuse bad fields and change nothing then; a later row replaces an earlier one; effects and missiles
// are apart; the frame of a one-shot spread over the effect's time and held at the end, a loop wraps by its fps; the cell of a
// frame; the square on the screen at 32 and 64 px tiles with its offset; the turn of a missile for every direction.
#include "chaoshdfx.h"
#include <cmath>
#include <cstdio>

using namespace chaos::hdfx;

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { ++failures; std::printf("FAIL line %d: %s  ", __LINE__, #cond); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static bool near(float a, double b) { return std::fabs(a - b) < 1e-4; }

int main()
{
    Table t;
    CHECK(!t.enabled, "off by default");
    CHECK(t.setKey("fire_burst", "/data/hdfx/fire_burst.png", 8, 4, 32, 15, 64, false), "a key");
    CHECK(t.setKey("orb_loop", "/data/hdfx/orb_loop.png", 8, 4, 32, 15, 128, true), "a loop key");
    CHECK(!t.setKey("Bad Name", "/data/hdfx/x.png", 8, 4, 32, 15, 64, false), "a bad name");
    CHECK(!t.setKey("x", "/data/../x.png", 8, 4, 32, 15, 64, false), "no '..'");
    CHECK(!t.setKey("x", "data/hdfx/x.png", 8, 4, 32, 15, 64, false), "a resource path starts with /");
    CHECK(!t.setKey("x", "/data/hdfx/x.png", 8, 4, 33, 15, 64, false), "more frames than cells");
    CHECK(!t.setKey("x", "/data/hdfx/x.png", 8, 4, 32, 0, 64, false), "no fps");
    CHECK(!t.setKey("x", "/data/hdfx/x.png", 8, 4, 32, 15, 1024, false), "a cell over 512 px");
    CHECK(t.keyCount() == 2, "bad keys added nothing (%d)", t.keyCount());

    CHECK(t.setRow(kKindEffect, 5, "fire_burst", 2.5, -6, -6, true, 747), "an effect row");
    CHECK(t.setRow(kKindMissile, 5, "orb_loop", 1.0, 0, 0, true, 0), "a missile row of the same id");
    CHECK(!t.setRow(kKindEffect, 6, "nope", 1.0, 0, 0, true, 0), "an unknown key");
    CHECK(!t.setRow(2, 6, "fire_burst", 1.0, 0, 0, true, 0), "an unknown kind");
    CHECK(!t.setRow(kKindEffect, 0, "fire_burst", 1.0, 0, 0, true, 0), "id 0");
    CHECK(!t.setRow(kKindEffect, 6, "fire_burst", 9.0, 0, 0, true, 0), "scale over 8");
    CHECK(!t.setRow(kKindEffect, 6, "fire_burst", 1.0, 300, 0, true, 0), "offset over 256");
    CHECK(!t.setRow(kKindEffect, 6, "fire_burst", 1.0, 0, 0, true, 70000), "duration over 60 s");
    CHECK(t.rowCount() == 2, "bad rows added nothing (%d)", t.rowCount());
    const Row* e = t.find(kKindEffect, 5);
    const Row* m = t.find(kKindMissile, 5);
    CHECK(e && m && e != m, "effects and missiles are apart");
    CHECK(e && e->key == 0 && near(e->scale, 2.5) && e->offX == -6 && e->add && e->durationMs == 747, "the effect row");
    CHECK(m && t.key(m->key) && t.key(m->key)->loop, "the missile row names the loop key");
    CHECK(!t.find(kKindEffect, 6), "no row, no HD");
    CHECK(t.setRow(kKindEffect, 5, "orb_loop", 1.5, 0, 0, false, 100), "a later row");
    CHECK(t.find(kKindEffect, 5)->key == 1 && !t.find(kKindEffect, 5)->add, "replaces the earlier one");
    CHECK(t.setKey("fire_burst", "/data/hdfx/fire2.png", 8, 4, 32, 15, 64, false), "a key again");
    CHECK(t.keyCount() == 2 && t.key(0)->file == "/data/hdfx/fire2.png", "replaces in place, rows keep pointing at it");

    // the frame for the time
    const Key& one = *t.key(0);
    CHECK(frameAt(one, 0, 800) == 0, "starts at 0");
    CHECK(frameAt(one, -5, 800) == 0, "before the start");
    CHECK(frameAt(one, 400, 800) == 16, "half way, frame 16 (%d)", frameAt(one, 400, 800));
    CHECK(frameAt(one, 799, 800) == 31, "the end (%d)", frameAt(one, 799, 800));
    CHECK(frameAt(one, 5000, 800) == 31, "held after the end");
    CHECK(frameAt(one, 1000, 0) == 15, "no time: by fps (%d)", frameAt(one, 1000, 0));
    const Key& loop = *t.key(1);
    CHECK(frameAt(loop, 1000, 800) == 15, "a loop runs by fps whatever the time");
    CHECK(frameAt(loop, 2200, 800) == 1, "and wraps (%d)", frameAt(loop, 2200, 800));
    Key single = one;
    single.frames = 1;
    CHECK(frameAt(single, 500, 800) == 0, "one frame");

    // the cell
    Box c = cellBox(one, 0);
    CHECK(c.x == 0 && c.y == 0 && c.w == 64 && c.h == 64, "first cell");
    c = cellBox(one, 9);
    CHECK(c.x == 64 && c.y == 64, "frame 9: column 1, row 1 (%d,%d)", c.x, c.y);
    c = cellBox(one, 31);
    CHECK(c.x == 7 * 64 && c.y == 3 * 64, "last cell");
    c = cellBox(one, 99);
    CHECK(c.x == 7 * 64 && c.y == 3 * 64, "past the end is the last cell");

    // the square on the screen
    Row r;
    r.scale = 2.0f;
    Box d = destBox(100, 200, 32, r);
    CHECK(d.w == 64 && d.h == 64 && d.x == 84 && d.y == 184, "2 tiles centred on the tile at 32 px (%d,%d %dx%d)", d.x, d.y, d.w, d.h);
    d = destBox(100, 200, 64, r);
    CHECK(d.w == 128 && d.x == 100 + 32 - 64 && d.y == 200 + 32 - 64, "at 64 px tiles (%d,%d)", d.x, d.y);
    r.scale = 1.5f;
    r.offX = -16;
    r.offY = 8;
    d = destBox(0, 0, 64, r);
    CHECK(d.w == 96 && d.x == 32 - 32 - 48 && d.y == 32 + 16 - 48, "offset in 32 px units doubles at 64 (%d,%d)", d.x, d.y);

    // the turn of a missile (a sheet flying right)
    CHECK(near(angleFor(10, 0), 0), "east 0");
    CHECK(near(angleFor(0, 10), kPi / 2), "south a quarter clockwise");
    CHECK(near(angleFor(-10, 0), kPi), "west half");
    CHECK(near(angleFor(0, -10), -kPi / 2), "north a quarter back");
    CHECK(near(angleFor(0, 0), 0), "no flight");
    CHECK(near(angleForDirection(1), 0) && near(angleForDirection(2), kPi / 2) && near(angleForDirection(3), kPi) &&
          near(angleForDirection(0), -kPi / 2), "the four sides");
    CHECK(near(angleForDirection(5), kPi / 4) && near(angleForDirection(6), 3 * kPi / 4) && near(angleForDirection(7), -3 * kPi / 4) &&
          near(angleForDirection(4), -kPi / 4), "the diagonals");
    CHECK(near(angleForDirection(8), 0) && near(angleForDirection(-1), 0), "no direction");

    // the client's one table
    table().clear();
    CHECK(table().keyCount() == 0 && !table().enabled, "the global table starts empty and off");
    t.clear();
    CHECK(t.keyCount() == 0 && t.rowCount() == 0, "clear empties keys and rows");

    if (failures) {
        std::printf("chaoshdfx_test: %d failed\n", failures);
        return 1;
    }
    std::printf("chaoshdfx_test: ok\n");
    return 0;
}
