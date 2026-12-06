// Test of "Join neighbours" of the map editor: cindersjoinedge.h (patch 0170, O884). Synthetic areas with a ring of
// map tiles round them: a road on two sides is joined across, a lone river runs on to the far side, a road meets the
// road already inside, a lone road runs to the middle, a wall with one gap is passed through the gap and never
// painted, the outside ground feathers in (most on the first row, none past the seam), a mask keeps the work inside,
// the switches, the same seed gives the same result. The seam (O884 follow-up): the border pieces round the seam are
// the 12-piece set by neighbour mask, checked with the map lint (cindersmaplint.h, held to audit_map_tiles.py: no
// ORPHAN_BORDER) and piece by piece; the border of the ground that stood in the box before goes; a river that runs on
// over the seam has no shore across itself.

#include "cindersjoinedge.h"
#include "cindersmaplint.h"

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

// ------------------------------------------------------------------ the seam (O884 follow-up)

// grass (z 100) and the road (z 200) have border sets; sand (z 50), water and rock none
static cinders_tile::GroundTable seamTable()
{
    cinders_tile::GroundTable t;
    cinders_tile::GroundDef sand{"sand", 50, {{SAND, 1}}, "", {}};
    cinders_tile::GroundDef grass{"grass", 100, {{GRASS, 1}}, "grass_edge", {}};
    cinders_tile::GroundDef road{"road", 200, {{ROAD, 1}}, "road_edge", {}};
    for (int k = 1; k < 13; ++k) {
        grass.slots[static_cast<size_t>(k)] = 1000 + k;
        road.slots[static_cast<size_t>(k)] = 3000 + k;
    }
    t.grounds = {sand, grass, road};
    return t;
}

static std::map<std::string, int> seamShore()
{
    std::map<std::string, int> m;
    int id = 4100;
    for (const char *n : {"n", "e", "s", "w", "ne", "nw", "se", "sw", "in_ns", "in_ew", "in_ne", "in_nw", "in_se", "in_sw",
                          "in_nse", "in_new", "in_nsw", "in_sew", "in_nsew"})
        m[n] = ++id;
    return m;
}

// the lint view of a window: ground and border pieces per cell
struct SeamLint {
    cinders_maplint::MemoryTiles tiles;
    cinders_maplint::MemoryItems items;
    cinders_maplint::Tables tables;
    explicit SeamLint(const cinders_tile::GroundTable &t)
    {
        for (int id : {GRASS, SAND, ROAD, WATER, ROCK}) items.facts_[id] = {true, true, id == ROCK, false, false, false, false};
        for (const auto &g : t.grounds)
            for (int k = 1; k < 13; ++k) {
                const int pid = g.slots[static_cast<size_t>(k)];
                if (pid <= 0) continue;
                items.facts_[pid] = {true, false, false, false, false, false, true};
                cinders_maplint::Tables::Piece pc;
                pc.name = cinders_tile::slotNames()[static_cast<size_t>(k)];
                pc.overGrounds = {g.ids.front().first};
                tables.borders[pid].push_back(pc);
            }
    }
    void put(int x, int y, int ground, const std::vector<int> &pieces)
    {
        cinders_maplint::LintTile &t = tiles.put(x, y, 7);
        t.items = {ground};
        t.items.insert(t.items.end(), pieces.begin(), pieces.end());
    }
    int orphans() const
    {
        cinders_maplint::Linter l(tiles, items, tables);
        int n = 0;
        for (const auto &f : l.lintTiles())
            if (f.code == "ORPHAN_BORDER") ++n;
        return n;
    }
};

// the pieces a cell must carry by the 12-piece rule, worked out here from the neighbours alone
static std::vector<int> wantPieces(const J::Seam &sm, const cinders_tile::GroundTable &t, int x, int y)
{
    auto gi = [&](int ax, int ay) { return sm.in(ax, ay) ? t.ofId(sm.cells[sm.index(ax, ay)].ground) : -1; };
    const int me = gi(x, y);
    const int z = me >= 0 ? t.grounds[static_cast<size_t>(me)].zorder : -2147483647;
    std::vector<int> out;
    for (int o = 0; o < static_cast<int>(t.grounds.size()); ++o) {
        const auto &g = t.grounds[static_cast<size_t>(o)];
        if (o == me || g.border.empty() || g.zorder <= z) continue;
        auto is = [&](int dx, int dy) { return gi(x + dx, y + dy) == o; };
        for (const std::string &p : cinders_tile::borderPieces(is(0, -1), is(1, 0), is(0, 1), is(-1, 0), is(1, -1), is(-1, -1), is(1, 1), is(-1, 1)))
            out.push_back(g.slots[static_cast<size_t>(cinders_tile::borderSlot(p))]);
    }
    std::sort(out.begin(), out.end());
    return out;
}

static void testSeamBorders()
{
    const cinders_tile::GroundTable t = seamTable();
    // Generate here's case: the box held a road plaza, so the grass round it carries road edge pieces; the new area
    // is sand with a road that leaves it to the west, where a road runs on outside
    J::Input before = area(12, 10, ROAD, GRASS);
    J::Input in = area(12, 10, SAND, GRASS);
    for (int x = -4; x < 0; ++x) {
        in.at(x, 4) = {ROAD, J::Road};
        before.at(x, 4) = {ROAD, J::Road};
    }
    const J::Result r = J::join(in);
    const J::Seam sm = J::seam(in, r, t, seamShore());
    CHECK(sm.redone > 0 && sm.borderPieces > 0, "the seam is made again");
    // before the fix: the ring kept the pieces of the plaza, the area got its pieces from the area alone
    {
        std::vector<int> g(before.cells.size(), -1);
        for (size_t i = 0; i < g.size(); ++i) g[i] = t.ofId(before.cells[i].ground);
        const cinders_tile::Borderized old = cinders_tile::borderize(t, g, before.stride(), before.h + 2 * before.ring, 1);
        std::vector<int> ga(static_cast<size_t>(in.w) * in.h);
        for (int y = 0; y < in.h; ++y)
            for (int x = 0; x < in.w; ++x) ga[static_cast<size_t>(y) * in.w + x] = t.ofId(sm.cells[sm.index(x, y)].ground);
        const cinders_tile::Borderized inner = cinders_tile::borderize(t, ga, in.w, in.h, 1);
        SeamLint lint(t);
        int missing = 0;
        for (int y = -in.ring + 1; y < in.h + in.ring - 1; ++y)
            for (int x = -in.ring + 1; x < in.w + in.ring - 1; ++x) {
                const size_t i = sm.index(x, y);
                std::vector<int> pieces = in.inArea(x, y) ? inner.borders[static_cast<size_t>(y) * in.w + x] : old.borders[i];
                lint.put(x, y, sm.cells[i].ground, pieces);
                std::sort(pieces.begin(), pieces.end());
                if (sm.redo[i] && pieces != wantPieces(sm, t, x, y)) ++missing;
            }
        CHECK(lint.orphans() > 0 && missing > 0, "before the fix the seam has orphan and missing border pieces");
    }
    // after: every cell of the window as the seam leaves it (the cells further out keep a border of their own)
    {
        std::vector<int> g(sm.cells.size(), -1);
        for (size_t i = 0; i < g.size(); ++i) g[i] = t.ofId(sm.cells[i].ground);
        const cinders_tile::Borderized rest = cinders_tile::borderize(t, g, sm.stride, sm.rows, 1);
        SeamLint lint(t);
        int wrong = 0, kept = 0;
        for (int y = -in.ring + 1; y < in.h + in.ring - 1; ++y)
            for (int x = -in.ring + 1; x < in.w + in.ring - 1; ++x) {
                const size_t i = sm.index(x, y);
                std::vector<int> pieces = sm.redo[i] ? sm.borders[i] : rest.borders[i];
                lint.put(x, y, sm.cells[i].ground, pieces);
                std::sort(pieces.begin(), pieces.end());
                if (sm.redo[i] && pieces != wantPieces(sm, t, x, y)) ++wrong;
                if (!in.inArea(x, y) && sm.cells[i].ground != in.cells[i].ground) ++kept;
            }
        CHECK(lint.orphans() == 0, "no orphan border at the seam (the audit's ORPHAN_BORDER)");
        CHECK(wrong == 0, "every seam cell carries the 12-piece set of its neighbour mask");
        CHECK(kept == 0, "the ground outside the area is kept");
        // the road edge goes on with the road: a sand cell beside the joined road carries road edge pieces
        bool edge = false;
        for (int x = 0; x < 3; ++x)
            for (int id : sm.borders[sm.index(x, 3)]) edge = edge || (id > 3000 && id < 3013);
        CHECK(edge, "the road's edge pieces run on into the area");
    }
}

static void testSeamShores()
{
    const cinders_tile::GroundTable t = seamTable();
    const std::map<std::string, int> sh = seamShore();
    // a river two wide comes down from the north and runs across the area
    J::Input in = area(14, 12, SAND, GRASS);
    for (int y = -4; y < 0; ++y)
        for (int x = 6; x <= 7; ++x) in.at(x, y) = {WATER, J::Water};
    const J::Result r = J::join(in);
    const J::Seam sm = J::seam(in, r, t, sh);
    CHECK(sm.shorePieces > 0, "the river has shores");
    // the scenario's own rule counted outside the area as land: a shore across the river at the seam
    const int northShore = sh.at("n");
    bool across = false;
    for (int x = 6; x <= 7; ++x)
        for (int id : sm.shores[sm.index(x, 0)]) across = across || id == northShore || id == sh.at("in_ns");
    CHECK(!across, "no shore across the river where it runs on over the seam");
    bool beforeAcross = J::shoreNames(true, false, false, true, true, true, false, false).front() == "in_nw";
    CHECK(beforeAcross, "the old rule (outside counts as land) gave the seam cell a shore across the river");
    // every water cell of the seam: shore pieces by its land sides, none on a cell with no land round it
    int wrong = 0;
    for (int y = -in.ring + 1; y < in.h + in.ring - 1; ++y)
        for (int x = -in.ring + 1; x < in.w + in.ring - 1; ++x) {
            const size_t i = sm.index(x, y);
            if (!sm.redo[i] || sm.cells[i].kind != J::Water) continue;
            auto land = [&](int ax, int ay) { return sm.in(ax, ay) && sm.cells[sm.index(ax, ay)].kind != J::Water; };
            std::vector<int> want;
            for (const std::string &n : J::shoreNames(land(x, y - 1), land(x + 1, y), land(x, y + 1), land(x - 1, y), land(x + 1, y - 1),
                                                      land(x - 1, y - 1), land(x + 1, y + 1), land(x - 1, y + 1)))
                want.push_back(sh.at(n));
            if (want != sm.shores[i]) ++wrong;
        }
    CHECK(wrong == 0, "every seam water cell carries the shore of its land sides");
    for (size_t i = 0; i < sm.cells.size(); ++i)
        if (sm.cells[i].kind != J::Water && !sm.shores[i].empty()) wrong = -1;
    CHECK(wrong == 0, "shore pieces only on water");
}

int main()
{
    testSeamBorders();
    testSeamShores();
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
