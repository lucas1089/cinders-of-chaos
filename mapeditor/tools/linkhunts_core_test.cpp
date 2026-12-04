// Test of "Link hunts (Ligar hunts)" of the map editor: cinderslinkhunts.h (patch 0102, O862). The hole spot rule of
// world_gen.joint_candidates (eight walkable neighbours, off the pz, the avoided tiles and their neighbours, nearest
// the other area first), a selection split into its parts, the cave's box of world_gen.link_plan and the floor below
// the editor reports, the form's errors in English and pt-BR, the request JSON (fixed bytes for a small case), the
// tool's command line, the result reader (and its refusals) and the texts. With --write it writes
// mapeditor/tools/link_hunts_vectors.json: requests of synthetic maps, which mapeditor/tools/link_hunts_test.py runs
// with the real server/tools/link_hunts.py. Run from the repository root.

#include "cinderslinkhunts.h"

#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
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

namespace L = cinders_linkhunts;

// two walkable rooms (A west, B east) on floor 7 inside a box; everything else blocked
static L::Grid twoRooms(int ax, int ay, int bx, int by, int side)
{
    L::Grid g;
    const int x0 = std::min(ax, bx) - 4, y0 = std::min(ay, by) - 4;
    g.reset(x0, y0, std::max(ax, bx) + side + 4 - x0, std::max(ay, by) + side + 4 - y0, 7);
    for (int y = 0; y < side; ++y)
        for (int x = 0; x < side; ++x) {
            g.walk[g.at(ax + x, ay + y)] = 1;
            g.area[g.at(ax + x, ay + y)] = 1;
            g.walk[g.at(bx + x, by + y)] = 1;
            g.area[g.at(bx + x, by + y)] = 2;
        }
    return g;
}

static bool hasSpot(const std::vector<L::Pos> &list, int x, int y)
{
    for (const L::Pos &p : list)
        if (p.x == x && p.y == y) return true;
    return false;
}

struct Vec {
    std::string name;
    std::string request;
    bool ok;
};

static Vec vectorOf(const std::string &name, const L::Grid &g, const L::Form &f, bool blockUnder)
{
    const L::Pos ca = L::centreOf(g, 1), cb = L::centreOf(g, 2);
    const std::vector<L::Pos> a = L::spots(g, 1, cb), b = L::spots(g, 2, ca);
    L::Inputs in;
    in.areas = 2;
    in.z = g.z;
    in.spotsA = a.size();
    in.spotsB = b.size();
    if (!a.empty()) in.bestA = a[0];
    if (!b.empty()) in.bestB = b[0];
    CHECK(L::errors(f, in).empty(), name + ": no form error");
    const L::Rect busy = L::busyRect(L::caveRect(in.bestA, in.bestB));
    // a blocked case: one tile in the middle between the two holes is used on the floor below
    const int mx = (in.bestA.x + in.bestB.x) / 2, my = (in.bestA.y + in.bestB.y) / 2;
    const std::vector<std::string> rows = L::busyRows(busy, [&](int x, int y) {
        if (blockUnder) return std::abs(x - mx) <= 30 && std::abs(y - my) <= 12;
        return false;
    });
    return {name, L::requestJson(f, g.z, a, b, busy, rows, 0), !blockUnder};
}

int main(int argc, char **argv)
{
    CHECK(std::string(L::menuLabel().en) == "Link hunts" && std::string(L::menuLabel().pt) == "Ligar hunts", "menu label");

    // ---- the hole spot rule
    {
        L::Grid g = twoRooms(1000, 1000, 1040, 1000, 10);
        const L::Pos cb = L::centreOf(g, 2);
        CHECK(cb.x == 1044 && cb.y == 1004, "centre of B");
        std::vector<L::Pos> a = L::spots(g, 1, cb);
        CHECK(!a.empty(), "A has spots");
        CHECK(!hasSpot(a, 1000, 1000) && !hasSpot(a, 1009, 1005), "no spot on the room's rim (a neighbour is blocked)");
        CHECK(a[0].x == 1008 && a[0].y == 1004, "the spot nearest B first: east side, its middle row");
        CHECK(a.size() == 64, "8 x 8 inner tiles of a 10 x 10 room");
        // the pz: a hole never on it, a neighbour on it is fine
        g.pz[g.at(1008, 1004)] = 1;
        a = L::spots(g, 1, cb);
        CHECK(!hasSpot(a, 1008, 1004) && hasSpot(a, 1007, 1004), "off the pz itself only");
        // an avoided tile (a spawn centre, a floor change, a lock) keeps its neighbours off too
        g.avoid[g.at(1005, 1005)] = 1;
        a = L::spots(g, 1, cb);
        for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx) CHECK(!hasSpot(a, 1005 + dx, 1005 + dy), "no spot next to an avoided tile");
        CHECK(hasSpot(a, 1003, 1005), "two tiles off is fine");
        // a tie in distance: north first, then west
        L::Grid t = twoRooms(1000, 1000, 1040, 1000, 10);
        const std::vector<L::Pos> s = L::spots(t, 1, {1004, 1004, 7});
        CHECK(s[0].x == 1004 && s[0].y == 1004 && s[1].x == 1004 && s[1].y == 1003 && s[2].x == 1003 && s[2].y == 1004, "ties: north, then west");
        // at most 400
        L::Grid big = twoRooms(1000, 1000, 1100, 1000, 40);
        CHECK(L::spots(big, 1, L::centreOf(big, 2)).size() == 400, "at most 400 spots");
    }

    // ---- a selection's parts
    {
        bool same = true;
        std::vector<L::Pos> cells;
        for (int y = 0; y < 3; ++y)
            for (int x = 0; x < 3; ++x) cells.push_back({100 + x, 100 + y, 7});
        for (int x = 0; x < 5; ++x) cells.push_back({120 + x, 100, 7});
        cells.push_back({103, 103, 7});  // corner to corner: same part
        auto p = L::parts(cells, &same);
        CHECK(same && p.size() == 2, "two parts");
        CHECK(p[0].size() == 10 && p[1].size() == 5, "largest first, a corner joins");
        cells.push_back({200, 200, 6});
        p = L::parts(cells, &same);
        CHECK(!same && p.empty(), "two floors: no parts");
        CHECK(L::parts({}, &same).empty(), "nothing selected");
    }

    // ---- the cave's box: world_gen.link_plan
    {
        const L::Rect r = L::caveRect({1000, 1000, 7}, {1043, 1010, 7});
        CHECK(r.x0 == 992 && r.y0 == 992 && r.w == 60 && r.h == 27, "link_plan box (x0 - 8, |dx| + 17, at least 24)");
        const L::Rect s = L::caveRect({1000, 1000, 7}, {1001, 1001, 7});
        CHECK(s.w == 24 && s.h == 24, "24 x 24 at the least");
        const L::Rect b = L::busyRect(r);
        CHECK(b.x0 == 982 && b.y0 == 984 && b.w == 80 && b.h == 43, "the floor below round the cave and its view frame");
        const std::vector<std::string> rows = L::busyRows({-1, 0, 3, 2}, [](int x, int y) { return x == 1 && y == 1; });
        CHECK(rows.size() == 2 && rows[0] == "100" && rows[1] == "101", "busy rows: off the map is busy");
    }

    // ---- errors
    {
        L::Form f;
        L::Inputs in;
        in.areas = 1;
        auto e = L::errors(f, in);
        CHECK(e.size() == 1 && e[0].en.find("two areas") != std::string::npos && e[0].pt.find("duas áreas") != std::string::npos, "two areas needed");
        in.areas = 2;
        in.z = 15;
        in.sameFloor = false;
        e = L::errors(f, in);
        CHECK(e.size() == 4, "floor, floor below, and no spots in A and B");
        in = L::Inputs();
        in.areas = 2;
        in.spotsA = in.spotsB = 3;
        in.bestA = {100, 100, 7};
        in.bestB = {400, 100, 7};
        e = L::errors(f, in);
        CHECK(e.size() == 1 && e[0].en.find("317 x 24") != std::string::npos, "too far apart");
        in.bestB = {150, 100, 7};
        CHECK(L::errors(f, in).empty(), "fits");
        in.bestA = {3, 3, 7};
        CHECK(L::errors(f, in).size() == 1, "off the map");
        in.bestA = {100, 100, 7};
        f.levelLo = 200;
        f.levelHi = 100;
        f.seed = 0;
        f.name = "ab";
        e = L::errors(f, in);
        CHECK(e.size() == 3, "levels, seed and name (the id from a short name is generated_...)");
    }

    // ---- request, command line, result
    {
        L::Form f;
        f.name = "Bog Passage";
        f.seed = 7;
        CHECK(L::effectiveId(f) == "bog_passage", "id from the name");
        const std::string req = L::requestJson(f, 7, {{10, 20, 7}}, {{60, 25, 7}, {61, 25, 7}}, {1, 2, 3, 2}, {"010", "000"}, 97);
        const std::string want = "{\n  \"schema\": \"cinders-link-hunts/1\",\n  \"id\": \"bog_passage\",\n  \"name\": \"Bog Passage\",\n"
                                 "  \"biome\": \"cave\",\n  \"level\": [50, 120],\n  \"seed\": 7,\n  \"z\": 7,\n  \"client_pair\": 97,\n"
                                 "  \"a\": [[10, 20]],\n  \"b\": [[60, 25], [61, 25]],\n"
                                 "  \"busy\": {\"x0\": 1, \"y0\": 2, \"w\": 3, \"h\": 2, \"rows\": [\n    \"010\",\n    \"000\"\n  ]}\n}\n";
        CHECK(req == want, "request bytes");
        cinders_json::Value v;
        CHECK(cinders_json::parse(req, v) && v.get("busy")->get("rows")->size() == 2, "the request is JSON");
        CHECK(L::requestJson(f, 7, {{10, 20, 7}}, {{60, 25, 7}}, {1, 2, 3, 2}, {"010", "000"}, 0).find("client_pair") == std::string::npos,
              "no client pair when unknown");
        const std::vector<std::string> args = L::toolArguments({"-E"}, "T/link_hunts.py", "R.json", "OUT");
        CHECK(args.size() == 8 && args[0] == "-E" && args[1] == "-I" && args[5] == "T/link_hunts.py" && args[7] == "OUT", "command line");
        CHECK(L::requestFileName("x_y") == "x_y-link.json" && std::string(L::resultFileName()) == "result.json", "file names");

        const std::string good = "{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": true, \"error\": \"\", \"otbm\": \"bog_passage.otbm\","
                                 " \"holes\": [[1000, 1000, 7], [1043, 1010, 7]], \"ladders\": [[1000, 1000, 8], [1043, 1010, 8]],"
                                 " \"cave\": [992, 992, 57, 27, 8], \"tiles\": 983, \"frame\": 967, \"seed\": 8782}";
        L::Result r = L::parseResult(good);
        CHECK(r.read && r.ok && r.holes.size() == 2 && r.ladders[1].z == 8 && r.cave.w == 57 && r.caveZ == 8 && r.tiles == 983 && r.seed == 8782,
              "result read");
        CHECK(L::doneText(r, false) == "Holes at 1000,1000,7 and 1043,1010,7, ladders below; a cave of 983 tiles (seed 8782). Ctrl+Z undoes.", "done text");
        CHECK(L::doneText(r, true).find("Ctrl+Z desfaz") != std::string::npos, "done text pt");
        r = L::parseResult("{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": false, \"error\": \"the cave would cover 4 busy tile(s)\"}");
        CHECK(r.read && !r.ok && L::doneText(r, false) == "The link failed: the cave would cover 4 busy tile(s)", "refusal read");
        r = L::parseResult("{\"schema\": \"x\"}");
        CHECK(!r.read && !r.ok, "a foreign file");
        r = L::parseResult("{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": true, \"otbm\": \"../x.otbm\", \"holes\": [[1,1,7],[2,2,7]],"
                           " \"ladders\": [[1,1,8],[2,2,8]]}");
        CHECK(!r.ok, "an OTBM outside the folder is refused");
        r = L::parseResult("{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": true, \"otbm\": \"x.otbm\", \"holes\": [[1,1,7]]}");
        CHECK(!r.ok, "one hole is no result");

        L::Inputs in;
        in.areas = 2;
        in.spotsA = 12;
        in.spotsB = 30;
        in.bestA = {1000, 1000, 7};
        in.bestB = {1043, 1010, 7};
        CHECK(L::summary(f, in, false) == "Holes near 1000, 1000 and 1043, 1010 (12 and 30 spots); a Cave cave of about 60 x 27 on floor 8, ladders under the holes.",
              "summary");
        CHECK(L::summary(f, in, true).find("andar 8") != std::string::npos, "summary pt");
    }

    // ---- vectors for link_hunts_test.py
    std::vector<Vec> vecs;
    {
        L::Form f;
        f.name = "East West Passage";
        f.seed = 862;
        vecs.push_back(vectorOf("east_west", twoRooms(1000, 1000, 1044, 1008, 12), f, false));
        L::Form g;
        g.name = "Crypt Stair";
        g.biome = 9;  // crypt
        g.levelLo = 200;
        g.levelHi = 320;
        g.seed = 4242;
        L::Grid room = twoRooms(2000, 2000, 2010, 2040, 11);
        room.pz[room.at(2005, 2005)] = 1;
        room.avoid[room.at(2014, 2044)] = 1;  // a spawn centre in B
        vecs.push_back(vectorOf("north_south", room, g, false));
        L::Form h;
        h.name = "Blocked Passage";
        h.seed = 31;
        vecs.push_back(vectorOf("blocked_below", twoRooms(3000, 3000, 3040, 3000, 10), h, true));
    }
    std::string json = "{\n  \"note\": \"requests of mapeditor/tools/linkhunts_core_test.cpp (--write); link_hunts_test.py runs them with server/tools/link_hunts.py\",\n";
    json += "  \"vectors\": [\n";
    for (size_t i = 0; i < vecs.size(); ++i) {
        std::string req = vecs[i].request;
        // indent the request by four spaces
        std::string ind;
        std::istringstream lines(req);
        std::string line;
        bool first = true;
        while (std::getline(lines, line)) {
            ind += (first ? "" : "\n      ") + line;
            first = false;
        }
        json += "    {\"name\": \"" + vecs[i].name + "\", \"ok\": " + (vecs[i].ok ? "true" : "false") + ", \"request\": " + ind + "}";
        json += i + 1 < vecs.size() ? ",\n" : "\n";
    }
    json += "  ]\n}\n";
    const char *path = "mapeditor/tools/link_hunts_vectors.json";
    if (argc > 1 && std::strcmp(argv[1], "--write") == 0) {
        std::ofstream(path, std::ios::binary) << json;
        std::printf("wrote %s\n", path);
    } else {
        std::ifstream in(path, std::ios::binary);
        std::stringstream have;
        have << in.rdbuf();
        CHECK(have.str() == json, std::string(path) + " is stale: run with --write");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("linkhunts core: all checks passed\n");
    return 0;
}
