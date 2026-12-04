// Test of the floor and portal link core of the map editor: cinderslink.h (with cinderstilecore.h and cindersjson.h).
// Synthetic masks only.

#include "cinderslink.h"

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

namespace K = cinders_link;

static std::vector<uint8_t> rect(int w, int h, int x0, int y0, int x1, int y1)
{
    std::vector<uint8_t> m(static_cast<size_t>(w * h), 0);
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) m[static_cast<size_t>(y * w + x)] = 1;
    return m;
}

// floor z: open ground round a cliff block 5..14 x 3..9; floor z - 1: the plateau on it, its lip not walkable
static K::StairInput plateau()
{
    K::StairInput in;
    in.w = 20;
    in.h = 16;
    in.upperArea = rect(20, 16, 5, 3, 14, 9);
    in.upperWalk = rect(20, 16, 6, 4, 13, 8);
    in.lowerWalk.assign(320, 1);
    for (size_t i = 0; i < 320; ++i)
        if (in.upperArea[i]) in.lowerWalk[i] = 0;
    return in;
}

static bool sameSpots(const K::StairResult &a, const K::StairResult &b)
{
    if (a.spots.size() != b.spots.size() || a.reason != b.reason) return false;
    for (size_t i = 0; i < a.spots.size(); ++i)
        if (a.spots[i].x != b.spots[i].x || a.spots[i].y != b.spots[i].y || a.spots[i].west != b.spots[i].west) return false;
    return true;
}

int main()
{
    // (a) stairs
    {
        const K::StairInput in = plateau();
        K::StairOptions o;
        o.wishX = 10;
        o.wishY = 12;
        const K::StairResult r = K::stairs(in, o);
        CHECK(r.reason.empty() && !r.spots.empty(), "a spot found");
        const K::StairSpot &s = r.spots[0];
        CHECK(s.x == 10 && s.y == 9 && !s.west, "up north on the south edge, nearest the wish");
        CHECK(s.stairsId == 3687 && s.topId == 411, "stone stairs north and the stairs ground");
        CHECK(s.landingX == 10 && s.landingY == 10 && s.arrivalX == 10 && s.arrivalY == 8, "landing below, arrival above");
        CHECK(s.sideX[0] == 9 && s.sideX[1] == 11 && s.sideY[0] == 9 && s.sideY[1] == 9, "a notch three wide");
        for (const auto &sp : r.spots) {
            CHECK(in.upperArea[static_cast<size_t>(sp.y * 20 + sp.x)], "the stair tile under the upper area");
            CHECK(in.lowerWalk[static_cast<size_t>(sp.landingY * 20 + sp.landingX)], "landing walkable");
            CHECK(in.upperWalk[static_cast<size_t>(sp.arrivalY * 20 + sp.arrivalX)], "arrival walkable");
        }
        CHECK(r.spots.size() == 8, "capped at maxSpots");
        for (size_t k = 1; k < r.spots.size(); ++k) CHECK(r.spots[k].distance >= r.spots[k - 1].distance, "ranked by distance");
        o.wishX = 18;
        o.wishY = 6;
        const K::StairResult w = K::stairs(in, o);
        CHECK(!w.spots.empty() && w.spots[0].west && w.spots[0].x == 14 && w.spots[0].y == 6 && w.spots[0].stairsId == 3688 &&
                  w.spots[0].landingX == 15 && w.spots[0].arrivalX == 13,
              "up west on the east edge");
        // the edge tiles x 5 and 14 on the south edge lack a notch side: never offered
        o.maxSpots = 0;
        for (const auto &sp : K::stairs(in, o).spots) CHECK(sp.west || (sp.x >= 6 && sp.x <= 13), "notch inside the area");
        K::StairOptions only = o;
        only.west = false;
        for (const auto &sp : K::stairs(in, only).spots) CHECK(!sp.west, "north only when asked");
        CHECK(sameSpots(K::stairs(in, o), K::stairs(in, o)), "deterministic");
        K::StairIds ids;
        ids.north = 1;
        ids.top = 2;
        CHECK(K::stairs(in, K::StairOptions(), ids).spots[0].stairsId == 1, "ids from the caller");

        // refusals, each naming the rule
        K::StairInput none = in;
        none.upperArea.assign(320, 0);
        none.upperWalk.assign(320, 0);
        const K::StairResult rn = K::stairs(none, K::StairOptions());
        CHECK(rn.spots.empty() && rn.reason.find("no upper area") == 0 && !rn.reasonPt.empty(), "no upper area");
        K::StairInput deep = in;
        deep.lowerWalk.assign(320, 0);
        CHECK(K::stairs(deep, K::StairOptions()).reason.find("landing") != std::string::npos, "no landing");
        K::StairInput lip = in;
        lip.upperWalk.assign(320, 0);
        CHECK(K::stairs(lip, K::StairOptions()).reason.find("arrival") != std::string::npos, "no arrival");
        K::StairInput narrow;
        narrow.w = 20;
        narrow.h = 16;
        narrow.upperArea = rect(20, 16, 10, 3, 10, 9);
        narrow.upperWalk = narrow.upperArea;
        narrow.lowerWalk.assign(320, 1);
        CHECK(K::stairs(narrow, K::StairOptions()).reason.find("three tiles") != std::string::npos, "notch too narrow");
        K::StairInput taken = in;
        taken.busy = rect(20, 16, 0, 0, 19, 9);
        CHECK(K::stairs(taken, K::StairOptions()).reason.find("busy") != std::string::npos, "busy tiles");
        K::StairInput bad = in;
        bad.lowerWalk.pop_back();
        CHECK(!K::stairs(bad, K::StairOptions()).reason.empty(), "wrong size named");
    }
    // (b) teleports
    {
        K::Floors f;
        f.x0 = 100;
        f.y0 = 200;
        f.w = 10;
        f.h = 10;
        f.walk[7] = rect(10, 10, 0, 0, 9, 9);
        f.walk[8] = rect(10, 10, 2, 2, 5, 5);
        const K::TeleportResult r = K::teleports(f, {103, 203, 7}, {104, 204, 8});
        CHECK(r.ok && r.teleports.size() == 2, "a pair");
        CHECK(r.ok && r.teleports[0].dest == (K::Pos{104, 205, 8}) && r.teleports[1].dest == (K::Pos{103, 204, 7}),
              "each lands south of the other");
        // on the south edge of a floor: east next
        const K::TeleportResult e = K::teleports(f, {103, 203, 7}, {104, 205, 8});
        CHECK(e.ok && e.teleports[0].dest == (K::Pos{105, 205, 8}), "south blocked: east");
        // neighbours on one floor: the other teleport tile is never a landing
        const K::TeleportResult nb = K::teleports(f, {103, 203, 7}, {103, 202, 7});
        CHECK(nb.ok && !(nb.teleports[0].dest == (K::Pos{103, 203, 7})) && !(nb.teleports[1].dest == (K::Pos{103, 202, 7})),
              "never lands on a teleport");
        // refusals
        CHECK(!K::teleports(f, {103, 203, 7}, {103, 203, 7}).ok, "same tile refused");
        CHECK(!K::teleports(f, {103, 203, 7}, {100, 200, 8}).ok, "not walkable refused");
        K::Floors lone = f;
        lone.walk[8] = rect(10, 10, 4, 4, 4, 4); // one tile: no neighbour
        const K::TeleportResult nf = K::teleports(lone, {103, 203, 7}, {104, 204, 8});
        CHECK(!nf.ok && nf.reason.find("no free walkable tile beside") != std::string::npos && nf.teleports.empty(),
              "no free neighbour refused");
        const K::TeleportResult ow = K::teleports(lone, {103, 203, 7}, {104, 204, 8}, true);
        CHECK(ow.ok && ow.teleports.size() == 1 && ow.teleports[0].dest == (K::Pos{104, 204, 8}), "one way lands on B");
        K::Floors busy = f;
        busy.busy[8] = rect(10, 10, 4, 5, 4, 5);
        const K::TeleportResult bz = K::teleports(busy, {103, 203, 7}, {104, 204, 8});
        CHECK(bz.ok && bz.teleports[0].dest == (K::Pos{105, 204, 8}), "a busy tile skipped");
        const K::TeleportResult again = K::teleports(f, {103, 203, 7}, {104, 204, 8});
        CHECK(again.ok && again.teleports[0].dest == r.teleports[0].dest && again.teleports[1].dest == r.teleports[1].dest,
              "deterministic");
    }
    // (c) hole and ladder
    {
        K::Floors f;
        f.w = 12;
        f.h = 12;
        f.walk[7] = rect(12, 12, 0, 0, 11, 11);
        f.walk[8] = rect(12, 12, 6, 6, 9, 9);
        const K::LadderResult r = K::ladder(f, 7, 7, 7);
        CHECK(r.ok && r.ladder == (K::Pos{7, 7, 8}) && r.up == (K::Pos{7, 8, 7}) && r.holeId == 8972 && r.ladderId == 1386,
              "hole above, ladder below, up to the south");
        const K::LadderResult no = K::ladder(f, 2, 2, 7);
        CHECK(!no.ok && no.reason.find("below the hole") != std::string::npos, "nothing below refused");
        K::Floors edge = f;
        edge.walk[7] = rect(12, 12, 0, 0, 11, 7);
        CHECK(!K::ladder(edge, 7, 7, 7).ok && K::ladder(edge, 7, 7, 7).reason.find("south of the hole") != std::string::npos,
              "no tile south refused");
        const K::LadderResult near = K::nearestLadder(f, 2, 2, 7, 8);
        CHECK(near.ok && near.hole.x == 6 && near.hole.y == 6, "nearest spot");
        const K::LadderResult far = K::nearestLadder(f, 0, 0, 7, 3);
        CHECK(!far.ok && far.reason.find("within 3 tiles") != std::string::npos, "none near refused");
        const K::LadderResult again = K::nearestLadder(f, 2, 2, 7, 8);
        CHECK(again.hole == near.hole, "deterministic");
    }
    CHECK(std::string(K::ladderLabel().pt) == "Buraco e escada de mão para baixo...", "pt-BR label");

    if (fails) {
        std::printf("link core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("link core: all checks passed\n");
    return 0;
}
