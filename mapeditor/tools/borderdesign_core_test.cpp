// Test of Border Design, New Ground and New Wall of the map editor: cindersborderdesign.h (patch 0178, O884).
// Run from the repository root: it reads mapeditor/data/1098/cinders/cinders_brushes.json.
// The designer grid names the 12 slots once each; Inverted swaps north / south, east / west and each outer corner
// with the opposite inner corner, twice gives the design back; a ground of our brushes file designed by hand gives
// the same "grounds" entry and "borders" set as the file (the gen_editor_brushes.py format); the forms name a taken
// name, a missing piece, a ground used as a border piece, a z order taken; the wall draft has the editor's half slots.

#include "cindersborderdesign.h"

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
    CHECK(B::problems(w, any, {"cinders ash wall"}).size() == 1, "a wall name taken");
    B::WallForm empty;
    CHECK(B::problems(empty, any, {}).size() == 3, "no name, no pieces");
    CHECK(std::string(B::invertedLabel().pt) == "Invertida" && std::string(B::newWallLabel().pt) == "Nova parede...", "labels");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("borderdesign core: all checks passed\n");
    return 0;
}
