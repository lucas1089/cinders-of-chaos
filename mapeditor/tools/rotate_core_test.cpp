// Test of "Rotate selection (Girar seleção)" of the map editor (O883, patch 0145, editor/core/cindersrotate.h) on
// cindersmirror.h (0065): the turned place of each tile (clockwise, the centre kept), ground and attached items with
// the ticks (a wall piece to its turned slot, a chair along its rotate cycle, a border piece dropped for the re-border
// or turned to its slot), the re-border ring and the re-wall list, a box of unequal sides (the tiles it leaves),
// four quarter turns back to the start, the refusals (a locked tile, another house, off the map) and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersrotate.h"

#include <cstdio>
#include <map>
#include <string>

namespace R = cinders_rotate;
namespace M = cinders_mirror;

static int fails = 0;
#define CHECK(...)                                                                                                     \
    do {                                                                                                               \
        if (!(__VA_ARGS__)) {                                                                                           \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__);                                            \
        }                                                                                                              \
    } while (0)

static M::Tables tables()
{
    M::Tables t;
    M::BorderSet b{};
    for (int i = 1; i < 13; ++i) b[static_cast<size_t>(i)] = 1000 + i; // slot order n e s w cnw cne csw cse dnw dne dse dsw
    t.borders.push_back(b);
    M::WallBrush half;
    half[0] = {4000};
    half[3] = {4003};
    half[6] = {4006}; // horizontal
    half[9] = {4009}; // vertical
    t.walls.push_back(half);
    t.rotate.push_back({{5000, 5001, 5002, 5003}, 0}); // a chair facing n, e, s, w
    return t;
}

static R::Box makeBox(int x0, int y0, int w, int h)
{
    R::Box b;
    b.x0 = x0;
    b.y0 = y0;
    b.w = w;
    b.h = h;
    b.tiles.assign(static_cast<size_t>(w) * h, R::Tile());
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            R::Tile &t = b.tiles[static_cast<size_t>(y) * w + x];
            t.selected = true;
            t.ground = 100 + y * w + x; // each ground names its source tile
        }
    return b;
}

static std::map<std::pair<int, int>, R::Write> byPos(const R::Result &r)
{
    std::map<std::pair<int, int>, R::Write> m;
    for (const R::Write &w : r.writes) m[{w.x, w.y}] = w;
    return m;
}

// lay the writes on a copy of the box (the target tiles inside the box only)
static R::Box applyTo(const R::Box &b, const R::Result &r)
{
    R::Box out = b;
    for (const R::Write &w : r.writes) {
        if (w.x < b.x0 || w.y < b.y0 || w.x >= b.x0 + b.w || w.y >= b.y0 + b.h) continue;
        R::Tile &t = out.tiles[static_cast<size_t>(w.y - b.y0) * b.w + (w.x - b.x0)];
        if (w.setGround) t.ground = w.ground;
        t.items = w.items;
        t.house = w.house;
    }
    return out;
}

int main()
{
    const M::Mirror mir(tables());

    // ---- texts
    CHECK(std::string(R::menuLabel().pt) == "Girar seleção..." && std::string(R::menuLabel().en) == "Rotate selection...");
    CHECK(std::string(R::groundTick().pt) == "Girar o chão também" && std::string(R::itemsTick().en) == "Rotate attached items");
    CHECK(std::string(R::borderTick().pt) == "Refazer bordas depois de girar" && std::string(R::wallTick().pt) == "Refazer paredes depois de girar");
    CHECK(std::string(R::turnLabel(1).pt) == "Girar 90° no sentido horário" && std::string(R::turnLabel(-1).en) == "Rotate 90° counter-clockwise");

    // ---- a 3 x 3 box turned clockwise: the north-west corner goes north-east, items turned
    {
        R::Box b = makeBox(10, 20, 3, 3);
        b.tiles[0].items = {4006};       // a horizontal wall in the north-west corner
        b.tiles[1].items = {5000, 1001}; // a chair facing north and the north border piece in the middle of the north row
        b.tiles[4].items = {777};        // a plain item in the centre
        R::Options o;
        o.quarter = 1;
        const R::Result r = R::rotate(b, o, mir);
        CHECK(r.ok && r.moved == 9 && r.nw == 3 && r.nh == 3 && r.nx0 == 10 && r.ny0 == 20);
        auto m = byPos(r);
        CHECK(m[{12, 20}].ground == 100 && m[{12, 20}].items == std::vector<int>{4009}); // north-west -> north-east, vertical
        CHECK(m[{12, 21}].ground == 101 && m[{12, 21}].items == std::vector<int>{5001}); // the chair faces east, the border dropped
        CHECK(m[{11, 21}].ground == 104 && m[{11, 21}].items == std::vector<int>{777});  // the centre stays
        CHECK(m[{10, 20}].ground == 106);                                                 // south-west -> north-west
        CHECK(r.turnedItems == 2 && r.droppedBorders == 1 && r.keptItems == 1);
        CHECK(r.reborder.size() == 25); // the box and the ring round it
        CHECK(r.rewall.size() == 1 && r.rewall[0] == std::make_pair(12, 20));
        // four quarter turns: back where it started
        R::Box cur = b;
        R::Options keep = o;
        keep.reborder = false;
        for (int k = 0; k < 4; ++k) cur = applyTo(cur, R::rotate(cur, keep, mir));
        for (size_t i = 0; i < b.tiles.size(); ++i) CHECK(cur.tiles[i].ground == b.tiles[i].ground && cur.tiles[i].items == b.tiles[i].items);
        // 270 = three times 90; 180 twice = nothing
        R::Box three = b;
        for (int k = 0; k < 3; ++k) three = applyTo(three, R::rotate(three, keep, mir));
        R::Options ccw = keep;
        ccw.quarter = 3;
        const R::Box once = applyTo(b, R::rotate(b, ccw, mir));
        for (size_t i = 0; i < b.tiles.size(); ++i) CHECK(once.tiles[i].ground == three.tiles[i].ground && once.tiles[i].items == three.tiles[i].items);
        // deterministic
        const R::Result r2 = R::rotate(b, o, mir);
        CHECK(r2.writes.size() == r.writes.size());
        for (size_t i = 0; i < r.writes.size(); ++i) CHECK(r.writes[i].x == r2.writes[i].x && r.writes[i].items == r2.writes[i].items);
    }

    // ---- the ticks
    {
        R::Box b = makeBox(0, 0, 2, 2);
        b.tiles[0].items = {4006, 1001};
        R::Options o;
        o.ground = false;
        o.items = false;
        o.reborder = false;
        o.rewall = false;
        const R::Result r = R::rotate(b, o, mir);
        auto m = byPos(r);
        CHECK(!m[{1, 0}].setGround && m[{1, 0}].items == (std::vector<int>{4006, 1001})); // ids kept, grounds left
        CHECK(r.reborder.empty() && r.rewall.empty() && r.turnedItems == 0);
        o.items = true; // the border turned to its slot: north -> east (slot 2)
        const R::Result r2 = R::rotate(b, o, mir);
        CHECK(byPos(r2)[{1, 0}].items == (std::vector<int>{4009, 1002}));
    }

    // ---- a 4 x 2 box: the turned box is 2 x 4 round the same centre, the tiles it leaves are cleared
    {
        R::Box b = makeBox(10, 10, 4, 2);
        for (int y = 9; y <= 12; ++y)
            for (int x = 9; x <= 14; ++x)
                if (!(x >= 10 && x < 14 && y >= 10 && y < 12)) b.outside[static_cast<long long>(y) * 65536 + x] = R::Tile();
        R::Options o;
        const R::Result r = R::rotate(b, o, mir);
        CHECK(r.ok && r.nw == 2 && r.nh == 4 && r.nx0 == 11 && r.ny0 == 9);
        int moved = 0, left = 0;
        for (const R::Write &w : r.writes) {
            if (w.fromMove) {
                ++moved;
                CHECK(w.x >= 11 && w.x <= 12 && w.y >= 9 && w.y <= 12);
            } else {
                ++left;
                CHECK(w.setGround && w.ground == 0 && w.items.empty());
                CHECK(w.x == 10 || w.x == 13);
            }
        }
        CHECK(moved == 8 && left == 4);
        // a locked tile where the turn lands: refused, named
        b.outside[static_cast<long long>(9) * 65536 + 11].locked = true;
        const R::Result lockedR = R::rotate(b, o, mir);
        CHECK(!lockedR.ok && lockedR.writes.empty() && lockedR.refusal.find("locked") != std::string::npos);
        CHECK(R::summary(lockedR, true).find("Giro recusado: ") == 0);
        // another house's tile
        b.outside[static_cast<long long>(9) * 65536 + 11].locked = false;
        b.outside[static_cast<long long>(12) * 65536 + 12].house = 7;
        const R::Result houseR = R::rotate(b, o, mir);
        CHECK(!houseR.ok && houseR.refusal.find("house 7") != std::string::npos);
        o.movedHouse = 7; // the moved tiles are of that house: allowed
        CHECK(R::rotate(b, o, mir).ok);
    }

    // ---- off the map and nothing selected
    {
        R::Box b = makeBox(0, 0, 4, 1);
        const R::Result r = R::rotate(b, R::Options(), mir);
        CHECK(!r.ok && r.refusal.find("leaves the map") != std::string::npos);
        R::Box none;
        CHECK(!R::rotate(none, R::Options(), mir).ok);
        const R::Box small = makeBox(5, 5, 2, 2);
        const R::Result ok = R::rotate(small, R::Options(), mir);
        CHECK(R::summary(ok, true) == "4 pisos girados, 0 itens virados, 0 paredes para refazer");
        CHECK(R::summary(ok, false) == "4 tiles turned, 0 items turned, 0 walls to fix");
    }

    if (fails) {
        std::printf("rotate core: %d failures\n", fails);
        return 1;
    }
    std::printf("rotate core: all checks passed\n");
    return 0;
}
