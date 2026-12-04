// Test of the batch replace core of the map editor: cindersreplace.h (with cindersjson.h and cinderstilecore.h of
// patch 0040). Synthetic grids only: weights on a big grid, the filters, ranges, names, swap, remove, stack order,
// determinism by map position, refused rules.

#include "cindersreplace.h"

#include <cmath>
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

namespace R = cinders_replace;
namespace T = cinders_tile;

static const int GRASS = 100, DIRT = 200, STONE = 300, BUSH = 500, FLOWER_A = 510, FLOWER_B = 511, FLOWER_C = 512;
static const int TORCH = 600, WALL = 700, CHEST = 800;

static T::Grid filled(int w, int h, int ground, std::vector<int> items)
{
    T::Grid g(w, h);
    for (auto &t : g.t) {
        t.ground = ground;
        t.items = items;
    }
    return g;
}

int main()
{
    // 1. weights on a big grid: 1:2:1 within 5 %
    {
        T::Grid g = filled(200, 200, GRASS, {BUSH});
        R::Rule r;
        r.name = "bushes to flowers";
        r.fromId = BUSH;
        r.to = {{FLOWER_A, 1}, {FLOWER_B, 2}, {FLOWER_C, 1}};
        R::Options o;
        o.seed = 42;
        const R::Result res = R::run({r}, g, o);
        int a = 0, b = 0, c = 0, other = 0;
        for (const auto &t : res.grid.t)
            for (int id : t.items) {
                if (id == FLOWER_A) ++a;
                else if (id == FLOWER_B) ++b;
                else if (id == FLOWER_C) ++c;
                else ++other;
            }
        const double n = 40000.0;
        CHECK(other == 0, "every bush replaced");
        CHECK(std::fabs(a / n - 0.25) < 0.05 * 0.25 && std::fabs(b / n - 0.5) < 0.05 * 0.5 &&
                  std::fabs(c / n - 0.25) < 0.05 * 0.25,
              "weights " + std::to_string(a) + " " + std::to_string(b) + " " + std::to_string(c));
        CHECK(res.counts.size() == 1 && res.counts[0] == 40000, "count 40000");
        CHECK(res.edits.size() == 40000 && res.edits[0].from == BUSH && res.edits[0].slot == 0, "edits");
        CHECK(R::report({r}, res, false).find("Replace bushes to flowers: 40000 edit(s)") == 0, R::report({r}, res, false));
        CHECK(R::report({r}, res, true).find("Substituir bushes to flowers: 40000 troca(s)") == 0, R::report({r}, res, true));

        // chance 30 %: about 12000 of 40000
        r.chance = 30;
        const R::Result rc = R::run({r}, g, o);
        CHECK(std::fabs(rc.counts[0] / n - 0.30) < 0.05 * 0.30, "chance 30 %: " + std::to_string(rc.counts[0]));

        // determinism: same seed, same result; a window of the map gives the same tiles as the whole map
        const R::Result again = R::run({r}, g, o);
        CHECK(again.grid.t.size() == rc.grid.t.size(), "same size");
        bool same = true;
        for (size_t i = 0; i < again.grid.t.size(); ++i)
            if (again.grid.t[i].items != rc.grid.t[i].items) same = false;
        CHECK(same, "same seed, same tiles");
        T::Grid win = filled(20, 20, GRASS, {BUSH});
        R::Options ow = o;
        ow.ox = 50;
        ow.oy = 70;
        const R::Result rw = R::run({r}, win, ow);
        bool sameWin = true;
        for (int y = 0; y < 20; ++y)
            for (int x = 0; x < 20; ++x)
                if (rw.grid.at(x, y).items != rc.grid.at(50 + x, 70 + y).items) sameWin = false;
        CHECK(sameWin, "a window gives the tiles of the whole map");
        R::Options o2 = o;
        o2.seed = 43;
        const R::Result other2 = R::run({r}, g, o2);
        CHECK(other2.counts[0] != rc.counts[0] || other2.edits[0].x != rc.edits[0].x, "another seed differs");
    }

    // 2. filters: ground family, neighbour, mask, houses, layer
    {
        T::Grid g = filled(10, 10, GRASS, {BUSH});
        for (int x = 0; x < 10; ++x) g.at(x, 5).ground = DIRT;
        g.at(2, 2).items.push_back(TORCH);
        R::Rule r;
        r.name = "on dirt";
        r.fromId = BUSH;
        r.to = {{STONE, 1}};
        r.onGround = {DIRT};
        R::Result res = R::run({r}, g, R::Options());
        CHECK(res.counts[0] == 10, "only the dirt row");
        CHECK(res.grid.at(3, 5).items == std::vector<int>{STONE} && res.grid.at(3, 4).items == std::vector<int>{BUSH}, "row 5 only");

        R::Rule nr;
        nr.name = "near the torch";
        nr.fromId = BUSH;
        nr.remove = true;
        nr.nearIds = {TORCH};
        res = R::run({nr}, g, R::Options());
        CHECK(res.counts[0] == 8, "the 8 neighbours of the torch, got " + std::to_string(res.counts[0]));
        CHECK(res.grid.at(2, 2).items == (std::vector<int>{BUSH, TORCH}), "the torch tile itself kept");
        nr.nearSelf = true;
        CHECK(R::run({nr}, g, R::Options()).counts[0] == 9, "nearSelf takes the tile too");

        R::Options om;
        om.mask.assign(100, 0);
        om.mask[0] = om.mask[99] = 1;
        CHECK(R::run({r, nr}, g, om).counts == (std::vector<int>{0, 0}), "mask: nothing on dirt or by the torch");
        R::Rule all;
        all.name = "all";
        all.fromId = BUSH;
        all.remove = true;
        CHECK(R::run({all}, g, om).counts[0] == 2, "mask: two tiles");

        R::Options oh;
        oh.houses.assign(100, 0);
        for (int i = 0; i < 30; ++i) oh.houses[static_cast<size_t>(i)] = 4;
        all.skipHouse = true;
        CHECK(R::run({all}, g, oh).counts[0] == 70, "house tiles skipped");
        all.skipHouse = false;
        CHECK(R::run({all}, g, oh).counts[0] == 100, "house tiles taken when not skipped");

        R::Rule gr;
        gr.name = "grass to dirt";
        gr.fromId = GRASS;
        gr.to = {{DIRT, 1}};
        gr.layer = R::Layer::Items;
        CHECK(R::run({gr}, g, R::Options()).counts[0] == 0, "items layer leaves the ground");
        gr.layer = R::Layer::Ground;
        const R::Result rg = R::run({gr}, g, R::Options());
        CHECK(rg.counts[0] == 90 && rg.edits[0].slot == -1, "ground layer");
    }

    // 3. ranges, names, remove, stack order, rules in sequence
    {
        T::Grid g = filled(4, 4, GRASS, {FLOWER_A, CHEST, FLOWER_C, WALL});
        R::Rule r;
        r.name = "flowers";
        r.fromId = FLOWER_A;
        r.fromTo = FLOWER_C;
        r.to = {{BUSH, 1}};
        R::Result res = R::run({r}, g, R::Options());
        CHECK(res.grid.at(0, 0).items == (std::vector<int>{BUSH, CHEST, BUSH, WALL}), "range in place");
        r.keepOrder = false;
        res = R::run({r}, g, R::Options());
        CHECK(res.grid.at(1, 1).items == (std::vector<int>{CHEST, WALL, BUSH, BUSH}), "not in place: on top");

        R::Options on;
        on.names = {{CHEST, "Wooden Chest"}, {WALL, "stone wall"}, {FLOWER_A, "red flower"}};
        R::Rule nm;
        nm.name = "chests";
        nm.nameHas = "chest";
        nm.remove = true;
        res = R::run({nm}, g, on);
        CHECK(res.counts[0] == 16 && res.grid.at(3, 3).items == (std::vector<int>{FLOWER_A, FLOWER_C, WALL}), "name, any case, removed");
        CHECK(res.edits[0].to == 0 && res.edits[0].slot == 1, "removal edit");

        R::Rule z;
        z.name = "zero target";
        z.fromId = WALL;
        z.to = {{0, 1}};
        CHECK(R::run({z}, g, R::Options()).grid.at(0, 0).items.size() == 3, "target 0 removes");

        // in sequence: flowers -> bush, then bush -> stone
        R::Rule r1 = r, r2;
        r1.keepOrder = true;
        r2.name = "bush to stone";
        r2.fromId = BUSH;
        r2.to = {{STONE, 1}};
        res = R::run({r1, r2}, g, R::Options());
        CHECK(res.grid.at(2, 2).items == (std::vector<int>{STONE, CHEST, STONE, WALL}), "second rule sees the first");
        CHECK(res.counts == (std::vector<int>{32, 32}), "counts per rule");
    }

    // 4. swap A <-> B
    {
        T::Grid g = filled(3, 3, GRASS, {TORCH, WALL, TORCH});
        g.at(1, 1).ground = WALL; // never a real ground; shows the ground slot swaps too
        R::Rule s;
        s.kind = R::Rule::Swap;
        s.name = "swap";
        s.swapA = TORCH;
        s.swapB = WALL;
        const R::Result res = R::run({s}, g, R::Options());
        CHECK(res.grid.at(0, 0).items == (std::vector<int>{WALL, TORCH, WALL}), "swapped");
        CHECK(res.grid.at(1, 1).ground == TORCH, "ground swapped");
        CHECK(res.counts[0] == 9 * 3 + 1, "count " + std::to_string(res.counts[0]));
        const R::Result back = R::run({s}, res.grid, R::Options());
        CHECK(back.grid.at(2, 2).items == g.at(2, 2).items && back.grid.at(1, 1).ground == WALL, "swap twice is the start");
        CHECK(std::string(R::kindLabel(R::Rule::Swap).pt) == "Trocar A e B", "pt label");
    }

    // 5. refused rules are named, the good ones still run
    {
        T::Grid g = filled(2, 2, GRASS, {BUSH});
        R::Rule empty;
        empty.name = "empty";
        R::Rule noTarget;
        noTarget.name = "no target";
        noTarget.fromId = BUSH;
        R::Rule back;
        back.name = "backwards";
        back.fromId = 20;
        back.fromTo = 10;
        back.remove = true;
        R::Rule chance;
        chance.name = "chance";
        chance.fromId = BUSH;
        chance.remove = true;
        chance.chance = 150;
        R::Rule zero;
        zero.name = "zero weights";
        zero.fromId = BUSH;
        zero.to = {{STONE, 0}};
        R::Rule self;
        self.kind = R::Rule::Swap;
        self.name = "self";
        self.swapA = self.swapB = BUSH;
        R::Rule good;
        good.name = "good";
        good.fromId = BUSH;
        good.remove = true;
        const R::Result res = R::run({empty, noTarget, back, chance, zero, self, good}, g, R::Options());
        CHECK(res.refused.size() == 6, "six refused, got " + std::to_string(res.refused.size()));
        CHECK(res.refused[0].reason == "empty: nothing to match (no id, range or name)", res.refused[0].reason);
        CHECK(res.refused[2].reason.find("runs backwards") != std::string::npos, res.refused[2].reason);
        CHECK(res.counts.back() == 4, "the good rule runs");
        CHECK(R::report({empty}, res, true).find("Recusada: empty") != std::string::npos, "refusal in the report");
        R::Options bad;
        bad.mask.assign(3, 1);
        const R::Result rb = R::run({good}, g, bad);
        CHECK(rb.refused.size() == 1 && rb.refused[0].rule == -1 && rb.counts[0] == 0, "short mask refused");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("replace core: all checks passed\n");
    return 0;
}
