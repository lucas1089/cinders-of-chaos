// Test of "Teleport room (Sala de teleporte)" of the map editor: cindersteleroom.h (patch 0103, O862). The arrival
// (a free lane tile nearest the middle), the places (odd rows and columns of the box, the four sides free, off the
// arrival's neighbours, reading order), the teleport back (southmost, nearest the middle), the plan with too few
// places refused, the tile nearest a zone's middle, typed lines "Name; x, y, z", the errors in English and pt-BR and
// the note and summary texts.

#include "cindersteleroom.h"

#include <cstdio>
#include <set>
#include <string>
#include <utility>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace T = cinders_teleroom;

static T::Box box(int x1, int y1, int w, int h, int z)
{
    T::Box b;
    b.any = true;
    b.x1 = x1;
    b.y1 = y1;
    b.x2 = x1 + w - 1;
    b.y2 = y1 + h - 1;
    b.z = z;
    return b;
}

// a room whose every tile is walkable
static T::Grid open(int w, int h)
{
    T::Grid g;
    g.reset(box(100, 200, w, h, 7));
    std::fill(g.walk.begin(), g.walk.end(), 1);
    return g;
}

static std::vector<T::Dest> dests(int n)
{
    std::vector<T::Dest> out;
    for (int i = 0; i < n; ++i) out.push_back({"Hunt " + std::to_string(i + 1), {1000 + i * 50, 1000, 7}, true});
    return out;
}

int main()
{
    CHECK(std::string(T::menuLabel().en) == "Teleport room" && std::string(T::menuLabel().pt) == "Sala de teleporte", "menu label");

    // ---- arrival and places in a 9 x 7 room
    {
        const T::Grid g = open(9, 7);
        T::Pos arr;
        CHECK(T::arrivalOf(g, &arr) && arr.x == 104 && arr.y == 203, "arrival: the middle, a lane tile (an even column)");
        const std::vector<T::Pos> ps = T::places(g, arr);
        // odd rows 201, 203, 205 and columns 101, 103, 105, 107; every side free except at the rim (none on the rim)
        std::set<std::pair<int, int>> got;
        for (const T::Pos &p : ps) got.insert({p.x, p.y});
        CHECK(ps.size() == 10, "12 odd cells less the 2 beside the arrival");
        CHECK(!got.count({103, 203}) && !got.count({105, 203}) && got.count({103, 201}) && got.count({107, 205}), "off the arrival's neighbours");
        CHECK(ps.front().x == 101 && ps.front().y == 201 && ps.back().x == 107 && ps.back().y == 205, "reading order");
        for (const T::Pos &p : ps)
            for (const T::Pos &q : ps)
                if (!(p == q)) CHECK(std::abs(p.x - q.x) >= 2 || std::abs(p.y - q.y) >= 2, "a lane between two teleports");
    }

    // ---- a busy or blocked tile takes its place away, a blocked side too
    {
        T::Grid g = open(9, 7);
        g.busy[g.at(101, 201)] = 1;
        g.walk[g.at(107, 204)] = 0;  // the side of 107, 203 and 107, 205
        T::Pos arr;
        T::arrivalOf(g, &arr);
        const std::vector<T::Pos> ps = T::places(g, arr);
        std::set<std::pair<int, int>> got;
        for (const T::Pos &p : ps) got.insert({p.x, p.y});
        CHECK(!got.count({101, 201}) && !got.count({107, 203}) && !got.count({107, 205}) && ps.size() == 7, "busy and blocked sides");
        T::Grid wall;
        wall.reset(box(0, 0, 5, 5, 7));
        T::Pos none;
        CHECK(!T::arrivalOf(wall, &none), "no walkable tile: no arrival");
    }

    // ---- the plan
    {
        const T::Grid g = open(9, 7);
        const T::Dest back{"Temple", {500, 500, 7}, true};
        T::Message why;
        T::Plan p = T::plan(g, dests(5), &back, &why);
        CHECK(why.en.empty() && p.portals.size() == 6 && p.places == 10, "five teleports and the way back");
        CHECK(p.portals[0].back && p.portals[0].at.y == 205 && p.portals[0].at.x == 103, "back: southmost, nearest the middle (103 before 105 by distance tie: first)");
        CHECK(p.portals[1].dest.name == "Hunt 1" && p.portals[1].at.x == 101 && p.portals[1].at.y == 201, "the first destination on the first place");
        CHECK(p.portals[5].dest.name == "Hunt 5", "destinations in their order");
        std::set<std::pair<int, int>> at;
        for (const T::Portal &q : p.portals) at.insert({q.at.x, q.at.y});
        CHECK(at.size() == 6, "every teleport on its own place");
        p = T::plan(g, dests(10), &back, &why);
        CHECK(p.portals.empty() && why.en.find("10 places for a teleport and needs 11") != std::string::npos && why.pt.find("precisa de 11") != std::string::npos,
              "too few places refused");
        p = T::plan(g, dests(10), nullptr, &why);
        CHECK(p.portals.size() == 10 && why.en.empty(), "without the way back all 10 places go");
        CHECK(T::summary(p, false) == "10 teleports on 10 places; the arrival (for the hunts' teleports back) is 104, 203, 7.", "summary");
        CHECK(T::summary(p, true).find("chegada") != std::string::npos, "summary pt");
        T::Portal q{{1, 1, 7}, {"Bog", {10, 20, 8}, true}, false};
        CHECK(T::noteText(q, false) == "Teleport: Bog (10, 20, 8)" && T::noteText(q, true) == "Teleporte: Bog (10, 20, 8)", "note");
        q.back = true;
        CHECK(T::noteText(q, false) == "Back: Bog (10, 20, 8)" && T::noteText(q, true) == "Volta: Bog (10, 20, 8)", "note back");
    }

    // ---- the tile nearest a zone's middle
    {
        T::Pos out;
        CHECK(!T::nearest({}, 0, 0, &out), "empty");
        CHECK(T::nearest({{5, 5, 7}, {3, 4, 7}, {4, 3, 7}, {9, 9, 7}}, 4, 4, &out) && out.x == 4 && out.y == 3, "ties: north first");
    }

    // ---- typed lines
    {
        std::vector<int> bad;
        const std::vector<T::Dest> d = T::parseLines("Bog Hunt; 1000, 1020, 7\n\n  Ember Caves: 1200 1300 8  \nnope\nX; 1, 2\nY; 1, 2, a\n", &bad);
        CHECK(d.size() == 2 && d[0].name == "Bog Hunt" && d[0].at.x == 1000 && d[0].at.z == 7 && d[1].name == "Ember Caves" && d[1].at.y == 1300,
              "two lines read");
        CHECK(bad.size() == 3 && bad[0] == 4 && bad[1] == 5 && bad[2] == 6, "three bad lines by number");
        T::Dest one;
        CHECK(T::parseLine("Name; with; semicolons; 1, 2, 3", &one) && one.name == "Name; with; semicolons", "the last ; cuts");
        CHECK(!T::parseLine("; 1, 2, 3", &one), "no name");
    }

    // ---- errors
    {
        CHECK(T::errors(T::Box(), true, dests(1), nullptr, {}).size() == 1, "no selection");
        auto e = T::errors(box(100, 200, 4, 70, 7), false, {}, nullptr, {2});
        CHECK(e.size() == 5, "floors, small, large, a bad line, no destination");
        CHECK(e[1].en == "The room is 4 x 70: at least 5 x 5." && e[1].pt == "A sala tem 4 x 70: no mínimo 5 x 5.", "size text");
        CHECK(T::errors(box(100, 200, 9, 7, 7), true, dests(61), nullptr, {}).size() == 1, "at most 60");
        std::vector<T::Dest> d = dests(3);
        d[0].name = " ";
        d[1].at.x = 70000;
        d[2].usable = false;
        const T::Dest inRoom{"Here", {104, 202, 7}, true};
        e = T::errors(box(100, 200, 9, 7, 7), true, d, &inRoom, {});
        CHECK(e.size() == 4, "no name, off the map, not walkable, in the room");
        CHECK(e[2].en == "Hunt 3: 1100, 1000, 7 is no walkable, clear tile.", "unusable text");
        CHECK(T::errors(box(100, 200, 9, 7, 7), true, dests(3), nullptr, {}).empty(), "a good form");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("teleroom core: all checks passed\n");
    return 0;
}
