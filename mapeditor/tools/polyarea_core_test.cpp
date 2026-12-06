// Test of "Generate in hunt zone" of the map editor: cinderspolyarea.h (patch 0181, O884). A polygon and a zone become
// the same mask as cindershuntzone's contains(), the size limit clips, the grid holds only cells with mask tiles in
// row order, and the lit count follows the progress by tiles. The walls and borders review: maskRows gives the cave
// script the mask as rows of 0 / 1.

#include "cinderspolyarea.h"

#include <algorithm>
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

namespace P = cinders_polyarea;
namespace Z = cinders_huntzone;

int main()
{
    // a right triangle 0,0 - 10,0 - 0,10: tile centres with i + j + 1 < 10 inside
    std::vector<Z::Pt> tri{{100, 200}, {110, 200}, {100, 210}};
    const P::Mask m = P::fromPolygon(tri, 7);
    CHECK(m.error.empty() && m.w == 10 && m.h == 10 && m.z == 7, "box of the triangle");
    CHECK(m.count == 45, "45 tile centres inside (" + std::to_string(m.count) + ")");
    CHECK(m.at(100, 200) && m.at(108, 200) && !m.at(109, 200) && !m.at(99, 200), "edges by the centre rule");
    {
        const std::vector<std::string> rows = P::maskRows(m);
        int ones = 0;
        for (const std::string &r : rows) ones += static_cast<int>(std::count(r.begin(), r.end(), '1'));
        CHECK(rows.size() == 10 && rows[0] == "1111111110" && rows[9] == "0000000000" && ones == m.count, "the mask as rows");
    }

    Z::Zone zn;
    zn.name = "Ash hunt";
    zn.floors = {7};
    zn.polygon = tri;
    const P::Mask mz = P::fromZone(zn, 7);
    bool same = mz.count == m.count;
    for (int y = 195; y < 215; ++y)
        for (int x = 95; x < 115; ++x) {
            same = same && mz.at(x, y) == Z::contains(zn, x, y, 7);
            same = same && m.at(x, y) == Z::contains(zn, x, y, 7);
        }
    CHECK(same, "polygon and zone masks agree with contains()");
    CHECK(!P::fromZone(zn, 8).error.empty(), "a floor the zone does not hold is refused");

    Z::Zone boxes;
    boxes.floors = {6, 7};
    boxes.boxes.push_back({0, 0, 3, 3, 7});
    boxes.boxes.push_back({10, 0, 11, 1, Z::ANY_FLOOR});
    const P::Mask mb = P::fromZone(boxes, 7);
    CHECK(mb.count == 16 + 4 && mb.w == 12 && mb.h == 4, "two boxes on floor 7");
    CHECK(P::fromZone(boxes, 6).count == 4, "only the any-floor box on 6");

    std::vector<Z::Pt> big{{0, 0}, {500, 0}, {500, 400}, {0, 400}};
    const P::Mask mc = P::fromPolygon(big, 7);
    CHECK(mc.clipped && mc.w == P::kMaxSide && mc.h == P::kMaxSide, "clipped to the generators' limit");
    CHECK(P::summary(mc, true).find("cortada") != std::string::npos, "summary pt-BR says clipped");
    CHECK(!P::fromPolygon({{0, 0}, {5, 0}}, 7).error.empty(), "two corners refused");
    CHECK(!P::fromPolygon({{0, 0}, {5, 0}, {9, 0}}, 7).error.empty(), "flat polygon refused");

    const auto cells = P::grid(m, 4);
    // the triangle in 4x4 cells: row 0 has 3 cells, row 1 two, row 2 one
    CHECK(cells.size() == 6, "six cells with tiles (" + std::to_string(cells.size()) + ")");
    int tiles = 0;
    bool ordered = true;
    for (size_t i = 0; i < cells.size(); ++i) {
        tiles += cells[i].tiles;
        ordered = ordered && cells[i].order == static_cast<int>(i);
        if (i) ordered = ordered && (cells[i].y > cells[i - 1].y || (cells[i].y == cells[i - 1].y && cells[i].x > cells[i - 1].x));
    }
    CHECK(tiles == 45 && ordered, "cells hold every tile in row order");
    CHECK(P::lit(cells, 0) == 0 && P::lit(cells, 1) == 6, "lit at 0 and 1");
    CHECK(P::lit(cells, 16.0 / 45) == 1 && P::lit(cells, 15.0 / 45) == 0, "first cell lit by its 16 tiles");
    int last = 0;
    bool grows = true;
    for (int k = 0; k <= 20; ++k) {
        const int n = P::lit(cells, k / 20.0);
        grows = grows && n >= last;
        last = n;
    }
    CHECK(grows, "lit never goes back");
    CHECK(std::string(P::menuLabel().pt) == "Gerar na zona de caça", "label pt-BR");
    // Generate here's progress from the planner's lines (O884 follow-up)
    {
        P::HereProgress hp;
        CHECK(hp.value > 0.04 && hp.value < 0.06, "the run starts at 0.05");
        hp.take("monsters: Ghoul, Banshee");
        CHECK(hp.value > 0.19 && hp.value < 0.21, "monsters chosen: 0.2");
        hp.take("seed 862 refused: a cut-off pocket");
        const double one = hp.value;
        hp.take("seed 863 refused: a cut-off pocket");
        CHECK(one > 0.2 && hp.value > one && hp.value < 0.85, "each refused seed moves on");
        hp.take("INFO 3 hunt zones");
        CHECK(hp.value > 0.84 && hp.value < 0.86, "QA lines: 0.85");
        hp.take("monsters: again");
        CHECK(hp.value > 0.84, "never backwards");
        hp.take("/tmp/x/out/hunt.otbm");
        CHECK(hp.value > 0.91 && hp.value < 0.93, "a written file: 0.92");
        hp.take("kept seed 863");
        CHECK(hp.value > 0.96 && hp.value < 0.99, "kept seed: 0.97, never 1 before the import");
    }
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("polyarea core: all checks passed\n");
    return 0;
}
