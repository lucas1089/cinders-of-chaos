// Test of "Rotate selection (Girar seleção)" of the map editor (O883, patch 0145, editor/core/cindersrotate.h) on
// cindersmirror.h (0065) and cinderstilecore.h (0040): the turned place of each tile (clockwise, the centre kept),
// ground and attached items with the ticks (a wall piece to its turned slot, a chair along its rotate cycle, a border
// piece dropped for the re-border or turned to its slot), the re-border ring and the re-wall list, a box of unequal
// sides (the tiles it leaves), four quarter turns back to the start, the refusals (a locked tile, another house, off
// the map) and the texts. With the ground and wall tables: no border piece turns, the borders of the turned box and
// the ring round it are laid again by the map tile audit's border rule (each tile holds exactly the pieces
// cinders_tile::borderize gives the grounds after the turn, every quarter), and every wall piece of the box and the
// ring holds the piece the audit's wall rule asks for (the old wall outside the box included).
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersrotate.h"

#include <cstdio>
#include <set>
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

// a world of 11 x 11 tiles round a 5 x 5 box at (3, 3): grounds, items and the rotation applied to it
struct World {
    static constexpr int W = 11;
    int ground[W][W] = {};
    std::vector<int> items[W][W];
    R::Box box() const
    {
        R::Box b;
        b.x0 = 3;
        b.y0 = 3;
        b.w = 5;
        b.h = 5;
        b.tiles.assign(25, R::Tile());
        for (int y = 0; y < W; ++y)
            for (int x = 0; x < W; ++x) {
                R::Tile t;
                t.ground = ground[y][x];
                t.items = items[y][x];
                if (x >= 3 && x < 8 && y >= 3 && y < 8) {
                    t.selected = true;
                    b.tiles[static_cast<size_t>(y - 3) * 5 + (x - 3)] = t;
                } else {
                    b.outside[static_cast<long long>(y) * 65536 + x] = t;
                }
            }
        return b;
    }
    void apply(const R::Result &r)
    {
        for (const R::Write &w : r.writes) {
            if (w.x < 0 || w.y < 0 || w.x >= W || w.y >= W) continue;
            if (w.setGround) ground[w.y][w.x] = w.ground;
            items[w.y][w.x] = w.items;
        }
    }
};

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

    // ---- with the ground and wall tables: borders laid again by the audit's rule, walls by its wall rule
    {
        cinders_tile::GroundTable gt;
        cinders_tile::GroundDef sand, grass;
        sand.name = "sand";
        sand.zorder = 100;
        sand.ids = {{200, 1}};
        grass.name = "grass";
        grass.zorder = 300;
        grass.ids = {{300, 1}};
        grass.border = "grass";
        for (int i = 1; i < 13; ++i) grass.slots[static_cast<size_t>(i)] = 1000 + i; // the mirror's border set: its pieces are borders
        gt.grounds = {sand, grass};
        const M::Tables wt = tables();
        auto bordersOf = [&](const World &wd) {
            std::vector<int> cells(World::W * World::W, -1);
            for (int y = 0; y < World::W; ++y)
                for (int x = 0; x < World::W; ++x) cells[static_cast<size_t>(y * World::W + x)] = gt.ofId(wd.ground[y][x]);
            return cinders_tile::borderize(gt, cells, World::W, World::W, 1);
        };
        auto isBorder = [](int id) { return id > 1000 && id < 1013; };
        World wd;
        for (int y = 0; y < World::W; ++y)
            for (int x = 0; x < World::W; ++x) wd.ground[y][x] = 200;
        // an L of grass in the box's north-west corner, reaching out of the box to the west
        wd.ground[3][3] = wd.ground[3][4] = wd.ground[4][3] = wd.ground[3][2] = 300;
        // a wall run along the box's south row going on outside to the east
        for (int x = 4; x <= 9; ++x) wd.items[7][x].push_back(4006);
        {
            const cinders_tile::Borderized b0 = bordersOf(wd);
            for (int y = 0; y < World::W; ++y)
                for (int x = 0; x < World::W; ++x) {
                    std::vector<int> it = b0.borders[static_cast<size_t>(y * World::W + x)];
                    it.insert(it.end(), wd.items[y][x].begin(), wd.items[y][x].end());
                    wd.items[y][x] = it;
                }
        }
        for (int quarter = 1; quarter <= 3; ++quarter) {
            World cur = wd;
            R::Options o;
            o.quarter = quarter;
            o.grounds = &gt;
            o.tables = &wt;
            const R::Result r = R::rotate(cur.box(), o, mir);
            CHECK(r.ok && r.reborder.empty()); // every ground known: none left to the editor
            cur.apply(r);
            const cinders_tile::Borderized want = bordersOf(cur);
            int badBorders = 0, badWalls = 0, ringWrites = 0;
            for (const R::Write &w : r.writes) ringWrites += w.ring ? 1 : 0;
            for (int y = 0; y < World::W; ++y)
                for (int x = 0; x < World::W; ++x) {
                    std::vector<int> got;
                    for (int id : cur.items[y][x])
                        if (isBorder(id)) got.push_back(id);
                    if (got != want.borders[static_cast<size_t>(y * World::W + x)]) {
                        ++badBorders;
                        std::printf("  quarter %d tile %d,%d: border pieces differ from the border rule\n", quarter, x, y);
                    }
                }
            auto wallAt = [&](int x, int y) {
                if (x < 0 || y < 0 || x >= World::W || y >= World::W) return 0;
                for (int id : cur.items[y][x])
                    if (id >= 4000 && id <= 4009) return id;
                return 0;
            };
            for (int y = 0; y < World::W; ++y)
                for (int x = 0; x < World::W; ++x) {
                    const int id = wallAt(x, y);
                    if (!id) continue;
                    const std::string want2 = cinders_tile::wallPiece(wallAt(x, y - 1) > 0, wallAt(x + 1, y) > 0, wallAt(x, y + 1) > 0, wallAt(x - 1, y) > 0);
                    const int node = want2 == "horizontal" ? 4006 : want2 == "vertical" ? 4009 : want2 == "corner" ? 4003 : 4000;
                    if (id != node) {
                        ++badWalls;
                        std::printf("  quarter %d wall %d,%d: %d, the audit wants %s\n", quarter, x, y, id, want2.c_str());
                    }
                }
            CHECK(badBorders == 0 && badWalls == 0);
            CHECK(ringWrites > 0); // the ring outside the box was bordered or walled again
        }
        // a ground the table does not know: that tile and its neighbours go to the editor's border logic
        World odd = wd;
        odd.ground[5][5] = 999;
        R::Options o;
        o.grounds = &gt;
        o.tables = &wt;
        const R::Result r = R::rotate(odd.box(), o, mir);
        std::set<std::pair<int, int>> left(r.reborder.begin(), r.reborder.end());
        CHECK(r.ok && left.count({5, 5}) && left.count({4, 4}) && left.count({6, 6}) && !left.count({3, 3}));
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
