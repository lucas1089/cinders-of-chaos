// Test of the road brush and plan export core of the map editor (O837): cinderspath.h, cut from
// mapeditor/patches/0046-path-brush-plan-export-core.patch (with cindersjson.h and cinderstilecore.h of 0040).
// Run from the repository root. It reads mapeditor/data/1098/cinders/cinders_brushes.json and compares the plans it
// exports with mapeditor/tools/plan_export_vectors.json; with --write it writes that file instead.
// mapeditor/tools/plan_export_test.py runs the area planner's validator on the same file.

#include "cindersjson.h"
#include "cinderspath.h"
#include "cinderstilecore.h"

#include <cstdio>
#include <cstring>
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
namespace P = cinders_path;

static bool connected4(const std::vector<P::Pt> &w)
{
    for (size_t i = 1; i < w.size(); ++i)
        if (std::abs(w[i].x - w[i - 1].x) + std::abs(w[i].y - w[i - 1].y) != 1) return false;
    return true;
}

static int turns(const std::vector<P::Pt> &w)
{
    int n = 0;
    for (size_t i = 2; i < w.size(); ++i)
        if ((w[i].x - w[i - 1].x) != (w[i - 1].x - w[i - 2].x) || (w[i].y - w[i - 1].y) != (w[i - 1].y - w[i - 2].y)) ++n;
    return n;
}

static P::ZoneMark zone(const char *id, int x, int y, int w, int h, const char *role = "hunt", bool pz = false)
{
    P::ZoneMark z;
    z.id = id;
    z.x = x;
    z.y = y;
    z.w = w;
    z.h = h;
    z.role = role;
    z.pz = pz;
    return z;
}

static P::Stroke stroke(std::vector<P::Pt> pts, int width)
{
    P::Stroke s;
    s.points = pts;
    s.width = width;
    return s;
}

int main(int argc, char **argv)
{
    const bool write = argc > 1 && std::strcmp(argv[1], "--write") == 0;

    // ---- a field with a wall across and one gap
    P::CostGrid g(30, 20);
    for (int y = 0; y < 20; ++y)
        if (y != 15) g.set(14, y, 0);
    const P::Route r = P::route(g, {{2, 3}, {27, 4}});
    CHECK(r.ok && r.tiles.front() == (P::Pt{2, 3}) && r.tiles.back() == (P::Pt{27, 4}) && connected4(r.tiles),
          "a walk round the wall, 4-connected, from the first point to the last");
    bool gap = false, wall = false;
    for (const P::Pt &p : r.tiles) {
        if (p == (P::Pt{14, 15})) gap = true;
        if (!g.at(p.x, p.y)) wall = true;
    }
    CHECK(gap && !wall, "through the gap, never on the wall");
    CHECK(P::route(g, {{2, 3}, {27, 4}}).tiles == r.tiles, "the same points give the same walk");
    P::RouteOptions flat;
    flat.turnPenalty = 0;
    const P::Route rf = P::route(g, {{2, 3}, {27, 4}}, flat);
    CHECK(rf.ok && rf.tiles.size() == r.tiles.size() && turns(r.tiles) <= turns(rf.tiles) && turns(r.tiles) <= 4,
          "the turn penalty keeps the length and bends less: " + std::to_string(turns(r.tiles)) + " / " + std::to_string(turns(rf.tiles)));
    // a costly marsh in the way: the walk goes round it when that is cheaper
    {
        P::CostGrid m(20, 9);
        for (int y = 0; y < 8; ++y)
            for (int x = 6; x < 14; ++x) m.set(x, y, 20);
        const P::Route rm = P::route(m, {{1, 3}, {18, 3}});
        bool marsh = false;
        for (const P::Pt &p : rm.tiles) marsh = marsh || m.at(p.x, p.y) > 1;
        CHECK(rm.ok && !marsh, "round a costly marsh along its free row");
    }
    // through several points, and a leg no walk joins
    const P::Route rv = P::route(g, {{2, 3}, {2, 18}, {27, 18}});
    CHECK(rv.ok && rv.tiles[15] == (P::Pt{2, 18}) && connected4(rv.tiles), "through every clicked point");
    P::CostGrid shut = g;
    shut.set(14, 15, 0);
    const P::Route rs = P::route(shut, {{2, 3}, {5, 3}, {27, 4}});
    CHECK(!rs.ok && rs.legFailed == 1 && rs.tiles.empty(), "the leg no walk joins is named");
    CHECK(!P::route(g, {{14, 2}, {3, 3}}).ok, "a point on the wall is refused");

    // ---- smoothing: never longer, still 4-connected and walkable, a diagonal stairs instead of an L
    {
        P::CostGrid open(20, 20);
        std::vector<P::Pt> l;
        for (int x = 0; x <= 10; ++x) l.push_back({x, 0});
        for (int y = 1; y <= 10; ++y) l.push_back({10, y});
        const std::vector<P::Pt> s = P::smooth(open, l);
        CHECK(s.size() <= l.size() && connected4(s) && s.front() == l.front() && s.back() == l.back(), "a smoothed L");
        CHECK(turns(s) > 10, "the L becomes a diagonal stairs: " + std::to_string(turns(s)) + " turns");
        const std::vector<P::Pt> sw = P::smooth(g, r.tiles);
        bool ok = connected4(sw) && sw.size() <= r.tiles.size();
        for (const P::Pt &p : sw) ok = ok && g.at(p.x, p.y) > 0;
        CHECK(ok, "a smoothed walk stays on walkable tiles");
    }

    // ---- width 1-3, the road ground and its borders
    {
        P::CostGrid open(12, 9);
        std::vector<P::Pt> line;
        for (int x = 2; x <= 9; ++x) line.push_back({x, 4});
        CHECK(P::widen(open, line, 1).size() == 8 && P::widen(open, line, 2).size() == 18 && P::widen(open, line, 3).size() == 30 &&
                  P::widen(open, line, 7).size() == 30,
              "width 1, 2 and 3 (and no more)");
        J::Value brushes;
        T::GroundTable gt;
        CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_brushes.json"), brushes) && gt.fromBrushes(brushes), "brushes");
        const int grass = gt.find("cinders thick lush grass"), road = gt.find("cinders flagstone floor");
        std::vector<int> plan(size_t(12 * 9), grass);
        P::paintRoad(plan, 12, 9, P::widen(open, line, 2), road);
        const T::Borderized b = T::borderize(gt, plan, 12, 9, 3);
        CHECK(b.ground[size_t(4 * 12 + 5)] == 36378 && b.ground[size_t(0)] == 36300, "the road ground is laid");
        const int north = gt.grounds[size_t(grass)].slots[size_t(T::borderSlot("n"))];
        CHECK(!b.borders[size_t(5 * 12 + 5)].empty() && b.borders[size_t(5 * 12 + 5)].front() != north &&
                  !b.borders[size_t(4 * 12 + 5)].empty(),
              "the road gets the grass border pieces (grass lies over the flagstone)");
    }

    // ---- plan export
    std::vector<std::pair<std::string, P::Export>> cases;
    {
        P::ExportInput in;
        in.id = "editor_crossing";
        in.name = "Editor Crossing";
        in.biome = "forest";
        in.levelLo = 50;
        in.levelHi = 140;
        in.seed = 4242;
        in.region = {14800, 14800, 7, 84, 60};
        in.zones = {zone("camp", 5, 5, 9, 9, "camp", true), zone("glade", 24, 6, 16, 14), zone("mere", 60, 36, 16, 14, "treasure"),
                    zone("hollow", 8, 40, 12, 10)};
        in.roads = {stroke({{10, 10}, {32, 12}, {66, 42}}, 3)};
        in.rivers = {stroke({{50, 0}, {52, 30}, {50, 59}}, 4)};
        cases.emplace_back("crossing", P::exportPlan(in));
    }
    {
        P::ExportInput in;
        in.id = "editor_highland";
        in.name = "Editor Highland";
        in.biome = "waste";
        in.levelLo = 50;
        in.levelHi = 140;
        in.seed = 9;
        in.region = {1000, 1000, 7, 64, 48};
        in.zones = {zone("camp", 50, 6, 9, 9, "camp", true), zone("ridge", 6, 6, 30, 30), zone("bad id", 1, 1, 5, 5),
                    zone("wide", 0, 40, 50, 10, "lair")};
        in.roads = {stroke({{54, 10}, {20, 20}}, 9)};
        in.raised = {zone("r1", 10, 10, 14, 14), zone("r2", 22, 22, 10, 9)};
        cases.emplace_back("highland", P::exportPlan(in));
    }
    {
        P::ExportInput in;
        in.id = "editor_road";
        in.name = "Editor Road";
        in.biome = "cave";
        in.levelLo = 50;
        in.levelHi = 140;
        in.region = {15700, 15500, 8, 60, 40};
        in.roads = {stroke({{3, 20}, {56, 18}}, 2)};
        in.rivers = {stroke({{0, 2}, {59, 3}}, 12)};
        cases.emplace_back("auto_zones", P::exportPlan(in));
    }
    for (const auto &c : cases) CHECK(c.second.error.empty(), c.first + ": " + c.second.error);

    const J::Value &crossing = *cases[0].second.doc.get("plan");
    CHECK(crossing.get("origin") && crossing.get("origin")->intOr("x", 0) == 14800, "the region's corner is the origin");
    const J::Value *paths = crossing.get("paths");
    CHECK(paths && paths->size() == 3, "camp-glade, glade-mere by the road and hollow joined: " + std::to_string(paths ? paths->size() : 0));
    const J::Value *river = crossing.get("water")->get("rivers");
    CHECK(river->arr[0].stringOr("course", "") == "north-south" && river->arr[0].intOr("at", 0) == 60, "the river runs north-south at 60%");
    CHECK(crossing.get("entry")->stringOr("zone", "") == "camp", "the camp is the entry");
    const P::Export &hi = cases[1].second;
    CHECK(!hi.doc.get("plan")->get("origin") && hi.notes.size() >= 4, "no origin outside the content blocks, notes on the fixes");
    CHECK(hi.doc.get("plan")->get("plateaus")->get("zones")->arr[0].str == "ridge", "the plateaus in the ridge");
    const J::Value &au = *cases[2].second.doc.get("plan");
    CHECK(au.get("zones")->arr[0].stringOr("id", "") == "west" && au.get("water")->get("rivers")->arr[0].stringOr("course", "") == "west-east",
          "two zones by the road's direction; a west-east river");

    P::ExportInput badIn;
    badIn.id = "X";
    CHECK(!P::exportPlan(badIn).error.empty(), "a bad id is refused");
    badIn.id = "small_one";
    badIn.name = "Small";
    badIn.region = {0, 0, 7, 10, 10};
    CHECK(!P::exportPlan(badIn).error.empty(), "a region under 24 tiles is refused");
    CHECK(std::string(P::exportLabel().pt) == "Exportar plano de área..." && std::string(P::roadLabel().pt) == "Pincel de estrada",
          "pt-BR words");

    // ---- the committed vectors
    J::Value all = J::Value::object();
    all.set("note", J::Value::string("written by path_core_test.cpp --write (O837); plan_export_test.py validates each plan"));
    J::Value arr = J::Value::array();
    for (const auto &c : cases) {
        J::Value o = J::Value::object();
        o.set("name", J::Value::string(c.first));
        o.set("export", c.second.doc);
        J::Value notes = J::Value::array();
        for (const std::string &n : c.second.notes) notes.push(J::Value::string(n));
        o.set("notes", notes);
        arr.push(o);
    }
    all.set("cases", arr);
    const std::string text = J::dump(all, 2) + "\n";
    const char *path = "mapeditor/tools/plan_export_vectors.json";
    if (write) {
        std::ofstream(path, std::ios::binary) << text;
        std::printf("wrote %s\n", path);
    } else
        CHECK(readFile(path) == text, std::string(path) + " is current (path_core_test --write)");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("path core: all checks passed (%zu tiles, %d turns on the walk round the wall)\n", r.tiles.size(), turns(r.tiles));
    return 0;
}
