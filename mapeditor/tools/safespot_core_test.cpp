// Test of the hunt exploit finder of the map editor: cinderssafespot.h (with cindersjson.h and cinderstilecore.h
// of 0040). Synthetic floors only: an open field, a nook ringed by fields, a sealed room, a corridor tip, rooms that
// touch at a corner, stuck and blocked spawns, camping spots, a leash, a 1-wide floor, bad input and a 512 x 512
// floor under a time budget. Run from the repository root.

#include "cinderssafespot.h"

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

namespace S = cinders_safespot;

static S::Input floorOf(int w, int h, bool open)
{
    S::Input in;
    in.w = w;
    in.h = h;
    in.cells.assign(size_t(w) * size_t(h), S::Cell{});
    if (open)
        for (S::Cell &c : in.cells) c.walkable = 1;
    return in;
}

static S::Cell &at(S::Input &in, int x, int y) { return in.cells[size_t(y) * size_t(in.w) + size_t(x)]; }

static void wall(S::Input &in, int x, int y) { at(in, x, y) = S::Cell{}; }

static int countKind(const S::Report &r, S::Kind k)
{
    int n = 0;
    for (const S::Finding &f : r.findings) n += f.kind == k;
    return n;
}

static const S::Finding *first(const S::Report &r, S::Kind k)
{
    for (const S::Finding &f : r.findings)
        if (f.kind == k) return &f;
    return nullptr;
}

static void testEmpty()
{
    S::Input in;
    const S::Report r = S::analyze(in);
    CHECK(r.findings.empty() && r.notes.empty(), "empty input: nothing");
    CHECK(r.summary() == "0 safe spots (0 tiles), 0 pillars, 0 stuck spawns, 0 camping spots", "empty summary: " + r.summary());
    CHECK(r.summary(true) == "0 pontos seguros (0 pisos), 0 pilares, 0 spawns presos, 0 pontos de acampar", "empty summary pt");

    S::Input bad;
    bad.w = 4;
    bad.h = 4;
    bad.cells.resize(3);
    bad.spawns.push_back({1, 1, 2});
    const S::Report rb = S::analyze(bad);
    CHECK(rb.notes.size() == 1 && rb.findings.empty(), "wrong cell count is a note");
    CHECK(rb.spawnReach.size() == 1 && rb.spawnReach[0] == 0, "reach kept per spawn");

    S::Input neg;
    neg.w = -5;
    neg.h = 3;
    const S::Report rn = S::analyze(neg);
    CHECK(rn.w == 0 && rn.findings.empty(), "negative width taken as 0");
}

static void testOpenField()
{
    S::Input in = floorOf(20, 20, true);
    in.spawns.push_back({10, 10, 3});
    const S::Report r = S::analyze(in);
    CHECK(r.findings.empty(), "an open field has no finding: " + std::to_string(r.findings.size()));
    CHECK(r.spawnReach[0] == 400, "the spawn reaches the whole field");
}

static void testFieldNook()
{
    // the tile (4, 4) ringed by fields: players walk over fields, monsters do not
    S::Input in = floorOf(20, 20, true);
    for (int y = 3; y <= 5; ++y)
        for (int x = 3; x <= 5; ++x)
            if (x != 4 || y != 4) at(in, x, y).blocksMonster = 1;
    in.spawns.push_back({7, 7, 4});
    const S::Report r = S::analyze(in);
    CHECK(countKind(r, S::Kind::SafeSpot) == 1, "one safe spot");
    const S::Finding *f = first(r, S::Kind::SafeSpot);
    CHECK(f && f->x == 4 && f->y == 4 && f->tiles == 1 && f->spawn == 0, "the safe spot is the nook");
    CHECK(f && f->severity == S::Severity::Error, "a safe spot is an error");
    CHECK(f && f->en.find("Safe spot of 1 tile at 4,4") == 0, "text en: " + (f ? f->en : std::string()));
    CHECK(f && f->pt.find("Ponto seguro de 1 piso em 4,4") == 0, "text pt: " + (f ? f->pt : std::string()));
    CHECK(f && !f->fixEn.empty() && !f->fixPt.empty(), "a fix line");
    CHECK(r.safe[size_t(4 * 20 + 4)] == 1 && r.safeTiles == 1, "overlay mask");
    CHECK(countKind(r, S::Kind::Pillar) == 0, "the ring tiles have several monster neighbours");

    // a bigger nook: 2 x 1 inside a field ring
    S::Input in2 = floorOf(20, 20, true);
    for (int y = 3; y <= 5; ++y)
        for (int x = 3; x <= 6; ++x)
            if (y != 4 || (x != 4 && x != 5)) at(in2, x, y).blocksMonster = 1;
    in2.spawns.push_back({8, 8, 5});
    const S::Report r2 = S::analyze(in2);
    const S::Finding *f2 = first(r2, S::Kind::SafeSpot);
    CHECK(countKind(r2, S::Kind::SafeSpot) == 1 && f2 && f2->tiles == 2 && f2->x == 4, "one group of 2 tiles");

    // outside the spawn radius: not listed
    S::Input in3 = in;
    in3.spawns[0] = {15, 15, 3};
    CHECK(countKind(S::analyze(in3), S::Kind::SafeSpot) == 0, "a nook outside the area is no finding");

    // two spawns over the same nook: listed once
    S::Input in4 = in;
    in4.spawns.push_back({6, 6, 4});
    const S::Report r4 = S::analyze(in4);
    CHECK(r4.count(S::Kind::SafeSpot) == 1, "a tile listed once over two spawns");
}

static void testSealedRoom()
{
    // the same ring as walls: the player cannot get in either, no exploit
    S::Input in = floorOf(20, 20, true);
    for (int y = 3; y <= 5; ++y)
        for (int x = 3; x <= 5; ++x)
            if (x != 4 || y != 4) wall(in, x, y);
    in.spawns.push_back({7, 7, 4});
    const S::Report r = S::analyze(in);
    CHECK(countKind(r, S::Kind::SafeSpot) == 0 && countKind(r, S::Kind::Pillar) == 0, "a sealed tile is no exploit");
}

static void testPillar()
{
    // a room x 1-9, y 1-9, a 1-wide corridor east along y 5 to the tip (14, 5)
    S::Input in = floorOf(16, 11, false);
    for (int y = 1; y <= 9; ++y)
        for (int x = 1; x <= 9; ++x) at(in, x, y).walkable = 1;
    for (int x = 10; x <= 14; ++x) at(in, x, 5).walkable = 1;
    in.spawns.push_back({8, 5, 6});
    const S::Report r = S::analyze(in);
    const S::Finding *f = first(r, S::Kind::Pillar);
    CHECK(countKind(r, S::Kind::Pillar) == 1 && f && f->x == 14 && f->y == 5, "the corridor tip is a pillar");
    CHECK(f && f->severity == S::Severity::Warning && f->en.find("one monster at a time") != std::string::npos, "pillar text");
    CHECK(f && f->pt.find("só um monstro por vez") != std::string::npos, "pillar text pt");

    S::Options o;
    o.pillars = false;
    CHECK(countKind(S::analyze(in, o), S::Kind::Pillar) == 0, "pillars off");

    // a corridor tip behind a field: the tip cannot be entered, one monster at the field's edge
    S::Input in2 = in;
    at(in2, 14, 5).blocksMonster = 1;
    const S::Report r2 = S::analyze(in2);
    const S::Finding *f2 = first(r2, S::Kind::Pillar);
    CHECK(f2 && f2->x == 13 && f2->tiles == 2, "the field tip and the tile before it form one pillar group");
    CHECK(r2.pillar[size_t(5 * 16 + 14)] == 1 && r2.pillar[size_t(5 * 16 + 12)] == 0, "pillar mask");
}

static void testDiagonal()
{
    // room A 0-2 and room B 3-5 touch only at the corner (2, 2) - (3, 3)
    S::Input in = floorOf(6, 6, false);
    for (int y = 0; y <= 2; ++y)
        for (int x = 0; x <= 2; ++x) at(in, x, y).walkable = 1;
    for (int y = 3; y <= 5; ++y)
        for (int x = 3; x <= 5; ++x) at(in, x, y).walkable = 1;
    in.spawns.push_back({1, 1, 1});
    S::Options o;
    o.stuckBelow = 0;
    CHECK(S::analyze(in, o).spawnReach[0] == 9, "a diagonal past two walls is closed by default");
    o.diagonalNeedsSides = false;
    CHECK(S::analyze(in, o).spawnReach[0] == 18, "free diagonals open it");
    o.diagonal = false;
    CHECK(S::analyze(in, o).spawnReach[0] == 9, "no diagonals");
}

static void testStuckAndBlocked()
{
    S::Input in = floorOf(10, 10, false);
    for (int y = 2; y <= 3; ++y)
        for (int x = 2; x <= 3; ++x) at(in, x, y).walkable = 1;
    in.spawns.push_back({2, 2, 1});
    in.spawns.push_back({7, 7, 1}); // a wall
    const S::Report r = S::analyze(in);
    const S::Finding *st = first(r, S::Kind::SpawnStuck);
    CHECK(st && st->tiles == 4 && st->spawn == 0, "a spawn reaching 4 tiles is stuck");
    CHECK(st && st->en.find("reach only 4 tiles") != std::string::npos && st->pt.find("alcançam só 4 pisos") != std::string::npos,
          "stuck text");
    const S::Finding *bl = first(r, S::Kind::SpawnBlocked);
    CHECK(bl && bl->spawn == 1 && bl->severity == S::Severity::Error, "a spawn on a wall is blocked");
    CHECK(bl && bl->en.find("not walkable") != std::string::npos, "blocked text en");
    CHECK(r.findings.front().kind == S::Kind::SpawnBlocked, "errors come first");
    CHECK(r.errors == 1 && r.warnings == 1, "counts by severity");

    S::Input pz = floorOf(10, 10, true);
    at(pz, 5, 5).pz = 1;
    pz.spawns.push_back({5, 5, 2});
    const S::Report rp = S::analyze(pz);
    const S::Finding *bp = first(rp, S::Kind::SpawnBlocked);
    CHECK(bp && bp->en.find("protection zone") != std::string::npos && bp->pt.find("zona protegida") != std::string::npos,
          "a spawn on pz");
    const S::Finding *cp = first(rp, S::Kind::CampPz);
    CHECK(cp && cp->distance == 0, "the pz under the spawn is at 0 steps");
}

static void testCamping()
{
    S::Input in = floorOf(20, 20, true);
    at(in, 12, 10).pz = 1;          // 2 steps from (10, 10)
    at(in, 10, 13).floorChange = 1; // 3 steps
    at(in, 17, 10).pz = 1;          // 7 steps, out of reach
    in.spawns.push_back({10, 10, 2});
    const S::Report r = S::analyze(in);
    const S::Finding *cp = first(r, S::Kind::CampPz);
    const S::Finding *cf = first(r, S::Kind::CampFloorChange);
    CHECK(countKind(r, S::Kind::CampPz) == 1 && cp && cp->x == 12 && cp->distance == 2, "pz at 2 steps");
    CHECK(cf && cf->x == 10 && cf->y == 13 && cf->distance == 3, "floor change at 3 steps");
    CHECK(cp && cp->en == "Protection zone at 12,10 is 2 steps from spawn 0 (respawn camping)", "camp text: " + (cp ? cp->en : ""));
    CHECK(cp && cp->pt == "Zona protegida em 12,10 a 2 passos do spawn 0 (acampar no respawn)", "camp text pt");
    S::Options o;
    o.campSteps = 1;
    const S::Report r1 = S::analyze(in, o);
    CHECK(countKind(r1, S::Kind::CampPz) == 0 && countKind(r1, S::Kind::CampFloorChange) == 0, "a smaller camp range");
    // walls make the walk longer than the straight line
    S::Input in2 = floorOf(20, 20, true);
    for (int y = 0; y <= 15; ++y) wall(in2, 11, y);
    at(in2, 12, 10).pz = 1;
    in2.spawns.push_back({10, 10, 2});
    S::Options o2;
    o2.campSteps = 6;
    CHECK(countKind(S::analyze(in2, o2), S::Kind::CampPz) == 0, "the pz behind a wall is far by foot");
}

static void testLeash()
{
    S::Input in = floorOf(30, 30, true);
    in.spawns.push_back({15, 15, 2});
    S::Options o;
    o.leash = 1;
    o.stuckBelow = 0;
    CHECK(S::analyze(in, o).spawnReach[0] == 49, "leash 1 on radius 2: a 7 x 7 box");
    // a field nook in the box is still found with a leash
    S::Input nook = floorOf(30, 30, true);
    for (int dy = -1; dy <= 1; ++dy)
        for (int dx = -1; dx <= 1; ++dx)
            if (dx || dy) at(nook, 13 + dx, 15 + dy).blocksMonster = 1;
    nook.spawns.push_back({16, 15, 3});
    S::Options lo;
    lo.leash = 0;
    CHECK(S::analyze(nook, lo).count(S::Kind::SafeSpot) == 1, "leashed: the nook is safe");
    CHECK(S::analyze(nook).count(S::Kind::SafeSpot) == 1, "chasing: the nook is safe");
}

static void testOneWide()
{
    S::Input in = floorOf(1, 50, true);
    in.spawns.push_back({0, 25, 3});
    in.spawns.push_back({0, 0, 3});
    const S::Report r = S::analyze(in);
    CHECK(r.spawnReach[0] == 50, "a 1-wide floor is one line");
    const S::Finding *p = first(r, S::Kind::Pillar);
    CHECK(r.count(S::Kind::Pillar) == 1 && p && p->x == 0 && p->y == 0 && p->spawn == 1, "the end of the line is a pillar");
    S::Input w1 = floorOf(50, 1, true);
    w1.spawns.push_back({49, 0, 1});
    CHECK(S::analyze(w1).count(S::Kind::Pillar) == 1, "a 1-high floor too");
}

static void testBadSpawns()
{
    S::Input in = floorOf(10, 10, true);
    in.spawns.push_back({-1, 4, 2});
    in.spawns.push_back({4, 4, -3});
    in.spawns.push_back({4, 4, 900});
    const S::Report r = S::analyze(in);
    CHECK(r.notes.size() == 3, "off floor, negative radius and a huge radius named: " + std::to_string(r.notes.size()));
    CHECK(r.spawnReach[0] == 0 && r.spawnReach[1] == 100, "reach of the others");
}

static void testCapAndOrder()
{
    // many nooks, listing capped, counts whole, same input same output
    S::Input in = floorOf(60, 60, true);
    for (int cy = 2; cy < 58; cy += 4)
        for (int cx = 2; cx < 58; cx += 4)
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                    if (dx || dy) at(in, cx + dx, cy + dy).blocksMonster = 1;
    in.spawns.push_back({32, 32, 40});
    S::Options o;
    o.maxListed = 5;
    const S::Report r = S::analyze(in, o);
    CHECK(r.count(S::Kind::SafeSpot) == 14 * 14, "every nook counted: " + std::to_string(r.count(S::Kind::SafeSpot)));
    CHECK(countKind(r, S::Kind::SafeSpot) == 5, "five listed");
    const S::Report r2 = S::analyze(in, o);
    bool same = r.findings.size() == r2.findings.size();
    for (size_t i = 0; same && i < r.findings.size(); ++i) same = r.findings[i].en == r2.findings[i].en;
    CHECK(same, "deterministic");
    CHECK(r.findings[0].y <= r.findings[1].y, "row order within a kind");
}

static void testBig()
{
    const int N = 512;
    S::Input in = floorOf(N, N, true);
    uint32_t h = 7;
    for (S::Cell &c : in.cells) {
        h = h * 1103515245u + 12345u;
        const uint32_t v = (h >> 16) % 100;
        if (v < 8) c = S::Cell{};
        else if (v < 10) c.blocksMonster = 1;
        else if (v == 10) c.floorChange = 1;
    }
    for (int y = 10; y < N; y += 25)
        for (int x = 10; x < N; x += 25) in.spawns.push_back({x, y, 4});
    const auto t0 = std::chrono::steady_clock::now();
    const S::Report r = S::analyze(in);
    S::Options lo;
    lo.leash = 3;
    const S::Report rl = S::analyze(in, lo);
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("512 x 512, %zu spawns, two runs: %.3f s, %s\n", in.spawns.size(), s, r.summary().c_str());
    CHECK(s < kBudget, "under the time budget: " + std::to_string(s) + " s");
    CHECK(!r.findings.empty() && !rl.findings.empty(), "a rough floor has findings");
}

int main()
{
    testEmpty();
    testOpenField();
    testFieldNook();
    testSealedRoom();
    testPillar();
    testDiagonal();
    testStuckAndBlocked();
    testCamping();
    testLeash();
    testOneWide();
    testBadSpawns();
    testCapAndOrder();
    testBig();
    CHECK(std::string(S::panelTitle().pt) == "Procurar abusos na hunt...", "panel title");
    CHECK(std::string(S::kindLabel(S::Kind::Pillar).en) == "Pillar spot", "kind label");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("safespot core: all checks passed\n");
    return 0;
}
