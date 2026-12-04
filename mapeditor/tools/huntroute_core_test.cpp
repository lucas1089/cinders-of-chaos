// Test of the hunt route and experience estimate of the map editor: cindershuntroute.h (with cindersjson.h and
// cinderstilecore.h of 0040). Synthetic floors only: a 1-wide corridor with known numbers, the corners of an open
// field, a walled-off spawn, a centre on a wall, diagonal steps, a walkable callback, the respawn wait, bad input,
// the polyline's steps and corners, and a 512 x 512 floor with 60 spawns under a time budget. Run from the
// repository root.

#include "cindershuntroute.h"

#include <chrono>
#include <cmath>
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

namespace H = cinders_huntroute;
using cinders_tile::Grid;

static Grid open(int w, int h)
{
    Grid g(w, h);
    for (auto &t : g.t) t.ground = 100;
    return g;
}

static H::Spawn spawn(int x, int y, int r, double exp = 100, double hp = 500, int count = 3)
{
    H::Spawn s;
    s.centre = {x, y};
    s.radius = r;
    s.monsters.push_back({"Ash Crawler", exp, hp, count});
    return s;
}

static bool near(double a, double b) { return std::fabs(a - b) < 1e-6; }

// every step of the polyline moves one tile (4 or 8 directions) onto a walkable tile, and it closes
static bool stepsOk(const H::Route &r, const Grid &g, bool diag)
{
    if (r.polyline.empty()) return false;
    if (!(r.polyline.front() == r.polyline.back())) return false;
    for (size_t i = 1; i < r.polyline.size(); ++i) {
        const int dx = std::abs(r.polyline[i].x - r.polyline[i - 1].x), dy = std::abs(r.polyline[i].y - r.polyline[i - 1].y);
        if (diag ? (std::max(dx, dy) != 1) : (dx + dy != 1)) return false;
        if (g.at(r.polyline[i].x, r.polyline[i].y).ground == 0) return false;
    }
    return int(r.polyline.size()) - 1 == r.length;
}

static void testBadInput()
{
    const H::Route e = H::plan(Grid(), {}, {}, {0, 0});
    CHECK(e.notes.size() == 1 && e.order.empty() && e.polyline.empty(), "empty grid: the entrance is off it");
    Grid bad(4, 4);
    bad.t.resize(3);
    CHECK(H::plan(bad, {}, {}, {0, 0}).notes.size() == 1, "cells do not match");
    Grid g = open(5, 5);
    g.at(0, 0).ground = 0;
    CHECK(H::plan(g, {}, {spawn(3, 3, 1)}, {0, 0}).notes.size() == 1, "entrance not walkable");
    H::Options o;
    o.speed = 0;
    o.killSecondsPerHp = -1;
    const H::Route r = H::plan(open(5, 5), {}, {spawn(3, 3, 1)}, {0, 0}, o);
    CHECK(r.notes.size() == 2 && r.order.size() == 1, "speed and kill time fixed with notes");
    // no spawn at all: a route of the entrance alone
    const H::Route z = H::plan(open(5, 5), {}, {}, {2, 2});
    CHECK(z.order.empty() && z.length == 0 && z.polyline.size() == 1 && z.expPerHour == 0 && z.loopSeconds == 0, "no spawn");
    CHECK(z.summary() == "0 spawns, 0 tiles, 0.0 min a loop, 0 monsters, 0 exp a loop, 0 exp an hour, 0% walking, 0 skipped", "summary: " + z.summary());
}

static void testCorridor()
{
    const Grid g = open(1, 50);
    const H::Route r = H::plan(g, {}, {spawn(0, 40, 2)}, {0, 0});
    CHECK(r.order.size() == 1 && r.stops[0] == (H::Pt{0, 40}), "the stop is the centre");
    CHECK(r.length == 80 && r.polyline.size() == 81 && stepsOk(r, g, false), "there and back: " + std::to_string(r.length));
    CHECK(r.monstersPerLoop == 3 && near(r.expPerLoop, 300) && near(r.killSeconds, 3.0), "monsters, exp, kill time");
    CHECK(near(r.walkSeconds, 80.0 / 3.0) && near(r.loopSeconds, 60.0) && near(r.waitSeconds, 60.0 - 80.0 / 3.0 - 3.0), "a short loop waits");
    CHECK(near(r.expPerHour, 18000.0), "exp an hour: " + std::to_string(r.expPerHour));
    CHECK(std::lround(r.idleShare * 100) == 95, "idle share");
    CHECK(r.summary() == "1 spawn, 80 tiles, 1.0 min a loop, 3 monsters, 300 exp a loop, 18000 exp an hour, 95% walking, 0 skipped",
          "summary: " + r.summary());
    CHECK(r.summary(true) == "1 spawn, 80 pisos, 1,0 min por volta, 3 monstros, 300 exp por volta, 18000 exp por hora, 95% andando, 0 pulados",
          "summary pt: " + r.summary(true));
    const auto c = r.corners();
    CHECK(c.size() == 3 && c[1] == (H::Pt{0, 40}), "corners: start, the turn, the end");
    // no wait when the respawn is short
    H::Options o;
    o.respawnSeconds = 0;
    const H::Route r2 = H::plan(g, {}, {spawn(0, 40, 2)}, {0, 0}, o);
    CHECK(near(r2.waitSeconds, 0) && near(r2.loopSeconds, 80.0 / 3.0 + 3.0), "no wait");
    // the stop is on the ring when the centre is out of reach on the far side: radius 2 of a centre at 49
    const H::Route r3 = H::plan(g, {}, {spawn(0, 49, 2)}, {0, 0});
    CHECK(r3.stops[0] == (H::Pt{0, 49}), "the centre itself when reachable");
}

static void testFieldCorners()
{
    const Grid g = open(40, 40);
    const std::vector<H::Spawn> sp = {spawn(30, 30, 0), spawn(0, 30, 0), spawn(30, 0, 0), spawn(15, 0, 0), spawn(30, 15, 0)};
    const H::Route r = H::plan(g, {}, sp, {0, 0});
    CHECK(r.length == 120, "the loop round the square: " + std::to_string(r.length));
    CHECK(r.order.size() == 5 && stepsOk(r, g, false), "five stops, a closed polyline");
    // the same input gives the same route
    const H::Route r2 = H::plan(g, {}, sp, {0, 0});
    CHECK(r2.order == r.order && r2.polyline.size() == r.polyline.size(), "deterministic");
    H::Options d;
    d.diagonal = true;
    const H::Route rd = H::plan(g, {}, sp, {0, 0}, d);
    CHECK(rd.length <= r.length && stepsOk(rd, g, true), "diagonal steps never make it longer: " + std::to_string(rd.length));
}

static void testTwoOpt()
{
    // a zig-zag where the nearest neighbour crosses itself; 2-opt must not be worse than it
    const Grid g = open(60, 60);
    std::vector<H::Spawn> sp;
    const int px[8] = {5, 50, 10, 45, 15, 40, 20, 35}, py[8] = {5, 50, 50, 5, 20, 35, 35, 20};
    for (int i = 0; i < 8; ++i) sp.push_back(spawn(px[i], py[i], 0));
    H::Options none;
    none.twoOptRounds = 0;
    const H::Route nn = H::plan(g, {}, sp, {30, 30}, none);
    const H::Route best = H::plan(g, {}, sp, {30, 30});
    CHECK(best.length <= nn.length, "2-opt is no worse: " + std::to_string(best.length) + " vs " + std::to_string(nn.length));
    CHECK(stepsOk(best, g, false) && best.order.size() == 8, "a closed route over all eight");
    // brute force over the 8! orders on Manhattan distances (an open field): 2-opt is within 10%
    std::vector<int> idx = {0, 1, 2, 3, 4, 5, 6, 7};
    int opt = 1 << 30;
    auto md = [](int ax, int ay, int bx, int by) { return std::abs(ax - bx) + std::abs(ay - by); };
    do {
        int L = md(30, 30, px[idx[0]], py[idx[0]]) + md(px[idx[7]], py[idx[7]], 30, 30);
        for (int i = 0; i < 7; ++i) L += md(px[idx[i]], py[idx[i]], px[idx[i + 1]], py[idx[i + 1]]);
        opt = std::min(opt, L);
    } while (std::next_permutation(idx.begin(), idx.end()));
    CHECK(best.length <= opt * 11 / 10, "near the best order: " + std::to_string(best.length) + " vs " + std::to_string(opt));
}

static void testWallsAndCallback()
{
    // a room with the entrance, a walled-off room with a spawn, a spawn centre on a wall
    Grid g = open(30, 10);
    for (int y = 0; y < 10; ++y) g.at(15, y).ground = 0;
    g.at(5, 5).ground = 0;
    const H::Route r = H::plan(g, {}, {spawn(20, 5, 2), spawn(5, 5, 1)}, {1, 1});
    CHECK(r.order.size() == 1 && r.order[0] == 1, "only the near spawn");
    CHECK(r.skipped.size() == 1 && r.skipped[0].spawn == 0, "the far one is skipped");
    CHECK(r.skipped[0].en == "spawn 0 at 20,5 cannot be reached from the entrance", "skip text");
    CHECK(r.skipped[0].pt == "spawn 0 em 20,5 não é alcançável da entrada", "skip text pt");
    CHECK(std::max(std::abs(r.stops[0].x - 5), std::abs(r.stops[0].y - 5)) == 1, "the stop is on the ring of the centre");
    CHECK(r.stops[0] == (H::Pt{4, 4}), "ties: fewer steps from the entrance, then row order");
    // a callback: item 999 blocks the way
    Grid c = open(20, 3);
    for (int y = 0; y < 3; ++y) c.at(10, y).items.push_back(999);
    H::WalkFn walk = [](const Grid &gg, int x, int y) { return gg.at(x, y).ground != 0 && !gg.has(x, y, 999); };
    const H::Route rc = H::plan(c, walk, {spawn(15, 1, 1)}, {0, 1});
    CHECK(rc.order.empty() && rc.skipped.size() == 1, "the callback blocks the way");
    CHECK(H::plan(c, {}, {spawn(15, 1, 1)}, {0, 1}).order.size() == 1, "without it the way is open");
    // spawns off the grid or with no monster
    H::Spawn empty = spawn(3, 3, 1);
    empty.monsters.clear();
    const H::Route rb = H::plan(open(10, 10), {}, {spawn(50, 50, 1), empty}, {0, 0});
    CHECK(rb.notes.size() == 2 && rb.skipped.size() == 2 && rb.order.empty(), "bad spawns are notes and skips");
}

static void testBig()
{
    const int N = 512;
    Grid g = open(N, N);
    uint32_t h = 5;
    for (auto &t : g.t) {
        h = h * 1103515245u + 12345u;
        if ((h >> 16) % 100 < 15) t.ground = 0;
    }
    g.at(1, 1).ground = 100;
    std::vector<H::Spawn> sp;
    for (int i = 0; i < 60; ++i) sp.push_back(spawn(10 + (i * 97) % 490, 10 + (i * 53) % 490, 3, 200, 900, 4));
    const auto t0 = std::chrono::steady_clock::now();
    const H::Route r = H::plan(g, {}, sp, {1, 1});
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("512 x 512, 60 spawns: %.3f s, %s\n", s, r.summary().c_str());
    CHECK(s < kBudget, "under the time budget: " + std::to_string(s) + " s");
    CHECK(r.order.size() + r.skipped.size() == 60 && r.order.size() > 50, "most spawns on the route");
    CHECK(stepsOk(r, g, false), "the big polyline is whole");
}

int main()
{
    testBadInput();
    testCorridor();
    testFieldCorners();
    testTwoOpt();
    testWallsAndCallback();
    testBig();
    CHECK(std::string(H::panelTitle().pt) == "Rota da hunt e experiência...", "panel title");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("huntroute core: all checks passed\n");
    return 0;
}
