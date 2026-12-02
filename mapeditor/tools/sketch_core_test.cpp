// Test of the colour sketch core of the map editor (O837): cinderssketch.h, cut from
// mapeditor/patches/0043-colour-sketch-core.patch (with cindersjson.h and cinderstilecore.h of 0040).
// Run from the repository root: it reads mapeditor/data/1098/cinders/cinders_brushes.json, cinders_sketch.json and
// cinders_scenarios.json.

#include "cindersjson.h"
#include "cinderssketch.h"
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
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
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
namespace K = cinders_sketch;

int main()
{
    J::Value brushes, sketchJson, scen;
    std::string err;
    T::GroundTable gt;
    CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_brushes.json"), brushes, &err) && gt.fromBrushes(brushes),
          "the brushes load");
    CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_sketch.json"), sketchJson, &err), "the sketch table parses");
    CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_scenarios.json"), scen, &err), "the scenarios parse");

    K::Palette pal;
    std::vector<std::string> errors;
    CHECK(pal.fromJson(sketchJson, errors) && errors.empty() && pal.rules.size() == 9, "the committed sketch table is clean");
    CHECK(pal.bind(gt).empty(), "every brush of the sketch table is a ground of cinders_brushes.json");

    const uint32_t GRASS = 0xFF4f8a3a, SAND = 0xFFe6d394, ROAD = 0xFF9c8e74, ODD = 0xFFff00ff;
    const int grass = gt.find("cinders thick lush grass"), sand = gt.find("cinders fine sand"),
              road = gt.find("cinders flagstone floor");

    // ---- a 20 x 12 sketch: grass, a sand bay, a road across, a lone stray pixel, an unknown colour, a hole
    K::RgbGrid img(20, 12, GRASS);
    img.rect(12, 0, 20, 7, SAND);
    img.rect(0, 9, 20, 10, ROAD);
    img.set(4, 3, SAND);                 // a stray: smoothed into grass
    img.set(1, 1, 0xFF4c8c3e);           // near grass: within the tolerance
    img.rect(16, 10, 18, 12, ODD);       // no rule: counted, never guessed
    img.set(0, 0, 0x00000000);           // transparent: nothing
    K::Options o;
    const K::Plan p = K::plan(img, pal, o);
    auto at = [&](const K::Plan &pl, int x, int y) { return pl.ground[size_t(y * pl.w + x)]; };
    CHECK(p.error.empty() && p.w == 20 && p.h == 12, "one tile per pixel");
    CHECK(at(p, 2, 2) == grass && at(p, 14, 2) == sand && at(p, 5, 9) == road, "the colours become their grounds");
    CHECK(at(p, 1, 1) == grass, "a near colour within the tolerance");
    CHECK(at(p, 4, 3) == grass && p.smoothed == 1, "a lone stray tile is smoothed into its surroundings");
    CHECK(at(p, 16, 10) == -1 && p.unknown.size() == 1 && p.unknown.at(0xff00ff) == 4, "an unknown colour is counted");
    CHECK(at(p, 0, 0) == -1, "a transparent pixel lays nothing");
    K::Options o0 = o;
    o0.smooth = 0;
    CHECK(at(K::plan(img, pal, o0), 4, 3) == sand, "no smoothing keeps the stray");

    // ---- tiles with borders: the sand / grass edge gets the grass border (grass has the higher z order)
    const T::Borderized b = K::tiles(p, gt, 7);
    CHECK(b.ground[size_t(2 * 20 + 14)] == 36430 && b.ground[size_t(2 * 20 + 2)] == 36300, "the ground ids");
    const auto &edge = b.borders[size_t(2 * 20 + 12)];
    const int west = gt.grounds[size_t(grass)].slots[size_t(T::borderSlot("w"))];
    CHECK(!edge.empty() && edge.front() == west, "the sand tile beside grass gets the west grass piece");
    CHECK(b.borders[size_t(2 * 20 + 2)].empty(), "inner grass has no border");
    CHECK(K::tiles(p, gt, 7).ground == b.ground, "deterministic");

    // ---- blocks: 3 pixels a tile, the majority wins
    K::RgbGrid big(9, 3, GRASS);
    big.rect(3, 0, 6, 2, SAND); // 6 of the 9 pixels of tile 1 are sand
    big.rect(6, 0, 9, 1, ROAD); // 3 of 9 road, 6 grass
    K::Options o3 = o;
    o3.pixelsPerTile = 3;
    o3.smooth = 0;
    const K::Plan p3 = K::plan(big, pal, o3);
    CHECK(p3.w == 3 && p3.h == 1 && p3.ground[0] == grass && p3.ground[1] == sand && p3.ground[2] == grass,
          "a block takes the colour most of its pixels have");

    // ---- the scenario panel's colours as a palette
    K::Palette sp = K::Palette::fromScenarios(scen);
    CHECK(sp.rules.size() >= 5 && sp.bind(gt).empty(), "the scenario concepts with a ground brush, all bound");
    bool roadSeen = false;
    for (const auto &r : sp.rules)
        if (r.rgb == 0x9c8e74 && r.brush == "cinders flagstone floor") roadSeen = true;
    CHECK(roadSeen, "the road concept's colour is the flagstone floor");
    CHECK(at(K::plan(img, sp, o), 5, 9) == road, "a sketch read with the scenario colours");

    // ---- PPM
    K::RgbGrid ppm;
    CHECK(K::parsePpm("P3\n# a comment\n2 1 255\n79 138 58  230 211 148\n", ppm, &err) && ppm.w == 2 &&
              ppm.argb(0, 0) == GRASS && ppm.argb(1, 0) == SAND,
          "a P3 picture");
    std::string p6 = "P6 1 1 255\n";
    p6 += char(0x9c);
    p6 += char(0x8e);
    p6 += char(0x74);
    CHECK(K::parsePpm(p6, ppm, &err) && ppm.argb(0, 0) == ROAD, "a P6 picture");
    CHECK(!K::parsePpm("P6 2 2 255\nab", ppm, &err) && !K::parsePpm("P5 1 1 255\n0", ppm, &err) &&
              !K::parsePpm("P3 1 1 65535\n0 0 0", ppm, &err),
          "short data, another kind and a deep maxval are refused");

    // ---- refusals of a bad table
    J::Value bad;
    J::parse(R"({"schema": "x", "tolerance": 500, "colours": [{"colour": "red", "brush": "a"},
              {"colour": "#000000", "brush": ""}, {"colour": "#010101", "brush": "a"}, {"colour": "#010101", "brush": "b"}]})",
             bad);
    K::Palette pb;
    errors.clear();
    CHECK(!pb.fromJson(bad, errors) && errors.size() == 5, "five errors: " + std::to_string(errors.size()));
    CHECK(pb.bind(gt).size() == 2, "brushes not in the table are named");
    CHECK(!K::plan(K::RgbGrid(2, 2), pal, o3).error.empty(), "a picture smaller than a tile is refused");
    CHECK(std::string(K::menuLabel().pt) == "Mapa a partir de desenho de cores...", "pt-BR label");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("sketch core: all checks passed\n");
    return 0;
}
