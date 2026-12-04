// Test of the map statistics core of the map editor: cindersmapstats.h (with cindersjson.h and cinderstilecore.h of
// patch 0040). A synthetic tile stream: totals, top lists in order, densities per floor and zone, houses, spawns,
// unnamed items, the report in both languages and the CSV.

#include "cindersmapstats.h"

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

namespace M = cinders_mapstats;

static const int GRASS = 100, DIRT = 200, WATER = 300, TREE = 500, STONE = 510, TORCH = 520, ODD = 999;

static M::Options options()
{
    M::Options o;
    o.top = 2;
    o.names = {{GRASS, "grass"}, {DIRT, "dirt"}, {WATER, "water"}, {TREE, "tree"}, {STONE, "stone"}, {TORCH, "torch"}};
    o.levels = {{"Ash Wolf", 120}, {"Cinder Imp", 300}};
    o.zones = {{"Wolf Den", 0, 0, 9, 9, 7}, {"Imp Hollow", 20, 0, 29, 9, -1}, {"", 0, 0, 1, 1, 7}};
    return o;
}

// floor 7: a 30 x 10 field, grass left, dirt right, a water column; floor 6: 10 x 10 of dirt
static std::vector<M::TileRecord> stream()
{
    std::vector<M::TileRecord> v;
    for (int y = 0; y < 10; ++y)
        for (int x = 0; x < 30; ++x) {
            M::TileRecord t;
            t.x = x;
            t.y = y;
            t.z = 7;
            if (x == 15) {
                t.ground = WATER;
                t.walkable = false;
            } else {
                t.ground = x < 15 ? GRASS : DIRT;
                t.walkable = true;
            }
            if (x < 10 && (x + y) % 5 == 0) t.items.push_back(TREE);
            if (x >= 20 && y == 0) t.items.push_back(STONE);
            if (x == 3 && y == 3) t.items.push_back(ODD);
            if (x == 4 && y == 4) t.items = {ODD, ODD};
            // wolves round (5, 5): 4 of them; imps round (25, 5): 2
            if ((x == 4 || x == 6) && (y == 4 || y == 6)) t.creatures.push_back({"Ash Wolf", 5, 5, 7});
            if (y == 5 && (x == 24 || x == 26)) t.creatures.push_back({"Cinder Imp", 25, 5, 7});
            if (x >= 11 && x <= 13 && y >= 1 && y <= 5) t.house = 1;       // 15 tiles
            if (x >= 16 && x <= 18 && y >= 1 && y <= 3) t.house = 2;       // 9 tiles
            if (x == 0 && y == 0) t.zoneFlags = 1 | 16;
            v.push_back(t);
        }
    for (int y = 0; y < 10; ++y)
        for (int x = 20; x < 30; ++x) {
            M::TileRecord t;
            t.x = x;
            t.y = y;
            t.z = 6;
            t.ground = DIRT;
            t.walkable = true;
            if (y == 2 && x < 28) t.creatures.push_back({"Cinder Imp", 24, 2, 6});
            if (y == 7 && x == 22) t.creatures.push_back({"Ghoul", 22, 7, 6});
            v.push_back(t);
        }
    return v;
}

int main()
{
    const std::vector<M::TileRecord> recs = stream();
    M::Collector c(options());
    for (const auto &r : recs) c.add(r);
    const M::Stats s = c.finish();

    CHECK(s.tiles == 400, "tiles " + std::to_string(s.tiles));
    CHECK(s.walkable == 390, "walkable " + std::to_string(s.walkable));
    CHECK(s.floors.size() == 2 && std::get<0>(s.floors[0]) == 6 && std::get<1>(s.floors[1]) == 300 &&
              std::get<2>(s.floors[1]) == 290,
          "per floor");
    // top grounds: dirt 140 + 100 = 240, grass 150, water 10; top 2
    CHECK(s.grounds.size() == 2 && s.grounds[0].id == DIRT && s.grounds[0].count == 240 && s.grounds[1].id == GRASS &&
              s.grounds[1].count == 150,
          "top grounds ordered");
    CHECK(s.distinctGrounds == 3, "three grounds");
    // items: trees 20, stones 10, odd 3 -> top 2 trees, stones
    CHECK(s.items.size() == 2 && s.items[0].id == TREE && s.items[0].count == 20 && s.items[1].id == STONE &&
              s.items[1].count == 10 && s.items[0].name == "tree",
          "top items ordered");
    CHECK(s.distinctItems == 3 && s.itemsTotal == 33, "items total " + std::to_string(s.itemsTotal));
    // monsters: imps 2 + 8 = 10, wolves 4, ghoul 1
    CHECK(s.monsters.size() == 3 && s.monsters[0].name == "Cinder Imp" && s.monsters[0].count == 10 &&
              s.monsters[0].level == 300 && s.monsters[1].name == "Ash Wolf" && s.monsters[1].level == 120 &&
              s.monsters[2].name == "Ghoul" && s.monsters[2].level == 0,
          "monsters ordered with levels");
    CHECK(s.spawns == 4, "four spawn centres, got " + std::to_string(s.spawns));
    // densities: floor 7 6 creatures on 290 walkable, floor 6 9 on 100
    CHECK(s.floorDensity.size() == 2 && s.floorDensity[1].z == 7 && s.floorDensity[1].creatures == 6 &&
              s.floorDensity[1].band == "sparse",
          "floor 7 sparse");
    CHECK(s.floorDensity[0].z == 6 && s.floorDensity[0].perHundred == 9.0 && s.floorDensity[0].band == "packed",
          "floor 6 packed");
    // zones: Wolf Den 4 on 100 = 4.0 ok; Imp Hollow both floors: 2 + 8 + 1 = 11 on 200 -> 5.5 ok
    CHECK(s.zoneDensity.size() == 2, "the unnamed zone left out");
    CHECK(s.zoneDensity[0].key == "Wolf Den" && s.zoneDensity[0].perHundred == 4.0 && s.zoneDensity[0].band == "ok",
          "wolf den");
    CHECK(s.zoneDensity[1].key == "Imp Hollow" && s.zoneDensity[1].walkable == 200 && s.zoneDensity[1].creatures == 11,
          "imp hollow over two floors");
    CHECK(s.houses == 2 && s.houseSqm == 24 && s.houseMean == 12.0, "houses");
    CHECK(s.unnamed.size() == 1 && s.unnamed[0].id == ODD && s.unnamed[0].count == 3 && s.unnamedTotal == 3, "unnamed");
    CHECK(s.flags.size() == 2 && s.flags[0].first == 1 && s.flags[1].first == 16, "flags");
    CHECK(s.notes.size() == 1 && s.notes[0] == "a zone with no name left out", "note");

    // the stream order does not matter
    M::Collector rc(options());
    for (size_t i = recs.size(); i-- > 0;) rc.add(recs[i]);
    const M::Stats r = rc.finish();
    CHECK(M::csv(r) == M::csv(s) && M::report(r, false) == M::report(s, false), "reverse stream, same output");

    const std::string en = M::report(s, false), pt = M::report(s, true);
    CHECK(en.find("Tiles 400, walkable 390, creatures 15, spawns 4") == 0, en);
    CHECK(en.find("Floor 6: 100 walkable, 9.0 per 100 (packed)") != std::string::npos, en);
    CHECK(pt.find("Andar 7: 290 andáveis, 2.1 por 100 (rala)") != std::string::npos, pt);
    CHECK(pt.find("Casas 2, 24 SQM, média 12.0") != std::string::npos, pt);
    CHECK(en.find("Monsters: Cinder Imp 10, Ash Wolf 4, Ghoul 1") != std::string::npos, en);

    const std::string csv = M::csv(s);
    CHECK(csv.find("section,key,floor,count,value\n") == 0, "csv header");
    CHECK(csv.find("total,tiles,,400,\n") != std::string::npos, "csv total");
    CHECK(csv.find("ground,200,,240,dirt\n") != std::string::npos, "csv ground row");
    CHECK(csv.find("monster,Cinder Imp,,10,300\n") != std::string::npos, "csv monster row");
    CHECK(csv.find("density,floor 6,6,9,9.0\n") != std::string::npos, "csv density row");
    CHECK(csv.find("zone,Wolf Den,,4,4.0\n") != std::string::npos, "csv zone row");
    CHECK(csv.find("unnamed,999,,3,\n") != std::string::npos, "csv unnamed row");
    CHECK(csv.find("houses,sqm,,24,12.0\n") != std::string::npos, "csv houses");
    CHECK(M::csvField("a,b") == "\"a,b\"" && M::csvField("say \"hi\"") == "\"say \"\"hi\"\"\"", "csv quoting");
    size_t rows = 0;
    for (char ch : csv) rows += ch == '\n';
    CHECK(rows == 1 + 4 + 2 + 2 + 2 + 3 + 2 + 2 + 2 + 1, "csv rows " + std::to_string(rows));

    // bad input named, not crashed
    M::Options bad;
    bad.top = 0;
    bad.zones = {{"Back", 5, 5, 1, 1, 7}};
    M::Collector bc(bad);
    M::TileRecord t;
    t.z = 20;
    bc.add(t);
    bc.add(t);
    const M::Stats b = bc.finish();
    CHECK(b.tiles == 0 && b.notes.size() == 3, "notes " + std::to_string(b.notes.size()));
    CHECK(b.zoneDensity.empty(), "backwards zone left out");
    CHECK(std::string(M::panelTitle().pt) == "Estatísticas do mapa", "pt title");

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("mapstats core: all checks passed\n");
    return 0;
}
