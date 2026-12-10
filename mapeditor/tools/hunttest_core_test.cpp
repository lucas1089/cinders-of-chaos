// Test of "Test hunt in preview" of the map editor (O955, patch 0291, editor/core/cindershunttest.h) on Check reach
// (0061), the hunt route (0079) and the hunt exploit finder (0075): the entrance (given, the way in from the map round
// the area, stairs, the first tile), reach and pockets inside the area only, the guess of a monster with no numbers,
// density words, the route walked one tile a step from the entrance and back, stuck spawns, safe spots, skipped
// spawns, the marks, the report in English and pt-BR with its verdict, bad input and determinism.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindershunttest.h"

#include <cstdio>
#include <cstdlib>
#include <string>

namespace ht = cinders_hunttest;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                          \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                         \
        }                                                                                                              \
    } while (0)

// a W x H box; the area is the inner rectangle [1, W-2] x [1, H-2], all walkable; the ring is the map round it
static ht::Input room(int W, int H, bool ringWalk = true)
{
    ht::Input in;
    in.w = W;
    in.h = H;
    in.cells.resize(static_cast<size_t>(W) * H);
    for (int y = 0; y < H; ++y)
        for (int x = 0; x < W; ++x) {
            ht::Cell &c = in.cells[static_cast<size_t>(y) * W + x];
            const bool inner = x >= 1 && y >= 1 && x <= W - 2 && y <= H - 2;
            c.area = inner;
            c.walk = inner || ringWalk;
        }
    return in;
}

static ht::Cell &cell(ht::Input &in, int x, int y) { return in.cells[static_cast<size_t>(y) * in.w + x]; }

static bool hasMark(const ht::Report &r, ht::MarkKind k)
{
    for (const ht::Mark &m : r.marks)
        if (m.kind == k) return true;
    return false;
}

static bool contains(const std::vector<std::string> &v, const std::string &part)
{
    for (const std::string &s : v)
        if (s.find(part) != std::string::npos) return true;
    return false;
}

int main()
{
    // ---- texts
    CHECK(std::string(ht::testLabel().en) == "Test" && std::string(ht::testLabel().pt) == "Testar");
    CHECK(std::string(ht::menuLabel().pt) == "Testar hunt na prévia");
    CHECK(std::string(ht::testHint().en).find("Nothing is written") != std::string::npos);

    // ---- the guess of a monster with no numbers
    {
        ht::Monster m;
        m.level = 10;
        const ht::Monster g = ht::guess(m);
        CHECK(g.health == 25.0 + 120.0 && g.exp == 30.0);
        m.exp = 500;
        m.health = 900;
        CHECK(ht::guess(m).exp == 500 && ht::guess(m).health == 900);
    }

    // ---- a plain room with two spawns: entrance on the south edge in the middle, all reached, a route
    {
        ht::Input in = room(22, 18);
        in.spawns.push_back({6, 6, 2, {{"Rat", 5, 20, 0, 3}}});
        in.spawns.push_back({15, 10, 2, {{"Orc", 0, 0, 20, 2}}});
        const ht::Report r = ht::run(in);
        CHECK(r.ok);
        CHECK(r.entranceFrom == ht::EntranceFrom::Edge && r.entrance.y == 16 && r.entrance.x == 11);
        CHECK(r.walkable == 20 * 16 && r.reached == r.walkable && r.pocketTiles == 0);
        CHECK(r.spawns == 2 && r.monsters == 5 && r.estimated == 2);
        CHECK(r.routeSpawns == 2 && r.skipped == 0 && r.expPerHour > 0 && r.routeTiles > 0);
        // the walk starts and ends on the entrance, one tile a step, never outside the area
        CHECK(!r.walk.empty() && r.walk.front() == r.entrance && r.walk.back() == r.entrance);
        bool steps = true, inside = true;
        for (size_t i = 1; i < r.walk.size(); ++i)
            steps = steps && std::abs(r.walk[i].x - r.walk[i - 1].x) + std::abs(r.walk[i].y - r.walk[i - 1].y) == 1;
        for (const ht::Pt &p : r.walk) inside = inside && p.x >= 1 && p.y >= 1 && p.x <= 20 && p.y <= 16;
        CHECK(steps && inside);
        CHECK(hasMark(r, ht::MarkKind::Entrance) && hasMark(r, ht::MarkKind::Stop) && !hasMark(r, ht::MarkKind::Pocket));
        // 5 monsters on 320 tiles: 1.6 per 100, sparse
        CHECK(r.density == -1 && r.perHundred > 1.5 && r.perHundred < 1.7);
        const std::vector<std::string> en = ht::lines(r, false), pt = ht::lines(r, true);
        CHECK(en.size() == 5 && pt.size() == 5);
        CHECK(contains(en, "Reach: 320 of 320") && contains(en, "the edge") && contains(en, "2 monsters guessed from level"));
        CHECK(contains(pt, "Alcance: 320 de 320") && contains(pt, "a borda") && contains(pt, "1,6 por 100 pisos: esparso"));
        CHECK(contains(en, "Look before you confirm: sparse monsters."));
        CHECK(contains(pt, "Olhe antes de confirmar: monstros esparsos."));
        // the same input: the same report
        const ht::Report again = ht::run(in);
        CHECK(again.walk.size() == r.walk.size() && again.expPerHour == r.expPerHour && ht::lines(again, false) == en);
    }

    // ---- a dense room is ready; a crowded one is named
    {
        ht::Input in = room(12, 12);
        in.spawns.push_back({5, 5, 3, {{"Wolf", 30, 50, 0, 8}}});
        ht::Report r = ht::run(in);
        CHECK(r.ok && r.density == 0);
        CHECK(contains(ht::lines(r, false), "Ready to confirm.") && contains(ht::lines(r, true), "Pronta para confirmar."));
        in.spawns.push_back({7, 7, 2, {{"Wolf", 30, 50, 0, 10}}});
        r = ht::run(in);
        CHECK(r.density == 1 && contains(ht::lines(r, false), "too crowded"));
    }

    // ---- a wall cuts a pocket off: counted, marked; a spawn inside it is skipped by the route
    {
        ht::Input in = room(20, 14);
        for (int y = 1; y <= 12; ++y) cell(in, 14, y).walk = 0; // x 15..18 sealed (the ring outside is not the area)
        in.spawns.push_back({5, 5, 2, {{"Rat", 5, 20, 0, 4}}});
        in.spawns.push_back({16, 6, 1, {{"Rat", 5, 20, 0, 4}}});
        in.hasEntrance = true;
        in.entrance = {3, 12};
        const ht::Report r = ht::run(in);
        CHECK(r.ok && r.entranceFrom == ht::EntranceFrom::Given && r.entrance == (ht::Pt{3, 12}));
        CHECK(r.pocketCount == 1 && r.pocketTiles == 4 * 12 && r.reached == r.walkable - 48);
        CHECK(hasMark(r, ht::MarkKind::Pocket) && hasMark(r, ht::MarkKind::Skipped));
        CHECK(r.skipped == 1 && r.routeSpawns == 1);
        CHECK(contains(ht::lines(r, false), "48 tiles no one reaches") && contains(ht::lines(r, false), "1 spawns off the way"));
        CHECK(contains(ht::lines(r, true), "48 pisos que ninguém alcança"));
    }

    // ---- a spawn shut in a 2 x 2 box: stuck; a spawn on a blocked tile: stuck too
    {
        ht::Input in = room(20, 20);
        for (int y = 3; y <= 6; ++y)
            for (int x = 3; x <= 6; ++x)
                if (x == 3 || y == 3 || x == 6 || y == 6) cell(in, x, y).walk = 0;
        in.spawns.push_back({4, 4, 1, {{"Bat", 10, 30, 0, 2}}});
        in.spawns.push_back({12, 12, 2, {{"Bat", 10, 30, 0, 2}}});
        cell(in, 15, 15).walk = 0;
        in.spawns.push_back({15, 15, 1, {{"Bat", 10, 30, 0, 1}}});
        const ht::Report r = ht::run(in);
        CHECK(r.ok && r.stuck == 2 && hasMark(r, ht::MarkKind::Stuck));
        CHECK(contains(ht::lines(r, false), "Stuck spawns: 2") && contains(ht::lines(r, false), "2 stuck spawns"));
    }

    // ---- the entrance falls back: no way in from the map -> stairs, else the first tile
    {
        ht::Input in = room(10, 10, false);
        // the area touches no walkable cell outside and no box edge: the ring is a wall
        cell(in, 6, 6).link = 1;
        ht::Report r = ht::run(in);
        CHECK(r.ok && r.entranceFrom == ht::EntranceFrom::Link && r.entrance == (ht::Pt{6, 6}));
        cell(in, 6, 6).link = 0;
        r = ht::run(in);
        CHECK(r.entranceFrom == ht::EntranceFrom::First && r.entrance == (ht::Pt{1, 1}));
        CHECK(contains(ht::lines(r, false), "no spawn"));
        // an entrance given on a wall is replaced and named
        in.hasEntrance = true;
        in.entrance = {0, 0};
        r = ht::run(in);
        CHECK(r.entranceFrom == ht::EntranceFrom::First && !r.notes.empty());
    }

    // ---- bad input
    {
        ht::Input in;
        in.w = 4;
        in.h = 4;
        in.cells.resize(3);
        ht::Report r = ht::run(in);
        CHECK(!r.ok && contains(ht::lines(r, false), "Test refused") && contains(ht::lines(r, true), "Teste recusado"));
        ht::Input empty = room(6, 6);
        for (ht::Cell &c : empty.cells) c.walk = 0;
        r = ht::run(empty);
        CHECK(!r.ok && !r.notes.empty());
        ht::Input off = room(8, 8);
        off.spawns.push_back({40, 40, 2, {{"Rat", 5, 20, 0, 1}}});
        r = ht::run(off);
        CHECK(r.ok && r.spawns == 0 && !r.notes.empty());
    }

    // ---- mark colours: one each
    CHECK(ht::markColour(ht::MarkKind::Entrance) != ht::markColour(ht::MarkKind::Pocket));
    CHECK(ht::markColour(ht::MarkKind::Stuck) != 0 && ht::markColour(ht::MarkKind::Safe) != 0);

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("hunttest core: all checks passed\n");
    return 0;
}
