// Test of "Hang wall pieces" of the map editor: cindershangables.h (patch 0174, O884).
// Run from the repository root: it reads the area planner's kits, server/tools/areaplan/decor_kits.json.
// Two rooms side by side: pieces only on the faces (a wall with floor south or east), the _h ids on horizontal walls
// and the _v ids on vertical ones, the spacing kept, every third piece a light, nothing beside a door, a piece hung
// already counts, a kit with no wall pieces is refused, the same seed gives the same pieces.

#include "cindershangables.h"

#include <algorithm>
#include <cstdio>
#include <fstream>
#include <set>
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

namespace HG = cinders_hangables;
namespace cf = cinders_furnish;

static std::string readFile(const char *path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

// two rooms 20 x 10 and 12 x 10 sharing a wall at x = 19, a door at (8, 0) in the north wall
static HG::Input rooms()
{
    HG::Input in;
    in.room = cf::Room(32, 10);
    for (int y = 0; y < 10; ++y)
        for (int x = 0; x < 32; ++x) {
            const bool wall = x == 0 || y == 0 || y == 9 || x == 31 || x == 19;
            in.room.set(x, y, wall ? cf::Wall : cf::Floor);
        }
    in.room.set(8, 0, cf::Door);
    in.topId.assign(32 * 10, 0);
    return in;
}

int main()
{
    cinders_json::Value root;
    std::string err;
    cf::Kits kits;
    CHECK(cinders_json::parse(readFile("server/tools/areaplan/decor_kits.json"), root, &err) && kits.fromJson(root, &err),
          "decor_kits.json reads: " + err);
    const auto withPieces = HG::kitsWithPieces(kits);
    CHECK(std::find(withPieces.begin(), withPieces.end(), "crypt") != withPieces.end(), "crypt hangs pieces");
    CHECK(std::find(withPieces.begin(), withPieces.end(), "cave") == withPieces.end(), "cave hangs nothing");

    HG::Input in = rooms();
    in.kit = "crypt";
    in.seed = 5;
    const HG::Result r = HG::hang(in, kits);
    CHECK(r.ok, "the pass runs: " + r.error);
    CHECK(!r.pieces.empty(), "pieces hung");
    std::set<int> hIds, vIds;
    for (const char *g : {"tapestry_h", "banner_h", "carving_h", "web_h", "torch_h", "candle_h"})
        for (int id : kits.groups.at(g).ids) hIds.insert(id);
    for (const char *g : {"tapestry_v", "banner_v", "web_v", "torch_v", "candle_v"})
        for (int id : kits.groups.at(g).ids) vIds.insert(id);
    int lights = 0;
    for (const HG::Piece &p : r.pieces) {
        CHECK(in.room.at(p.x, p.y) == cf::Wall, "on a wall");
        if (p.vertical) {
            CHECK(in.room.at(p.x + 1, p.y) == cf::Floor && vIds.count(p.id), "a vertical piece faces east");
        } else {
            CHECK(in.room.at(p.x, p.y + 1) == cf::Floor && hIds.count(p.id), "a horizontal piece faces south");
        }
        CHECK(!(p.y == 9), "never on the south wall (the floor is north of it)");
        CHECK(std::abs(p.x - 8) > 1 || p.y != 0, "nothing beside the door");
        lights += p.light;
    }
    CHECK(r.lights == lights && lights >= 1, "lights counted");
    for (size_t i = 0; i < r.pieces.size(); ++i)
        for (size_t j = i + 1; j < r.pieces.size(); ++j) {
            const HG::Piece &a = r.pieces[i], &b = r.pieces[j];
            if (a.vertical == b.vertical && (a.vertical ? a.x == b.x : a.y == b.y))
                CHECK(std::abs(a.vertical ? a.y - b.y : a.x - b.x) >= in.spacing - 1, "spacing kept on a line");
        }
    // the first piece is a light (every third, starting with the first)
    CHECK(r.pieces.front().light, "the first piece is a light");

    // a piece hung already counts on its line
    HG::Input again = rooms();
    again.kit = "crypt";
    again.seed = 5;
    again.topId[0 * 32 + 3] = kits.groups.at("tapestry_h").ids.front();
    const HG::Result r2 = HG::hang(again, kits);
    CHECK(r2.kept == 1, "the hung piece counted");
    for (const HG::Piece &p : r2.pieces)
        if (!p.vertical && p.y == 0) CHECK(std::abs(p.x - 3) >= again.spacing - 1, "no new piece beside it");

    // same seed, same pieces; the summary
    const HG::Result r3 = HG::hang(in, kits);
    CHECK(r3.pieces.size() == r.pieces.size() && r3.pieces.front().id == r.pieces.front().id, "same seed, same pieces");
    CHECK(HG::summary(r, false).find("wall runs") != std::string::npos, "summary EN");
    CHECK(HG::summary(r2, true).find("já penduradas") != std::string::npos, "summary pt-BR");

    HG::Input cave = rooms();
    cave.kit = "cave";
    CHECK(!HG::hang(cave, kits).ok, "a kit with no wall pieces is refused");
    cave.kit = "nope";
    CHECK(HG::hang(cave, kits).error == "unknown kit nope", "unknown kit");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("hangables core: all checks passed\n");
    return 0;
}
