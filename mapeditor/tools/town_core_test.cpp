// Tests of the town builders core (O937, mapeditor patch 0220, editor/core/cinderstown.h).
// CI cuts the header and its dependencies out of the patches into a folder and builds:
//   g++ -std=c++17 -Wall -Wextra -Werror -I DIR mapeditor/tools/town_core_test.cpp
#include "cinderstown.h"

#include <cstdio>
#include <set>
#include <string>

namespace ct = cinders_town;
using namespace cinders_town;

static int g_fail = 0, g_pass = 0;
#define CHECK(cond, what)                                                         \
    do {                                                                          \
        if (cond) ++g_pass;                                                       \
        else {                                                                    \
            ++g_fail;                                                             \
            std::printf("FAIL %s:%d %s (%s)\n", __FILE__, __LINE__, what, #cond); \
        }                                                                         \
    } while (0)

static ct::Kit kit()
{
    ct::Kit k;
    k.house.bedHead = 1754;
    k.house.bedFoot = 1755;
    return k;
}

static ct::Options opts(ct::Kind kind, uint32_t seed)
{
    ct::Options o;
    o.kind = kind;
    o.seed = seed;
    return o;
}

static bool sameCells(const ct::Plan &a, const ct::Plan &b)
{
    if (a.w != b.w || a.h != b.h || a.cells.size() != b.cells.size() || a.houses.size() != b.houses.size()) return false;
    for (size_t i = 0; i < a.cells.size(); ++i) {
        const ct::Cell &x = a.cells[i], &y = b.cells[i];
        if (x.role != y.role || x.dir != y.dir || x.piece != y.piece || x.pz != y.pz || x.torch != y.torch || x.house != y.house) return false;
    }
    for (size_t i = 0; i < a.houses.size(); ++i)
    {
        const auto &ha = a.houses[i], &hb = b.houses[i];
        if (ha.x != hb.x || ha.y != hb.y || ha.w != hb.w || ha.h != hb.h || ha.storeys.size() != hb.storeys.size()) return false;
        for (size_t s = 0; s < ha.storeys.size(); ++s)
            for (size_t c = 0; c < ha.storeys[s].cells.size(); ++c)
                if (ha.storeys[s].cells[c].items != hb.storeys[s].cells[c].items || ha.storeys[s].cells[c].role != hb.storeys[s].cells[c].role) return false;
    }
    return a.marks.size() == b.marks.size() && a.lockers == b.lockers && a.stalls == b.stalls;
}

static bool boxesOverlap(int ax, int ay, int aw, int ah, int bx, int by, int bw, int bh)
{
    return ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
}

// no two houses overlap, no house overlaps a building, every box inside the plan
static bool noOverlap(const ct::Plan &p)
{
    for (size_t i = 0; i < p.houses.size(); ++i) {
        const auto &a = p.houses[i];
        if (a.x < 0 || a.y < 0 || a.x + a.w > p.w || a.y + a.h > p.h) return false;
        for (size_t j = i + 1; j < p.houses.size(); ++j) {
            const auto &b = p.houses[j];
            if (boxesOverlap(a.x, a.y, a.w, a.h, b.x, b.y, b.w, b.h)) return false;
        }
        for (const ct::Building &b : p.buildings)
            if (boxesOverlap(a.x, a.y, a.w, a.h, b.x, b.y, b.w, b.h)) return false;
    }
    for (size_t i = 0; i < p.buildings.size(); ++i)
        for (size_t j = i + 1; j < p.buildings.size(); ++j) {
            const auto &a = p.buildings[i], &b = p.buildings[j];
            if (boxesOverlap(a.x, a.y, a.w, a.h, b.x, b.y, b.w, b.h)) return false;
        }
    return true;
}

static int countRole(const ct::Plan &p, uint8_t r)
{
    int n = 0;
    for (const ct::Cell &c : p.cells) n += c.role == r ? 1 : 0;
    return n;
}

static bool hasMark(const ct::Plan &p, int kind)
{
    for (const ct::Mark &m : p.marks)
        if (m.kind == kind && p.in(m.at.x, m.at.y) && ct::walkable(p.at(m.at.x, m.at.y).role) && !m.en.empty() && !m.pt.empty()) return true;
    return false;
}

static void testEveryKind()
{
    struct Size {
        ct::Kind k;
        int w, h;
    };
    const Size sizes[] = {{ct::Kind::Capital, 80, 70},  {ct::Kind::Capital, 50, 50}, {ct::Kind::Capital, 150, 120},
                          {ct::Kind::Trade, 70, 60},    {ct::Kind::Trade, 44, 44},   {ct::Kind::Grid, 60, 50},
                          {ct::Kind::Grid, 20, 20},     {ct::Kind::Depot, 14, 11},   {ct::Kind::Depot, 7, 7},
                          {ct::Kind::Temple, 13, 15},   {ct::Kind::Temple, 7, 8},    {ct::Kind::Shop, 9, 8},
                          {ct::Kind::Shop, 6, 7},       {ct::Kind::District, 40, 36}, {ct::Kind::District, 12, 12}};
    const ct::Kit k = kit();
    for (const Size &s : sizes)
        for (uint32_t seed = 1; seed <= 6; ++seed) {
            const ct::Plan p = ct::build(s.w, s.h, opts(s.k, seed), k);
            const std::string what = std::string(ct::kindKey(s.k)) + " " + std::to_string(s.w) + "x" + std::to_string(s.h);
            CHECK(p.ok, (what + " builds: " + p.errEn).c_str());
            if (!p.ok) continue;
            CHECK(p.walkable > 0 && p.reached == p.walkable, (what + " every walkable tile reached").c_str());
            CHECK(ct::connected(p), (what + " the fast reach agrees").c_str());
            CHECK(countRole(p, Keep) == 0, (what + " no cell left out").c_str());
            CHECK(noOverlap(p), (what + " no overlap").c_str());
            bool piecesOk = true;
            for (const ct::Cell &c : p.cells)
                if (ct::wallish(c.role) && c.piece == ct::NoPiece) piecesOk = false;
            CHECK(piecesOk, (what + " every wall has a piece").c_str());
            CHECK(!ct::summary(p, false).empty() && !ct::summary(p, true).empty(), (what + " summaries").c_str());
        }
}

static void testDeterminism()
{
    const ct::Kit k = kit();
    for (int kind = 0; kind < ct::kKinds; ++kind) {
        const ct::Kind kk = static_cast<ct::Kind>(kind);
        const auto m = ct::minSize(kk);
        const int w = m.first + 10, h = m.second + 8;
        const ct::Plan a = ct::build(w, h, opts(kk, 42), k), b = ct::build(w, h, opts(kk, 42), k);
        CHECK(a.ok && b.ok && sameCells(a, b), (std::string(ct::kindKey(kk)) + " same seed, same plan").c_str());
    }
    // a town's houses move with the seed
    bool differs = false;
    const ct::Plan base = ct::build(60, 50, opts(ct::Kind::District, 1), k);
    for (uint32_t s = 2; s < 10 && !differs; ++s) differs = !sameCells(base, ct::build(60, 50, opts(ct::Kind::District, s), k));
    CHECK(differs, "another seed gives another district");
}

static void testSizes()
{
    const ct::Kit k = kit();
    for (int kind = 0; kind < ct::kKinds; ++kind) {
        const ct::Kind kk = static_cast<ct::Kind>(kind);
        const auto m = ct::minSize(kk);
        const ct::Plan small = ct::build(m.first - 1, m.second, opts(kk, 1), k);
        CHECK(!small.ok && !small.errEn.empty() && !small.errPt.empty() && small.errPt != small.errEn,
              (std::string(ct::kindKey(kk)) + " too narrow refused EN / PT").c_str());
        const ct::Plan low = ct::build(m.first, m.second - 1, opts(kk, 1), k);
        CHECK(!low.ok, (std::string(ct::kindKey(kk)) + " too short refused").c_str());
        const ct::Plan exact = ct::build(m.first, m.second, opts(kk, 1), k);
        CHECK(exact.ok, (std::string(ct::kindKey(kk)) + " the least size builds: " + exact.errEn).c_str());
    }
    const ct::Plan big = ct::build(ct::kMaxSide + 1, 60, opts(ct::Kind::Grid, 1), k);
    CHECK(!big.ok, "a box over the largest side refused");
    const ct::Plan most = ct::build(ct::kMaxSide, ct::kMaxSide, opts(ct::Kind::Capital, 3), k);
    CHECK(most.ok && most.reached == most.walkable, "the largest capital builds and reaches every tile");
}

static void testDepot()
{
    const ct::Kit k = kit();
    for (int want : {1, 4, 8, 12}) {
        ct::Options o = opts(ct::Kind::Depot, 5);
        o.lockers = want;
        const ct::Plan p = ct::build(16, 12, o, k);
        CHECK(p.ok && p.lockers == want && countRole(p, Locker) == want, ("depot of " + std::to_string(want) + " lockers").c_str());
        CHECK(countRole(p, Divider) > 0, "booths have dividers");
        CHECK(hasMark(p, ct::MarkNpc) || !p.marks.empty(), "the depot has a mark");
    }
    ct::Options hall = opts(ct::Kind::Depot, 5);
    hall.booths = false;
    hall.lockers = 12;
    const ct::Plan h = ct::build(16, 12, hall, k);
    CHECK(h.ok && countRole(h, Divider) == 0 && h.lockers == 12, "an open hall has no dividers");
    // more lockers than fit: the depot keeps what fits and says so
    ct::Options many = opts(ct::Kind::Depot, 5);
    many.lockers = 60;
    const ct::Plan m = ct::build(9, 8, many, k);
    CHECK(m.ok && m.lockers > 0 && m.lockers < 60 && !m.notes.empty(), "a small depot says how many lockers fit");
    CHECK(m.notes.empty() || m.notes[0].find(" / ") != std::string::npos, "the note is EN / PT");
    // every locker faces open floor and the depot is a protection zone
    bool facing = true;
    const ct::Plan d = ct::build(16, 12, opts(ct::Kind::Depot, 9), k);
    for (int y = 0; y < d.h; ++y)
        for (int x = 0; x < d.w; ++x)
            if (d.at(x, y).role == Locker) {
                const char f = d.at(x, y).dir;
                const int fx = x + (f == 'e' ? 1 : f == 'w' ? -1 : 0), fy = y + (f == 's' ? 1 : f == 'n' ? -1 : 0);
                if (!d.in(fx, fy) || !ct::walkable(d.at(fx, fy).role)) facing = false;
            }
    CHECK(facing, "every locker faces walkable floor");
    CHECK(d.pzTiles > 0, "the depot floor is a protection zone");
    ct::Options nopz = opts(ct::Kind::Depot, 9);
    nopz.pz = false;
    CHECK(ct::build(16, 12, nopz, k).pzTiles == 0, "pz off sets no flag");
}

static void testDoorSides()
{
    const ct::Kit k = kit();
    for (char side : {'n', 'e', 's', 'w'})
        for (ct::Kind kind : {ct::Kind::Depot, ct::Kind::Temple, ct::Kind::Shop}) {
            ct::Options o = opts(kind, 3);
            o.door = side;
            const ct::Plan p = ct::build(13, 13, o, k);
            const std::string what = std::string(ct::kindKey(kind)) + " door " + side;
            CHECK(p.ok && p.buildings.size() == 1, (what + " builds").c_str());
            if (!p.ok || p.buildings.empty()) continue;
            const ct::Pt d = p.buildings[0].door;
            const bool onSide = (side == 'n' && d.y == 0) || (side == 's' && d.y == p.h - 1) || (side == 'w' && d.x == 0)
                                || (side == 'e' && d.x == p.w - 1);
            CHECK(onSide && p.at(d.x, d.y).role == Door, (what + " on its side").c_str());
        }
    ct::Options bad = opts(ct::Kind::Shop, 3);
    bad.door = 'x';
    const ct::Plan p = ct::build(9, 9, bad, k);
    CHECK(p.ok && p.buildings[0].door.y == p.h - 1, "an unknown side falls back to south");
}

static void testTempleAndShop()
{
    const ct::Kit k = kit();
    const ct::Plan t = ct::build(13, 15, opts(ct::Kind::Temple, 2), k);
    CHECK(t.ok && countRole(t, Altar) >= 1, "the temple has an altar");
    CHECK(hasMark(t, ct::MarkTemple), "the temple position is marked on walkable floor");
    CHECK(countRole(t, Bench) > 0 && countRole(t, Pillar) > 0, "benches and pillars in a wide temple");
    CHECK(t.pzTiles > 0, "the temple is a protection zone");
    const ct::Plan s = ct::build(9, 8, opts(ct::Kind::Shop, 2), k);
    CHECK(s.ok && countRole(s, Counter) > 0 && countRole(s, Shelf) > 0, "the shop has a counter and shelves");
    CHECK(hasMark(s, ct::MarkNpc), "the shop has an NPC spot");
}

static void testTowns()
{
    const ct::Kit k = kit();
    const ct::Plan c = ct::build(90, 80, opts(ct::Kind::Capital, 4), k);
    CHECK(c.ok && countRole(c, CityWall) > 0 && countRole(c, Gate) >= 4, "a capital has a city wall and gates");
    int temples = 0, depots = 0, shops = 0;
    for (const ct::Building &b : c.buildings) {
        temples += b.kind == ct::Kind::Temple;
        depots += b.kind == ct::Kind::Depot;
        shops += b.kind == ct::Kind::Shop;
    }
    CHECK(temples == 1 && depots == 1 && shops == 2, "a capital has a temple, a depot and two shops");
    CHECK(!c.houses.empty(), "a capital has houses");
    CHECK(countRole(c, Statue) == 1 && countRole(c, Plaza) > 0, "a plaza with a statue");
    const ct::Plan t = ct::build(70, 60, opts(ct::Kind::Trade, 4), k);
    CHECK(t.ok && countRole(t, CityWall) == 0 && t.stalls > 0, "a trade town is open and has stalls");
    const ct::Plan g = ct::build(60, 50, opts(ct::Kind::Grid, 4), k);
    CHECK(g.ok && countRole(g, Street) > 0, "a street grid has streets");
    for (int width : {1, 4}) {
        ct::Options o = opts(ct::Kind::Grid, 4);
        o.street = width;
        o.block = 10;
        CHECK(ct::build(60, 50, o, k).ok, "street width 1 and 4");
    }
    // houses: count asked, storeys, furnishing
    ct::Options d = opts(ct::Kind::District, 8);
    d.houses = 4;
    const ct::Plan p4 = ct::build(50, 40, d, k);
    CHECK(p4.ok && p4.houses.size() == 4, "a district of 4 houses");
    int beds = 0;
    for (const auto &h : p4.houses) beds += h.beds;
    CHECK(beds > 0, "furnished houses have beds");
    d.furnished = false;
    const ct::Plan e = ct::build(50, 40, d, k);
    beds = 0;
    for (const auto &h : e.houses) beds += h.beds;
    CHECK(e.ok && beds == 0, "empty houses have no beds");
    d.furnished = true;
    d.floors = 2;
    const ct::Plan two = ct::build(50, 40, d, k);
    bool upper = !two.houses.empty();
    for (const auto &h : two.houses) upper = upper && h.storeys.size() >= 2;
    CHECK(two.ok && upper, "two storeys");
    ct::Options none = opts(ct::Kind::District, 8);
    none.houses = 0;
    CHECK(!ct::build(30, 30, none, k).ok, "a district of no house is refused");
}

static void testItems()
{
    const ct::Kit k = kit();
    const ct::Plan p = ct::build(90, 80, opts(ct::Kind::Capital, 4), k);
    bool ok = true;
    std::set<int> seen;
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            const ct::Stack s = ct::itemsOf(p, x, y, k);
            if (s.ground == 0) ok = false;
            for (int id : s.items) seen.insert(id);
            const uint8_t r = p.at(x, y).role;
            if ((r == Street || r == Plaza || r == Grass || r == Floor || r == Gate) && !s.items.empty()) ok = false;
        }
    CHECK(ok, "every cell has a ground; open cells carry no item");
    CHECK(seen.count(k.wallH) && seen.count(k.statue) && seen.count(k.altar) && seen.count(k.counterH), "the kit ids come out");
    bool lockerIds = false;
    for (int id : k.locker) lockerIds = lockerIds || seen.count(id) > 0;
    CHECK(lockerIds, "depot locker ids");
}

int main()
{
    testEveryKind();
    testDeterminism();
    testSizes();
    testDepot();
    testDoorSides();
    testTempleAndShop();
    testTowns();
    testItems();
    CHECK(std::string(ct::menuLabel().en) == "Town builder..." && std::string(ct::menuLabel().pt) == "Construtor de cidade...", "menu label");
    std::printf("town core: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
