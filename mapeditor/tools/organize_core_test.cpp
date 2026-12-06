// Test of the auto-organize panel core of the map editor: cindersorganize.h (with cinderspath.h, cinderstilecore.h
// and cindersjson.h). Synthetic selections only.

#include "cindersorganize.h"

#include <cmath>
#include <cstdio>
#include <map>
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
namespace O = cinders_organize;

constexpr int GRASS = 4526, GRASS2 = 4527, DIRT = 103, WATER = 4608;
constexpr int TREE = 2700, BUSH = 2767, FLOWER = 2740, STONE = 1770, WALL = 1025;

// a meadow of w x h with decoration scattered by a seed; the mask leaves a frame of one tile
static O::Input meadow(int w, int h, uint32_t seed, double density)
{
    O::Input in;
    in.w = w;
    in.h = h;
    in.cells.resize(static_cast<size_t>(w * h));
    in.mask.assign(static_cast<size_t>(w * h), 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            O::Cell &c = in.cells[static_cast<size_t>(y * w + x)];
            c.ground = T::unit(seed, x, y, 1) < 0.5 ? GRASS : GRASS2;
            c.family = 0;
            const double u = T::unit(seed, x, y, 2);
            if (u < density) {
                const int pick = static_cast<int>(T::unit(seed, x, y, 3) * 4);
                const int ids[4] = {TREE, BUSH, FLOWER, STONE};
                c.decor = {ids[pick]};
                c.decorBlocks = ids[pick] == TREE || ids[pick] == STONE;
            }
            in.mask[static_cast<size_t>(y * w + x)] = x > 0 && y > 0 && x < w - 1 && y < h - 1;
        }
    in.variants[0] = {{GRASS, 3}, {GRASS2, 1}};
    return in;
}

static std::map<std::vector<int>, int> stacks(const std::vector<std::vector<int>> &decor)
{
    std::map<std::vector<int>, int> m;
    for (const auto &d : decor)
        if (!d.empty()) ++m[d];
    return m;
}

static std::map<std::vector<int>, int> stacksIn(const O::Input &in)
{
    std::map<std::vector<int>, int> m;
    for (const auto &c : in.cells)
        if (!c.decor.empty()) ++m[c.decor];
    return m;
}

static bool outsideKept(const O::Input &in, const O::Plan &p)
{
    for (size_t i = 0; i < in.cells.size(); ++i)
        if (!in.mask[i] && (p.ground[i] != in.cells[i].ground || p.decor[i] != in.cells[i].decor)) return false;
    return true;
}

int main()
{
    // Trail + margin: a walkable trail from the west edge to the east edge, clear of decoration, the margin clear,
    // every stack kept, decoration pushed away from the trail
    {
        O::Input in = meadow(40, 20, 3, 0.25);
        O::Options o;
        o.trailGround = DIRT;
        o.seed = 5;
        const O::Plan p = O::organize(in, o);
        CHECK(p.ok(), "no error: " + p.error);
        CHECK(O::trailWalkable(p), "the trail joins its two ends");
        CHECK(p.trailStart.x == 1 && p.trailEnd.x == 38, "from the west edge to the east edge");
        int onTrail = 0, onMargin = 0, trailTiles = 0, dirt = 0;
        double nearDecor = 0, nearAll = 0;
        int nDecor = 0, nAll = 0;
        for (int y = 1; y < 19; ++y)
            for (int x = 1; x < 39; ++x) {
                const size_t i = static_cast<size_t>(y * 40 + x);
                trailTiles += p.trail[i];
                dirt += p.trail[i] && p.ground[i] == DIRT;
                onTrail += p.trail[i] && !p.decor[i].empty();
                onMargin += p.margin[i] && !p.decor[i].empty();
                // the distance to the trail in this column
                int d = 99;
                for (int yy = 1; yy < 19; ++yy)
                    if (p.trail[static_cast<size_t>(yy * 40 + x)]) d = std::min(d, std::abs(yy - y));
                nearAll += d;
                ++nAll;
                if (!p.decor[i].empty()) {
                    nearDecor += d;
                    ++nDecor;
                }
            }
        CHECK(trailTiles >= 38 * 2, "a trail two wide: " + std::to_string(trailTiles));
        CHECK(dirt == trailTiles, "the trail ground laid");
        CHECK(onTrail == 0 && onMargin == 0, "no decoration on the trail or its margin");
        CHECK(stacks(p.decor) == stacksIn(in), "every decoration stack kept, none copied");
        CHECK(nearDecor / nDecor > nearAll / nAll, "decoration pushed to the sides");
        CHECK(outsideKept(in, p), "nothing outside the selection changes");
        CHECK(p.moved > 0 && p.pieces > 0, "stacks moved");
        // deterministic; a variation moves things
        const O::Plan again = O::organize(in, o);
        CHECK(again.decor == p.decor && again.trail == p.trail, "same seed, same plan");
        o.seed = 6;
        const O::Plan other = O::organize(in, o);
        CHECK(other.trail != p.trail || other.decor != p.decor, "another seed, a variation");
    }
    // many seeds, both axes, curvature 0 and 1, an obstacle: the trail is walkable end to end every time
    {
        int broken = 0, wet = 0;
        for (uint32_t seed = 1; seed <= 30; ++seed) {
            const bool tall = seed % 2 == 0;
            O::Input in = meadow(tall ? 18 : 34, tall ? 34 : 18, seed, 0.2);
            // a pond across part of the middle
            for (int y = 6; y < 12; ++y)
                for (int x = 6; x < 12; ++x) {
                    O::Cell &c = in.cells[static_cast<size_t>(y * in.w + x)];
                    c.ground = WATER;
                    c.walkable = false;
                    c.decor.clear();
                }
            O::Options o;
            o.seed = seed;
            o.curvature = seed % 3 == 0 ? 0.0 : 1.0;
            const O::Plan p = O::organize(in, o);
            if (!p.ok() || !O::trailWalkable(p)) ++broken;
            for (size_t i = 0; i < p.trail.size(); ++i)
                if (p.trail[i] && !in.cells[i].walkable) ++wet;
        }
        CHECK(broken == 0, "30 seeds: trails broken " + std::to_string(broken));
        CHECK(wet == 0, "the trail never crosses water");
    }
    // the axis: horizontal and vertical forced
    {
        O::Input in = meadow(30, 30, 9, 0.1);
        O::Options o;
        o.axis = O::Axis::Vertical;
        const O::Plan v = O::organize(in, o);
        CHECK(v.trailStart.y == 1 && v.trailEnd.y == 28, "vertical: north to south");
        o.axis = O::Axis::Horizontal;
        const O::Plan h = O::organize(in, o);
        CHECK(h.trailStart.x == 1 && h.trailEnd.x == 28, "horizontal: west to east");
        // curvature 1 bends the trail more than curvature 0
        o.curvature = 0;
        auto spread = [](const O::Plan &p) {
            int lo = 99, hi = -1;
            for (size_t i = 0; i < p.trail.size(); ++i)
                if (p.trail[i]) {
                    lo = std::min(lo, static_cast<int>(i) / p.w);
                    hi = std::max(hi, static_cast<int>(i) / p.w);
                }
            return hi - lo;
        };
        const int straight = spread(O::organize(in, o));
        o.curvature = 1;
        int bent = 0;
        for (uint32_t s = 1; s <= 5; ++s) {
            o.seed = s;
            bent = std::max(bent, spread(O::organize(in, o)));
        }
        CHECK(bent > straight + 3, "curvature bends the trail: " + std::to_string(straight) + " -> " + std::to_string(bent));
    }
    // Clearing: the middle open, the decoration on the rim
    {
        O::Input in = meadow(30, 30, 4, 0.2);
        O::Options o;
        o.pattern = O::Pattern::Clearing;
        o.trail = false;
        const O::Plan p = O::organize(in, o);
        CHECK(p.ok(), "clearing: no error");
        int centre = 0, rim = 0;
        for (int y = 1; y < 29; ++y)
            for (int x = 1; x < 29; ++x) {
                const double nx = (x - 14.5) / 13.5, ny = (y - 14.5) / 13.5;
                const double r = std::sqrt(nx * nx + ny * ny);
                if (p.decor[static_cast<size_t>(y * 30 + x)].empty()) continue;
                if (r < 0.5) ++centre;
                else ++rim;
            }
        CHECK(centre == 0, "clearing: nothing in the middle (" + std::to_string(centre) + ")");
        CHECK(rim == p.pieces, "clearing: every stack on the rim");
        CHECK(stacks(p.decor) == stacksIn(in), "clearing: every stack kept");
    }
    // Symmetrical: mirrored pairs carry the same stack
    {
        O::Input in = meadow(31, 15, 8, 0.15);
        O::Options o;
        o.pattern = O::Pattern::Symmetric;
        o.trail = false;
        o.axis = O::Axis::Horizontal;
        const O::Plan p = O::organize(in, o);
        CHECK(p.ok(), "symmetric: no error");
        int pairs = 0, odd = 0;
        for (int y = 1; y < 14; ++y)
            for (int x = 1; x < 30; ++x) {
                const auto &a = p.decor[static_cast<size_t>(y * 31 + x)];
                const auto &b = p.decor[static_cast<size_t>((14 - y) * 31 + x)];
                if (a.empty()) continue;
                if (a == b) ++pairs;
                else ++odd;
            }
        CHECK(odd <= 4, "symmetric: mirrored stacks match (" + std::to_string(pairs) + " matched, " + std::to_string(odd) + " not)");
        CHECK(stacks(p.decor) == stacksIn(in), "symmetric: every stack kept");
    }
    // alignment pad: east pushes the decoration east, centre pulls it in
    {
        O::Input in = meadow(30, 30, 11, 0.15);
        O::Options o;
        o.pattern = O::Pattern::Clearing;
        o.trail = false;
        o.align = true;
        o.alignX = 1;
        o.alignY = 0;
        o.alignStrength = 2.0;
        const O::Plan e = O::organize(in, o);
        double sx = 0;
        int k = 0;
        for (size_t i = 0; i < e.decor.size(); ++i)
            if (!e.decor[i].empty()) {
                sx += static_cast<int>(i) % 30;
                ++k;
            }
        CHECK(sx / k > 18, "east pad: mean x " + std::to_string(sx / k));
        o.pattern = O::Pattern::TrailMargin;
        o.alignX = 0;
        const O::Plan c = O::organize(in, o);
        double r = 0;
        k = 0;
        for (size_t i = 0; i < c.decor.size(); ++i)
            if (!c.decor[i].empty()) {
                const double dx = static_cast<int>(i) % 30 - 14.5, dy = static_cast<int>(i) / 30 - 14.5;
                r += std::sqrt(dx * dx + dy * dy);
                ++k;
            }
        CHECK(r / k < 9, "centre pad: mean radius " + std::to_string(r / k));
    }
    // options: walls and preserved doodads stay, fill empty tiles, variants, creatures on walkable tiles
    {
        O::Input in = meadow(24, 16, 2, 0.2);
        auto at = [&](int x, int y) -> O::Cell & { return in.cells[static_cast<size_t>(y * 24 + x)]; };
        for (int y = 2; y < 6; ++y) {
            at(5, y).wall = true;
            at(5, y).decor.clear();
        }
        at(10, 3).decor = {TREE};
        at(10, 3).keepDoodad = true;
        at(10, 3).decorBlocks = true;
        for (int x = 15; x < 18; ++x) {
            at(x, 12).ground = 0;
            at(x, 12).decor.clear();
        }
        at(8, 8).creature = true;
        at(8, 8).decor.clear();
        O::Options o;
        o.fillEmpty = true;
        o.randomizeVariants = true;
        o.seed = 4;
        O::Plan p = O::organize(in, o);
        CHECK(p.ok(), "options: no error " + p.error);
        CHECK(p.decor[static_cast<size_t>(3 * 24 + 10)] == std::vector<int>{TREE}, "preserved doodad stays");
        CHECK(p.kept == 1, "one stack kept");
        bool walls = true;
        for (int y = 2; y < 6; ++y) walls = walls && p.decor[static_cast<size_t>(y * 24 + 5)].empty() && !p.trail[static_cast<size_t>(y * 24 + 5)];
        CHECK(walls, "walls never decorated or crossed");
        CHECK(p.filled == 3 && p.ground[static_cast<size_t>(12 * 24 + 16)] != 0, "empty tiles filled");
        CHECK(p.variantsChanged > 0, "variants randomized");
        // the creature: wherever it ends, its tile is walkable and free of blocking decoration
        int cx = 8, cy = 8;
        for (const O::Move &m : p.creatureMoves)
            if (m.fromX == 8 && m.fromY == 8) {
                cx = m.toX;
                cy = m.toY;
            }
        const size_t ci = static_cast<size_t>(cy * 24 + cx);
        bool blocks = false;
        for (int id : p.decor[ci]) blocks = blocks || id == TREE || id == STONE;
        CHECK(p.ground[ci] != 0 && !blocks, "the creature stands on a walkable tile");
        CHECK(outsideKept(in, p), "options: nothing outside the selection changes");
        // preserve off: the doodad may move
        o.preserveWalls = false;
        p = O::organize(in, o);
        CHECK(p.kept == 0, "preserve off: the doodad is laid out with the rest");
    }
    // a creature forced off a tile that gets a tree
    {
        O::Input in;
        in.w = 7;
        in.h = 3;
        in.cells.resize(21);
        for (auto &c : in.cells) c.ground = GRASS;
        in.cells[0].decor = {TREE};
        in.cells[0].decorBlocks = true;
        in.cells[6].creature = true;
        O::Options o;
        o.pattern = O::Pattern::Clearing;
        o.trail = false;
        o.align = true;
        o.alignX = 1;
        o.alignY = -1;
        o.alignStrength = 5;
        const O::Plan p = O::organize(in, o);
        CHECK(p.decor[6] == std::vector<int>{TREE}, "the tree goes to the north east corner");
        CHECK(p.creatureMoves.size() == 1 && !(p.creatureMoves[0].toX == 6 && p.creatureMoves[0].toY == 0),
              "the creature steps off it");
    }
    // refusals
    {
        O::Input in;
        in.w = 3;
        in.h = 3;
        in.cells.resize(4);
        CHECK(!O::organize(in, O::Options()).ok(), "wrong size refused");
        O::Input wet;
        wet.w = 6;
        wet.h = 6;
        wet.cells.resize(36);
        for (auto &c : wet.cells) {
            c.ground = WATER;
            c.walkable = false;
        }
        CHECK(!O::organize(wet, O::Options()).ok(), "no walkable way: refused");
    }
    CHECK(std::string(O::patternLabel(O::Pattern::Clearing).pt) == "Clareira / praça", "pt-BR pattern label");
    CHECK(O::summary(O::Plan(), true).find("decora") != std::string::npos, "pt-BR summary");
    (void)WALL;

    if (fails) {
        std::printf("organize core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("organize core: all checks passed\n");
    return 0;
}
