// Test of Replace Items of the map editor: cindersbrushreplace.h (patch 0192, O913) with cinderswalljoin.h (0100),
// cinderswallfix.h (0095), cinderstilecore.h and cindersjson.h (0040). What a selection holds (tab counts, From rows),
// the To lists by name and by id with their piece counts, a wall swapped with and without auto-align (corners,
// junctions, a pole), doors kept as doors of the target brush (line, type, state) or kept when it has none, grounds
// swapped to the look item or randomized by place (the same twice), the border ring, region locks refused with a
// count, the refusals and the texts in English and pt-BR. Run from the repository root.

#include "cindersbrushreplace.h"

#include <cstdio>
#include <map>
#include <string>
#include <tuple>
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

namespace R = cinders_brushreplace;
namespace W = cinders_wallfix;
namespace J = cinders_walljoin;
namespace T = cinders_tile;

static const char *kBrushes = R"({
  "walls": {
    "stone wall": {"items": {"0": [[103, 10]], "3": [[102, 10]], "6": [[100, 10]], "9": [[101, 10]], "7": [[107, 10]]}},
    "wood wall": {"items": {"0": [[403, 10]], "3": [[402, 10]], "6": [[400, 5], [404, 5]], "9": [[401, 10]], "7": [[407, 10]], "11": [[411, 10]], "12": [[412, 10]]}},
    "hedge": {"items": {"6": [[500, 10]], "9": [[501, 10]]}}
  },
  "doors": {
    "600": {"open": false, "brush": "stone wall", "align": 6, "type": "normal", "locked": true},
    "601": {"open": false, "brush": "stone wall", "align": 6, "type": "normal", "locked": false},
    "610": {"open": false, "brush": "stone wall", "align": 9, "type": "normal", "locked": false},
    "650": {"open": false, "brush": "wood wall", "align": 6, "type": "normal", "locked": false},
    "651": {"open": false, "brush": "wood wall", "align": 6, "type": "normal", "locked": true},
    "652": {"open": true, "brush": "wood wall", "align": 6, "type": "normal", "locked": false},
    "660": {"open": false, "brush": "wood wall", "align": 9, "type": "window", "locked": false}
  },
  "grounds": {
    "grass": {"zorder": 10, "items": [[1000, 50], [1001, 30], [1002, 20]]},
    "sand": {"zorder": 5, "items": [[2000, 100]]},
    "dirt": {"zorder": 3, "items": [[3000, 70], [3001, 30]]}
  }
})";

// a floor (z 7) as a map of positions to item lists, ground first
struct Map {
    std::map<std::tuple<int, int, int>, std::vector<int>> tiles;
    std::vector<int> operator()(int x, int y, int z) const
    {
        const auto it = tiles.find({x, y, z});
        return it == tiles.end() ? std::vector<int>{} : it->second;
    }
    void set(int x, int y, std::vector<int> items) { tiles[{x, y, 7}] = std::move(items); }
    void apply(const R::Plan &p)
    {
        for (const R::Edit &e : p.edits) tiles[{e.x, e.y, e.z}][static_cast<size_t>(e.index)] = e.to;
    }
};

static std::vector<R::Pos> box(int x0, int y0, int x1, int y1)
{
    std::vector<R::Pos> out;
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) out.push_back({x, y, 7});
    return out;
}

int main()
{
    cinders_json::Value root;
    std::string err;
    CHECK(cinders_json::parse(kBrushes, root, &err), "parse " + err);
    W::Table walls;
    CHECK(walls.fromBrushes(root, &err), "walls " + err);
    J::Doors doors;
    doors.fromBrushes(root, walls);
    T::GroundTable grounds;
    CHECK(grounds.fromBrushes(root, &err), "grounds " + err);
    const int stone = walls.find("stone wall"), wood = walls.find("wood wall"), hedge = walls.find("hedge");
    const int grass = grounds.find("grass"), sand = grounds.find("sand"), dirt = grounds.find("dirt");
    CHECK(stone >= 0 && wood >= 0 && hedge >= 0 && grass >= 0 && sand >= 0 && dirt >= 0, "brushes");

    // a room corner of stone wall on grass, a door in the north wall, sand outside:
    //   y0: 102(corner N+W bits 3)  100  600(door)  100
    //   y1: 101                     .    .          .
    //   y2: 101                     .    ,          ,
    Map m;
    m.set(0, 0, {1000, 102});
    m.set(1, 0, {1001, 100});
    m.set(2, 0, {1000, 600});
    m.set(3, 0, {1002, 100});
    m.set(0, 1, {1000, 101});
    m.set(1, 1, {1000});
    m.set(2, 1, {1001});
    m.set(3, 1, {1000});
    m.set(0, 2, {1000, 101});
    m.set(1, 2, {1000});
    m.set(2, 2, {2000});
    m.set(3, 2, {2000});
    m.set(5, 5, {3000, 500}); // a hedge far away, not selected

    const std::vector<R::Pos> sel = box(0, 0, 3, 2);
    // scan
    {
        const R::Found f = R::scan(walls, grounds, sel, m);
        CHECK(f.wallTiles == 6 && f.groundTiles == 12, "tab counts " + std::to_string(f.wallTiles) + " " + std::to_string(f.groundTiles));
        CHECK(f.walls.size() == 1 && f.walls[0].brush == stone && f.walls[0].tiles == 6, "From walls");
        CHECK(f.grounds.size() == 2 && f.grounds[0].brush == grass && f.grounds[0].tiles == 10 && f.grounds[1].brush == sand, "From grounds, most first");
        CHECK(R::fromText(f.walls[0], false) == "stone wall (6 tiles)" && R::fromText(f.walls[0], true) == "stone wall (6 pisos)", "From text");
        CHECK(R::tabTitle(R::Tab::Walls, 6, false) == "Walls (6)" && R::tabTitle(R::Tab::Grounds, 12, true) == "Ch\xC3\xA3os (12)", "tab titles");
    }
    // the To lists
    {
        const auto all = R::wallTargets(walls, doors, "");
        CHECK(all.size() == 3 && all[0].name == "hedge" && all[2].name == "wood wall", "every wall brush, by name");
        CHECK(all[2].pieces == 12 && all[2].lookId > 0, "wood wall pieces: 8 wall items and 4 doors, got " + std::to_string(all[2].pieces));
        CHECK(R::toText(all[2], false) == "wood wall (12 pieces)" && R::toText(all[2], true) == "wood wall (12 pe\xC3\xA7" "as)", "To text");
        const auto byName = R::wallTargets(walls, doors, "  WOOD ");
        CHECK(byName.size() == 1 && byName[0].brush == wood, "search by name, any case");
        const auto byId = R::wallTargets(walls, doors, "660");
        CHECK(byId.size() == 1 && byId[0].brush == wood, "search by a door id");
        CHECK(R::wallTargets(walls, doors, "zzz").empty(), "no hit");
        const auto g = R::groundTargets(grounds, "");
        CHECK(g.size() == 3 && g[0].name == "dirt" && g[1].name == "grass" && g[1].pieces == 3 && g[1].lookId == 1000, "ground brushes");
        const auto gid = R::groundTargets(grounds, "3001");
        CHECK(gid.size() == 1 && gid[0].brush == dirt, "ground by id");
    }
    // walls with auto-align
    {
        R::Options o;
        o.seed = 7;
        const R::Plan p = R::planWalls(walls, doors, stone, wood, sel, m, {}, o);
        CHECK(p.ok(), "plan ok");
        CHECK(p.counts.pieces == 5 && p.counts.doors == 1 && p.counts.tiles == 6 && p.counts.doorsKept == 0, "counts");
        Map after = m;
        after.apply(p);
        CHECK(after(0, 0, 7)[1] == 412, "the corner takes the wood piece of its neighbours east and south (node 12)");
        CHECK(after(1, 0, 7)[1] == 400 || after(1, 0, 7)[1] == 404, "horizontal piece of wood");
        CHECK(after(0, 1, 7)[1] == 401 && after(0, 2, 7)[1] == 401, "vertical pieces");
        CHECK(after(2, 0, 7)[1] == 651, "the locked door turns into the locked wood door of its line: " + std::to_string(after(2, 0, 7)[1]));
        CHECK(after(3, 0, 7)[1] == 403 || after(3, 0, 7)[1] == 400 || after(3, 0, 7)[1] == 404, "end piece");
        CHECK(after(5, 5, 7)[1] == 500, "outside the selection untouched");
        CHECK(after(0, 0, 7)[0] == 1000, "grounds untouched by a wall replace");
        // the same seed gives the same plan
        const R::Plan again = R::planWalls(walls, doors, stone, wood, sel, m, {}, o);
        CHECK(again.edits.size() == p.edits.size(), "deterministic size");
        bool same = true;
        for (size_t i = 0; i < p.edits.size() && i < again.edits.size(); ++i) same = same && p.edits[i].to == again.edits[i].to;
        CHECK(same, "deterministic pieces");
        CHECK(R::summary(R::Tab::Walls, p.counts, false) == "6 tiles changed: 5 wall pieces swapped, 1 doors swapped.", "summary EN: " + R::summary(R::Tab::Walls, p.counts, false));
        CHECK(R::summary(R::Tab::Walls, p.counts, true) == "6 pisos mudaram: 5 pe\xC3\xA7" "as de parede trocados, 1 portas trocadas.", "summary pt");
    }
    // a junction: a T of stone (north, west, east) becomes the wood node 7
    {
        Map t;
        t.set(0, 1, {1000, 100});
        t.set(1, 1, {1000, 100});
        t.set(2, 1, {1000, 100});
        t.set(1, 0, {1000, 101});
        const R::Plan p = R::planWalls(walls, doors, stone, wood, box(0, 0, 2, 1), t, {});
        Map after = t;
        after.apply(p);
        CHECK(after(1, 1, 7)[1] == 407, "T junction of wood: " + std::to_string(after(1, 1, 7)[1]));
        // a lone pole
        Map pole;
        pole.set(4, 4, {1000, 103});
        const R::Plan q = R::planWalls(walls, doors, stone, wood, box(4, 4, 4, 4), pole, {});
        CHECK(q.edits.size() == 1 && q.edits[0].to == 403, "a pole stays a pole");
    }
    // walls without auto-align: the same align, a missing node falls back
    {
        R::Options o;
        o.autoAlign = false;
        Map t;
        t.set(0, 0, {1000, 107}); // stone T (7) alone: off keeps 7
        const R::Plan p = R::planWalls(walls, doors, stone, wood, box(0, 0, 0, 0), t, {}, o);
        CHECK(p.edits.size() == 1 && p.edits[0].to == 407, "align kept with auto-align off");
        const R::Plan h = R::planWalls(walls, doors, stone, hedge, box(0, 0, 0, 0), t, {}, o);
        CHECK(h.edits.empty() && h.counts.noPiece == 1, "hedge has neither node 7 nor its corner 3: the piece is kept and counted");
        CHECK(R::summary(R::Tab::Walls, h.counts, false) == "0 tiles changed: 0 wall pieces swapped, 0 doors swapped, 1 with no piece in the brush.",
              "no piece EN: " + R::summary(R::Tab::Walls, h.counts, false));
    }
    // doors: a vertical line and a target without a door of that line
    {
        Map t;
        t.set(0, 0, {1000, 101});
        t.set(0, 1, {1000, 610});
        t.set(0, 2, {1000, 101});
        const R::Plan p = R::planWalls(walls, doors, stone, wood, box(0, 0, 0, 2), t, {});
        Map after = t;
        after.apply(p);
        CHECK(after(0, 1, 7)[1] == 660, "the wood door of the vertical line (another type, same open state)");
        const R::Plan h = R::planWalls(walls, doors, stone, hedge, box(0, 0, 0, 2), t, {});
        CHECK(h.counts.doorsKept == 1 && h.counts.pieces == 1 && h.counts.noPiece == 1, "a hedge has no door and no pole: kept and counted");
        CHECK(R::summary(R::Tab::Walls, h.counts, false).find("1 doors kept (the brush has no door of that line)") != std::string::npos, "kept text");
        // a locked stone door finds the locked wood door of its line first
        CHECK(R::doorFor(doors, 600, wood, 6) == 651 && R::doorFor(doors, 601, wood, 6) == 650 && R::doorFor(doors, 610, wood, 6) == 650, "door state");
        CHECK(R::doorLine(W::kWest | W::kEast, 9) == 6 && R::doorLine(W::kNorth, 6) == 9 && R::doorLine(0, 6) == 6 &&
                  R::doorLine(W::kNorth | W::kSouth | W::kWest, 6) == 9,
              "door line");
    }
    // grounds: the look item, randomized by place, borders, locks
    {
        R::Options o;
        o.randomize = false;
        const R::Plan p = R::planGrounds(grounds, grass, dirt, sel, m, {}, o);
        CHECK(p.counts.pieces == 10 && p.counts.tiles == 10, "10 grass tiles to dirt");
        bool look = true;
        for (const R::Edit &e : p.edits) look = look && e.to == 3000 && e.index == 0;
        CHECK(look, "the look item of dirt on the ground place");
        CHECK(!p.borderAt.empty() && p.borderAt.front().x == 0 && p.borderAt.front().y == 0, "border ring from the corner");
        bool hasOutside = false;
        for (const R::Pos &q : p.borderAt) hasOutside = hasOutside || (q.x == 4 && q.y == 1);
        CHECK(hasOutside, "the ring takes the tiles round the changed ones");
        o.borderize = false;
        CHECK(R::planGrounds(grounds, grass, dirt, sel, m, {}, o).borderAt.empty(), "no ring with borderize off");
        o.randomize = true;
        o.seed = 3;
        const R::Plan r1 = R::planGrounds(grounds, grass, dirt, sel, m, {}, o);
        const R::Plan r2 = R::planGrounds(grounds, grass, dirt, sel, m, {}, o);
        bool same = r1.edits.size() == r2.edits.size(), both = false, seen3000 = false, seen3001 = false;
        for (size_t i = 0; i < r1.edits.size() && same; ++i) same = r1.edits[i].to == r2.edits[i].to;
        for (const R::Edit &e : r1.edits) {
            seen3000 = seen3000 || e.to == 3000;
            seen3001 = seen3001 || e.to == 3001;
        }
        both = seen3000 && seen3001;
        CHECK(same, "randomize is the same for the same seed and place");
        CHECK(both, "randomize uses the weighted variants");
        // a big field: the shares follow the weights 70 / 30
        Map field;
        for (int y = 0; y < 40; ++y)
            for (int x = 0; x < 40; ++x) field.set(x, y, {1000});
        const R::Plan big = R::planGrounds(grounds, grass, dirt, box(0, 0, 39, 39), field, {}, o);
        int n3001 = 0;
        for (const R::Edit &e : big.edits) n3001 += e.to == 3001;
        CHECK(n3001 > 360 && n3001 < 600, "about 30% of 1600 are the second variant: " + std::to_string(n3001));
        // region locks
        auto locked = [](int x, int, int) { return x == 1; };
        const R::Plan lk = R::planGrounds(grounds, grass, sand, sel, m, locked, {});
        CHECK(lk.counts.locked == 3 && lk.counts.pieces == 7, "grass in column 1 is locked (3 tiles)");
        for (const R::Edit &e : lk.edits) CHECK(e.x != 1, "no edit on a locked tile");
        CHECK(R::summary(R::Tab::Grounds, lk.counts, false) == "7 tiles changed: 7 grounds swapped, 3 tiles refused: region locked.",
              "locked EN: " + R::summary(R::Tab::Grounds, lk.counts, false));
        CHECK(R::summary(R::Tab::Grounds, lk.counts, true) == "7 pisos mudaram: 7 ch\xC3\xA3os trocados, 3 pisos recusados: regi\xC3\xA3o travada.", "locked pt");
        const R::Plan wl = R::planWalls(walls, doors, stone, wood, sel, m, locked, {});
        CHECK(wl.counts.locked == 1 && wl.counts.tiles == 5, "a locked wall tile");
    }
    // refusals
    {
        CHECK(R::planWalls(walls, doors, stone, stone, sel, m, {}).error == "same brush", "same wall brush");
        CHECK(R::planWalls(walls, doors, stone, 99, sel, m, {}).error == "no brush", "no wall brush");
        CHECK(R::planGrounds(grounds, grass, grass, sel, m, {}).error == "same brush", "same ground brush");
        R::Options o;
        o.randomize = true;
        CHECK(R::planGrounds(grounds, grass, grass, sel, m, {}, o).ok(), "the same ground brush randomized is a variant pass");
        CHECK(R::whyText("same brush", false) == "From and To are the same brush" && R::whyText("no brush", true) == "escolha um pincel em De e em Para",
              "why texts");
        CHECK(std::string(R::autoAlignLabel().en) == "Auto-align walls (corners, junctions, doors)", "label");
    }
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("brushreplace core: all checks passed\n");
    return 0;
}
