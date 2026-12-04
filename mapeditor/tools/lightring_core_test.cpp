// Test of the light strength core of the map editor: cinderslightring.h, cut from
// mapeditor/patches/0058-light-strength-overlay.patch. Run from the repository root.

#include "cinderslightring.h"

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

namespace L = cinders_lightring;

static bool near(double a, double b) { return std::fabs(a - b) < 1e-9; }

int main()
{
    // the colour cube: 36 r + 6 g + b, steps of 51
    L::Rgb c = L::colour(215);
    CHECK(c.r == 255 && c.g == 255 && c.b == 255, "215 is white");
    c = L::colour(199);
    CHECK(c.r == 255 && c.g == 153 && c.b == 51, "199 is orange (5, 3, 1)");
    c = L::colour(5);
    CHECK(c.r == 0 && c.g == 0 && c.b == 255, "5 is blue");
    c = L::colour(0);
    CHECK(c.r == 255 && c.g == 255 && c.b == 255, "0 (no colour) is drawn white");
    c = L::colour(216);
    CHECK(c.r == 255 && c.g == 255 && c.b == 255, "out of range is white");

    // no light, no ring
    CHECK(!L::ring(0, 206).ok && !L::ring(-3, 206).ok, "level 0 or less gives none");

    // radius and label
    L::Ring r = L::ring(4, 199);
    CHECK(r.ok && r.level == 4 && r.radiusTiles == 4 && r.label == "4", "level 4: radius 4, label 4");
    CHECK(r.rgb.r == 255 && r.rgb.g == 153 && r.rgb.b == 51, "the ring takes the light's colour");
    L::Ring big = L::ring(40, 215);
    CHECK(big.radiusTiles == L::kMaxRadius && big.label == "40", "radius held to 12, the label keeps the level");
    CHECK(L::ring(1, 215).radiusTiles == 1, "level 1: one tile");

    // alpha: stronger light, stronger centre, held to 0.55
    CHECK(L::ring(1, 215).centreAlpha < L::ring(6, 215).centreAlpha, "a stronger light is brighter");
    CHECK(near(L::ring(10, 215).centreAlpha, 0.55) && near(big.centreAlpha, 0.55), "centre alpha held to 0.55");
    CHECK(near(L::ring(1, 215).centreAlpha, 0.235), "level 1 centre alpha");

    // the disc fades to nothing at the radius
    CHECK(near(L::alphaAt(r, 0), r.centreAlpha), "full at the source");
    CHECK(L::alphaAt(r, 2) < r.centreAlpha && L::alphaAt(r, 2) > 0, "fading on the way");
    CHECK(near(L::alphaAt(r, 4.5), 0) && near(L::alphaAt(r, 9), 0), "nothing at and past the edge");
    CHECK(near(L::alphaAt(L::Ring{}, 0), 0), "no ring, no alpha");

    // styles
    CHECK(L::drawsDisc(0) && L::drawsNumber(0), "style 0 both");
    CHECK(L::drawsDisc(1) && !L::drawsNumber(1), "style 1 ring only");
    CHECK(!L::drawsDisc(2) && L::drawsNumber(2), "style 2 number only");
    CHECK(L::clampStyle(7) == 0 && L::clampStyle(-1) == 0, "unknown style is both");

    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("lightring core: all checks passed\n");
    return 0;
}
