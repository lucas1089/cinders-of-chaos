// Test of the ground edge smoothing core of the map editor: cinderssmooth.h (with cinderstilecore.h and
// cindersjson.h). Synthetic label grids only.

#include "cinderssmooth.h"

#include <cmath>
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

namespace T = cinders_tile;
namespace S = cinders_smooth;

static int count(const std::vector<int> &v, int label)
{
    int n = 0;
    for (int x : v) n += x == label;
    return n;
}

// a round blob of label 1 on label 0 with its edge cells flipped by noise
static S::Input noisyBlob(int w, int h, uint32_t seed)
{
    S::Input in;
    in.w = w;
    in.h = h;
    in.labels.assign(static_cast<size_t>(w * h), 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            const double dx = x - w / 2.0, dy = y - h / 2.0, d = std::sqrt(dx * dx + dy * dy);
            int L = d < 12 ? 1 : 0;
            if (std::fabs(d - 12) < 2.5 && T::unit(seed, x, y, 5) < 0.4) L = 1 - L;
            in.labels[static_cast<size_t>(y * w + x)] = L;
        }
    return in;
}

int main()
{
    // a noisy blob gets fewer edge cells
    {
        const S::Input in = noisyBlob(40, 40, 3);
        S::Options o;
        o.iterations = 3;
        o.minIsland = 4;
        const S::Result r = S::smooth(in, o);
        const int before = S::edgeCells(in.labels, 40, 40), after = S::edgeCells(r.labels, 40, 40);
        CHECK(r.error.empty(), "no error");
        CHECK(after < before * 2 / 3, "edge cells " + std::to_string(before) + " -> " + std::to_string(after));
        CHECK(r.changed > 0, "cells changed");
        const double a0 = count(in.labels, 1), a1 = count(r.labels, 1);
        CHECK(std::fabs(a1 - a0) / a0 < 0.15, "area about kept");
        const S::Result again = S::smooth(in, o);
        CHECK(again.labels == r.labels && again.changed == r.changed, "deterministic");
    }
    // a 2-cell island and a 1-cell hole go; a tie keeps the cell
    {
        S::Input in;
        in.w = in.h = 12;
        in.labels.assign(144, 0);
        in.labels[5 * 12 + 5] = 2;
        in.labels[5 * 12 + 6] = 2; // island of two
        for (int y = 0; y < 12; ++y)
            for (int x = 8; x < 12; ++x) in.labels[static_cast<size_t>(y * 12 + x)] = 1;
        in.labels[6 * 12 + 10] = -1; // a hole with no ground in the 1 area
        S::Options o;
        o.iterations = 0;
        o.minIsland = 3;
        const S::Result r = S::smooth(in, o);
        CHECK(r.labels[5 * 12 + 5] == 0 && r.labels[5 * 12 + 6] == 0, "2-cell island removed");
        CHECK(r.labels[6 * 12 + 10] == 1, "hole filled");
        CHECK(r.islandsRemoved == 2 && r.changed == 3, "two patches, three cells");
        // a straight edge is no majority case: nothing moves
        o.iterations = 4;
        o.minIsland = 0;
        S::Input line;
        line.w = line.h = 10;
        line.labels.assign(100, 0);
        for (int y = 0; y < 10; ++y)
            for (int x = 5; x < 10; ++x) line.labels[static_cast<size_t>(y * 10 + x)] = 1;
        CHECK(S::smooth(line, o).changed == 0, "a straight edge stays");
        // a checker 2 x 2 window: ties keep
        S::Input tie;
        tie.w = 2;
        tie.h = 2;
        tie.labels = {0, 1, 1, 0};
        CHECK(S::smooth(tie, o).changed == 0, "ties keep the cell");
    }
    // a fixed cell stays, a cell outside the mask stays
    {
        S::Input in;
        in.w = in.h = 9;
        in.labels.assign(81, 0);
        in.labels[4 * 9 + 4] = 1; // lone cell: the filter would take it
        in.labels[1 * 9 + 1] = 1;
        in.fixed.assign(81, 0);
        in.fixed[4 * 9 + 4] = 1;
        in.mask.assign(81, 1);
        in.mask[1 * 9 + 1] = 0;
        S::Options o;
        o.iterations = 3;
        o.minIsland = 5;
        o.jitter = 2.0;
        const S::Result r = S::smooth(in, o);
        CHECK(r.labels[4 * 9 + 4] == 1, "fixed cell kept");
        CHECK(r.labels[1 * 9 + 1] == 1, "outside the mask kept");
    }
    // jitter breaks a long straight edge but keeps the area within 10 %
    {
        S::Input in;
        in.w = 60;
        in.h = 60;
        in.labels.assign(3600, 0);
        for (int y = 0; y < 60; ++y)
            for (int x = 30; x < 60; ++x) in.labels[static_cast<size_t>(y * 60 + x)] = 1;
        S::Options o;
        o.iterations = 0;
        o.minIsland = 3;
        o.jitter = 2.0;
        o.seed = 11;
        const S::Result r = S::smooth(in, o);
        int columns[60] = {};
        int distinct = 0;
        for (int y = 0; y < 60; ++y) {
            int edge = 0;
            for (int x = 0; x < 60; ++x)
                if (r.labels[static_cast<size_t>(y * 60 + x)] == 1) {
                    edge = x;
                    break;
                }
            if (!columns[edge]++) ++distinct;
        }
        CHECK(distinct >= 3, "the edge moves between rows: " + std::to_string(distinct) + " columns");
        const double a0 = count(in.labels, 1), a1 = count(r.labels, 1);
        CHECK(std::fabs(a1 - a0) / a0 <= 0.10, "area within 10 %");
        CHECK(S::edgeCells(r.labels, 60, 60) > S::edgeCells(in.labels, 60, 60), "edge longer");
        o.seed = 12;
        CHECK(S::smooth(in, o).labels != r.labels, "another seed, another edge");
        o.seed = 11;
        CHECK(S::smooth(in, o).labels == r.labels, "same seed, same edge");
    }
    // bad input named
    {
        S::Input in;
        in.w = 3;
        in.h = 3;
        in.labels.assign(4, 0);
        CHECK(!S::smooth(in, S::Options()).error.empty(), "wrong size refused");
        in.labels.assign(9, 0);
        S::Options o;
        o.jitter = 3;
        CHECK(!S::smooth(in, o).error.empty(), "jitter over 2 refused");
    }
    CHECK(std::string(S::menuLabel().pt) == "Suavizar bordas do chão...", "pt-BR label");

    if (fails) {
        std::printf("smooth core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("smooth core: all checks passed\n");
    return 0;
}
