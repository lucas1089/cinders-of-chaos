// Test of "Fix walls in selection (Corrigir paredes na seleção)" of the map editor: cinderswallfix.h (patch 0095)
// with cindersjson.h (0040). The wall table from a brushes file (nodes by align, doors), the neighbour bits, the
// wanted align with its straight and corner fallback, a fitting piece kept (a window stays), a wrong piece swapped by
// a seeded weighted draw, doors kept and counted when out of line, a brush with no piece, a whole room fixed on a
// grid, and the texts. Run from the repository root.

#include "cinderswallfix.h"

#include <cstdio>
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

namespace W = cinders_wallfix;

static const char *kBrushes = R"({
  "walls": {
    "stone wall": {"lookid": 1050, "items": {"6": [[1050, 500], [1052, 0], [1058, 0]], "9": [[1049, 400], [1054, 0]], "3": [[1053, 1000]], "0": [[1051, 1000]], "15": [[1060, 10]]}},
    "wood wall": {"items": {"6": [[2000, 10], [2001, 10]], "9": [[2010, 10]], "3": [[2020, 10]]}},
    "bad wall": {"items": {"x": [[3000, 1]], "20": [[3001, 1]], "6": "no"}},
    "no items": {"lookid": 4}
  },
  "doors": {
    "6252": {"to": 6254, "open": false, "brush": "stone wall", "align": 6, "type": "normal", "locked": true},
    "6260": {"brush": "stone wall", "align": 9},
    "7000": {"brush": "no such wall", "align": 6}
  }
})";

int main()
{
    cinders_json::Value root;
    std::string err;
    CHECK(cinders_json::parse(kBrushes, root, &err), "parse " + err);
    W::Table t;
    CHECK(t.fromBrushes(root, &err), "table " + err);
    const int stone = t.find("stone wall"), wood = t.find("wood wall");
    CHECK(stone >= 0 && wood >= 0 && t.find("no items") < 0, "brushes with items");
    CHECK(t.of(1050).brush == stone && t.of(1050).align == 6 && t.of(1054).align == 9 && !t.of(1050).door, "wall pieces");
    CHECK(t.of(6252).door && t.of(6252).brush == stone && t.of(6252).align == 6, "a door");
    CHECK(t.of(7000).brush < 0 && t.of(3000).brush < 0 && t.of(3001).brush < 0, "bad rows skipped");
    {
        W::Table bad;
        cinders_json::Value v;
        cinders_json::parse("{}", v, nullptr);
        CHECK(!bad.fromBrushes(v), "no walls");
    }

    // bits and the wanted align
    CHECK(W::bits(true, false, false, true) == 9 && W::bits(false, true, true, false) == 6 && W::bits(true, true, false, false) == 3, "bits");
    const W::Brush &sb = t.brushes[static_cast<size_t>(stone)];
    CHECK(W::wantedAlign(sb, 6) == 6 && W::wantedAlign(sb, 9) == 9 && W::wantedAlign(sb, 3) == 3, "own nodes");
    CHECK(W::wantedAlign(sb, 1) == 9 && W::wantedAlign(sb, 2) == 6, "an end at north or west follows the north and west bits");
    CHECK(W::wantedAlign(sb, 8) == 0 && W::wantedAlign(sb, 4) == 0 && W::wantedAlign(sb, 12) == 0, "only south or east: the pole");
    CHECK(W::wantedAlign(sb, 7) == 3 && W::wantedAlign(sb, 11) == 3 && W::wantedAlign(sb, 15) == 15, "a T falls back to the corner, a cross has its own");
    CHECK(W::wantedAlign(sb, 0) == 0, "a lone pole");
    const W::Brush &wb = t.brushes[static_cast<size_t>(wood)];
    CHECK(W::wantedAlign(wb, 0) == -1, "no pole in the wood brush");

    // decisions
    W::Decision d = W::decide(t, 1052, 6, 1, 10, 10, 7);
    CHECK(d.act == W::Act::Keep, "a window of the right line stays");
    d = W::decide(t, 1052, 9, 1, 10, 10, 7);
    CHECK(d.act == W::Act::Swap && d.id == 1049, "a west-east piece in a north-south line becomes the plain one");
    d = W::decide(t, 1050, 3, 1, 10, 10, 7);
    CHECK(d.act == W::Act::Swap && d.id == 1053, "a corner");
    d = W::decide(t, 2020, 0, 1, 10, 10, 7);
    CHECK(d.act == W::Act::NoPiece, "no piece in the brush");
    CHECK(W::decide(t, 6252, 6, 1, 0, 0, 7).act == W::Act::DoorKept, "a door in line");
    CHECK(W::decide(t, 6252, 9, 1, 0, 0, 7).act == W::Act::DoorMisaligned, "a door out of line is kept and counted");
    CHECK(W::decide(t, 4321, 6, 1, 0, 0, 7).act == W::Act::NotWall, "not a wall");
    // the draw is seeded and weighted
    int a = 0, b = 0;
    for (int i = 0; i < 2000; ++i) {
        const W::Decision x = W::decide(t, 2010, 6, 5, i, 3, 7), y = W::decide(t, 2010, 6, 5, i, 3, 7);
        CHECK(x.id == y.id && x.act == W::Act::Swap, "seeded");
        (x.id == 2000 ? a : b) += 1;
    }
    CHECK(a > 800 && b > 800, "both pieces of equal weight are drawn");
    CHECK(W::pickFrom({{5, 0}, {6, 0}}, 1, 0, 0, 7) == 5 && W::pickFrom({}, 1, 0, 0, 7) == 0, "chance 0 and empty");

    // a room on a grid: every piece is a plain west-east line, fixed by the bits, the door kept
    //  ######
    //  #    #
    //  ##D###    D: door 6252 (west-east) in the south wall
    const std::vector<std::string> rows = {"######", "#....#", "##D###"};
    auto wall = [&](int x, int y) {
        return y >= 0 && y < static_cast<int>(rows.size()) && x >= 0 && x < static_cast<int>(rows[0].size())
               && rows[static_cast<size_t>(y)][static_cast<size_t>(x)] != '.';
    };
    W::Counts c;
    std::vector<std::string> out = rows;
    for (int y = 0; y < 3; ++y)
        for (int x = 0; x < 6; ++x) {
            if (!wall(x, y)) continue;
            const int id = rows[static_cast<size_t>(y)][static_cast<size_t>(x)] == 'D' ? 6252 : 1050;
            const W::Decision r = W::decide(t, id, W::bits(wall(x, y - 1), wall(x - 1, y), wall(x + 1, y), wall(x, y + 1)), 9, x, y, 7);
            W::count(c, r.act);
            const int now = r.act == W::Act::Swap ? r.id : id;
            out[static_cast<size_t>(y)][static_cast<size_t>(x)] = now == 1053 ? 'r' : now == 1049 ? '|' : now == 1050 ? '-' : now == 6252 ? 'D' : now == 1051 ? 'o' : '?';
        }
    // the top left corner has east and south only: the pole (o); the bottom right closes north and west: the corner (r)
    CHECK(out[0] == "o-----", "top row: " + out[0]);
    CHECK(out[1] == "|....|", "middle row: " + out[1]);
    CHECK(out[2] == "|-D--r", "bottom row: " + out[2]);
    CHECK(c.walls == 13 && c.doors == 1 && c.doorsOff == 0 && c.swapped == 5 && c.kept == 8, "counts: " + W::summary(c, false));

    // texts
    CHECK(W::summary(c, false) == "5 of 13 wall pieces swapped, 1 doors kept.", W::summary(c, false));
    W::Counts e;
    e.walls = 4;
    e.swapped = 1;
    e.doors = 2;
    e.doorsOff = 1;
    e.noPiece = 1;
    CHECK(W::summary(e, true) == "1 de 4 peças de parede trocadas, 2 portas mantidas (1 fora do alinhamento), 1 sem peça no pincel.",
          W::summary(e, true));
    CHECK(std::string(W::menuLabel().pt) == "Corrigir paredes na seleção", "label");

    if (fails) {
        std::printf("wallfix core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("wallfix core: all checks passed\n");
    return 0;
}
