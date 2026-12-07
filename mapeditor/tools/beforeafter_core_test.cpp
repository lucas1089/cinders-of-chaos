// Test of the Before / After split view of the map editor: cindersbeforeafter.h (patch 0193, O913) with
// cindersmapdiff.h (0077), cinderstilecore.h and cindersjson.h (0040). The box held to its side limit round the middle,
// a snapshot of a box, which later boxes it answers for, the tiles changed inside the box only (by the map compare),
// the comparison line dragged and scrolled, and the texts in English and pt-BR. Run from the repository root.

#include "cindersbeforeafter.h"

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

namespace B = cinders_beforeafter;
namespace D = cinders_mapdiff;

static D::TileRec rec(int x, int y, int z, int ground, std::vector<int> items = {})
{
    D::TileRec t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.ground = ground;
    t.items = std::move(items);
    return t;
}

int main()
{
    // the box
    {
        bool clipped = true;
        const B::Box b = B::fit(110, 220, 100, 200, 7, &clipped);
        CHECK(b.x0 == 100 && b.x1 == 110 && b.y0 == 200 && b.y1 == 220 && b.w() == 11 && b.h() == 21 && !clipped, "corners in any order");
        const B::Box big = B::fit(1000, 1000, 1999, 1100, 7, &clipped);
        CHECK(clipped && big.w() == B::kMaxSide && big.h() == 101, "the wide side cut to the limit");
        CHECK(big.x0 == 1499 - B::kMaxSide / 2 && big.x0 <= 1499 && big.x1 >= 1499, "cut round the middle");
        const B::Box edge = B::fit(-5, -5, 400, 3, 20, &clipped);
        CHECK(edge.x0 == 120 && edge.y0 == 0 && edge.z == 15 && edge.w() == B::kMaxSide, "held to the map, then cut round x 200");
        CHECK(B::Box{}.valid() == false && b.valid(), "valid");
    }
    // snapshot, cover and the count
    {
        const B::Box box = B::fit(10, 10, 14, 12, 7);
        std::vector<D::TileRec> old;
        for (int y = 9; y <= 13; ++y)
            for (int x = 9; x <= 15; ++x) old.push_back(rec(x, y, 7, 100));
        old.push_back(rec(12, 11, 6, 100)); // another floor
        const B::Snapshot s = B::take(B::Source::Snapshot, box, old, "14:05");
        CHECK(s.ready && s.tiles.size() == 15, "only the box is kept: " + std::to_string(s.tiles.size()));
        CHECK(s.tiles.front().x == 10 && s.tiles.front().y == 10 && s.tiles.back().x == 14 && s.tiles.back().y == 12, "sorted");
        CHECK(B::covers(s, B::fit(11, 11, 13, 12, 7)), "a smaller box inside");
        CHECK(!B::covers(s, B::fit(11, 11, 15, 12, 7)) && !B::covers(s, B::fit(11, 11, 12, 12, 6)), "a box out of it or on another floor");

        std::vector<D::TileRec> now = old;
        for (D::TileRec &t : now) {
            if (t.z == 7 && t.x == 11 && t.y == 11) t.ground = 200;                 // ground changed
            if (t.z == 7 && t.x == 12 && t.y == 10) t.items = {5};                  // item added
            if (t.z == 7 && t.x == 15 && t.y == 11) t.ground = 300;                 // outside the box
        }
        const B::Count c = B::changedTiles(s, now, box);
        CHECK(c.changed == 2, "2 tiles changed in the box: " + std::to_string(c.changed));
        CHECK(c.kinds[D::bitIndex(D::Ground)] == 1 && c.kinds[D::bitIndex(D::Items)] == 1, "kinds");
        // a tile gone and a tile new
        std::vector<D::TileRec> gone;
        for (const D::TileRec &t : now)
            if (!(t.z == 7 && t.x == 14 && t.y == 12)) gone.push_back(t);
        CHECK(B::changedTiles(s, gone, box).changed == 3, "a removed tile counts");
        const B::Box inner = B::fit(10, 10, 10, 10, 7);
        CHECK(B::changedTiles(s, now, inner).changed == 0, "a box with no change");
        CHECK(B::infoLine(box, c.changed, false) == "5 x 3 tiles, floor 7, 2 tiles changed", "info EN: " + B::infoLine(box, c.changed, false));
        CHECK(B::infoLine(inner, 1, true) == "1 x 1 pisos, andar 7, 1 piso mudou", "info pt: " + B::infoLine(inner, 1, true));
        CHECK(B::sourceText(s, false) == "snapshot 14:05" && B::sourceText(s, true) == "foto 14:05", "source of a snapshot");
        const B::Snapshot disk = B::take(B::Source::Disk, box, old);
        CHECK(B::sourceText(disk, false) == "Map file on disk" && B::sourceText(B::Snapshot{}, true) == "sem antes", "source of the disk");
        CHECK(B::coverText(s, false) == "the snapshot covers 10,10 - 14,12 (floor 7): take a new one for this area", "cover EN");
        CHECK(B::coverText(s, true) == "a foto cobre 10,10 - 14,12 (andar 7): tire outra para esta \xC3\xA1rea", "cover pt");
    }
    // the line
    {
        B::Split sp;
        CHECK(sp.pixel(800) == 400 && sp.column(10) == 5, "middle by default");
        sp.dragTo(200, 800);
        CHECK(sp.pos == 0.25 && sp.pixel(800) == 200, "drag");
        sp.dragTo(-50, 800);
        CHECK(sp.pos == 0.0 && sp.column(10) == 0, "held at the left");
        sp.dragTo(900, 800);
        CHECK(sp.pos == 1.0 && sp.column(10) == 9, "held at the right");
        sp.scroll(-2);
        CHECK(sp.pixel(1000) == 900, "two wheel steps left");
        sp.scroll(10);
        CHECK(sp.pos == 1.0, "wheel held");
        sp.dragTo(10, 0);
        CHECK(sp.pos == 1.0, "no width: no move");
    }
    // labels
    CHECK(std::string(B::beforeLabel().en) == "BEFORE" && std::string(B::afterLabel().pt) == "DEPOIS" &&
              std::string(B::menuLabel().pt) == "Antes / Depois",
          "labels");
    CHECK(B::clippedText(false) == "the area was cut to 160 tiles a side round its middle", "clipped EN");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("beforeafter core: all checks passed\n");
    return 0;
}
