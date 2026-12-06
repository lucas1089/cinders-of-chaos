// Test of "Diagonal steps (Degraus diagonais)" of the wall brush (O883, patch 0147, editor/core/cindersdiagwall.h) on
// cinderswalljoin.h (0100), cinderswallfix.h (0095) and cindersjson.h (0040): the stair of a drag (4-joined, the
// ends kept, alternating x and y on a 45 degree drag, longer runs on a shallow one, snap to 45), the pieces by the
// map tile audit's wall rule (cinders_tile::wallPiece: every step and every old wall beside the stair holds the
// horizontal, vertical, corner or pole piece its neighbours of the brush ask for, in all four directions, the stair's
// ends included; a full brush its exact node), a brush with diagonal pieces, walls already on the map joined and laid
// again with their own brush's pieces, a door as a gap, locked and house tiles skipped, determinism and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersdiagwall.h"

#include <cstdio>
#include <cstdlib>
#include <map>
#include <set>
#include <string>

namespace D = cinders_diagwall;
namespace W = cinders_wallfix;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                          \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                         \
        }                                                                                                              \
    } while (0)

// a wall brush with the planner's four nodes only (pole 0, corner 3, horizontal 6, vertical 9), a full one, and one
// with diagonal pieces
static const char *kBrushes = R"({
  "walls": {
    "stone wall": {"items": {"0": [[1051, 1]], "3": [[1053, 1]], "6": [[1050, 1]], "9": [[1049, 1]]}},
    "full wall": {"items": {"0": [[2000, 1]], "1": [[2001, 1]], "2": [[2002, 1]], "3": [[2003, 1]], "4": [[2004, 1]], "5": [[2005, 1]],
                            "6": [[2006, 1]], "7": [[2007, 1]], "8": [[2008, 1]], "9": [[2009, 1]], "10": [[2010, 1]], "11": [[2011, 1]],
                            "12": [[2012, 1]], "13": [[2013, 1]], "14": [[2014, 1]], "15": [[2015, 1]]}},
    "fence": {"items": {"6": [[3000, 1]], "9": [[3001, 1]]}, "diagonals": {"ne": [[3010, 1]], "nw": [[3011, 1], [3012, 1]]}}
  },
  "doors": {"1052": {"brush": "stone wall", "align": 9}}
})";

// the audit's check on a 4-node brush: every wall tile's piece is the kind wallPiece() names for its wall neighbours
static int auditMismatches(const std::map<std::pair<int, int>, int> &walls)
{
    auto kindOf = [](int id) {
        switch (id) {
        case 1049: return std::string("vertical");
        case 1050: return std::string("horizontal");
        case 1051: return std::string("pole");
        case 1053: return std::string("corner");
        default: return std::string();
        }
    };
    auto is = [&](int x, int y) { return walls.count({x, y}) > 0; };
    int bad = 0;
    for (const auto &kv : walls) {
        const int x = kv.first.first, y = kv.first.second;
        const std::string want = cinders_tile::wallPiece(is(x, y - 1), is(x + 1, y), is(x, y + 1), is(x - 1, y));
        if (kindOf(kv.second) != want) {
            ++bad;
            std::printf("  wall %d,%d: %s, the audit wants %s\n", x, y, kindOf(kv.second).c_str(), want.c_str());
        }
    }
    return bad;
}

int main()
{
    cinders_json::Value root;
    std::string err;
    CHECK(cinders_json::parse(kBrushes, root, &err));
    W::Table t;
    CHECK(t.fromBrushes(root, &err));
    const int stone = t.find("stone wall"), full = t.find("full wall"), fence = t.find("fence");
    CHECK(stone >= 0 && full >= 0 && fence >= 0);

    // ---- texts
    CHECK(std::string(D::optionLabel().pt) == "Degraus diagonais" && std::string(D::optionLabel().en) == "Diagonal steps");
    CHECK(std::string(D::snapLabel().pt) == "Prender em 45°");

    // ---- the stair
    {
        const auto s = D::steps({0, 0}, {3, 3}, false);
        CHECK(s.size() == 7 && s.front() == (D::Pt{0, 0}) && s.back() == (D::Pt{3, 3}));
        for (size_t i = 1; i < s.size(); ++i) CHECK(std::abs(s[i].x - s[i - 1].x) + std::abs(s[i].y - s[i - 1].y) == 1); // 4-joined
        // alternating on 45 degrees: x, y, x, y ...
        for (size_t i = 1; i < s.size(); ++i) CHECK((s[i].x != s[i - 1].x) == (i % 2 == 1));
        const auto shallow = D::steps({0, 0}, {8, 2}, false);
        CHECK(shallow.size() == 11 && shallow.back() == (D::Pt{8, 2}));
        const auto back = D::steps({5, 5}, {2, 8}, false);
        CHECK(back.size() == 7 && back.back() == (D::Pt{2, 8}));
        const auto snapped = D::steps({0, 0}, {6, 2}, true);
        CHECK(snapped.back() == (D::Pt{2, 2}) && snapped.size() == 5);
        CHECK(D::steps({4, 4}, {4, 4}, true).size() == 1);
        CHECK(D::steps({0, 0}, {0, 5}, true).back() == (D::Pt{0, 5})); // a straight drag stays straight
    }

    auto noWall = [](int, int) { return 0; };
    auto open = [](int, int) { return false; };
    const D::Diagonals none;

    // ---- a south-east stair with the planner's four pieces: corners and poles join the steps
    {
        const D::Result r = D::lay(t, stone, {0, 0}, {3, 3}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        CHECK(r.ok && r.placed.size() == 7 && r.noPiece == 0 && r.refix.empty());
        std::map<std::pair<int, int>, int> at;
        for (const D::Place &p : r.placed) at[{p.at.x, p.at.y}] = p.id;
        // the audit's rule: (0,0) has east only: horizontal (the editor's half rule laid a pole there: WALL_MISMATCH);
        // (1,0) west and south: horizontal
        CHECK(at[{0, 0}] == 1050 && at[{1, 0}] == 1050);
        // (1,1) has north (1,0) and east (2,1): bits 5 -> vertical by the half rule
        CHECK(at[{1, 1}] == 1049);
        CHECK(at[{3, 3}] == 1049); // the end has north only
        for (const D::Place &p : r.placed) CHECK(!p.diagonal && p.align >= 0);
        // deterministic
        const D::Result again = D::lay(t, stone, {0, 0}, {3, 3}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        CHECK(again.placed.size() == r.placed.size());
        for (size_t i = 0; i < r.placed.size(); ++i) CHECK(r.placed[i].id == again.placed[i].id && r.placed[i].at == again.placed[i].at);
    }
    // ---- a north-east stair: corners (north and west) and poles
    {
        const D::Result r = D::lay(t, stone, {0, 3}, {3, 0}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        CHECK(r.ok && r.placed.size() == 7);
        std::map<std::pair<int, int>, int> at;
        for (const D::Place &p : r.placed) at[{p.at.x, p.at.y}] = p.id;
        // steps (0,3) (1,3) (1,2) (2,2) (2,1) (3,1) (3,0): (1,3) has west and north: a corner; (1,2) south and east: a pole;
        // the end (3,0) has south only: vertical (a pole before the fix); the start (0,3) east only: horizontal
        CHECK(at[{1, 3}] == 1053 && at[{1, 2}] == 1051 && at[{3, 0}] == 1049 && at[{0, 3}] == 1050);
    }
    // ---- every direction and length: the audit finds no wall piece out of place
    {
        const D::Pt ends[] = {{4, 4}, {-4, 4}, {4, -4}, {-4, -4}, {6, 2}, {-2, 7}, {1, -5}, {-7, -3}, {3, 0}, {0, -3}};
        for (const D::Pt &e : ends) {
            const D::Result r = D::lay(t, stone, {0, 0}, e, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
            std::map<std::pair<int, int>, int> walls;
            for (const D::Place &p : r.placed) walls[{p.at.x, p.at.y}] = p.id;
            CHECK(r.ok && r.noPiece == 0 && auditMismatches(walls) == 0);
        }
    }
    // ---- joined to an old wall: the old wall takes its own brush's piece for its new neighbours
    {
        // an old wall running west from (-1,0), and a lone post at (5,5) beside the end of the stair
        std::map<std::pair<int, int>, int> map0{{{-3, 0}, 1050}, {{-2, 0}, 1050}, {{-1, 0}, 1050}, {{5, 4}, 1051}};
        auto oldAt = [&](int x, int y) {
            auto it = map0.find({x, y});
            return it == map0.end() ? 0 : it->second;
        };
        const D::Result r = D::lay(t, stone, {0, 0}, {4, 4}, false, 5, 7, none, cinders_walljoin::Related, oldAt, open);
        std::map<std::pair<int, int>, int> walls = map0;
        for (const D::Place &p : r.placed) walls[{p.at.x, p.at.y}] = p.id;
        for (const D::Place &p : r.refixed) {
            CHECK(walls[{p.at.x, p.at.y}] == p.was);
            walls[{p.at.x, p.at.y}] = p.id;
        }
        CHECK(auditMismatches(walls) == 0);
        // the post east of the end (4,4) became a horizontal end (a pole before); the old run kept its pieces
        CHECK(r.refixed.size() == 1 && r.refixed[0].at == (D::Pt{5, 4}) && r.refixed[0].was == 1051 && r.refixed[0].id == 1050);
        // a door beside the stair is a gap: not joined, never laid again
        std::map<std::pair<int, int>, int> withDoor{{{0, -1}, 1052}};
        auto doorAt = [&](int x, int y) {
            auto it = withDoor.find({x, y});
            return it == withDoor.end() ? 0 : it->second;
        };
        const D::Result d = D::lay(t, stone, {0, 0}, {4, 4}, false, 5, 7, none, cinders_walljoin::Related, doorAt, open);
        for (const D::Place &p : d.placed)
            if (p.at == (D::Pt{0, 0})) CHECK(p.id == 1050); // east only: the door to its north is no wall
        CHECK(d.refixed.empty());
    }
    // ---- a full brush: every step gets the node of its exact bits
    {
        const D::Result r = D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        std::map<std::pair<int, int>, int> at;
        for (const D::Place &p : r.placed) at[{p.at.x, p.at.y}] = p.id;
        // steps: (0,0) (1,0) (1,1) (2,1) (2,2)
        CHECK(at[{0, 0}] == 2004);           // east
        CHECK(at[{1, 0}] == 2000 + 2 + 8);   // west and south
        CHECK(at[{1, 1}] == 2000 + 1 + 4);   // north and east
        CHECK(at[{2, 2}] == 2001);           // north
    }
    // ---- a brush with diagonal pieces lays them on a pure diagonal
    {
        const D::Result ne = D::lay(t, fence, {0, 4}, {4, 0}, false, 5, 7, D::diagonalsOf(root, "fence"), cinders_walljoin::Related, noWall, open);
        CHECK(ne.ok && ne.placed.size() == 5);
        for (const D::Place &p : ne.placed) CHECK(p.diagonal && p.id == 3010);
        const D::Result nw = D::lay(t, fence, {0, 0}, {3, 3}, false, 5, 7, D::diagonalsOf(root, "fence"), cinders_walljoin::Related, noWall, open);
        CHECK(nw.ok && nw.placed.size() == 4);
        for (const D::Place &p : nw.placed) CHECK(p.id == 3011 || p.id == 3012);
        // not a pure diagonal: the stair
        const D::Result off = D::lay(t, fence, {0, 0}, {4, 2}, false, 5, 7, D::diagonalsOf(root, "fence"), cinders_walljoin::Related, noWall, open);
        CHECK(off.ok && !off.placed.empty() && !off.placed[0].diagonal && off.noPiece == 0); // a south-east stair is horizontal and vertical pieces only
        CHECK(!D::diagonalsOf(root, "stone wall").any());
    }
    // ---- walls on the map: joined and listed for the wall fix; locked tiles skipped
    {
        // an old wall running west from (0,0): (-1,0) and (-2,0)
        auto old = [](int x, int y) { return (y == 0 && (x == -1 || x == -2)) ? 2006 : 0; };
        const D::Result r = D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, old, open);
        std::map<std::pair<int, int>, int> at;
        for (const D::Place &p : r.placed) at[{p.at.x, p.at.y}] = p.id;
        CHECK(at[{0, 0}] == 2000 + 2 + 4); // west (the old wall) and east
        CHECK(r.refix.size() == 1 && r.refix[0] == (D::Pt{-1, 0}));
        CHECK(r.refixed.empty()); // (-1,0) had west and east before as well: its piece stays
        // a lone old post west of the start: it takes the east end node of its brush
        auto post = [](int x, int y) { return (y == 0 && x == -1) ? 2000 : 0; };
        const D::Result p = D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, post, open);
        CHECK(p.refixed.size() == 1 && p.refixed[0].was == 2000 && p.refixed[0].id == 2004);
        CHECK(D::summary(p, false) == "5 wall pieces in steps, 1 wall beside it fixed again.");
        // another family with Same: not joined
        auto other = [&](int x, int y) { return (y == 0 && x == -1) ? 3000 : 0; };
        const D::Result s = D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Same, other, open);
        for (const D::Place &p : s.placed)
            if (p.at == (D::Pt{0, 0})) CHECK(p.id == 2004);
        auto locked = [](int x, int y) { return x == 1 && y == 1; };
        const D::Result l = D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, noWall, locked);
        CHECK(l.ok && l.placed.size() == 4 && l.skipped.size() == 1 && l.skipped[0] == (D::Pt{1, 1}));
        CHECK(D::summary(l, true) == "4 peças de parede em degraus, 1 piso travado ou de casa pulado.");
        CHECK(D::summary(r, false) == "5 wall pieces in steps.");
    }
    // ---- refusals
    {
        const D::Result r = D::lay(t, 99, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        CHECK(!r.ok && D::summary(r, true) == "Parede diagonal recusada: no wall brush picked");
        const D::Result far = D::lay(t, full, {0, 0}, {3000, 10}, false, 5, 7, none, cinders_walljoin::Related, noWall, open);
        CHECK(!far.ok);
        auto all = [](int, int) { return true; };
        CHECK(!D::lay(t, full, {0, 0}, {2, 2}, false, 5, 7, none, cinders_walljoin::Related, noWall, all).ok);
    }

    if (fails) {
        std::printf("diagwall core: %d failures\n", fails);
        return 1;
    }
    std::printf("diagwall core: all checks passed\n");
    return 0;
}
