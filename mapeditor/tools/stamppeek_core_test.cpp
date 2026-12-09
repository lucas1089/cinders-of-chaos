// Test of the stamp preview under the cursor: cindersstamppeek.h (patch 0280, O836 follow-up). The preview shows the
// placement the next click makes (same seed, so the same variant, turn and mirror), its sprites in draw order, cells
// off the map left out, and the status line in English and pt-BR.

#include "cindersstamppeek.h"

#include <cstdio>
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

namespace K = cinders_stamppeek;
namespace S = cinders_stamps;

// the click of MapBrushController::nextStampSeed: the state moves to the seed it hands out
struct Brush {
    uint32_t state = 0x53544d31u;
    uint32_t click()
    {
        state = K::nextSeed(state);
        return state;
    }
};

static S::Stamp stampOf()
{
    S::Stamp s;
    s.name = "rocks";
    s.randomTurn = true;
    s.randomMirror = true;
    for (int k = 0; k < 3; ++k) {
        S::Variant v;
        v.weight = 1 + k;
        v.cells.push_back(S::Cell{0, 0, {100 + k}});
        v.cells.push_back(S::Cell{1, 0, {200, 201}});
        v.cells.push_back(S::Cell{0, 1, {300}});
        s.variants.push_back(v);
    }
    return s;
}

int main()
{
    const S::Stamp s = stampOf();
    const S::Facts facts; // every item free to turn
    CHECK(K::nextSeed(0x53544d31u) == S::mix32(0x53544d31u + 0x9e3779b9u), "the brush's formula");

    // over many clicks the preview before each click equals what the click places
    Brush b;
    int turned = 0, mirrored = 0;
    bool variants[3] = {false, false, false};
    for (int i = 0; i < 200; ++i) {
        const S::Placement shown = K::next(s, facts, b.state, 50, 60);
        const S::Placement laid = S::place(s, facts, b.click(), 50, 60);
        CHECK(shown.ok() && laid.ok(), "ok");
        CHECK(shown.variant == laid.variant && shown.quarter == laid.quarter && shown.mirror == laid.mirror, "same draw");
        const std::vector<K::Sprite> a = K::ghost(shown), c = K::ghost(laid);
        bool same = a.size() == c.size();
        for (size_t j = 0; same && j < a.size(); ++j) same = a[j].x == c[j].x && a[j].y == c[j].y && a[j].id == c[j].id;
        CHECK(same, "same sprites");
        turned += shown.quarter != 0;
        mirrored += shown.mirror;
        if (shown.variant >= 0 && shown.variant < 3) variants[shown.variant] = true;
    }
    CHECK(turned > 0 && mirrored > 0 && variants[0] && variants[1] && variants[2], "the preview follows every draw");

    // draw order: north row first, west to east, items bottom first; off the map left out
    {
        S::Placement p;
        p.cells.push_back(S::Cell{5, 6, {1}});
        p.cells.push_back(S::Cell{4, 5, {2, 3}});
        p.cells.push_back(S::Cell{6, 5, {4}});
        p.cells.push_back(S::Cell{-1, 5, {5}});
        p.cells.push_back(S::Cell{2, 70000, {6}});
        p.cells.push_back(S::Cell{3, 5, {0}});
        const std::vector<K::Sprite> g = K::ghost(p);
        CHECK(g.size() == 4, "four sprites");
        if (g.size() == 4) {
            CHECK(g[0].x == 4 && g[0].id == 2 && g[1].id == 3, "west first, bottom first");
            CHECK(g[2].x == 6 && g[2].y == 5 && g[3].y == 6, "row by row");
        }
    }

    // lines
    {
        S::Placement p;
        p.variant = 1;
        p.quarter = 1;
        p.mirror = true;
        CHECK(K::line(s, p, false) == "Stamp: variant 2 of 3, turned 90 degrees, mirrored. A click places it.", "line en");
        CHECK(K::line(s, p, true) == "Carimbo: varia\xC3\xA7\xC3\xA3o 2 de 3, girada 90 graus, espelhada. Um clique a coloca.", "line pt");
        S::Stamp bad;
        const S::Placement q = K::next(bad, facts, 1, 0, 0);
        CHECK(!q.ok() && K::line(bad, q, false) == "Stamp: the stamp needs a name.", "bad stamp line");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("stamppeek core: all checks passed\n");
    return 0;
}
