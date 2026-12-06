// Test of Border Design, New Ground and New Wall of the map editor: cindersborderdesign.h (patch 0178, O884).
// Run from the repository root: it reads mapeditor/data/1098/cinders/cinders_brushes.json.
// The designer grid names the 12 slots once each; Inverted swaps north / south, east / west and each outer corner
// with the opposite inner corner, twice gives the design back; a ground of our brushes file designed by hand gives
// the same "grounds" entry and "borders" set as the file (the gen_editor_brushes.py format); the forms name a taken
// name, a missing piece, a ground used as a border piece, a z order taken; the wall draft has the editor's half slots.
// The walls and borders review: a new ground's border needs all 12 pieces; a new wall needs its 4 pieces and its
// draft, read by the editor's wall rule, draws on every one of the 16 neighbour masks the piece the map lint wants
// (cindersmaplint.h WALL_MISMATCH, held to audit_map_tiles.py); an inverted border's pieces cover the other side of
// the seam (the art quadrants of each slot against the quadrants of its inverted slot).

#include "cindersborderdesign.h"
#include "cindersmaplint.h"

#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace B = cinders_borderdesign;
namespace J = cinders_json;

static std::string readFile(const char *path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

int main()
{
    std::set<int> slots, cells;
    for (const B::SlotCell &c : B::grid()) {
        slots.insert(c.slot);
        CHECK(cells.insert(c.row * 10 + c.col).second, "one slot a cell");
        CHECK(!(c.row == 1 && c.col == 1), "the centre stays empty");
        CHECK(*c.label.pt, "pt-BR name");
    }
    CHECK(slots.size() == 12 && *slots.begin() == 1 && *slots.rbegin() == 12, "the 12 slots");
    for (int s = 1; s < 13; ++s) CHECK(B::invertedSlot(B::invertedSlot(s)) == s, "inverting twice is the identity");
    CHECK(B::invertedSlot(1) == 3 && B::invertedSlot(2) == 4 && B::invertedSlot(5) == 11 && B::invertedSlot(8) == 9, "the swaps");

    J::Value root;
    std::string err;
    CHECK(J::parse(readFile("mapeditor/data/1098/cinders/cinders_brushes.json"), root, &err), "brushes file reads: " + err);
    const J::Value *gr = root.get("grounds") ? root.get("grounds")->get("cinders thick lush grass") : nullptr;
    const J::Value *bs = root.get("borders") ? root.get("borders")->get("cinders_lush_grass") : nullptr;
    CHECK(gr && bs && bs->arr.size() == 13, "the lush grass ground and its border set");
    if (gr && bs) {
        B::GroundForm g;
        g.name = "cinders thick lush grass";
        g.items = {{36300, 100}};
        g.zorder = gr->intOr("zorder", 0);
        g.border.key = "cinders_lush_grass";
        for (int s = 1; s < 13; ++s) g.border.slots[static_cast<size_t>(s)] = {{bs->arr[static_cast<size_t>(s)].asInt(), 1}};
        J::Value ground, set;
        B::groundDraft(g, ground, set);
        CHECK(J::dump(set) == J::dump(*bs), "the same border set as the file: " + J::dump(set));
        CHECK(J::dump(ground) == J::dump(*gr), "the same grounds entry as the file: " + J::dump(ground) + " vs " + J::dump(*gr));

        // inverted: the pieces swap and the block is "inner"
        B::GroundForm inv = g;
        inv.border = B::invert(g.border);
        CHECK(inv.border.inverted, "flagged inverted");
        CHECK(inv.border.slots[3].front().id == bs->arr[1].asInt() && inv.border.slots[11].front().id == bs->arr[5].asInt(), "pieces moved");
        CHECK(B::invert(inv.border).slots[1].front().id == g.border.slots[1].front().id && !B::invert(inv.border).inverted, "back again");
        J::Value g2, s2;
        B::groundDraft(inv, g2, s2);
        CHECK(g2.get("borders")->arr[0].stringOr("align", "") == "inner", "an inverted border is written inner");

        // the form checks
        const B::Facts facts{[](int id) { return id > 0 && id < 50000; }, [](int id) { return id == 36300 || id == 4526; }};
        CHECK(B::problems(g, facts, {}, {}, {}).empty(), "a good ground");
        const auto taken = B::problems(g, facts, {"cinders thick lush grass"}, {"cinders_lush_grass"}, {g.zorder});
        CHECK(taken.size() == 3, "name, border name and z order taken (" + std::to_string(taken.size()) + ")");
        B::GroundForm bad = g;
        bad.items = {{2000, 0}};
        bad.border.slots[1] = {{4526, 1}};
        bad.border.slots[2].clear();
        const auto e = B::problems(bad, facts, {}, {}, {});
        bool ringHole = false;
        for (const auto &x : e) ringHole = ringHole || x == "border: no piece for the East edge";
        CHECK(ringHole, "a new ground's border needs all 12 pieces");
        bool notGround = false, weight = false, groundPiece = false;
        for (const auto &x : e) {
            notGround = notGround || x.find("is not a ground") != std::string::npos;
            weight = weight || x.find("chance must be") != std::string::npos;
            groundPiece = groundPiece || x.find("is a ground, not a border piece") != std::string::npos;
        }
        CHECK(notGround && weight && groundPiece, "the form names its faults");
        const auto strict = B::problems(bad.border, facts, true);
        bool missing = false;
        for (const auto &x : strict) missing = missing || x == "no piece for the East edge";
        CHECK(missing, "strict asks for every piece");
        CHECK(B::nextZorder({3700, 3500}) == 3800, "the next z order");
    }

    B::WallForm w;
    w.name = "cinders ash wall";
    w.horizontal = {{1050, 1}};
    w.vertical = {{1049, 1}};
    w.pole = {{1051, 1}};
    const J::Value wd = B::wallDraft(w);
    CHECK(wd.intOr("lookid", 0) == 1050, "look of the wall");
    const J::Value *items = wd.get("items");
    CHECK(items && items->get("0") && items->get("3") && items->get("6") && items->get("9") && !items->get("1"), "half slots 0 3 6 9");
    CHECK(J::dump(*items->get("3")) == J::dump(*items->get("6")), "no corner: the horizontal piece");
    const B::Facts any{{}, {}};
    const auto noCorner = B::problems(w, any, {"cinders ash wall"});
    CHECK(noCorner.size() == 2 && std::find(noCorner.begin(), noCorner.end(), "no corner piece") != noCorner.end(),
          "a wall name taken and no corner piece");
    B::WallForm empty;
    CHECK(B::problems(empty, any, {}).size() == 5, "no name, no pieces");

    // the walls and borders review: the wall draft against the map lint on all 16 neighbour masks
    {
        B::WallForm full = w;
        full.corner = {{1052, 1}};
        CHECK(B::problems(full, any, {}).empty(), "a wall with its 4 pieces passes");
        const J::Value fullDraft = B::wallDraft(full);
        const J::Value *it = fullDraft.get("items");
        const std::map<int, std::string> kindOf = {{1050, "horizontal"}, {1049, "vertical"}, {1052, "corner"}, {1051, "pole"}};
        cinders_maplint::MemoryTiles tiles;
        cinders_maplint::MemoryItems facts;
        cinders_maplint::Tables tables;
        facts.facts_[100] = {true, true, false, false, false, false, false};
        for (const auto &k : kindOf) {
            facts.facts_[k.first] = {true, false, true, false, false, false, true};
            tables.walls[k.first] = {"cinders ash wall", k.second};
        }
        // one wall tile per mask at (4m + 1, 1) on a 4-wide cell, its neighbours as the mask says
        int unresolved = 0;
        for (int mask = 0; mask < 16; ++mask) {
            const int cx = 4 * mask + 1, cy = 1;
            for (int y = 0; y < 3; ++y)
                for (int x = cx - 1; x <= cx + 1; ++x) tiles.put(x, y, 7).items = {100};
            const std::vector<std::pair<int, int>> sides = {{0, -1}, {-1, 0}, {1, 0}, {0, 1}};
            std::vector<std::pair<int, int>> walls = {{cx, cy}};
            for (int b = 0; b < 4; ++b)
                if (mask & (1 << b)) walls.push_back({cx + sides[static_cast<size_t>(b)].first, cy + sides[static_cast<size_t>(b)].second});
            std::set<std::pair<int, int>> on(walls.begin(), walls.end());
            for (const auto &p : walls) {
                // the mask of this tile within the cell, the editor's piece for it
                int m = 0;
                for (int b = 0; b < 4; ++b)
                    if (on.count({p.first + sides[static_cast<size_t>(b)].first, p.second + sides[static_cast<size_t>(b)].second})) m |= 1 << b;
                const J::Value *v = B::resolveWall(*it, m);
                if (!v) {
                    ++unresolved;
                    continue;
                }
                const int id = v->arr.empty() ? v->asInt() : (v->arr.front().arr.empty() ? v->arr.front().asInt() : v->arr.front().arr.front().asInt());
                tiles.put(p.first, p.second, 7).items = {100, id};
            }
        }
        cinders_maplint::Linter lint(tiles, facts, tables);
        int mismatch = 0;
        std::string where;
        for (const auto &f : lint.lintTiles())
            if (f.code == "WALL_MISMATCH") {
                ++mismatch;
                where += " " + std::to_string(f.x) + "," + std::to_string(f.y);
            }
        CHECK(unresolved == 0, "every mask resolves to a piece");
        CHECK(mismatch == 0, "the editor draws what the map lint wants on every mask:" + where);
    }

    // the walls and borders review: an inverted slot's art covers the other side of the seam. A slot's art lies in
    // the quadrants of its higher-ground sides (pieceSides); the inverted piece's art lies where the outer piece's
    // ground is not: its quadrants and the inverted slot's art quadrants never overlap and fill the tile together.
    {
        auto quads = [](int slot) {
            // quadrant bits: nw 1, ne 2, sw 4, se 8; the art of a piece is the band on its higher-ground sides
            int q = 0;
            for (const auto &d : cinders_tile::pieceSides(cinders_tile::slotNames()[static_cast<size_t>(slot)])) {
                if (d.second < 0) q |= (d.first <= 0 ? 1 : 0) | (d.first >= 0 ? 2 : 0);
                if (d.second > 0) q |= (d.first <= 0 ? 4 : 0) | (d.first >= 0 ? 8 : 0);
                if (d.second == 0) q |= d.first < 0 ? (1 | 4) : (2 | 8);
            }
            return q;
        };
        int bad = 0;
        for (int s = 1; s < 13; ++s) {
            const int a = quads(s), b = quads(B::invertedSlot(s));
            const bool corner = s >= 5 && s <= 8, inner = s >= 9;
            // an edge flips to the opposite edge; an outer corner (one quadrant) to the inner corner of the opposite
            // direction (three quadrants), and back
            if (!corner && !inner && (a & b)) ++bad;
            if ((corner || inner) && (a | b) != 15) ++bad;
        }
        CHECK(bad == 0, "inverted pieces cover the other side of the seam");
    }
    CHECK(std::string(B::invertedLabel().pt) == "Invertida" && std::string(B::newWallLabel().pt) == "Nova parede...", "labels");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("borderdesign core: all checks passed\n");
    return 0;
}
