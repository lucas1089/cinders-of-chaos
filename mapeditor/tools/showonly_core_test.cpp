// Test of "Show only (Mostrar só)" of the map editor: cindersshowonly.h (patch 0092). The kinds and their bits, the
// classification of an item from its facts, the presets, the mask written and read as text, toggles that never empty
// the view, and the status line in both languages. Run from the repository root.

#include "cindersshowonly.h"

#include <cstdio>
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

namespace S = cinders_showonly;

int main()
{
    // kinds: eight bits, distinct, all of them make kAll
    uint32_t all = 0;
    std::set<std::string> keys;
    for (const S::KindInfo &k : S::kinds()) {
        CHECK((all & k.kind) == 0, std::string("distinct bit ") + k.key);
        all |= k.kind;
        keys.insert(k.key);
        CHECK(std::string(k.pt).size() > 0 && std::string(k.en).size() > 0, std::string("labels ") + k.key);
    }
    CHECK(all == S::kAll && S::kinds().size() == 8 && keys.size() == 8, "eight kinds make all");

    // classification
    S::Facts f;
    f.ground = true;
    f.border = true;
    f.pickup = true;
    CHECK(S::classify(f) == S::Ground, "a ground is ground first");
    f = {};
    f.border = true;
    f.bottom = true;
    CHECK(S::classify(f) == S::Borders, "a border item");
    f = {};
    f.wallBrush = true;
    f.pickup = true;
    CHECK(S::classify(f) == S::Walls, "a wall brush item or door");
    f = {};
    f.bottom = true;
    CHECK(S::classify(f) == S::Walls, "a bottom item that cannot be picked up");
    f.pickup = true;
    CHECK(S::classify(f) == S::Items, "a bottom item that can be picked up is an item");
    f = {};
    f.pickup = true;
    CHECK(S::classify(f) == S::Items, "pickupable");
    CHECK(S::classify(S::Facts{}) == S::Decoration, "the rest is decoration");

    // masks
    CHECK(S::clean(0) == S::kAll && S::clean(0x100) == S::kAll && S::clean(S::Walls | 0x300) == S::Walls, "clean");
    CHECK(!S::filtering(0) && !S::filtering(S::kAll) && S::filtering(S::Ground), "filtering");
    CHECK(S::shows(S::Ground | S::Walls, S::Walls) && !S::shows(S::Ground | S::Walls, S::Items) && S::shows(0, S::Items), "shows");

    // text
    CHECK(S::toText(S::kAll) == "all" && S::toText(0) == "all", "all as text");
    CHECK(S::toText(S::Walls | S::Ground) == "ground,walls", S::toText(S::Walls | S::Ground));
    CHECK(S::fromText("ground,walls") == (S::Ground | S::Walls), "read back");
    CHECK(S::fromText(" walls , items ,nope") == (S::Walls | S::Items), "spaces and an unknown key");
    CHECK(S::fromText("") == S::kAll && S::fromText("nope") == S::kAll && S::fromText("all") == S::kAll, "empty, unknown, all");
    for (uint32_t m = 1; m <= S::kAll; ++m) CHECK(S::fromText(S::toText(m)) == m, "round trip " + std::to_string(m));

    // presets
    CHECK(S::presets().front().mask == S::kAll && std::string(S::presets().front().key) == "all", "the first preset shows all");
    std::set<uint32_t> masks;
    for (const S::Preset &p : S::presets()) {
        masks.insert(p.mask);
        CHECK(S::presetMask(p.key) == p.mask && S::presetOf(p.mask) == p.key, std::string("preset ") + p.key);
        CHECK(S::clean(p.mask) == p.mask, std::string("a preset is a clean mask ") + p.key);
    }
    CHECK(masks.size() == S::presets().size(), "presets differ");
    CHECK(S::presetMask("terrain") == (S::Ground | S::Borders | S::Walls), "terrain");
    CHECK(S::presetOf(S::Ground | S::Items) == "" && S::presetMask("nope") == S::kAll, "no preset");

    // toggles
    CHECK(S::toggle(S::kAll, S::Items) == (S::kAll & ~S::Items), "turn one off");
    CHECK(S::toggle(S::Ground, S::Walls) == (S::Ground | S::Walls), "turn one on");
    CHECK(S::toggle(S::Ground, S::Ground) == S::Ground, "the last kind stays on");

    // texts
    CHECK(S::summary(S::kAll, false) == "Showing everything." && S::summary(S::kAll, true) == "Mostrando tudo.", "everything");
    CHECK(S::summary(S::Ground | S::Walls, false) == "Show only: Ground, Walls.", S::summary(S::Ground | S::Walls, false));
    CHECK(S::summary(S::Ground | S::Walls, true) == "Mostrar só: Chão, Paredes.", S::summary(S::Ground | S::Walls, true));

    if (fails) {
        std::printf("showonly core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("showonly core: all checks passed\n");
    return 0;
}
