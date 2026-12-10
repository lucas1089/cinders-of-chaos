// Test of the smart auto border core of the map editor: cinderssmartborder.h (with cinderstilecore.h and
// cindersjson.h). Synthetic ground tables and grids only.

#include "cinderssmartborder.h"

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

namespace T = cinders_tile;
namespace S = cinders_smartborder;

// grounds: 0 earth (z 100), 1 grass (z 300, border 1xx), 2 sea (z 500, border 2xx), 3 stone floor (z 400, border 3xx),
// 4 ice (z 450, border 4xx), 5 sand (z 200, border 5xx)
static T::GroundTable table()
{
    T::GroundTable t;
    auto add = [&](const char *name, int z, int id, int base) {
        T::GroundDef g;
        g.name = name;
        g.zorder = z;
        g.ids = {{id, 1}};
        if (base > 0) {
            g.border = std::to_string(base);
            for (int s = 1; s <= 12; ++s) g.slots[static_cast<size_t>(s)] = base + s;
        }
        t.grounds.push_back(g);
    };
    add("cinders earth", 100, 103, 0);
    add("cinders thick lush grass", 300, 4526, 100);
    add("sea", 500, 4608, 200);
    add("stone floor", 400, 431, 300);
    add("ice", 450, 671, 400);
    add("sand", 200, 231, 500);
    return t;
}

static S::Input grid(int w, int h, int fill)
{
    S::Input in;
    in.w = w;
    in.h = h;
    in.cells.assign(static_cast<size_t>(w * h), fill);
    return in;
}

static void set(S::Input &in, int x0, int y0, int x1, int y1, int g)
{
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) in.cells[static_cast<size_t>(y * in.w + x)] = g;
}

static bool hasPiece(const S::Result &r, int x, int y, int lo, int hi)
{
    for (int id : r.borders[static_cast<size_t>(y * r.w + x)])
        if (id > lo && id <= hi) return true;
    return false;
}

int main()
{
    const T::GroundTable t = table();

    // kinds by words
    CHECK(S::kindOfName("cinders thick lush grass") == S::Kind::Natural, "grass natural");
    CHECK(S::kindOfName("sea") == S::Kind::Water, "sea water");
    CHECK(S::kindOfName("Swamp Water (deep)") == S::Kind::Water, "swamp water");
    CHECK(S::kindOfName("lava") == S::Kind::Water, "lava a liquid");
    CHECK(S::kindOfName("icy earth") == S::Kind::Ice, "icy earth ice");
    CHECK(S::kindOfName("stone floor") == S::Kind::Town, "stone floor town");
    CHECK(S::kindOfName("cobblestone street") == S::Kind::Town, "street town");
    CHECK(S::kindOfName("earth (stone border)") == S::Kind::Natural, "earth with a stone border stays natural");
    CHECK(S::kindOfName("piso de madeira") == S::Kind::Town, "pt-BR floor");
    CHECK(S::kindOfName("seagrass") == S::Kind::Natural, "a word, not a part of one");

    // grass patch on earth: grass blends over earth on the earth ring inside the mask
    {
        S::Input in = grid(9, 9, 0);
        set(in, 3, 3, 5, 5, 1);
        const S::Result r = S::plan(t, in, S::Options());
        CHECK(r.ok(), "plan ok");
        CHECK(hasPiece(r, 4, 2, 100, 112), "north of the grass: a grass piece on earth");
        CHECK(!hasPiece(r, 4, 4, 0, 1000), "nothing on the grass itself");
        CHECK(r.borders[static_cast<size_t>(2 * 9 + 4)].size() == 1, "one piece on a side cell");
        // the north cell gets the "s" piece (higher ground south of it): slot 3
        CHECK(r.borders[static_cast<size_t>(2 * 9 + 4)][0] == 100 + 3, "the south-facing piece");
        CHECK(r.borders[static_cast<size_t>(2 * 9 + 2)][0] == 100 + T::borderSlot("cse"), "outer corner piece");
        CHECK(r.pieces == 16, "12 sides and 4 corners");
        CHECK(r.skippedWater == 0 && r.keptCells == 0, "nothing skipped");
    }
    // inward only: the mask is the grass and one ring; the second ring is outside and gets nothing
    {
        S::Input in = grid(9, 9, 0);
        set(in, 3, 3, 5, 5, 1);
        in.mask.assign(81, 0);
        for (int y = 3; y <= 5; ++y)
            for (int x = 3; x <= 5; ++x) in.mask[static_cast<size_t>(y * 9 + x)] = 1;
        const S::Result r = S::plan(t, in, S::Options());
        CHECK(r.pieces == 0, "no piece outside the mask");
        for (size_t i = 0; i < 81; ++i)
            if (!in.mask[i]) CHECK(r.rewrite[i] == 0, "a cell outside the mask is never rewritten");
    }
    // water: a sea beside grass is skipped, the grass cells beside it keep their border
    {
        S::Input in = grid(8, 6, 1);
        set(in, 0, 0, 7, 1, 2); // sea on the two top rows
        const S::Result r = S::plan(t, in, S::Options());
        CHECK(r.ok(), "plan ok with sea");
        for (int x = 0; x < 8; ++x) {
            CHECK(r.borders[static_cast<size_t>(2 * 8 + x)].empty(), "no sea piece laid on the shore row");
            CHECK(r.rewrite[static_cast<size_t>(2 * 8 + x)] == 0, "the shore row keeps its border");
            CHECK(r.rewrite[static_cast<size_t>(0 * 8 + x)] == 0, "the sea itself is never rewritten");
        }
        CHECK(r.skippedWater > 0, "water pairs counted");
        CHECK(r.keptCells == 16, "two rows touching each other: sea row 1 and shore row 2");
        CHECK(r.rewrite[static_cast<size_t>(4 * 8 + 3)] == 1, "grass away from the sea is rewritten (no piece)");
        // with water allowed, the sea lays its pieces as the plain border rule would
        S::Options o;
        o.skipWater = false;
        const S::Result all = S::plan(t, in, o);
        CHECK(hasPiece(all, 3, 2, 200, 212), "sea border laid when water is not skipped");
        const T::Borderized plain = T::borderize(t, in.cells, in.w, in.h, 1);
        for (size_t i = 0; i < 48; ++i) CHECK(all.borders[i] == plain.borders[i], "same pieces as borderize when nothing is skipped");
    }
    // town floor and ice
    {
        S::Input in = grid(10, 6, 1);
        set(in, 0, 0, 3, 5, 3); // stone floor on the west
        set(in, 7, 0, 9, 5, 4); // ice on the east
        const S::Result r = S::plan(t, in, S::Options());
        CHECK(r.skippedTown > 0 && r.skippedIce > 0, "town and ice counted");
        CHECK(r.borders[static_cast<size_t>(2 * 10 + 4)].empty(), "no floor piece on the grass beside the floor");
        CHECK(r.borders[static_cast<size_t>(2 * 10 + 6)].empty(), "no ice piece beside the ice");
        CHECK(r.rewrite[static_cast<size_t>(2 * 10 + 5)] == 1, "the middle column is rewritten");
        S::Options o;
        o.overrides["stone floor"] = S::Kind::Natural;
        const S::Result ov = S::plan(t, in, o);
        CHECK(hasPiece(ov, 4, 2, 300, 312), "an override makes the floor blend");
    }
    // natural blends of three grounds: sand under grass, earth under both, the order of the pieces by z
    {
        S::Input in = grid(5, 5, 0);
        set(in, 0, 0, 4, 1, 5); // sand north
        set(in, 0, 3, 4, 4, 1); // grass south
        const S::Result r = S::plan(t, in, S::Options());
        const std::vector<int> &mid = r.borders[static_cast<size_t>(2 * 5 + 2)];
        CHECK(mid.size() == 2, "earth row: a sand and a grass piece");
        CHECK(mid.size() == 2 && mid[0] > 500 && mid[1] > 100 && mid[1] <= 112, "lower z order first");
    }
    // fixed cells and bad input
    {
        S::Input in = grid(9, 9, 0);
        set(in, 3, 3, 5, 5, 1);
        in.fixed.assign(81, 0);
        in.fixed[static_cast<size_t>(2 * 9 + 4)] = 1;
        const S::Result r = S::plan(t, in, S::Options());
        CHECK(r.borders[static_cast<size_t>(2 * 9 + 4)].empty() && !r.rewrite[static_cast<size_t>(2 * 9 + 4)], "a fixed cell is left");
        S::Input bad = grid(4, 4, 0);
        bad.cells.pop_back();
        CHECK(!S::plan(t, bad, S::Options()).ok(), "a short grid refused");
        S::Input badMask = grid(4, 4, 0);
        badMask.mask.assign(3, 1);
        CHECK(!S::plan(t, badMask, S::Options()).ok(), "a short mask refused");
    }
    // texts
    {
        S::Result r;
        r.pieces = 3;
        r.cellsRewritten = 2;
        r.keptCells = 1;
        CHECK(S::summary(r, true).find("mantidos") != std::string::npos, "pt-BR summary");
        CHECK(S::summary(r, false).find("3 piece(s) on 2 tile(s)") != std::string::npos, "English summary");
        CHECK(std::string(S::kindName(S::Kind::Town, true)) == "Piso de cidade", "pt-BR kind");
        CHECK(std::string(S::menuLabel().pt) == "Borda automática inteligente...", "pt-BR menu");
    }

    if (fails) {
        std::printf("smart border core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("smart border core: all checks passed\n");
    return 0;
}
