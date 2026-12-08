// Tests of the dungeon styles core (O937, mapeditor patch 0221, editor/core/cindersdungeon.h).
// CI cuts the header and its dependencies out of the patches into a folder and builds:
//   g++ -std=c++17 -Wall -Wextra -Werror -I DIR mapeditor/tools/dungeon_core_test.cpp
#include "cindersdungeon.h"

#include <cstdio>
#include <set>
#include <string>

namespace cd = cinders_dungeon;
using namespace cinders_dungeon;

static int g_fail = 0, g_pass = 0;
#define CHECK(cond, what)                                                         \
    do {                                                                          \
        if (cond) ++g_pass;                                                       \
        else {                                                                    \
            ++g_fail;                                                             \
            std::printf("FAIL %s:%d %s (%s)\n", __FILE__, __LINE__, what, #cond); \
        }                                                                         \
    } while (0)

static cd::Options opts(cd::Style s, uint32_t seed)
{
    cd::Options o;
    o.style = s;
    o.seed = seed;
    return o;
}

static int count(const cd::Plan &p, uint8_t k)
{
    int n = 0;
    for (uint8_t v : p.kind) n += v == k ? 1 : 0;
    return n;
}

// every walkable tile reached from the entrance landing over walkable tiles
static bool reachAll(const cd::Plan &p)
{
    if (p.exits.empty()) return false;
    const cd::Pt s = p.exits.front().landing;
    if (!p.in(s.x, s.y) || !cd::walkable(p.at(s.x, s.y))) return false;
    std::vector<uint8_t> seen(p.kind.size(), 0);
    std::vector<int> q{static_cast<int>(p.idx(s.x, s.y))};
    seen[q[0]] = 1;
    for (size_t h = 0; h < q.size(); ++h) {
        const int x = q[h] % p.w, y = q[h] / p.w;
        const int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
        for (int d = 0; d < 4; ++d) {
            const int nx = x + dx[d], ny = y + dy[d];
            if (!p.in(nx, ny) || !cd::walkable(p.at(nx, ny)) || seen[p.idx(nx, ny)]) continue;
            seen[p.idx(nx, ny)] = 1;
            q.push_back(static_cast<int>(p.idx(nx, ny)));
        }
    }
    for (size_t i = 0; i < p.kind.size(); ++i)
        if (cd::walkable(p.kind[i]) && !seen[i]) return false;
    return true;
}

// stairs: wall or rock north, a walkable landing south, nothing on the box edge
static bool stairsRule(const cd::Plan &p)
{
    for (const cd::Exit &e : p.exits) {
        if (p.at(e.stairs.x, e.stairs.y) != Stairs) return false;
        const uint8_t north = p.at(e.stairs.x, e.stairs.y - 1);
        if (north != Wall && north != Rock) return false;
        if (!(e.landing.x == e.stairs.x && e.landing.y == e.stairs.y + 1) || !cd::walkable(p.at(e.landing.x, e.landing.y))) return false;
        if (p.at(e.landing.x, e.landing.y) == Door) return false;
        if (!(e.above.x == e.stairs.x && e.above.y == e.stairs.y && e.arrival.x == e.stairs.x && e.arrival.y == e.stairs.y - 1)) return false;
    }
    return true;
}

// a door stands between two walls (or wall-like tiles) on one axis and opens on the other
static bool doorsRule(const cd::Plan &p)
{
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            if (p.at(x, y) != Door) continue;
            auto solid = [&](int ax, int ay) { const uint8_t k = p.at(ax, ay); return k == Wall || k == Rock || k == Keep; };
            const bool hRun = solid(x - 1, y) && solid(x + 1, y) && cd::open(p.at(x, y - 1)) && cd::open(p.at(x, y + 1));
            const bool vRun = solid(x, y - 1) && solid(x, y + 1) && cd::open(p.at(x - 1, y)) && cd::open(p.at(x + 1, y));
            if (!hRun && !vRun) return false;
            if (p.doorRun[p.idx(x, y)] != (hRun ? 'h' : 'v')) return false;
        }
    return true;
}

// no walkable tile on the box edge, every wall has a piece
static bool edgesAndPieces(const cd::Plan &p)
{
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            const uint8_t k = p.at(x, y);
            if ((x == 0 || y == 0 || x == p.w - 1 || y == p.h - 1) && cd::open(k)) return false;
            if (k == Wall && p.piece[p.idx(x, y)] == NoPiece) return false;
        }
    return true;
}

static void testEveryStyle()
{
    const int sizes[][2] = {{16, 16}, {24, 40}, {48, 40}, {100, 80}};
    for (int s = 0; s < cd::kStyles; ++s)
        for (const auto &sz : sizes)
            for (uint32_t seed = 1; seed <= 12; ++seed) {
                const cd::Style st = static_cast<cd::Style>(s);
                const cd::Plan p = cd::build(sz[0], sz[1], opts(st, seed));
                const std::string what = std::string(cd::styleKey(st)) + " " + std::to_string(sz[0]) + "x" + std::to_string(sz[1]) + " seed "
                                         + std::to_string(seed);
                CHECK(p.ok, (what + " builds: " + p.errEn).c_str());
                if (!p.ok) continue;
                CHECK(p.walkable > 0 && p.reached == p.walkable, (what + " the reach core reaches every tile").c_str());
                CHECK(reachAll(p), (what + " a plain flood agrees").c_str());
                CHECK(!p.exits.empty() && p.exits.front().entrance, (what + " an entrance").c_str());
                CHECK(stairsRule(p), (what + " stairs by the planner's rule").c_str());
                CHECK(doorsRule(p), (what + " doors in walls").c_str());
                CHECK(edgesAndPieces(p), (what + " edges closed, pieces set").c_str());
                CHECK(count(p, Keep) == 0, (what + " no keep cell without a mask").c_str());
                CHECK(count(p, Stairs) == static_cast<int>(p.exits.size()), (what + " one stairs tile per exit").c_str());
            }
}

static void testStyleTraits()
{
    for (uint32_t seed = 1; seed <= 10; ++seed) {
        const cd::Plan m = cd::build(61, 41, opts(cd::Style::Maze, seed));
        CHECK(m.ok && m.hasChest && count(m, Chest) == 1, "the maze always has its treasure chest");
        const cd::Plan r = cd::build(60, 40, opts(cd::Style::Ruins, seed));
        CHECK(r.ok && count(r, Cave) > count(r, Floor), "ruins are mostly cave");
        const cd::Plan b = cd::build(60, 40, opts(cd::Style::Bsp, seed));
        CHECK(b.ok && b.rooms.size() >= 4 && count(b, Cave) == 0, "BSP: built rooms only");
        const cd::Plan h = cd::build(80, 60, opts(cd::Style::Hybrid, seed));
        CHECK(h.ok && count(h, Cave) > 0 && count(h, Floor) > 0, "hybrid: rooms and caves");
        const cd::Plan v = cd::build(60, 40, opts(cd::Style::Voronoi, seed));
        CHECK(v.ok && v.rooms.size() >= 2, "Voronoi: chambers");
        const cd::Plan c = cd::build(60, 40, opts(cd::Style::Catacombs, seed));
        CHECK(c.ok && c.rooms.size() >= 1, "catacombs: burial rooms");
    }
    // the options move the result
    cd::Options noT = opts(cd::Style::Bsp, 3);
    noT.treasure = false;
    noT.exit = false;
    noT.doors = false;
    const cd::Plan p = cd::build(60, 40, noT);
    CHECK(p.ok && !p.hasChest && p.exits.size() == 1 && count(p, Door) == 0, "no treasure, no exit, no doors");
    cd::Options cat = opts(cd::Style::Catacombs, 3);
    cat.open = 0.15;
    const int few = cd::build(60, 40, cat).walkable;
    cat.open = 0.6;
    const int many = cd::build(60, 40, cat).walkable;
    CHECK(many > few, "a larger open share opens more of the catacombs");
}

static void testDeterminism()
{
    for (int s = 0; s < cd::kStyles; ++s) {
        const cd::Style st = static_cast<cd::Style>(s);
        const cd::Plan a = cd::build(70, 50, opts(st, 77)), b = cd::build(70, 50, opts(st, 77));
        CHECK(a.ok && a.kind == b.kind && a.piece == b.piece && a.doorRun == b.doorRun, (std::string(cd::styleKey(st)) + " same seed, same plan").c_str());
        const cd::Plan c = cd::build(70, 50, opts(st, 78));
        CHECK(c.ok && c.kind != a.kind, (std::string(cd::styleKey(st)) + " another seed, another plan").c_str());
    }
}

static void testKeepMask()
{
    const int w = 70, h = 50;
    std::vector<uint8_t> keep(static_cast<size_t>(w) * h, 0);
    for (int y = 10; y < 22; ++y)
        for (int x = 20; x < 40; ++x) keep[static_cast<size_t>(y) * w + x] = 1; // a locked block in the middle
    for (int x = 0; x < w; ++x) keep[static_cast<size_t>(35) * w + x] = (x % 9 == 0) ? 1 : 0; // a dotted line of house tiles
    for (int s = 0; s < cd::kStyles; ++s)
        for (uint32_t seed = 1; seed <= 6; ++seed) {
            const cd::Style st = static_cast<cd::Style>(s);
            const cd::Plan p = cd::build(w, h, opts(st, seed), keep);
            const std::string what = std::string(cd::styleKey(st)) + " with a keep mask seed " + std::to_string(seed);
            CHECK(p.ok, (what + " builds: " + p.errEn).c_str());
            if (!p.ok) continue;
            bool same = true;
            for (size_t i = 0; i < keep.size(); ++i)
                if ((keep[i] != 0) != (p.kind[i] == Keep)) same = false;
            CHECK(same, (what + " leaves exactly the masked cells").c_str());
            CHECK(reachAll(p) && p.reached == p.walkable, (what + " reaches every tile").c_str());
            CHECK(stairsRule(p) && doorsRule(p), (what + " stairs and doors").c_str());
        }
    // a mask that leaves no room is refused, never a broken plan
    std::vector<uint8_t> all(static_cast<size_t>(30) * 30, 1);
    const cd::Plan none = cd::build(30, 30, opts(cd::Style::Bsp, 1), all);
    CHECK(!none.ok && !none.errEn.empty() && !none.errPt.empty(), "a fully masked box is refused EN / PT");
}

static void testSizes()
{
    for (int s = 0; s < cd::kStyles; ++s) {
        const cd::Style st = static_cast<cd::Style>(s);
        CHECK(!cd::build(cd::kMinSide - 1, 40, opts(st, 1)).ok, "too narrow refused");
        CHECK(!cd::build(40, cd::kMinSide - 1, opts(st, 1)).ok, "too short refused");
        CHECK(!cd::build(cd::kMaxSide + 1, 40, opts(st, 1)).ok, "too wide refused");
        const cd::Plan big = cd::build(cd::kMaxSide, cd::kMaxSide, opts(st, 9));
        CHECK(big.ok && big.reached == big.walkable && reachAll(big), (std::string(cd::styleKey(st)) + " the largest box").c_str());
    }
    const cd::Plan f = cd::build(10, 10, opts(cd::Style::Maze, 1));
    CHECK(f.errEn.find("16") != std::string::npos && f.errPt.find("16") != std::string::npos && f.errEn != f.errPt, "the refusal names the least size");
}

static void testItems()
{
    const cd::Kit k;
    for (int s = 0; s < cd::kStyles; ++s) {
        const cd::Plan p = cd::build(60, 40, opts(static_cast<cd::Style>(s), 4));
        bool ok = true;
        std::set<int> seen;
        for (int y = 0; y < p.h; ++y)
            for (int x = 0; x < p.w; ++x) {
                const cd::Stack st = cd::itemsOf(p, x, y, k);
                if (st.ground == 0) ok = false;
                for (int id : st.items) seen.insert(id);
                const uint8_t kk = p.at(x, y);
                if ((kk == Floor || kk == Cave || kk == Rock) && !st.items.empty()) ok = false;
            }
        CHECK(ok, "every cell has a ground; open cells carry no item");
        CHECK(seen.count(k.stairsNorth) == 1, "the stairs id");
        if (p.hasChest) CHECK(seen.count(k.chest) == 1, "the chest id");
    }
    // a Keep cell gives nothing: the map keeps its tile
    std::vector<uint8_t> keep(static_cast<size_t>(40) * 40, 0);
    keep[0] = 1;
    const cd::Plan p = cd::build(40, 40, opts(cd::Style::Bsp, 2), keep);
    const cd::Stack s = cd::itemsOf(p, 0, 0, k);
    CHECK(s.ground == 0 && s.items.empty(), "a keep cell writes nothing");
    CHECK(!cd::summary(p, false).empty() && cd::summary(p, true) != cd::summary(p, false), "summaries EN / PT");
}

int main()
{
    testEveryStyle();
    testStyleTraits();
    testDeterminism();
    testKeepMask();
    testSizes();
    testItems();
    CHECK(std::string(cd::menuLabel().en) == "Dungeon styles..." && std::string(cd::menuLabel().pt) == "Estilos de masmorra...", "menu label");
    std::printf("dungeon core: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
