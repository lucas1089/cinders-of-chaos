// Test of the map compare of the map editor: cindersmapdiff.h (with cindersjson.h and cinderstilecore.h of 0040).
// Synthetic tile streams only: identical maps, added and removed tiles, ground, item, house and flag changes, a
// reorder, moved items (near, too far, another floor, two candidates), regions joined by the gap, streams out of
// order or with a tile twice, a callable stream, a 1-wide strip and two 512 x 512 floors under a time budget. Run
// from the repository root.

#include "cindersmapdiff.h"

#include <chrono>
#include <cstdio>
#include <string>

// the speed budget (1 s) holds for an optimized build; an unoptimized or sanitized build gets a loose bound
#if defined(__SANITIZE_ADDRESS__) || !defined(__OPTIMIZE__)
static const double kBudget = 15.0;
#else
static const double kBudget = 1.0;
#endif

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace D = cinders_mapdiff;

static D::TileRec T(int x, int y, int z, int ground, std::vector<int> items = {}, int house = 0, uint32_t flags = 0)
{
    D::TileRec t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.ground = ground;
    t.items = std::move(items);
    t.house = house;
    t.flags = flags;
    return t;
}

// a w x h floor of ground 100, sorted
static std::vector<D::TileRec> plain(int w, int h, int z = 7)
{
    std::vector<D::TileRec> v;
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) v.push_back(T(x, y, z, 100));
    return v;
}

static D::TileRec &tile(std::vector<D::TileRec> &v, int w, int x, int y) { return v[size_t(y * w + x)]; }

static const D::Change *changeAt(const D::Result &r, int x, int y, int z = 7)
{
    for (const D::Change &c : r.changes)
        if (c.x == x && c.y == y && c.z == z) return &c;
    return nullptr;
}

static void testEmptyAndSame()
{
    const D::Result e = D::compareVectors({}, {});
    CHECK(e.changed() == 0 && e.regions.empty() && e.orderOk && e.notes.empty(), "empty streams");
    CHECK(e.summary() == "0 tiles changed: 0 added, 0 removed, 0 ground changed, 0 items changed, 0 house or flags, 0 items moved (0 moves); 0 regions",
          "empty summary: " + e.summary());
    CHECK(e.summary(true) == "0 pisos mudaram: 0 adicionados, 0 removidos, 0 chão mudado, 0 itens mudados, 0 casa ou flags, 0 itens movidos (0 movimentos); 0 regiões",
          "empty summary pt: " + e.summary(true));
    const auto a = plain(10, 10);
    const D::Result s = D::compareVectors(a, a);
    CHECK(s.changed() == 0 && s.unchanged == 100 && s.oldTiles == 100 && s.newTiles == 100, "the same map");
}

static void testKinds()
{
    auto a = plain(10, 10), b = plain(10, 10);
    tile(b, 10, 1, 1).ground = 101;
    tile(a, 10, 2, 2).items = {1, 2};
    tile(b, 10, 2, 2).items = {1, 3};
    tile(a, 10, 3, 3).items = {5, 6};
    tile(b, 10, 3, 3).items = {6, 5}; // a reorder
    tile(b, 10, 4, 4).house = 12;
    tile(b, 10, 5, 5).flags = 1;
    b.push_back(T(0, 0, 8, 200)); // a tile on the floor below, only new
    a.insert(a.begin(), T(9, 9, 6, 300)); // a tile above, only old
    const D::Result r = D::compareVectors(a, b);
    CHECK(r.orderOk, "sorted");
    CHECK(r.changed() == 7, "seven tiles: " + std::to_string(r.changed()));
    const D::Change *g = changeAt(r, 1, 1);
    CHECK(g && g->bits == D::Ground, "ground");
    const D::Change *it = changeAt(r, 2, 2);
    CHECK(it && it->bits == D::Items && it->lost == std::vector<int>{2} && it->gained == std::vector<int>{3}, "items");
    const D::Change *ro = changeAt(r, 3, 3);
    CHECK(ro && ro->bits == D::Items && ro->lost.empty() && ro->gained.empty(), "a reorder is an item change");
    CHECK(changeAt(r, 4, 4) && changeAt(r, 4, 4)->bits == D::HouseFlags, "house");
    CHECK(changeAt(r, 5, 5) && changeAt(r, 5, 5)->bits == D::HouseFlags, "flags");
    CHECK(changeAt(r, 0, 0, 8) && changeAt(r, 0, 0, 8)->bits == D::Added, "added");
    CHECK(changeAt(r, 9, 9, 6) && changeAt(r, 9, 9, 6)->bits == D::Removed, "removed");
    CHECK(r.kinds[0] == 1 && r.kinds[1] == 1 && r.kinds[2] == 1 && r.kinds[3] == 2 && r.kinds[4] == 2 && r.kinds[5] == 0, "per kind");
    CHECK(r.floors.size() == 3 && r.floors[0].z == 6 && r.floors[1].z == 7 && r.floors[1].tiles == 5, "per floor");
    CHECK(r.changes.front().z == 6 && r.changes.back().z == 8, "(z, y, x) order");
    // ground and items together on one tile
    auto c = plain(3, 3), d = plain(3, 3);
    tile(d, 3, 1, 1).ground = 7;
    tile(d, 3, 1, 1).items = {9};
    const D::Result r2 = D::compareVectors(c, d);
    CHECK(r2.changed() == 1 && r2.changes[0].bits == (D::Ground | D::Items), "two kinds on one tile");
}

static void testMoves()
{
    auto a = plain(20, 20), b = plain(20, 20);
    tile(a, 20, 5, 5).items = {40, 41};
    tile(b, 20, 7, 6).items = {41, 40}; // the same set, 2 tiles away
    tile(a, 20, 15, 15).items = {50};
    tile(b, 20, 15, 19).items = {50}; // 4 tiles away: no move
    const D::Result r = D::compareVectors(a, b);
    CHECK(r.moves == 1, "one move: " + std::to_string(r.moves));
    const D::Change *from = changeAt(r, 5, 5), *to = changeAt(r, 7, 6);
    CHECK(from && from->bits == D::Moved && from->partnerX == 7 && from->partnerY == 6, "the tile the items left");
    CHECK(to && to->bits == D::Moved && to->partnerX == 5 && to->partnerY == 5, "the tile the items reached");
    CHECK(changeAt(r, 15, 15) && changeAt(r, 15, 15)->bits == D::Items, "too far: an item change");
    CHECK(r.kinds[5] == 2 && r.kinds[3] == 2, "moved tiles and changed tiles counted");

    D::Options o;
    o.moveRange = 4;
    CHECK(D::compareVectors(a, b, o).moves == 2, "a wider move range");

    // two gainers: the nearer wins, the other stays an item change
    auto c = plain(20, 20), d = plain(20, 20);
    tile(c, 20, 10, 10).items = {60};
    tile(d, 20, 13, 10).items = {60};
    tile(d, 20, 11, 11).items = {60};
    const D::Result r2 = D::compareVectors(c, d);
    CHECK(r2.moves == 1 && changeAt(r2, 11, 11)->has(D::Moved) && changeAt(r2, 13, 10)->bits == D::Items, "the nearest gainer");

    // a tile that lost one set and gained another is no move
    auto e = plain(10, 10), f = plain(10, 10);
    tile(e, 10, 2, 2).items = {70};
    tile(f, 10, 2, 2).items = {71};
    tile(f, 10, 3, 3).items = {70};
    CHECK(D::compareVectors(e, f).moves == 0, "a swap in place is no move");

    // another floor is no move; a removed tile whose items reappear near is a move and still removed
    auto g = plain(5, 5), h = plain(5, 5);
    g.push_back(T(0, 0, 8, 100, {80}));
    h.push_back(T(1, 0, 8, 100, {80}));
    tile(g, 5, 2, 2).items = {81};
    h.push_back(T(2, 2, 9, 100, {81}));
    const D::Result r3 = D::compareVectors(g, h);
    CHECK(r3.moves == 1, "one move on floor 8 only");
    const D::Change *rm = changeAt(r3, 0, 0, 8);
    CHECK(rm && rm->has(D::Removed) && rm->has(D::Moved) && rm->partnerX == 1, "a removed tile keeps its mark");
}

static void testRegions()
{
    auto a = plain(40, 10), b = plain(40, 10);
    // cluster 1: (2, 2) and (5, 2): gap of 2 tiles -> one region
    tile(b, 40, 2, 2).ground = 1;
    tile(b, 40, 5, 2).ground = 1;
    // cluster 2: (20, 5) alone, then (24, 5): gap of 3 -> separate
    tile(b, 40, 20, 5).ground = 1;
    tile(b, 40, 24, 5).ground = 1;
    const D::Result r = D::compareVectors(a, b);
    CHECK(r.regions.size() == 3, "three regions: " + std::to_string(r.regions.size()));
    CHECK(r.regions[0].x0 == 2 && r.regions[0].x1 == 5 && r.regions[0].tiles == 2, "the joined pair");
    D::Options o;
    o.regionGap = 3;
    CHECK(D::compareVectors(a, b, o).regions.size() == 2, "a wider gap joins the second pair");
    o.regionGap = 0;
    CHECK(D::compareVectors(a, b, o).regions.size() == 4, "gap 0: only touching tiles join");
    const std::string t = r.text();
    CHECK(t.find("floor 7: 4, 4 ground changed\n") != std::string::npos, "floor line: " + t);
    CHECK(t.find("region 2,2 - 5,2 floor 7: 2 tiles\n") != std::string::npos, "region line");
    CHECK(r.text(true).find("região 2,2 - 5,2 andar 7: 2 pisos\n") != std::string::npos, "region line pt");
    // negative coordinates are bucketed right
    std::vector<D::TileRec> n1 = {T(-3, -3, 7, 1), T(-1, -3, 7, 1)}, n2 = {T(-3, -3, 7, 2), T(-1, -3, 7, 2)};
    const D::Result rn = D::compareVectors(n1, n2);
    CHECK(rn.regions.size() == 1 && rn.regions[0].tiles == 2, "negative coordinates");
}

static void testOrder()
{
    std::vector<D::TileRec> a = {T(0, 0, 7, 1), T(2, 0, 7, 1), T(1, 0, 7, 1)};
    std::vector<D::TileRec> b = {T(0, 0, 7, 2), T(1, 0, 7, 1), T(2, 0, 7, 1)};
    const D::Result r = D::compareVectors(a, b);
    CHECK(!r.orderOk && r.notes.size() == 1, "out of order is named");
    CHECK(r.notes.size() == 1 && r.notes[0].find("old stream is not sorted") != std::string::npos, "note: " + (r.notes.empty() ? "" : r.notes[0]));
    CHECK(r.summary().find("(partial: out of order)") != std::string::npos, "summary says partial");
    CHECK(changeAt(r, 0, 0) != nullptr, "what came before is kept");
    std::vector<D::TileRec> twice = {T(0, 0, 7, 1), T(0, 0, 7, 1)};
    const D::Result r2 = D::compareVectors(twice, twice);
    CHECK(!r2.orderOk, "a tile twice is out of order");
    // z sorts before y
    std::vector<D::TileRec> zy = {T(5, 5, 6, 1), T(0, 0, 7, 1)};
    CHECK(D::compareVectors(zy, zy).orderOk, "z first");
}

static void testCallable()
{
    // a generator stream that never holds the map: 300 x 300, one tile in 1000 different
    int ia = 0, ib = 0;
    auto na = [&](D::TileRec &t) {
        if (ia >= 90000) return false;
        t = T(ia % 300, ia / 300, 7, 100);
        ++ia;
        return true;
    };
    auto nb = [&](D::TileRec &t) {
        if (ib >= 90000) return false;
        t = T(ib % 300, ib / 300, 7, ib % 1000 == 0 ? 101 : 100);
        ++ib;
        return true;
    };
    const D::Result r = D::compare(na, nb);
    CHECK(r.changed() == 90 && r.unchanged == 90000 - 90, "a generated stream");
}

static void testOneWide()
{
    auto a = plain(1, 30), b = plain(1, 30);
    for (int y = 0; y < 30; y += 2) tile(b, 1, 0, y).ground = 5;
    const D::Result r = D::compareVectors(a, b);
    CHECK(r.changed() == 15 && r.regions.size() == 1 && r.regions[0].y1 == 28, "a 1-wide strip is one region");
}

static void testBig()
{
    const int N = 512;
    auto a = plain(N, N), b = plain(N, N);
    uint32_t h = 11;
    for (size_t i = 0; i < b.size(); ++i) {
        h = h * 1103515245u + 12345u;
        const uint32_t v = (h >> 16) % 100;
        if (v < 3) b[i].ground = 101;
        else if (v < 5) b[i].items = {int(v)};
        else if (v == 5) a[i].items = {7};
        else if (v == 6) b[i].items = {7};
    }
    auto c = plain(N, N, 8), d = plain(N, N, 8);
    a.insert(a.end(), c.begin(), c.end());
    b.insert(b.end(), d.begin(), d.end());
    const auto t0 = std::chrono::steady_clock::now();
    const D::Result r = D::compareVectors(a, b);
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("two 512 x 512 floors: %.3f s, %s\n", s, r.summary().c_str());
    CHECK(s < kBudget, "under the time budget: " + std::to_string(s) + " s");
    CHECK(r.orderOk && r.changed() > 10000 && r.moves > 0 && r.floors.size() == 1, "a big diff");
    const D::Result r2 = D::compareVectors(a, b);
    CHECK(r2.text() == r.text(), "deterministic");
}

int main()
{
    testEmptyAndSame();
    testKinds();
    testMoves();
    testRegions();
    testOrder();
    testCallable();
    testOneWide();
    testBig();
    CHECK(std::string(D::panelTitle().pt) == "Comparar mapas...", "panel title");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("mapdiff core: all checks passed\n");
    return 0;
}
