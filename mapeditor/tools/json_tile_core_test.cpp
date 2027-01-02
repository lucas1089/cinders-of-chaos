// Test of the JSON reader / writer and the shared tile core of the map editor's rule cores (O837):
// cindersjson.h and cinderstilecore.h, cut from mapeditor/patches/0040-rule-cores-json-tiles.patch.
// The CI step "Map editor rule cores (O837)" of .github/workflows/ci.yml cuts the headers out with awk and builds it
// with -Wall -Wextra and with the address and undefined behaviour sanitizers.
//
// Run from the repository root: it reads mapeditor/data/1098/cinders/cinders_brushes.json and the border and wall
// patterns of mapeditor/tools/map_lint_vectors.json (held to server/tools/map_tile_rules.py, itself held to the Lua
// originals, by map_lint_vectors_test.py).

#include "cindersjson.h"
#include "cinderstilecore.h"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", what, __LINE__);                                                        \
        }                                                                                                              \
    } while (0)

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

namespace J = cinders_json;
namespace T = cinders_tile;

int main()
{
    // ---- JSON
    J::Value v;
    std::string err;
    CHECK(J::parse("{\"a\": 1, \"b\": [true, false, null, -2.5e1, \"x\\u00e9\\ud83d\\ude00\"], \"c\": {}}", v, &err),
          "a plain document parses");
    CHECK(v.intOr("a", 0) == 1 && v.get("b")->arr.size() == 5 && v.get("b")->arr[3].num == -25.0, "numbers and arrays");
    CHECK(v.get("b")->arr[4].str == "x\xc3\xa9\xf0\x9f\x98\x80", "\\u escapes and a surrogate pair become UTF-8");
    CHECK(J::dump(v) == "{\"a\": 1, \"b\": [true, false, null, -25, \"x\xc3\xa9\xf0\x9f\x98\x80\"], \"c\": {}}",
          "dump keeps the key order and writes whole numbers plainly");
    J::Value back;
    CHECK(J::parse(J::dump(v, 2), back) && J::dump(back) == J::dump(v), "a pretty dump reads back to the same value");
    CHECK(!J::parse("{\"a\": 1,}", v, &err) && err.find("byte") != std::string::npos, "a trailing comma is refused");
    CHECK(!J::parse("[1] x", v), "trailing text is refused");
    CHECK(!J::parse("\"\\ud800\"", v), "a lone surrogate is refused");
    CHECK(!J::parse(std::string(500, '['), v), "deep nesting is refused, not a stack overflow");
    CHECK(!J::parse("\"a\nb\"", v), "a raw control character in a string is refused");
    J::Value o = J::Value::object();
    o.set("k", J::Value::number(0.3));
    o.set("s", J::Value::string("q\"\\\n"));
    o.set("k", J::Value::number(2));
    CHECK(J::dump(o) == "{\"k\": 2, \"s\": \"q\\\"\\\\\\n\"}", "set replaces in place; strings are escaped");
    CHECK(J::dump(J::Value::number(0.3)) == "0.3" && J::dump(J::Value::number(1e300)) == "1.0000000000000001e+300",
          "short exact fractions");

    // ---- hashing
    CHECK(T::hash4(1, 2, 3, 4) == T::hash4(1, 2, 3, 4) && T::hash4(1, 2, 3, 4) != T::hash4(2, 2, 3, 4), "hash4");
    double lo = 1, hi = 0;
    for (int i = 0; i < 2000; ++i) {
        const double f = T::fractal(7, 3, i * 0.37, i * 0.11, 8);
        lo = std::min(lo, f);
        hi = std::max(hi, f);
    }
    CHECK(lo >= 0 && hi < 1 && hi - lo > 0.3, "fractal noise in [0, 1) with spread");
    CHECK(T::pickWeighted({0, 3, 1}, 0.0) == 1 && T::pickWeighted({0, 3, 1}, 0.99) == 2 && T::pickWeighted({0}, 0.5) == -1,
          "weighted pick");
    CHECK(T::saltOf("torches") == T::saltOf("torches") && T::saltOf("a") != T::saltOf("b"), "salt by name");

    // ---- border and wall pieces against the shared vectors
    J::Value vec;
    CHECK(J::parse(readFile("mapeditor/tools/map_lint_vectors.json"), vec, &err), "the shared vectors parse");
    int nb = 0, bad = 0;
    if (const J::Value *bp = vec.get("border_patterns"))
        for (const auto &kv : bp->obj) {
            const int m = std::stoi(kv.first);
            auto b = [&](int k) { return ((m >> k) & 1) != 0; };
            std::string got;
            for (const auto &p : T::borderPieces(b(0), b(1), b(2), b(3), b(4), b(5), b(6), b(7)))
                got += (got.empty() ? "" : ",") + p;
            ++nb;
            if (got != kv.second.str) ++bad;
        }
    if (const J::Value *wp = vec.get("wall_patterns"))
        for (const auto &kv : wp->obj) {
            const int m = std::stoi(kv.first);
            ++nb;
            if (T::wallPiece((m & 1) != 0, (m & 2) != 0, (m & 4) != 0, (m & 8) != 0) != kv.second.str) ++bad;
        }
    CHECK(nb == 272 && bad == 0, "borderPieces and wallPiece equal the Python port of the Lua rules (256 + 16)");
    CHECK(T::borderSlot("n") == 1 && T::borderSlot("dsw") == 12 && T::borderSlot("x") == 0, "editor slots");
    CHECK(T::pieceSides("dne").size() == 3 && T::pieceSides("cse")[0] == std::make_pair(1, 1), "piece sides");

    // ---- our ground brushes
    J::Value brushes;
    T::GroundTable gt;
    CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_brushes.json"), brushes, &err) && gt.fromBrushes(brushes),
          "cinders_brushes.json reads");
    // our 12 grounds and the 17 swamp, water and lava grounds of the owner's library (O880, pair 103)
    size_t nature = 0;
    for (const auto &g : gt.grounds)
        for (const char *fam : {"cinders swamp ", "cinders water ", "cinders lava "})
            if (g.name.rfind(fam, 0) == 0) ++nature;
    // and the 6 grounds of the sky island kit (O885, pair 104) and the 4 of the crypt kit (O886, pair 105)
    size_t sky = 0, crypt = 0;
    for (const auto &g : gt.grounds) {
        if (g.name.rfind("cinders sky isle ", 0) == 0) ++sky;
        if (g.name.rfind("cinders crypt ", 0) == 0) ++crypt;
    }
    // and the 4 pack tile grounds (O910, pair 110)
    size_t pack = 0;
    for (const auto &g : gt.grounds)
        for (const char *n : {"cinders wildwood grass", "cinders trampled earth", "cinders deep moss", "cinders shadow slate"})
            if (g.name == n) ++pack;
    // and the 6 ruined heaven grounds (O857, pair 97) and the 9 heaven grounds of the library (O863, pair 98)
    size_t ruined = 0, heaven = 0;
    for (const auto &g : gt.grounds) {
        if (g.name.rfind("cinders ruined heaven ", 0) == 0) ++ruined;
        if (g.name.rfind("cinders heaven realm ", 0) == 0) ++heaven;
    }
    CHECK(gt.grounds.size() == 83 && nature == 17 && sky == 6 && crypt == 4 && pack == 4 && ruined == 6 && heaven == 9,
          "12 grounds, 17 library nature grounds, 6 sky kit, 4 crypt kit, 4 pack tile, 6 ruined heaven, 9 heaven, 9 abyss and astral heaven (O1121), 7 rot and blighted crypt (O1170) and 9 community grounds (O1357)");
    const int grass = gt.find("cinders thick lush grass"), loam = gt.find("cinders loam");
    CHECK(grass >= 0 && loam >= 0 && gt.grounds[size_t(grass)].zorder > gt.grounds[size_t(loam)].zorder,
          "grass draws over loam");
    CHECK(gt.grounds[size_t(grass)].slots[1] == 36301 && gt.grounds[size_t(grass)].slots[12] == 36311,
          "the slots of the lush grass set");
    CHECK(gt.ofId(36300) == grass && gt.ofId(1) == -1, "a ground by its id");
    // a 3 x 3 grass block in a 7 x 7 loam field
    std::vector<int> cells(49, loam);
    for (int y = 2; y <= 4; ++y)
        for (int x = 2; x <= 4; ++x) cells[size_t(y * 7 + x)] = grass;
    const T::Borderized b = T::borderize(gt, cells, 7, 7, 11);
    const auto &s = gt.grounds[size_t(grass)].slots;
    CHECK(b.ground[size_t(3 * 7 + 3)] == 36300 && b.borders[size_t(3 * 7 + 3)].empty(), "the grass keeps no border");
    CHECK(b.borders[size_t(1 * 7 + 3)] == std::vector<int>{s[3]}, "the loam north of the grass gets the s piece");
    CHECK(b.borders[size_t(1 * 7 + 1)] == std::vector<int>{s[8]}, "the loam north-west of it gets the cse corner");
    CHECK(b.borders[size_t(0)].empty() && b.borders[size_t(3 * 7 + 5)] == std::vector<int>{s[4]}, "far and west pieces");
    const T::Borderized b2 = T::borderize(gt, cells, 7, 7, 11);
    CHECK(b2.borders == b.borders && b2.ground == b.ground, "the same seed gives the same tiles");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("json and tile core: all checks passed\n");
    return 0;
}
