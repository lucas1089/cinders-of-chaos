// Test of the paste borders core of the map editor (O938, patch 0232): editor/core/cinderspasteborder.h.
// Build: cut the header out of mapeditor/patches/0232-paste-border-core.patch into a folder D (the awk line of
// ci.yml), then g++ -std=c++17 -Wall -Wextra -Werror -I D mapeditor/tools/pasteborder_core_test.cpp
#include "cinderspasteborder.h"

#include <cstdio>
#include <set>
#include <string>
#include <vector>

namespace P = cinders_pasteborder;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

int main()
{
    // a 3 x 2 paste with one tile on the floor below and a repeated offset
    std::vector<P::ClipTile> clip = {{0, 0, 0}, {1, 0, 0}, {2, 0, 0}, {0, 1, 0}, {1, 1, 0}, {2, 1, 0}, {1, 1, 1}, {0, 0, 0}};
    const std::vector<P::Pos> on = P::pasted(clip, 100, 200);
    CHECK(on.size() == 6, "six tiles on the floor shown");
    CHECK(on.front() == (P::Pos{100, 200}) && on.back() == (P::Pos{102, 201}), "sorted by y then x");

    // the box and one ring: 5 x 4
    std::vector<P::Pos> r = P::ring(on);
    CHECK(r.size() == 20, "5 x 4 = 20, got " + std::to_string(r.size()));
    std::set<std::pair<int, int>> seen;
    for (const P::Pos &p : r) {
        CHECK(p.x >= 99 && p.x <= 103 && p.y >= 199 && p.y <= 202, "inside the ring");
        CHECK(seen.insert({p.x, p.y}).second, "each once");
    }
    for (size_t i = 1; i < r.size(); ++i) CHECK(r[i - 1] < r[i], "sorted");
    CHECK(P::ring(on, 0).size() == 6, "no margin: the tiles only");
    CHECK(P::ring(on, 2).size() == 7 * 6, "two rings: 7 x 6");
    CHECK(P::ring(on, 99).size() == 19 * 18, "the margin is clamped to 8");

    // an L shape: the ring follows the shape, not the box
    const std::vector<P::Pos> l = {{10, 10}, {10, 11}, {10, 12}, {11, 12}, {12, 12}};
    r = P::ring(l);
    bool corner = false;
    for (const P::Pos &p : r) corner = corner || (p.x == 12 && p.y == 10);
    CHECK(!corner, "the far corner of an L is not in the ring");
    CHECK(r.size() == 21, "L ring: " + std::to_string(r.size()));

    // map edges
    r = P::ring({{0, 0}}, 1, 50, 50);
    CHECK(r.size() == 4, "corner of the map: four tiles");
    r = P::ring({{49, 49}}, 1, 50, 50);
    CHECK(r.size() == 4 && r.back() == (P::Pos{49, 49}), "the far corner");
    r = P::ring({{65535, 3}});
    CHECK(r.size() == 6, "the limit of positions with no map size");
    CHECK(P::ring({}).empty(), "nothing pasted");

    // visible area
    P::Visible v = P::visible(120, 90, 40, 10, 100, 100);
    CHECK(v.ok && v.box.x0 == 40 && v.box.y0 == 10 && v.box.x1 == 99 && v.box.y1 == 90, "corners in any order, clamped");
    CHECK(v.box.tiles() == 60 * 81, "tiles of the box");
    v = P::visible(-5, -5, 3, 3, 100, 100);
    CHECK(v.ok && v.box.x0 == 0 && v.box.tiles() == 16, "clamped at 0");
    v = P::visible(0, 0, 999, 999, 2000, 2000);
    CHECK(!v.ok && v.tooBig, "a million tiles refused");
    v = P::visible(0, 0, 499, 499, 2000, 2000);
    CHECK(v.ok && !v.tooBig, "500 x 500 is the limit");
    v = P::visible(200, 200, 300, 300, 100, 100);
    CHECK(!v.ok && !v.tooBig && v.box.tiles() == 0, "outside the map");

    // words
    CHECK(P::word("onPaste", false) == "Borderize on paste" && P::word("onPaste", true) == "Bordas ao colar", "menu words");
    CHECK(P::word("tooBig", true).find("aproxime") != std::string::npos, "too big, pt-BR");
    CHECK(P::status("paste", 20, 7, false) == "Pasted: borders laid again on 20 tiles (the box and a ring), floor 7.", P::status("paste", 20, 7, false));
    CHECK(P::status("visible", 300, 6, true) == "Bordas na área visível: 300 pisos, andar 6.", P::status("visible", 300, 6, true));
    CHECK(P::word("other", true) == "other", "unknown");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("paste border core: ok\n");
    return 0;
}
