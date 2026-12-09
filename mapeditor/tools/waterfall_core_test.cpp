// Test of the Waterfall tool core of the map editor (O943, patch 0270): editor/core/cinderswaterfall.h.
// Build: cut cindersjson.h (patch 0040) and cinderswaterfall.h (patch 0270) out of mapeditor/patches into a folder D (the
// awk line of ci.yml), then g++ -std=c++17 -Wall -Wextra -Werror -I D mapeditor/tools/waterfall_core_test.cpp. Run from
// the repository root: it reads mapeditor/data/1098/cinders/cinders_waterfalls.json (server/tools/gen_editor_brushes.py).
#include "cinderswaterfall.h"

#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <tuple>

namespace W = cinders_waterfall;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

using Key = std::tuple<int, int, int>;

static std::string text(const W::Piece &p)
{
    const char *n = p.part == W::Part::Fall ? "fall" : p.part == W::Part::Lip ? "lip" : "foam";
    return std::string(n) + " " + std::to_string(p.x) + "," + std::to_string(p.y) + "," + std::to_string(p.z) + " " +
           std::to_string(p.id);
}

static std::string joined(const std::vector<W::Piece> &v)
{
    std::string out;
    for (const W::Piece &p : v) out += (out.empty() ? "" : "; ") + text(p);
    return out;
}

int main()
{
    std::ifstream f("mapeditor/data/1098/cinders/cinders_waterfalls.json");
    CHECK(f.good(), "run from the repository root: cinders_waterfalls.json");
    std::stringstream ss;
    ss << f.rdbuf();
    W::Sets sets;
    std::string err;
    CHECK(W::fromJson(ss.str(), sets, &err), "the committed sets read: " + err);
    CHECK(sets.pair == 116, "the sets ride with pair 116");
    CHECK(sets.hmin == 1 && sets.hmax == 4, "heights 1-4");
    CHECK(sets.def == "classic", "the default set");
    CHECK(sets.list.size() == 7, "seven sets");
    const char *keys[] = {"classic", "curtain", "glacial", "jade", "night", "nightglow", "swamp"};
    for (const char *k : keys) CHECK(sets.find(k) >= 0, std::string("set ") + k);
    const W::Set &classic = sets.list[static_cast<size_t>(sets.find("classic"))];
    const W::Set &curtain = sets.list[static_cast<size_t>(sets.find("curtain"))];
    CHECK(classic.s.has && classic.e.has && classic.s.wide && classic.s.width == 2 && classic.pool == 52428 && classic.poolWalk,
          "classic: south and east, one fall item two tiles wide, the shallow pool");
    CHECK(curtain.s.has && !curtain.e.has && !curtain.s.wide && curtain.s.width == 3 && curtain.s.falls.size() == 3,
          "the curtain: south only, three 1 x 1 falls");
    CHECK(classic.en == "Classic blue" && classic.pt == "Azul cl\xc3\xa1ssica", "the names in English and pt-BR");

    // the worked example of server/README.md "Waterfalls (O943)": classic south, face 10,20,8, two floors (the area
    // generator's A.waterfallStack without the pool and the stream, areagen_waterfall_test.lua)
    CHECK(joined(W::stack(classic, 's', 10, 20, 8, 2)) ==
              "fall 10,20,8 52422; fall 10,20,7 52422; lip 10,20,6 52424; lip 11,20,6 52424; foam 10,22,8 52426",
          "the worked example: " + joined(W::stack(classic, 's', 10, 20, 8, 2)));
    CHECK(joined(W::stack(classic, 'e', 20, 10, 8, 1)) == "fall 20,10,8 52423; lip 20,10,7 52425; lip 20,11,7 52425; foam 22,10,8 52427",
          "east transposes: " + joined(W::stack(classic, 'e', 20, 10, 8, 1)));
    CHECK(joined(W::stack(curtain, 's', 10, 20, 8, 1)) ==
              "fall 8,20,8 52432; fall 9,20,8 52433; fall 10,20,8 52434; lip 9,20,7 52429; lip 10,20,7 52430; lip 11,20,7 52431; "
              "foam 8,21,8 52435; foam 9,21,8 52436; foam 10,21,8 52435",
          "the curtain: " + joined(W::stack(curtain, 's', 10, 20, 8, 1)));
    CHECK(W::stack(curtain, 'e', 10, 20, 8, 1).empty(), "the curtain has no east");

    // every set, heading and height: a fall a floor drawn one tile up and left a floor, the lips over the top fall
    for (const W::Set &s : sets.list)
        for (char h : {'s', 'e'}) {
            const W::Heading &H = s.of(h);
            if (!H.has) continue;
            for (int height = 1; height <= 4; ++height) {
                const std::string lab = s.key + " " + h + " " + std::to_string(height);
                const auto v = W::stack(s, h, 100, 200, 9, height);
                int falls = 0, lips = 0, foams = 0;
                std::set<int> topCols;
                for (const W::Piece &p : v) {
                    const int along = h == 's' ? p.x : p.y, out = h == 's' ? p.y - 200 : p.x - 100;
                    if (p.part == W::Part::Fall) {
                        ++falls;
                        CHECK(out == 0 && p.z <= 9 && p.z > 9 - height, lab + ": a fall on the face of a floor");
                        if (p.z == 9 - height + 1)
                            for (int c = along - (H.wide ? H.width - 1 : 0); c <= along; ++c) topCols.insert(c - (9 - p.z));
                    } else if (p.part == W::Part::Lip) {
                        ++lips;
                        CHECK(out == 0 && p.z == 9 - height, lab + ": a lip on the top floor");
                        CHECK(topCols.erase(along - height) == 1, lab + ": the lip over the top fall's picture");
                    } else {
                        ++foams;
                        CHECK(p.z == 9 && out == (H.foamWide ? 2 : 1), lab + ": the foam at the foot");
                    }
                }
                CHECK(falls == (H.wide ? height : height * H.width), lab + ": the falls");
                CHECK(lips == static_cast<int>(H.lips.size()), lab + ": the lips");
                CHECK(H.lips.empty() || topCols.empty(), lab + ": a lip over every column");
                CHECK(foams == (H.foamWide ? 1 : H.width), lab + ": the foam");
                // the click on the first lip tile gives the anchor back
                const int w = H.width;
                const W::Pos3 a = W::anchorOf(s, h, h == 's' ? 100 - w + 2 : 100, h == 's' ? 200 : 200 - w + 2, 9 - height, height);
                CHECK(a.x == 100 && a.y == 200 && a.z == 9, lab + ": the anchor of the click");
            }
        }

    // a cliff on a fake map: floor 8 everywhere, floor 6 a plateau x 0..30, y 0..20 (its south face at y 20, its east
    // face at x 30), floor 7 the face of the two floor drop
    std::set<Key> ground, locks;
    for (int x = -10; x <= 60; ++x)
        for (int y = -10; y <= 60; ++y) ground.insert({x, y, 8});
    for (int x = 0; x <= 30; ++x)
        for (int y = 0; y <= 20; ++y) ground.insert({x, y, 6});
    W::Query q;
    q.ground = [&](int x, int y, int z) { return ground.count({x, y, z}) > 0; };
    q.locked = [&](int x, int y, int z) { return locks.count({x, y, z}) > 0; };
    W::Plan p = W::plan(sets, "classic", W::Dir::Auto, 10, 20, 6, 2, q);
    CHECK(p.ok() && p.heading == 's' && p.anchor.x == 10 && p.anchor.y == 20 && p.anchor.z == 8 && p.pieces.size() == 5,
          "a south cliff: " + W::report(sets, p, false));
    CHECK(W::report(sets, p, false) == "Waterfall: 5 pieces of Classic blue, south, 2 floor(s), in one undo step.", W::report(sets, p, false));
    CHECK(W::report(sets, p, true) == "Cachoeira: 5 peças de Azul cl\xc3\xa1ssica, sul, 2 andar(es), num passo de desfazer.",
          W::report(sets, p, true));
    p = W::plan(sets, "classic", W::Dir::Auto, 30, 10, 6, 2, q);
    CHECK(p.ok() && p.heading == 'e' && p.anchor.x == 30 && p.anchor.y == 10, "auto finds the east face: " + W::report(sets, p, false));
    p = W::plan(sets, "classic", W::Dir::South, 30, 10, 6, 2, q);
    CHECK(!p.ok() && p.error == W::Error::Missing && p.pieces.empty(), "south on an east face: the cliff is missing");
    // in the middle of the top: no drop in front of the lip
    p = W::plan(sets, "classic", W::Dir::South, 10, 10, 6, 2, q);
    CHECK(p.error == W::Error::Missing && p.miss == W::Miss::NoDrop && p.missAt.x == 10 && p.missAt.y == 11 && p.missAt.z == 6,
          "no drop: " + W::report(sets, p, false));
    CHECK(W::report(sets, p, false) == "Waterfall: the cliff is missing (2 place(s)); first: no drop in front of the lip at 10,11,6.",
          W::report(sets, p, false));
    CHECK(W::report(sets, p, true).find("falta o penhasco") != std::string::npos, "pt-BR: " + W::report(sets, p, true));
    // past the plateau's edge: no top
    p = W::plan(sets, "classic", W::Dir::South, 30, 20, 6, 2, q);
    CHECK(p.error == W::Error::Missing && p.miss == W::Miss::NoTop && p.missAt.x == 31, "no top: " + W::report(sets, p, false));
    // a hole in the floor below
    ground.erase({10, 22, 8});
    p = W::plan(sets, "classic", W::Dir::South, 10, 20, 6, 2, q);
    CHECK(p.error == W::Error::Missing && p.miss == W::Miss::NoFloor && p.missAt.y == 22, "no foot: " + W::report(sets, p, false));
    ground.insert({10, 22, 8});
    // a locked tile refuses the whole fall
    locks.insert({10, 20, 7});
    p = W::plan(sets, "classic", W::Dir::South, 10, 20, 6, 2, q);
    CHECK(p.error == W::Error::Locked && p.locked == 1 && p.pieces.empty(), "locked: " + W::report(sets, p, false));
    CHECK(W::report(sets, p, false) == "Waterfall: 1 locked tile(s): nothing laid.", W::report(sets, p, false));
    locks.clear();
    q.locked = nullptr; // no locks at all
    CHECK(W::plan(sets, "classic", W::Dir::South, 10, 20, 6, 2, q).ok(), "no lock function: fine");
    // refusals
    CHECK(W::plan(sets, "lava", W::Dir::Auto, 10, 20, 6, 2, q).error == W::Error::NoSet, "an unknown set");
    CHECK(W::plan(sets, "classic", W::Dir::Auto, 10, 20, 6, 0, q).error == W::Error::Height, "height 0");
    CHECK(W::plan(sets, "classic", W::Dir::Auto, 10, 20, 6, 5, q).error == W::Error::Height, "height 5");
    CHECK(W::plan(sets, "classic", W::Dir::Auto, 10, 20, 13, 4, q).error == W::Error::Floor, "past floor 15");
    CHECK(W::plan(sets, "curtain", W::Dir::East, 30, 10, 6, 2, q).error == W::Error::NoHeading, "the curtain east");
    // the curtain on the south face: three columns, the click on the west lip
    p = W::plan(sets, "curtain", W::Dir::Auto, 9, 20, 6, 1, q);
    CHECK(!p.ok() && p.miss == W::Miss::NoFloor && p.missAt.z == 7,
          "one floor down a two floor cliff: floor 7 has no ground at the foot: " + W::report(sets, p, false));
    ground.clear();
    for (int x = -10; x <= 60; ++x)
        for (int y = -10; y <= 60; ++y) ground.insert({x, y, 8});
    for (int x = 0; x <= 30; ++x)
        for (int y = 0; y <= 20; ++y) ground.insert({x, y, 7});
    p = W::plan(sets, "curtain", W::Dir::Auto, 9, 20, 7, 1, q);
    CHECK(p.ok() && p.anchor.x == 10 && p.pieces.size() == 9, "the curtain on a one floor cliff: " + W::report(sets, p, false));

    // bad files
    W::Sets bad;
    CHECK(!W::fromJson("{", bad, &err), "not JSON");
    CHECK(!W::fromJson("{\"schema\": \"x\"}", bad, &err), "another schema");
    CHECK(!W::fromJson("{\"schema\": \"cinders-waterfalls/1\", \"sets\": []}", bad, &err), "no sets");
    CHECK(!W::fromJson("{\"schema\": \"cinders-waterfalls/1\", \"sets\": [{\"key\": \"a\", \"s\": {\"width\": 2, \"falls\": [1, 2], "
                       "\"wide\": true, \"lips\": [], \"foams\": [3], \"foamWide\": true}}]}",
                       bad, &err),
          "a wide fall with two items");
    CHECK(W::fromJson("{\"schema\": \"cinders-waterfalls/1\", \"sets\": [{\"key\": \"a\", \"s\": {\"width\": 2, \"falls\": [1], "
                      "\"wide\": true, \"lips\": [], \"foams\": [3], \"foamWide\": true}}]}",
                      bad, &err) &&
              bad.def == "a",
          "a small good file, the default its first set: " + err);

    if (fails) {
        std::printf("waterfall_core_test: %d failed\n", fails);
        return 1;
    }
    std::printf("waterfall_core_test: ok\n");
    return 0;
}
