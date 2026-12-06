// Test of houses from a plain prompt (O883, patch 0141, editor/core/cindershouseprompt.h) on cindershousemake.h
// (0070) and cindersscenario.h (0017): the house words in English and pt-BR (count, bed, torch, roof, no roof,
// furnished, shape, size, storeys), the footprints, a plan for every shape and size (closed walls whose every piece is
// the one the map tile audit's wall rule asks for, the door a gap, the corners beside it included; a door on a
// straight wall with a free outside, set in the wall's run; beds, torches on walls, the roof only over the footprint
// on the floor above the top storey, the second storey with our stair rule, the house tiles of the house maker),
// several houses in an area mask (only on free cells, kept apart), determinism and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindershouseprompt.h"

#include <cstdio>
#include <set>
#include <string>

namespace hp = cinders_houseprompt;

static int fails = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                \
        }                                                                                                              \
    } while (0)

static bool samePlan(const hp::Plan &a, const hp::Plan &b)
{
    if (a.ok != b.ok || a.x != b.x || a.y != b.y || a.storeys.size() != b.storeys.size() || a.houseTiles.size() != b.houseTiles.size())
        return false;
    for (size_t s = 0; s < a.storeys.size(); ++s)
        for (size_t i = 0; i < a.storeys[s].cells.size(); ++i) {
            const hp::Cell &x = a.storeys[s].cells[i], &y = b.storeys[s].cells[i];
            if (x.set != y.set || x.ground != y.ground || x.items != y.items || x.role != y.role) return false;
        }
    return true;
}

int main()
{
    hp::Kit kit;
    kit.bedHead = 7000; // test ids: the editor takes the bed of items.otb
    kit.bedFoot = 7001;

    // ---- the words
    {
        const hp::HousePrompt a = hp::parseHouse("casa com cama e tocha");
        CHECK(a.house && a.count == 1 && a.beds && a.torches && a.roof && a.floors == 1 && a.shape == hp::Square);
        const hp::HousePrompt b = hp::parseHouse("3 houses, L-shape, 2 floors, with roof");
        CHECK(b.house && b.count == 3 && b.shape == hp::LShape && b.floors == 2 && b.roof);
        const hp::HousePrompt c = hp::parseHouse("duas casas redondas grandes sem telhado");
        CHECK(c.count == 2 && c.shape == hp::Circle && c.size == 2 && !c.roof);
        const hp::HousePrompt d = hp::parseHouse("small house");
        CHECK(d.house && d.size == 0 && d.beds && d.roof); // a house to live in
        const hp::HousePrompt e = hp::parseHouse("sobrado mobiliado em L");
        CHECK(e.house && e.floors == 2 && e.furnished && e.shape == hp::LShape);
        const hp::HousePrompt f = hp::parseHouse("grass forest with river");
        CHECK(!f.house && f.rest.size() >= 3);
        const hp::HousePrompt g = hp::parseHouse("forest with 2 casas");
        CHECK(g.house && g.count == 2 && !g.rest.empty() && g.rest[0] == "forest" && g.rest.back() != "casas");
        CHECK(hp::parseHouse("9 houses").count == 6);
    }

    // ---- footprints
    {
        const auto sq = hp::footprint(hp::Square, 9, 7, 1);
        int n = 0;
        for (uint8_t v : sq) n += v;
        CHECK(n == 63);
        const auto l = hp::footprint(hp::LShape, 11, 9, 1);
        int nl = 0;
        for (uint8_t v : l) nl += v;
        CHECK(nl < 99 && nl > 60);
        const auto ci = hp::footprint(hp::Circle, 9, 9, 1);
        CHECK(!ci[0] && ci[4 * 9 + 4] && ci[4 * 9 + 0]);
    }

    // ---- one house of every shape, size and storeys
    for (int shape = 0; shape < 3; ++shape)
        for (int size = 0; size < 3; ++size)
            for (int floors = 1; floors <= 2; ++floors)
                for (uint32_t seed : {1u, 9u, 77u}) {
                    hp::HousePrompt p;
                    p.house = true;
                    p.shape = shape;
                    p.size = size;
                    p.floors = floors;
                    p.beds = p.torches = p.roof = true;
                    int w = 0, h = 0;
                    hp::sizeOf(p, w, h);
                    const hp::Plan pl = hp::planHouse(p, w, h, kit, seed, [](int, int) { return true; });
                    CHECK(pl.ok);
                    if (!pl.ok) {
                        for (const std::string &s : pl.notes) std::printf("  shape %d size %d floors %d seed %u: %s\n", shape, size, floors, seed, s.c_str());
                        continue;
                    }
                    CHECK(samePlan(pl, hp::planHouse(p, w, h, kit, seed, [](int, int) { return true; })));
                    CHECK(pl.storeys.size() == static_cast<size_t>(floors) + 1); // storeys and the roof
                    CHECK(pl.storeys.back().dz == -floors);
                    const hp::Storey &g = pl.storeys.front();
                    // walls by the half rule, the door in a wall of its run, torches only on wall pieces
                    int doors = 0, beds = 0;
                    std::set<int> wallIds = {kit.wallPole, kit.wallH, kit.wallV, kit.wallCorner};
                    for (int y = 0; y < h; ++y)
                        for (int x = 0; x < w; ++x) {
                            const hp::Cell &c = g.cells[static_cast<size_t>(y) * w + x];
                            if (c.role == hp::RoleDoor) {
                                ++doors;
                                CHECK(c.items.size() == 1 && (c.items[0] == kit.doorH || c.items[0] == kit.doorV));
                            }
                            if (c.role == hp::RoleBed) ++beds;
                            if (c.role == hp::RoleWall || c.role == hp::RoleTorch) {
                                CHECK(!c.items.empty() && wallIds.count(c.items[0]));
                                if (c.role == hp::RoleTorch)
                                    CHECK(c.items.size() == 2 && (c.items[1] == kit.torchH || c.items[1] == kit.torchV));
                            }
                            if (c.role == hp::RoleFloor) CHECK(c.ground == kit.floor && c.houseTile);
                        }
                    CHECK(doors == 1 && beds == 2 * pl.beds && pl.beds >= 1);
                    CHECK(pl.made.ok && pl.made.entry.x == pl.entry.x && pl.made.entry.y == pl.entry.y);
                    CHECK(pl.sqm >= 13);
                    if (floors == 2) {
                        int stairsDown = 0, stairsUp = 0;
                        for (const hp::Cell &c : g.cells)
                            if (c.role == hp::RoleStairs) stairsDown += c.items.size() == 1 && c.items[0] == kit.stairsNorth;
                        for (const hp::Cell &c : pl.storeys[1].cells)
                            if (c.role == hp::RoleStairs) stairsUp += c.ground == kit.stairsTop;
                        CHECK(stairsDown == 1 && stairsUp == 1);
                    }
                    for (const hp::Cell &c : pl.storeys.back().cells)
                        if (c.set) CHECK(c.ground == kit.roof && c.role == hp::RoleRoof);
                    // the map tile audit's rules on every storey: each wall piece is the kind its wall neighbours ask
                    // for (a door is no wall), a door stands between two walls of its run, a roof tile has a walled
                    // or floored tile of the house under it
                    auto kindOf = [&](int id) {
                        return id == kit.wallH ? std::string("horizontal") : id == kit.wallV ? std::string("vertical")
                             : id == kit.wallCorner ? std::string("corner") : id == kit.wallPole ? std::string("pole") : std::string();
                    };
                    for (size_t si = 0; si + 1 < pl.storeys.size() || (!p.roof && si < pl.storeys.size()); ++si) {
                        const hp::Storey &s = pl.storeys[si];
                        auto isWall = [&](int x, int y) {
                            if (x < 0 || y < 0 || x >= w || y >= h) return false;
                            const hp::Cell &c = s.cells[static_cast<size_t>(y) * w + x];
                            return (c.role == hp::RoleWall || c.role == hp::RoleTorch) && !c.items.empty() && wallIds.count(c.items[0]);
                        };
                        for (int y = 0; y < h; ++y)
                            for (int x = 0; x < w; ++x) {
                                const hp::Cell &c = s.cells[static_cast<size_t>(y) * w + x];
                                if (isWall(x, y)) {
                                    const std::string want = cinders_tile::wallPiece(isWall(x, y - 1), isWall(x + 1, y), isWall(x, y + 1), isWall(x - 1, y));
                                    CHECK(kindOf(c.items[0]) == want);
                                    if (kindOf(c.items[0]) != want)
                                        std::printf("  shape %d size %d floors %d seed %u storey %zu wall %d,%d: %s, wanted %s\n", shape, size, floors, seed, si, x, y,
                                                    kindOf(c.items[0]).c_str(), want.c_str());
                                }
                                if (c.role == hp::RoleDoor) {
                                    if (c.items[0] == kit.doorH) CHECK(isWall(x - 1, y) && isWall(x + 1, y));
                                    else CHECK(isWall(x, y - 1) && isWall(x, y + 1));
                                }
                            }
                    }
                    // house tiles only on the storeys people walk: never on the roof (the house audit's roof share
                    // counts the floor above every house tile; a one-storey house had its roof marked as house tiles)
                    for (const auto &ht : pl.houseTiles) CHECK(ht.dz == 0 || (floors == 2 && ht.dz == -1));
                    for (const hp::Cell &c : pl.storeys.back().cells) CHECK(!c.houseTile);
                    if (p.roof) {
                        const hp::Storey &top = pl.storeys[pl.storeys.size() - 2];
                        const hp::Storey &roof = pl.storeys.back();
                        CHECK(roof.dz == top.dz - 1);
                        for (size_t i = 0; i < roof.cells.size(); ++i)
                            if (roof.cells[i].set) CHECK(top.cells[i].set && (top.cells[i].ground != 0 || !top.cells[i].items.empty()));
                    }
                }

    // ---- no bed art: beds left out and named
    {
        hp::Kit noBed;
        hp::HousePrompt p = hp::parseHouse("casa com cama");
        int w = 0, h = 0;
        hp::sizeOf(p, w, h);
        const hp::Plan pl = hp::planHouse(p, w, h, noBed, 3, [](int, int) { return true; });
        CHECK(pl.ok && pl.beds == 0 && !pl.notes.empty());
    }
    // ---- the door side follows the free outside
    {
        hp::HousePrompt p = hp::parseHouse("house");
        int w = 0, h = 0;
        hp::sizeOf(p, w, h);
        const hp::Plan east = hp::planHouse(p, w, h, kit, 3, [&](int x, int) { return x >= w; });
        CHECK(east.ok && east.doorSide == 'e');
        const hp::Plan none = hp::planHouse(p, w, h, kit, 3, [](int, int) { return false; });
        CHECK(!none.ok && !none.notes.empty());
    }

    // ---- several houses in an area: only on free cells, apart
    {
        const int W = 48, H = 30;
        std::vector<uint8_t> freeCells(static_cast<size_t>(W) * H, 1);
        for (int y = 0; y < H; ++y)
            for (int x = 20; x < 26; ++x) freeCells[static_cast<size_t>(y) * W + x] = 0; // a river
        const hp::HousePrompt p = hp::parseHouse("3 casas com cama e tocha");
        const hp::Placed r = hp::placeHouses(p, freeCells, W, H, kit, 11);
        CHECK(r.houses.size() == 3 && r.notes.empty());
        std::vector<int> owner(static_cast<size_t>(W) * H, -1);
        for (size_t k = 0; k < r.houses.size(); ++k) {
            const hp::Plan &pl = r.houses[k];
            for (int y = 0; y < pl.h; ++y)
                for (int x = 0; x < pl.w; ++x) {
                    if (!pl.storeys.front().cells[static_cast<size_t>(y) * pl.w + x].set) continue;
                    const size_t i = static_cast<size_t>(pl.y + y) * W + (pl.x + x);
                    CHECK(freeCells[i]);
                    CHECK(owner[i] < 0);
                    owner[i] = static_cast<int>(k);
                }
        }
        const hp::Placed again = hp::placeHouses(p, freeCells, W, H, kit, 11);
        CHECK(again.houses.size() == r.houses.size());
        for (size_t k = 0; k < r.houses.size() && k < again.houses.size(); ++k) CHECK(samePlan(r.houses[k], again.houses[k]));
        // a tiny area: named
        std::vector<uint8_t> tiny(100, 1);
        const hp::Placed t = hp::placeHouses(p, tiny, 10, 10, kit, 1);
        CHECK(t.houses.size() < 3 && !t.notes.empty());
        const std::string pt = hp::summary(r, true), en = hp::summary(r, false);
        CHECK(pt.find("3 casas") == 0 && pt.find("camas") != std::string::npos && en.find("3 houses") == 0);
    }

    // ---- texts
    CHECK(std::string(hp::shapeLabel(hp::LShape).pt) != std::string(hp::shapeLabel(hp::LShape).en));
    CHECK(std::string(hp::chipLabel().pt) == "casa mobiliada");

    if (fails) {
        std::printf("houseprompt core: %d failures\n", fails);
        return 1;
    }
    std::printf("houseprompt core: all checks passed\n");
    return 0;
}
