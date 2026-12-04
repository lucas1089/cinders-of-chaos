// Test of the reach core of the map editor: cindersreach.h (with cindersjson.h and cinderstilecore.h of 0040).
// Synthetic floors only: two rooms joined by a one tile door, a closed pocket, a dead end corridor, a lone corridor,
// links instead of a start, bad starts, and a 1024 x 1024 open field under a time budget. Run from the repository
// root.

#include "cindersreach.h"

#include <chrono>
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

namespace R = cinders_reach;

static void fill(R::Grid &g, int x0, int y0, int x1, int y1, uint8_t k)
{
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) g.set(x, y, k);
}

// two rooms of 5 x 5 (x 1-5 and x 7-11, y 1-5) joined by a door at (6, 3); a closed pocket of 3 x 2 at x 14-16,
// y 1-2; a dead end corridor of 4 tiles running south from (3, 6) to (3, 9)
static R::Grid rooms()
{
    R::Grid g(20, 12);
    fill(g, 1, 1, 5, 5, R::Walkable);
    fill(g, 7, 1, 11, 5, R::Walkable);
    g.set(6, 3, R::Walkable);
    fill(g, 14, 1, 16, 2, R::Walkable);
    fill(g, 3, 6, 3, 9, R::Walkable);
    return g;
}

static void testRooms()
{
    const R::Grid g = rooms();
    R::Options o;
    o.hasStart = true;
    o.start = {2, 2};
    const R::Report r = R::analyze(g, o);
    CHECK(r.walkable == 25 + 25 + 1 + 6 + 4, "walkable count");
    CHECK(r.reachedCount == 55, "both rooms, the door and the corridor reached: " + std::to_string(r.reachedCount));
    CHECK(r.isReached(10, 5) && r.isReached(6, 3) && r.isReached(3, 9), "the far room, the door, the corridor tip");
    CHECK(!r.isReached(15, 1), "the pocket is not reached");
    CHECK(r.pocketCount == 1 && r.pocketTiles == 6, "one pocket of 6 tiles");
    CHECK(r.pockets.size() == 1 && r.pockets[0].size == 6 && r.pockets[0].at == (R::Pt{14, 1}), "pocket entry");

    // the door: blocking it cuts off the second room (25 tiles), the largest part is the first room and corridor
    bool door = false;
    for (const R::Choke &c : r.chokes)
        if (c.at == (R::Pt{6, 3})) door = c.cut == 25;
    CHECK(door, "the door is a chokepoint cutting 25 tiles");
    // the tiles on each side of the door are chokepoints too: (5, 3) cuts the door and the far room, (7, 3) the far
    // room less itself
    int side = 0;
    for (const R::Choke &c : r.chokes) {
        if (c.at == (R::Pt{5, 3}) && c.cut == 26) ++side;
        if (c.at == (R::Pt{7, 3}) && c.cut == 24) ++side;
    }
    CHECK(side == 2, "the door's two sides");
    CHECK(r.chokeCount == 4, "door, its sides and the corridor mouth: " + std::to_string(r.chokeCount));
    // the corridor mouth (3, 6) cuts the 3 tiles south of it: under chokeMin 4, so not listed; (3, 5) is in the room
    // and cuts the 4 corridor tiles
    bool mouth = false, inner = false;
    for (const R::Choke &c : r.chokes) {
        if (c.at == (R::Pt{3, 5})) mouth = c.cut == 4;
        if (c.at == (R::Pt{3, 7})) inner = true;
    }
    CHECK(mouth, "the room tile at the corridor mouth cuts the corridor");
    CHECK(!inner, "a corridor tile cutting 2 tiles is under chokeMin");
    // the rooms' own tiles are no chokepoints (a 5 x 5 room has no articulation inside)
    for (const R::Choke &c : r.chokes)
        CHECK(!(c.at.x >= 8 && c.at.x <= 11 && c.at.y >= 1 && c.at.y <= 5), "no chokepoint inside the far room");

    // dead end: the corridor tip (3, 9), 4 tiles to the junction (3, 5)
    bool tip = false;
    for (const R::DeadEnd &d : r.deadEnds)
        if (d.tip == (R::Pt{3, 9})) tip = d.length == 4 && d.junction == (R::Pt{3, 5}) && !d.lone;
    CHECK(tip, "the corridor tip, its length and junction");
    CHECK(r.deadEndCount == 1, "one dead end: " + std::to_string(r.deadEndCount));

    R::Options o2 = o;
    o2.chokeMin = 1;
    const R::Report all = R::analyze(g, o2);
    bool c37 = false;
    for (const R::Choke &c : all.chokes)
        if (c.at == (R::Pt{3, 7})) c37 = c.cut == 2;
    CHECK(c37, "chokeMin 1 lists the corridor tiles");

    CHECK(r.summary() == "reached 55 of 61 walkable tiles, 1 pocket (6 tiles), 1 dead end, 4 chokepoints",
          "summary: " + r.summary());
    CHECK(r.summary(true).find("alcançados 55 de 61") == 0 && r.summary(true).find("1 bolsão") != std::string::npos,
          "summary pt-BR: " + r.summary(true));
}

static void testLinksAndLone()
{
    R::Grid g = rooms();
    g.set(10, 4, R::Link); // stairs in the far room: the fill starts there
    R::Report r = R::analyze(g);
    CHECK(r.links == 1 && r.reachedCount == 55, "fill from the link");
    // a lone corridor: listed once, from its first tip in row order
    fill(g, 14, 8, 18, 8, R::Walkable);
    r = R::analyze(g);
    int lone = 0;
    for (const R::DeadEnd &d : r.deadEnds)
        if (d.lone) {
            ++lone;
            CHECK(d.tip == (R::Pt{14, 8}) && d.junction == (R::Pt{18, 8}) && d.length == 4, "lone corridor ends");
        }
    CHECK(lone == 1, "a lone corridor once");
    CHECK(r.pocketCount == 2, "the lone corridor is a second pocket");
    // a link at a corridor end is a way out, not a dead end
    g.set(3, 9, R::Link);
    r = R::analyze(g);
    for (const R::DeadEnd &d : r.deadEnds) CHECK(!(d.tip == (R::Pt{3, 9})), "a link tip is no dead end");
    // the corridor fill also starts there now: the two rooms come from both links
    CHECK(r.reachedCount == 55, "two links, one group");

    R::Grid none = rooms();
    r = R::analyze(none);
    CHECK(r.reachedCount == 0 && !r.notes.empty() && r.pocketCount == 2, "no start and no link: all pockets, a note");

    R::Options bad;
    bad.hasStart = true;
    bad.start = {0, 0};
    r = R::analyze(none, bad);
    CHECK(r.reachedCount == 0 && r.notes.size() == 1 && r.notes[0].find("not walkable") != std::string::npos, "blocked start");
    bad.start = {-3, 40};
    r = R::analyze(none, bad);
    CHECK(r.notes.size() == 1 && r.notes[0].find("outside") != std::string::npos, "start outside");

    R::Grid broken;
    broken.w = 4;
    broken.h = 4;
    r = R::analyze(broken);
    CHECK(!r.notes.empty() && r.walkable == 0, "a grid of the wrong size is named");
    R::Grid empty(0, 0);
    r = R::analyze(empty);
    CHECK(r.walkable == 0 && r.notes.empty(), "an empty grid");
    CHECK(std::string(R::chokeLabel().pt) == "Gargalo", "pt-BR label");
}

static void testBigField()
{
    R::Grid g(1024, 1024, R::Walkable);
    // a wall across with one gap, so the field has one chokepoint
    for (int y = 0; y < 1024; ++y)
        if (y != 500) g.set(512, y, R::Blocked);
    R::Options o;
    o.hasStart = true;
    o.start = {0, 0};
    o.chokeMin = 100;
    const auto t0 = std::chrono::steady_clock::now();
    const R::Report r = R::analyze(g, o);
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    CHECK(r.walkable == 1024 * 1024 - 1023, "big field walkable");
    CHECK(r.reachedCount == r.walkable && r.pocketCount == 0, "big field all reached");
    // the gap and the tile on each side of it
    bool gap = false;
    for (const R::Choke &c : r.chokes)
        if (c.at == (R::Pt{512, 500})) gap = c.cut == 511 * 1024;
    CHECK(r.chokeCount == 3 && gap, "the gap and its two sides are the chokepoints");
    CHECK(secs < 20.0, "1024 x 1024 under 20 s: " + std::to_string(secs));
    std::printf("reach core: 1024 x 1024 in %.2f s\n", secs);
}

int main()
{
    testRooms();
    testLinksAndLone();
    testBigField();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("reach core: all checks passed\n");
    return 0;
}
