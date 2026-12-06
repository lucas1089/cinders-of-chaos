// Test of "Hang wall pieces" of the map editor: cindershangables.h (patch 0174, O884).
// Run from the repository root: it reads the area planner's kits, server/tools/areaplan/decor_kits.json.
// Two rooms side by side: pieces only on the faces (a wall with floor south or east), the _h ids on horizontal walls
// and the _v ids on vertical ones, the spacing kept, every third piece a light, nothing beside a door, a piece hung
// already counts, a kit with no wall pieces is refused, the same seed gives the same pieces. The walls and borders
// review: over many seeds no two pieces of a line closer than the spacing, every piece on the straight wall piece of
// its side (cinders_tile::wallPiece and the editor's wall slot rule, doors counted as wall), none on a T join with a
// door in the crossing wall, none on a window, none on a line end.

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

    // the walls and borders review, over many seeds
    {
        // a north wall at y = 2 with a crossing wall going north at x = 12 whose first tile is a door (a T join),
        // a window at x = 25 in the same wall, a wall line that ends in the room at (5, 6)..(9, 6)
        HG::Input t;
        t.room = cf::Room(32, 12);
        for (int y = 0; y < 12; ++y)
            for (int x = 0; x < 32; ++x) {
                const bool wall = (y >= 2 && (x == 0 || x == 31)) || y == 2 || y == 11 || (x == 12 && y < 2);
                t.room.set(x, y, wall ? cf::Wall : (y < 2 ? cf::Outside : cf::Floor));
            }
        t.room.set(12, 1, cf::Door);
        for (int x = 5; x <= 9; ++x) t.room.set(x, 6, cf::Wall);
        t.topId.assign(32 * 12, 0);
        t.window.assign(32 * 12, 0);
        t.window[2 * 32 + 25] = 1;
        t.kit = "crypt";
        t.spacing = 3;
        auto wallish = [&](int x, int y) { return t.room.at(x, y) == cf::Wall || t.room.at(x, y) == cf::Door; };
        // the editor's wall slot of a mask (n 1, w 2, e 4, s 8) when every slot has a piece: the full slot
        auto editorSlot = [](int mask) { return mask; };
        int spacingBad = 0, pieceBad = 0, tBad = 0, windowBad = 0, endBad = 0, total = 0;
        for (uint32_t seed = 1; seed <= 60; ++seed) {
            t.seed = seed;
            const HG::Result tr = HG::hang(t, kits);
            CHECK(tr.ok, "the review room runs");
            for (const HG::Piece &p : tr.pieces) {
                ++total;
                const bool n = wallish(p.x, p.y - 1), e = wallish(p.x + 1, p.y), s = wallish(p.x, p.y + 1), w = wallish(p.x - 1, p.y);
                const std::string piece = cinders_tile::wallPiece(n, e, s, w);
                const int slot = editorSlot((n ? 1 : 0) | (w ? 2 : 0) | (e ? 4 : 0) | (s ? 8 : 0));
                if (piece != (p.vertical ? "vertical" : "horizontal") || slot != (p.vertical ? 9 : 6)) ++pieceBad;
                if (p.x == 12 && p.y == 2) ++tBad;
                if (p.x == 25 && p.y == 2) ++windowBad;
                if (p.y == 6 && (p.x == 5 || p.x == 9)) ++endBad;
            }
            for (size_t i = 0; i < tr.pieces.size(); ++i)
                for (size_t j = i + 1; j < tr.pieces.size(); ++j) {
                    const HG::Piece &a = tr.pieces[i], &b = tr.pieces[j];
                    if (a.vertical == b.vertical && (a.vertical ? a.x == b.x : a.y == b.y)
                        && std::abs(a.vertical ? a.y - b.y : a.x - b.x) < t.spacing)
                        ++spacingBad;
                }
        }
        CHECK(total > 60, "the review room gets pieces");
        CHECK(spacingBad == 0, "no two pieces of a line closer than the spacing, any seed");
        CHECK(pieceBad == 0, "every piece on the straight wall piece of its side");
        CHECK(tBad == 0, "nothing on a T join whose crossing wall starts with a door");
        CHECK(windowBad == 0, "nothing on a window");
        CHECK(endBad == 0, "nothing on a wall line's end (drawn as a pole)");
    }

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
