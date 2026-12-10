// Test of "Import map into this map" of the map editor: cindersmapimport.h (patch 0302, O956). The three modes on one
// small map, the offset and the tiles it pushes off the map, region locks, spawns and creatures kept or taken, houses
// with new ids and their towns matched by name or added, entries and teleport positions moved, the preview colours,
// the box and the report in English and pt-BR.

#include "cindersmapimport.h"

#include <cstdio>
#include <map>
#include <string>
#include <tuple>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace M = cinders_mapimport;

static M::TileSum tile(int x, int y, int z, int items, bool ground = true)
{
    M::TileSum t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.items = items;
    t.ground = ground && items > 0;
    return t;
}

int main()
{
    // the open map: (10,10,7) grass with a tree, (11,10,7) a tile with only a spawn and a creature, (12,10,7) a house
    std::map<std::tuple<int, int, int>, M::TileSum> map;
    map[{10, 10, 7}] = tile(10, 10, 7, 2);
    M::TileSum spawnOnly = tile(11, 10, 7, 0);
    spawnOnly.spawnRadius = 3;
    spawnOnly.creature = true;
    map[{11, 10, 7}] = spawnOnly;
    M::TileSum house = tile(12, 10, 7, 1);
    house.house = 5;
    map[{12, 10, 7}] = house;
    const M::Lookup lookup = [&](int x, int y, int z) -> const M::TileSum * {
        auto it = map.find({x, y, z});
        return it == map.end() ? nullptr : &it->second;
    };

    // the import, laid with offset +10, +10, 0: (0,0) lands on grass, (1,0) on the spawn tile, (2,0) on the house,
    // (3,0) on nothing, (4,0) is empty, (5,0) is locked, (65530,0) falls off the map
    std::vector<M::TileSum> imp;
    imp.push_back(tile(0, 0, 7, 3));
    M::TileSum withSpawn = tile(1, 0, 7, 1);
    withSpawn.spawnRadius = 5;
    withSpawn.creature = true;
    imp.push_back(withSpawn);
    M::TileSum impHouse = tile(2, 0, 7, 2);
    impHouse.house = 1;
    imp.push_back(impHouse);
    M::TileSum impHouse2 = tile(3, 0, 7, 1);
    impHouse2.house = 2;
    imp.push_back(impHouse2);
    imp.push_back(tile(4, 0, 7, 0));
    imp.push_back(tile(5, 0, 7, 1));
    imp.push_back(tile(65530, 0, 7, 1));
    const M::Offset off{10, 10, 0};
    const M::Locked locked = [](int x, int y, int z) { return x == 15 && y == 10 && z == 7; };

    // only empty tiles
    {
        const M::Plan p = M::plan(imp, off, M::Mode::EmptyOnly, lookup, locked);
        CHECK(p.error.empty(), p.error);
        CHECK(p.acts.size() == imp.size(), "one act per imported tile");
        CHECK(p.acts[0].act == M::Act::SkipOccupied && p.acts[0].x == 10 && p.acts[0].y == 10, "grass is occupied");
        CHECK(p.acts[1].act == M::Act::Write && p.acts[1].keepSpawn && p.acts[1].keepCreature, "a tile with no item is empty; its spawn stays");
        CHECK(p.acts[2].act == M::Act::SkipOccupied, "house tile has a ground");
        CHECK(p.acts[3].act == M::Act::Write, "nothing there");
        CHECK(p.acts[4].act == M::Act::SkipEmpty, "empty import tile");
        CHECK(p.acts[5].act == M::Act::SkipLocked, "locked");
        CHECK(p.acts[6].act == M::Act::SkipOut, "off the map");
        CHECK(p.counts.written == 2 && p.counts.occupied == 2 && p.counts.locked == 1 && p.counts.out == 1 && p.counts.empty == 1, "counts");
        CHECK(p.counts.spawnsKept == 1 && p.counts.creaturesKept == 1 && p.counts.spawns == 0, "spawns kept");
        CHECK(p.housesUsed == std::set<uint32_t>({2}), "only house 2 keeps a tile");
    }
    // replace
    {
        const M::Plan p = M::plan(imp, off, M::Mode::Replace, lookup, locked);
        CHECK(p.acts[0].act == M::Act::Write && p.acts[2].act == M::Act::Write, "replace writes over");
        CHECK(!p.acts[1].keepSpawn && p.counts.spawns == 1 && p.counts.creatures == 1, "the imported spawn wins");
        CHECK(p.counts.written == 4 && p.counts.locked == 1, "replace counts");
        CHECK(p.housesUsed == std::set<uint32_t>({1, 2}), "both houses");
    }
    // add on top
    {
        const M::Plan p = M::plan(imp, off, M::Mode::AddOnTop, lookup, locked);
        CHECK(p.acts[0].act == M::Act::AddTop && p.acts[0].dropGround, "ground of the map stays");
        CHECK(p.acts[1].act == M::Act::Write, "no item there: written");
        CHECK(p.acts[2].act == M::Act::AddTop && p.acts[2].keepHouse, "the map's house tile stays");
        CHECK(p.counts.onTop == 2 && p.counts.groundsKept == 2 && p.counts.written == 2, "on top counts");
        CHECK(p.housesUsed == std::set<uint32_t>({2}), "house 1 lands on a house of the map");
        M::TileSum noGround = tile(0, 0, 7, 1, false);
        const M::Plan q = M::plan({noGround}, off, M::Mode::AddOnTop, lookup);
        CHECK(q.acts[0].act == M::Act::AddTop && !q.acts[0].dropGround && q.counts.groundsKept == 0, "no ground in the import");
    }
    // offsets
    {
        const M::Plan bad = M::plan(imp, M::Offset{0, 0, 16}, M::Mode::Replace, lookup);
        CHECK(!bad.error.empty() && bad.acts.empty(), "Z offset out of range");
        const M::Plan down = M::plan({tile(0, 0, 14, 1)}, M::Offset{0, 0, 2}, M::Mode::Replace, lookup);
        CHECK(down.acts[0].act == M::Act::SkipOut, "below floor 15");
        const M::Plan neg = M::plan({tile(5, 5, 7, 1)}, M::Offset{-6, 0, 0}, M::Mode::Replace, lookup);
        CHECK(neg.acts[0].act == M::Act::SkipOut, "left of 0");
        int x, y, z;
        CHECK(M::shift(100, 200, 7, M::Offset{-50, 5, -1}, x, y, z) && x == 50 && y == 205 && z == 6, "shift");
        CHECK(!M::shift(65535, 0, 0, M::Offset{1, 0, 0}, x, y, z), "teleport off the map");
    }
    // houses and towns
    {
        const std::vector<M::Town> mapTowns = {{1, "Cinderhold", 100, 100, 7}, {2, "Ashport", 300, 300, 7}};
        std::vector<M::House> mapHouses(2);
        mapHouses[0].id = 5;
        mapHouses[0].name = "Ember Lane 1";
        mapHouses[0].town = 1;
        mapHouses[1].id = 9;
        mapHouses[1].name = "Dock 2";
        mapHouses[1].town = 2;
        const std::vector<M::Town> impTowns = {{1, "  ashPORT ", 50, 50, 7}, {2, "Gravewatch", 65530, 20, 7}};
        std::vector<M::House> impHouses(4);
        impHouses[0] = {1, "Dock 2", 1, 1000, false, 1, 2, 7, true};      // into Ashport, the name is taken
        impHouses[1] = {2, "Crypt Row", 2, 500, true, 65534, 0, 7, true}; // a new town; its entry falls off
        impHouses[2] = {3, "Unused", 1, 10, false, 0, 0, 7, false};       // no tile kept
        impHouses[3] = {4, "Lost", 7, 10, false, 3, 3, 7, true};          // a town nobody names
        const M::HousePlan hp = M::planHouses(mapTowns, mapHouses, impTowns, impHouses, {1, 2, 4}, off);
        CHECK(hp.houses.size() == 3, "three houses keep a tile");
        CHECK(hp.houses[0].from == 1 && hp.houses[0].house.id == 10 && hp.houses[0].house.town == 2, "new id after 9, town by name");
        CHECK(hp.houses[0].house.name == "Dock 2 (2)", "name made unique in its town: " + hp.houses[0].house.name);
        CHECK(hp.houses[0].house.ex == 11 && hp.houses[0].house.ey == 12 && hp.houses[0].house.hasEntry, "entry moved");
        CHECK(hp.houses[1].house.id == 11 && hp.houses[1].house.town == 3 && hp.houses[1].house.guildhall, "new town 3");
        CHECK(hp.houses[1].entryDropped && !hp.houses[1].house.hasEntry && hp.entriesDropped == 1, "entry off the map dropped");
        CHECK(hp.houses[2].house.town == 0, "unknown town: none");
        CHECK(hp.towns.size() == 3, "three town rows");
        const M::TownMap *added = nullptr;
        for (const M::TownMap &t : hp.towns)
            if (t.added) added = &t;
        CHECK(added && added->town.name == "Gravewatch" && added->town.tx == 65530 && added->town.ty == 20, "temple kept where it was when the move leaves the map");
        CHECK(M::houseTo(hp, 2) == 11 && M::houseTo(hp, 3) == 0, "houseTo");
        CHECK(M::nameKey(" Ash Port ") == "ashport", "name key");
    }
    // preview and texts
    {
        const M::Plan p = M::plan(imp, off, M::Mode::EmptyOnly, lookup, locked);
        CHECK(M::previewColour(M::Act::Write) == 0x9039c5cfu && M::previewColour(M::Act::SkipOut) == 0, "colours");
        const M::Bounds b = M::bounds(p);
        CHECK(b.valid() && b.x0 == 10 && b.x1 == 15 && b.y0 == 10 && b.y1 == 10 && b.z0 == 7 && b.z1 == 7, "box of the landed tiles");
        const M::HousePlan hp;
        const std::string en = M::report(p, hp, false, false);
        CHECK(en.rfind("Preview: 2 tiles written, 0 on top, 2 occupied left, 1 locked, 1 off the map;", 0) == 0, en);
        CHECK(en.find("Kept of the map: 1 spawns, 1 creatures.") != std::string::npos, en);
        const std::string pt = M::report(p, hp, true, true);
        CHECK(pt.rfind("Importado: 2 tiles escritos", 0) == 0, pt);
        CHECK(M::word("apply", true) == "Importar" && M::word("x", false) == "x", "words");
        CHECK(std::string(M::menuLabel().pt).size() <= 40 && std::string(M::modeLabel(M::Mode::AddOnTop).pt) == "Adicionar itens por cima", "labels");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("mapimport core: ok\n");
    return 0;
}
