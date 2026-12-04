// Test of the plateau core of the map editor: cindersplateau.h (with cindersjson.h and cinderstilecore.h of 0040).
// Synthetic regions only: a rectangle with one to three ramps, the cliff and lip pieces, the notch, reach on the
// top from every ramp, a part no ramp reaches, a diamond with no straight edge, a region too small, the face pieces
// of a later pair, determinism and bad input. Run from the repository root.

#include "cindersplateau.h"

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

namespace P = cinders_plateau;

static const int GRASS = 4526;

static P::Input box(int w, int h, int x0, int y0, int x1, int y1)
{
    P::Input in;
    in.w = w;
    in.h = h;
    in.mask.assign(size_t(w * h), 0);
    in.groundBelow.assign(size_t(w * h), GRASS);
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) in.mask[size_t(y * w + x)] = 1;
    return in;
}

static const P::TileOut &cell(const P::Floor &f, int w, int x, int y) { return f.cells[size_t(y * w + x)]; }

static bool hasItem(const P::TileOut &t, int id)
{
    for (int i : t.items)
        if (i == id) return true;
    return false;
}

// the walkable top reached from some stairs grounds over the 4 neighbours
static int reachFrom(const P::Result &r, const std::vector<P::Pt> &from)
{
    std::vector<uint8_t> seen(size_t(r.w * r.h), 0);
    std::vector<P::Pt> q;
    for (const P::Pt &s : from)
        if (!seen[size_t(s.y * r.w + s.x)]) {
            seen[size_t(s.y * r.w + s.x)] = 1;
            q.push_back(s);
        }
    int got = 0;
    const int DX[4] = {0, 1, 0, -1}, DY[4] = {-1, 0, 1, 0};
    for (size_t k = 0; k < q.size(); ++k) {
        const P::TileOut &t = cell(r.top, r.w, q[k].x, q[k].y);
        if (t.role != P::RoleStairsTop) ++got;
        for (int d = 0; d < 4; ++d) {
            const int nx = q[k].x + DX[d], ny = q[k].y + DY[d];
            if (nx < 0 || ny < 0 || nx >= r.w || ny >= r.h) continue;
            const P::TileOut &u = cell(r.top, r.w, nx, ny);
            if (seen[size_t(ny * r.w + nx)] || !u.set || !u.walk) continue;
            seen[size_t(ny * r.w + nx)] = 1;
            q.push_back({nx, ny});
        }
    }
    return got;
}

static std::string dump(const P::Result &r)
{
    std::string s = r.summary() + "|";
    for (const P::Floor *f : {&r.below, &r.top})
        for (const P::TileOut &t : f->cells) {
            if (!t.set) continue;
            s += std::to_string(t.ground) + ":" + std::to_string(t.role) + (t.walk ? "w" : "b");
            for (int i : t.items) s += "," + std::to_string(i);
            s += ";";
        }
    return s;
}

static void checkPlateau(const P::Result &r, const P::Input &in, const P::Options &o, const std::string &name, bool joined = true)
{
    CHECK(r.ok, name + ": ok");
    const int w = r.w;
    auto inG = [&](int x, int y) { return x >= 0 && y >= 0 && x < r.w && y < r.h && in.mask[size_t(y * w + x)]; };
    // ramps: only on south (north stairs) and east (west stairs) edges, the right ids
    for (const P::Ramp &rp : r.ramps) {
        const P::TileOut &low = cell(r.below, w, rp.at.x, rp.at.y), &up = cell(r.top, w, rp.at.x, rp.at.y);
        if (rp.heading == 'n') {
            CHECK(inG(rp.at.x, rp.at.y) && !inG(rp.at.x, rp.at.y + 1), name + ": a north ramp on a south edge");
            CHECK(low.items.size() == 1 && low.items[0] == o.stairsNorth, name + ": stone stairs up north below");
            CHECK(rp.landing == (P::Pt{rp.at.x, rp.at.y + 1}) && rp.arrival == (P::Pt{rp.at.x, rp.at.y - 1}), name + ": north landing and arrival");
            // the notch: the two tiles beside the stairs are no cliff below
            CHECK(cell(r.below, w, rp.at.x - 1, rp.at.y).ground != o.cliffGround && cell(r.below, w, rp.at.x + 1, rp.at.y).ground != o.cliffGround,
                  name + ": notch three wide");
        } else {
            CHECK(rp.heading == 'w', name + ": only north and west stairs");
            CHECK(inG(rp.at.x, rp.at.y) && !inG(rp.at.x + 1, rp.at.y), name + ": a west ramp on an east edge");
            CHECK(low.items.size() == 1 && low.items[0] == o.stairsWest, name + ": stone stairs up west below");
            CHECK(rp.landing == (P::Pt{rp.at.x + 1, rp.at.y}) && rp.arrival == (P::Pt{rp.at.x - 1, rp.at.y}), name + ": west landing and arrival");
        }
        CHECK(low.role == P::RoleStairs && low.walk && low.clearItems, name + ": the stairs tile cleared");
        CHECK(up.ground == o.stairsTop && up.items.empty() && up.walk, name + ": the stairs ground above, bare");
        const P::TileOut &land = cell(r.below, w, rp.landing.x, rp.landing.y), &arr = cell(r.top, w, rp.arrival.x, rp.arrival.y);
        CHECK(land.walk && land.items.empty() && land.clearItems && land.role == P::RoleLanding, name + ": landing kept clear");
        CHECK(arr.walk && arr.items.empty() && arr.clearItems, name + ": arrival kept clear");
        // a joined top is reached from every ramp, all of it
        CHECK(!joined || reachFrom(r, {rp.at}) == r.topWalkable, name + ": every walkable top tile from the ramp at " + std::to_string(rp.at.x)
                                                       + "," + std::to_string(rp.at.y));
    }
    // the lip is closed except at the ramps: a top tile next to the outside is not walkable, or the stairs ground
    int open = 0, walkTop = 0;
    for (int y = 0; y < r.h; ++y)
        for (int x = 0; x < r.w; ++x) {
            const P::TileOut &t = cell(r.top, w, x, y);
            if (!t.set) continue;
            CHECK(inG(x, y), name + ": nothing built off the footprint");
            if (t.walk && t.role != P::RoleStairsTop) ++walkTop;
            bool edge = false;
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                    if (!inG(x + dx, y + dy) || !cell(r.top, w, x + dx, y + dy).set) edge = true;
            if (edge && t.walk && t.role != P::RoleStairsTop) ++open;
            if (t.role == P::RoleLip) CHECK(t.ground == o.cliffGround && !t.walk, name + ": lip of cliff ground");
            if (t.role == P::RoleTop) CHECK(t.ground == GRASS && t.items.empty(), name + ": the top keeps the ground below");
            if (t.role == P::RoleLipEdge || t.role == P::RoleNotchSide) CHECK(!t.walk && !t.items.empty(), name + ": lip pieces block");
        }
    CHECK(open == 0, name + ": the lip is closed except at the ramps");
    std::vector<P::Pt> all;
    for (const P::Ramp &rp : r.ramps) all.push_back(rp.at);
    CHECK(reachFrom(r, all) == r.topWalkable, name + ": every walkable top tile reached from a ramp");
    CHECK(walkTop == r.topWalkable && r.topWalkable >= o.minTop, name + ": walkable top counted");
    // below: the cliff face is cliff ground, the foot carries gravel and blocks
    const std::array<int, 13> gravel = P::gravelSet();
    for (int y = 0; y < r.h; ++y)
        for (int x = 0; x < r.w; ++x) {
            const P::TileOut &t = cell(r.below, w, x, y);
            if (t.role == P::RoleFace) CHECK(t.ground == o.cliffGround && !t.walk && inG(x, y), name + ": face");
            if (t.role == P::RoleFoot) {
                bool ok = !t.walk && !inG(x, y) && !t.items.empty();
                for (int id : t.items) ok = ok && std::find(gravel.begin() + 1, gravel.end(), id) != gravel.end();
                CHECK(ok, name + ": foot of gravel pieces");
            }
            if (inG(x, y) && t.role != P::RoleFace) CHECK(t.role == P::RoleStairs || t.role == P::RoleNotchSide, name + ": only notches in the face");
        }
}

static void testRect()
{
    P::Input in = box(40, 36, 8, 6, 27, 21); // 20 x 16
    for (int k = 1; k <= 3; ++k) {
        P::Options o;
        o.ramps = k;
        o.seed = 5;
        const P::Result r = P::raise(in, o);
        checkPlateau(r, in, o, "rect, " + std::to_string(k) + " ramps");
        CHECK(int(r.ramps.size()) == k, "rect: " + std::to_string(k) + " ramps placed");
        CHECK(r.footprint == 320 && r.filled == 0, "rect footprint");
        // the first ramp: the longest straight edge is the south one (20 tiles), from its middle
        CHECK(!r.ramps.empty() && r.ramps[0].heading == 'n' && r.ramps[0].edgeRun == 20 && r.ramps[0].at.y == 21, "longest edge first");
        if (k >= 2) CHECK(r.ramps[1].heading == 'w' && r.ramps[1].at.x == 27 && r.ramps[1].edgeRun == 16, "then the east edge");
        // spacing
        for (size_t a = 0; a < r.ramps.size(); ++a)
            for (size_t b = a + 1; b < r.ramps.size(); ++b)
                CHECK(std::max(std::abs(r.ramps[a].at.x - r.ramps[b].at.x), std::abs(r.ramps[a].at.y - r.ramps[b].at.y)) >= 3, "ramps apart");
        CHECK(P::raise(in, o).summary() == r.summary() && dump(P::raise(in, o)) == dump(r), "deterministic");
    }
    // the cliff foot: the tile south-east of the footprint's corner (28, 22) takes cnw (the cliff to its north-west)
    P::Options o;
    const P::Result r = P::raise(in, o);
    CHECK(hasItem(cell(r.below, 40, 28, 22), P::gravelSet()[5]), "foot corner piece cnw at the south-east");
    CHECK(hasItem(cell(r.below, 40, 15, 22), P::gravelSet()[1]) || cell(r.below, 40, 15, 22).role == P::RoleLanding,
          "foot piece n south of the cliff");
    CHECK(r.summary(true).find("platô de 320 pisos") == 0, "summary pt-BR: " + r.summary(true));
    CHECK(r.summary().find("1 ramp (north)") != std::string::npos, "summary: " + r.summary());

    // a top ground of its own, a lip set of its own
    P::Options own;
    own.topGround = 103;
    for (int i = 1; i < 13; ++i) own.lipSet[size_t(i)] = 9000 + i;
    P::Input bare = in;
    bare.groundBelow.clear();
    const P::Result ro = P::raise(bare, own);
    CHECK(ro.ok && cell(ro.top, 40, 17, 13).ground == 103, "top ground by id");
    CHECK(hasItem(cell(ro.top, 40, 9, 7), 9000 + 9), "lip set of its own: dnw inside the north-west corner");
}

static void testUnreached()
{
    // two blocks joined by a neck 3 wide: the lip and its pieces close the neck, one ramp reaches one block only
    P::Input in = box(60, 30, 4, 4, 21, 21);
    for (int y = 4; y <= 21; ++y)
        for (int x = 36; x <= 53; ++x) in.mask[size_t(y * 60 + x)] = 1;
    for (int y = 11; y <= 13; ++y)
        for (int x = 22; x <= 35; ++x) in.mask[size_t(y * 60 + x)] = 1;
    P::Options o;
    o.ramps = 1;
    const P::Result r = P::raise(in, o);
    checkPlateau(r, in, o, "neck");
    CHECK(r.filled > 0, "a part no ramp reaches became rock: " + std::to_string(r.filled));
    bool named = false;
    for (const std::string &n : r.notes) named = named || n.find("no ramp reaches") != std::string::npos;
    CHECK(named, "the filled part is named");
    // two ramps: one in each block, nothing filled
    o.ramps = 2;
    const P::Result r2 = P::raise(in, o);
    checkPlateau(r2, in, o, "neck, 2 ramps", false);
    CHECK(r2.filled == 0, "two ramps: nothing filled");
    CHECK(r2.ramps.size() == 2, "two ramps");
}

static void testRefused()
{
    // too small: 6 x 6 leaves 4 tiles inside the lip and its pieces
    P::Result r = P::raise(box(20, 20, 5, 5, 10, 10), P::Options());
    CHECK(!r.ok && !r.notes.empty() && r.notes.back().find("too small") != std::string::npos, "a small region refused");
    CHECK(r.ramps.empty(), "no ramp on a refused plateau");
    for (const P::TileOut &t : r.below.cells) CHECK(!t.set, "nothing laid on a refused plateau");
    // a diamond: no south or east edge straight over 5 tiles
    P::Input d;
    d.w = d.h = 40;
    d.mask.assign(1600, 0);
    d.groundBelow.assign(1600, GRASS);
    for (int y = 0; y < 40; ++y)
        for (int x = 0; x < 40; ++x)
            if (std::abs(x - 20) + std::abs(y - 20) <= 14) d.mask[size_t(y * 40 + x)] = 1;
    r = P::raise(d, P::Options());
    CHECK(!r.ok && r.notes.back().find("no ramp fits") != std::string::npos, "a diamond has no ramp edge");
    // a south edge over water (the floor below not walkable): no ramp there
    P::Input wet = box(40, 36, 8, 6, 27, 21);
    wet.floorWalk.assign(size_t(40 * 36), 1);
    for (int x = 0; x < 40; ++x) wet.floorWalk[size_t(22 * 40 + x)] = 0;
    P::Options o;
    o.ramps = 2;
    r = P::raise(wet, o);
    CHECK(r.ok && r.ramps.size() == 2, "the east edge still takes ramps");
    for (const P::Ramp &rp : r.ramps) CHECK(rp.heading == 'w', "no ramp onto water");
    // nothing selected, masks of the wrong size, no top ground
    P::Input none = box(20, 20, 0, 0, -1, -1);
    CHECK(!P::raise(none, P::Options()).ok, "nothing selected");
    P::Input bad = box(20, 20, 2, 2, 15, 15);
    bad.floorWalk.assign(7, 1);
    CHECK(!P::raise(bad, P::Options()).ok, "masks of the wrong size");
    P::Input noGround = box(20, 20, 2, 2, 15, 15);
    noGround.groundBelow.clear();
    r = P::raise(noGround, P::Options());
    CHECK(!r.ok && r.notes[0].find("no top ground") == 0, "no top ground named");
    // a selection on the region's edge is moved in by one tile, and named
    P::Input edge = box(30, 30, 0, 0, 22, 22);
    r = P::raise(edge, P::Options());
    CHECK(r.ok && r.notes[0].find("region's edge") != std::string::npos, "edge tiles left out, named");
    P::Options many;
    many.ramps = 7;
    r = P::raise(box(40, 36, 8, 6, 27, 21), many);
    CHECK(r.ok && r.ramps.size() == 3 && r.notes[0].find("clamped to 3") != std::string::npos, "ramps clamped to 3");
}

static void testFacePieces()
{
    P::Input in = box(40, 36, 8, 6, 27, 21);
    P::Options o;
    o.ramps = 2;
    o.face.faceS[0] = 101;
    o.face.faceS[1] = 102;
    o.face.faceE[0] = 103;
    o.face.faceE[1] = 104;
    o.face.innerSE[0] = 105;
    o.face.innerSE[1] = 106;
    o.face.outerSE = 107;
    o.face.outerSW = 108;
    o.face.outerNE = 109;
    const P::Result r = P::raise(in, o);
    CHECK(r.ok, "face pieces: ok");
    CHECK(cell(r.below, 40, 27, 21).items == std::vector<int>{107}, "outer corner at the south-east");
    const P::TileOut &s = cell(r.below, 40, 12, 21);
    CHECK(s.items.size() == 1 && (s.items[0] == 101 || s.items[0] == 102), "south face");
    const P::TileOut &e = cell(r.below, 40, 27, 9);
    CHECK(e.items.size() == 1 && (e.items[0] == 103 || e.items[0] == 104), "east face");
    CHECK(hasItem(cell(r.below, 40, 7, 21), 108), "the south face ends west of the footprint");
    CHECK(hasItem(cell(r.below, 40, 27, 5), 109), "the east face ends north of the footprint");
    for (const P::Ramp &rp : r.ramps) {
        const P::TileOut &st = cell(r.below, 40, rp.at.x, rp.at.y);
        CHECK(st.items.size() == 1 && st.items[0] == rp.stairsId, "no face piece on the stairs");
    }
    // the variants alternate along the face
    int a = 0, b = 0;
    for (int x = 8; x <= 26; ++x) {
        const P::TileOut &t = cell(r.below, 40, x, 21);
        if (hasItem(t, 101)) ++a;
        if (hasItem(t, 102)) ++b;
    }
    CHECK(a > 3 && b > 3, "both south face variants");
    CHECK(std::string(P::roleLabel(P::RoleLip).pt) == "borda" && std::string(P::menuLabel().en) == "Raise as Plateau...", "labels");
}

int main()
{
    testRect();
    testUnreached();
    testRefused();
    testFacePieces();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("plateau core: all checks passed\n");
    return 0;
}
