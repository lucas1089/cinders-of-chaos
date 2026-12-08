// Test of the floor swap core of the map editor (O938, patch 0233): editor/core/cindersfloorswap.h.
// Build: cut the header out of mapeditor/patches/0233-floor-swap-core.patch into a folder D (the awk line of
// ci.yml), then g++ -std=c++17 -Wall -Wextra -Werror -I D mapeditor/tools/floorswap_core_test.cpp
#include "cindersfloorswap.h"

#include <cstdio>
#include <map>
#include <string>
#include <tuple>
#include <vector>

namespace F = cinders_floorswap;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

// a tile as the test sees it: items, flags, spawn radius, creature
struct T {
    std::vector<int> items;
    unsigned flags = 0;
    int spawn = 0;
    std::string creature;
    int time = 60;
    bool empty() const { return items.empty() && flags == 0 && spawn == 0 && creature.empty(); }
    bool operator==(const T &o) const
    {
        return items == o.items && flags == o.flags && spawn == o.spawn && creature == o.creature && time == o.time;
    }
};

using Map = std::map<std::tuple<int, int, int>, T>;

int main()
{
    // floors
    CHECK(F::defaultPair(7) == std::make_pair(7, 6), "the floor shown and the one above");
    CHECK(F::defaultPair(0) == std::make_pair(0, 1), "from floor 0 the one below");
    CHECK(F::defaultPair(40) == std::make_pair(15, 14), "clamped");
    CHECK(F::check(7, 6) == F::Error::None && F::check(7, 7) == F::Error::Same && F::check(-1, 3) == F::Error::Range
              && F::check(3, 16) == F::Error::Range,
          "check");
    CHECK(F::plan({}, 7, 6).error == F::Error::NoSelection, "no selection");
    CHECK(F::plan({{1, 1, 7}}, 7, 7).error == F::Error::Same, "the same floor");

    // a 3 x 3 selection over two floors (the same columns twice), one locked column, one empty column
    std::vector<F::Pos3> sel;
    for (int y = 0; y < 3; ++y)
        for (int x = 0; x < 3; ++x) {
            sel.push_back({10 + x, 20 + y, 7});
            sel.push_back({10 + x, 20 + y, 6});
        }
    Map m;
    for (int y = 0; y < 3; ++y)
        for (int x = 0; x < 3; ++x) {
            if (x == 2 && y == 2) continue; // empty on both floors
            m[{10 + x, 20 + y, 7}] = T{{100, 200 + x}, 0, 0, "", 60};
            if (y == 0) m[{10 + x, 20 + y, 6}] = T{{300}, 4u, 0, "", 60};
        }
    m[{11, 21, 7}].spawn = 3;
    m[{11, 21, 7}].creature = "Rat";
    m[{11, 21, 7}].time = 90;
    m[{50, 50, 7}] = T{{1}, 0, 0, "", 60}; // outside the selection
    auto locked = [](int x, int y, int z) { return x == 10 && y == 22 && z == 6; };
    auto has = [&](int x, int y, int z) {
        const auto it = m.find({x, y, z});
        return it != m.end() && !it->second.empty();
    };
    const F::Plan p = F::plan(sel, 7, 6, locked, has);
    CHECK(p.error == F::Error::None, "ok");
    CHECK(p.cols.size() == 7, "nine columns, one locked, one empty: " + std::to_string(p.cols.size()));
    CHECK(p.lockedSkipped == 1 && p.emptySkipped == 1, "skipped counted");
    for (size_t i = 1; i < p.cols.size(); ++i) CHECK(p.cols[i - 1] < p.cols[i], "sorted columns");

    const Map before = m;
    F::swap(m, p);
    CHECK(m.at({11, 21, 6}).creature == "Rat" && m.at({11, 21, 6}).time == 90 && m.at({11, 21, 6}).spawn == 3,
          "the spawn and the creature follow with their time");
    CHECK(m.find({11, 21, 7}) == m.end(), "nothing left on floor 7 where floor 6 was empty");
    CHECK(m.at({10, 20, 7}) == before.at({10, 20, 6}) && m.at({10, 20, 6}) == before.at({10, 20, 7}), "items and flags swap");
    CHECK(m.at({10, 22, 7}) == before.at({10, 22, 7}), "the locked column stays");
    CHECK(m.at({50, 50, 7}) == before.at({50, 50, 7}), "outside the selection stays");
    F::swap(m, p);
    CHECK(m == before, "swapping twice gives the map back");

    // spawns cut by the selection
    std::vector<F::SpawnAt> spawns = {{11, 21, 7, 3}, {12, 20, 6, 1}, {40, 40, 7, 2}};
    std::vector<F::Pos3> creatures = {{11, 21, 7}, {14, 21, 7}, {12, 20, 6}};
    CHECK(F::cutSpawns(p, spawns, creatures) == 1, "one spawn holds a creature outside the swapped columns");

    // words
    const std::string en = F::report(p, 1, 1, false), pt = F::report(p, 1, 1, true);
    CHECK(en == "Swap floors 7 and 6: 7 tiles swapped, 1 spawns moved, 1 locked left, 1 empty. 1 spawns held creatures outside the selection: those stayed.", en);
    CHECK(pt.rfind("Trocar andares 7 e 6: 7 pisos trocados", 0) == 0 && pt.find("travados") != std::string::npos, pt);
    CHECK(F::report(F::plan({}, 3, 3), 0, 0, true) == "Escolha dois andares diferentes.", "error words");
    CHECK(F::word("title", true) == "Trocar andares" && F::word("above", false) == "The one above (Z - 1)", "words");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("floor swap core: ok\n");
    return 0;
}
