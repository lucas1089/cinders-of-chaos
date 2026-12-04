// Test of the bulk spawn edit core of the map editor: cindersspawnedit.h, cut from
// mapeditor/patches/0056-bulk-spawn-edit.patch. Synthetic spawns and creatures only. Run from the repository root.

#include "cindersspawnedit.h"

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

namespace S = cinders_spawnedit;

static S::Creature mk(int x, const std::string &name, int time, bool npc = false)
{
    S::Creature c;
    c.x = x;
    c.y = 10;
    c.z = 7;
    c.name = name;
    c.spawntime = time;
    c.npc = npc;
    return c;
}

int main()
{
    const std::vector<S::Spawn> spawns{{100, 100, 7, 3}, {120, 100, 7, 5}, {140, 100, 6, 0}, {160, 100, 7, 15}};
    const std::vector<S::Creature> creatures{mk(1, "Dragon", 60),     mk(2, "dragon", 90),     mk(3, "Demon", 60),
                                             mk(4, "Ash Wight", 120), mk(5, "Captain Orm", 30, true), mk(6, "", 60)};

    // clamps
    CHECK(S::clampRadius(0) == 1 && S::clampRadius(11) == 10 && S::clampRadius(4) == 4, "radius clamp 1-10");
    CHECK(S::clampTime(0) == 1 && S::clampTime(5000) == 3600 && S::clampTime(61) == 61, "time clamp 1-3600");

    // the monster list: monsters only, one per name without regard to case (first spelling), sorted
    const std::vector<std::string> names = S::monsterNames(creatures);
    CHECK(names.size() == 3, "three monster names (NPC and empty left out, Dragon once)");
    CHECK(names.size() == 3 && names[0] == "Ash Wight" && names[1] == "Demon" && names[2] == "Dragon", "sorted names");

    // nothing asked: nothing changes, the counts are what the selection holds
    S::Plan none = S::plan(spawns, creatures, S::Request{});
    CHECK(none.spawns.empty() && none.creatures.empty(), "no request, no change");
    CHECK(none.spawnsSeen == 3, "three spawns (radius 0 is no spawn)");
    CHECK(none.creaturesSeen == 4, "four monsters (NPC and empty left out)");
    CHECK(S::statusLine(none) == "0 spawns, 0 creatures changed", "status line of nothing");

    // radius 5 to all, respawn 90 to all
    S::Request all;
    all.radius = 5;
    all.spawntime = 90;
    S::Plan p = S::plan(spawns, creatures, all);
    CHECK(p.spawns.size() == 2, "two spawns change (the one of radius 5 stays)");
    CHECK(p.spawns.size() == 2 && p.spawns[0].x == 100 && p.spawns[0].from == 3 && p.spawns[0].to == 5, "3 -> 5");
    CHECK(p.spawns.size() == 2 && p.spawns[1].x == 160 && p.spawns[1].from == 15 && p.spawns[1].to == 5,
          "15 -> 5 (an old radius above 10 is brought down too)");
    CHECK(p.creatures.size() == 3, "three monsters change (the dragon at 90 stays, the NPC is never touched)");
    for (const S::Change &c : p.creatures) CHECK(c.to == 90 && c.from != 90, "every change goes to 90");
    CHECK(S::statusLine(p) == "2 spawns, 3 creatures changed", "status line");

    // one monster only, any case; the radius still goes to every spawn
    S::Request dragon;
    dragon.radius = 4;
    dragon.spawntime = 30;
    dragon.monster = "DRAGON";
    S::Plan d = S::plan(spawns, creatures, dragon);
    CHECK(d.creaturesSeen == 2, "both dragons taken by the filter");
    CHECK(d.creatures.size() == 2, "both dragons change");
    CHECK(d.spawns.size() == 3, "the filter does not narrow the radius");
    CHECK(S::statusLine(1, 1) == "1 spawn, 1 creature changed", "singular");

    // out of range values are clamped, keep (0) leaves that part alone
    S::Request big;
    big.radius = 99;
    S::Plan b = S::plan(spawns, creatures, big);
    CHECK(b.creatures.empty(), "time kept");
    CHECK(b.spawns.size() == 3, "radius 99 becomes 10: three spawns change");
    for (const S::Change &c : b.spawns) CHECK(c.to == 10, "clamped to 10");
    S::Request neg;
    neg.spawntime = -5;
    S::Plan n = S::plan(spawns, creatures, neg);
    CHECK(n.spawns.empty(), "radius kept");
    for (const S::Change &c : n.creatures) CHECK(c.to == 1, "a negative time is clamped to 1");

    // an unknown monster takes nothing
    S::Request ghost;
    ghost.spawntime = 10;
    ghost.monster = "Ghost";
    CHECK(S::plan(spawns, creatures, ghost).creatures.empty(), "unknown name, no creature");
    CHECK(S::plan(spawns, creatures, ghost).creaturesSeen == 0, "unknown name, none seen");

    // an NPC's name as the filter still changes nothing
    S::Request npc;
    npc.spawntime = 10;
    npc.monster = "Captain Orm";
    CHECK(S::plan(spawns, creatures, npc).creatures.empty(), "an NPC is never changed");

    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("spawnedit core: all checks passed\n");
    return 0;
}
