// Test of the erosion patterns of the Auto-organize panel: cinderserosion.h (with cinderstilecore.h and
// cindersjson.h). Synthetic label grids only.

#include "cinderserosion.h"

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

namespace E = cinders_erosion;

constexpr int GRASS = 0, EARTH = 1, GRAVEL = 2;

// grass on the west 24 columns, earth on the east 8 of a 32 x 20 grid
static E::Input field()
{
    E::Input in;
    in.w = 32;
    in.h = 20;
    in.labels.assign(static_cast<size_t>(32 * 20), GRASS);
    for (int y = 0; y < 20; ++y)
        for (int x = 24; x < 32; ++x) in.labels[static_cast<size_t>(y * 32 + x)] = EARTH;
    return in;
}

// the 4-step distance of a grass cell from the earth (the edge is column 23)
static int edgeDist(int x) { return 24 - x; }

int main()
{
    const E::Input in = field();
    E::Options o;
    o.depth = 4;
    o.strength = 0.7;
    o.seed = 11;
    const E::Result r = E::erode(in, o);
    CHECK(r.ok(), "erosion ok");
    CHECK(r.target == GRASS, "the most common ground is the target");
    CHECK(r.eatenCount > 10, "a good share eaten");
    int bandCells = 0;
    for (int y = 0; y < 20; ++y)
        for (int x = 0; x < 32; ++x) {
            const size_t i = static_cast<size_t>(y * 32 + x);
            if (x < 24 && edgeDist(x) <= 4) ++bandCells;
            if (r.eaten[i]) {
                CHECK(x < 24 && edgeDist(x) <= 4, "eaten only inside the band");
                CHECK(r.labels[i] == EARTH, "an eaten cell takes the ground across the edge");
            }
            if (x >= 24) CHECK(r.labels[i] == EARTH, "the other ground never changes");
        }
    CHECK(r.eatenCount < bandCells, "not the whole band");
    CHECK(r.changed == r.eatenCount, "changed counts the eaten cells");
    // the nearer the edge, the more eaten
    {
        int near = 0, far = 0;
        for (int y = 0; y < 20; ++y) {
            near += r.eaten[static_cast<size_t>(y * 32 + 23)];
            far += r.eaten[static_cast<size_t>(y * 32 + 20)];
        }
        CHECK(near > far, "the edge column loses more than the fourth one");
    }
    // joined to the edge: every eaten cell reaches the earth through eaten cells
    {
        std::vector<uint8_t> seen(r.eaten.size(), 0);
        std::vector<int> q;
        for (int y = 0; y < 20; ++y)
            if (r.eaten[static_cast<size_t>(y * 32 + 23)]) {
                seen[static_cast<size_t>(y * 32 + 23)] = 1;
                q.push_back(y * 32 + 23);
            }
        for (size_t h = 0; h < q.size(); ++h) {
            const int c = q[h], x = c % 32, y = c / 32;
            const int nb[4][2] = {{x + 1, y}, {x - 1, y}, {x, y + 1}, {x, y - 1}};
            for (const auto &p : nb) {
                if (p[0] < 0 || p[1] < 0 || p[0] >= 32 || p[1] >= 20) continue;
                const size_t o2 = static_cast<size_t>(p[1] * 32 + p[0]);
                if (r.eaten[o2] && !seen[o2]) {
                    seen[o2] = 1;
                    q.push_back(static_cast<int>(o2));
                }
            }
        }
        for (size_t i = 0; i < seen.size(); ++i)
            if (r.eaten[i]) CHECK(seen[i], "no hole in the middle");
    }
    // deterministic, a new seed a new edge, a stronger erosion eats a superset
    {
        const E::Result again = E::erode(in, o);
        CHECK(again.labels == r.labels, "same seed, same edge");
        E::Options o2 = o;
        o2.seed = 12;
        CHECK(E::erode(in, o2).labels != r.labels, "another seed, another edge");
        E::Options weak = o;
        weak.strength = 0.35;
        const E::Result w = E::erode(in, weak);
        CHECK(w.eatenCount < r.eatenCount, "weaker eats less");
        for (size_t i = 0; i < w.eaten.size(); ++i)
            if (w.eaten[i]) CHECK(r.eaten[i], "the stronger erosion keeps every cell of the weaker");
        E::Options none = o;
        none.strength = 0;
        CHECK(E::erode(in, none).eatenCount == 0, "strength 0 eats nothing");
    }
    // mask and fixed cells
    {
        E::Input m = in;
        m.mask.assign(m.labels.size(), 0);
        for (int y = 0; y < 10; ++y)
            for (int x = 0; x < 32; ++x) m.mask[static_cast<size_t>(y * 32 + x)] = 1;
        m.fixed.assign(m.labels.size(), 0);
        for (int y = 0; y < 10; ++y) m.fixed[static_cast<size_t>(y * 32 + 23)] = 1;
        const E::Result rm = E::erode(m, o);
        for (int y = 0; y < 20; ++y)
            for (int x = 0; x < 32; ++x) {
                const size_t i = static_cast<size_t>(y * 32 + x);
                if (y >= 10 || x == 23) CHECK(!rm.eaten[i], "outside the mask or fixed: never eaten");
            }
    }
    // a named erosion ground
    {
        E::Options to = o;
        to.erodeTo = GRAVEL;
        const E::Result rt = E::erode(in, to);
        for (size_t i = 0; i < rt.eaten.size(); ++i)
            if (rt.eaten[i]) CHECK(rt.labels[i] == GRAVEL, "eaten into the named ground");
    }
    // bordered erosion: a gravel ring between the eaten edge and the grass left
    {
        E::Options b = o;
        b.mode = E::Mode::Bordered;
        b.ringLabel = GRAVEL;
        const E::Result rb = E::erode(in, b);
        CHECK(rb.ok() && rb.ringCount > 0, "a ring laid");
        CHECK(rb.ringCount <= rb.eatenCount, "the ring lies on the eaten cells");
        for (int y = 0; y < 20; ++y)
            for (int x = 0; x < 32; ++x) {
                const size_t i = static_cast<size_t>(y * 32 + x);
                if (rb.ring[i]) CHECK(rb.labels[i] == GRAVEL && rb.eaten[i], "ring cells are gravel and eaten");
                // grass left never touches earth the erosion made: the ring sits between
                if (rb.labels[i] == GRASS && x < 23 && rb.eaten[i + 1] && !rb.ring[i + 1])
                    CHECK(false, "eaten earth beside grass without a ring");
            }
        E::Options noRing = b;
        noRing.ringLabel = -1;
        CHECK(!E::erode(in, noRing).ok(), "bordered erosion needs a ring ground");
        noRing.ringLabel = GRASS;
        CHECK(!E::erode(in, noRing).ok(), "the ring ground differs from the target");
        CHECK(E::summary(E::erode(in, noRing), E::Mode::Bordered, true).find("anel diferente") != std::string::npos,
              "pt-BR refusal");
    }
    // bad input and an even field with nothing to eat
    {
        E::Input bad = in;
        bad.labels.pop_back();
        CHECK(!E::erode(bad, o).ok(), "a short grid refused");
        E::Input flat;
        flat.w = 6;
        flat.h = 6;
        flat.labels.assign(36, GRASS);
        const E::Result rf = E::erode(flat, o);
        CHECK(rf.ok() && rf.eatenCount == 0, "no edge, nothing eaten");
        E::Input bare;
        bare.w = 3;
        bare.h = 3;
        bare.labels.assign(9, -1);
        CHECK(!E::erode(bare, o).ok(), "no ground refused");
    }
    CHECK(E::summary(r, E::Mode::Erosion, false).find("tile(s) eroded") != std::string::npos, "English summary");
    CHECK(std::string(E::borderedLabel().pt) == "Erosão com borda", "pt-BR label");

    if (fails) {
        std::printf("erosion core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("erosion core: all checks passed\n");
    return 0;
}
