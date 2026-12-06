// Test of src/client/chaoslightatmos.h (client base patch 0238, O895): the light map of the map atmosphere. The header is
// only in the patch; ci.yml cuts it out:
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaoslightatmos\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//     client/base-patches/0238-light-glow.patch > $d/chaoslightatmos.h && g++ -std=c++17 -I $d client/tools/chaoslightatmos_test.cpp -o $d/t && $d/t
#include <chaoslightatmos.h>

#include <cstdio>
#include <limits>

using namespace chaoslight;

static int g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        if (!(c)) {                                                                                                    \
            std::printf("FAIL line %d: %s\n", __LINE__, #c);                                                           \
            ++g_fail;                                                                                                  \
        }                                                                                                              \
    } while (0)

int main()
{
    // 1. off by default, neutral numbers
    Atmos d;
    CHECK(!d.on && d.ambientCap == 1.f && d.radius == 1.f && d.gain == 1.f && d.glow == 0.f);

    // 2. sanitize: ranges kept, NaN takes the neutral (glow NaN takes 0)
    Atmos a = sanitizeAtmos(true, 0.05f, 9.f, -1.f, 4.f);
    CHECK(a.on && a.ambientCap == 0.2f && a.radius == 1.5f && a.gain == 0.3f && a.glow == 1.f);
    const float nan = std::numeric_limits<float>::quiet_NaN();
    a = sanitizeAtmos(true, nan, nan, nan, nan);
    CHECK(a.ambientCap == 1.f && a.radius == 1.f && a.gain == 1.f && a.glow == 0.f);
    a = sanitizeAtmos(false, 0.5f, 0.78f, 1.15f, 0.2f);
    CHECK(!a.on && a.ambientCap == 0.5f && a.radius == 0.78f && a.gain == 1.15f && a.glow == 0.2f);

    // 3. capGlobal: the brightest channel at most cap * 255, colour kept; darker stays
    uint8_t r = 255, g = 200, b = 100;
    capGlobal(r, g, b, 0.5f);
    CHECK(r == 128 && g == 100 && b == 50);
    r = 60;
    g = 50;
    b = 40;
    capGlobal(r, g, b, 0.5f);
    CHECK(r == 60 && g == 50 && b == 40);
    r = g = b = 0;
    capGlobal(r, g, b, 0.3f);
    CHECK(r == 0 && g == 0 && b == 0);
    r = g = b = 255;
    capGlobal(r, g, b, 1.f);
    CHECK(r == 255 && g == 255 && b == 255);

    // 4. scaleIntensity: rounded, at least 1 for a light, 0 stays 0, at most 255
    CHECK(scaleIntensity(0, 1.5f) == 0);
    CHECK(scaleIntensity(1, 0.5f) == 1);
    CHECK(scaleIntensity(9, 0.78f) == 7);
    CHECK(scaleIntensity(6, 1.f) == 6);
    CHECK(scaleIntensity(250, 1.5f) == 255);

    // 5. gainOf: clamped to 0..1
    CHECK(gainOf(0.5f, 1.f) == 0.5f);
    CHECK(gainOf(0.8f, 1.5f) == 1.f);
    CHECK(gainOf(0.5f, 0.5f) == 0.25f);
    CHECK(gainOf(-0.2f, 1.f) == 0.f);

    // 6. glowTexel: nothing at or under the global light, a bright core glows most, never above 255, alpha 255
    uint8_t out[4];
    const uint8_t dimLight[3] = { 40, 40, 40 };
    glowTexel(dimLight, 50, 50, 50, 1.f, out);
    CHECK(out[0] == 0 && out[1] == 0 && out[2] == 0 && out[3] == 255);
    const uint8_t faint[3] = { 70, 60, 50 };
    const uint8_t core[3] = { 255, 200, 120 };
    uint8_t o1[4], o2[4];
    glowTexel(faint, 50, 50, 50, 0.5f, o1);
    glowTexel(core, 50, 50, 50, 0.5f, o2);
    CHECK(o1[0] < o2[0]);
    CHECK(o1[0] > 0);
    glowTexel(core, 0, 0, 0, 1.f, out);
    CHECK(out[0] == 255); // e = 1: k = 2.5, clamped
    glowTexel(core, 50, 50, 50, 0.f, out);
    CHECK(out[0] == 0 && out[1] == 0 && out[2] == 0);
    glowTexel(core, 50, 50, 50, 0.3f, out); // the light's colour kept: red the largest
    CHECK(out[0] >= out[1] && out[1] >= out[2]);

    if (g_fail) {
        std::printf("chaoslightatmos_test: %d failed\n", g_fail);
        return 1;
    }
    std::printf("chaoslightatmos_test: ok\n");
    return 0;
}
