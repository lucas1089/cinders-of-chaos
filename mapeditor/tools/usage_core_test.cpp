// Test of the usage palettes core of our map editor (O836, patch 0025, editor/core/cindersusage.h):
// Palette from Selection / Palette from Map (items and brushes by how often they are used) and "Used together
// with" (the keys that sit on the same or a neighbouring tile).
// The header is cut out of the patch (step "Map editor usage palettes, stamps and scatter" of
// .github/workflows/ci.yml) and built with g++ -std=c++17 -I DIR.
#include "cindersusage.h"

#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>

using namespace cinders_usage;

static int failures = 0;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond)) {                                                                 \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
            ++failures;                                                                \
        }                                                                              \
    } while (0)

static bool near(double a, double b, double tol) { return a > b - tol && a < b + tol; }

static Item it(int id, const std::string &key = std::string(), bool border = false)
{
    Item i;
    i.id = id;
    i.key = key;
    i.border = border;
    return i;
}

// a 10 x 10 grass field (two grass ids), a tree (doodad, two ids) on every 5th tile with a flower next to it on
// the east, a border piece on the first row, a lone stone in a corner
static std::map<std::pair<int, int>, std::vector<Item>> field()
{
    std::map<std::pair<int, int>, std::vector<Item>> m;
    for (int y = 0; y < 10; ++y)
        for (int x = 0; x < 10; ++x) {
            std::vector<Item> s;
            s.push_back(it((x + y) % 3 == 0 ? 4527 : 4526, "ground:grass"));
            if (y == 0) s.push_back(it(4550, "", true));
            if (x % 5 == 0 && y % 2 == 0) s.push_back(it(x == 0 ? 2700 : 2701, "doodad:Trees"));
            if (x % 5 == 1 && y % 2 == 0) s.push_back(it(2740, "doodad:Flowers"));
            if (x == 9 && y == 9) s.push_back(it(1285));
            m[{y, x}] = s;
        }
    return m;
}

// what the editor does: every tile with the stacks of the 8 tiles round it that exist
static UsageIndex indexOf(const std::map<std::pair<int, int>, std::vector<Item>> &m, bool skipBorders = true)
{
    UsageIndex idx(skipBorders);
    for (const auto &kv : m) {
        const int y = kv.first.first, x = kv.first.second;
        std::vector<std::vector<Item>> around;
        for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx) {
                if (!dx && !dy) continue;
                const auto n = m.find({y + dy, x + dx});
                if (n != m.end()) around.push_back(n->second);
            }
        idx.addTile(kv.second, around);
    }
    return idx;
}

static void testLabels()
{
    CHECK(label(Label::PaletteFromSelection) == "Palette from Selection");
    CHECK(label(Label::PaletteFromSelection, "pt") == "Paleta da sele\xC3\xA7\xC3\xA3o");
    CHECK(label(Label::PaletteFromMap, "pt-BR") == "Paleta do mapa");
    CHECK(label(Label::UsedTogether) == "Used together with");
    CHECK(label(Label::UsedTogether, "pt_BR") == "Usado junto com");
    CHECK(label(Label::ThemePalettes, "pt") == "Paletas por tema");
    CHECK(menuLabel(Label::PaletteFromMap) == "Palette from Map (Paleta do mapa)");
    CHECK(label(Label::UsageSelection) == "Usage: selection");
    CHECK(label(Label::UsageMap, "pt") == "Uso: mapa");
    for (Label l : {Label::PaletteFromSelection, Label::PaletteFromMap, Label::UsedTogether, Label::ThemePalettes,
                    Label::UsageSelection, Label::UsageMap})
        CHECK(!label(l).empty() && !label(l, "pt").empty() && label(l) != label(l, "pt"));
    CHECK(keyLabel("ground:cinders fine sand") == "cinders fine sand");
    CHECK(keyLabel("item:2700") == "item 2700");
    CHECK(keyLabel("plain") == "plain");
}

static void testRanking()
{
    UsageIndex idx = indexOf(field());
    CHECK(idx.tilesRead() == 100);
    CHECK(idx.bordersSkipped() == 10);
    const Ranking r = idx.ranking();
    CHECK(r.ok());
    CHECK(r.entries.size() == 4); // grass, trees, flowers, the stone; no border
    CHECK(r.entries[0].key == "ground:grass" && r.entries[0].tiles == 100 && near(r.entries[0].share, 1.0, 1e-9));
    // 4526 lies on 66 tiles, 4527 on 34: the palette shows the most used id
    CHECK(r.entries[0].id == 4526);
    CHECK(r.entries[0].ids.size() == 2 && r.entries[0].ids[0].second == 66 && r.entries[0].ids[1].second == 34);
    // trees and flowers: 10 tiles each (2 columns of trees, 2 of flowers, 5 rows); the tie goes by items, then key
    CHECK(r.entries[1].tiles == 10 && r.entries[2].tiles == 10);
    CHECK(r.entries[1].key == "doodad:Flowers" && r.entries[2].key == "doodad:Trees");
    // trees: 2700 on 5 tiles, 2701 on 5: the smaller id on a tie
    CHECK(r.entries[2].id == 2700);
    CHECK(r.entries[3].key == "item:1285" && r.entries[3].tiles == 1 && r.entries[3].id == 1285);
    const std::vector<int> ids = paletteIds(r);
    CHECK(ids == (std::vector<int>{4526, 2740, 2700, 1285}));

    Options o;
    o.minTiles = 2;
    CHECK(idx.ranking(o).entries.size() == 3);
    o.minTiles = 1;
    o.limit = 2;
    CHECK(idx.ranking(o).entries.size() == 2);

    // borders kept when asked
    UsageIndex all = indexOf(field(), false);
    CHECK(all.bordersSkipped() == 0);
    CHECK(all.ranking().entries.size() == 5);

    UsageIndex empty;
    CHECK(!empty.ranking().ok());
    UsageIndex onlyBorders;
    onlyBorders.addTile({it(4550, "", true)});
    CHECK(!onlyBorders.ranking().ok());
    CHECK(onlyBorders.ranking().tilesRead == 1);
}

static void testUsedWith()
{
    UsageIndex idx = indexOf(field());
    // every tree has a flower east of it and grass under it
    CHECK(idx.nearCount("doodad:Trees", "doodad:Flowers") == 10);
    CHECK(idx.nearCount("doodad:Trees", "ground:grass") == 10);
    CHECK(idx.nearCount("doodad:Trees", "doodad:Trees") == 0);
    CHECK(idx.nearCount("doodad:Trees", "item:9999") == 0);
    // the near tiles of the grass: all; of the flowers: the flower tiles and the ones round them
    CHECK(idx.keyNearTiles(idx.find("ground:grass")) == 100);
    const int flowerNear = idx.keyNearTiles(idx.find("doodad:Flowers"));
    CHECK(flowerNear > 10 && flowerNear < 100);

    const std::vector<Suggestion> s = idx.usedWith("doodad:Trees");
    CHECK(s.size() == 2);
    // the flowers go with the trees better than the grass that is everywhere (lift 1)
    CHECK(s[0].key == "doodad:Flowers");
    CHECK(s[0].id == 2740);
    CHECK(near(s[0].conf, 1.0, 1e-9));
    CHECK(near(s[0].lift, 100.0 / flowerNear, 1e-9));
    CHECK(s[1].key == "ground:grass" && near(s[1].lift, 1.0, 1e-9) && near(s[1].score, 1.0, 1e-9));
    // the lone stone is far from every tree: no suggestion
    for (const Suggestion &x : s) CHECK(x.key != "item:1285" && x.key != "doodad:Trees");
    CHECK(idx.usedWith("doodad:Trees", 1).size() == 1);
    CHECK(idx.usedWith("nothing:here").empty());
    // the stone met the grass on 1 tile and its 3 neighbours, the flowers never: under 3 near tiles from the stone
    CHECK(idx.usedWith("item:1285").size() == 0);
    CHECK(idx.usedWith("item:1285", 12, 1).size() == 1);
    // the grass: the trees and flowers each sit on 10 of its 100 tiles
    const std::vector<Suggestion> g = idx.usedWith("ground:grass");
    for (size_t i = 1; i < g.size(); ++i) CHECK(g[i - 1].score >= g[i].score);

    // a hand case: a and b on one tile, a next to c, a twice on a tile counts once
    UsageIndex h;
    h.addTile({it(1, "a"), it(2, "b")}, {{it(3, "c"), it(1, "a")}});
    h.addTile({it(1, "a"), it(2, "b"), it(1, "a")});
    CHECK(h.keyTiles(h.find("a")) == 2);
    CHECK(h.keyTiles(h.find("c")) == 0); // a neighbour counts no tile of its own
    CHECK(h.keyNearTiles(h.find("c")) == 1);
    CHECK(h.nearCount("a", "b") == 2 && h.nearCount("b", "a") == 2);
    CHECK(h.nearCount("a", "c") == 1 && h.nearCount("c", "a") == 0);
    const std::vector<Suggestion> sa = h.usedWith("a", 5, 1);
    CHECK(sa.size() == 2);
    // b: on every tile of a, near 2 of the 2 tiles: conf 1, lift 1; c: next to half of a's tiles, near 1 tile of 2
    CHECK(sa[0].key == "b" && near(sa[0].conf, 1.0, 1e-9) && near(sa[0].lift, 1.0, 1e-9) && near(sa[0].score, 1.0, 1e-9));
    CHECK(sa[1].key == "c" && near(sa[1].conf, 0.5, 1e-9) && near(sa[1].lift, 1.0, 1e-9) && near(sa[1].score, 0.5, 1e-9));
}

static void testNamesAndStride()
{
    CHECK(uniqueName("Usage: selection", {}) == "Usage: selection");
    CHECK(uniqueName("Usage: selection", {"Usage: selection"}) == "Usage: selection 2");
    CHECK(uniqueName("Usage: selection", {"Usage: selection", "Usage: selection 2"}) == "Usage: selection 3");
    CHECK(strideFor(10) == 1);
    CHECK(strideFor(kMapTileLimit) == 1);
    CHECK(strideFor(kMapTileLimit + 1) == 2);
    CHECK(strideFor(10LL * kMapTileLimit) == 10);
    UsageIndex idx = indexOf(field());
    const std::vector<std::string> lines = summary(idx.ranking(), "Usage: map", 3);
    CHECK(lines.size() == 2);
    CHECK(lines[0].find("\"Usage: map\": 4 brushes and items from 100 tiles (every 3th tile), 10 border pieces left out") == 0);
    CHECK(lines[1].find("Most used: grass 100%") == 0);
    UsageIndex empty;
    CHECK(summary(empty.ranking(), "x").size() == 1);
}

static void testIdZeroAndDeterminism()
{
    UsageIndex idx;
    idx.addTile({it(0, "ground:x"), it(-3)});
    CHECK(idx.keyCount() == 0);
    // the same tiles in the same order give the same ranking and suggestions
    UsageIndex a = indexOf(field()), b = indexOf(field());
    const Ranking ra = a.ranking(), rb = b.ranking();
    CHECK(ra.entries.size() == rb.entries.size());
    for (size_t i = 0; i < ra.entries.size(); ++i) CHECK(ra.entries[i].key == rb.entries[i].key && ra.entries[i].id == rb.entries[i].id);
    const auto sa = a.usedWith("ground:grass"), sb = b.usedWith("ground:grass");
    CHECK(sa.size() == sb.size());
    for (size_t i = 0; i < sa.size(); ++i) CHECK(sa[i].key == sb[i].key && sa[i].near == sb[i].near);
}

int main()
{
    testLabels();
    testRanking();
    testUsedWith();
    testNamesAndStride();
    testIdZeroAndDeterminism();
    if (failures) {
        std::fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("usage core: all checks passed\n");
    return 0;
}
