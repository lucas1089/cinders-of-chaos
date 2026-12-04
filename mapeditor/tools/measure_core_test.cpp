// Test of the measuring ruler of the map editor: cindersmeasure.h (patch 0085) with cindersreach.h (patch 0061) and
// cinderstilecore.h (patch 0040). Straight distances, the floor delta, the box round A and B, the walk with and
// without diagonal steps round walls, no walk, the line in English and pt-BR. Run from the repository root.

#include "cindersmeasure.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace M = cinders_measure;
namespace R = cinders_reach;

// rows of '.' walkable, '#' blocked, 'L' a link
static R::Grid gridOf(const std::vector<std::string> &rows)
{
    R::Grid g(static_cast<int>(rows[0].size()), static_cast<int>(rows.size()));
    for (size_t y = 0; y < rows.size(); ++y)
        for (size_t x = 0; x < rows[y].size(); ++x)
            g.set(static_cast<int>(x), static_cast<int>(y), rows[y][x] == '#' ? R::Blocked : rows[y][x] == 'L' ? R::Link : R::Walkable);
    return g;
}

int main()
{
    CHECK(M::chebyshev(0, 0, 3, -7) == 7 && M::manhattan(0, 0, 3, -7) == 10, "straight distances");
    CHECK(M::chebyshev(5, 5, 5, 5) == 0, "the same tile");

    // the box
    M::Box b = M::boxFor(100, 100, 110, 90, 5, 512);
    CHECK(b.x0 == 95 && b.y0 == 85 && b.x1 == 115 && b.y1 == 105 && !b.cut, "box with the margin");
    b = M::boxFor(2, 3, 4, 5, 10, 512);
    CHECK(b.x0 == 0 && b.y0 == 0 && b.x1 == 14, "box clamped at 0");
    b = M::boxFor(65530, 10, 65535, 10, 10, 512);
    CHECK(b.x1 == 65535, "box clamped at 65535");
    b = M::boxFor(0, 0, 2000, 10, 8, 300);
    CHECK(b.cut && b.width() == 300 && b.x0 == 850 && b.height() == 19, "a long box is cut round the middle: " + std::to_string(b.x0));
    b = M::boxFor(65000, 0, 65535, 0, 8, 100);
    CHECK(b.cut && b.x0 == 65217 && b.x1 == 65316 && b.width() == 100, "a cut box round the middle near the map edge");

    b = M::boxFor(65535, 5, 65535, 5, 600, 512);
    CHECK(b.cut && b.x1 == 65535 && b.x0 == 65024, "a cut box at the map edge stays in the map");

    // walks
    const R::Grid open = gridOf({".....", ".....", ".....", ".....", "....."});
    M::Box ob{10, 20, 14, 24, false};
    M::Result r = M::measure(open, ob, 10, 20, 7, 14, 24, 7);
    CHECK(r.steps == 4 && r.straightSteps == 8 && r.path.size() == 5, "an open floor: the diagonal walk");
    CHECK(r.path.front().x == 10 && r.path.front().y == 20 && r.path.back().x == 14 && r.path.back().y == 24, "the path in map positions");
    bool joined = true;
    for (size_t i = 1; i < r.path.size(); ++i) joined = joined && M::chebyshev(r.path[i - 1].x, r.path[i - 1].y, r.path[i].x, r.path[i].y) == 1;
    CHECK(joined, "each step moves one tile");

    // a wall with one door: the walk goes round
    const R::Grid wall = gridOf({"...#...", "...#...", "...#...", ".......", "...#..."});
    M::Box wb{0, 0, 6, 4, false};
    r = M::measure(wall, wb, 0, 0, 7, 6, 0, 7);
    CHECK(r.chebyshev == 6 && r.steps == 6 && r.straightSteps == 12, "round the wall: " + std::to_string(r.steps) + " / " + std::to_string(r.straightSteps));
    // a diagonal step may cut the corner between two blocked tiles
    const R::Grid corner = gridOf({".#", "#."});
    M::Box cb{0, 0, 1, 1, false};
    r = M::measure(corner, cb, 0, 0, 7, 1, 1, 7);
    CHECK(r.steps == 1 && r.straightSteps == -1, "a diagonal step past two blocked corners");
    // no walk
    const R::Grid cut = gridOf({"..#..", "..#..", "..#.."});
    M::Box kb{0, 0, 4, 2, false};
    r = M::measure(cut, kb, 0, 1, 7, 4, 1, 7);
    CHECK(r.steps == -1 && r.straightSteps == -1 && r.path.empty(), "no walk past a full wall");
    r = M::measure(cut, kb, 2, 1, 7, 4, 1, 7);
    CHECK(r.steps == -1, "a start on a blocked tile");
    // a link is walkable
    const R::Grid link = gridOf({".L."});
    r = M::measure(link, M::Box{0, 0, 2, 0, false}, 0, 0, 7, 2, 0, 7);
    CHECK(r.steps == 2, "stairs and teleports can be walked over");
    // the same tile
    r = M::measure(open, ob, 12, 22, 7, 12, 22, 7);
    CHECK(r.steps == 0 && r.path.size() == 1, "zero steps");
    // floors
    r = M::measure(open, ob, 10, 20, 7, 13, 21, 5);
    CHECK(r.dz == -2 && r.steps == -1 && r.chebyshev == 3 && r.manhattan == 4, "another floor: no walk");
    CHECK(M::line(r, false) == "Chebyshev 3, Manhattan 4, no walk between floors, 2 floors up", "line up: " + M::line(r, false));
    CHECK(M::line(r, true) == "Chebyshev 3, Manhattan 4, sem caminhada entre andares, 2 andares acima", "linha: " + M::line(r, true));
    r = M::measure(open, ob, 10, 20, 7, 10, 20, 8);
    CHECK(M::line(r, false).find("1 floor down") != std::string::npos, "one floor down");

    r = M::measure(wall, wb, 0, 0, 7, 6, 0, 7);
    CHECK(M::line(r, false) == "Chebyshev 6, Manhattan 6, walk 6 steps (12 straight), same floor", "line: " + M::line(r, false));
    CHECK(M::line(r, true) == "Chebyshev 6, Manhattan 6, a pé 6 passos (12 retos), mesmo andar", "linha: " + M::line(r, true));
    r = M::measure(cut, kb, 0, 1, 7, 4, 1, 7);
    CHECK(M::line(r, false) == "Chebyshev 4, Manhattan 4, no walk, same floor", "no walk line");
    r = M::measure(corner, cb, 0, 0, 7, 1, 1, 7);
    CHECK(M::line(r, false) == "Chebyshev 1, Manhattan 2, walk 1 steps (no straight walk), same floor", "no straight walk line: " + M::line(r, false));
    M::Box cutBox = ob;
    cutBox.cut = true;
    r = M::measure(open, cutBox, 10, 20, 7, 14, 24, 7);
    CHECK(M::line(r, false).find("cut box") != std::string::npos, "a cut box is named");

    // a large open grid stays cheap
    R::Grid big(512, 512, R::Walkable);
    r = M::measure(big, M::Box{0, 0, 511, 511, false}, 0, 0, 7, 511, 300, 7);
    CHECK(r.steps == 511 && r.straightSteps == 811, "large grid");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("measure core: all checks pass\n");
    return 0;
}
