// Test of "Join neighbours" of the map editor: cindersjoinedge.h (patch 0170, O884). Synthetic areas with a ring of
// map tiles round them: a road on two sides is joined across, a lone river runs on to the far side, a road meets the
// road already inside, a lone road runs to the middle, a wall with one gap is passed through the gap and never
// painted, the outside ground feathers in (most on the first row, none past the seam), a mask keeps the work inside,
// the switches, the same seed gives the same result.

#include "cindersjoinedge.h"

#include <cstdio>
#include <set>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace J = cinders_joinedge;

constexpr int GRASS = 100, SAND = 200, ROAD = 300, WATER = 400, ROCK = 500;

static J::Input area(int w, int h, int inside = SAND, int outside = GRASS)
{
    J::Input in;
    in.w = w;
    in.h = h;
    in.ring = 4;
    in.resize();
    for (int y = -in.ring; y < h + in.ring; ++y)
        for (int x = -in.ring; x < w + in.ring; ++x) in.at(x, y) = {in.inArea(x, y) ? inside : outside, J::Ground};
    return in;
}

// the cells of the result laid over the input
static J::Input after(const J::Input &in, const J::Result &r)
{
    J::Input out = in;
    for (const J::Change &c : r.changes) out.at(c.x, c.y) = {c.ground, c.kind};
    return out;
}

// cells of a kind reachable inside the area from (x, y) over that kind (4-neighbour)
static std::set<std::pair<int, int>> reach(const J::Input &in, int x, int y, uint8_t kind)
{
    std::set<std::pair<int, int>> seen;
    std::vector<std::pair<int, int>> st{{x, y}};
    while (!st.empty()) {
        auto p = st.back();
        st.pop_back();
        if (!in.inArea(p.first, p.second) || in.at(p.first, p.second).kind != kind || seen.count(p)) continue;
        seen.insert(p);
        st.push_back({p.first + 1, p.second});
        st.push_back({p.first - 1, p.second});
        st.push_back({p.first, p.second + 1});
        st.push_back({p.first, p.second - 1});
    }
    return seen;
}

static void testRoadAcross()
{
    J::Input in = area(30, 24);
    for (int x = -4; x < 0; ++x)
        for (int y = 9; y <= 11; ++y) in.at(x, y) = {ROAD, J::Road};
    for (int x = 30; x < 34; ++x)
        for (int y = 14; y <= 16; ++y) in.at(x, y) = {ROAD, J::Road};
    const J::Result r = J::join(in);
    CHECK(r.crossings.size() == 2, "two road crossings");
    CHECK(r.crossings[0].width == 3, "the crossing is 3 wide");
    CHECK(r.crossings[0].how == "pair" && r.crossings[1].how == "pair", "joined to each other");
    const J::Input out = after(in, r);
    const auto road = reach(out, 0, 10, J::Road);
    CHECK(road.count({29, 15}) == 1, "the road reaches the far side");
    CHECK(r.roadTiles >= 30 * 3, "a road three wide across");
    for (const J::Change &c : r.changes) CHECK(in.inArea(c.x, c.y), "changes stay in the area");
}

static void testRiverAcross()
{
    J::Input in = area(20, 26);
    for (int y = -4; y < 0; ++y)
        for (int x = 8; x <= 9; ++x) in.at(x, y) = {WATER, J::Water};
    const J::Result r = J::join(in);
    CHECK(r.crossings.size() == 1 && r.crossings[0].how == "across", "a lone river runs across");
    CHECK(r.crossings[0].dy == 1, "it enters southward");
    const J::Input out = after(in, r);
    const auto water = reach(out, r.crossings[0].x, 0, J::Water);
    bool south = false;
    for (const auto &p : water) south = south || p.second == 25;
    CHECK(south, "the river leaves at the south edge");
    CHECK(r.waterTiles >= 26 * 2, "two wide");
}

static void testRoadToInside()
{
    J::Input in = area(24, 24);
    for (int y = 12; y <= 13; ++y)
        for (int x = 4; x < 20; ++x) in.at(x, y) = {ROAD, J::Road};
    for (int y = -4; y < 0; ++y) in.at(6, y) = {ROAD, J::Road};
    const J::Result r = J::join(in);
    CHECK(r.crossings.size() == 1 && r.crossings[0].how == "inside", "joins the road inside");
    const J::Input out = after(in, r);
    CHECK(reach(out, 6, 0, J::Road).count({15, 12}) == 1, "one road network");
}

static void testRoadToMiddle()
{
    J::Input in = area(21, 21);
    for (int x = 21; x < 25; ++x) in.at(x, 3) = {ROAD, J::Road};
    const J::Result r = J::join(in);
    CHECK(r.crossings.size() == 1 && r.crossings[0].how == "middle", "a lone road runs to the middle");
    CHECK(r.crossings[0].dx == -1, "it enters westward");
    const J::Input out = after(in, r);
    const auto road = reach(out, 20, 3, J::Road);
    bool middle = false;
    for (const auto &p : road) middle = middle || (std::abs(p.first - 10) + std::abs(p.second - 10) <= 1);
    CHECK(middle, "reaches the middle");
}

static void testWallGap()
{
    J::Input in = area(30, 20);
    for (int y = 0; y < 20; ++y)
        if (y != 16) in.at(15, y) = {ROCK, J::Blocked};
    for (int x = -4; x < 0; ++x) in.at(x, 3) = {ROAD, J::Road};
    for (int x = 30; x < 34; ++x) in.at(x, 3) = {ROAD, J::Road};
    const J::Result r = J::join(in);
    for (const J::Change &c : r.changes) CHECK(in.at(c.x, c.y).kind != J::Blocked, "a blocked tile is never painted");
    const J::Input out = after(in, r);
    CHECK(out.at(15, 16).kind == J::Road, "the road goes through the gap");
    CHECK(reach(out, 0, 3, J::Road).count({29, 3}) == 1, "and on to the far side");
}

static void testFeather()
{
    J::Input in = area(40, 40);
    in.seed = 7;
    const J::Result r = J::join(in);
    const J::Input out = after(in, r);
    int row0 = 0, row1 = 0, past = 0, total0 = 0;
    for (int x = 4; x < 36; ++x) {
        row0 += out.at(x, 0).ground == GRASS;
        row1 += out.at(x, 2).ground == GRASS;
        ++total0;
    }
    for (int y = 4; y < 36; ++y)
        for (int x = 4; x < 36; ++x) past += out.at(x, y).ground == GRASS;
    CHECK(row0 > total0 / 3, "most of the first row takes the outside ground (" + std::to_string(row0) + ")");
    CHECK(row1 < row0, "fewer further in");
    CHECK(past == 0, "nothing past the seam");
    CHECK(r.groundTiles == static_cast<int>(r.changes.size()), "only ground changes");
    J::Input off = in;
    off.grounds = false;
    CHECK(J::join(off).changes.empty(), "grounds off: nothing");
}

static void testMaskAndSwitches()
{
    J::Input in = area(20, 20);
    in.mask.assign(400, 0);
    for (int y = 0; y < 20; ++y)
        for (int x = 0; x < 20; ++x) in.mask[static_cast<size_t>(y) * 20 + x] = (x < 10 || y >= 10) ? 1 : 0;
    // the cells outside the mask are map cells now: grass
    for (int y = 0; y < 20; ++y)
        for (int x = 0; x < 20; ++x)
            if (!in.inArea(x, y)) in.at(x, y) = {GRASS, J::Ground};
    for (int y = -4; y < 0; ++y) in.at(3, y) = {ROAD, J::Road};
    const J::Result r = J::join(in);
    for (const J::Change &c : r.changes) CHECK(in.inArea(c.x, c.y), "the mask holds the work");
    CHECK(r.roadTiles > 0, "the road comes in");
    J::Input noRoads = in;
    noRoads.roads = false;
    noRoads.grounds = false;
    CHECK(J::join(noRoads).changes.empty(), "roads off: no road");
}

static void testAlreadyAndDeterminism()
{
    J::Input in = area(16, 16);
    for (int y = -4; y < 16; ++y) in.at(5, y) = {ROAD, J::Road};
    in.grounds = false;
    J::Result r = J::join(in);
    CHECK(r.crossings.size() >= 1 && r.crossings[0].how == "already", "a road that goes on already is left");
    J::Input a = area(30, 30), b = area(30, 30);
    for (J::Input *p : {&a, &b})
        for (int y = -4; y < 0; ++y) p->at(12, y) = {WATER, J::Water};
    a.seed = b.seed = 42;
    const J::Result ra = J::join(a), rb = J::join(b);
    CHECK(ra.changes.size() == rb.changes.size(), "same seed, same changes");
    bool same = ra.changes.size() == rb.changes.size();
    for (size_t i = 0; same && i < ra.changes.size(); ++i)
        same = ra.changes[i].x == rb.changes[i].x && ra.changes[i].y == rb.changes[i].y;
    CHECK(same, "cell for cell");
    b.seed = 43;
    const J::Result rc = J::join(b);
    bool differs = rc.changes.size() != ra.changes.size();
    for (size_t i = 0; !differs && i < ra.changes.size(); ++i) differs = ra.changes[i].x != rc.changes[i].x;
    CHECK(differs, "another seed meanders another way");
    CHECK(J::summary(ra, false).find("crossings joined") != std::string::npos, "summary EN");
    CHECK(J::summary(ra, true).find("travessias unidas") != std::string::npos, "summary pt-BR");
    CHECK(std::string(J::menuLabel().pt) == "Continuar vizinhos" && std::string(J::optionLabel().en) == "Join neighbours", "labels");
}

int main()
{
    testRoadAcross();
    testRiverAcross();
    testRoadToInside();
    testRoadToMiddle();
    testWallGap();
    testFeather();
    testMaskAndSwitches();
    testAlreadyAndDeterminism();
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("joinedge core: all checks passed\n");
    return 0;
}
