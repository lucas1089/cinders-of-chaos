// Test of the magic wand core of the map editor: cindersmagicwand.h. Synthetic maps only.

#include "cindersmagicwand.h"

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

namespace M = cinders_magicwand;

constexpr int GRASS = 4526, GRASS2 = 4527, DIRT = 103;

// rows of characters: g grass, h grass variant, d dirt, t grass with a tree, w a wall on grass, . nothing
static std::function<M::Cell(int, int)> mapOf(const std::vector<std::string> &rows)
{
    return [rows](int x, int y) {
        M::Cell c;
        if (y < 0 || y >= static_cast<int>(rows.size()) || x < 0 || x >= static_cast<int>(rows[static_cast<size_t>(y)].size())) return c;
        switch (rows[static_cast<size_t>(y)][static_cast<size_t>(x)]) {
        case 'g': c.ground = GRASS; c.family = 0; break;
        case 'h': c.ground = GRASS2; c.family = 0; break;
        case 'd': c.ground = DIRT; c.family = 1; break;
        case 't': c.ground = GRASS; c.family = 0; c.decoration = true; break;
        case 'w': c.ground = GRASS; c.family = 0; c.block = true; break;
        default: break;
        }
        return c;
    };
}

static bool has(const M::Result &r, int x, int y)
{
    for (const auto &t : r.tiles)
        if (t.first == x && t.second == y) return true;
    return false;
}

int main()
{
    const std::vector<std::string> rows = {
        "gggggdddd",
        "ghgtgdddd",
        "gggwwwddd",
        "dddgggggd",
        "hhhgtggdd",
    };
    const auto at = mapOf(rows);
    // same ground item, decoration included: the g and t tiles joined to (0, 0); h, dirt and the wall stop it
    {
        const M::Result r = M::select(0, 0, at);
        CHECK(r.ok(), "selects");
        CHECK(r.ground == GRASS, "the clicked ground");
        CHECK(has(r, 3, 1), "a tree tile on grass is in");
        CHECK(!has(r, 1, 1), "the grass variant is not the same item");
        CHECK(!has(r, 3, 2), "the wall stops it");
        CHECK(!has(r, 3, 3), "grass beyond the wall and dirt is another area");
        CHECK(r.tiles.size() == 12, "12 tiles: " + std::to_string(r.tiles.size()));
        CHECK(r.decorated == 1, "one tile with decoration");
        // row by row order
        CHECK(r.tiles.front() == std::make_pair(0, 0) && r.tiles.back() == std::make_pair(2, 2), "row by row");
    }
    // same family: the variant joins
    {
        M::Options o;
        o.sameFamily = true;
        const M::Result r = M::select(0, 0, at, o);
        CHECK(has(r, 1, 1), "same family takes the variant");
        CHECK(r.tiles.size() == 13, "13 tiles: " + std::to_string(r.tiles.size()));
    }
    // decoration off: the tree closes the area like another ground
    {
        M::Options o;
        o.includeDecoration = false;
        const M::Result r = M::select(0, 0, at, o);
        CHECK(!has(r, 3, 1), "decoration off: the tree tile is out");
        CHECK(r.decorated == 0, "no decorated tile");
        const M::Result onTree = M::select(3, 1, at, o);
        CHECK(!onTree.ok() && onTree.error == "decorated", "starting on decoration with it off is refused");
    }
    // dirt: the east block only, the dirt of the south west is another area
    {
        const M::Result r = M::select(8, 0, at);
        CHECK(r.ground == DIRT && r.tiles.size() == 14, "dirt area: " + std::to_string(r.tiles.size()));
    }
    // refusals
    {
        CHECK(M::select(3, 2, at).error == "blocked", "a wall is refused");
        CHECK(M::select(20, 20, at).error == "no ground", "no ground is refused");
        CHECK(M::whyText("blocked", true).find("parede") != std::string::npos, "pt-BR reason");
    }
    // a huge field: the window caps it, the area found is kept and said
    {
        const auto field = [](int, int) {
            M::Cell c;
            c.ground = GRASS;
            c.family = 0;
            return c;
        };
        const M::Result r = M::select(30000, 30000, field);
        CHECK(r.ok() && r.capped, "a field without end is capped");
        CHECK(r.tiles.size() <= M::kMaxTiles, "at most the tile limit");
        CHECK(M::summary(r, false).find("limit reached") != std::string::npos, "the summary says so");
        // near the map corner the search stays on the map
        const M::Result corner = M::select(0, 0, field);
        bool onMap = true;
        for (const auto &t : corner.tiles) onMap = onMap && t.first >= 0 && t.second >= 0;
        CHECK(onMap, "never off the map");
    }
    // deterministic
    CHECK(M::select(0, 0, at).tiles == M::select(0, 0, at).tiles, "same map, same area");
    CHECK(std::string(M::menuLabel().pt) == "Varinha mágica aqui", "pt-BR label");

    if (fails) {
        std::printf("magic wand core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("magic wand core: all checks passed\n");
    return 0;
}
