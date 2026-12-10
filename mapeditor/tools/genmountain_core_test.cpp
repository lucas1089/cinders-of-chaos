// Test of Generate with mountain of the map editor (O955, patch 0290, editor/core/cindersgenmountain.h) on the
// mountain brush (0146), the plateau rule (0064) and the scenario result (0017): the footprint shrunk by the margin,
// the rock face on dz 0 with the foot ring and the area's own ground round it, the generated ground and decoration
// on the new dz -1 top, the lip on the rim, ramps through the plateau rule, cells kept on the ground (houses), a
// full hunt's floors above moved one further up and cut where no top holds them, the floors below untouched, where
// spawns go (moveDz), refusals that leave the result as it was, determinism and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersgenmountain.h"

#include <cstdio>
#include <string>

namespace gm = cinders_genmountain;
namespace cs = cinders_scenario;
namespace cp = cinders_plateau;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                          \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                         \
        }                                                                                                              \
    } while (0)

static const int GRASS = 4526, TREE = 2700, CAVE = 351;

// a w x h scenario of grass with a tree every 5th cell on dz 0; extra floors as asked
static cs::Result scene(int w, int h, bool caveBelow = false, bool hillAbove = false)
{
    cs::Result r;
    r.ok = true;
    r.width = w;
    r.height = h;
    cs::Floor f;
    f.dz = 0;
    f.cells.assign(static_cast<size_t>(w) * h, cs::Cell());
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            cs::Cell &c = f.cells[static_cast<size_t>(y) * w + x];
            c.kind = 0;
            c.ground = GRASS;
            if ((x * 3 + y * 7) % 5 == 0) c.items.push_back(TREE);
        }
    r.floors.push_back(f);
    if (caveBelow) {
        cs::Floor b;
        b.dz = 1;
        b.cells.assign(static_cast<size_t>(w) * h, cs::Cell());
        for (cs::Cell &c : b.cells) {
            c.kind = 1;
            c.ground = CAVE;
        }
        r.floors.push_back(b);
    }
    if (hillAbove) {
        cs::Floor a;
        a.dz = -1;
        a.cells.assign(static_cast<size_t>(w) * h, cs::Cell());
        // a 4 x 4 hill in the middle and one cell in the corner (no top under it after the lift)
        for (int y = h / 2 - 2; y < h / 2 + 2; ++y)
            for (int x = w / 2 - 2; x < w / 2 + 2; ++x) {
                a.cells[static_cast<size_t>(y) * w + x].kind = 2;
                a.cells[static_cast<size_t>(y) * w + x].ground = 919;
            }
        a.cells[0].kind = 2;
        a.cells[0].ground = 919;
        r.floors.push_back(a);
    }
    r.tiles = w * h;
    return r;
}

static const cs::Floor *floorAt(const cs::Result &r, int dz)
{
    for (const cs::Floor &f : r.floors)
        if (f.dz == dz) return &f;
    return nullptr;
}

static bool same(const cs::Result &a, const cs::Result &b)
{
    if (a.floors.size() != b.floors.size() || a.tiles != b.tiles) return false;
    for (size_t k = 0; k < a.floors.size(); ++k) {
        if (a.floors[k].dz != b.floors[k].dz || a.floors[k].cells.size() != b.floors[k].cells.size()) return false;
        for (size_t i = 0; i < a.floors[k].cells.size(); ++i) {
            const cs::Cell &x = a.floors[k].cells[i], &y = b.floors[k].cells[i];
            if (x.kind != y.kind || x.ground != y.ground || x.items != y.items) return false;
        }
    }
    return true;
}

static bool has(const std::vector<uint16_t> &v, int id)
{
    for (uint16_t x : v)
        if (x == id) return true;
    return false;
}

int main()
{
    // ---- texts
    CHECK(std::string(gm::checkLabel().en) == "With mountain" && std::string(gm::checkLabel().pt) == "Com montanha");
    CHECK(std::string(gm::menuLabel().pt) == "Gerar com montanha");
    CHECK(std::string(gm::hint().en).find("Ctrl+Click") != std::string::npos);
    CHECK(std::string(gm::hint().pt).find("Ctrl+Clique") != std::string::npos);

    // ---- no ramp: the face below, the generated ground on top, the ring of grass kept
    {
        const int W = 30, H = 30;
        cs::Result r = scene(W, H);
        const cs::Result before = r;
        gm::Options o;
        o.margin = 2;
        o.mountain.ramps = 0;
        const gm::Lift L = gm::raise(r, {}, {}, 7, o);
        CHECK(L.ok && !L.ramped);
        CHECK(r.floors.size() == 2 && r.floors.front().dz == 0 && floorAt(r, -1));
        const cs::Floor &f0 = *floorAt(r, 0), &top = *floorAt(r, -1);
        // the footprint: 26 x 26 (the box edge counts as outside, so a margin of 2 keeps x and y 2..27)
        CHECK(L.footprint == 26 * 26);
        int faces = 0;
        for (const cs::Cell &c : f0.cells) faces += c.ground == 919;
        CHECK(faces == L.footprint);
        // the middle: rock below, grass with its tree on top
        const size_t mid = static_cast<size_t>(15) * W + 15;
        CHECK(f0.cells[mid].ground == 919);
        CHECK(top.cells[mid].ground == GRASS && top.cells[mid].kind == 0);
        CHECK(top.cells[mid].items == before.floors[0].cells[mid].items);
        CHECK(L.top[mid] == 1 && L.moveDz(15, 15, 0) == -1);
        // the box edge and the ring: untouched grass
        CHECK(f0.cells[0].ground == GRASS && f0.cells[0].items == before.floors[0].cells[0].items);
        CHECK(top.cells[0].kind < 0);
        CHECK(L.moveDz(0, 0, 0) == 0);
        // the foot: the cell left of the face (x 1) carries a gravel foot piece under its own decoration
        const size_t foot = static_cast<size_t>(15) * W + 1;
        CHECK(f0.cells[foot].ground == GRASS && !f0.cells[foot].items.empty());
        bool gravel = false;
        for (int id : cp::gravelSet()) gravel = gravel || (id > 0 && has(f0.cells[foot].items, id));
        CHECK(gravel);
        // the rim of the top: rock, not walkable; a creature there is dropped
        const size_t rim = static_cast<size_t>(15) * W + 2;
        CHECK(top.cells[rim].ground == 919 && L.top[rim] == 0);
        CHECK(L.moveDz(2, 15, 0) == gm::kDrop);
        CHECK(L.topWalkable > 0 && L.lifted >= L.topWalkable);
        CHECK(r.tiles == before.tiles + L.lifted);
        CHECK(!r.log.empty() && r.log.back().find("mountain") != std::string::npos);
        // the same input twice: the same tiles
        cs::Result r2 = scene(W, H);
        gm::raise(r2, {}, {}, 7, o);
        CHECK(same(r, r2));
    }

    // ---- with a ramp: the plateau rule, stairs on dz 0, the top reached
    {
        const int W = 34, H = 30;
        cs::Result r = scene(W, H);
        // no decoration: the stairs need walkable ground
        for (cs::Cell &c : r.floors[0].cells) c.items.clear();
        gm::Options o;
        o.margin = 3;
        o.mountain.ramps = 1;
        const gm::Lift L = gm::raise(r, {}, {}, 7, o);
        CHECK(L.ok && L.ramped);
        const cs::Floor &f0 = *floorAt(r, 0);
        int stairs = 0;
        for (const cs::Cell &c : f0.cells) stairs += has(c.items, 3687) || has(c.items, 3688);
        CHECK(stairs == 1);
        int stairsTop = 0;
        for (const cs::Cell &c : floorAt(r, -1)->cells) stairsTop += c.ground == 411;
        CHECK(stairsTop == 1);
    }

    // ---- the houses stay on the ground: no face on a kept cell or next to it
    {
        const int W = 30, H = 30;
        cs::Result r = scene(W, H);
        std::vector<uint8_t> keep(static_cast<size_t>(W) * H, 0);
        for (int y = 10; y < 16; ++y)
            for (int x = 10; x < 16; ++x) keep[static_cast<size_t>(y) * W + x] = 1;
        gm::Options o;
        o.mountain.ramps = 0;
        const gm::Lift L = gm::raise(r, keep, {}, 7, o);
        CHECK(L.ok);
        const cs::Floor &f0 = *floorAt(r, 0);
        for (int y = 9; y < 17; ++y)
            for (int x = 9; x < 17; ++x) CHECK(f0.cells[static_cast<size_t>(y) * W + x].ground != 919);
        CHECK(L.moveDz(12, 12, 0) == 0);
    }

    // ---- a full hunt: its hill goes one floor further up, the corner cell is cut; the cave below stays
    {
        const int W = 30, H = 30;
        cs::Result r = scene(W, H, true, true);
        const cs::Result before = r;
        gm::Options o;
        o.mountain.ramps = 0;
        const gm::Lift L = gm::raise(r, {}, {}, 7, o);
        CHECK(L.ok);
        CHECK(r.floors.size() == 4 && r.floors.front().dz == 0);
        CHECK(floorAt(r, -2) && floorAt(r, -1) && floorAt(r, 1));
        CHECK(L.cut == 1 && floorAt(r, -2)->cells[0].kind < 0);
        CHECK(floorAt(r, -2)->cells[static_cast<size_t>(15) * W + 15].ground == 919);
        CHECK(L.moveDz(15, 15, -1) == -2 && L.moveDz(0, 0, -1) == gm::kDrop);
        CHECK(L.moveDz(3, 3, 1) == 1);
        const cs::Floor *cave = floorAt(r, 1);
        bool caveSame = true;
        for (size_t i = 0; i < cave->cells.size(); ++i) caveSame = caveSame && cave->cells[i].ground == CAVE;
        CHECK(caveSame);
        CHECK(r.tiles == before.tiles + L.lifted - L.cut);
        // dz 0 first, then up, then down
        CHECK(r.floors[0].dz == 0 && r.floors[1].dz == -1 && r.floors[2].dz == -2 && r.floors[3].dz == 1);
    }

    // ---- refusals leave the result as it was
    {
        cs::Result r = scene(30, 30);
        const cs::Result before = r;
        gm::Options o;
        gm::Lift L = gm::raise(r, {}, {}, 0, o);
        CHECK(!L.ok && same(r, before) && !L.notes.empty() && L.notes.back().find("no room above") != std::string::npos);
        CHECK(L.moveDz(5, 5, 0) == 0);
        cs::Result hunt = scene(30, 30, false, true);
        const cs::Result huntBefore = hunt;
        L = gm::raise(hunt, {}, {}, 1, o);
        CHECK(!L.ok && same(hunt, huntBefore));
        cs::Result small = scene(7, 7);
        const cs::Result smallBefore = small;
        L = gm::raise(small, {}, {}, 7, o);
        CHECK(!L.ok && same(small, smallBefore) && L.notes.back().find("too small") != std::string::npos);
        cs::Result bad = scene(10, 10);
        L = gm::raise(bad, std::vector<uint8_t>(3, 0), {}, 7, o);
        CHECK(!L.ok);
        cs::Result none;
        L = gm::raise(none, {}, {}, 7, o);
        CHECK(!L.ok);
    }

    // ---- an area that is not the whole box: only area cells are written
    {
        const int W = 30, H = 30;
        cs::Result r = scene(W, H);
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < W; ++x)
                if ((x - 15) * (x - 15) + (y - 15) * (y - 15) > 12 * 12) r.floors[0].cells[static_cast<size_t>(y) * W + x] = cs::Cell();
        gm::Options o;
        o.mountain.ramps = 0;
        const gm::Lift L = gm::raise(r, {}, {}, 7, o);
        CHECK(L.ok);
        CHECK(floorAt(r, 0)->cells[0].kind < 0 && floorAt(r, -1)->cells[0].kind < 0);
        for (size_t i = 0; i < floorAt(r, -1)->cells.size(); ++i)
            if (floorAt(r, -1)->cells[i].kind >= 0) CHECK(floorAt(r, 0)->cells[i].kind >= 0);
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("genmountain core: all checks passed\n");
    return 0;
}
