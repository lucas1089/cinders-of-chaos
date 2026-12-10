// Test of "Design borders without ground" of the map editor (O955, patch 0292, editor/core/cindersborderpaint.h) on the
// Border Design of 0178: the outer ring, the inner ring with its slots turned to the other side, both, the grounds
// never in the plan, replace (a second stroke of a smaller shape takes the first border off), no replace (a piece
// already there is not laid twice), weighted variants seeded by the map position, empty slots counted, locked cells
// left alone, bad input, and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersborderpaint.h"

#include <algorithm>
#include <cstdio>
#include <map>
#include <string>

namespace bp = cinders_borderpaint;
namespace cbd = cinders_borderdesign;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                          \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                         \
        }                                                                                                              \
    } while (0)

// slot s -> item 100 + s
static bp::Options design(bp::Side side, bool replace = true)
{
    bp::Options o;
    o.side = side;
    o.replace = replace;
    for (int s = 1; s < 13; ++s) o.pieces[static_cast<size_t>(s)] = {{100 + s, 1}};
    return o;
}

// a W x H box with the region [a, b] x [a, b]
static bp::Input box(int W, int H, int a, int b)
{
    bp::Input in;
    in.w = W;
    in.h = H;
    in.x0 = 1000;
    in.y0 = 2000;
    in.region.assign(static_cast<size_t>(W) * H, 0);
    for (int y = a; y <= b; ++y)
        for (int x = a; x <= b; ++x) in.region[static_cast<size_t>(y) * W + x] = 1;
    return in;
}

static std::map<std::pair<int, int>, std::vector<int>> adds(const bp::Plan &p)
{
    std::map<std::pair<int, int>, std::vector<int>> m;
    for (const bp::CellPlan &c : p.cells) m[{c.x, c.y}] = c.add;
    return m;
}

int main()
{
    // ---- texts
    CHECK(std::string(bp::menuLabel().en) == "Design borders without ground" && std::string(bp::menuLabel().pt) == "Desenhar bordas sem chão");
    CHECK(std::string(bp::outerLabel().pt) == "Só por fora" && std::string(bp::innerLabel().pt) == "Só por dentro");
    CHECK(std::string(bp::replaceLabel().en) == "Replace earlier manual borders");
    CHECK(bp::sideFrom("outer") == bp::Side::Outer && bp::sideFrom("inner") == bp::Side::Inner && bp::sideFrom("x") == bp::Side::Both);

    // ---- outer only: the ring round a 3 x 3 region, the region untouched
    {
        const bp::Input in = box(7, 7, 2, 4);
        const bp::Plan p = bp::plan(in, design(bp::Side::Outer));
        CHECK(p.ok && p.removed == 0 && p.locked == 0 && p.missing == 0);
        const auto m = adds(p);
        CHECK(m.size() == 16); // 5 x 5 ring
        CHECK(m.at({3, 1}) == std::vector<int>{103}); // north of the region: the region to its south
        CHECK(m.at({3, 5}) == std::vector<int>{101}); // south: the region to its north
        CHECK(m.at({1, 3}) == std::vector<int>{102}); // west: the region to its east
        CHECK(m.at({5, 3}) == std::vector<int>{104});
        CHECK(m.at({1, 1}) == std::vector<int>{108}); // north-west diagonal: outer corner south-east
        CHECK(m.at({5, 5}) == std::vector<int>{105});
        CHECK(m.count({3, 3}) == 0 && m.count({2, 2}) == 0 && m.count({0, 0}) == 0);
        CHECK(p.laid == 16);
        CHECK(p.summary(false) == "16 pieces laid, 0 taken off, 0 locked tiles, 0 with no piece in the design");
        CHECK(p.summary(true).find("16 peças postas") == 0);
    }

    // ---- inner only: the region's own edge, slots turned; the middle and the ring untouched
    {
        const bp::Input in = box(7, 7, 2, 4);
        const bp::Plan p = bp::plan(in, design(bp::Side::Inner));
        const auto m = adds(p);
        CHECK(p.ok && m.size() == 8);
        CHECK(m.at({3, 2}) == std::vector<int>{100 + cbd::invertedSlot(1)}); // the top row: the outside to its north
        CHECK(m.at({3, 2}) == std::vector<int>{103});
        CHECK(m.at({2, 3}) == std::vector<int>{102});
        CHECK(m.at({2, 2}) == std::vector<int>{100 + cbd::invertedSlot(9)}); // corner: dnw turned
        CHECK(m.at({2, 2}) == std::vector<int>{108});
        CHECK(m.count({3, 3}) == 0 && m.count({3, 1}) == 0);
    }

    // ---- both: the two rings
    {
        const bp::Plan p = bp::plan(box(7, 7, 2, 4), design(bp::Side::Both));
        CHECK(p.ok && adds(p).size() == 24 && p.laid == 24);
    }

    // ---- replace: a second stroke of a smaller shape takes the first ring off and lays its own
    {
        bp::Input in = box(9, 9, 2, 6); // first a 5 x 5 region
        bp::Plan first = bp::plan(in, design(bp::Side::Outer));
        in.items.assign(static_cast<size_t>(9) * 9, {});
        in.items[0] = {4526}; // a ground-ish item that is not of the design: never taken off
        for (const bp::CellPlan &c : first.cells) in.items[static_cast<size_t>(c.y) * 9 + c.x] = c.add;
        // the second stroke: 3 x 3 in the middle
        in.region.assign(static_cast<size_t>(9) * 9, 0);
        for (int y = 3; y <= 5; ++y)
            for (int x = 3; x <= 5; ++x) in.region[static_cast<size_t>(y) * 9 + x] = 1;
        const bp::Plan p = bp::plan(in, design(bp::Side::Outer));
        CHECK(p.ok && p.removed == 24); // the old 7 x 7 ring
        CHECK(p.laid == 16);
        bool kept4526 = true;
        for (const bp::CellPlan &c : p.cells)
            for (int id : c.remove) kept4526 = kept4526 && id != 4526;
        CHECK(kept4526);
        // the same stroke again: no change at all
        for (const bp::CellPlan &c : p.cells) {
            std::vector<int> &now = in.items[static_cast<size_t>(c.y) * 9 + c.x];
            for (int id : c.remove) now.erase(std::find(now.begin(), now.end(), id));
            now.insert(now.end(), c.add.begin(), c.add.end());
        }
        const bp::Plan again = bp::plan(in, design(bp::Side::Outer));
        CHECK(again.ok && again.cells.empty() && again.kept == 16);
    }

    // ---- no replace: a piece already on the cell is not laid twice; the old ones stay
    {
        bp::Input in = box(7, 7, 2, 4);
        in.items.assign(static_cast<size_t>(7) * 7, {});
        in.items[static_cast<size_t>(1) * 7 + 3] = {103};
        in.items[static_cast<size_t>(0) * 7 + 0] = {111};
        const bp::Plan p = bp::plan(in, design(bp::Side::Outer, false));
        CHECK(p.ok && p.removed == 0 && p.laid == 15 && p.kept == 1);
        CHECK(adds(p).count({3, 1}) == 0);
    }

    // ---- weighted variants: by the map position, the same each run; empty slots counted
    {
        bp::Options o = design(bp::Side::Outer);
        o.pieces[3] = {{201, 1}, {202, 3}};
        o.pieces[1].clear();
        bp::Input strip;
        strip.w = 40;
        strip.h = 3;
        strip.region.assign(static_cast<size_t>(40) * 3, 0);
        for (int x = 0; x < 40; ++x) strip.region[static_cast<size_t>(2) * 40 + x] = 1; // the bottom row
        const bp::Plan p = bp::plan(strip, o);
        int a = 0, b = 0;
        for (const bp::CellPlan &c : p.cells)
            for (int id : c.add) {
                a += id == 201;
                b += id == 202;
            }
        CHECK(a + b == 40 && a > 0 && b > a);
        const bp::Plan p2 = bp::plan(strip, o);
        CHECK(adds(p) == adds(p2));
        bp::Input moved = strip;
        moved.x0 = 777;
        CHECK(adds(bp::plan(moved, o)) != adds(p));
        // the region on the top row of a box: the strip above has no slot 1 piece -> missing
        bp::Input top = strip;
        top.region.assign(static_cast<size_t>(40) * 3, 0);
        for (int x = 0; x < 40; ++x) top.region[x] = 1;
        const bp::Plan q = bp::plan(top, o);
        CHECK(q.ok && q.missing == 40 && q.laid == 0);
        CHECK(bp::pick({}, 1, 0, 0, 1) == 0 && bp::pick({{9, 0}}, 1, 0, 0, 1) == 9);
    }

    // ---- locked cells are left alone and counted
    {
        bp::Input in = box(7, 7, 2, 4);
        in.locked.assign(static_cast<size_t>(7) * 7, 0);
        for (int x = 0; x < 7; ++x) in.locked[static_cast<size_t>(1) * 7 + x] = 1; // the row north of the region
        const bp::Plan p = bp::plan(in, design(bp::Side::Outer));
        CHECK(p.ok && p.locked == 5 && p.laid == 11 && adds(p).count({3, 1}) == 0);
    }

    // ---- bad input
    {
        bp::Input in = box(7, 7, 2, 4);
        in.locked.assign(3, 0);
        CHECK(!bp::plan(in, design(bp::Side::Both)).ok);
        bp::Options none;
        const bp::Plan e = bp::plan(box(7, 7, 2, 4), none);
        CHECK(!e.ok && !e.notes.empty() && e.summary(true) == "bordas recusadas");
        bp::Input empty = box(7, 7, 2, 4);
        empty.region.assign(static_cast<size_t>(49), 0);
        CHECK(!bp::plan(empty, design(bp::Side::Both)).ok);
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("borderpaint core: all checks passed\n");
    return 0;
}
