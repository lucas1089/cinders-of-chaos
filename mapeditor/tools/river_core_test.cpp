// Test of the river and lake brush core of the map editor: cindersriver.h (with cindersjson.h and
// cinderstilecore.h of 0040). Synthetic regions only: straight and meandering rivers, a river along a bent stroke,
// roads crossed by bridges and fords, lakes from a rectangle and a circle with islands and a region mask, deep water,
// determinism and bad input. Run from the repository root.

#include "cindersriver.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace V = cinders_river;

static bool waterish(uint8_t l) { return l == V::Water || l == V::Deep || l == V::Bridge || l == V::Ford; }

static int bodies(const V::Canvas &c)
{
    std::vector<int> comp, sizes;
    return V::detail::components(c, [&](int x, int y) { return waterish(c.at(x, y)); }, comp, sizes);
}

static bool deepNeverTouchesLand(const V::Canvas &c)
{
    for (int y = 0; y < c.h; ++y)
        for (int x = 0; x < c.w; ++x) {
            if (c.at(x, y) != V::Deep) continue;
            if (x == 0 || y == 0 || x == c.w - 1 || y == c.h - 1) return false;
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                    if (!c.wet(x + dx, y + dy)) return false;
        }
    return true;
}

static void testWidth()
{
    for (int width = 1; width <= 6; ++width) {
        V::Canvas c(100, 40);
        V::RiverOptions o;
        o.width = width;
        o.meander = 0.0;
        V::paintRiver(c, {{0, 20}, {99, 20}}, o);
        V::finish(c);
        bool exact = true;
        for (int x = 0; x < c.w; ++x) {
            int n = 0;
            for (int y = 0; y < c.h; ++y) n += c.wet(x, y) ? 1 : 0;
            if (n != width) exact = false;
        }
        CHECK(exact, "straight river exactly width " + std::to_string(width));
        CHECK(deepNeverTouchesLand(c), "deep water off the land, width " + std::to_string(width));
        CHECK((c.count(V::Deep) > 0) == (width >= 3), "deep water only in a river of 3 or more (2 from the shore), width " + std::to_string(width));
        // meandering: never narrower along the main axis, and it does wander
        V::Canvas m(100, 40);
        o.meander = 3.0;
        o.seed = 11u + unsigned(width);
        V::paintRiver(m, {{0, 20}, {99, 20}}, o);
        V::finish(m);
        bool wide = true;
        int minY = 99, maxY = -1;
        for (int x = 0; x < m.w; ++x) {
            int n = 0;
            for (int y = 0; y < m.h; ++y)
                if (m.wet(x, y)) {
                    ++n;
                    minY = std::min(minY, y);
                    maxY = std::max(maxY, y);
                }
            if (n < width) wide = false;
        }
        CHECK(wide, "meandering river never narrower than " + std::to_string(width));
        CHECK(maxY - minY + 1 > width + 1, "the river meanders, width " + std::to_string(width));
        CHECK(maxY - minY + 1 <= width + 7, "the meander stays within 3 tiles a side");
        CHECK(bodies(m) == 1, "one water body, width " + std::to_string(width));
        CHECK(deepNeverTouchesLand(m), "deep water off the land, meandering");
    }
}

static void testJoinsAndRegion()
{
    // a bent stroke with points outside the box, width 1 (the thinnest), meandering
    V::Canvas c(60, 60);
    V::RiverOptions o;
    o.width = 1;
    o.meander = 2.5;
    o.seed = 3;
    V::paintRiver(c, {{-5, 3}, {20, 30}, {25, 50}, {70, 58}}, o);
    V::finish(c);
    CHECK(bodies(c) == 1, "a bent width 1 river joins");
    CHECK(!c.notes.empty() && c.notes[0].find("outside the region") != std::string::npos, "a point outside named");
    CHECK(c.wet(0, 3) && c.wet(59, 58), "the river runs to the clamped ends");

    // a region mask: no water outside it
    V::Canvas r(60, 40);
    r.region.assign(size_t(60 * 40), 0);
    for (int y = 5; y < 35; ++y)
        for (int x = 10; x < 50; ++x) r.region[r.idx(x, y)] = 1;
    o.width = 4;
    V::paintRiver(r, {{0, 20}, {59, 20}}, o);
    V::finish(r);
    bool outside = false;
    for (int y = 0; y < r.h; ++y)
        for (int x = 0; x < r.w; ++x)
            if (r.at(x, y) != V::Unchanged && !r.region[r.idx(x, y)]) outside = true;
    CHECK(!outside, "no river cell outside the region mask");
    CHECK(r.count(V::Water) > 0, "the river inside the mask");
}

static void testBridges()
{
    // a road 2 wide running north-south at x 40-41 and one running east-west at y 5 (the river never reaches it)
    V::Canvas plain(90, 40);
    V::Canvas c(90, 40);
    c.road.assign(size_t(90 * 40), 0);
    for (int y = 0; y < 40; ++y) {
        c.road[c.idx(40, y)] = 1;
        c.road[c.idx(41, y)] = 1;
    }
    for (int x = 0; x < 90; ++x) c.road[c.idx(x, 5)] = 1;
    V::RiverOptions o;
    o.width = 5;
    o.meander = 2.0;
    o.seed = 9;
    V::paintRiver(plain, {{0, 22}, {89, 22}}, o);
    V::paintRiver(c, {{0, 22}, {89, 22}}, o);
    V::finish(plain);
    V::finish(c);
    // bridges exactly on the road cells the river covers
    bool exact = true;
    int expect = 0;
    for (int y = 0; y < 40; ++y)
        for (int x = 0; x < 90; ++x) {
            const bool under = c.isRoad(x, y) && plain.at(x, y) != V::Unchanged;
            expect += under ? 1 : 0;
            if ((c.at(x, y) == V::Bridge) != under) exact = false;
            if (!c.isRoad(x, y) && c.at(x, y) != V::Unchanged && plain.at(x, y) == V::Unchanged) exact = false;
        }
    CHECK(exact && expect > 0, "bridges exactly where the road crosses");
    CHECK(int(c.bridges.size()) == expect && c.fords.empty(), "every bridge cell listed");
    bool flow = true;
    for (const V::Crossing &b : c.bridges) flow = flow && b.flow == V::FlowEW && (b.x == 40 || b.x == 41);
    CHECK(flow, "an east-west river: flow EW at the road");
    // the road joined across the river
    std::vector<int> comp, sizes;
    const int roads = V::detail::components(c, [&](int x, int y) { return c.isRoad(x, y) && (c.at(x, y) == V::Unchanged || c.at(x, y) == V::Bridge); }, comp, sizes);
    CHECK(roads == 1, "the road stays joined across");
    CHECK(bodies(c) == 1, "the river and its bridges are one body");
    CHECK(deepNeverTouchesLand(c), "no deep water next to a bridge");
    for (int y = 0; y < 40; ++y)
        for (int x = 0; x < 90; ++x)
            if (c.at(x, y) == V::Deep)
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx) CHECK(c.at(x + dx, y + dy) != V::Bridge, "deep beside a bridge");

    // a north-south river under an east-west road: flow NS; fords instead
    V::Canvas f(40, 60);
    f.road.assign(size_t(40 * 60), 0);
    for (int x = 0; x < 40; ++x) f.road[f.idx(x, 30)] = 1;
    o.ford = true;
    o.width = 3;
    V::paintRiver(f, {{20, 0}, {20, 59}}, o);
    V::finish(f);
    CHECK(f.bridges.empty() && f.fords.size() >= 3, "fords instead of bridges");
    bool ns = true;
    for (const V::Crossing &b : f.fords) ns = ns && b.flow == V::FlowNS && b.y == 30 && f.at(b.x, b.y) == V::Ford;
    CHECK(ns, "a north-south river: flow NS, fords on the road");
    CHECK(V::summary(f).find("3 fords") != std::string::npos || V::summary(f).find(" fords") != std::string::npos, "summary: " + V::summary(f));
    CHECK(V::summary(c, true).find(" pontes") != std::string::npos, "summary pt-BR: " + V::summary(c, true));
}

static void testLakes()
{
    V::Canvas c(70, 50);
    c.region.assign(size_t(70 * 50), 0);
    for (int y = 0; y < 50; ++y)
        for (int x = 0; x < 52; ++x) c.region[c.idx(x, y)] = 1; // the lake rectangle runs past the mask's east edge
    c.road.assign(size_t(70 * 50), 0);
    for (int y = 0; y < 50; ++y) c.road[c.idx(12, y)] = 1;
    V::LakeOptions o;
    o.roughness = 0.6;
    o.islands = 2;
    o.seed = 21;
    V::paintLake(c, V::LakeShape::rect(8, 6, 60, 44), o);
    V::finish(c);
    bool outside = false, road = false;
    for (int y = 0; y < c.h; ++y)
        for (int x = 0; x < c.w; ++x) {
            if (c.at(x, y) != V::Unchanged && !c.region[c.idx(x, y)]) outside = true;
            if (c.isRoad(x, y) && c.at(x, y) != V::Unchanged) road = true;
        }
    CHECK(!outside, "no lake cell outside the region");
    CHECK(!road, "a lake leaves the road (a causeway)");
    CHECK(c.count(V::Water) + c.count(V::Deep) > 500, "a big lake");
    CHECK(c.count(V::Deep) > 0 && deepNeverTouchesLand(c), "deep water in the lake, off the land");
    // islands: land groups that do not reach the edge of the lake's box and are not the road
    std::vector<int> comp, sizes;
    V::detail::components(c, [&](int x, int y) { return c.at(x, y) == V::Unchanged && !c.isRoad(x, y); }, comp, sizes);
    std::vector<uint8_t> edge(sizes.size(), 0);
    for (int y = 0; y < c.h; ++y)
        for (int x = 0; x < c.w; ++x) {
            const int k = comp[c.idx(x, y)];
            if (k < 0) continue;
            if (x <= 8 || y <= 6 || x >= 51 || y >= 44 || c.isRoad(x - 1, y) || c.isRoad(x + 1, y)) edge[size_t(k)] = 1;
        }
    int islands = 0;
    for (uint8_t e : edge) islands += e ? 0 : 1;
    CHECK(islands >= 2, "two islands at least: " + std::to_string(islands));
    CHECK(c.notes.empty(), "no shortfall of islands");

    // a circle lake: rough edge, one body
    V::Canvas r(50, 50);
    V::LakeOptions ro;
    ro.seed = 4;
    V::paintLake(r, V::LakeShape::round(25, 25, 10), ro);
    V::finish(r);
    CHECK(bodies(r) == 1, "the circle lake is one body");
    CHECK(r.wet(25, 25) && !r.wet(25, 2) && !r.wet(2, 25), "the circle lake in its place");
    const int smooth = r.count(V::Water) + r.count(V::Deep);
    CHECK(smooth > 150 && smooth < 500, "the circle's area: " + std::to_string(smooth));

    // the same seed, the same lake; another, another
    V::Canvas r2(50, 50), r3(50, 50);
    V::paintLake(r2, V::LakeShape::round(25, 25, 10), ro);
    V::finish(r2);
    ro.seed = 5;
    V::paintLake(r3, V::LakeShape::round(25, 25, 10), ro);
    V::finish(r3);
    CHECK(r2.label == r.label, "lake deterministic");
    CHECK(r3.label != r.label, "the seed changes the lake");

    // bad shapes named
    V::Canvas b(20, 20);
    V::paintLake(b, V::LakeShape::round(5, 5, 0), ro);
    V::paintLake(b, V::LakeShape::rect(3, 3, 3, 9), ro);
    V::LakeOptions many = ro;
    many.islands = 9;
    V::paintLake(b, V::LakeShape::round(10, 10, 3), many);
    CHECK(b.notes.size() >= 3, "bad lakes and too many islands named");
}

static void testDeterminismAndBad()
{
    V::RiverOptions o;
    o.width = 4;
    o.meander = 2.0;
    o.seed = 42;
    V::Canvas a(80, 50), b(80, 50), d(80, 50);
    V::paintRiver(a, {{0, 10}, {40, 40}, {79, 25}}, o);
    V::paintRiver(b, {{0, 10}, {40, 40}, {79, 25}}, o);
    o.seed = 43;
    V::paintRiver(d, {{0, 10}, {40, 40}, {79, 25}}, o);
    CHECK(a.label == b.label, "river deterministic");
    CHECK(a.label != d.label, "the seed moves the river");

    V::Canvas c(30, 30);
    V::RiverOptions big;
    big.width = 9;
    V::paintRiver(c, {{0, 15}, {29, 15}}, big);
    CHECK(!c.notes.empty() && c.notes[0].find("clamped to 6") != std::string::npos, "width 9 clamped and named");
    V::paintRiver(c, {}, big);
    CHECK(c.notes.back().find("at least one point") != std::string::npos, "an empty stroke named");
    V::Canvas one(10, 10);
    V::paintRiver(one, {{4, 4}}, V::RiverOptions());
    CHECK(one.count(V::Water) == 9, "a one point river is one square");
    V::Canvas broken(10, 10);
    broken.road.assign(3, 1);
    V::paintRiver(broken, {{0, 0}, {9, 9}}, V::RiverOptions());
    CHECK(!broken.notes.empty() && broken.count(V::Water) == 0, "masks of the wrong size named");
    CHECK(std::string(V::labelName(V::Deep).pt) == "água funda" && std::string(V::riverLabel().en) == "River Brush", "labels");
}

int main()
{
    testWidth();
    testJoinsAndRegion();
    testBridges();
    testLakes();
    testDeterminismAndBad();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("river core: all checks passed\n");
    return 0;
}
