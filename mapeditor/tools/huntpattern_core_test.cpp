// Test of the hunt layout patterns of the map editor: cindershuntpattern.h (with cinderstilecore.h and
// cindersjson.h). Synthetic boxes only.

#include "cindershuntpattern.h"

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

namespace H = cinders_huntpattern;

static H::Input box(int w, int h)
{
    H::Input in;
    in.w = w;
    in.h = h;
    return in;
}

static int countOf(const H::Plan &p, uint8_t c)
{
    int n = 0;
    for (uint8_t v : p.cells) n += v == c ? 1 : 0;
    return n;
}

// a cell from which the four straight lines run at least `len` walkable tiles without cover: a long open sight line
static int longestOpenRun(const H::Plan &p)
{
    int best = 0;
    for (int y = 0; y < p.h; ++y) {
        int run = 0;
        for (int x = 0; x < p.w; ++x) {
            run = H::walkable(p.at(x, y)) ? run + 1 : 0;
            best = std::max(best, run);
        }
    }
    return best;
}

static void common(const H::Plan &p, const std::string &name)
{
    CHECK(p.ok(), name + ": ok (" + p.error + ")");
    if (!p.ok()) return;
    CHECK(H::allJoined(p), name + ": every walkable cell joined to the entry");
    CHECK(p.at(p.entry.x, p.entry.y) == H::Entry && p.at(p.exit.x, p.exit.y) == H::Exit, name + ": entry and exit marked");
    CHECK(!p.spawns.empty(), name + ": spawn spots");
    for (const H::Pt &s : p.spawns) CHECK(p.at(s.x, s.y) == H::Spawn, name + ": a spawn spot is a Spawn cell");
    CHECK(p.floor > 0 && p.walls > 0, name + ": floor and walls");
}

int main()
{
    // corridor across a wide box: entry on the west edge, exit on the east
    {
        H::Options o;
        o.pattern = H::Pattern::Corridor;
        o.seed = 3;
        const H::Plan p = H::layout(box(48, 20), o);
        common(p, "corridor");
        CHECK(p.entry.x == 0 && p.exit.x == 47, "corridor: crosses the long side");
        CHECK(p.spawns.size() >= 4, "corridor: a spawn spot every few tiles");
        CHECK(countOf(p, H::Cover) == 0 && p.pockets == 0, "corridor: no cover, no pocket");
        // width: every column has at least `width` walkable cells
        for (int x = 0; x < 48; ++x) {
            int col = 0;
            for (int y = 0; y < 20; ++y) col += H::walkable(p.at(x, y)) ? 1 : 0;
            CHECK(col >= 3, "corridor: at least the width in each column");
        }
        H::Options v = o;
        v.axis = H::Axis::Vertical;
        const H::Plan pv = H::layout(box(48, 20), v);
        common(pv, "vertical corridor");
        CHECK(pv.entry.y == 0 && pv.exit.y == 19, "vertical corridor: top to bottom");
        CHECK(H::layout(box(48, 20), o).cells == p.cells, "corridor: deterministic");
        H::Options o2 = o;
        o2.seed = 4;
        CHECK(H::layout(box(48, 20), o2).cells != p.cells, "corridor: another seed, another bend");
    }
    // natural cluster: caves joined, a spawn in each
    {
        H::Options o;
        o.pattern = H::Pattern::Cluster;
        o.clusters = 6;
        o.radius = 3;
        o.seed = 9;
        const H::Plan p = H::layout(box(40, 30), o);
        common(p, "cluster");
        CHECK(p.spawns.size() >= 4 && p.spawns.size() <= 6, "cluster: a spawn per cave");
        for (size_t a = 0; a < p.spawns.size(); ++a)
            for (size_t b = a + 1; b < p.spawns.size(); ++b)
                CHECK(std::abs(p.spawns[a].x - p.spawns[b].x) + std::abs(p.spawns[a].y - p.spawns[b].y) >= 2,
                      "cluster: caves apart");
        const double share = static_cast<double>(p.floor) / (40 * 30);
        CHECK(share > 0.15 && share < 0.7, "cluster: caves, not an open field");
    }
    // tactical route: pockets on both sides, cover that never cuts the way and shortens sight lines
    {
        H::Options o;
        o.pattern = H::Pattern::Tactical;
        o.pockets = 6;
        o.pocketSize = 3;
        o.cover = 0.25;
        o.width = 4;
        o.seed = 5;
        const H::Plan p = H::layout(box(50, 24), o);
        common(p, "tactical");
        CHECK(p.pockets >= 4, "tactical: pockets laid");
        CHECK(countOf(p, H::Pocket) > 0, "tactical: pocket cells");
        CHECK(p.cover > 0 && countOf(p, H::Cover) == p.cover, "tactical: cover counted");
        bool north = false, south = false;
        for (const H::Pt &s : p.spawns) {
            if (s.y < 12) north = true;
            else south = true;
        }
        CHECK(north && south, "tactical: pockets on both sides");
        // no two cover pieces touch
        for (int y = 0; y < p.h; ++y)
            for (int x = 0; x < p.w; ++x)
                if (p.at(x, y) == H::Cover)
                    for (int dy = -1; dy <= 1; ++dy)
                        for (int dx = -1; dx <= 1; ++dx)
                            if ((dx || dy) && x + dx >= 0 && y + dy >= 0 && x + dx < p.w && y + dy < p.h)
                                CHECK(p.at(x + dx, y + dy) != H::Cover, "tactical: cover pieces apart");
        H::Options flat = o;
        flat.cover = 0;
        const H::Plan pf = H::layout(box(50, 24), flat);
        CHECK(pf.cover == 0, "tactical: no cover asked, none laid");
        CHECK(longestOpenRun(p) <= longestOpenRun(pf), "tactical: cover never lengthens a sight line");
    }
    // the mask and fixed cells stay
    {
        H::Input in = box(40, 16);
        in.mask.assign(640, 1);
        for (int x = 0; x < 40; ++x) in.mask[static_cast<size_t>(15 * 40 + x)] = 0;
        in.fixed.assign(640, 0);
        for (int x = 10; x < 14; ++x)
            for (int y = 0; y < 16; ++y)
                if (y < 3) in.fixed[static_cast<size_t>(y * 40 + x)] = 1;
        H::Options o;
        o.pattern = H::Pattern::Tactical;
        o.seed = 2;
        const H::Plan p = H::layout(in, o);
        common(p, "masked");
        for (size_t i = 0; i < 640; ++i)
            if (!in.mask[i] || in.fixed[i]) CHECK(p.cells[i] == H::Keep, "masked: kept as it is");
    }
    // refusals and texts
    {
        CHECK(!H::layout(box(5, 20), H::Options()).ok(), "a box under 6 refused");
        H::Input bad = box(10, 10);
        bad.mask.assign(5, 1);
        CHECK(!H::layout(bad, H::Options()).ok(), "a short mask refused");
        H::Plan none;
        none.error = "the box is smaller than 6 x 6";
        CHECK(H::summary(none, H::Pattern::Corridor, true).find("menor que 6 x 6") != std::string::npos, "pt-BR refusal");
        CHECK(std::string(H::patternLabel(H::Pattern::Tactical).en) == "Tactical route with pockets and cover", "label");
        CHECK(std::string(H::menuLabel().pt) == "Padrão de layout de hunt...", "pt-BR menu");
    }
    // many seeds stay joined
    for (uint32_t s = 1; s <= 40; ++s)
        for (int pat = 0; pat < 3; ++pat) {
            H::Options o;
            o.pattern = static_cast<H::Pattern>(pat);
            o.seed = s;
            const H::Plan p = H::layout(box(30 + static_cast<int>(s % 7) * 3, 16 + static_cast<int>(s % 5) * 2), o);
            if (p.ok()) CHECK(H::allJoined(p), "seed " + std::to_string(s) + " joined");
            else CHECK(false, "seed " + std::to_string(s) + " pattern " + std::to_string(pat) + ": " + p.error);
        }

    if (fails) {
        std::printf("hunt pattern core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("hunt pattern core: all checks passed\n");
    return 0;
}
