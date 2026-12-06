// Test of the mountain brush of the map editor (O883, patch 0146, editor/core/cindersmountain.h) on cindersplateau.h
// (0064) and cindersscenario.h (0017): the stroke's footprint (discs joined along a fast drag, the organic look),
// a stroke joining an old mountain, the cliff pieces of pair 83 by slot, a stroke with ramps through the plateau
// rule (stairs by our rule, the top reached), a stroke with no ramp (rock face below, the foot pieces, the cliff
// faces, the lip and the top ground one floor up, nothing laid outside the stroke's ring), a too thin stroke falling
// back with a note, determinism and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersmountain.h"

#include <cstdio>
#include <set>
#include <string>

namespace mt = cinders_mountain;
namespace cp = cinders_plateau;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                          \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                         \
        }                                                                                                              \
    } while (0)

static int count(const std::vector<uint8_t> &m)
{
    int n = 0;
    for (uint8_t v : m) n += v;
    return n;
}

static bool sameTiles(const mt::Result &a, const mt::Result &b)
{
    if (a.ok != b.ok || a.tiles.below.cells.size() != b.tiles.below.cells.size()) return false;
    for (size_t i = 0; i < a.tiles.below.cells.size(); ++i) {
        const cp::TileOut &x = a.tiles.below.cells[i], &y = b.tiles.below.cells[i], &u = a.tiles.top.cells[i], &v = b.tiles.top.cells[i];
        if (x.set != y.set || x.ground != y.ground || x.items != y.items || u.set != v.set || u.ground != v.ground || u.items != v.items) return false;
    }
    return true;
}

int main()
{
    const int W = 40, H = 32;

    // ---- texts
    CHECK(std::string(mt::brushLabel().pt) == "Pincel de montanha" && std::string(mt::brushLabel().en) == "Mountain brush");
    CHECK(std::string(mt::rampsLabel().pt) == "Rampas (0: nenhuma)");

    // ---- the stroke's footprint
    {
        const std::vector<uint8_t> dot = mt::strokeMask(W, H, {{10, 10}}, 2, false, 1);
        CHECK(count(dot) == 21 && dot[10 * W + 10] && dot[10 * W + 12] && !dot[12 * W + 12]);
        // a fast drag of two far points stays joined: every column between them has a cell
        const std::vector<uint8_t> drag = mt::strokeMask(W, H, {{5, 5}, {30, 20}}, 1, false, 1);
        for (int x = 5; x <= 30; ++x) {
            bool any = false;
            for (int y = 0; y < H; ++y) any = any || drag[static_cast<size_t>(y) * W + x];
            CHECK(any);
        }
        const auto org1 = mt::strokeMask(W, H, {{10, 10}, {25, 12}}, 4, true, 3), org2 = mt::strokeMask(W, H, {{10, 10}, {25, 12}}, 4, true, 3);
        CHECK(org1 == org2 && count(org1) > 40);
        CHECK(count(mt::strokeMask(W, H, {}, 3, false, 1)) == 0);
        CHECK(count(mt::strokeMask(W, H, {{-20, -20}}, 3, false, 1)) == 0); // off the box
    }

    // ---- grow: a stroke beside an old mountain joins it
    {
        std::vector<uint8_t> mask = mt::strokeMask(W, H, {{10, 10}}, 2, false, 1);
        std::vector<uint8_t> face(static_cast<size_t>(W) * H, 0);
        for (int y = 8; y <= 12; ++y)
            for (int x = 13; x <= 18; ++x) face[static_cast<size_t>(y) * W + x] = 1; // touches at x 12/13
        for (int y = 20; y <= 22; ++y) face[static_cast<size_t>(y) * W + 30] = 1;  // far away: stays out
        const int added = mt::grow(mask, face, W, H);
        CHECK(added == 30 && mask[10 * W + 18] && !mask[21 * W + 30]);
    }

    // ---- the cliff pieces of pair 83
    {
        cp::FacePieces f;
        std::array<int, 13> lip{};
        mt::cliffPieces(0, f, lip);
        CHECK(f.faceS[0] == 48564 && f.innerSE[1] == 48572 && lip[1] == 48573 && lip[12] == 48584);
        mt::cliffPieces(1, f, lip);
        CHECK(f.faceS[0] == 48585 && lip[12] == 48605);
    }

    std::vector<int> below(static_cast<size_t>(W) * H, 4526);
    std::vector<uint8_t> walk(static_cast<size_t>(W) * H, 1);
    const std::vector<uint8_t> blob = mt::strokeMask(W, H, {{12, 12}, {26, 16}}, 5, false, 1);

    // ---- with ramps: the plateau rule
    {
        mt::Options o;
        o.ramps = 2;
        o.top = 4526;
        const mt::Result r = mt::lay(blob, W, H, walk, below, o);
        CHECK(r.ok && r.ramped && !r.tiles.ramps.empty());
        int stairs = 0;
        for (size_t i = 0; i < r.tiles.below.cells.size(); ++i)
            for (int id : r.tiles.below.cells[i].items)
                if (id == 3687 || id == 3688) {
                    ++stairs;
                    CHECK(r.tiles.top.cells[i].ground == 411);
                }
        CHECK(stairs == static_cast<int>(r.tiles.ramps.size()));
        CHECK(sameTiles(r, mt::lay(blob, W, H, walk, below, o)));
        CHECK(mt::summary(r, true).find("platô de ") == 0);
    }

    // ---- no ramp, with the cliff pieces: face below, top one floor up
    {
        mt::Options o;
        o.ramps = 0;
        o.top = 4529;
        mt::cliffPieces(0, o.face, o.lipSet);
        const mt::Result r = mt::lay(blob, W, H, walk, below, o);
        CHECK(r.ok && !r.ramped && r.tiles.top.dz == -1 && r.tiles.below.dz == 0);
        std::set<int> faceIds;
        for (int i = 0; i < 9; ++i) faceIds.insert(48564 + i);
        int faceCells = 0, faces = 0, tops = 0, lips = 0;
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < W; ++x) {
                const size_t i = static_cast<size_t>(y) * W + x;
                const cp::TileOut &b = r.tiles.below.cells[i], &t = r.tiles.top.cells[i];
                if (blob[i] && x > 0 && y > 0 && x < W - 1 && y < H - 1) {
                    ++faceCells;
                    CHECK(b.ground == 919 && !b.walk && t.set);
                    for (int id : b.items) faces += faceIds.count(id) ? 1 : 0;
                    if (t.role == cp::RoleTop) {
                        ++tops;
                        CHECK(t.ground == 4529 && t.items.empty() && t.walk);
                    } else {
                        ++lips;
                        CHECK(!t.walk);
                    }
                } else {
                    CHECK(!t.set); // nothing on the top floor outside the stroke
                    if (b.set) {   // only the ring round the stroke below: its foot pieces
                        bool near = false;
                        for (int dy = -1; dy <= 1; ++dy)
                            for (int dx = -1; dx <= 1; ++dx) {
                                const int ax = x + dx, ay = y + dy;
                                near = near || (ax >= 0 && ay >= 0 && ax < W && ay < H && blob[static_cast<size_t>(ay) * W + ax]);
                            }
                        CHECK(near && b.ground < 0); // the ground there is kept
                    }
                }
            }
        CHECK(faceCells == r.tiles.footprint && faces > 0 && tops == r.tiles.topWalkable && tops > 0 && lips > 0);
        CHECK(sameTiles(r, mt::lay(blob, W, H, walk, below, o)));
        CHECK(mt::summary(r, true).find("montanha de ") == 0 && mt::summary(r, false).find("no ramp") != std::string::npos);
        // a top ground of 0 takes the ground below
        mt::Options o2 = o;
        o2.top = 0;
        const mt::Result r2 = mt::lay(blob, W, H, walk, below, o2);
        CHECK(r2.ok && r2.tiles.top.cells[14 * W + 18].ground == 4526);
        // neither: refused
        CHECK(!mt::lay(blob, W, H, walk, {}, o2).ok);
    }

    // ---- a thin stroke with ramps asked: laid without stairs, named
    {
        const std::vector<uint8_t> thin = mt::strokeMask(W, H, {{10, 10}, {20, 10}}, 1, false, 1);
        mt::Options o;
        o.ramps = 1;
        o.top = 4526;
        const mt::Result r = mt::lay(thin, W, H, walk, below, o);
        CHECK(r.ok && !r.ramped && !r.notes.empty());
        CHECK(!mt::summary(mt::Result(), true).empty());
    }

    if (fails) {
        std::printf("mountain core: %d failures\n", fails);
        return 1;
    }
    std::printf("mountain core: all checks passed\n");
    return 0;
}
