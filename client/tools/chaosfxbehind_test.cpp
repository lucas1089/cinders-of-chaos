// Unit test of magic effects behind the characters (base patch 0249, O994, client/BASE.md "0249").
//   g++ -std=c++17 -I DIR client/tools/chaosfxbehind_test.cpp -o t   (DIR holds chaosfxbehind.h, extracted from the patch)
// Checks: the host of an effect is the earliest tile with a creature in its box; no creature keeps the stock place; the box
// is capped; the grid refuses a huge floor and positions off it; the plan hands each host's slice out once, sorted, and the
// pending runs; the blend order; the stamps. Then a model of MapView::drawFloor's painter order on a 7 x 7 floor (bottom,
// planned effects, creatures, top with the unplanned effects): with the plan every creature comes after every effect that
// can reach it, wherever the effect stands; without it the stock order puts the later tiles' effects over the creature.
#include "chaosfxbehind.h"
#include <cstdio>
#include <string>
#include <vector>

using namespace chaos::fxbehind;

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { ++failures; std::printf("FAIL line %d: %s  ", __LINE__, #cond); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

struct Fx {
    int x, y, w, h;
    std::string name;
};

struct Slot {
    int fx;
};

// painter order of a floor: row by row, left to right (the order of the tiles vector; any order works, the plan keys on it)
static int orderOf(int x, int y, int size) { return y * size + x; }

// the draw list of one floor; with plan the effects of a creature's box are drawn on the host before its creatures
static std::vector<std::string> drawFloor(int size, const std::vector<std::pair<int, int>>& creatures, const std::vector<Fx>& fx, bool plan)
{
    Grid grid;
    Plan<Slot> p;
    std::vector<bool> planned(fx.size(), false);
    auto hasCreature = [&](int x, int y) {
        for (auto& c : creatures)
            if (c.first == x && c.second == y)
                return true;
        return false;
    };
    if (plan) {
        grid.reset(0, 0, size - 1, size - 1);
        for (int y = 0; y < size; ++y)
            for (int x = 0; x < size; ++x)
                grid.set(x, y, orderOf(x, y, size), hasCreature(x, y));
        for (size_t i = 0; i < fx.size(); ++i) {
            int host = grid.hostFor(fx[i].x, fx[i].y, fx[i].w, fx[i].h);
            if (host != kNone) {
                p.add(host, Slot{ (int)i });
                planned[i] = true;
            }
        }
        p.finish();
    }
    std::vector<std::string> out;
    for (int y = 0; y < size; ++y) {
        for (int x = 0; x < size; ++x) {
            out.push_back("bottom " + std::to_string(x) + "," + std::to_string(y));
            auto r = p.take(plan ? grid.orderAt(x, y) : kNone);
            for (size_t k = r.first; k < r.second; ++k)
                out.push_back("fx " + fx[p.at(k).item.fx].name);
            if (hasCreature(x, y))
                out.push_back("creature " + std::to_string(x) + "," + std::to_string(y));
            for (size_t i = 0; i < fx.size(); ++i)
                if (!planned[i] && fx[i].x == x && fx[i].y == y)
                    out.push_back("fx " + fx[i].name);
        }
    }
    return out;
}

static int indexOf(const std::vector<std::string>& v, const std::string& s)
{
    for (size_t i = 0; i < v.size(); ++i)
        if (v[i] == s)
            return (int)i;
    return -1;
}

// does the w x h box of the effect reach the creature's tile
static bool reaches(const Fx& f, int cx, int cy)
{
    return cx <= f.x && cy <= f.y && cx > f.x - f.w && cy > f.y - f.h;
}

int main()
{
    // grid and host
    Grid g;
    CHECK(!g.valid(), "an empty grid");
    CHECK(!g.reset(3, 3, 2, 2) && !g.valid(), "no tiles: no grid");
    CHECK(!g.reset(0, 0, 200, 200) && !g.valid(), "a floor over %d tiles is not planned", kMaxCells);
    CHECK(g.reset(100, 200, 109, 209), "a 10 x 10 floor at 100,200");
    for (int y = 200; y < 210; ++y)
        for (int x = 100; x < 110; ++x)
            g.set(x, y, (y - 200) * 10 + (x - 100), false);
    CHECK(g.orderAt(100, 200) == 0 && g.orderAt(109, 209) == 99, "draw orders kept");
    CHECK(g.orderAt(99, 200) == kNone && g.orderAt(110, 205) == kNone && g.orderAt(105, 199) == kNone, "off the floor: none");
    g.set(50, 50, 7, true);
    CHECK(!g.creatureAt(50, 50), "a set off the floor is ignored");
    CHECK(g.hostFor(105, 205, 3, 3) == kNone, "no creature in the box: none (the stock place)");
    g.set(104, 204, 44, true);
    CHECK(g.creatureAt(104, 204), "a creature");
    CHECK(g.hostFor(105, 205, 1, 1) == kNone, "a 1 x 1 effect next to the creature does not reach it");
    CHECK(g.hostFor(105, 205, 2, 2) == 44, "a 2 x 2 effect south-east of the creature hosts on it: %d", g.hostFor(105, 205, 2, 2));
    CHECK(g.hostFor(104, 204, 1, 1) == 44, "an effect on the creature's tile hosts on that tile");
    CHECK(g.hostFor(103, 203, 3, 3) == kNone, "an effect north-west of the creature never reaches it (art goes up and left)");
    g.set(102, 203, 32, true);
    CHECK(g.hostFor(105, 205, 4, 4) == 32, "two creatures in the box: the earlier one hosts: %d", g.hostFor(105, 205, 4, 4));
    g.set(100, 200, 0, true);
    CHECK(g.hostFor(109, 209, 50, 50) != 0, "the box is capped at %d tiles each way", kMaxSpan);
    CHECK(g.hostFor(107, 207, kMaxSpan, kMaxSpan) == 0, "a box of %d reaches 100,200", kMaxSpan);
    CHECK(g.hostFor(105, 205, 0, -3) == kNone, "a box under 1 counts as 1 x 1");
    CHECK(g.reset(0, 0, 4, 4) && g.hostFor(1, 1, 2, 2) == kNone, "a reset clears the creatures");

    // plan: sorted by host, insertion order kept within one host, each host once, the pending runs
    Plan<Slot> p;
    p.add(5, Slot{ 0 });
    p.add(2, Slot{ 1 });
    p.add(5, Slot{ 2 });
    p.add(kNone, Slot{ 3 });
    p.add(9, Slot{ 4 });
    p.finish();
    CHECK(p.size() == 4, "a host of none is not planned: %zu", p.size());
    auto r = p.take(5);
    CHECK(r.second - r.first == 2 && p.at(r.first).item.fx == 0 && p.at(r.first + 1).item.fx == 2, "host 5: its two, in order");
    r = p.take(5);
    CHECK(r.first == r.second, "a host is taken once");
    r = p.take(3);
    CHECK(r.first == r.second, "a tile without a plan: nothing");
    r = p.take(kNone);
    CHECK(r.first == r.second, "no order: nothing");
    std::vector<int> left;
    p.pending([&](size_t a, size_t b) {
        for (size_t k = a; k < b; ++k)
            left.push_back(p.at(k).item.fx);
    });
    CHECK(left.size() == 2 && left[0] == 1 && left[1] == 4, "the hosts never reached are pending: %zu", left.size());
    int again = 0;
    p.pending([&](size_t, size_t) { ++again; });
    CHECK(again == 0, "pending once");
    p.clear();
    CHECK(p.empty(), "clear");

    // blends and stamps
    CHECK(blendFor(false, false) == BlendNormal && blendFor(false, true) == BlendNormal, "not on the glow list: normal");
    CHECK(blendFor(true, false) == BlendGlowRange, "glow list, sprite: the tile's additive range");
    CHECK(blendFor(true, true) == BlendGlowOwn, "glow list, HD sheet: its row's own blend (0243)");
    CHECK(BlendNormal < BlendGlowRange && BlendGlowRange < BlendGlowOwn, "the draw order of the passes");
    CHECK(nextStamp(1) == 2 && nextStamp(0xffffffffu) == 1, "a stamp is never 0");
    CHECK(skipInTop(true, 7, 7) && !skipInTop(false, 7, 7) && !skipInTop(true, 6, 7) && !skipInTop(true, 0, 0),
          "drawTop skips only the effects its floor planned, while the floor is drawn");

    // the painter model
    const int N = 7;
    std::vector<std::pair<int, int>> creatures = { { 3, 3 } };
    std::vector<Fx> fx = {
        { 3, 3, 1, 1, "own tile" },           // a hit on the creature
        { 4, 4, 2, 2, "south-east 2x2" },     // a big effect on the next diagonal
        { 5, 5, 3, 3, "far south-east 3x3" },
        { 3, 4, 1, 2, "south 1x2" },
        { 4, 3, 2, 1, "east 2x1" },
        { 1, 1, 3, 3, "north-west 3x3" },     // cannot reach: drawn before the creature anyway
        { 6, 0, 2, 2, "elsewhere" },          // no creature in reach: keeps its place
    };
    std::vector<std::string> stock = drawFloor(N, creatures, fx, false);
    std::vector<std::string> behind = drawFloor(N, creatures, fx, true);
    int stockCovered = 0;
    for (const Fx& f : fx) {
        int c = indexOf(behind, "creature 3,3"), e = indexOf(behind, "fx " + f.name);
        CHECK(c >= 0 && e >= 0, "%s drawn", f.name.c_str());
        if (reaches(f, 3, 3)) {
            CHECK(e < c, "with the plan the creature is over \"%s\" (%d < %d)", f.name.c_str(), e, c);
            if (indexOf(stock, "fx " + f.name) > indexOf(stock, "creature 3,3"))
                ++stockCovered;
        }
    }
    CHECK(stockCovered == 5, "the stock order covers the creature with 5 effects: %d", stockCovered);
    CHECK(indexOf(behind, "fx own tile") > indexOf(behind, "bottom 3,3"), "the effect stays over its tile's bottom layer");
    CHECK(indexOf(behind, "fx elsewhere") == indexOf(behind, "bottom 6,0") + 1 &&
          indexOf(stock, "fx elsewhere") == indexOf(stock, "bottom 6,0") + 1, "an effect far from creatures keeps its place");
    CHECK(behind.size() == stock.size(), "every effect drawn once: %zu / %zu", behind.size(), stock.size());

    // two creatures, one big effect between them: both over it
    creatures = { { 2, 2 }, { 4, 4 } };
    fx = { { 4, 4, 3, 3, "between" } };
    behind = drawFloor(N, creatures, fx, true);
    CHECK(indexOf(behind, "fx between") < indexOf(behind, "creature 2,2") &&
          indexOf(behind, "fx between") < indexOf(behind, "creature 4,4"), "both creatures over the big effect");
    CHECK(indexOf(behind, "fx between") > indexOf(behind, "bottom 2,2"), "drawn after the host's bottom layer");

    if (failures) {
        std::printf("%d failed\n", failures);
        return 1;
    }
    std::printf("effects behind the characters: ok\n");
    return 0;
}
