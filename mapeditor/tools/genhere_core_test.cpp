// Test of "Generate here (Gerar aqui)" of the map editor: cindersgenhere.h (patch 0101, O861). The selection's box
// (one floor or not), the import offset from the planner's origin, the zone grades that fit, the three layouts in
// small and large boxes and the smallest box of each, the form's errors in English and pt-BR, the id from a name, the
// plan JSON (fixed bytes for one form), the planner's command line and the summary. With --write it writes
// mapeditor/tools/generate_here_vectors.json: the plans of a row of forms, which generate_here_test.py validates and
// compiles with the real area planner. Run from the repository root.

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
