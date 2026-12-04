// Test of the hunt zone core of the map editor: cindershuntzone.h (with cindersjson.h and cinderstilecore.h of patch
// 0040). Synthetic zones: tiles of boxes and a polygon, overlaps, monster and walkable counts, the JSON round trip,
// faulty zones and files named.

#include "cindershuntzone.h"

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

namespace Z = cinders_huntzone;

static std::vector<Z::Zone> zones()
{
    Z::Zone den;
    den.name = "Wolf Den";
    den.floors = {7, 8};
    den.boxes = {{100, 100, 109, 109, Z::ANY_FLOOR}, {110, 100, 114, 104, 8}};
    den.levelMin = 80;
    den.levelMax = 140;
    den.theme = "forest";
    Z::Zone pit;
    pit.name = "Ember Pit";
    pit.floors = {7};
    pit.polygon = {{105, 105}, {125, 105}, {125, 115}, {105, 115}}; // a 20 x 10 rectangle as a polygon
    pit.levelMin = 300;
    pit.levelMax = 420;
    pit.theme = "volcano";
    Z::Zone tri;
    tri.name = "Ash Wedge";
    tri.floors = {6};
    tri.polygon = {{200, 200}, {210, 200}, {200, 210}}; // a right triangle
    tri.levelMin = 500;
    tri.levelMax = 600;
    tri.theme = "desert";
    return {den, pit, tri};
}

static std::vector<Z::Creature> creatures()
{
    return {{"Ash Wolf", 101, 101, 7}, {"Ash Wolf", 105, 103, 7}, {"Ash Wolf", 112, 102, 8}, {"Ash Wolf", 112, 102, 7},
            {"Cinder Imp", 106, 106, 7}, {"Cinder Imp", 120, 110, 7}, {"Ghoul", 300, 300, 7}};
}

// every tile walkable except the column x = 103
static bool walkable(int x, int, int) { return x != 103; }

int main()
{
    const std::vector<Z::Zone> zs = zones();
    // 1. tiles
    const auto den = Z::tiles(zs[0]);
    CHECK(den.size() == 100 * 2 + 25, "den tiles " + std::to_string(den.size()));
    CHECK(den.front().z == 7 && den.front().x == 100 && den.front().y == 100 && den.back().z == 8, "ordered by floor");
    const auto pit = Z::tiles(zs[1]);
    CHECK(pit.size() == 200, "pit polygon 20 x 10, got " + std::to_string(pit.size()));
    const auto tri = Z::tiles(zs[2]);
    CHECK(tri.size() == 45, "triangle 45 tiles (centres under the diagonal), got " + std::to_string(tri.size()));
    CHECK(Z::contains(zs[2], 200, 200, 6) && !Z::contains(zs[2], 209, 209, 6) && !Z::contains(zs[2], 200, 200, 7), "contains");

    // 2. overlaps: den and pit share 105..109 x 105..109 on floor 7
    const auto ov = Z::overlaps(zs);
    CHECK(ov.size() == 1 && ov[0].a == 0 && ov[0].b == 1 && ov[0].shared == 25, "one overlap of 25");
    CHECK(ov[0].first.x == 105 && ov[0].first.y == 105 && ov[0].first.z == 7, "first shared tile");
    CHECK(Z::overlapText(zs, ov[0], false) == "Wolf Den and Ember Pit share 25 tile(s), the first at 105,105,7",
          Z::overlapText(zs, ov[0], false));
    CHECK(Z::overlapText(zs, ov[0], true).find("dividem 25 tile(s)") != std::string::npos, "pt overlap");
    std::vector<Z::Zone> apart = zs;
    apart[1].floors = {6};
    CHECK(Z::overlaps(apart).empty(), "another floor: no overlap");

    // 3. counts
    const Z::Counts c = Z::count(zs[0], creatures(), walkable);
    CHECK(c.monsters.size() == 2 && c.monsters.at("Ash Wolf") == 3 && c.monsters.at("Cinder Imp") == 1, "den monsters (the wolf on floor 7 east of the den is out)");
    CHECK(c.walkable == 225 - 20, "den walkable " + std::to_string(c.walkable));
    CHECK(c.density == 2.0, "density 4 / 205 -> 2.0, got " + std::to_string(c.density));
    const Z::Counts cp = Z::count(zs[1], creatures(), nullptr);
    CHECK(cp.monsters.at("Cinder Imp") == 2 && cp.walkable == 200 && cp.density == 1.0, "pit counts");

    // 4. export and round trip
    const Z::ExportResult ex = Z::exportZones(zs, creatures(), walkable);
    CHECK(ex.skipped.empty(), "nothing skipped");
    const cinders_json::Value *list = ex.json.get("zones");
    CHECK(list && list->size() == 3, "three zones written");
    const cinders_json::Value &d = list->arr[0];
    CHECK(d.stringOr("name", "") == "Wolf Den" && d.get("boxes")->size() == 3, "den boxes: 2 floors + 1");
    CHECK(cinders_json::dump(d.get("boxes")->arr[0]) == "[100, 100, 109, 109, 7]", cinders_json::dump(d.get("boxes")->arr[0]));
    CHECK(cinders_json::dump(*d.get("level")) == "[80, 140]", "level");
    CHECK(d.intOr("walkable", 0) == 205 && d.numberOr("density", 0) == 2.0, "walkable and density in the file");
    CHECK(d.get("monsters")->intOr("Ash Wolf", 0) == 3, "monsters in the file");
    const cinders_json::Value &p = list->arr[1];
    CHECK(p.get("boxes")->size() == 1 && cinders_json::dump(p.get("boxes")->arr[0]) == "[105, 105, 124, 114, 7]",
          "pit polygon written as one box: " + cinders_json::dump(*p.get("boxes")));
    CHECK(p.intOr("polygonBoxes", 0) == 1, "polygonBoxes");
    CHECK(list->arr[2].get("boxes")->size() == 9, "triangle: one box per row");

    const Z::ImportResult im = Z::importZones(ex.text);
    CHECK(im.errors.empty() && im.zones.size() == 3, "imported three");
    bool sameTiles = true;
    for (size_t i = 0; i < 3 && i < im.zones.size(); ++i)
        if (Z::tiles(im.zones[i]) != Z::tiles(zs[i])) sameTiles = false;
    CHECK(sameTiles, "same tiles after the round trip");
    CHECK(im.zones.size() == 3 && im.zones[1].polygon.size() == 4 && im.zones[1].boxes.empty(), "polygon back, its boxes dropped");
    CHECK(im.zones.size() == 3 && im.zones[0].levelMin == 80 && im.zones[0].theme == "forest", "level and theme back");
    CHECK(im.counts.size() == 3 && im.counts[0].walkable == 205 && im.counts[0].monsters.at("Ash Wolf") == 3, "counts read");
    const Z::ExportResult ex2 = Z::exportZones(im.zones, creatures(), walkable);
    CHECK(ex2.text == ex.text, "second export is the same text");

    // a reader that knows only boxes: the boxes of the file hold the same tiles
    {
        cinders_json::Value root;
        cinders_json::parse(ex.text, root);
        long boxTiles = 0;
        for (const auto &b : root.get("zones")->arr[2].get("boxes")->arr)
            boxTiles += (b.arr[2].asInt() - b.arr[0].asInt() + 1) * (b.arr[3].asInt() - b.arr[1].asInt() + 1);
        CHECK(boxTiles == 45, "triangle boxes hold 45 tiles");
    }

    // 5. faults named
    {
        std::vector<Z::Zone> bad = zs;
        Z::Zone noName;
        noName.floors = {7};
        noName.boxes = {{0, 0, 1, 1, Z::ANY_FLOOR}};
        Z::Zone back;
        back.name = "Back";
        back.floors = {7, 7, 20};
        back.boxes = {{5, 5, 1, 1, 9}};
        back.polygon = {{0, 0}, {1, 1}};
        back.levelMin = 50;
        back.levelMax = 10;
        bad.push_back(noName);
        bad.push_back(back);
        bad.push_back(zs[0]); // name twice
        const auto e = Z::validateAll(bad);
        CHECK(e.size() == 1 + 6 + 1, "faults " + std::to_string(e.size()));
        const Z::ExportResult be = Z::exportZones(bad, creatures(), walkable);
        CHECK(be.json.get("zones")->size() == 3 && be.skipped.size() == 8, "faulty zones left out and named");
        CHECK(Z::tiles(back).empty(), "no tiles for a faulty zone");

        const Z::ImportResult j1 = Z::importZones("{zones");
        CHECK(j1.zones.empty() && j1.errors.size() == 1 && j1.errors[0].find("not JSON") == 0, "not JSON");
        CHECK(Z::importZones("{\"a\": 1}").errors[0] == "no \"zones\" list", "no list");
        const Z::ImportResult j3 = Z::importZones(
            "{\"zones\": [3, {\"name\": \"Odd\", \"floors\": [7], \"boxes\": [[1, 2, 3]], \"level\": [1, 2]},"
            " {\"name\": \"Fine\", \"floors\": [7], \"boxes\": [[1, 1, 4, 4, 7]], \"level\": [10, 20], \"theme\": \"ice\"},"
            " {\"name\": \"Flipped\", \"floors\": [7], \"boxes\": [[1, 1, 4, 4, 7]], \"level\": [30, 20]}]}");
        CHECK(j3.zones.size() == 1 && j3.zones[0].name == "Fine" && Z::tiles(j3.zones[0]).size() == 16, "good zone kept");
        CHECK(j3.errors.size() == 3, "three errors, got " + std::to_string(j3.errors.size()));
        CHECK(j3.errors.size() == 3 && j3.errors[0] == "zone 1: not an object" &&
                  j3.errors[1] == "zone Odd: a box is not [x1, y1, x2, y2, z]" &&
                  j3.errors[2] == "zone Flipped: level band 30-20",
              "error texts");
    }
    CHECK(std::string(Z::panelTitle().pt) == "Zonas de caça", "pt title");

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("huntzone core: all checks passed\n");
    return 0;
}
