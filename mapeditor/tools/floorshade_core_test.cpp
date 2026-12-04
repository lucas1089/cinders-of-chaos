// Test of the floor shade and draw-below core of the map editor: cindersfloorshade.h, cut from
// mapeditor/patches/0057-floors-above-shaded-draw-below.patch. Run from the repository root.

#include "cindersfloorshade.h"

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

namespace F = cinders_floorshade;

static bool near(float a, float b) { return std::fabs(a - b) < 1e-5f; }

int main()
{
    // darkness 0-90 %, the colour factor
    CHECK(F::clampDarkness(-10) == 0 && F::clampDarkness(95) == 90 && F::clampDarkness(40) == 40, "darkness clamp");
    CHECK(near(F::shadeFactor(0), 1.0f), "0 % keeps the colours");
    CHECK(near(F::shadeFactor(50), 0.5f), "50 % halves them");
    CHECK(near(F::shadeFactor(90), 0.1f), "90 % is the darkest");
    CHECK(near(F::shadeFactor(100), 0.1f), "above 90 % is 90 %");

    // off: nothing above
    for (int z = 0; z <= 15; ++z) CHECK(F::topShadedFloor(z, false) == -1, "off draws nothing above");

    // the surface: two floors above, never above 0
    CHECK(F::topShadedFloor(7, true) == 5, "floor 7 shows 6 and 5");
    CHECK(F::shadedFloorCount(7, true) == 2, "two floors above 7");
    CHECK(F::topShadedFloor(1, true) == 0, "floor 1 shows 0 only");
    CHECK(F::shadedFloorCount(1, true) == 1, "one floor above 1");
    CHECK(F::topShadedFloor(0, true) == -1, "nothing above floor 0");

    // the underground: inside 8-15 only
    CHECK(F::topShadedFloor(8, true) == -1, "the surface never shows from floor 8");
    CHECK(F::topShadedFloor(9, true) == 8, "floor 9 shows 8 only");
    CHECK(F::topShadedFloor(12, true) == 10, "floor 12 shows 11 and 10");
    CHECK(F::topShadedFloor(16, true) == -1 && F::topShadedFloor(-1, true) == -1, "out of range");

    // the shift is the one of the floors below, the other way
    CHECK(F::floorShiftPx(6, 7) == -32 && F::floorShiftPx(5, 7) == -64 && F::floorShiftPx(8, 7) == 32, "shift");

    // draw on floor below: z + 1, same x, y, offset -2..2
    F::Target t = F::belowTarget(100, 200, 7, 0, 0);
    CHECK(t.ok && t.x == 100 && t.y == 200 && t.z == 8, "no offset by default");
    t = F::belowTarget(100, 200, 7, 1, -2);
    CHECK(t.ok && t.x == 101 && t.y == 198 && t.z == 8, "offset");
    t = F::belowTarget(100, 200, 7, 9, -9);
    CHECK(t.ok && t.x == 102 && t.y == 198, "offset clamped to 2");
    CHECK(!F::belowTarget(100, 200, 15, 0, 0).ok, "nothing below 15");
    CHECK(!F::belowTarget(0, 0, 7, -1, 0).ok, "off the map edge");
    CHECK(F::belowTarget(5, 5, 0, 0, 0).z == 1, "from floor 0 to 1");
    CHECK(F::clampOffset(-3) == -2 && F::clampOffset(3) == 2 && F::clampOffset(0) == 0, "offset clamp");

    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("floorshade core: all checks passed\n");
    return 0;
}
