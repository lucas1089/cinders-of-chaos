// Test of the optional border picker core of the map editor: cindersoptborder.h (with cinderstilecore.h and
// cindersjson.h). Synthetic brushes only.

#include "cindersoptborder.h"

#include <cstdio>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace B = cinders_optborder;

static B::Slots slotsFrom(int base, int count = 12)
{
    B::Slots s{};
    for (int i = 1; i <= count; ++i) s[static_cast<size_t>(i)] = base + i;
    return s;
}

int main()
{
    CHECK(B::kindOfName("cinders mountain") == B::Kind::Mountain, "mountain");
    CHECK(B::kindOfName("Rocks") == B::Kind::Mountain, "plural rock");
    CHECK(B::kindOfName("grey gravel") == B::Kind::Gravel, "gravel");
    CHECK(B::kindOfName("cascalho escuro") == B::Kind::Gravel, "pt-BR gravel");
    CHECK(B::kindOfName("rockingham grass") == B::Kind::Other, "a word, not a part of one");
    CHECK(B::kindOfName("grass") == B::Kind::Other, "other");

    std::vector<B::Source> src(5);
    src[0].brush = "grass";
    src[0].optional = slotsFrom(900);     // a mountain edge in use by grass
    src[1].brush = "earth";
    src[1].optional = slotsFrom(900);     // the same one in use by earth
    src[2].brush = "cinders mountain";
    src[2].outer = slotsFrom(900);        // its outer border is that set: one choice
    src[3].brush = "gravel";
    src[3].outer = slotsFrom(700, 10);    // a gravel edge with two empty slots
    src[4].brush = "sand";
    src[4].outer = slotsFrom(500);        // not offered: an outer border of a plain brush
    const std::vector<B::Choice> list = B::choices(src);
    CHECK(list.size() == 2, "two choices: the shared set once, the gravel edge");
    if (list.size() == 2) {
        CHECK(list[0].fromOptional && list[0].usedBy.size() == 2, "the shared optional set with both brushes");
        CHECK(list[0].kind == B::Kind::Mountain, "named a mountain edge by the mountain brush whose outer border it is");
        CHECK(list[0].usedBy.size() == 2 && list[0].usedBy[0] == "earth" && list[0].usedBy[1] == "grass", "brushes by name");
        CHECK(list[1].kind == B::Kind::Gravel && !list[1].fromOptional, "the gravel edge offered from its outer border");
        CHECK(list[1].filled == 10, "filled counts the pieces");
        CHECK(B::indexOf(list, slotsFrom(700, 10)) == 1, "index of the gravel edge");
    }
    // a mountain-named optional sorts before a gravel one
    {
        std::vector<B::Source> s2(2);
        s2[0].brush = "gravel path";
        s2[0].optional = slotsFrom(100);
        s2[1].brush = "dark rock";
        s2[1].optional = slotsFrom(200);
        const std::vector<B::Choice> l2 = B::choices(s2);
        CHECK(l2.size() == 2 && l2[0].kind == B::Kind::Mountain && l2[1].kind == B::Kind::Gravel, "mountain first");
    }
    CHECK(B::indexOf(list, B::Slots{}) == -1, "no optional border: no index");
    CHECK(B::choices({}).empty(), "no source: no choice");

    // the preview island shows every slot
    const std::vector<B::PreviewCell> cells = B::preview();
    CHECK(cells.size() == 49, "7 x 7");
    std::set<int> seen;
    int island = 0;
    for (const B::PreviewCell &c : cells) {
        island += c.island ? 1 : 0;
        for (int s : c.laid) seen.insert(s);
        if (c.island) CHECK(c.laid.empty(), "no piece on the island");
    }
    CHECK(island == 21, "the plus shape");
    CHECK(seen.size() == 12 && *seen.begin() == 1 && *seen.rbegin() == 12, "all 12 slots in the preview");
    const auto where = B::slotCells();
    for (int s = 1; s <= 12; ++s) CHECK(where[static_cast<size_t>(s)].first >= 0, std::string("slot shown: ") + B::slotName(s, false));
    // a piece is named by where the higher ground is: "n" lies south of the island, "s" north of it
    CHECK(where[1].second >= 5, "the n piece below the island");
    CHECK(where[3].second <= 1, "the s piece above the island");

    // configure pieces
    B::Slots s = slotsFrom(700, 10);
    CHECK(B::missing(s) == std::vector<int>({11, 12}), "two slots missing");
    CHECK(B::setPiece(s, 11, 7011) && B::setPiece(s, 12, 7012), "set the missing pieces");
    CHECK(B::missing(s).empty(), "complete");
    CHECK(!B::setPiece(s, 0, 1) && !B::setPiece(s, 13, 1) && !B::setPiece(s, 2, 70000) && !B::setPiece(s, 2, -1), "refused");
    CHECK(s[2] == 702, "a refused change keeps the piece");
    CHECK(B::setPiece(s, 2, 0) && B::missing(s) == std::vector<int>({2}), "clear a slot");

    CHECK(std::string(B::slotName(9, true)) == "Canto interno NO", "pt-BR slot name");
    CHECK(std::string(B::slotName(13, false)).empty(), "no slot 13");
    CHECK(std::string(B::kindName(B::Kind::Gravel, true)) == "Cascalho", "pt-BR kind");
    CHECK(std::string(B::menuLabel().en) == "Optional Border Picker...", "menu label");

    if (fails) {
        std::printf("optional border core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("optional border core: all checks passed\n");
    return 0;
}
