// Test of "Generate here (Gerar aqui)" of the map editor: cindersgenhere.h (patch 0101, O861). The selection's box
// (one floor or not), the import offset from the planner's origin, the zone grades that fit, the three layouts in
// small and large boxes and the smallest box of each, the form's errors in English and pt-BR, the id from a name, the
// plan JSON (fixed bytes for one form), the planner's command line and the summary; phase 2 (O862, patch 0104): the
// rules of spawns, water, a plateau, buildings with floors above and a second floor, their plan parts, the floors
// emptied, generate_here.py and its command line, and the summary's words; phase 3 (O865, patch 0105): a plateau of
// height 1 or 2 in every layout, 1-3 lakes apart, a village of 2-4 houses in a hunt zone, the stairs of a second floor
// past them, their rules and words. With --write it writes mapeditor/tools/generate_here_vectors.json: the plans of a
// row of forms ("plans", O861), of the phase 2 options ("phase2") and of the phase 3 ones ("phase3"), which
// generate_here_test.py validates and compiles with the real area planner. Run from the repository root.

#include "cindersgenhere.h"

#include <cstdio>
#include <cstring>
#include <fstream>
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

namespace G = cinders_genhere;

static G::Box box(int x1, int y1, int w, int h, int z)
{
    G::Box b;
    b.any = true;
    b.x1 = x1;
    b.y1 = y1;
    b.x2 = x1 + w - 1;
    b.y2 = y1 + h - 1;
    b.z = z;
    return b;
}

struct Vector {
    const char *name;
    int biome, layout, w, h, z, lo, hi;
    long long seed;
};

static const Vector kVectors[] = {
    {"Loop cave 40", 0, G::Loop, 40, 40, 9, 30, 90, 861},
    {"Loop swamp 72x58", 1, G::Loop, 72, 58, 8, 50, 140, 24101},
    {"Chain forest 60x30", 3, G::Chain, 60, 30, 7, 80, 160, 7},
    {"Open lava 24", 6, G::Open, 24, 24, 10, 200, 320, 5},
    {"Open crypt 48x36", 9, G::Open, 48, 36, 9, 120, 200, 99},
    {"Loop vault 120x90", 12, G::Loop, 120, 90, 9, 400, 600, 1234},
    {"Chain ice 33", 4, G::Chain, 33, 33, 7, 10, 40, 3},
};

// phase 2 (O862): each option alone, then all of them at once
struct Vector2 {
    const char *name;
    int biome, layout, w, h, z, lo, hi;
    long long seed;
    bool spawns, water, plateau;
    int buildings, floorsAbove, floors;
};

static const Vector2 kPhase2[] = {
    {"Spawns cave 40", 0, G::Loop, 40, 40, 9, 30, 90, 862, true, false, false, 0, 0, 1},
    {"Lake forest 60x30", 3, G::Chain, 60, 30, 7, 80, 160, 7, false, true, false, 0, 0, 1},
    {"Plateau forest 44x40", 3, G::Open, 44, 40, 7, 60, 140, 11, false, false, true, 0, 0, 1},
    {"House camp forest 48x40", 3, G::Loop, 48, 40, 7, 40, 100, 21, false, false, false, 1, 1, 1},
    {"Two houses swamp 72x58", 1, G::Loop, 72, 58, 7, 50, 140, 24101, false, false, false, 2, 0, 1},
    {"Shop waste 72x58", 5, G::Open, 72, 58, 7, 100, 200, 31, false, false, false, 1, 2, 1},
    {"Deep cave 40", 0, G::Loop, 40, 40, 9, 30, 90, 41, false, false, false, 0, 0, 2},
    {"All of it forest 60x50", 3, G::Open, 60, 50, 7, 80, 180, 51, true, true, true, 1, 1, 2},
};

// phase 3 (O865): each option alone in each layout it changes, then all of them at once in the Loop
struct Vector3 {
    const char *name;
    int biome, layout, w, h, z, lo, hi;
    long long seed;
    bool plateau;
    int height;
    bool water;
    int lakes, village;
    bool spawns;
    int buildings, floors;
};

static const Vector3 kPhase3[] = {
    {"Plateau two loop forest 64", 3, G::Loop, 64, 64, 7, 60, 140, 865, true, 2, false, 1, 0, false, 0, 1},
    {"Plateau chain waste 70x64", 5, G::Chain, 70, 64, 7, 90, 190, 8651, true, 1, false, 1, 0, false, 0, 1},
    {"Plateau two open ice 56x52", 4, G::Open, 56, 52, 6, 20, 70, 8652, true, 2, false, 1, 0, false, 0, 1},
    {"Plateau two chain cave 84x80", 0, G::Chain, 84, 80, 10, 40, 110, 8653, true, 2, false, 1, 0, false, 0, 1},
    {"Three lakes loop swamp 60", 1, G::Loop, 60, 60, 7, 50, 130, 8654, false, 1, true, 3, 0, false, 0, 1},
    {"Two lakes open forest 50x40", 3, G::Open, 50, 40, 7, 30, 90, 8655, false, 1, true, 2, 0, false, 0, 1},
    {"Village loop forest 70", 3, G::Loop, 70, 70, 7, 15, 60, 8656, false, 1, false, 1, 4, false, 0, 1},
    {"Village chain marsh 64x56", 2, G::Chain, 64, 56, 7, 70, 150, 8657, false, 1, false, 1, 3, false, 0, 1},
    {"Village open crypt 56x46", 9, G::Open, 56, 46, 9, 100, 180, 8658, false, 1, false, 1, 2, false, 0, 1},
    {"Village plateau open waste 70x60", 5, G::Open, 70, 60, 7, 120, 220, 8659, true, 1, false, 1, 3, false, 0, 1},
    {"Everything loop forest 90x80", 3, G::Loop, 90, 80, 7, 80, 180, 8660, true, 2, true, 2, 3, true, 1, 2},
};

static G::Form form3(const Vector3 &v)
{
    G::Form f;
    f.biome = v.biome;
    f.layout = v.layout;
    f.levelLo = v.lo;
    f.levelHi = v.hi;
    f.seed = v.seed;
    f.name = v.name;
    f.plateau = v.plateau;
    f.plateauHeight = v.height;
    f.water = v.water;
    f.lakes = v.lakes;
    f.village = v.village;
    f.spawns = v.spawns;
    f.buildings = v.buildings;
    f.floors = v.floors;
    return f;
}

static G::Form form2(const Vector2 &v)
{
    G::Form f;
    f.biome = v.biome;
    f.layout = v.layout;
    f.levelLo = v.lo;
    f.levelHi = v.hi;
    f.seed = v.seed;
    f.name = v.name;
    f.spawns = v.spawns;
    f.water = v.water;
    f.plateau = v.plateau;
    f.buildings = v.buildings;
    f.floorsAbove = v.floorsAbove;
    f.floors = v.floors;
    return f;
}

static std::string indent(const std::string &plan)
{
    std::string out = "    ";
    for (size_t k = 0; k + 1 < plan.size(); ++k) {
        out += plan[k];
        if (plan[k] == '\n') out += "    ";
    }
    return out;
}

static bool has(const std::string &s, const std::string &part) { return s.find(part) != std::string::npos; }

int main(int argc, char **argv)
{
    // the box of a selection
    {
        bool same = false;
        G::Box b = G::boxOf({{100, 200, 7}, {130, 190, 7}, {110, 230, 7}}, &same);
        CHECK(b.any && same && b.x1 == 100 && b.x2 == 130 && b.y1 == 190 && b.y2 == 230 && b.z == 7, "bounding box");
        CHECK(b.width() == 31 && b.height() == 41, "box size");
        G::boxOf({{1, 1, 7}, {2, 2, 8}}, &same);
        CHECK(!same, "two floors");
        b = G::boxOf({}, &same);
        CHECK(!b.any && same, "no selection");
        const G::Offset off = G::offsetOf(box(32000, 31000, 40, 40, 7));
        CHECK(off.dx == 32000 - 14800 && off.dy == 31000 - 14800 && off.dz == 0, "offset from the origin");
        const G::Offset at = G::offsetOf(box(14800, 14800, 40, 40, 7));
        CHECK(at.dx == 0 && at.dy == 0, "a box at the origin imports in place");
    }

    // grades of the measured tables
    CHECK(G::sideIndex(23) == -1 && G::sideIndex(24) == 0 && G::sideIndex(25) == 0 && G::sideIndex(200) == 15, "side index");
    CHECK(G::gradeOf(G::Loop, 24, 24) == 0 && G::gradeOf(G::Loop, 200, 200) == 3, "loop: small to huge");
    CHECK(G::gradeOf(G::Loop, 201, 40) == -1 && G::gradeOf(G::Loop, 23, 40) == -1 && G::gradeOf(99, 40, 40) == -1, "out of range");
    CHECK(G::gradeOf(G::Chain, 60, 30) == 2 && G::gradeOf(G::Chain, 61, 31) == 2, "between sides: the side below");
    CHECK(G::gradeOf(G::Chain, 28, 24) == -1 && G::gradeOf(G::Chain, 24, 30) == 0, "a chain takes 30 rows at 24 wide");
    for (int layout = 0; layout < G::LayoutCount; ++layout)
        for (int r = 0; r < G::kSideCount; ++r)
            for (int c = 0; c < G::kSideCount; ++c) {
                const int g = G::gradeTable(layout)[r][c];
                CHECK(g >= -1 && g <= 3, "grade range");
                if (r > 0) CHECK(G::gradeTable(layout)[r - 1][c] <= g, "taller never smaller");
                if (c > 0) CHECK(G::gradeTable(layout)[r][c - 1] <= g, "wider never smaller");
            }

    // layouts
    {
        const G::Shape loop = G::shapeOf(G::Loop, 40, 40);
        CHECK(loop.zones.size() == 4 && loop.paths.size() == 4, "a loop: four zones, four paths");
        CHECK(loop.zones[0].id == "camp" && std::string(loop.zones[0].role) == "camp", "the camp first");
        CHECK(loop.zones[1].grade == 1, "40 a side: medium hunt zones (" + std::to_string(loop.zones[1].grade) + ")");
        CHECK(G::shapeOf(G::Loop, 120, 90).zones[1].grade == 3, "a big box: huge zones");
        CHECK(G::shapeOf(G::Loop, 24, 24).zones.size() == 4, "a loop fits the smallest box with small zones");
        CHECK(G::shapeOf(G::Chain, 24, 24).zones.empty(), "a chain does not fit 24");
        CHECK(G::minimumSide(G::Chain) == 30 && G::minimumSide(G::Loop) == 24 && G::minimumSide(G::Open) == 24,
              "smallest sides " + std::to_string(G::minimumSide(G::Chain)));
        const G::Shape open = G::shapeOf(G::Open, 48, 36);
        CHECK(open.zones.size() == 2 && open.paths.size() == 1 && open.zones[1].grade == 3, "open: one huge zone");
        CHECK(G::shapeOf(G::Chain, 60, 30).paths.back().width == 4, "a large chain: wide paths");
    }

    // errors
    {
        G::Form f;
        bool same = true;
        CHECK(G::errors(f, G::Box(), same).size() == 1, "no box: one error");
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), same).empty(), "a good form");
        const auto small = G::errors(f, box(0, 0, 23, 40, 7), same);
        CHECK(small.size() == 1 && small[0].en == "The box is 23 x 40: the planner needs 24 x 24 or more.", small.empty() ? "" : small[0].en);
        CHECK(G::errors(f, box(0, 0, 201, 40, 7), same).size() == 1, "too wide");
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), false).size() == 1, "two floors");
        f.layout = G::Chain;
        const auto chain = G::errors(f, box(0, 0, 28, 28, 7), same);
        CHECK(chain.size() == 1 && chain[0].pt == "Este formato não cabe na caixa: precisa de cerca de 30 x 30, ou escolha Aberto.",
              chain.empty() ? "" : chain[0].pt);
        f = G::Form();
        f.levelLo = 200;
        f.levelHi = 100;
        f.seed = 0;
        f.name = "ab";
        f.biome = 99;
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), same).size() == 4, "levels, seed, name, biome (the id from \"ab\" is generated_ab)");
    }

    // ids
    CHECK(G::idFromName("Ash Hollow") == "ash_hollow", G::idFromName("Ash Hollow"));
    CHECK(G::idFromName("  9 Lives!! of Ruin ") == "lives_of_ruin", G::idFromName("  9 Lives!! of Ruin "));
    CHECK(G::idFromName("Ão") == "generated_o" && G::idFromName("ab") == "generated_ab", G::idFromName("Ão"));
    CHECK(G::validId("generated_hunt") && !G::validId("Gen") && !G::validId("9abc"), "valid ids");

    // the plan
    {
        G::Form f;
        f.biome = 0;
        f.layout = G::Open;
        f.seed = 42;
        f.name = "Small \"Den\"";
        const std::string plan = G::planJson(f, box(32000, 31000, 24, 24, 9));
        const std::string want = "{\n"
                                 "  \"schema\": \"chaos-area-plan/1\",\n"
                                 "  \"id\": \"small_den\",\n"
                                 "  \"name\": \"Small \\\"Den\\\"\",\n"
                                 "  \"biome\": \"cave\",\n"
                                 "  \"size\": [24, 24],\n"
                                 "  \"floors\": 1,\n"
                                 "  \"level\": [50, 120],\n"
                                 "  \"seed\": 42,\n"
                                 "  \"origin\": {\"x\": 14800, \"y\": 14800, \"z\": 9},\n"
                                 "  \"zones\": [\n"
                                 "    {\"id\": \"camp\", \"floor\": 1, \"size\": \"small\", \"place\": \"west\", \"role\": \"camp\", \"pz\": true},\n"
                                 "    {\"id\": \"field\", \"floor\": 1, \"size\": \"small\", \"place\": \"east\"}\n"
                                 "  ],\n"
                                 "  \"paths\": [\n"
                                 "    {\"from\": \"camp\", \"to\": \"field\", \"width\": 3}\n"
                                 "  ],\n"
                                 "  \"entry\": {\"zone\": \"camp\"},\n"
                                 "  \"notes\": \"Made by the map editor's Generate here (O861): no spawns; add them with Spawn fill.\"\n"
                                 "}\n";
        CHECK(plan == want, plan);
        CHECK(G::planJson(f, box(32000, 31000, 24, 24, 9)) == plan, "the same bytes twice");
        const auto args = G::plannerArguments({"-3"}, "C:/w/area_planner.py", "p.json", "out");
        CHECK(args.size() == 9 && args[0] == "-3" && args[1] == "-I" && args[5] == "C:/w/area_planner.py" && args[6] == "compile"
                  && args[8] == "out",
              "the command line");
        CHECK(G::otbmFileName("small_den") == "small_den.otbm" && G::planFileName("x_y") == "x_y-plan.json", "file names");
        CHECK(G::summary(f, box(32000, 31000, 24, 24, 9), false)
                  == "Cave of 24 x 24 at 32000, 31000, 9, 2 zones, levels 50-120; imported with offset 17200, 16200.",
              G::summary(f, box(32000, 31000, 24, 24, 9), false));
        CHECK(G::summary(f, box(32000, 31000, 24, 24, 9), true)
                  == "Caverna de 24 x 24 em 32000, 31000, 9, 2 zonas, níveis 50-120; importado com deslocamento 17200, 16200.",
              G::summary(f, box(32000, 31000, 24, 24, 9), true));
        CHECK(std::string(G::menuLabel().pt) == "Gerar aqui" && G::biomes().size() == 14, "labels and biomes");
    }

    // phase 2 (O862): rules
    {
        bool same = true;
        G::Form f;
        f.water = true;
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), same).empty(), "a lake in a cave");
        f.biome = 9;  // crypt
        const auto wet = G::errors(f, box(0, 0, 40, 40, 7), same);
        CHECK(wet.size() == 1 && wet[0].en == "Water needs an open biome: a dungeon biome has no lakes.", wet.empty() ? "" : wet[0].en);
        CHECK(!G::openBiome("vault") && !G::openBiome("hall") && G::openBiome("lava") && G::openBiome("cave"), "open biomes");

        f = G::Form();
        f.plateau = true;
        // phase 3 (O865): a plateau in every layout; the Loop's box is 44 a side
        const auto plateau = G::errors(f, box(0, 0, 30, 30, 8), same);
        CHECK(plateau.size() == 2, "a plateau: the box and floor 8 (" + std::to_string(plateau.size()) + ")");
        CHECK(plateau.size() == 2 && plateau[0].pt == "Um planalto precisa de uma caixa de 44 x 44 ou mais neste formato (esta tem 30 x 30).",
              plateau.size() == 2 ? plateau[0].pt : "");
        f.layout = G::Open;
        CHECK(G::errors(f, box(0, 0, 39, 40, 7), same).size() == 1 && G::errors(f, box(0, 0, 39, 40, 7), same)[0].en
                  == "A plateau takes a box of 40 x 40 or more in this layout (this one is 39 x 40).",
              "the Open plateau keeps 40 a side");
        CHECK(G::errors(f, box(0, 0, 44, 40, 7), same).empty() && G::errors(f, box(0, 0, 44, 40, 9), same).empty(), "a plateau on 7 or 9");
        CHECK(G::errors(f, box(0, 0, 44, 40, 0), same).size() == 1, "no plateau on floor 0");

        f = G::Form();
        f.floorsAbove = 1;
        CHECK(G::errors(f, box(0, 0, 48, 40, 7), same).size() == 1, "floors above with no building");
        f.buildings = 1;
        CHECK(G::errors(f, box(0, 0, 48, 40, 7), same).empty(), "one house with a floor above");
        CHECK(G::errors(f, box(0, 0, 39, 40, 7), same).size() == 1, "a building takes 40 a side");
        CHECK(G::errors(f, box(0, 0, 48, 40, 8), same).size() == 1, "underground the floor above stays below the ground floor");
        f.buildings = 2;
        const auto two = G::errors(f, box(0, 0, 60, 50, 7), same);
        CHECK(two.size() == 1 && two[0].en == "Two buildings or a shop with two floors above take a box of 70 x 56 or more (this one is 60 x 50).",
              two.empty() ? "" : two[0].en);
        f.buildings = 1;
        f.floorsAbove = 2;
        CHECK(G::errors(f, box(0, 0, 60, 50, 7), same).size() == 1 && G::errors(f, box(0, 0, 72, 58, 7), same).empty(), "a shop takes 70 x 56");
        f.floorsAbove = 3;
        f.buildings = 3;
        CHECK(G::errors(f, box(0, 0, 72, 58, 7), same).size() >= 2, "at most 2 and 2");

        f = G::Form();
        f.floors = 2;
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), same).empty() && G::errors(f, box(0, 0, 40, 40, 15), same).size() == 1, "a floor below 15 is none");
        f.floors = 3;
        CHECK(G::errors(f, box(0, 0, 40, 40, 7), same).size() == 1, "floors 1 or 2");
    }

    // phase 2: the plan's parts
    {
        G::Form f;
        f.layout = G::Open;
        f.plateau = f.water = f.spawns = true;
        f.buildings = 1;
        f.floorsAbove = 1;
        f.floors = 2;
        const std::string plan = G::planJson(f, box(0, 0, 60, 50, 7));
        CHECK(has(plan, "\"floors\": 2,\n"), "two floors");
        CHECK(has(plan, "{\"id\": \"camp\", \"floor\": 1, \"size\": [14, 12], \"shape\": \"room\", \"place\": \"west\""), "the camp grows round a house");
        CHECK(has(plan, "{\"id\": \"field\", \"floor\": 1, \"size\": [36, 36], \"shape\": \"room\", \"ragged\": true, \"place\": \"east\"}"),
              "the plateau's field");
        CHECK(has(plan, "{\"id\": \"deep\", \"floor\": 2, \"size\": [36, 36], \"place\": \"east\", \"ragged\": true}"), "the floor below");
        CHECK(has(plan, "\"connections\": [{\"type\": \"stairs\", \"from\": \"field\", \"to\": \"deep\"}],"), "stairs down");
        CHECK(has(plan, "\"water\": {\"lakes\": [{\"zone\": \"field\", \"radius\": [2, 3]}]},"), "a lake");
        CHECK(has(plan, "\"plateaus\": {\"count\": 1, \"size\": [8, 10], \"height\": 1, \"ramps\": 1, \"zones\": [\"field\"]},"), "a plateau");
        CHECK(has(plan, "{\"id\": \"b1\", \"kind\": \"house\", \"zone\": \"camp\", \"floors_above\": 1, \"size\": [6, 6]}"), "a house");
        CHECK(has(plan, "spawns from the bounty pool"), "the note of the spawns");
        CHECK(!has(plan, "\"spawns\""), "the plan has no spawns: generate_here.py adds them");
        f = G::Form();
        f.buildings = 2;
        f.floorsAbove = 2;
        const std::string shops = G::planJson(f, box(0, 0, 72, 58, 7));
        CHECK(has(shops, "\"size\": [26, 13], \"shape\": \"room\"") && has(shops, "\"id\": \"b2\", \"kind\": \"shop\""), "two shops");
        const std::string lake = G::planJson([] { G::Form w; w.water = true; return w; }(), box(0, 0, 40, 40, 7));
        CHECK(has(lake, "\"zone\": \"hollow\"") && has(lake, "\"floors\": 1,"), "the lake in the last hunt zone");

        const std::vector<int> one = G::clearFloors(G::Form(), 7);
        G::Form deep;
        deep.floors = 2;
        const std::vector<int> two = G::clearFloors(deep, 9);
        CHECK(one.size() == 1 && one[0] == 7 && two.size() == 2 && two[1] == 10, "floors emptied before the import");
        CHECK(G::hereScript("C:/w/server/tools/world_gen.py") == "C:/w/server/tools/generate_here.py" && G::hereScript("x.py").empty(), "the script");
        const auto a = G::hereArguments({"-3"}, "g.py", "p.json", "out", true);
        CHECK(a.size() == 9 && a[5] == "g.py" && a[6] == "p.json" && a[8] == "--spawns", "generate_here.py's command line");
        CHECK(G::hereArguments({}, "g.py", "p.json", "out", false).size() == 7, "no --spawns");
        G::Form all;
        all.spawns = all.water = true;
        all.buildings = 2;
        all.floorsAbove = 1;
        all.floors = 2;
        CHECK(G::extrasText(all, false) == "With spawns of the pool, a lake, 2 houses with 1 floor above and a second floor below.",
              G::extrasText(all, false));
        CHECK(G::extrasText(all, true) == "Com monstros do pool, um lago, 2 casas com 1 andar acima e um segundo andar abaixo.", G::extrasText(all, true));
        CHECK(G::extrasText(G::Form(), false).empty(), "no words with no option");
        CHECK(has(G::summary(all, box(32000, 31000, 72, 58, 7), false), "; imported with offset 17200, 16200. With spawns"), "the summary's tail");
    }

    // phase 3 (O865): rules
    {
        bool same = true;
        G::Form f;
        f.plateau = true;
        f.plateauHeight = 2;
        CHECK(G::errors(f, box(0, 0, 60, 60, 7), same).empty(), "a plateau of height 2 in the Loop at 60");
        CHECK(G::errors(f, box(0, 0, 59, 60, 7), same).size() == 1, "the Loop takes 60 for height 2");
        for (int z : {0, 1, 8, 9})
            CHECK(G::errors(f, box(0, 0, 60, 60, z), same).size() == 1, "height 2 not on floor " + std::to_string(z));
        CHECK(G::errors(f, box(0, 0, 60, 60, 10), same).empty() && G::errors(f, box(0, 0, 60, 60, 2), same).empty(), "height 2 on 2 and 10");
        f.plateauHeight = 3;
        CHECK(G::errors(f, box(0, 0, 60, 60, 7), same).size() == 1, "height 1 or 2");
        f.plateauHeight = 1;
        f.layout = G::Chain;
        CHECK(G::errors(f, box(0, 0, 64, 64, 7), same).empty() && G::errors(f, box(0, 0, 63, 64, 7), same).size() == 1, "the Chain takes 64");
        f.plateauHeight = 2;
        CHECK(G::errors(f, box(0, 0, 80, 80, 7), same).empty() && G::errors(f, box(0, 0, 80, 79, 7), same).size() == 1, "the Chain takes 80 for 2");
        f.layout = G::Open;
        CHECK(G::errors(f, box(0, 0, 50, 50, 7), same).empty() && G::errors(f, box(0, 0, 49, 50, 7), same).size() == 1, "the Open takes 50 for 2");
        f.water = true;
        const auto crowd = G::errors(f, box(0, 0, 80, 80, 7), same);
        CHECK(crowd.size() == 1 && crowd[0].en == "A plateau of height 2 fills the Open field: no lakes, village or stairs down beside it (pick Loop or Chain).",
              crowd.empty() ? "" : crowd[0].en);
        f.water = false;
        f.floors = 2;
        CHECK(G::errors(f, box(0, 0, 80, 80, 7), same).size() == 1, "no stairs down beside an Open plateau of height 2");
        CHECK(G::plateauZone(G::Loop) == std::string("ridge") && G::plateauZone(G::Chain) == std::string("far")
                  && G::villageZone(G::Chain) == std::string("middle"),
              "the zones of the plateau and the village");

        f = G::Form();
        f.water = true;
        f.lakes = 4;
        CHECK(G::errors(f, box(0, 0, 60, 60, 7), same).size() == 1, "lakes 1-3");
        f.lakes = 3;
        CHECK(G::errors(f, box(0, 0, 30, 30, 7), same).empty(), "three lakes in three zones");
        f.layout = G::Open;
        const auto close = G::errors(f, box(0, 0, 24, 24, 7), same);
        CHECK(close.size() == 1 && close[0].en == "3 lakes share zone field of 7 x 7: it takes 16 x 16 to keep them apart (a bigger box or fewer lakes).",
              close.empty() ? "" : close[0].en);
        f.lakes = 2;
        CHECK(G::errors(f, box(0, 0, 30, 24, 7), same).size() == 1 && G::errors(f, box(0, 0, 33, 24, 7), same).empty(), "two lakes take 12 a side");

        f = G::Form();
        f.village = 1;
        CHECK(G::errors(f, box(0, 0, 70, 70, 7), same).size() == 1, "a village of 2-4");
        f.village = 4;
        CHECK(G::errors(f, box(0, 0, 64, 64, 7), same).empty() && G::errors(f, box(0, 0, 63, 64, 7), same).size() == 1, "the Loop's village takes 64");
        f.plateau = true;
        CHECK(G::errors(f, box(0, 0, 64, 64, 7), same).size() == 1 && G::errors(f, box(0, 0, 70, 70, 7), same).empty(), "a plateau and a village: 70");
        f.water = true;
        CHECK(G::errors(f, box(0, 0, 70, 70, 7), same).empty(), "lakes, plateau and village in the Loop");
        f.layout = G::Chain;
        const auto three = G::errors(f, box(0, 0, 120, 120, 7), same);
        CHECK(three.size() == 1 && three[0].pt == "Lagos, planalto e vila precisam de três zonas de caça: escolha Anel.", three.empty() ? "" : three[0].pt);
        f.water = false;
        const auto east = G::errors(f, box(0, 0, 64, 64, 7), same);
        CHECK(east.size() == 1 && east[0].en == "The plateau has no room east of the village: a wider box or a smaller village.", east.empty() ? "" : east[0].en);
        f = G::Form();
        f.layout = G::Open;
        f.village = 3;
        const auto side = G::errors(f, box(0, 0, 54, 46, 7), same);
        CHECK(side.size() == 1 && side[0].en == "The camp and a field with the village do not fit side by side: a wider box, fewer houses or fewer buildings in the camp.",
              side.empty() ? "" : side[0].en);
        CHECK(G::errors(f, box(0, 0, 55, 46, 7), same).empty(), "three houses take 7 + 36 + 12");
        f.buildings = 1;
        CHECK(G::errors(f, box(0, 0, 61, 46, 7), same).size() == 1 && G::errors(f, box(0, 0, 62, 46, 7), same).empty(), "a camp with a house takes 14");
        f.buildings = 0;
        f.water = true;
        CHECK(G::errors(f, box(0, 0, 60, 59, 7), same).size() == 1 && G::errors(f, box(0, 0, 60, 60, 7), same).empty(), "a crowded field takes 60");
    }

    // phase 3: the plan's parts
    {
        G::Form f;
        f.plateau = true;
        f.plateauHeight = 2;
        f.water = true;
        f.lakes = 2;
        f.village = 3;
        f.floors = 2;
        const std::string plan = G::planJson(f, box(0, 0, 90, 80, 7));
        CHECK(has(plan, "{\"id\": \"ridge\", \"floor\": 1, \"size\": [34, 34], \"shape\": \"room\", \"ragged\": true, \"place\": \"northeast\"}"),
              "the ridge grown for the plateau");
        CHECK(has(plan, "{\"id\": \"hollow\", \"floor\": 1, \"size\": [36, 16], \"shape\": \"room\", \"ragged\": true, \"place\": \"southwest\"}"),
              "the hollow grown for the village");
        CHECK(has(plan, "\"plateaus\": {\"count\": 1, \"size\": [17, 19], \"height\": 2, \"ramps\": 1, \"zones\": [\"ridge\"]},"), "height 2");
        CHECK(has(plan, "\"water\": {\"lakes\": [{\"zone\": \"heart\", \"radius\": [2, 3], \"place\": \"northeast\"}, {\"zone\": \"heart\", "
                        "\"radius\": [2, 3], \"place\": \"southwest\"}]},"),
              "two lakes in the zone without the plateau and the village, on two diagonals");
        CHECK(has(plan, "{\"id\": \"v3\", \"kind\": \"house\", \"zone\": \"hollow\", \"floors_above\": 0, \"size\": [6, 6]}"), "the village's houses");
        CHECK(has(plan, "\"connections\": [{\"type\": \"stairs\", \"from\": \"heart\", \"to\": \"deep\"}],")
                  && has(plan, "{\"id\": \"deep\", \"floor\": 2, \"size\": \"huge\", \"place\": \"southeast\", \"ragged\": true}"),
              "the stairs down past the plateau and the village");
        CHECK(has(plan, "(O861, O862, O865): no spawns"), "the phase 3 note");
        G::Form lakes;
        lakes.water = true;
        lakes.lakes = 3;
        const std::string ring = G::planJson(lakes, box(0, 0, 60, 60, 7));
        CHECK(has(ring, "[{\"zone\": \"hollow\", \"radius\": [2, 3], \"place\": \"northeast\"}, {\"zone\": \"heart\", \"radius\": [2, 3], \"place\": "
                        "\"northeast\"}, {\"zone\": \"ridge\", \"radius\": [2, 3], \"place\": \"northeast\"}]"),
              "three lakes, one a zone, the last zone first");
        lakes.lakes = 1;
        CHECK(has(G::planJson(lakes, box(0, 0, 60, 60, 7)), "\"water\": {\"lakes\": [{\"zone\": \"hollow\", \"radius\": [2, 3]}]},"), "one lake as phase 2");
        G::Form chain;
        chain.layout = G::Chain;
        chain.plateau = true;
        const std::string far = G::planJson(chain, box(0, 0, 70, 64, 7));
        CHECK(has(far, "{\"id\": \"far\", \"floor\": 1, \"size\": [19, 34], \"shape\": \"room\", \"ragged\": true, \"place\": \"east\", \"role\": \"treasure\"}"),
              "the Chain's far end grown for the plateau");
        G::Form open;
        open.layout = G::Open;
        open.plateau = true;
        open.village = 2;
        open.buildings = 1;
        const std::string field = G::planJson(open, box(0, 0, 70, 60, 7));
        CHECK(has(field, "{\"id\": \"field\", \"floor\": 1, \"size\": [39, 40], \"shape\": \"room\", \"ragged\": true, \"place\": \"east\"}"),
              "the crowded field leaves the grown camp its room");
        CHECK(has(field, "{\"id\": \"b1\", \"kind\": \"house\", \"zone\": \"camp\"") && has(field, "\"id\": \"v2\", \"kind\": \"house\", \"zone\": \"field\""),
              "the camp's house and the village's");
        G::Form words;
        words.water = true;
        words.lakes = 2;
        words.plateau = true;
        words.plateauHeight = 2;
        words.village = 4;
        CHECK(G::extrasText(words, false) == "With 2 lakes, a plateau of height 2 and a village of 4 houses.", G::extrasText(words, false));
        CHECK(G::extrasText(words, true) == "Com 2 lagos, um planalto de altura 2 e uma vila de 4 casas.", G::extrasText(words, true));
        CHECK(!G::phase3(G::Form()) && G::phase3(words), "phase 3");
        // phase 2 forms keep their bytes: the Open plateau, one lake
        G::Form old;
        old.layout = G::Open;
        old.plateau = old.water = true;
        CHECK(has(G::planJson(old, box(0, 0, 60, 50, 7)), "\"size\": [36, 36], \"shape\": \"room\", \"ragged\": true"), "the phase 2 field");
    }

    // the vectors: every one is a good form
    std::string json = "{\n  \"note\": \"plans and grade tables of mapeditor/tools/genhere_core_test.cpp (--write); generate_here_test.py validates, lays out and compiles them\",\n";
    json += "  \"sides\": [";
    for (int i = 0; i < G::kSideCount; ++i) json += (i ? ", " : "") + std::to_string(G::kSides[i]);
    json += "],\n  \"tables\": {\n";
    const char *names[] = {"loop", "chain", "open"};
    for (int layout = 0; layout < G::LayoutCount; ++layout) {
        json += std::string("    \"") + names[layout] + "\": [\n";
        for (int r = 0; r < G::kSideCount; ++r) {
            json += "      [";
            for (int c = 0; c < G::kSideCount; ++c) json += (c ? ", " : "") + std::to_string(G::gradeTable(layout)[r][c]);
            json += r + 1 < G::kSideCount ? "],\n" : "]\n";
        }
        json += layout + 1 < G::LayoutCount ? "    ],\n" : "    ]\n";
    }
    json += "  },\n  \"plans\": [\n";
    const size_t n = sizeof(kVectors) / sizeof(kVectors[0]);
    for (size_t i = 0; i < n; ++i) {
        const Vector &v = kVectors[i];
        G::Form f;
        f.biome = v.biome;
        f.layout = v.layout;
        f.levelLo = v.lo;
        f.levelHi = v.hi;
        f.seed = v.seed;
        f.name = v.name;
        const G::Box b = box(20000, 20000, v.w, v.h, v.z);
        CHECK(G::errors(f, b, true).empty(), std::string("vector ") + v.name);
        std::string plan = G::planJson(f, b);
        // indent the plan by four spaces
        std::string indented = "    ";
        for (size_t k = 0; k + 1 < plan.size(); ++k) {
            indented += plan[k];
            if (plan[k] == '\n') indented += "    ";
        }
        json += indented + (i + 1 < n ? ",\n" : "\n");
    }
    json += "  ],\n  \"phase2\": [\n";
    const size_t n2 = sizeof(kPhase2) / sizeof(kPhase2[0]);
    for (size_t i = 0; i < n2; ++i) {
        const Vector2 &v = kPhase2[i];
        const G::Form f = form2(v);
        const G::Box b = box(20000, 20000, v.w, v.h, v.z);
        const auto errs = G::errors(f, b, true);
        CHECK(errs.empty(), std::string("phase 2 vector ") + v.name + (errs.empty() ? "" : ": " + errs[0].en));
        // the vector carries the options the tool reads from the editor: spawns is a command line flag
        std::string plan = G::planJson(f, b);
        plan.insert(plan.size() - 3, std::string(",\n  \"x_spawns\": ") + (v.spawns ? "true" : "false"));
        json += indent(plan) + (i + 1 < n2 ? ",\n" : "\n");
    }
    json += "  ],\n  \"phase3\": [\n";
    const size_t n3 = sizeof(kPhase3) / sizeof(kPhase3[0]);
    for (size_t i = 0; i < n3; ++i) {
        const Vector3 &v = kPhase3[i];
        const G::Form f = form3(v);
        const G::Box b = box(20000, 20000, v.w, v.h, v.z);
        const auto errs = G::errors(f, b, true);
        CHECK(errs.empty(), std::string("phase 3 vector ") + v.name + (errs.empty() ? "" : ": " + errs[0].en));
        std::string plan = G::planJson(f, b);
        plan.insert(plan.size() - 3, std::string(",\n  \"x_spawns\": ") + (v.spawns ? "true" : "false"));
        json += indent(plan) + (i + 1 < n3 ? ",\n" : "\n");
    }
    json += "  ]\n}\n";
    const char *path = "mapeditor/tools/generate_here_vectors.json";
    if (argc > 1 && std::strcmp(argv[1], "--write") == 0) {
        std::ofstream out(path, std::ios::binary);
        out << json;
        std::printf("wrote %s\n", path);
    } else {
        std::ifstream in(path, std::ios::binary);
        const std::string have((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
        CHECK(have == json, std::string(path) + " is stale: run with --write");
    }

    if (fails) {
        std::printf("genhere core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("genhere core: all checks passed\n");
    return 0;
}
