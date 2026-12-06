// Test of the WFC hole fill core of the map editor: cindersholefill.h (with cinderswfc.h, cinderstilecore.h and
// cindersjson.h). A synthetic shore: water, a sand beach and grass with trees, flowers and stones.

#include "cindersholefill.h"

#include <cmath>
#include <cstdio>
#include <map>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace T = cinders_tile;
namespace H = cinders_holefill;

constexpr int GRASS = 4526, GRASS2 = 4527, SAND = 231, WATER = 4608, WATER2 = 4609;
constexpr int TREE = 2700, FLOWER = 2740, STONE = 1770;

static int familyOf(int id)
{
    if (id == GRASS || id == GRASS2) return 0;
    if (id == SAND) return 1;
    if (id == WATER || id == WATER2) return 2;
    return -1;
}

// water in the west, a beach 3-5 tiles wide, grass in the east; the coast wanders by a noise
static T::Grid shore(int w, int h, uint32_t seed)
{
    T::Grid g(w, h);
    for (int y = 0; y < h; ++y) {
        const int coast = 12 + static_cast<int>(std::lround(T::fractal(seed, 1, 0, y, 6) * 6 - 3));
        const int beach = 3 + static_cast<int>(T::unit(seed, 0, y / 3, 2) * 3);
        for (int x = 0; x < w; ++x) {
            T::Tile &t = g.at(x, y);
            if (x < coast) t.ground = T::unit(seed, x, y, 3) < 0.7 ? WATER : WATER2;
            else if (x < coast + beach) {
                t.ground = SAND;
                if (T::unit(seed, x, y, 4) < 0.08) t.items = {STONE};
            } else {
                t.ground = T::unit(seed, x, y, 5) < 0.6 ? GRASS : GRASS2;
                const double u = T::unit(seed, x, y, 6);
                if (u < 0.10) t.items = {TREE};
                else if (u < 0.18) t.items = {FLOWER};
            }
        }
    }
    return g;
}

int main()
{
    const int W = 44, Hh = 34;
    T::Grid full = shore(W, Hh, 7);
    // the mapper erases a 14 x 12 box across the coast
    H::Input in;
    in.grid = full;
    std::vector<uint8_t> box(static_cast<size_t>(W * Hh), 0);
    for (int y = 11; y < 23; ++y)
        for (int x = 8; x < 22; ++x) {
            in.grid.at(x, y) = T::Tile();
            box[static_cast<size_t>(y * W + x)] = 1;
        }
    in.hole = H::holeOf(in.grid, box);
    H::Options o;
    o.seed = 3;
    o.familyOf = familyOf;
    o.blocking = [](int id) { return id == TREE || id == STONE; };
    const H::Plan p = H::plan(in, o);
    CHECK(p.ok(), "no error: " + p.error);
    CHECK(p.holeCells == 14 * 12, "the hole is the erased box: " + std::to_string(p.holeCells));
    CHECK(p.solved, "a full solution");
    CHECK(H::seamMismatches(in, p, o) == 0, "the seam matches the ring");
    CHECK(p.ringCells > 40, "the ring constrains it: " + std::to_string(p.ringCells));
    // only hole cells written, every hole cell filled
    int outside = 0, unfilled = 0;
    for (size_t i = 0; i < in.hole.size(); ++i) {
        if (!in.hole[i] && (p.laid[i] || p.tiles.t[i].ground)) ++outside;
        if (in.hole[i] && (!p.laid[i] || p.tiles.t[i].ground == 0)) ++unfilled;
    }
    CHECK(outside == 0, "nothing outside the hole is written");
    CHECK(unfilled == 0, "every hole tile filled");
    // the fill joins the shore: water never touches grass (the sample never has it), all three grounds come back
    std::set<int> fams;
    int waterGrass = 0;
    T::Grid after = in.grid;
    for (size_t i = 0; i < in.hole.size(); ++i)
        if (in.hole[i]) after.t[i] = p.tiles.t[i];
    for (int y = 0; y < Hh; ++y)
        for (int x = 0; x < W; ++x) {
            const int f = familyOf(after.at(x, y).ground);
            if (box[static_cast<size_t>(y * W + x)]) fams.insert(f);
            const int nb[2][2] = {{x + 1, y}, {x, y + 1}};
            for (const auto &q : nb) {
                if (q[0] >= W || q[1] >= Hh) continue;
                const int g = familyOf(after.at(q[0], q[1]).ground);
                if ((f == 0 && g == 2) || (f == 2 && g == 0)) ++waterGrass;
            }
        }
    CHECK(fams.count(0) && fams.count(1) && fams.count(2), "water, sand and grass in the fill");
    CHECK(waterGrass == 0, "water never touches grass: " + std::to_string(waterGrass));
    // decoration in the same density: trees and flowers on the grass of the fill near the sample's share
    {
        auto share = [&](const T::Grid &g, const std::vector<uint8_t> *only) {
            int grass = 0, decor = 0;
            for (size_t i = 0; i < g.t.size(); ++i) {
                if (only && !(*only)[i]) continue;
                if (familyOf(g.t[i].ground) != 0) continue;
                ++grass;
                decor += !g.t[i].items.empty();
            }
            return grass ? decor / static_cast<double>(grass) : 0.0;
        };
        // over many seeds, so one roll does not decide it
        double sum = 0;
        int runs = 0;
        for (uint32_t s = 1; s <= 12; ++s) {
            H::Options os = o;
            os.seed = s;
            const H::Plan ps = H::plan(in, os);
            T::Grid g = in.grid;
            for (size_t i = 0; i < in.hole.size(); ++i)
                if (in.hole[i]) g.t[i] = ps.tiles.t[i];
            sum += share(g, &in.hole);
            ++runs;
        }
        const double sample = share(full, nullptr), fill = sum / runs;
        CHECK(std::fabs(fill - sample) < 0.07, "decoration share: sample " + std::to_string(sample) + ", fill " + std::to_string(fill));
        // variants of grass both used
        std::set<int> ids;
        for (size_t i = 0; i < in.hole.size(); ++i)
            if (in.hole[i]) ids.insert(p.tiles.t[i].ground);
        CHECK(ids.count(GRASS) && ids.count(GRASS2), "both grass variants used");
    }
    // trees: no two side by side in the fill (the sample has none)
    {
        int pairs = 0;
        for (int y = 11; y < 23; ++y)
            for (int x = 8; x < 22; ++x) {
                if (after.at(x, y).items != std::vector<int>{TREE}) continue;
                if (after.at(x + 1, y).items == std::vector<int>{TREE} || after.at(x, y + 1).items == std::vector<int>{TREE}) ++pairs;
            }
        int samplePairs = 0;
        for (int y = 0; y + 1 < Hh; ++y)
            for (int x = 0; x + 1 < W; ++x)
                if (full.at(x, y).items == std::vector<int>{TREE} &&
                    (full.at(x + 1, y).items == std::vector<int>{TREE} || full.at(x, y + 1).items == std::vector<int>{TREE}))
                    ++samplePairs;
        if (samplePairs == 0) CHECK(pairs == 0, "no tree pair the sample does not have: " + std::to_string(pairs));
    }
    // determinism and a variation
    {
        const H::Plan again = H::plan(in, o);
        bool same = true;
        for (size_t i = 0; i < in.hole.size(); ++i)
            same = same && again.tiles.t[i].ground == p.tiles.t[i].ground && again.tiles.t[i].items == p.tiles.t[i].items;
        CHECK(same, "same seed, same fill");
        H::Options o2 = o;
        o2.seed = 4;
        const H::Plan v = H::plan(in, o2);
        bool differs = false;
        for (size_t i = 0; i < in.hole.size(); ++i)
            differs = differs || v.tiles.t[i].ground != p.tiles.t[i].ground || v.tiles.t[i].items != p.tiles.t[i].items;
        CHECK(differs, "another seed, a variation");
    }
    // many seeds and holes: the seam always matches
    {
        int bad = 0, unsolved = 0;
        for (uint32_t s = 1; s <= 20; ++s) {
            H::Input in2;
            in2.grid = shore(W, Hh, s);
            std::vector<uint8_t> b(static_cast<size_t>(W * Hh), 0);
            const int bx = 4 + static_cast<int>(s % 7), by = 6 + static_cast<int>(s % 5), bw = 8 + static_cast<int>(s % 6), bh = 6 + static_cast<int>(s % 7);
            for (int y = by; y < by + bh; ++y)
                for (int x = bx; x < bx + bw; ++x) {
                    in2.grid.at(x, y) = T::Tile();
                    b[static_cast<size_t>(y * W + x)] = 1;
                }
            in2.hole = H::holeOf(in2.grid, b);
            H::Options os = o;
            os.seed = s;
            const H::Plan ps = H::plan(in2, os);
            if (!ps.solved) ++unsolved;
            bad += H::seamMismatches(in2, ps, os);
        }
        CHECK(unsolved == 0, "20 holes: unsolved " + std::to_string(unsolved));
        CHECK(bad == 0, "20 holes: seam mismatches " + std::to_string(bad));
    }
    // the seam borders by our rule: a sand tile of the ring next to filled grass gets a grass border piece
    {
        T::GroundTable table;
        T::GroundDef water, sand, grass;
        water.name = "water";
        water.zorder = 1;
        water.ids = {{WATER, 7}, {WATER2, 3}};
        sand.name = "sand";
        sand.zorder = 3;
        sand.ids = {{SAND, 1}};
        sand.border = "sand";
        grass.name = "grass";
        grass.zorder = 5;
        grass.ids = {{GRASS, 6}, {GRASS2, 4}};
        grass.border = "grass";
        for (int s = 1; s < 13; ++s) {
            sand.slots[static_cast<size_t>(s)] = 500 + s;
            grass.slots[static_cast<size_t>(s)] = 600 + s;
        }
        table.grounds = {water, sand, grass};
        std::vector<int> cells(static_cast<size_t>(W * Hh));
        // the table is water, sand, grass (z order up); familyOf names grass 0, sand 1, water 2
        for (size_t i = 0; i < cells.size(); ++i) cells[i] = familyOf(after.t[i].ground) < 0 ? -1 : 2 - familyOf(after.t[i].ground);
        const T::Borderized b = T::borderize(table, cells, W, Hh, 1);
        int seam = 0, bordered = 0;
        for (int y = 1; y < Hh - 1; ++y)
            for (int x = 1; x < W - 1; ++x) {
                const size_t i = static_cast<size_t>(y * W + x);
                if (cells[i] != 1) continue;
                bool nextToFilledGrass = false;
                for (int d = 0; d < 4; ++d) {
                    const int nx = x + cinders_wfc::dx(d), ny = y + cinders_wfc::dy(d);
                    const size_t o2 = static_cast<size_t>(ny * W + nx);
                    if (in.hole[o2] && cells[o2] == 2) nextToFilledGrass = true;
                }
                if (!nextToFilledGrass) continue;
                ++seam;
                for (int id : b.borders[i]) bordered += id > 600 ? 1 : 0;
            }
        CHECK(seam > 0 && bordered >= seam, "seam sand tiles bordered by grass pieces: " + std::to_string(bordered) + " of " + std::to_string(seam));
    }
    // refusals
    {
        H::Input none;
        none.grid = shore(10, 10, 1);
        none.hole.assign(100, 0);
        CHECK(!H::plan(none, o).ok(), "no hole: refused");
        H::Input empty;
        empty.grid = T::Grid(6, 6);
        empty.hole.assign(36, 1);
        CHECK(!H::plan(empty, o).ok(), "nothing to learn: refused");
    }
    CHECK(std::string(H::menuLabel().pt) == "Auto-completar com WFC na seleção", "pt-BR label");
    CHECK(H::summary(p, true).find("preenchidos") != std::string::npos, "pt-BR summary");

    if (fails) {
        std::printf("holefill core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("holefill core: all checks passed\n");
    return 0;
}
