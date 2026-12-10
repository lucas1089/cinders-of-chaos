// Test of the hunt presets core (O959 #23, patch 0330): editor/core/cindershuntpreset.h (with cindersjson.h of 0040).
#include "cindershuntpreset.h"

#include <cstdio>
#include <cstdlib>
#include <string>

namespace hp = cinders_huntpreset;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

// a 20 x 10 hunt: 150 grass floor, 30 dirt, 20 wall tiles; 20 bushes, 10 stones; 6 wolves, 2 bears; 2 spawns
static std::vector<hp::Tile> sample()
{
    std::vector<hp::Tile> v;
    for (int i = 0; i < 200; ++i) {
        hp::Tile t;
        if (i < 150) {
            t.ground = 4526;
            t.groundName = "grass";
            t.walkable = true;
        } else if (i < 180) {
            t.ground = 103;
            t.groundName = "dirt";
            t.walkable = true;
        } else {
            t.ground = 919;
            t.groundName = "mountain";
            t.wall = true;
        }
        if (i < 20) t.decor.push_back(2767);
        if (i >= 20 && i < 30) t.decor.push_back(1770);
        if (i % 25 == 0 && i < 150) t.creature = "Wolf"; // 0 25 50 75 100 125
        if (i == 160 || i == 170) t.creature = "Bear";
        if (i == 0) t.spawnRadius = 3;
        if (i == 160) t.spawnRadius = 5;
        v.push_back(t);
    }
    return v;
}

int main()
{
    // biomes by ground words
    CHECK(hp::biomeOf("lava") == "lava");
    CHECK(hp::biomeOf("ash floor") == "lava");
    CHECK(hp::biomeOf("snowy ground") == "");
    CHECK(hp::biomeOf("snow") == "snow");
    CHECK(hp::biomeOf("cobblestone") == "city");
    CHECK(hp::biomeOf("grass") == "forest");
    CHECK(hp::biomeOf("tasty grassland") == "");

    // learning
    hp::Preset p;
    std::string err;
    CHECK(hp::learn(sample(), p, &err));
    CHECK(p.tiles == 200 && p.walkable == 180);
    CHECK(p.walkableShare == 0.9 && p.wallShare == 0.1);
    CHECK(p.grounds.size() == 3 && p.grounds[0].id == 4526 && p.grounds[0].share == 0.75);
    CHECK(p.decor.size() == 2 && p.decor[0].id == 2767);
    CHECK(p.monsters.size() == 2 && p.monsters[0].name == "Wolf");
    CHECK(p.monstersPer100 == hp::round4(8.0 / 1.8));
    CHECK(p.spawnsPer100 == hp::round4(2.0 / 1.8));
    CHECK(p.meanRadius == 4.0);
    CHECK(p.biome == "forest"); // 150 of 200 grounds are forest words
    // too small a selection
    {
        std::vector<hp::Tile> few(30);
        for (auto &t : few) t.walkable = true;
        hp::Preset q;
        CHECK(!hp::learn(few, q, &err));
        CHECK(err.find("at least 40") != std::string::npos);
    }
    // a selection with no ground word of a third is mixed
    {
        std::vector<hp::Tile> v = sample();
        for (size_t i = 0; i < v.size(); ++i) v[i].groundName = i < 50 ? "grass" : "glowing thing";
        hp::Preset q;
        CHECK(hp::learn(v, q));
        CHECK(q.biome == "mixed");
    }

    // names and files
    CHECK(hp::cleanName("  Ash <Wolves> / 2 ") == "Ash Wolves  2");
    CHECK(hp::fileName("Ash Wolves  2") == "ash_wolves_2.json");
    CHECK(hp::fileName("///") == "preset.json");
    CHECK(hp::cleanName(std::string(100, 'a')).size() == hp::kMaxName);
    {
        // a cut never leaves half of a UTF-8 letter
        std::string s(hp::kMaxName - 1, 'a');
        s += "\xC3\xA7\xC3\xA7";
        const std::string c = hp::cleanName(s);
        CHECK(c.size() == hp::kMaxName - 1);
    }

    // JSON round trip
    p.name = "Wolf Meadow";
    p.source = "reference.otbm";
    p.conceptName = "meadow";
    {
        const std::string text = hp::toJson(p);
        hp::Preset q;
        CHECK(hp::fromJson(text, q, &err));
        CHECK(q.name == p.name && q.source == p.source && q.conceptName == p.conceptName && q.biome == p.biome);
        CHECK(q.grounds.size() == p.grounds.size() && q.grounds[0].id == 4526 && q.grounds[0].share == 0.75);
        CHECK(q.monsters.size() == 2 && q.monsters[1].name == "Bear");
        CHECK(q.walkable == 180 && q.meanRadius == 4.0);
        CHECK(text.find("\"x\"") == std::string::npos); // no position is stored
    }
    // refusals and clamps
    {
        hp::Preset q;
        CHECK(!hp::fromJson("{\"kind\":\"other\"}", q, &err));
        CHECK(!hp::fromJson("{\"kind\":\"hunt_preset\",\"name\":\"x\",\"grounds\":[]}", q, &err));
        CHECK(err == "a preset with no ground");
        CHECK(!hp::fromJson("{\"kind\":\"hunt_preset\",\"name\":\"\",\"grounds\":[[1,1]]}", q, &err));
        CHECK(!hp::fromJson("not json", q, &err));
        CHECK(hp::fromJson("{\"kind\":\"hunt_preset\",\"name\":\"x\",\"biome\":\"moon\",\"wall_share\":7,"
                           "\"monsters_per100\":-3,\"grounds\":[[1,2],[0,1],[2.5,1],[70000,1],\"x\",[3,0.5]],"
                           "\"monsters\":[{\"name\":\"\"},{\"name\":\"Rat\",\"per100\":500}]}",
                           q, &err));
        CHECK(q.biome == "mixed" && q.wallShare == 1 && q.monstersPer100 == 0);
        CHECK(q.grounds.size() == 2 && q.grounds[0].share == 1 && q.grounds[1].id == 3);
        CHECK(q.monsters.size() == 1 && q.monsters[0].per100 == hp::kMaxDensity);
    }
    // packs: names made unique, bad entries counted
    {
        std::vector<hp::Preset> list = {p, p};
        std::string text = hp::packToJson(list);
        const size_t at = text.rfind("]\n}");
        text.insert(at, ", {\"kind\": \"hunt_preset\"}");
        long skipped = 0;
        const std::vector<hp::Preset> back = hp::packFromJson(text, &skipped, &err);
        CHECK(back.size() == 2);
        CHECK(skipped == 1);
        CHECK(back[1].name == "Wolf Meadow 2");
        CHECK(hp::packFromJson("{\"kind\":\"hunt_preset\"}", nullptr, &err).empty());
    }

    // Generate here options
    {
        const hp::GenerateOptions g = hp::generateOptions(p);
        CHECK(g.biome == "forest");
        CHECK(g.density == 44); // 4.44 monsters a 100 tiles
        CHECK(g.decorDensity == std::clamp(int(std::lround(p.decorPer100 * 5)), 0, 100));
        CHECK(g.wallPercent == 10);
        CHECK(g.monsters.size() == 2 && g.monsters[0].second == 75 && g.monsters[1].second == 25);
        CHECK(g.grounds[0].first == 4526 && g.grounds[0].second == 75);
        CHECK(hp::weight(0) == 1 && hp::weight(2) == 100);
    }
    CHECK(hp::listLine(p, false) == "Wolf Meadow \xC2\xB7 forest \xC2\xB7 2 monsters \xC2\xB7 4.4 a 100 tiles");
    CHECK(hp::listLine(p, true) == "Wolf Meadow \xC2\xB7 forest \xC2\xB7 2 monstros \xC2\xB7 4,4 a cada 100 tiles");
    for (const auto &kv : hp::texts()) CHECK(hp::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
    std::printf("huntpreset core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
