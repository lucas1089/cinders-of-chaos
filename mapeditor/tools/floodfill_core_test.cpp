// Test of "Fill enclosed area (Preencher área fechada)" of the map editor: cindersfloodfill.h (patch 0093). A room
// closed by walls, another ground as a border, an open room that leaks, an empty area, a blocked start, the size cap,
// the window edge and the map edge, steps only north, south, east and west, the row by row order and the texts. Run
// from the repository root.

#include "cindersfloodfill.h"

#include <cstdio>
#include <map>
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

namespace F = cinders_floodfill;

// a small map from rows of text at (ox, oy): '.' ground 100, ',' ground 200, '#' a wall on ground 100, ' ' no ground;
// outside the rows, ground 100 everywhere
struct Map {
    int ox, oy;
    std::vector<std::string> rows;
    F::Cell operator()(int x, int y) const
    {
        F::Cell c;
        c.ground = 100;
        const int rx = x - ox, ry = y - oy;
        if (ry < 0 || ry >= static_cast<int>(rows.size()) || rx < 0 || rx >= static_cast<int>(rows[static_cast<size_t>(ry)].size()))
            return c;
        const char ch = rows[static_cast<size_t>(ry)][static_cast<size_t>(rx)];
        if (ch == ',') c.ground = 200;
        if (ch == ' ') c.ground = 0;
        if (ch == '#') c.block = true;
        return c;
    }
};

int main()
{
    const Map room{1000, 1000, {"#######", "#.....#", "#..#..#", "#.....#", "#######"}};
    F::Result r = F::region(1001, 1001, room);
    CHECK(r.ok() && r.tiles.size() == 14 && r.ground == 100, "a closed room: " + std::to_string(r.tiles.size()));
    CHECK(r.x0 == 1001 && r.x1 == 1005 && r.y0 == 1001 && r.y1 == 1003, "its box");
    CHECK(r.tiles.front() == std::make_pair(1001, 1001) && r.tiles.back() == std::make_pair(1005, 1003), "row by row");
    bool sorted = true;
    for (size_t i = 1; i < r.tiles.size(); ++i)
        if (r.tiles[i - 1].second > r.tiles[i].second
            || (r.tiles[i - 1].second == r.tiles[i].second && r.tiles[i - 1].first >= r.tiles[i].first))
            sorted = false;
    CHECK(sorted, "sorted rows, no repeat");
    CHECK(F::region(1004, 1003, room).tiles == r.tiles, "the same region from another start");

    // a diagonal gap does not leak: steps are north, south, east, west only
    const Map diag{0, 0, {"####", "#..#", "##.#", "#.##", "####"}};
    // inside: (1,1) (2,1) (2,2); (1,3) is apart, reached only on a diagonal
    r = F::region(1, 1, diag);
    CHECK(r.ok() && r.tiles.size() == 3, "no diagonal step");
    // the map edge: a room with no wall at x 0 is open there
    const Map edge{0, 0, {"####", "...#", "...#", "####"}};
    r = F::region(1, 1, edge);
    CHECK(r.why == F::Why::Leak && r.tiles.size() == 6, "a region at the map edge is open");
    const Map diag2{10, 10, {"####", "#..#", "##.#", "#.##", "####"}};
    r = F::region(11, 11, diag2);
    CHECK(r.ok() && r.tiles.size() == 3, "three tiles, the diagonal one apart: " + std::to_string(r.tiles.size()));

    // another ground closes the area as a wall does
    const Map patch{500, 500, {",,,,,", ",...,", ",...,", ",,,,,"}};
    r = F::region(502, 502, patch);
    CHECK(r.ok() && r.tiles.size() == 6 && r.ground == 100, "closed by another ground");
    r = F::region(500, 500, patch);
    CHECK(r.ok() && r.tiles.size() == 14 && r.ground == 200, "the ring of the other ground");

    // an open room leaks; the tiles reached stay for a preview
    const Map open{2000, 2000, {"#######", "#.....#", "#......", "#######"}};
    r = F::region(2001, 2001, open);
    CHECK(!r.ok() && r.why == F::Why::Leak && !r.tiles.empty(), "an open room leaks");
    CHECK(F::whyText(r.why, false) == "the area is open: it leaks" && F::whyText(r.why, true) == "a área não é fechada: vaza", "leak text");

    // empty tiles (no ground) are a region of their own
    const Map hole{3000, 3000, {"#####", "#   #", "#   #", "#####"}};
    r = F::region(3002, 3001, hole);
    CHECK(r.ok() && r.ground == 0 && r.tiles.size() == 6, "an empty area");

    // a blocked start
    r = F::region(1000, 1000, room);
    CHECK(r.why == F::Why::Blocked && r.tiles.empty() && !r.ok(), "a wall is refused");
    CHECK(F::region(-1, 5, room).why == F::Why::NoMap && F::region(70000, 5, room).why == F::Why::NoMap, "off the map");

    // a big closed room is too big for a small cap, open for a small window
    std::vector<std::string> big(102, std::string(102, '.'));
    big.front() = big.back() = std::string(102, '#');
    for (std::string &row : big) row.front() = row.back() = '#';
    const Map bigRoom{5000, 5000, big};
    r = F::region(5050, 5050, bigRoom);
    CHECK(r.ok() && r.tiles.size() == 10000, "100 x 100 inside the window");
    r = F::region(5050, 5050, bigRoom, F::kMaxSide, 5000);
    CHECK(r.why == F::Why::TooBig, "over the cap");
    CHECK(F::whyText(F::Why::TooBig, false).find("65536") != std::string::npos, "the cap in the text");
    r = F::region(5050, 5050, bigRoom, 64);
    CHECK(r.why == F::Why::Leak, "a room wider than the window is open");
    // the open map round a start leaks at the window
    const Map plain{0, 0, {}};
    r = F::region(30000, 30000, plain);
    CHECK(r.why == F::Why::Leak && !r.tiles.empty(), "plain ground leaks");

    // texts
    CHECK(F::summary(42, "grass", false, false) == "Filled 42 tiles with grass.", F::summary(42, "grass", false, false));
    CHECK(F::summary(42, "grass", false, true) == "42 tiles preenchidos com grass.", "pt fill");
    CHECK(F::summary(7, "", true, false) == "7 tiles selected." && F::summary(7, "", true, true) == "7 tiles selecionados.", "select");
    CHECK(std::string(F::menuLabel().pt) == "Preencher área fechada", "label");

    if (fails) {
        std::printf("floodfill core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("floodfill core: all checks passed\n");
    return 0;
}
