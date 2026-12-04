// Test of the variety pass of the map editor: cindersvariety.h (patch 0094) with cindersjson.h (0040). Families from
// a brushes file (ground items, each doodad alternate apart, chance 0 never picked, one id one family), the seeded
// pick (the same every time, never the item's own id, the ratio held over many tiles, the weights), the switches for
// grounds and decoration, items outside the families untouched, and the texts. Run from the repository root.

#include "cindersvariety.h"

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

namespace V = cinders_variety;

static const char *kBrushes = R"({
  "borders": {"grass border": [0, 4000, 4001, 4002]},
  "grounds": {
    "grass": {"lookid": 100, "items": [[100, 50], [101, 25], [102, 25], [103, 0]], "borders": [{"align": "outer", "border": "grass border"}]},
    "sand": {"lookid": 200, "items": [[200, 10]]},
    "dirt": {"lookid": 300, "items": [[300, 10], [301, 30]]}
  },
  "walls": {"stone wall": {"items": {"6": [[1050, 500], [1052, 0]]}}},
  "doodads": {
    "stairs": {"lookid": 3219, "alternates": [{"singles": [[3219, 10]]}, {"singles": [[3220, 10]]}]},
    "flowers": {"lookid": 500, "alternates": [{"singles": [[500, 10], [501, 10], [502, 10]]}, {"singles": [[510, 10], [511, 10]]}]},
    "zzz": {"alternates": [{"singles": [[100, 10], [600, 10]]}]},
    "dead": {"alternates": [{"singles": [[700, 0], [701, 0]]}]}
  }
})";

int main()
{
    cinders_json::Value root;
    std::string err;
    CHECK(cinders_json::parse(kBrushes, root, &err), "parse " + err);
    V::Table t;
    CHECK(t.fromBrushes(root, &err), "families " + err);
    // grass, dirt, flowers#0, flowers#1, zzz (600 only new: 100 is grass); sand and stairs have one id, dead none pickable
    CHECK(t.families.size() == 5, "five families: " + std::to_string(t.families.size()));
    CHECK(t.find(100) >= 0 && t.families[static_cast<size_t>(t.find(100))].name == "ground:grass", "100 is grass first");
    CHECK(t.find(200) < 0 && t.find(3219) < 0 && t.find(3220) < 0 && t.find(700) < 0, "one-id families and dead ones left out");
    CHECK(t.find(4000) < 0 && t.find(1050) < 0, "borders and walls are never families");
    CHECK(t.find(500) == t.find(502) && t.find(500) != t.find(510), "doodad alternates stay apart");
    CHECK(t.families[static_cast<size_t>(t.find(300))].ground && !t.families[static_cast<size_t>(t.find(500))].ground, "ground flag");
    {
        V::Table bad;
        cinders_json::Value v;
        cinders_json::parse("[]", v, nullptr);
        CHECK(!bad.fromBrushes(v), "not an object");
        cinders_json::parse("{\"borders\": {}}", v, nullptr);
        CHECK(!bad.fromBrushes(v), "no grounds or doodads");
    }

    V::Options o;
    o.seed = 7;
    o.ratio = 100;
    // ratio 100: every family item swapped, never to itself, never to a chance 0 variant
    std::map<int, int> got;
    for (int y = 0; y < 100; ++y)
        for (int x = 0; x < 100; ++x) {
            const int n = V::pick(t, o, 1000 + x, 1000 + y, 7, 0, 100);
            CHECK(n == 101 || n == 102, "grass to 101 or 102");
            ++got[n];
        }
    CHECK(got[101] > 4000 && got[102] > 4000, "equal weights split the picks");
    for (int y = 0; y < 50; ++y)
        for (int x = 0; x < 50; ++x) CHECK(V::pick(t, o, x, y, 7, 0, 103) != 103, "chance 0 is swapped away");
    // weights: dirt 300 -> 301 always (the only other), 301 -> 300 always
    CHECK(V::pick(t, o, 5, 5, 7, 0, 300) == 301 && V::pick(t, o, 5, 5, 7, 0, 301) == 300, "the other of two");

    // deterministic, and the seed matters
    o.ratio = 50;
    int same = 0, differ = 0, swapped = 0;
    for (int i = 0; i < 4000; ++i) {
        const int a = V::pick(t, o, i % 64, i / 64, 7, 1, 500), b = V::pick(t, o, i % 64, i / 64, 7, 1, 500);
        CHECK(a == b, "same seed, same pick");
        o.seed = 8;
        const int c = V::pick(t, o, i % 64, i / 64, 7, 1, 500);
        o.seed = 7;
        (a == c ? same : differ) += 1;
        swapped += a != 0;
        CHECK(a == 0 || a == 501 || a == 502, "a flower to another flower of its alternate");
    }
    CHECK(differ > 1000, "another seed, other picks");
    CHECK(std::abs(swapped - 2000) < 200, "the ratio is held: " + std::to_string(swapped));
    o.ratio = 0;
    CHECK(V::pick(t, o, 1, 1, 7, 0, 100) == 0, "ratio 0 swaps nothing");
    o.ratio = 250;
    CHECK(V::pick(t, o, 1, 1, 7, 0, 100) != 0, "a ratio over 100 is 100");

    // switches and items outside the families
    o.ratio = 100;
    o.grounds = false;
    CHECK(V::pick(t, o, 1, 1, 7, 0, 100) == 0 && V::pick(t, o, 1, 1, 7, 1, 510) == 511, "grounds off");
    o.grounds = true;
    o.decoration = false;
    CHECK(V::pick(t, o, 1, 1, 7, 1, 510) == 0 && V::pick(t, o, 1, 1, 7, 0, 300) == 301, "decoration off");
    o.decoration = true;
    CHECK(V::pick(t, o, 1, 1, 7, 0, 4000) == 0 && V::pick(t, o, 1, 1, 7, 0, 1050) == 0 && V::pick(t, o, 1, 1, 7, 0, 200) == 0,
          "borders, walls, single grounds untouched");
    // the stack place changes the draw
    int slotDiffer = 0;
    o.ratio = 50;
    for (int i = 0; i < 200; ++i) slotDiffer += V::pick(t, o, i, 3, 7, 1, 500) != V::pick(t, o, i, 3, 7, 2, 500);
    CHECK(slotDiffer > 20, "the stack place is part of the draw");

    // texts
    V::Counts c;
    c.grounds = 12;
    c.decoration = 4;
    c.considered = 40;
    CHECK(V::summary(c, false, false) == "12 grounds and 4 decoration items swapped of 40 with variants.", V::summary(c, false, false));
    CHECK(V::summary(c, true, true) == "Prévia: 12 chãos e 4 decorações trocados de 40 com variantes.", V::summary(c, true, true));
    CHECK(std::string(V::menuLabel().pt) == "Passada de variedade", "label");

    if (fails) {
        std::printf("variety core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("variety core: all checks passed\n");
    return 0;
}
