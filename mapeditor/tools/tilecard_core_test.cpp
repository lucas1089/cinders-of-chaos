// Test of the tile card and the item labels of the map editor: cinderstilecard.h (patch 0188, O902). A tile with a
// backpack and a bag: the topmost first, slots used / slots, stack counts, a nested container's count, "Empty
// container", "+N more items", "+N more container on tile", the position, pt-BR; the label of a tile with no
// container; ground labels merged by id with the topmost first and "+N more"; the selection size.

#include "cinderstilecard.h"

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

namespace T = cinders_tilecard;

static T::Item item(int id, const char *name, int count = 0, bool pickupable = true)
{
    T::Item i;
    i.id = id;
    i.name = name;
    i.count = count;
    i.pickupable = pickupable;
    return i;
}

static T::Item box(int id, const char *name, int capacity)
{
    T::Item i = item(id, name);
    i.container = true;
    i.capacity = capacity;
    return i;
}

int main()
{
    const std::string dot = " \xC2\xB7 ";
    T::Item grass = item(4526, "grass", 0, false);
    T::Item backpack = box(2854, "backpack", 20);
    backpack.children.push_back(item(2148, "gold coin", 26));
    T::Item bag = box(2853, "bag", 8);
    bag.children.push_back(item(2160, "crystal coin", 3));
    backpack.children.push_back(bag);
    T::Item chest = box(1740, "chest", 15);
    T::Item crate = box(1739, "crate", 0);
    for (int i = 0; i < 9; ++i) crate.children.push_back(item(3031 + i, "torch"));

    // backpack on top of the chest: the backpack first
    std::vector<T::Item> stack{grass, chest, backpack};
    auto lines = T::card(stack, 1000, 1001, 7);
    CHECK(lines.size() == 6, "two containers, two contents, empty, position");
    CHECK(lines[0].kind == T::LineKind::Container && lines[0].text == "backpack" + dot + "ID 2854" + dot + "2/20" && lines[0].id == 2854, "header with slots");
    CHECK(lines[1].text == "gold coin 26x", "stack count");
    CHECK(lines[2].text == "bag (1 item)" && lines[2].id == 2853, "a nested container's count");
    CHECK(lines[3].text == "chest" + dot + "ID 1740" + dot + "0/15", "the second container");
    CHECK(lines[4].kind == T::LineKind::Empty && lines[4].text == "Empty container", "empty");
    CHECK(lines[5].kind == T::LineKind::Position && lines[5].text == "Position 1000, 1001, 7", "position");

    T::Options pt;
    pt.pt = true;
    auto linesPt = T::card(stack, 1000, 1001, 7, pt);
    CHECK(linesPt[4].text == "Recipiente vazio", "empty pt-BR");
    CHECK(linesPt[5].text == "Posi\xC3\xA7\xC3\xA3o 1000, 1001, 7", "position pt-BR");

    // three containers, the size not known, more contents than shown
    std::vector<T::Item> three{chest, crate, backpack};
    T::Options few;
    few.maxContainers = 2;
    few.maxContents = 4;
    lines = T::card(three, 1, 2, 3, few);
    CHECK(lines[0].text.find("backpack") == 0, "topmost first");
    CHECK(lines[3].text == "crate" + dot + "ID 1739" + dot + "9 items", "size not known: item count");
    CHECK(lines[8].kind == T::LineKind::MoreContents && lines[8].text == "+5 more items", "more contents");
    CHECK(lines[9].kind == T::LineKind::MoreContainers && lines[9].text == "+1 more container on tile", "more containers");
    few.pt = true;
    lines = T::card(three, 1, 2, 3, few);
    CHECK(lines[3].text.find("9 itens") != std::string::npos && lines[8].text == "+5 itens a mais", "pt-BR counts");
    CHECK(lines[9].text == "+1 recipiente a mais no piso", "more containers pt-BR");
    std::vector<T::Item> four{chest, crate, chest, backpack};
    few.pt = false;
    const auto fourLines = T::card(four, 0, 0, 7, few);
    CHECK(fourLines[fourLines.size() - 2].text == "+2 more containers on tile", "plural");

    CHECK(T::card({grass, item(2148, "gold coin", 5)}, 0, 0, 7).empty(), "no container: no card");
    CHECK(T::hoverLabel(4608, "deep water") == "ID 4608" + dot + "deep water" && T::hoverLabel(7, "") == "ID 7", "hover label");

    // ground labels
    std::vector<T::Item> loose{grass, item(2148, "gold coin", 10), item(2544, "arrow", 6), item(2148, "gold coin", 4), backpack};
    auto labels = T::groundLabels(loose);
    CHECK(labels.size() == 2, "two kinds, the container left out");
    CHECK(labels[0].text == "gold coin 14x" && labels[0].id == 2148, "same id counted together, topmost first");
    CHECK(labels[1].text == "arrow 6x", "arrow");
    std::vector<T::Item> many{item(1, "a"), item(2, "b"), item(3, "c"), item(4, "d"), item(5, "e")};
    labels = T::groundLabels(many, 3);
    CHECK(labels.size() == 3 && labels[0].text == "e" && labels[2].text == "+3 more" && labels[2].id == 0, "at most three, then +N");
    CHECK(T::groundLabels(many, 3, true)[2].text == "+3 mais", "+N pt-BR");
    CHECK(T::groundLabels({grass}).empty(), "a ground is no label");
    CHECK(T::groundLabels({item(9, "", 2)})[0].text == "item #9 2x", "no name: the id");

    CHECK(T::sizeLabel(29, 21) == "29 x 21 SQM", "selection size");
    CHECK(std::string(T::labelsMenu(true)) != T::labelsMenu(false), "menu texts in both languages");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("tile card core: all checks passed\n");
    return 0;
}
