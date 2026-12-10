// Test of the play vision box and carried light check core (O959 #73, patch 0330): editor/core/cindersplayview.h.
#include "cindersplayview.h"

#include <cstdio>
#include <cstdlib>
#include <string>

namespace pv = cinders_playview;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

int main()
{
    // vision boxes
    CHECK(pv::sizeText(pv::Vision::Client) == "15 x 11");
    CHECK(pv::sizeText(pv::Vision::Aware) == "18 x 14");
    CHECK(pv::sizeText(pv::Vision::Wide) == "21 x 15");
    CHECK(pv::sizeText(pv::Vision::Custom, 3, 2) == "7 x 5");
    CHECK(pv::sizeText(pv::Vision::Custom, 0, 99) == "3 x 61");
    {
        const pv::Box b = pv::box(100, 100, pv::Vision::Client);
        CHECK(b.x0 == 93 && b.x1 == 107 && b.y0 == 95 && b.y1 == 105);
        CHECK(b.width() == 15 && b.height() == 11);
        CHECK(b.contains(93, 105) && !b.contains(92, 100));
        const pv::Box a = pv::box(100, 100, pv::Vision::Aware);
        CHECK(a.x0 == 92 && a.x1 == 109 && a.y0 == 94 && a.y1 == 107);
        const pv::Box edge = pv::box(2, 65534, pv::Vision::Wide);
        CHECK(edge.x0 == 0 && edge.y1 == 65535);
    }
    for (pv::Vision v : {pv::Vision::Client, pv::Vision::Aware, pv::Vision::Wide, pv::Vision::Custom})
        CHECK(pv::visionFromKey(pv::visionKey(v)) == v);
    CHECK(pv::visionFromKey("junk") == pv::Vision::Client);
    for (pv::Carried c : {pv::Carried::None, pv::Carried::Torch, pv::Carried::SpellSmall, pv::Carried::SpellMedium,
                          pv::Carried::SpellLarge})
        CHECK(pv::carriedFromKey(pv::carriedKey(c)) == c);
    CHECK(pv::carriedLevel(pv::Carried::Torch) == 7);

    // light falls off with distance
    {
        const pv::Light l{10, 10, 7};
        CHECK(pv::lightAt(l, 10, 10) == 7);
        CHECK(pv::lightAt(l, 17, 10) == 0);
        CHECK(pv::lightAt(l, 30, 10) == 0);
        CHECK(pv::lightAt(l, 13, 10) > 3.9 && pv::lightAt(l, 13, 10) < 4.1);
        CHECK(pv::lightAt(pv::Light{0, 0, 0}, 0, 0) == 0);
    }
    // the check: a dark cave with a torch
    {
        const pv::Box b = pv::box(100, 100, pv::Vision::Client);
        auto all = [](int, int) { return true; };
        const pv::Check none = pv::check(b, 100, 100, pv::Carried::None, {}, 0, all);
        CHECK(none.walkable == 165 && none.dark == 165);
        CHECK(none.darkShare() == 1.0);
        CHECK(none.shade.size() == 165);
        const pv::Check torch = pv::check(b, 100, 100, pv::Carried::Torch, {}, 0, all);
        CHECK(torch.dark < none.dark);
        CHECK(torch.shade[5 * 15 + 7] == 0.0f); // the player's tile is lit
        CHECK(torch.shade[0] > 0.5f);
        const pv::Check large = pv::check(b, 100, 100, pv::Carried::SpellLarge, {}, 0, all);
        CHECK(large.dark < torch.dark);
        // a map light far outside the box does not count, a near one does
        const pv::Check far = pv::check(b, 100, 100, pv::Carried::None, {{300, 300, 9}}, 0, all);
        CHECK(far.dark == 165);
        const pv::Check near = pv::check(b, 100, 100, pv::Carried::None, {{94, 96, 6}}, 0, all);
        CHECK(near.dark < 165);
        // full ambient light: nothing dark
        const pv::Check day = pv::check(b, 100, 100, pv::Carried::None, {}, 10, all);
        CHECK(day.dark == 0 && day.shade[0] == 0.0f);
        // only walkable tiles count
        const pv::Check half = pv::check(b, 100, 100, pv::Carried::None, {}, 0, [](int x, int) { return x < 100; });
        CHECK(half.walkable == 7 * 11);
        const pv::Check noWalk = pv::check(b, 100, 100, pv::Carried::None, {}, 0, nullptr);
        CHECK(noWalk.walkable == 0 && noWalk.darkShare() == 0);
    }
    for (const auto &kv : pv::texts()) CHECK(pv::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
    std::printf("playview core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
