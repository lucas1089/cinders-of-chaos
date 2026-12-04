// Test of View > Show only on the minimap of the map editor: cindersshowmini.h (patch 0099, O861) with
// cindersshowonly.h (0092). The colour of a tile is its topmost item that is shown and has a minimap colour (blank when
// none), the plain minimap when nothing filters, the cache key (0 without a filter, one key a mask, never 0 while
// filtering) and the note in English and pt-BR. Run from the repository root.

#include "cindersshowmini.h"

#include <cstdio>
#include <set>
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

namespace M = cinders_showmini;
namespace S = cinders_showonly;

int main()
{
    // a tile: ground (colour 24), a border (no colour), a wall (colour 86), a loose item (colour 0)
    const std::vector<int> colours = {24, 0, 86, 0};
    const std::vector<S::Kind> kinds = {S::Ground, S::Borders, S::Walls, S::Items};
    auto colourOf = [&](size_t i) { return colours[i]; };
    auto shownBy = [&](uint32_t mask) { return [&kinds, mask](size_t i) { return S::shows(mask, kinds[i]); }; };

    CHECK(M::colorIndex(4, colourOf, {}) == 86, "plain: the topmost coloured item");
    CHECK(M::colorIndex(4, colourOf, shownBy(S::kAll)) == 86, "all kinds");
    CHECK(M::colorIndex(4, colourOf, shownBy(S::presetMask("ground"))) == 24, "ground only: the ground's colour");
    CHECK(M::colorIndex(4, colourOf, shownBy(S::Walls | S::Items)) == 86, "walls and items");
    CHECK(M::colorIndex(4, colourOf, shownBy(S::Items)) == 0, "items only: no coloured item, blank");
    CHECK(M::colorIndex(4, colourOf, shownBy(S::Decoration)) == 0, "decoration only: blank");
    CHECK(M::colorIndex(0, colourOf, {}) == 0, "an empty tile");
    CHECK(M::colorIndex(4, {}, {}) == 0, "no colours");
    {
        const std::vector<int> odd = {300, -1, 255};
        CHECK(M::colorIndex(3, [&](size_t i) { return odd[i]; }, {}) == 255, "out of range colours skipped");
        CHECK(M::colorIndex(2, [&](size_t i) { return odd[i]; }, {}) == 0, "none in range");
    }

    // the cache key
    CHECK(M::cacheKey(S::kAll) == 0 && M::cacheKey(0) == 0, "no filter: key 0 (an empty mask is All)");
    std::set<uint32_t> keys;
    for (const S::Preset &p : S::presets()) {
        const uint32_t mask = S::presetMask(p.key);
        const uint32_t key = M::cacheKey(mask);
        CHECK(S::filtering(mask) == (key != 0), std::string("key and filter agree: ") + p.key);
        if (key) keys.insert(key);
    }
    CHECK(keys.size() + 1 == S::presets().size(), "one key a preset");
    CHECK(M::cacheKey(S::Ground) != 0 && M::cacheKey(S::Ground) != M::cacheKey(S::Items), "different masks, different keys");

    // the note
    CHECK(M::noteText(S::kAll, false).empty(), "no note without a filter");
    CHECK(M::noteText(S::Ground, false) == "The minimap shows only these kinds too.", "note");
    CHECK(M::noteText(S::Ground, true) == "O minimapa também mostra só esses tipos.", "note pt");

    if (fails) {
        std::printf("showmini core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("showmini core: all checks passed\n");
    return 0;
}
