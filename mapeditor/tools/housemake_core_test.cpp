// Test of the house maker core of the map editor: cindershousemake.h (with cindersjson.h and cinderstilecore.h of
// patch 0040). Synthetic floors only: a closed room with one door, a room with a gap, two doors and a street point,
// beds and rent, the audit's problems.

#include "cindershousemake.h"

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

namespace H = cinders_housemake;

// a floor of open walkable ground with a walled room x0..x1, y0..y1 (walls on the ring)
static H::Floor roomFloor(int w, int h, int x0, int y0, int x1, int y1)
{
    H::Floor f(w, h);
    f.ox = 1000;
    f.oy = 2000;
    f.z = 7;
    for (auto &c : f.cells) c.flags = H::WALKABLE;
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x)
            if (x == x0 || x == x1 || y == y0 || y == y1) f.at(x, y).flags = H::WALL;
    return f;
}

static std::vector<uint8_t> selectBox(const H::Floor &f, int x0, int y0, int x1, int y1)
{
    std::vector<uint8_t> m(f.cells.size(), 0);
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) m[static_cast<size_t>(y * f.w + x)] = 1;
    return m;
}

int main()
{
    // 1. a closed room 6 x 5 inside (walls 2..9, 2..8), one door in the south wall
    {
        H::Floor f = roomFloor(14, 13, 2, 2, 9, 8);
        f.at(5, 8).flags = H::DOOR;
        f.at(4, 4).flags |= H::BED;
        f.at(4, 5).flags |= H::BED;
        f.at(7, 4).flags = H::ITEM; // a table: inside, not walkable
        H::Options o;
        o.street = "Ember Lane";
        o.existingIds = {3, 12, 7};
        o.existingNames = {"Ember Lane 1", "Ember Lane 4", "Ash Road 9", "Ember Lane x"};
        o.rent = {100, 10, 50, 10, 0};
        const H::Result r = H::make(f, selectBox(f, 2, 2, 9, 8), o);
        CHECK(r.ok, "closed room is ok");
        CHECK(r.floorSqm == 6 * 5, "inside 30 tiles, got " + std::to_string(r.floorSqm));
        CHECK(r.sqm == 31, "house tiles with the door 31, got " + std::to_string(r.sqm));
        CHECK(r.doors.size() == 1 && r.doors[0].x == 1005 && r.doors[0].y == 2008, "the door");
        CHECK(r.hasMainDoor && r.mainDoor.x == 1005 && r.mainDoor.y == 2008, "main door");
        CHECK(r.hasEntry && r.entry.x == 1005 && r.entry.y == 2009, "entry south of the door");
        CHECK(r.bedCells == 2 && r.beds == 1, "one bed on two tiles");
        CHECK(r.rent == 100 + 10 * 31 + 50, "rent " + std::to_string(r.rent));
        CHECK(r.houseId == 13, "id after the highest");
        CHECK(r.name == "Ember Lane 5", "name " + r.name);
        CHECK(r.problems.empty(), "no problem");
        bool doorTile = false;
        for (const auto &p : r.tiles)
            if (p.x == 1005 && p.y == 2008) doorTile = true;
        CHECK(doorTile, "the door is a house tile");
        // the selection of a single floor tile finds the same room
        const H::Result r2 = H::make(f, selectBox(f, 3, 3, 3, 3), o);
        CHECK(r2.ok && r2.sqm == 31, "one tile selected, same room");
        CHECK(H::summary(r, false).find("Ember Lane 5 (#13), 31 SQM, 1 bed(s), rent 460") == 0, H::summary(r, false));
        CHECK(H::summary(r, true).find("aluguel 460") != std::string::npos, H::summary(r, true));
        // rounding and the minimum
        CHECK(H::rentOf({0, 7, 0, 10, 0}, 31, 0) == 220, "rent rounded to 10");
        CHECK(H::rentOf({0, 1, 0, 1, 500}, 31, 0) == 500, "minimum rent");
    }

    // 2. a room with a gap in its east wall: refused, the gap named
    {
        H::Floor f = roomFloor(14, 13, 2, 2, 9, 8);
        f.at(5, 8).flags = H::DOOR;
        f.at(9, 5).flags = H::WALKABLE; // the gap
        const H::Result r = H::make(f, selectBox(f, 3, 3, 8, 7), H::Options());
        CHECK(!r.ok, "gap refused");
        CHECK(r.has("OPEN_ROOM"), "OPEN_ROOM");
        CHECK(r.hasGap && r.gap.x == 1009 && r.gap.y == 2005, "gap at 1009,2005, got " + std::to_string(r.gap.x) + "," +
                                                                 std::to_string(r.gap.y));
        CHECK(r.problems[0].detail.find("1009,2005,7") != std::string::npos, r.problems[0].detail);
        CHECK(H::summary(r, false).find("open to the outside") != std::string::npos, H::summary(r, false));
        CHECK(std::string(H::labelOf("OPEN_ROOM").pt) == "A sala está aberta para fora", "pt label");
        // a big floor with the gap: the fill limit catches it before the edge
        H::Floor big = roomFloor(200, 200, 95, 95, 102, 101);
        big.at(102, 98).flags = H::WALKABLE;
        H::Options o;
        o.maxFill = 500;
        const H::Result rb = H::make(big, selectBox(big, 96, 96, 101, 100), o);
        CHECK(!rb.ok && rb.has("OPEN_ROOM") && rb.gap.x == 1102 && rb.gap.y == 2098, "fill limit, gap named");
        CHECK(rb.problems[0].detail.find("over 500") != std::string::npos, rb.problems[0].detail);
    }

    // 3. two doors: the main one is nearest the street point; a window closes the wall
    {
        H::Floor f = roomFloor(16, 14, 2, 2, 10, 9);
        f.at(6, 2).flags = H::DOOR;  // north
        f.at(10, 6).flags = H::DOOR; // east
        f.at(4, 9).flags = H::WINDOW;
        H::Options o;
        o.useStreetPoint = true;
        o.streetX = 1014;
        o.streetY = 2006;
        const H::Result r = H::make(f, selectBox(f, 3, 3, 9, 8), o);
        CHECK(r.ok, "two doors ok");
        CHECK(r.doors.size() == 2, "two doors");
        CHECK(r.mainDoor.x == 1010 && r.mainDoor.y == 2006, "east door nearest the street");
        CHECK(r.entry.x == 1011 && r.entry.y == 2006, "entry east of it");
        o.streetX = 1006;
        o.streetY = 1990;
        const H::Result rn = H::make(f, selectBox(f, 3, 3, 9, 8), o);
        CHECK(rn.mainDoor.x == 1006 && rn.mainDoor.y == 2002 && rn.entry.y == 2001, "north door nearest the street");
        CHECK(r.sqm == 7 * 6 + 2, "two doors counted");
    }

    // 4. the audit's problems before creating
    {
        // no door: blocking
        H::Floor f = roomFloor(12, 12, 2, 2, 8, 8);
        const H::Result r = H::make(f, selectBox(f, 3, 3, 7, 7), H::Options());
        CHECK(!r.ok && r.has("NO_DOOR"), "no door refused");
        // a door with nothing walkable outside: warnings
        H::Floor g = roomFloor(12, 12, 2, 2, 8, 8);
        g.at(5, 8).flags = H::DOOR;
        g.at(5, 9).flags = H::WALL;
        const H::Result rg = H::make(g, selectBox(g, 3, 3, 7, 7), H::Options());
        CHECK(rg.ok && rg.has("DOOR_UNREACHABLE") && rg.has("ENTRY_BLOCKED") && !rg.hasEntry, "door blocked");
        // a door whose outside tile is another house is no entry
        H::Floor gh = roomFloor(12, 12, 2, 2, 8, 8);
        gh.at(5, 8).flags = H::DOOR;
        gh.at(5, 9).house = 4;
        CHECK(H::make(gh, selectBox(gh, 3, 3, 7, 7), H::Options()).has("ENTRY_BLOCKED"), "entry on another house");
        // too small: 2 x 2 inside
        H::Floor s = roomFloor(10, 10, 2, 2, 5, 5);
        s.at(3, 5).flags = H::DOOR;
        const H::Result rs = H::make(s, selectBox(s, 3, 3, 4, 4), H::Options());
        CHECK(rs.ok && rs.has("SIZE") && rs.sqm == 5, "too small is a warning");
        // another house inside: blocking
        H::Floor ov = roomFloor(12, 12, 2, 2, 8, 8);
        ov.at(5, 8).flags = H::DOOR;
        ov.at(4, 4).house = 9;
        const H::Result ro = H::make(ov, selectBox(ov, 3, 3, 7, 7), H::Options());
        CHECK(!ro.ok && ro.has("OVERLAP"), "overlap refused");
        // roof share
        H::Floor rf = roomFloor(12, 12, 2, 2, 8, 8);
        rf.at(5, 8).flags = H::DOOR;
        H::Options ro2;
        ro2.checkRoof = true;
        CHECK(H::make(rf, selectBox(rf, 3, 3, 7, 7), ro2).has("ROOF_SHARE"), "no roof");
        for (auto &c : rf.cells) c.flags |= H::ROOF;
        CHECK(!H::make(rf, selectBox(rf, 3, 3, 7, 7), ro2).has("ROOF_SHARE"), "roofed");
        // nothing walkable selected
        const H::Result rn = H::make(f, selectBox(f, 2, 2, 2, 2), H::Options());
        CHECK(!rn.ok && rn.has("NO_SELECTION"), "a wall selected");
        // bad input named
        H::Floor bad(3, 3);
        bad.cells.resize(4);
        CHECK(H::make(bad, std::vector<uint8_t>(4, 1), H::Options()).has("BAD_INPUT"), "cells and size disagree");
        CHECK(H::make(f, std::vector<uint8_t>(3, 1), H::Options()).has("BAD_INPUT"), "short selection");
        // every code has both labels and a fix
        for (const char *c : {"NO_SELECTION", "OPEN_ROOM", "OVERLAP", "NO_DOOR", "DOOR_UNREACHABLE", "ENTRY_BLOCKED",
                              "SIZE", "ROOF_SHARE", "BAD_INPUT"})
            CHECK(*H::labelOf(c).en && *H::labelOf(c).pt && *H::fixOf(c).en && *H::fixOf(c).pt, c);
        CHECK(H::suggestName("Ash Road", {}) == "Ash Road 1", "first name");
        CHECK(H::suggestId({}) == 1, "first id");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("housemake core: all checks passed\n");
    return 0;
}
