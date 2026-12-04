// Test of the creature animation and name label core of the map editor: cinderscreatureanim.h, cut from
// mapeditor/patches/0060-creature-animation-on-map.patch. Run from the repository root.

#include "cinderscreatureanim.h"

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

namespace C = cinders_creatureanim;

int main()
{
    // the idle group: the first of type 0, only when it moves
    CHECK(C::idleGroup({{0, 4}, {1, 8}}) == 0, "idle group first");
    CHECK(C::idleGroup({{1, 8}, {0, 2}}) == 1, "idle group second");
    CHECK(C::idleGroup({{0, 1}, {1, 8}}) == -1, "a one-frame idle stands still");
    CHECK(C::idleGroup({{1, 8}}) == -1, "no idle group");
    CHECK(C::idleGroup({}) == -1, "no groups (old format) stands still");

    // phases with the default 500 ms
    CHECK(C::phaseAt({}, 1, 12345) == 0, "one frame");
    CHECK(C::phaseAt({}, 4, 0) == 0 && C::phaseAt({}, 4, 499) == 0 && C::phaseAt({}, 4, 500) == 1, "500 ms a frame");
    CHECK(C::phaseAt({}, 4, 2000) == 0, "the loop closes");
    CHECK(C::phaseAt({100, 200}, 3, 150) == 0, "durations of the wrong count fall back to 500 ms");

    // phases with the dat durations
    const std::vector<int> d{100, 300, 200};
    CHECK(C::phaseAt(d, 3, 0) == 0 && C::phaseAt(d, 3, 99) == 0, "first frame 100 ms");
    CHECK(C::phaseAt(d, 3, 100) == 1 && C::phaseAt(d, 3, 399) == 1, "second frame 300 ms");
    CHECK(C::phaseAt(d, 3, 400) == 2 && C::phaseAt(d, 3, 599) == 2, "third frame 200 ms");
    CHECK(C::phaseAt(d, 3, 600) == 0 && C::phaseAt(d, 3, 6000 + 450) == 2, "the cycle repeats");
    CHECK(C::phaseAt({0, 0}, 2, 1) == 1, "a zero duration counts as 1 ms");
    CHECK(C::frameMs(100, 300) == 200 && C::frameMs(250, 250) == 250 && C::frameMs(300, 100) == 300, "frame ms");

    // sprite index in the dat order
    C::Shape s;
    s.width = 2;
    s.height = 2;
    s.layers = 2;
    s.patternX = 4;
    s.patternY = 1;
    s.patternZ = 1;
    s.frames = 3;
    CHECK(C::spriteIndex(s, 0, 0, 0, 0, 0) == 0, "first cell");
    CHECK(C::spriteIndex(s, 0, 2, 0, 0, 0) == ((2 * 2 + 0) * 2 + 0) * 2 + 0, "frame 0 matches the map's old index");
    CHECK(C::spriteIndex(s, 1, 0, 0, 0, 0) == 4 * 2 * 2 * 2, "a frame is one whole pattern set further");
    CHECK(C::spriteIndex(s, 2, 3, 1, 1, 1) == 3 * 32 - 1, "the last cell");
    CHECK(C::spriteIndex(s, 3, 0, 0, 0, 0) == -1 && C::spriteIndex(s, 0, 4, 0, 0, 0) == -1, "out of the shape");
    s.patternY = 2;
    CHECK(C::spriteIndex(s, 1, 0, 0, 0, 0) == 4 * 2 * 2 * 2 * 2, "pattern y counts in the frame stride");

    // look keys and labels
    CHECK(C::lookKey(130, 0) == 130 && C::lookKey(0, 2160) == -2160 && C::lookKey(0, 0) == 0, "look keys");
    CHECK(C::spawnTimeLabel(60) == "60 s" && C::spawnTimeLabel(0).empty(), "spawn time label");
    CHECK(!C::namesVisible(false, 100) && !C::namesVisible(true, 39) && C::namesVisible(true, 40), "names from 40 %");

    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("creatureanim core: all checks passed\n");
    return 0;
}
