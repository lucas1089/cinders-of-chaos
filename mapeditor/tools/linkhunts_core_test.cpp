// Test of "Link hunts (Ligar hunts)" of the map editor: cinderslinkhunts.h (patch 0102, O862). The hole spot rule of
// world_gen.joint_candidates (eight walkable neighbours, off the pz, the avoided tiles and their neighbours, nearest
// the other area first), a selection split into its parts, the cave's box of world_gen.link_plan and the floor below
// the editor reports, the form's errors in English and pt-BR, the request JSON (fixed bytes for a small case), the
// tool's command line, the result reader (and its refusals) and the texts. With --write it writes
// mapeditor/tools/link_hunts_vectors.json: requests of synthetic maps, which mapeditor/tools/link_hunts_test.py runs
// with the real server/tools/link_hunts.py. Run from the repository root. A chain (patch 0107, O865): the zone list
// typed in order, the nearest-next order of a selection's parts, each link's spots, the errors once for the form and
// "Link k:" for a link, the floor below round every cave, the chain request, the result of N links and its texts,
// and chain vectors (three rooms in a row, four in a bend, one blocked under its second link).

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

// rooms of side `side` at the given corners, area k + 1 for the k-th, inside one box on floor 7
static L::Grid rooms(const std::vector<L::Pos> &at, int side)
{
    int x0 = at[0].x, y0 = at[0].y, x1 = x0, y1 = y0;
    for (const L::Pos &p : at) {
        x0 = std::min(x0, p.x);
        y0 = std::min(y0, p.y);
        x1 = std::max(x1, p.x);
        y1 = std::max(y1, p.y);
    }
    L::Grid g;
    g.reset(x0 - 4, y0 - 4, x1 + side + 4 - (x0 - 4), y1 + side + 4 - (y0 - 4), 7);
    for (size_t k = 0; k < at.size(); ++k)
        for (int y = 0; y < side; ++y)
            for (int x = 0; x < side; ++x) {
                g.walk[g.at(at[k].x + x, at[k].y + y)] = 1;
                g.area[g.at(at[k].x + x, at[k].y + y)] = static_cast<uint8_t>(k + 1);
            }
    return g;
}

// a chain vector: blockLink >= 0 marks the floor below busy midway along that link (from 0)
static Vec chainVectorOf(const std::string &name, const L::Grid &g, int areas, const L::Form &f, int blockLink)
{
    const std::vector<L::ChainLink> links = L::chainLinks(g, areas);
    CHECK(L::chainErrors(f, areas, true, g.z, links).empty(), name + ": no chain error");
    const L::Rect busy = L::chainBusyRect(links);
    const std::vector<std::string> rows = L::busyRows(busy, [&](int x, int y) {
        if (blockLink < 0) return false;
        const L::Inputs &in = links[static_cast<size_t>(blockLink)].in;
        const int mx = (in.bestA.x + in.bestB.x) / 2, my = (in.bestA.y + in.bestB.y) / 2;
        return std::abs(x - mx) <= 4 && std::abs(y - my) <= 4;
    });
    return {name, L::chainRequestJson(f, g.z, links, busy, rows, 0), blockLink < 0};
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

    // ---- a chain (O865)
    {
        CHECK(std::string(L::chainLabel().en) == "A chain of hunts" && L::kMaxChain == 8, "chain label and size");
        std::string bad;
        std::vector<int> z = L::parseZoneList("1, 3;4 2", 5, &bad);
        CHECK(bad.empty() && z == std::vector<int>({0, 2, 3, 1}), "zone list in the order typed, from 1");
        z = L::parseZoneList("1, 6, 2", 5, &bad);
        CHECK(bad == "6" && z == std::vector<int>({0, 1}), "a number off the list named");
        L::parseZoneList("2, 2", 5, &bad);
        CHECK(bad == "2", "a zone twice named");
        L::parseZoneList("1, x", 5, &bad);
        CHECK(bad == "x", "a word named");
        CHECK(L::parseZoneList("", 5, &bad).empty() && bad.empty(), "nothing typed");
        L::parseZoneList("00001", 5, &bad);
        CHECK(bad == "00001", "five digits are no number of the list");

        // the nearest-next order: from the end farthest from the middle
        std::vector<int> o = L::chainOrder({{100, 0, 7}, {0, 0, 7}, {200, 0, 7}, {50, 0, 7}});
        CHECK(o == std::vector<int>({2, 0, 3, 1}), "a row: from the end farthest from the middle (east), each next the nearest");
        o = L::chainOrder({{0, 0, 7}, {0, 40, 7}, {40, 40, 7}});
        CHECK(o.size() == 3 && o[1] == 1, "a bend: the corner in the middle");
        CHECK(L::chainOrder({}).empty() && L::chainOrder({{5, 5, 7}}) == std::vector<int>({0}), "none and one");

        // each link's spots: area k toward area k + 1
        const L::Grid g = rooms({{4000, 4000, 7}, {4040, 4004, 7}, {4080, 4000, 7}}, 12);
        const std::vector<L::ChainLink> links = L::chainLinks(g, 3);
        CHECK(links.size() == 2, "two links of three areas");
        CHECK(links[0].in.bestA.x == 4010 && links[0].in.bestB.x == 4041, "link 1: A's east side, B's west side");
        CHECK(links[1].in.bestA.x == 4050 && links[1].in.bestB.x == 4081, "link 2: the middle room's east side");
        L::Form f;
        CHECK(L::chainErrors(f, 3, true, 7, links).empty(), "a good chain");
        auto e = L::chainErrors(f, 1, true, 7, links);
        CHECK(e.size() == 1 && e[0].en == "A chain takes 2-8 areas (it has 1)." && e[0].pt.find("2-8 áreas") != std::string::npos, "too few");
        CHECK(L::chainErrors(f, 9, true, 7, links).size() == 1, "too many");
        e = L::chainErrors(f, 3, false, 7, links);
        CHECK(e.size() == 1 && e[0].en == "The areas must lie on one floor.", "two floors");
        std::vector<L::ChainLink> broken = links;
        broken[1].b.clear();
        broken[1].in.spotsB = 0;
        f.seed = 0;
        e = L::chainErrors(f, 3, true, 15, broken);
        CHECK(e.size() == 3, "the floor and the seed once, link 2's area B");
        CHECK(e.size() == 3 && e[2].en.rfind("Link 2: Area B has no tile", 0) == 0 && e[2].pt.rfind("Ligação 2: A área B", 0) == 0,
              "named by its link");
        f.seed = 1;
        broken = links;
        broken[0].in.bestB = {4400, 4004, 7};
        e = L::chainErrors(f, 3, true, 7, broken);
        CHECK(e.size() == 1 && e[0].en.rfind("Link 1: The areas are too far apart", 0) == 0, "a link too long");

        // the floor below round every cave: the union of each busyRect
        const L::Rect u = L::chainBusyRect(links);
        const L::Rect r1 = L::busyRect(L::caveRect(links[0].in.bestA, links[0].in.bestB));
        const L::Rect r2 = L::busyRect(L::caveRect(links[1].in.bestA, links[1].in.bestB));
        CHECK(u.x0 == std::min(r1.x0, r2.x0) && u.y0 == std::min(r1.y0, r2.y0) && u.x0 + u.w == std::max(r1.x0 + r1.w, r2.x0 + r2.w)
                  && u.y0 + u.h == std::max(r1.y0 + r1.h, r2.y0 + r2.h),
              "busy union");

        // the request: the pair's keys, links in place of a and b
        L::Form cf;
        cf.name = "Bog Chain";
        cf.seed = 7;
        std::vector<L::ChainLink> two(2);
        two[0].a = {{10, 20, 7}};
        two[0].b = {{60, 25, 7}};
        two[1].a = {{70, 25, 7}, {71, 25, 7}};
        two[1].b = {{120, 20, 7}};
        const std::string req = L::chainRequestJson(cf, 7, two, {1, 2, 3, 1}, {"010"}, 0);
        const std::string want = "{\n  \"schema\": \"cinders-link-hunts-chain/1\",\n  \"id\": \"bog_chain\",\n  \"name\": \"Bog Chain\",\n"
                                 "  \"biome\": \"cave\",\n  \"level\": [50, 120],\n  \"seed\": 7,\n  \"z\": 7,\n"
                                 "  \"links\": [\n    {\"a\": [[10, 20]], \"b\": [[60, 25]]},\n    {\"a\": [[70, 25], [71, 25]], \"b\": [[120, 20]]}\n  ],\n"
                                 "  \"busy\": {\"x0\": 1, \"y0\": 2, \"w\": 3, \"h\": 1, \"rows\": [\n    \"010\"\n  ]}\n}\n";
        CHECK(req == want, "chain request bytes");
        cinders_json::Value v;
        CHECK(cinders_json::parse(req, v) && v.get("links")->size() == 2, "the chain request is JSON");
        CHECK(L::chainSummary(cf, links, false) == "A chain of 3 areas: 2 Cave caves on floor 8, a hole and a ladder at each end of each, two holes in the middle areas.",
              "chain summary");
        CHECK(L::chainSummary(cf, links, true).find("andar 8") != std::string::npos, "chain summary pt");

        // the result of a chain: two holes and ladders a link
        const std::string res = "{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": true, \"otbm\": \"c.otbm\", \"links\": 2,"
                                " \"holes\": [[1,1,7],[50,1,7],[54,1,7],[90,1,7]], \"ladders\": [[1,1,8],[50,1,8],[54,1,8],[90,1,8]],"
                                " \"cave\": [0, 0, 60, 24, 8], \"tiles\": 1500, \"seed\": 7}";
        L::Result cr = L::parseResult(res);
        CHECK(cr.ok && cr.links == 2 && cr.holes.size() == 4, "chain result read");
        CHECK(L::doneText(cr, false) == "2 caves: holes at 1,1,7 50,1,7 54,1,7 90,1,7, ladders below; 1500 cave tiles (seed 7). Ctrl+Z undoes.",
              "chain done text");
        CHECK(L::doneText(cr, true).find("2 cavernas") == 0, "chain done text pt");
        cr = L::parseResult("{\"schema\": \"cinders-link-hunts-result/1\", \"ok\": true, \"otbm\": \"c.otbm\", \"links\": 2,"
                            " \"holes\": [[1,1,7],[50,1,7]], \"ladders\": [[1,1,8],[50,1,8]]}");
        CHECK(!cr.ok && cr.error == "result.json names no hole and ladder at each end of each cave", "two links need four holes");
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
        // chains (O865)
        L::Form c;
        c.name = "Three Hall Chain";
        c.seed = 865;
        vecs.push_back(chainVectorOf("chain_row", rooms({{4000, 4000, 7}, {4050, 4004, 7}, {4100, 4000, 7}}, 22), 3, c, -1));
        L::Form d;
        d.name = "Bend Chain";
        d.biome = 9;  // crypt
        d.levelLo = 200;
        d.levelHi = 320;
        d.seed = 4865;
        vecs.push_back(chainVectorOf("chain_bend", rooms({{5000, 5000, 7}, {5046, 5000, 7}, {5046, 5046, 7}, {5092, 5046, 7}}, 22), 4, d, -1));
        L::Form b;
        b.name = "Blocked Chain";
        b.seed = 65;
        vecs.push_back(chainVectorOf("chain_blocked", rooms({{6000, 6000, 7}, {6050, 6000, 7}, {6100, 6000, 7}}, 22), 3, b, 1));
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
