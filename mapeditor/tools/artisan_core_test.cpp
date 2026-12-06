// Test of the artisanal borders core of the map editor: cindersartisan.h (with cinderssmooth.h, cinderstilecore.h
// and cindersjson.h). Synthetic label grids and a synthetic ground table only.

#include "cindersartisan.h"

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
namespace A = cinders_artisan;

// grass (1) above a straight horizontal line, dirt (0) below, in a w x h box; the mask leaves a frame of `frame`
static A::Input straightEdge(int w, int h, int line, int frame)
{
    A::Input in;
    in.w = w;
    in.h = h;
    in.labels.assign(static_cast<size_t>(w * h), 0);
    in.mask.assign(static_cast<size_t>(w * h), 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            in.labels[static_cast<size_t>(y * w + x)] = y < line ? 1 : 0;
            in.mask[static_cast<size_t>(y * w + x)] = x >= frame && y >= frame && x < w - frame && y < h - frame;
        }
    return in;
}

static int count(const std::vector<int> &v, const std::vector<uint8_t> &mask, int label)
{
    int n = 0;
    for (size_t i = 0; i < v.size(); ++i) n += (mask.empty() || mask[i]) && v[i] == label;
    return n;
}

// the pieces of a label, 4-joined over the whole grid (the frame outside the mask joins them as on the map)
static int pieces(const std::vector<int> &v, const std::vector<uint8_t> &mask, int w, int h, int label)
{
    std::vector<uint8_t> seen(v.size(), 0);
    int n = 0;
    for (int s = 0; s < w * h; ++s) {
        if (seen[static_cast<size_t>(s)] || v[static_cast<size_t>(s)] != label || !mask[static_cast<size_t>(s)]) continue;
        ++n;
        std::vector<int> q{s};
        seen[static_cast<size_t>(s)] = 1;
        while (!q.empty()) {
            const int c = q.back();
            q.pop_back();
            const int x = c % w, y = c / w;
            const int nb[4][2] = {{x + 1, y}, {x - 1, y}, {x, y + 1}, {x, y - 1}};
            for (const auto &p : nb) {
                if (p[0] < 0 || p[1] < 0 || p[0] >= w || p[1] >= h) continue;
                const int o = p[1] * w + p[0];
                if (seen[static_cast<size_t>(o)] || v[static_cast<size_t>(o)] != label || !mask[static_cast<size_t>(o)]) continue;
                seen[static_cast<size_t>(o)] = 1;
                q.push_back(o);
            }
        }
    }
    return n;
}

static std::vector<uint8_t> all(int n) { return std::vector<uint8_t>(static_cast<size_t>(n), 1); }

int main()
{
    // Beautiful: a straight 40-tile edge becomes irregular, no straight run over 4, area within 3 %
    {
        const A::Input in = straightEdge(48, 32, 16, 2);
        A::Options o;
        o.seed = 7;
        const A::Result r = A::reshape(in, o);
        CHECK(r.error.empty(), "no error");
        CHECK(r.longestRunBefore >= 40, "the input runs straight: " + std::to_string(r.longestRunBefore));
        CHECK(r.longestRunAfter <= 4, "no straight run over 4: " + std::to_string(r.longestRunAfter));
        CHECK(r.areaDrift <= 0.03, "area within 3 %: " + std::to_string(r.areaDrift));
        CHECK(r.changed > 20, "the line moved: " + std::to_string(r.changed));
        const double g0 = count(in.labels, in.mask, 1), g1 = count(r.labels, in.mask, 1);
        CHECK(std::fabs(g1 - g0) / g0 <= 0.03, "grass area within 3 %");
        CHECK(pieces(r.labels, all(48 * 32), 48, 32, 1) == 1 && pieces(r.labels, all(48 * 32), 48, 32, 0) == 1,
              "each region stays one piece");
        // the line wanders: its row differs by column over at least three rows
        int lo = 99, hi = -1;
        for (int x = 2; x < 46; ++x) {
            int y = 2;
            while (y < 30 && r.labels[static_cast<size_t>(y * 48 + x)] == 1) ++y;
            lo = std::min(lo, y);
            hi = std::max(hi, y);
        }
        CHECK(hi - lo >= 2, "the line spans " + std::to_string(hi - lo + 1) + " rows");
        // nothing outside the mask changed
        bool outside = true;
        for (size_t i = 0; i < in.labels.size(); ++i)
            if (!in.mask[i] && r.labels[i] != in.labels[i]) outside = false;
        CHECK(outside, "nothing outside the mask changes");
        // deterministic, and another seed gives another line
        CHECK(A::reshape(in, o).labels == r.labels, "same seed, same line");
        o.seed = 8;
        CHECK(A::reshape(in, o).labels != r.labels, "another seed, another line");
    }
    // many seeds and a vertical edge: the rules hold every time
    {
        int worstRun = 0, split = 0;
        double worstArea = 0;
        for (uint32_t seed = 1; seed <= 40; ++seed) {
            A::Input in = straightEdge(36, 36, 18, 1);
            if (seed % 2) { // a vertical edge: transpose
                for (int y = 0; y < 36; ++y)
                    for (int x = 0; x < 36; ++x) in.labels[static_cast<size_t>(y * 36 + x)] = x < 18 ? 1 : 0;
            }
            A::Options o;
            o.seed = seed;
            const A::Result r = A::reshape(in, o);
            worstRun = std::max(worstRun, r.longestRunAfter);
            worstArea = std::max(worstArea, r.areaDrift);
            split += pieces(r.labels, all(36 * 36), 36, 36, 1) != 1 || pieces(r.labels, all(36 * 36), 36, 36, 0) != 1;
        }
        CHECK(split == 0, "40 seeds: a region split in " + std::to_string(split));
        CHECK(worstRun <= 4, "40 seeds: longest straight run " + std::to_string(worstRun));
        CHECK(worstArea <= 0.03, "40 seeds: area drift " + std::to_string(worstArea));
    }
    // fixed cells and cells with no ground never change
    {
        A::Input in = straightEdge(30, 20, 10, 0);
        in.fixed.assign(in.labels.size(), 0);
        for (int x = 10; x < 14; ++x) in.fixed[static_cast<size_t>(10 * 30 + x)] = 1;
        for (int x = 20; x < 23; ++x) in.labels[static_cast<size_t>(9 * 30 + x)] = -1;
        A::Options o;
        o.seed = 3;
        const A::Result r = A::reshape(in, o);
        bool kept = true;
        for (size_t i = 0; i < in.labels.size(); ++i)
            if ((in.fixed[i] || in.labels[i] < 0) && r.labels[i] != in.labels[i]) kept = false;
        CHECK(kept, "fixed and empty cells kept");
    }
    // Beautify: smoothing only, a ragged edge gets fewer corners, no warp of a straight one
    {
        A::Input in = straightEdge(30, 20, 10, 0);
        A::Options o;
        o.mode = A::Mode::Beautify;
        const A::Result straight = A::reshape(in, o);
        CHECK(straight.changed == 0, "Beautify leaves a clean straight edge: " + std::to_string(straight.changed));
        for (int x = 0; x < 30; x += 3) in.labels[static_cast<size_t>(10 * 30 + x)] = 1; // one-tile spurs
        in.labels[static_cast<size_t>(4 * 30 + 4)] = 0;                                    // a one-tile hole
        const A::Result r = A::reshape(in, o);
        CHECK(r.labels[static_cast<size_t>(4 * 30 + 4)] == 1, "the hole goes");
        int spurs = 0;
        for (int x = 1; x < 29; ++x) spurs += r.labels[static_cast<size_t>(10 * 30 + x)] == 1;
        CHECK(spurs == 0, "the spurs go: " + std::to_string(spurs));
        CHECK(r.areaDrift <= 0.03, "Beautify keeps the area: " + std::to_string(r.areaDrift));
    }
    // Mountain: rock (2) against earth (0): no straight run over 3, rock never one tile thin, area kept
    {
        A::Input in = straightEdge(40, 30, 12, 1);
        for (int &l : in.labels) l = l == 1 ? 2 : 0;
        A::Options o;
        o.mode = A::Mode::Mountain;
        o.mountainLabel = 2;
        o.seed = 5;
        const A::Result r = A::reshape(in, o);
        CHECK(r.longestRunAfter <= 3, "mountain: longest run " + std::to_string(r.longestRunAfter));
        CHECK(r.areaDrift <= 0.03, "mountain: area " + std::to_string(r.areaDrift));
        int thin = 0;
        for (int y = 2; y < 28; ++y)
            for (int x = 2; x < 38; ++x) {
                if (r.labels[static_cast<size_t>(y * 40 + x)] != 2) continue;
                const bool n = r.labels[static_cast<size_t>((y - 1) * 40 + x)] == 2, s = r.labels[static_cast<size_t>((y + 1) * 40 + x)] == 2;
                const bool e = r.labels[static_cast<size_t>(y * 40 + x + 1)] == 2, w = r.labels[static_cast<size_t>(y * 40 + x - 1)] == 2;
                const int k = n + s + e + w;
                if (k <= 1 || (k == 2 && ((n && s) || (e && w)))) ++thin;
            }
        CHECK(thin == 0, "rock never one tile thin: " + std::to_string(thin));
    }
    // borders again: the reshaped boundary gets border pieces by the editor's rule, on the lower ground only
    {
        const A::Input in = straightEdge(32, 24, 12, 2);
        A::Options o;
        o.seed = 2;
        const A::Result r = A::reshape(in, o);
        T::GroundTable table;
        T::GroundDef dirt, grass;
        dirt.name = "dirt";
        dirt.zorder = 1;
        dirt.ids = {{100, 1}};
        grass.name = "grass";
        grass.zorder = 5;
        grass.ids = {{200, 1}};
        grass.border = "grass";
        for (int s = 1; s < 13; ++s) grass.slots[static_cast<size_t>(s)] = 1000 + s;
        table.grounds = {dirt, grass};
        const T::Borderized b = T::borderize(table, r.labels, 32, 24, 1);
        int boundary = 0, bordered = 0, wrong = 0;
        for (int y = 0; y < 24; ++y)
            for (int x = 0; x < 32; ++x) {
                const size_t i = static_cast<size_t>(y * 32 + x);
                bool touches = false;
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx)
                        if (x + dx >= 0 && y + dy >= 0 && x + dx < 32 && y + dy < 24 &&
                            r.labels[static_cast<size_t>((y + dy) * 32 + x + dx)] == 1)
                            touches = true;
                if (r.labels[i] == 0 && touches) {
                    ++boundary;
                    bordered += b.borders[i].empty() ? 0 : 1;
                }
                if (r.labels[i] == 1 && !b.borders[i].empty()) ++wrong;
            }
        CHECK(boundary > 0 && bordered == boundary, "every dirt tile next to grass gets a piece: " +
                                                         std::to_string(bordered) + " of " + std::to_string(boundary));
        CHECK(wrong == 0, "no piece on the higher ground");
    }
    // bad input
    {
        A::Input in;
        in.w = 4;
        in.h = 4;
        in.labels.assign(3, 0);
        CHECK(!A::reshape(in, A::Options()).error.empty(), "wrong size refused");
    }
    CHECK(std::string(A::beautifulLabel().pt) == "Bordas artesanais bonitas", "pt-BR label");
    CHECK(A::summary(A::Result(), A::Mode::Mountain, true).find("montanha") != std::string::npos, "pt-BR summary");

    if (fails) {
        std::printf("artisan core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("artisan core: all checks passed\n");
    return 0;
}
