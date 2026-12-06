// Test of src/framework/graphics/chaosmapatmos.h (client base patch 0237, O895): the map atmosphere's values clamped and
// turned into the shader's uniforms. The header is only in the patch; ci.yml cuts it out:
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/framework\/graphics\/chaosmapatmos\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//     client/base-patches/0237-map-atmosphere.patch > $d/chaosmapatmos.h && g++ -std=c++17 -I $d client/tools/chaosmapatmos_test.cpp -o $d/t && $d/t
#include <chaosmapatmos.h>

#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>

using namespace chaosatmos;

static int g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        if (!(c)) {                                                                                                    \
            std::printf("FAIL line %d: %s\n", __LINE__, #c);                                                           \
            ++g_fail;                                                                                                  \
        }                                                                                                              \
    } while (0)

static bool near(double a, double b, double eps = 1e-5) { return std::fabs(a - b) <= eps; }

int main()
{
    // 1. the table: neutral inside its range, lo <= hi
    for (int i = 0; i < kValues; ++i) {
        const Limit& l = limit(i);
        CHECK(l.lo <= l.neutral && l.neutral <= l.hi);
        CHECK(l.lo <= l.hi);
    }
    CHECK(&limit(-3) == &limit(0));
    CHECK(&limit(99) == &limit(kValues - 1));

    // 2. clamp: in range kept, out of range cut, NaN takes the neutral
    CHECK(clampValue(3, 0.5f) == 0.5f);
    CHECK(clampValue(3, 2.f) == 0.8f); // fog alpha at most 0.8
    CHECK(clampValue(0, -1.f) == 0.f);
    CHECK(clampValue(20, 9.f) == 2.f); // gamma at most 2
    CHECK(clampValue(20, 0.1f) == 0.5f);
    const float nan = std::numeric_limits<float>::quiet_NaN();
    CHECK(clampValue(19, nan) == 1.f); // exposure neutral 1
    CHECK(clampValue(0, nan) == 0.f);

    // 3. sanitize: a short list fills the rest with neutrals; lo < hi kept
    float v[kValues];
    sanitize({}, v);
    for (int i = 0; i < kValues; ++i)
        CHECK(v[i] == limit(i).neutral);
    CHECK(v[5] == 1.f && v[15] == 1.f && v[17] == 1.f && v[19] == 1.f && v[20] == 1.f && v[28] == 1.f);
    std::vector<float> in(kValues, 0.f);
    in[4] = 0.6f;
    in[5] = 0.3f; // hi under lo
    sanitize(in, v);
    CHECK(v[5] >= v[4] + 0.01f - 1e-6f);
    in[4] = 1.f;
    in[5] = 1.f; // both at the top: hi rises past 1 (its limit is 1.5)
    sanitize(in, v);
    CHECK(near(v[5], 1.01f));
    std::vector<float> big(60, 100.f);
    sanitize(big, v); // longer than kValues: the extra values ignored, all clamped
    for (int i = 0; i < kValues; ++i)
        CHECK(v[i] <= limit(i).hi + 0.011f);

    // 4. fract01
    CHECK(near(fract01(3.25), 0.25));
    CHECK(near(fract01(-0.25), 0.75));
    CHECK(fract01(5.0) == 0.f);
    CHECK(fract01(-1e-18) >= 0.f && fract01(-1e-18) < 1.f);

    // 5. frame: the fog origin is anchored to the world: a world point keeps its noise uv when the camera moves a tile
    sanitize({}, v);
    v[32] = 0.05f; // fog 1 scale
    v[35] = 0.021f; // fog 2 scale
    Origin o;
    o.tileX = 32000;
    o.tileY = 31000;
    o.texelsPerTile = 32.f;
    o.tilesW = 30;
    o.tilesH = 22;
    float u[kUniforms][4];
    frame(v, 0, o, u);
    CHECK(near(u[1][0], 0.05 / 32.0));
    CHECK(near(u[1][1], 0.021 / 32.0));
    CHECK(near(u[1][2], 1.0 / (32.0 * 30)));
    CHECK(near(u[1][3], 1.0 / (32.0 * 22)));
    // world tile X 32010 is texel 320 from origin 32000 and texel 288 from origin 32001: the same noise uv (mod 1)
    const double uvA = u[0][0] + 320 * u[1][0];
    const double uvA2 = u[0][2] + 320 * u[1][1];
    o.tileX = 32001;
    frame(v, 0, o, u);
    CHECK(near(fract01(uvA), fract01(u[0][0] + 288 * u[1][0]), 1e-4));
    CHECK(near(fract01(uvA2), fract01(u[0][2] + 288 * u[1][1]), 1e-4));
    // far from 0, 0 and after ten hours the numbers stay in 0..1
    o.tileX = 65000;
    o.tileY = 65000;
    v[33] = 0.003f;
    frame(v, 3600000LL * 10, o, u);
    for (int j = 0; j < 4; ++j)
        CHECK(u[0][j] >= 0.f && u[0][j] < 1.f);

    // 6. drift moves the origin with the clock: 1 s at drift 0.01 adds 0.01
    v[33] = 0.01f;
    o.tileX = 0;
    o.tileY = 0;
    frame(v, 0, o, u);
    const float d0 = u[0][0];
    frame(v, 1000, o, u);
    CHECK(near(fract01(u[0][0] - d0 + 1.0), 0.01, 1e-5));

    // 7. the values become u_Atmos0..7 in order; value 29 (sway) becomes amp * sin(t * 0.4)
    for (int i = 0; i < 32; ++i)
        v[i] = clampValue(i, 0.01f * (i + 1));
    v[29] = 0.02f;
    frame(v, 0, o, u);
    for (int i = 0; i < 8; ++i)
        for (int j = 0; j < 4; ++j)
            if (!(i == 7 && j == 1))
                CHECK(u[2 + i][j] == v[i * 4 + j]);
    CHECK(near(u[9][1], 0.0));
    frame(v, 3927, o, u); // t * 0.4 = pi / 2
    CHECK(near(u[9][1], 0.02, 1e-4));

    // 8. shimmer phase and grain seed
    v[38] = 0.25f;
    frame(v, 2000, o, u);
    CHECK(u[10][0] == 0.f);
    CHECK(near(u[10][1], 0.5));
    frame(v, 0, o, u);
    CHECK(u[10][2] == 0.f && u[10][3] == 0.f);
    frame(v, 33, o, u);
    CHECK(near(u[10][2], 37.0 / 256.0) && near(u[10][3], 91.0 / 256.0));
    frame(v, 33 * 8, o, u); // eight frames later the pattern repeats
    CHECK(u[10][2] == 0.f && u[10][3] == 0.f);

    // 9. a bad origin does not divide by zero
    Origin bad;
    bad.texelsPerTile = 0.f;
    bad.tilesW = 0;
    bad.tilesH = -1;
    frame(v, 0, bad, u);
    CHECK(std::isfinite(u[1][0]) && std::isfinite(u[1][2]) && std::isfinite(u[1][3]));

    // 10. the water mask
    CHECK(maskOf(1) == 255);
    CHECK(maskOf(2) == 0); // lava is not low water
    CHECK(maskOf(0) == 0);

    if (g_fail) {
        std::printf("chaosmapatmos_test: %d failed\n", g_fail);
        return 1;
    }
    std::printf("chaosmapatmos_test: ok\n");
    return 0;
}
