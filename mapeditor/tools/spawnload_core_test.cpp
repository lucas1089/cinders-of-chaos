// Test of the spawn file loader core (O959 #52, patch 0330): editor/core/cindersspawnload.h.
#include "cindersspawnload.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>
#include <tuple>

namespace sl = cinders_spawnload;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

static const char *kFile = R"(<?xml version="1.0" encoding="UTF-8"?>
<!-- a test file; <spawn> in a comment is not read -->
<spawns>
  <spawn centerx="100" centery="200" centerz="7" radius="3">
    <monster name="Ash Wolf" x="0" y="0" z="7" spawntime="60" direction="1"/>
    <monster name='Ash Wolf' x="1" y="-1" spawntime="90"/>
    <monster name="Ember &amp; Bone" x="2" y="2" z="7"/>
    <npc name="Old Hamm" x="-1" y="0" z="7"/>
    <monster name="" x="0" y="1" z="7"/>
    <monster name="Bad X" x="abc" y="1" z="7"/>
  </spawn>
  <spawn centerx="300" centery="300" centerz="7" radius="2">
    <monster name="Rat" x="0" y="0" z="7"/>
    <monster name="Rat" x="0" y="0" z="7"/>
  </spawn>
  <spawn centerx="nope" centery="1" centerz="7" radius="2"/>
  <monster name="Lost" x="0" y="0" z="7"/>
</spawns>)";

int main()
{
    // parse
    const sl::File f = sl::parse(kFile);
    CHECK(f.ok);
    CHECK(f.spawns.size() == 2);
    CHECK(f.skipped == 4); // empty name, bad x, the bad spawn, the monster outside a spawn
    CHECK(f.spawns[0].x == 100 && f.spawns[0].y == 200 && f.spawns[0].z == 7 && f.spawns[0].radius == 3);
    CHECK(f.spawns[0].creatures.size() == 4);
    CHECK(f.spawns[0].creatures[0].direction == 1 && f.spawns[0].creatures[0].spawnTime == 60);
    CHECK(f.spawns[0].creatures[1].z == 7 && f.spawns[0].creatures[1].dy == -1 && f.spawns[0].creatures[1].spawnTime == 90);
    CHECK(f.spawns[0].creatures[2].name == "Ember & Bone");
    CHECK(f.spawns[0].creatures[3].npc && f.spawns[0].creatures[3].name == "Old Hamm");
    // a file with no <spawns> fails, a tag that never closes fails
    CHECK(!sl::parse("<monsters></monsters>").ok);
    CHECK(!sl::parse("<spawns><spawn centerx=\"1\"").ok);
    CHECK(sl::parse("<spawns/>").ok);
    // entities
    {
        std::string s = "a&lt;b&gt;&quot;&apos;&#65;&#x42;&amp;";
        sl::detail::decodeEntities(s);
        CHECK(s == "a<b>\"'AB&");
    }

    // plan on an empty map that knows every name
    std::set<std::tuple<int, int, int>> mapCreatures = {{301, 300, 7}};
    sl::MapView m;
    m.occupied = [&](int x, int y, int z) { return mapCreatures.count({x, y, z}) > 0; };
    m.hasGround = [](int x, int, int) { return x != 102; };
    m.locked = [](int, int y, int) { return y == 9999; };
    m.spawnRadius = [](int x, int y, int z) { return (x == 300 && y == 300 && z == 7) ? 5 : 0; };
    m.known = [](const std::string &n, bool npc) { return npc || n != "Ember & Bone"; };
    {
        const sl::Plan p = sl::plan(f, m, sl::Options{});
        CHECK(p.read == 6);
        // Ash Wolf x2 and Old Hamm in the first spawn; Rat once in the second
        CHECK(p.creatures.size() == 4);
        CHECK(p.refusedBy[int(sl::Why::NoGround)] == 1); // Ember & Bone at x 102
        CHECK(p.refusedBy[int(sl::Why::DuplicateInFile)] == 1);
        CHECK(p.refused() == 2);
        CHECK(p.spawns.size() == 2);
        CHECK(p.spawnsJoined == 1);
        CHECK(p.spawns[1].joins && p.spawns[1].radius == 5);
        CHECK(p.listed.size() == 2);
        CHECK(p.creatures[1].x == 101 && p.creatures[1].y == 199);
        const std::string en = sl::summary(p, f, false);
        CHECK(en.find("placed 4 in 2 spawns") != std::string::npos);
        CHECK(en.find("1 joined spawns of the map") != std::string::npos);
        CHECK(en.find("Refused 2:") != std::string::npos);
        CHECK(en.find("4 entries with bad fields skipped") != std::string::npos);
        const std::string pt = sl::summary(p, f, true);
        CHECK(pt.find("colocadas 4 em 2 spawns") != std::string::npos);
    }
    // a creature of the map on the tile refuses; NPCs left out; unknown names refused and then kept
    {
        sl::Options o;
        o.dx = 1; // the wolf at 100,200 moves to 101,200; the second Rat spawn moves to 301,300 where a creature stands
        o.npcs = false;
        const sl::Plan p = sl::plan(f, m, o);
        CHECK(p.refusedBy[int(sl::Why::NpcOff)] == 1);
        CHECK(p.refusedBy[int(sl::Why::Occupied)] == 2); // the map's creature is checked before the file's own
        CHECK(p.refusedBy[int(sl::Why::DuplicateInFile)] == 0);
        CHECK(p.refusedBy[int(sl::Why::Unknown)] == 1); // Ember & Bone now at 103 has ground
        CHECK(p.spawnsDropped == 1); // the second spawn has no creature left
        o.keepUnknown = true;
        const sl::Plan q = sl::plan(f, m, o);
        CHECK(q.refusedBy[int(sl::Why::Unknown)] == 0);
        CHECK(q.creatures.size() == p.creatures.size() + 1);
    }
    // off the map and locked
    {
        sl::Options o;
        o.dx = -200;
        const sl::Plan p = sl::plan(f, m, o);
        CHECK(p.refusedBy[int(sl::Why::OffMap)] == 4);
        o.dx = 0;
        o.dy = 9999 - 200;
        const sl::Plan q = sl::plan(f, m, o);
        CHECK(q.refusedBy[int(sl::Why::Locked)] >= 1);
        o.dy = 0;
        o.dz = 9;
        const sl::Plan r = sl::plan(f, m, o);
        CHECK(r.creatures.empty() && r.spawns.empty());
    }
    // with no callbacks every entry goes on (the map is not asked)
    {
        const sl::Plan p = sl::plan(f, sl::MapView{}, sl::Options{});
        CHECK(p.creatures.size() == 5);
        CHECK(p.refusedBy[int(sl::Why::DuplicateInFile)] == 1);
    }
    // the refusal list stops at kListed, the counts do not
    {
        std::string big = "<spawns><spawn centerx=\"10\" centery=\"10\" centerz=\"7\" radius=\"1\">";
        for (int i = 0; i < 40; ++i) big += "<monster name=\"Rat\" x=\"0\" y=\"0\"/>";
        big += "</spawn></spawns>";
        const sl::File g = sl::parse(big);
        CHECK(g.ok && g.spawns[0].creatures.size() == 40);
        const sl::Plan p = sl::plan(g, sl::MapView{}, sl::Options{});
        CHECK(p.creatures.size() == 1);
        CHECK(p.refusedBy[int(sl::Why::DuplicateInFile)] == 39);
        CHECK(p.listed.size() == sl::kListed);
    }
    // words
    for (int i = 0; i < sl::kWhys; ++i) {
        CHECK(std::string(sl::whyLabel(static_cast<sl::Why>(i)).en).size() > 0);
        CHECK(std::string(sl::whyLabel(static_cast<sl::Why>(i)).pt).size() > 0);
    }
    {
        std::set<std::string> keys;
        for (const auto &kv : sl::texts()) {
            CHECK(keys.insert(kv.first).second);
            CHECK(std::string(kv.second.en).size() > 0 && std::string(kv.second.pt).size() > 0);
        }
        CHECK(sl::text("nope", false) == "nope");
    }
    std::printf("spawnload core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
