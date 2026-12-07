// Test of the brush magic wand of the map editor: cinderswandarea.h (patch 0191, O913). The key of a tile (wall brush,
// else ground brush, else ground id), a wall line followed through its door, a ground area closed by walls, the Area %
// steps and Alt + wheel, the nearest share kept by walk distance, Ctrl add and remove, the window cap, and the texts in
// English and pt-BR. Run from the repository root.

#include "cinderswandarea.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <utility>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace A = cinders_wandarea;

// a map drawn as text: '.' grass (ground brush 0), ',' sand (ground brush 1), '#' stone wall (wall brush 0) on grass,
// 'D' a door of the stone wall, 'w' wood wall (wall brush 1), '?' ground id 77 of no brush, ' ' nothing
struct Grid {
    std::vector<std::string> rows;
    A::Cell operator()(int x, int y) const
    {
        A::Cell c;
        if (y < 0 || y >= int(rows.size()) || x < 0 || x >= int(rows[size_t(y)].size())) return c;
        switch (rows[size_t(y)][size_t(x)]) {
        case '.': c.groundBrush = 0; c.ground = 100; break;
        case ',': c.groundBrush = 1; c.ground = 200; break;
        case '#': case 'D': c.groundBrush = 0; c.ground = 100; c.wallBrush = 0; break;
        case 'w': c.groundBrush = 0; c.ground = 100; c.wallBrush = 1; break;
        case '?': c.ground = 77; break;
        default: break;
        }
        return c;
    }
};

static bool has(const std::vector<std::pair<int, int>> &v, int x, int y)
{
    for (const auto &p : v)
        if (p.first == x && p.second == y) return true;
    return false;
}

int main()
{
    // keys
    {
        A::Cell c;
        CHECK(A::keyOf(c).kind == A::Kind::None, "empty key");
        c.ground = 5;
        CHECK(A::keyOf(c).kind == A::Kind::GroundId && A::keyOf(c).value == 5, "ground id key");
        c.groundBrush = 3;
        CHECK(A::keyOf(c).kind == A::Kind::Ground && A::keyOf(c).value == 3, "ground brush key");
        c.wallBrush = 2;
        CHECK(A::keyOf(c).kind == A::Kind::Wall && A::keyOf(c).value == 2, "wall wins");
    }
    // area steps
    CHECK(A::clampArea(25) == 25 && A::clampArea(60) == 50 && A::clampArea(70) == 75 && A::clampArea(0) == 25 && A::clampArea(400) == 100,
          "clamp area");
    CHECK(A::stepArea(100, 1) == 100 && A::stepArea(100, -1) == 75 && A::stepArea(25, -3) == 25 && A::stepArea(50, 2) == 75, "Alt wheel steps");
    CHECK(A::keepCount(10, 25) == 3 && A::keepCount(10, 50) == 5 && A::keepCount(1, 25) == 1 && A::keepCount(0, 50) == 0 &&
              A::keepCount(4, 75) == 3,
          "keep count");

    const Grid g{{
        "#######....",
        "#.....#....",
        "#.,,..D....",
        "#.....#....",
        "#######www.",
        "........?..",
    }};
    // the wall line round the room, through its door, not into the wood wall
    {
        const A::Result r = A::select(0, 0, g);
        CHECK(r.ok() && r.key.kind == A::Kind::Wall && r.key.value == 0, "wall key");
        CHECK(r.tiles.size() == 20 && r.region == 20, "wall ring of 20 with the door: " + std::to_string(r.tiles.size()));
        CHECK(has(r.tiles, 6, 2), "the door is on the line");
        CHECK(!has(r.tiles, 7, 4), "the wood wall is another brush");
        CHECK(r.tiles.front() == std::make_pair(0, 0) && r.tiles.back() == std::make_pair(6, 4), "row order");
    }
    // the floor inside the room: closed by its walls, sand is another brush
    {
        const A::Result r = A::select(1, 1, g);
        CHECK(r.key.kind == A::Kind::Ground && r.key.value == 0, "grass key");
        CHECK(r.tiles.size() == 13, "room floor of 13 grass: " + std::to_string(r.tiles.size()));
        CHECK(!has(r.tiles, 7, 1) && !has(r.tiles, 2, 2), "walls close the room, sand stays out");
        A::Options o;
        o.wallsStopGround = false;
        const A::Result open = A::select(1, 1, g, o);
        CHECK(open.tiles.size() > 13 && has(open.tiles, 0, 0) && has(open.tiles, 10, 0), "walls off: the grass under the walls joins");
    }
    // sand
    {
        const A::Result r = A::select(3, 2, g);
        CHECK(r.key.kind == A::Kind::Ground && r.key.value == 1 && r.tiles.size() == 2, "sand pair");
    }
    // a ground id of no brush
    {
        const A::Result r = A::select(8, 5, g);
        CHECK(r.key.kind == A::Kind::GroundId && r.key.value == 77 && r.tiles.size() == 1, "raw ground id");
    }
    // nothing
    {
        const Grid e{{"   "}};
        const A::Result r = A::select(1, 0, e);
        CHECK(!r.ok() && r.error == "no key", "empty tile");
        CHECK(A::whyText(r.error, false) == "the tile has no wall and no ground", "why EN");
        CHECK(A::whyText(r.error, true) == "o piso n\xC3\xA3o tem parede nem ch\xC3\xA3o", "why pt");
    }
    // Area %: the nearest share by walk distance along a straight corridor
    {
        const Grid line{{"..........", "##########"}};
        A::Options o;
        o.areaPercent = 50;
        const A::Result r = A::select(0, 0, line, o);
        CHECK(r.region == 10 && r.tiles.size() == 5, "half of 10");
        for (int x = 0; x < 5; ++x) CHECK(has(r.tiles, x, 0), "nearest tile " + std::to_string(x));
        CHECK(!has(r.tiles, 5, 0), "farther half out");
        o.areaPercent = 25;
        const A::Result q = A::select(5, 0, line, o);
        CHECK(q.tiles.size() == 3 && has(q.tiles, 5, 0) && has(q.tiles, 4, 0) && has(q.tiles, 6, 0), "a quarter round the click");
        o.areaPercent = 75;
        CHECK(A::select(9, 1, line, o).tiles.size() == 8, "75% of the wall");
    }
    // Area % in an open field: the kept tiles are the walk distance ring order
    {
        const Grid field{{".......", ".......", ".......", ".......", "......."}};
        A::Options o;
        o.areaPercent = 25;
        const A::Result r = A::select(3, 2, field, o);
        CHECK(r.region == 35 && r.tiles.size() == 9, "9 of 35");
        int far = 0;
        for (const auto &p : r.tiles) far = std::max(far, std::abs(p.first - 3) + std::abs(p.second - 2));
        CHECK(far <= 2, "a quarter stays within 2 steps");
    }
    // Ctrl add and remove
    {
        CHECK(A::modeOf(false, true) == A::Mode::Replace && A::modeOf(true, true) == A::Mode::Remove && A::modeOf(true, false) == A::Mode::Add,
              "modes");
        const std::vector<std::pair<int, int>> sel{{1, 1}, {2, 1}, {3, 1}};
        const std::vector<std::pair<int, int>> found{{3, 1}, {4, 1}, {4, 1}};
        CHECK(A::combine(sel, found, A::Mode::Replace).size() == 2, "replace keeps the found, once each");
        const auto add = A::combine(sel, found, A::Mode::Add);
        CHECK(add.size() == 4 && has(add, 4, 1) && has(add, 1, 1), "add");
        const auto rem = A::combine(sel, found, A::Mode::Remove);
        CHECK(rem.size() == 2 && !has(rem, 3, 1), "remove");
    }
    // the window cap
    {
        auto plain = [](int, int) {
            A::Cell c;
            c.groundBrush = 0;
            c.ground = 1;
            return c;
        };
        A::Options o;
        o.areaPercent = 25;
        const A::Result r = A::select(30000, 30000, plain, o);
        CHECK(r.capped && r.region <= A::kMaxTiles && r.tiles.size() == A::keepCount(r.region, 25), "cap on an endless field");
    }
    // texts
    {
        A::Result r;
        r.key = {A::Kind::Wall, 0};
        r.tiles.assign(12, {0, 0});
        r.region = 24;
        r.areaPercent = 50;
        CHECK(A::summary(r, 1234, A::Mode::Add, "stone wall", false) == "1,234 tiles selected (wall stone wall: 12 of 24, 50%, added).",
              "summary EN: " + A::summary(r, 1234, A::Mode::Add, "stone wall", false));
        CHECK(A::summary(r, 1, A::Mode::Remove, "stone wall", true) == "1 piso selecionado (parede stone wall: 12 de 24, 50%, tirados).",
              "summary pt: " + A::summary(r, 1, A::Mode::Remove, "stone wall", true));
        r.key = {A::Kind::Ground, 0};
        r.capped = true;
        CHECK(A::summary(r, 12, A::Mode::Replace, "grass", false) == "12 tiles selected (ground grass: 12 of 24, 50%, limit reached).", "capped EN");
        CHECK(A::areaText(60, false) == "Area %: 50%" && A::areaText(75, true) == "\xC3\x81rea %: 75%", "area text");
        CHECK(std::string(A::menuLabel().pt) == "Varinha m\xC3\xA1gica (pincel de parede ou ch\xC3\xA3o)", "menu pt");
        CHECK(A::groupNumber(1234567) == "1,234,567" && A::groupNumber(12) == "12", "group number");
    }
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("wandarea core: all checks passed\n");
    return 0;
}
