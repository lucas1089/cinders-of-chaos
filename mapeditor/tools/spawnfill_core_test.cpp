// Test of the spawn fill core of the map editor: cindersspawnfill.h (with cindersjson.h and cinderstilecore.h of
// 0040). Synthetic regions only: an open field with a lake and a road blocked for spawns, walls that are not
// walkable, the level window and its fallback, spacing, the heatmap, determinism and an empty mask. Run from the
// repository root.

#include "cindersspawnfill.h"

#include <cmath>
#include <cstdio>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace S = cinders_spawnfill;

static std::vector<S::Monster> monsters()
{
    return {{"Ash Rat", 50, 2},     {"Cinder Hound", 100, 3}, {"Grave Wisp", 200, 1}, {"Bone Warden", 250, 3},
            {"Ember Drake", 300, 2}, {"Hex Crawler", 350, 1}, {"Ruin Titan", 600, 1}, {"", 10, 1},
            {"Weightless", 300, 0}};
}

// 80 x 70: walls round the edge (not walkable), a pillar block, a lake and a road (walkable, blocked for spawns)
static S::Input region()
{
    S::Input in;
    in.w = 80;
    in.h = 70;
    in.walkable.assign(size_t(in.w * in.h), 1);
    in.blocked.assign(size_t(in.w * in.h), 0);
    for (int y = 0; y < in.h; ++y)
        for (int x = 0; x < in.w; ++x) {
            const size_t i = size_t(y * in.w + x);
            if (x == 0 || y == 0 || x == in.w - 1 || y == in.h - 1) in.walkable[i] = 0;
            if (x >= 30 && x < 36 && y >= 10 && y < 20) in.walkable[i] = 0;
            const double dx = (x - 55) / 10.0, dy = (y - 45) / 8.0;
            if (dx * dx + dy * dy < 1.0) in.blocked[i] = 1; // the lake
            if (y == 30 || y == 31) in.blocked[i] = 1;      // the road
        }
    in.monsters = monsters();
    return in;
}

static std::string dump(const S::Result &r)
{
    std::string s;
    for (const S::Spawn &sp : r.spawns) {
        s += std::to_string(sp.x) + "," + std::to_string(sp.y) + ":";
        for (const S::Creature &c : sp.creatures) s += c.name + "@" + std::to_string(c.dx) + "/" + std::to_string(c.dy) + ";";
        s += "|";
    }
    return s;
}

static void testFill()
{
    const S::Input in = region();
    S::Options o;
    o.targetLevel = 300;
    o.density = 4.0;
    o.spacing = 6;
    o.seed = 77;
    const S::Result r = S::fill(in, o);
    CHECK(r.walkable == 78 * 68 - 60, "walkable tiles: " + std::to_string(r.walkable));
    CHECK(r.target == int(std::lround(r.walkable * 0.04)), "target from the density");
    CHECK(std::abs(r.creatures - r.target) <= r.target / 10, "creatures within 10 % of the target: " + std::to_string(r.creatures)
                                                                  + " / " + std::to_string(r.target));
    CHECK(std::abs(r.density() - 4.0) <= 0.4, "density within 10 %");
    CHECK(!r.spawns.empty(), "spawns placed");

    // the level window 210-390: Bone Warden 250, Ember Drake 300, Hex Crawler 350 (Weightless and the nameless left out)
    CHECK(r.pool.size() == 3 && r.pool[0].name == "Bone Warden" && r.pool[2].name == "Hex Crawler", "the level window");
    int left = 0;
    for (const std::string &n : r.notes)
        if (n.find("left out") != std::string::npos) ++left;
    CHECK(left == 2, "two bad monster rows named");

    std::set<std::pair<int, int>> tiles;
    bool ok = true, inside = true, named = true, counts = true;
    for (const S::Spawn &sp : r.spawns) {
        CHECK(sp.respawn == 60 && sp.radius == 3, "default respawn and radius");
        if (int(sp.creatures.size()) > o.perSpawnMax) counts = false;
        for (const S::Creature &c : sp.creatures) {
            const int x = sp.x + c.dx, y = sp.y + c.dy;
            if (std::max(std::abs(c.dx), std::abs(c.dy)) > sp.radius) inside = false;
            if (x < 0 || y < 0 || x >= in.w || y >= in.h) { ok = false; continue; }
            const size_t i = size_t(y * in.w + x);
            if (!in.walkable[i] || in.blocked[i]) ok = false;
            if (!tiles.insert({x, y}).second) ok = false;
            if (c.name != "Bone Warden" && c.name != "Ember Drake" && c.name != "Hex Crawler") named = false;
        }
        const size_t ci = size_t(sp.y * in.w + sp.x);
        if (!in.walkable[ci] || in.blocked[ci]) ok = false;
    }
    CHECK(ok, "no creature or centre on a blocked or unwalkable tile, one creature a tile");
    CHECK(inside, "creatures inside the radius");
    CHECK(named, "creatures of the level window only");
    CHECK(counts, "at most the max per spawn");
    for (size_t a = 0; a < r.spawns.size(); ++a)
        for (size_t b = a + 1; b < r.spawns.size(); ++b)
            CHECK(std::max(std::abs(r.spawns[a].x - r.spawns[b].x), std::abs(r.spawns[a].y - r.spawns[b].y)) >= o.spacing,
                  "spacing kept");

    // the same seed, the same spawns; another seed, others
    CHECK(dump(S::fill(in, o)) == dump(r), "deterministic");
    S::Options o2 = o;
    o2.seed = 78;
    CHECK(dump(S::fill(in, o2)) != dump(r), "the seed changes the spawns");

    // a denser fill
    S::Options d = o;
    d.density = 9.0;
    d.spacing = 5;
    d.perSpawnMin = 3;
    d.perSpawnMax = 5;
    const S::Result rd = S::fill(in, d);
    CHECK(std::abs(rd.creatures - rd.target) <= rd.target / 10, "dense fill within 10 %");

    // too wide a spacing: grows to the max, then names the shortfall
    S::Options wide = o;
    wide.spacing = 40;
    wide.density = 10.0;
    const S::Result rw = S::fill(in, wide);
    CHECK(rw.creatures < rw.target && !rw.notes.empty() && rw.notes.back().find("room for") == 0, "shortfall named");
    for (const S::Spawn &sp : rw.spawns) CHECK(int(sp.creatures.size()) == wide.perSpawnMax, "spawns grown to the max");

    CHECK(r.summary().find(" creatures (") != std::string::npos && r.summary(true).find(" por 100 pisos") != std::string::npos,
          "summary en / pt-BR: " + r.summary(true));
}

static void testWindow()
{
    S::Options o;
    o.targetLevel = 1000; // 700-1300: nobody, the 3 nearest: Ruin Titan 600, Hex Crawler 350, Ember Drake 300
    std::vector<std::string> notes;
    const auto p = S::pickPool(monsters(), o, &notes);
    CHECK(p.size() == 3 && p[0].name == "Ember Drake" && p[1].name == "Hex Crawler" && p[2].name == "Ruin Titan",
          "the 3 nearest, level order");
    o.targetLevel = 0;
    CHECK(S::pickPool(monsters(), o).size() == 7, "no level: every good monster");
    o.targetLevel = 100; // 70-130: Cinder Hound only -> the 3 nearest: 100, 50, 200
    const auto q = S::pickPool(monsters(), o);
    CHECK(q.size() == 3 && q[0].name == "Ash Rat" && q[1].name == "Cinder Hound" && q[2].name == "Grave Wisp", "fallback round 100");
}

static void testHeat()
{
    const S::Input in = region();
    S::Options o;
    o.targetLevel = 300;
    o.seed = 5;
    const S::Result r = S::fill(in, o);
    const S::Heat h = S::heat(in, r, o);
    CHECK(h.low + h.ok + h.high == r.walkable, "every walkable tile has a band");
    CHECK(h.value[0] < 0.0f && h.band[0] == S::BandNone, "a wall has no heat");
    // brute force check of a few tiles
    bool same = true;
    for (int k = 0; k < 40; ++k) {
        const int x = 1 + (k * 37) % 78, y = 1 + (k * 53) % 68;
        if (!in.walkable[size_t(y * in.w + x)]) continue;
        int cre = 0, tiles = 0;
        for (int yy = y - 4; yy <= y + 4; ++yy)
            for (int xx = x - 4; xx <= x + 4; ++xx)
                if (xx >= 0 && yy >= 0 && xx < in.w && yy < in.h && in.walkable[size_t(yy * in.w + xx)]) ++tiles;
        for (const S::Spawn &sp : r.spawns)
            for (const S::Creature &c : sp.creatures)
                if (std::abs(sp.x + c.dx - x) <= 4 && std::abs(sp.y + c.dy - y) <= 4) ++cre;
        if (std::fabs(h.value[size_t(y * in.w + x)] - cre * 100.0 / tiles) > 1e-3) same = false;
    }
    CHECK(same, "the heat equals the count in its window");
    // the lake has no creature: its middle is low
    CHECK(h.band[size_t(45 * in.w + 55)] == S::BandLow, "the lake middle is low");
    // a crowded fill is high somewhere
    S::Options hot = o;
    hot.density = 30.0;
    hot.spacing = 3;
    hot.perSpawnMin = 6;
    hot.perSpawnMax = 8;
    const S::Result rh = S::fill(in, hot);
    CHECK(S::heat(in, rh, hot).high > 0, "a crowded fill has high tiles");
    CHECK(std::string(S::bandLabel(S::BandHigh).pt) == "alta", "band label pt-BR");
}

static void testEmpty()
{
    S::Input in;
    in.w = 30;
    in.h = 20;
    in.walkable.assign(600, 0);
    in.monsters = monsters();
    const S::Result r = S::fill(in, S::Options());
    CHECK(r.spawns.empty() && r.creatures == 0 && !r.notes.empty() && r.notes.back() == "no walkable tile in the region",
          "an empty mask");
    const S::Heat h = S::heat(in, r, S::Options());
    CHECK(h.low + h.ok + h.high == 0, "no heat on an empty mask");
    S::Input bad = in;
    bad.walkable.resize(10);
    CHECK(!S::fill(bad, S::Options()).notes.empty(), "a mask of the wrong size is named");
    S::Input none = region();
    none.monsters.clear();
    const S::Result rn = S::fill(none, S::Options());
    CHECK(rn.spawns.empty() && rn.notes.back() == "no monster to place", "no monsters");
}

int main()
{
    testFill();
    testWindow();
    testHeat();
    testEmpty();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("spawnfill core: all checks passed\n");
    return 0;
}
