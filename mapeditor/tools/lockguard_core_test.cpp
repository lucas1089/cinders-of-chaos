// Test of the region lock follow-ups of the map editor: cinderslockguard.h (patch 0098, O861) with cinderslocks.h
// (0091), cindersbookmarks.h (0083) and cindersjson.h (0040). A history step's places with the locked ones skipped, the
// house entry rule (onto or off a locked tile refused, "none" ignored), the ring of free tiles round the tiles a lock
// put back (8 around, same floor, inside the map, locked ones left out, each once, sorted), one floor of it, and the
// texts in English and pt-BR. Run from the repository root.

#include "cinderslockguard.h"

#include <cstdio>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace G = cinders_lockguard;
namespace L = cinders_locks;

int main()
{
    std::vector<L::Lock> locks;
    CHECK(L::add(locks, "keep", 10, 10, 12, 12, 7) == 0, "a lock 10..12");
    CHECK(L::add(locks, "off", 0, 0, 3, 3, 7, false) == 1, "a lock that is off");
    const L::Index index(locks);
    const G::LockedFn locked = G::lockedBy(index);

    // history
    {
        const std::vector<G::Pos> places = {{9, 10, 7}, {10, 10, 7}, {12, 12, 7}, {12, 12, 6}, {1, 1, 7}, {13, 12, 7}};
        std::vector<bool> keep;
        CHECK(G::skipLocked(places, locked, keep) == 2, "two locked");
        CHECK(keep.size() == 6 && keep[0] && !keep[1] && !keep[2] && keep[3] && keep[4] && keep[5], "which");
        CHECK(G::skipLocked(places, {}, keep) == 0 && keep.size() == 6 && keep[1], "no guard skips nothing");
        CHECK(G::skipLocked({}, locked, keep) == 0 && keep.empty(), "an empty step");
    }

    // house entries
    {
        CHECK(G::entrySet(1, 0, 0) && !G::entrySet(0, 0, 0), "none is 0,0,0");
        CHECK(G::entryRefused(locked, 20, 20, 7, 11, 11, 7), "onto a locked tile");
        CHECK(G::entryRefused(locked, 11, 11, 7, 20, 20, 7), "off a locked tile");
        CHECK(!G::entryRefused(locked, 20, 20, 7, 21, 20, 7), "free to free");
        CHECK(!G::entryRefused(locked, 0, 0, 0, 21, 20, 7), "a first entry on a free tile");
        CHECK(!G::entryRefused(locked, 11, 11, 6, 2, 2, 7), "another floor, a lock that is off");
        CHECK(!G::entryRefused({}, 11, 11, 7, 12, 12, 7), "no guard");
    }

    // the ring
    {
        const std::vector<G::Pos> ring = G::edgeRing({{10, 11, 7}}, locked);
        // the 8 round 10,11: x 9..11, y 10..12; locked are x 10..11 of them
        CHECK(ring.size() == 3, "three free: " + std::to_string(ring.size()));
        CHECK(ring.size() == 3 && ring[0] == (G::Pos{9, 10, 7}) && ring[1] == (G::Pos{9, 11, 7}) && ring[2] == (G::Pos{9, 12, 7}),
              "the west column, sorted");
        const std::vector<G::Pos> two = G::edgeRing({{10, 11, 7}, {10, 12, 7}}, locked);
        CHECK(two.size() == 6, "shared ones once (x 9 for y 10-13, y 13 for x 10-11): " + std::to_string(two.size()));
        const std::vector<G::Pos> corner = G::edgeRing({{0, 0, 7}}, {});
        CHECK(corner.size() == 3, "inside the map: " + std::to_string(corner.size()));
        const std::vector<G::Pos> edge = G::edgeRing({{65535, 65535, 15}}, {});
        CHECK(edge.size() == 3 && edge.front() == (G::Pos{65534, 65534, 15}) && edge.back() == (G::Pos{65534, 65535, 15}), "the far corner");
        const std::vector<G::Pos> mixed = G::edgeRing({{10, 11, 7}, {40, 40, 6}}, locked);
        CHECK(mixed.size() == 11, "two floors: " + std::to_string(mixed.size()));
        CHECK(mixed.front().z == 6, "the lower floor sorts first");
        const std::vector<G::Pos> seven = G::onFloor(mixed, 7);
        CHECK(seven.size() == 3, "floor 7 only");
        CHECK(G::edgeRing({}, locked).empty(), "nothing put back");
        // a whole edge of the lock: every free neighbour of its west column
        std::vector<G::Pos> west;
        for (int y = 10; y <= 12; ++y) west.push_back({10, y, 7});
        CHECK(G::edgeRing(west, locked).size() == 9, "x 9 from y 9 to 13, rows 9 and 13 of x 10-11");
    }

    // texts
    {
        CHECK(G::historyText(3, 0, false, false) == "Undo skipped 3 locked tiles; turn the lock off to change them.",
              G::historyText(3, 0, false, false));
        CHECK(G::historyText(1, 1, true, false) == "Redo skipped 1 locked tile and 1 house entry; turn the lock off to change them.",
              G::historyText(1, 1, true, false));
        CHECK(G::historyText(2, 2, false, true) == "Desfazer pulou 2 pisos travados e 2 entradas de casa; desligue a trava para mudá-los.",
              G::historyText(2, 2, false, true));
        CHECK(G::entryText(false) == "House entry refused: region locked." && G::entryText(true) == "Entrada da casa recusada: região travada.",
              "entry texts");
        CHECK(G::edgeText(4, 0, 0, false) == L::refusedText(4, false), "no ring: the plain text");
        CHECK(G::edgeText(4, 5, 0, false) == "4 tiles refused: region locked; borders of 5 free tiles at the edge laid again.",
              G::edgeText(4, 5, 0, false));
        CHECK(G::edgeText(1, 1, 2, false) == "1 tile refused: region locked; borders of 1 free tile at the edge laid again, 2 kept as locked.",
              G::edgeText(1, 1, 2, false));
        CHECK(G::edgeText(2, 3, 1, true) == "2 pisos recusados: região travada; bordas de 3 pisos livres na borda refeitas, 1 mantidas na trava.",
              G::edgeText(2, 3, 1, true));
    }

    if (fails) {
        std::printf("lockguard core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("lockguard core: all checks passed\n");
    return 0;
}
