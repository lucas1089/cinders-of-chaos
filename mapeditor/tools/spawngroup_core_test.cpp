// Test of the spawn grouping core of the map editor (O938, patch 0230): editor/core/cindersspawngroup.h.
//
// Build: cut editor/core/cindersspawngroup.h out of mapeditor/patches/0230-spawn-group-core.patch into a folder D
// (the awk line of ci.yml), then
//   g++ -std=c++17 -Wall -Wextra -Werror -I $d mapeditor/tools/spawngroup_core_test.cpp -o $d/t && $d/t
#include "cindersspawngroup.h"

#include <algorithm>
#include <cstdio>
#include <random>
#include <string>
#include <vector>

namespace G = cinders_spawngroup;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

static G::Creature mon(int x, int y, int z = 7, bool sel = true, int time = 60, const char *name = "Rat")
{
    G::Creature c;
    c.x = x;
    c.y = y;
    c.z = z;
    c.name = name;
    c.spawntime = time;
    c.inSelection = sel;
    return c;
}

static G::Spawn sp(int x, int y, int r, bool chosen = true, int z = 7, bool locked = false)
{
    G::Spawn s;
    s.x = x;
    s.y = y;
    s.z = z;
    s.radius = r;
    s.chosen = chosen;
    s.locked = locked;
    return s;
}

// every creature that a spawn held before is held after
static bool allCovered(const std::vector<G::Spawn> &spawns, const std::vector<G::Creature> &cs, const G::Plan &p, bool orphansToo)
{
    const std::vector<G::Square> now = G::after(spawns, p);
    for (const G::Creature &c : cs) {
        bool before = false, after = false;
        for (const G::Spawn &s : spawns) before = before || G::covers(s, c.x, c.y, c.z);
        for (const G::Square &s : now) after = after || G::covers(s, c.x, c.y, c.z);
        if ((before || (orphansToo && c.inSelection)) && !after) return false;
    }
    return true;
}

int main()
{
    // six small spawns of one creature each, inside 20 x 20: one spawn
    {
        std::vector<G::Spawn> s = {sp(100, 100, 1), sp(108, 103, 1), sp(115, 100, 2), sp(102, 115, 1), sp(110, 112, 1), sp(118, 118, 1)};
        std::vector<G::Creature> c = {mon(100, 100), mon(108, 104, 7, true, 120), mon(116, 101), mon(102, 116), mon(110, 112), mon(119, 118)};
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.changes, "fragmented spawns merge");
        CHECK(p.spawnsBefore == 6 && p.spawnsAfter == 1, "6 -> 1: " + std::to_string(p.spawnsAfter));
        CHECK(p.creatures == 6 && p.orphans == 0, "six creatures");
        CHECK(p.add.size() == 1 && p.add[0].radius <= 12 && p.add[0].radius >= 9, "one square of radius 10: " +
              std::to_string(p.add.empty() ? 0 : p.add[0].radius));
        CHECK(p.remove.size() == 6, "the six old ones cleared");
        CHECK(allCovered(s, c, p, false), "every creature covered");
        const std::string en = G::report(p, false), pt = G::report(p, true);
        CHECK(en.find("before 6 spawns, after 1") != std::string::npos, en);
        CHECK(pt.find("antes 6 spawns, depois 1") != std::string::npos, pt);
    }

    // spread over 60 tiles: several squares, each at most 25 x 25
    {
        std::vector<G::Spawn> s;
        std::vector<G::Creature> c;
        for (int i = 0; i < 20; ++i) {
            s.push_back(sp(200 + i * 3, 300 + (i % 4) * 2, 1));
            c.push_back(mon(200 + i * 3, 300 + (i % 4) * 2));
        }
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.changes && p.spawnsAfter == 3, "60 wide: three squares, " + std::to_string(p.spawnsAfter));
        for (const G::Square &q : p.add) CHECK(q.radius <= 12, "radius at most 12");
        CHECK(allCovered(s, c, p, false), "covered when spread");
        G::Options small;
        small.maxRadius = 3;
        const G::Plan q = G::plan(s, c, small);
        CHECK(q.largest <= 3 && q.spawnsAfter < 20 && allCovered(s, c, q, false), "a smaller limit: " + std::to_string(q.spawnsAfter));
        G::Options huge;
        huge.maxRadius = 99;
        CHECK(G::plan(s, c, huge).largest <= 12, "the limit is clamped to 12");
    }

    // already the fewest: nothing changes
    {
        std::vector<G::Spawn> s = {sp(10, 10, 3), sp(60, 60, 2)};
        std::vector<G::Creature> c = {mon(9, 9), mon(12, 11), mon(60, 61)};
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(!p.changes && p.remove.empty() && p.add.empty(), "two far spawns stay");
        CHECK(G::report(p, false).find("already the fewest") != std::string::npos, G::report(p, false));
        CHECK(G::report(p, true).find("menor número") != std::string::npos, "pt-BR fewest");
    }

    // a spawn outside the selection keeps its creatures; a locked spawn of the selection stays
    {
        std::vector<G::Spawn> s = {sp(50, 50, 2), sp(53, 50, 1), sp(52, 52, 3, false), sp(56, 56, 1, true, 7, true), sp(58, 50, 1)};
        std::vector<G::Creature> c = {mon(50, 50), mon(53, 51), mon(52, 54), mon(56, 56), mon(58, 50)};
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.lockedKept == 1, "one locked spawn kept");
        CHECK(p.spawnsBefore == 3 && p.spawnsAfter == 1, "three taken, one after: " + std::to_string(p.spawnsAfter));
        // 50,50 and 53,51 are in the kept spawn 52,52 r3: only 58,50 is covered again
        CHECK(p.creatures == 1, "creatures of a kept spawn are left: " + std::to_string(p.creatures));
        for (const G::Square &r : p.remove) CHECK(!(r.x == 52 && r.y == 52) && !(r.x == 56 && r.y == 56), "kept spawns never removed");
        CHECK(allCovered(s, c, p, false), "covered with kept spawns");
        CHECK(G::report(p, false).find("1 locked spawns left alone") != std::string::npos, G::report(p, false));
    }

    // orphans: adopted when they are in the selection and the option is on
    {
        std::vector<G::Spawn> s = {sp(30, 30, 1)};
        std::vector<G::Creature> c = {mon(30, 30), mon(34, 33), mon(40, 40, 7, false)};
        G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.changes && p.orphans == 1 && p.creatures == 2 && p.spawnsAfter == 1, "one orphan adopted");
        CHECK(allCovered(s, c, p, false), "orphan held");
        bool outside = false;
        for (const G::Square &q : G::after(s, p)) outside = outside || G::covers(q, 40, 40, 7);
        CHECK(!outside, "a creature outside the selection is not adopted");
        G::Options no;
        no.adoptOrphans = false;
        p = G::plan(s, c, no);
        CHECK(!p.changes && p.orphans == 0, "no adoption when off");
        // only orphans, no spawn at all
        p = G::plan({}, {mon(5, 5), mon(7, 6)}, G::Options());
        CHECK(p.changes && p.spawnsBefore == 0 && p.spawnsAfter == 1 && p.orphans == 2, "orphans alone get one spawn");
        CHECK(G::report(G::plan({}, {}, G::Options()), true).find("nenhuma criatura") != std::string::npos, "nothing, pt-BR");
    }

    // floors apart
    {
        std::vector<G::Spawn> s = {sp(10, 10, 1, true, 7), sp(12, 10, 1, true, 7), sp(10, 10, 1, true, 6), sp(12, 10, 1, true, 6)};
        std::vector<G::Creature> c = {mon(10, 10, 7), mon(12, 10, 7), mon(10, 10, 6), mon(12, 10, 6)};
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.spawnsAfter == 2, "one spawn a floor");
        bool f6 = false, f7 = false;
        for (const G::Square &q : p.add) {
            f6 = f6 || q.z == 6;
            f7 = f7 || q.z == 7;
        }
        CHECK(f6 && f7, "both floors");
        CHECK(allCovered(s, c, p, false), "floors covered");
    }

    // a centre that would be locked moves; a centre on a missing tile is avoided when it can be
    {
        std::vector<G::Spawn> s = {sp(20, 20, 1), sp(24, 20, 1)};
        std::vector<G::Creature> c = {mon(20, 20), mon(24, 20)};
        auto locked = [](int x, int y, int) { return x == 22 && y == 20; };
        const G::Plan p = G::plan(s, c, G::Options(), locked);
        CHECK(p.add.size() == 1 && !(p.add[0].x == 22 && p.add[0].y == 20), "not on the locked tile");
        CHECK(allCovered(s, c, p, false), "covered round a lock");
        auto exists = [](int x, int, int) { return x != 22; };
        const G::Plan q = G::plan(s, c, G::Options(), G::Pred(), exists);
        CHECK(q.add.size() == 1 && q.add[0].x != 22, "a tile that exists");
        CHECK(q.add[0].radius == 3, "a tile that exists at the same radius: " + std::to_string(q.add[0].radius));
        // nothing free at all: no change
        auto all = [](int, int, int) { return true; };
        CHECK(!G::plan(s, c, G::Options(), all).changes, "every centre locked: no change");
    }

    // the same spawn already right is neither removed nor added
    {
        std::vector<G::Spawn> s = {sp(40, 40, 2), sp(41, 41, 1)};
        std::vector<G::Creature> c = {mon(39, 39), mon(41, 41)};
        const G::Plan p = G::plan(s, c, G::Options());
        CHECK(p.changes && p.spawnsAfter == 1, "two to one");
        for (const G::Square &q : p.add)
            for (const G::Square &r : p.remove) CHECK(!(q.x == r.x && q.y == r.y), "no clear and set of one centre");
        CHECK(allCovered(s, c, p, false), "covered");
    }

    // the order of the input never changes the plan; random maps keep every creature
    {
        std::mt19937 rng(938);
        for (int round = 0; round < 60; ++round) {
            std::vector<G::Spawn> s;
            std::vector<G::Creature> c;
            const int n = 5 + static_cast<int>(rng() % 30);
            for (int i = 0; i < n; ++i) {
                const int x = 1000 + static_cast<int>(rng() % 70), y = 1000 + static_cast<int>(rng() % 70);
                const int z = 6 + static_cast<int>(rng() % 2);
                s.push_back(sp(x, y, 1 + static_cast<int>(rng() % 3), rng() % 5 != 0, z));
                c.push_back(mon(x, y, z, true, 30 + i));
                if (rng() % 2) c.push_back(mon(x + 1, y, z, true, 90));
            }
            for (int i = 0; i < 4; ++i) c.push_back(mon(1000 + static_cast<int>(rng() % 70), 1000 + static_cast<int>(rng() % 70), 7, rng() % 2 != 0));
            const G::Plan p = G::plan(s, c, G::Options());
            CHECK(allCovered(s, c, p, true), "random: every creature covered, round " + std::to_string(round));
            if (p.changes) CHECK(p.spawnsAfter < p.spawnsBefore || p.orphans > 0, "random: changes only for fewer spawns or orphans");
            for (const G::Square &q : p.add) CHECK(q.radius >= 1 && q.radius <= 12, "random: radius bound");
            std::vector<G::Spawn> s2 = s;
            std::vector<G::Creature> c2 = c;
            std::shuffle(s2.begin(), s2.end(), rng);
            std::shuffle(c2.begin(), c2.end(), rng);
            const G::Plan p2 = G::plan(s2, c2, G::Options());
            CHECK(p2.add == p.add && p2.remove == p.remove && p2.spawnsAfter == p.spawnsAfter, "random: order free");
        }
    }

    // auto first spawn
    {
        std::vector<G::Centre> cs = {{100, 100, 2}, {120, 100, 3}};
        G::Decision d = G::firstSpawn(cs, 101, 99, 12);
        CHECK(d.action == G::Action::Reuse && d.x == 100 && d.radius == 2, "inside: reuse");
        d = G::firstSpawn(cs, 105, 100, 12);
        CHECK(d.action == G::Action::Grow && d.x == 100 && d.radius == 5, "nearest grows: 100 needs 5 (+3), 120 needs 15");
        d = G::firstSpawn(cs, 110, 100, 12);
        CHECK(d.action == G::Action::Grow && d.x == 120 && d.radius == 10, "the smaller growth wins: 120 (+7) over 100 (+8)");
        d = G::firstSpawn(cs, 160, 160, 12);
        CHECK(d.action == G::Action::New && d.x == 160 && d.y == 160 && d.radius == 1, "too far: a new spawn");
        d = G::firstSpawn(cs, 105, 100, 4);
        CHECK(d.action == G::Action::New, "over the limit: new");
        d = G::firstSpawn(cs, 105, 100, 12, [](int x, int) { return x == 100; });
        CHECK(d.action == G::Action::New, "the locked centre is not grown, the other is too far");
        d = G::firstSpawn({{10, 10, 1}, {20, 10, 1}}, 15, 10, 12);
        CHECK(d.action == G::Action::Grow && d.x == 10, "a tie: the lower x");
        d = G::firstSpawn({}, 3, 4, 12);
        CHECK(d.action == G::Action::New && d.x == 3 && d.y == 4, "no spawn on the floor");
        d = G::firstSpawn(cs, 105, 100, 99);
        CHECK(d.action == G::Action::Grow, "a limit over 12 is clamped");
        d = G::firstSpawn(cs, 115, 100, 40);
        CHECK(d.action == G::Action::Grow && d.x == 120 && d.radius == 5, "nearest by growth");
    }

    // words
    CHECK(G::word("title", false) == "Group nearby spawns" && G::word("title", true) == "Agrupar spawns próximos", "title");
    CHECK(G::fill(G::word("grown", true), {4, 5, 6}) == "Spawn em 4, 5 cresceu para raio 6.", "grown pt-BR");
    CHECK(G::fill(G::word("autoOn", false), {12}).find("radius up to 12") != std::string::npos, "auto on");
    CHECK(G::word("unknown_key", false) == "unknown_key", "unknown key");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("spawn group core: ok\n");
    return 0;
}
