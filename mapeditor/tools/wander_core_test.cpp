// Test of the live monsters of the in-game preview: cinderswander.h (patch 0176, O884). Monsters in a room with a
// pillar: they walk, stay inside the radius, never stand on a blocked tile, on each other or on the walker, take the
// step time of their speed, draw between tiles while stepping, go home on reset, the bar colours of the client, the
// same seed walks the same way.

#include "cinderswander.h"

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

namespace W = cinders_wander;

static bool walkable(int x, int y, int z)
{
    if (z != 7 || x < 0 || y < 0 || x >= 20 || y >= 20) return false;
    return !(x >= 8 && x <= 9 && y >= 8 && y <= 9); // a pillar
}

static W::World room(uint32_t seed)
{
    W::World w(walkable, seed);
    w.add("Demon", 5, 5, 7, 3, 280);
    w.add("Demon", 6, 5, 7, 3, 280);
    w.add("Fire Elemental", 10, 10, 7, 2, 0);
    w.add("Hellfire Fighter", 12, 4, 7, 4, 190);
    return w;
}

int main()
{
    CHECK(W::stepMsOf(150) == 1000 && W::stepMsOf(0) == 681 && W::stepMsOf(5) == 2000 && W::stepMsOf(5000) == 200, "step times");
    W::World w = room(3);
    std::vector<std::pair<int, int>> start;
    for (const auto &m : w.monsters()) start.push_back({m.x, m.y});
    int steps = 0;
    bool between = false;
    for (int t = 0; t < 600; ++t) {
        steps += w.tick(50, 7, 5, 7);
        std::set<std::pair<int, int>> seen;
        for (const auto &m : w.monsters()) {
            CHECK(walkable(m.x, m.y, m.z), "never on a blocked tile");
            CHECK(std::max(std::abs(m.x - m.homeX), std::abs(m.y - m.homeY)) <= m.radius, "inside the radius");
            CHECK(!(m.x == 7 && m.y == 5), "never on the walker");
            CHECK(seen.insert({m.x, m.y}).second, "never two on a tile");
            const auto at = W::World::drawAt(m);
            if (m.moving && m.elapsed > 0) between = between || (at.first != m.x || at.second != m.y);
        }
    }
    CHECK(steps > 20, "they walk (" + std::to_string(steps) + " steps)");
    CHECK(between, "drawn between tiles while stepping");
    bool moved = false;
    for (size_t i = 0; i < start.size(); ++i) moved = moved || start[i] != std::make_pair(w.monsters()[i].x, w.monsters()[i].y);
    CHECK(moved, "somewhere else now");
    CHECK(w.monsters()[0].stepMs == 535 && w.monsters()[2].stepMs == 681, "step time from the speed");
    w.reset();
    for (size_t i = 0; i < start.size(); ++i)
        CHECK(start[i] == std::make_pair(w.monsters()[i].x, w.monsters()[i].y) && !w.monsters()[i].moving, "home on reset");

    W::World a = room(9), b = room(9);
    for (int t = 0; t < 200; ++t) {
        a.tick(70, 0, 0, 7);
        b.tick(70, 0, 0, 7);
    }
    bool same = true;
    for (size_t i = 0; i < a.monsters().size(); ++i)
        same = same && a.monsters()[i].x == b.monsters()[i].x && a.monsters()[i].y == b.monsters()[i].y;
    CHECK(same, "same seed, same walk");
    // one big tick equals many small ones
    W::World c = room(9), d = room(9);
    c.tick(7000, 0, 0, 7);
    for (int t = 0; t < 140; ++t) d.tick(50, 0, 0, 7);
    bool sameTicks = true;
    for (size_t i = 0; i < c.monsters().size(); ++i)
        sameTicks = sameTicks && c.monsters()[i].x == d.monsters()[i].x && c.monsters()[i].y == d.monsters()[i].y;
    CHECK(sameTicks, "the walk does not hang on the tick size");

    CHECK(W::barColour(100, 100) == 0x00c000u && W::barColour(70, 100) == 0x60c060u && W::barColour(40, 100) == 0xc0c000u
              && W::barColour(10, 100) == 0xc03030u && W::barColour(4, 100) == 0xc00000u && W::barColour(1, 100) == 0x600000u,
          "bar colours");
    CHECK(std::string(W::menuLabel().pt) == "Monstros vivos", "label pt-BR");
    // the walk phase (O884 follow-up): 0 standing, a new phase every 8 pixels of a step
    W::Monster m;
    m.stepMs = 400;
    CHECK(W::walkPhase(m, 8) == 0, "standing: phase 0");
    m.moving = true;
    m.elapsed = 0;
    CHECK(W::walkPhase(m, 8) == 1, "a step starts on phase 1");
    m.elapsed = 100;
    CHECK(W::walkPhase(m, 8) == 2, "8 pixels on: phase 2");
    m.elapsed = 399;
    CHECK(W::walkPhase(m, 2) == 2 && W::walkPhase(m, 0) == 0, "phases wrap; an outfit without walk phases stands");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("wander core: all checks passed\n");
    return 0;
}
