// Test of the auto brushes core of the map editor (O848): cindersautodoodad.h, cut from
// mapeditor/patches/0054-auto-brushes-core.patch (with cindersjson.h and cinderstilecore.h of 0040).
// Synthetic maps only: a ground with its 12 border pieces laid by the editor's border rule, a walled room laid by the
// editor's wall rule, composites, singles and a weak pair. Run from the repository root.

#include "cindersautodoodad.h"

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

namespace J = cinders_json;
namespace T = cinders_tile;
namespace A = cinders_autodoodad;

static const int GRASS = 100, GRASS2 = 101, DIRT = 200, SAND = 250;
static const int WALL_H = 300, WALL_V = 301, WALL_C = 302, WALL_P = 303;
static const int BED_TOP = 400, BED_BOTTOM = 401, TREE = 500, TABLE = 600, PAIR_A = 700, PAIR_B = 701, COIN = 800;

static A::Facts facts()
{
    A::Facts f;
    f.by[GRASS] = {"grass", true};
    f.by[GRASS2] = {"grass", true};
    f.by[DIRT] = {"dirt", true};
    f.by[SAND] = {"grass", true}; // same name, never next to the grass: its own family
    for (int i = 1; i < 13; ++i) f.by[900 + i] = {"grass border", false, true};
    for (int id : {WALL_H, WALL_V, WALL_C, WALL_P}) f.by[id] = {"stone wall", false, false, true};
    f.by[WALL_V].name = "stone wall (vertical)";
    f.by[BED_TOP] = {"bed"};
    f.by[BED_BOTTOM] = {"bed"};
    f.by[TREE] = {"fir tree"};
    for (int i = 0; i < 4; ++i) f.by[TABLE + i] = {"big table"};
    f.by[PAIR_A] = {"flower"};
    f.by[PAIR_B] = {"flower pot"};
    f.by[COIN] = {"gold coin"};
    f.by[COIN].pickupable = true;
    return f;
}

// grass blobs on dirt, bordered by the editor's rule with border set 901..912
static T::Grid groundMap(int w, int h, uint32_t seed)
{
    T::GroundTable table;
    T::GroundDef dirt;
    dirt.name = "dirt";
    dirt.zorder = 100;
    dirt.ids = {{DIRT, 1}};
    T::GroundDef grass;
    grass.name = "grass";
    grass.zorder = 500;
    grass.ids = {{GRASS, 3}, {GRASS2, 1}};
    grass.border = "b";
    for (int i = 1; i < 13; ++i) grass.slots[static_cast<size_t>(i)] = 900 + i;
    table.grounds = {dirt, grass};
    std::vector<int> cells(static_cast<size_t>(w * h), 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x)
            cells[static_cast<size_t>(y * w + x)] = T::fractal(seed, 7, x, y, 6.0) > 0.5 ? 1 : 0;
    const T::Borderized b = T::borderize(table, cells, w, h, seed);
    T::Grid g(w, h);
    for (int i = 0; i < w * h; ++i) {
        g.t[static_cast<size_t>(i)].ground = b.ground[static_cast<size_t>(i)];
        g.t[static_cast<size_t>(i)].items = b.borders[static_cast<size_t>(i)];
    }
    return g;
}

// rooms laid by the editor's wall rule: bits n 1, w 2, e 4, s 8 -> half slot 0 pole, 3 corner, 6 horizontal, 9 vertical
static void addRoom(T::Grid &g, int x0, int y0, int x1, int y1)
{
    auto on = [&](int x, int y) {
        return (x >= x0 && x <= x1 && (y == y0 || y == y1)) || (y >= y0 && y <= y1 && (x == x0 || x == x1));
    };
    static const int half[16] = {0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3};
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) {
            if (!on(x, y)) continue;
            const int m = (on(x, y - 1) ? 1 : 0) | (on(x - 1, y) ? 2 : 0) | (on(x + 1, y) ? 4 : 0) | (on(x, y + 1) ? 8 : 0);
            const int s = half[m];
            g.at(x, y).items.push_back(s == 6 ? WALL_H : s == 9 ? WALL_V : s == 3 ? WALL_C : WALL_P);
        }
}

static T::Grid doodadMap()
{
    T::Grid g(60, 30);
    for (auto &t : g.t) t.ground = DIRT;
    for (int i = 0; i < 5; ++i) { // beds: top over bottom
        g.at(2 + 4 * i, 2).items.push_back(BED_TOP);
        g.at(2 + 4 * i, 3).items.push_back(BED_BOTTOM);
    }
    for (int i = 0; i < 4; ++i) { // 2 x 2 tables
        const int x = 2 + 6 * i, y = 8;
        g.at(x, y).items.push_back(TABLE);
        g.at(x + 1, y).items.push_back(TABLE + 1);
        g.at(x, y + 1).items.push_back(TABLE + 2);
        g.at(x + 1, y + 1).items.push_back(TABLE + 3);
    }
    for (int i = 0; i < 9; ++i) g.at(3 + 6 * i, 15).items.push_back(TREE);
    for (int i = 0; i < 6; ++i) { // flowers, a pot beside half of them: a weak pair
        g.at(2 + 8 * i, 22).items.push_back(PAIR_A);
        if (i % 2 == 0) g.at(3 + 8 * i, 22).items.push_back(PAIR_B);
        else g.at(5 + 8 * i, 27).items.push_back(PAIR_B);
    }
    for (int i = 0; i < 5; ++i) g.at(40 + i, 2).items.push_back(COIN);
    return g;
}

static const A::GroundProposal *ground(const A::Result &r, const std::string &name)
{
    for (const auto &g : r.grounds)
        if (g.name == name) return &g;
    return nullptr;
}
static const A::DoodadProposal *doodad(const A::Result &r, const std::string &name)
{
    for (const auto &d : r.doodads)
        if (d.name == name) return &d;
    return nullptr;
}

static void testGrounds()
{
    const A::Facts f = facts();
    A::Scanner s(f, A::Options());
    s.add(groundMap(90, 90, 11));
    T::Grid sand(6, 6);
    for (auto &t : sand.t) t.ground = SAND;
    s.add(sand);
    const A::Result r = s.finish(A::Known());
    const A::GroundProposal *grass = nullptr;
    for (const auto &g : r.grounds)
        if (g.lookId == GRASS) grass = &g;
    CHECK(grass != nullptr, "grass family found");
    if (!grass) return;
    CHECK(grass->name == "grass (100)", "a name two families share gets the look id: " + grass->name);
    CHECK(grass->items.size() == 2, "the two grass ids are one family");
    CHECK(grass->filled == 12, "12 of 12 slots: " + std::to_string(grass->filled));
    for (int i = 1; i < 13; ++i) {
        const auto &v = grass->slots[static_cast<size_t>(i)];
        CHECK(!v.empty() && v.front().id == 900 + i,
              std::string("slot ") + T::slotNames()[static_cast<size_t>(i)] + " -> " + std::to_string(v.empty() ? 0 : v.front().id));
        CHECK(v.size() == 1, "one piece a slot");
    }
    CHECK(grass->conf > 0.99, "confidence 100 %: " + std::to_string(grass->conf));
    CHECK(grass->missing, "not in any brush yet");
    const A::GroundProposal *dirt = ground(r, "dirt");
    CHECK(dirt && dirt->filled == 0, "dirt: no pieces of its own");
    CHECK(dirt && grass->zorder > dirt->zorder, "grass above dirt");
    CHECK(ground(r, "grass (250)") != nullptr, "the sand-named grass is its own family");

    // a known brush keeps its name and z order, and only its new pieces make it missing
    A::Known k;
    k.groundBrush[GRASS] = "lush grass";
    k.groundBrush[GRASS2] = "lush grass";
    k.groundZ["lush grass"] = 4400;
    k.groundBrush[DIRT] = "dirt";
    k.groundZ["dirt"] = 300;
    for (int i = 1; i < 13; ++i) k.borderItems.insert(900 + i);
    const A::Result r2 = s.finish(k);
    const A::GroundProposal *lush = ground(r2, "lush grass");
    CHECK(lush && lush->existing && lush->zorder == 4400 && !lush->missing, "known brush kept");
    CHECK(ground(r2, "dirt") == nullptr, "a known ground with nothing to add is left out");

    // the border set and the ground entry for brushes.json
    const J::Value set = A::borderSet(*grass);
    CHECK(set.arr.size() == 13 && set.arr[0].asInt() == 0 && set.arr[1].asInt() == 901 && set.arr[12].asInt() == 912,
          "border set " + J::dump(set));
    const J::Value gd = A::groundDraft(*grass, "auto_grass");
    CHECK(gd.get("borders")->arr.size() == 1 && gd.get("borders")->arr[0].stringOr("to", "") == "*", "outer border to *");
    CHECK(gd.intOr("lookid", 0) == GRASS && gd.intOr("zorder", 0) == grass->zorder, "ground draft");
}

static void testWalls()
{
    const A::Facts f = facts();
    T::Grid g(40, 30);
    for (auto &t : g.t) t.ground = DIRT;
    addRoom(g, 2, 2, 10, 8);
    addRoom(g, 14, 3, 25, 12);
    addRoom(g, 28, 4, 33, 20);
    A::Scanner s(f, A::Options());
    s.add(g);
    const A::Result r = s.finish(A::Known());
    CHECK(r.walls.size() == 1, "the vertical piece's name joins its stem: " + std::to_string(r.walls.size()));
    if (r.walls.empty()) return;
    const A::WallProposal &w = r.walls.front();
    CHECK(w.name == "stone wall", "stem " + w.name);
    auto top = [&](int slot) { return w.slots.count(slot) && !w.slots.at(slot).empty() ? w.slots.at(slot).front().id : 0; };
    CHECK(top(6) == WALL_H && top(9) == WALL_V && top(3) == WALL_C && top(0) == WALL_P,
          "half slots " + std::to_string(top(6)) + " " + std::to_string(top(9)) + " " + std::to_string(top(3)) + " " +
              std::to_string(top(0)));
    for (const auto &s2 : w.slots) CHECK(s2.first == 0 || s2.first == 3 || s2.first == 6 || s2.first == 9, "no extra full slot");
    CHECK(w.conf > 0.99, "wall confidence " + std::to_string(w.conf));
    CHECK(w.lookId == WALL_H, "look is the horizontal piece");
    const J::Value d = A::wallDraft(w);
    CHECK(d.get("items")->get("6") && d.get("items")->get("9") && d.get("items")->get("3") && d.get("items")->get("0"),
          "wall draft " + J::dump(d));
}

static void testDoodads()
{
    const A::Facts f = facts();
    A::Scanner s(f, A::Options());
    s.add(doodadMap());
    const A::Result r = s.finish(A::Known());
    const A::DoodadProposal *bed = doodad(r, "bed");
    CHECK(bed && bed->alternates.size() == 1 && bed->singles.empty(), "bed is one composite");
    if (bed && !bed->alternates.empty()) {
        const A::Composite &c = bed->alternates.front().front();
        CHECK(c.w == 1 && c.h == 2 && c.count == 5 && c.conf > 0.99, "bed 1 x 2, 5 times");
        CHECK(c.tiles.size() == 2 && c.tiles[0].dy == 0 && c.tiles[0].items.front() == BED_TOP && c.tiles[1].dy == 1 &&
                  c.tiles[1].items.front() == BED_BOTTOM,
              "bed top first");
        CHECK(bed->category == "Bed" && bed->tileset == "Beds", "bed category");
    }
    const A::DoodadProposal *table = doodad(r, "big table");
    CHECK(table && table->w == 2 && table->h == 2 && table->conf > 0.99, "table 2 x 2");
    if (table && !table->alternates.empty()) CHECK(table->alternates.front().front().tiles.size() == 4, "4 tiles");
    const A::DoodadProposal *tree = doodad(r, "fir tree");
    CHECK(tree && tree->singles.size() == 1 && tree->conf > 0.99 && tree->count == 9, "tree single, 9 times");
    CHECK(tree && tree->category == "Tree", "tree category");
    const A::DoodadProposal *fl = doodad(r, "flower");
    const A::DoodadProposal *pot = doodad(r, "flower pot");
    CHECK(fl && pot && fl->conf < 0.6 && pot->conf < 0.6, "weak pair is pending");
    CHECK(doodad(r, "gold coin") == nullptr, "pickupable left out");
    A::Options withLoot;
    withLoot.pickupable = true;
    A::Scanner s2(f, withLoot);
    s2.add(doodadMap());
    CHECK(doodad(s2.finish(A::Known()), "gold coin") != nullptr, "pickupable when asked");

    // a known doodad brush names the proposal; its ids are not missing
    A::Known k;
    k.doodadBrush[TREE] = "firs";
    const A::Result r2 = s.finish(k);
    const A::DoodadProposal *firs = doodad(r2, "firs");
    CHECK(firs && firs->existing && !firs->missing, "known doodad brush");

    if (bed) {
        const J::Value d = A::doodadDraft(*bed);
        const J::Value *alts = d.get("alternates");
        CHECK(alts && alts->arr.size() == 1 && alts->arr[0].get("composites")->arr.size() == 1, "doodad draft " + J::dump(d));
        const J::Value &tiles = *alts->arr[0].get("composites")->arr[0].get("tiles");
        CHECK(tiles.arr.size() == 2 && tiles.arr[1].intOr("dy", 0) == 1 && tiles.arr[1].intOr("dz", 9) == 0, "composite tiles");
    }
    if (tree) {
        const J::Value d = A::doodadDraft(*tree);
        CHECK(d.get("alternates")->arr[0].get("singles")->arr[0].arr[0].asInt() == TREE, "single draft");
    }
}

static std::string dumpAll(const A::Result &r)
{
    std::string out;
    for (const auto &g : r.grounds) out += g.name + J::dump(A::groundDraft(g, "k")) + J::dump(A::borderSet(g));
    for (const auto &w : r.walls) out += w.name + J::dump(A::wallDraft(w));
    for (const auto &d : r.doodads) out += d.name + J::dump(A::doodadDraft(d)) + std::to_string(d.conf);
    return out;
}

static void testOrder()
{
    const A::Facts f = facts();
    const T::Grid a = groundMap(50, 40, 3), b = doodadMap();
    A::Scanner s1(f, A::Options()), s2(f, A::Options());
    s1.add(a);
    s1.add(b);
    s2.add(b);
    s2.add(a);
    CHECK(dumpAll(s1.finish(A::Known())) == dumpAll(s2.finish(A::Known())), "the order of the regions does not matter");
    A::Scanner e(f, A::Options());
    const A::Result empty = e.finish(A::Known());
    CHECK(empty.grounds.empty() && empty.walls.empty() && empty.doodads.empty(), "empty scan");
    CHECK(A::wallStem("Stone Wall (Horizontal) end") == "stone wall", "stem words");
    CHECK(std::string(A::panelTitle().pt) == "Brushes automáticos do mapa", "pt-BR label");
}

int main()
{
    testGrounds();
    testWalls();
    testDoodads();
    testOrder();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("autodoodad core: all checks passed\n");
    return 0;
}
