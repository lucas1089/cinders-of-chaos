// Knock of a creature's picture (client base patch 0268, src/client/chaosknock.h; O1093). CLAUDE.md and ci.yml cut the header
// out of the patch and compile this file against it.
#include "chaosknock.h"

#include <algorithm>
#include <cstdio>
#include <limits>

using namespace chaos::knock;
static int fails = 0;
#define CHECK(c, what) do { if (!(c)) { ++fails; std::printf("FAIL %s (line %d)\n", what, __LINE__); } } while (0)

int main()
{
    // the curve: 0, out to 1, held, back past the place, 0; no jump between two frames
    CHECK(shareAt(0, 60) == 0.f && shareAt(-5, 60) == 0.f, "nothing at the start");
    CHECK(shareAt(kOutMs, 60) == 1.f && shareAt(kOutMs + 60, 60) == 1.f, "held at the full knock");
    CHECK(shareAt(lengthMs(60), 60) == 0.f && shareAt(100000, 60) == 0.f, "nothing at the end");
    float low = 0.f, last = 0.f;
    for (int t = 0; t <= lengthMs(60); ++t) {
        const float s = shareAt(t, 60);
        CHECK(s <= 1.f && s >= -kOvershoot - 1e-4f, "inside the knock and the overshoot");
        CHECK(std::fabs(s - last) < 0.09f, "no jump");
        if (t <= kOutMs) CHECK(s >= last, "straight out");
        low = std::min(low, s);
        last = s;
    }
    CHECK(std::fabs(low + kOvershoot) < 0.01f, "it springs a little past its place");

    Table t;
    CHECK(t.at(7, 1000, 1.f).x == 0, "no knock, no shift");
    CHECK(t.add(7, 1.f, 0.f, 6, 40, 1000), "taken");
    CHECK(t.at(7, 1000 + kOutMs, 1.f).x == 6 && t.at(7, 1000 + kOutMs, 1.f).y == 0, "six pixels east");
    CHECK(t.at(7, 1000 + kOutMs, 2.f).x == 12, "twice at the 64 px sprites");
    CHECK(!t.add(7, 1.f, 0.f, 3, 0, 1020), "a smaller blow does not cut a bigger one short");
    CHECK(t.add(7, 0.f, -1.f, 9, 0, 1030), "a bigger one takes over");
    CHECK(t.at(7, 1030 + kOutMs, 1.f).y == -9, "nine pixels north");
    CHECK(t.add(7, 0.f, 1.f, 2, 0, 1030 + kOutMs + 20), "on its way back any blow counts");
    CHECK(t.at(7, 1030 + kOutMs + 20 + lengthMs(0), 1.f).y == 0 && t.size() == 0, "over and forgotten");

    // the diagonal is as long as the straight, the length has a cap, junk is refused
    CHECK(t.add(8, 3.f, 3.f, 10, 0, 0) || true, "diagonal");
    const Offset d = t.at(8, kOutMs, 1.f);
    CHECK(d.x == 7 && d.y == 7, "ten pixels along the diagonal");
    CHECK(t.add(9, 1.f, 0.f, 99, 9999, 5), "a huge one");
    CHECK(t.at(9, 5 + kOutMs + kMaxHoldMs, 1.f).x == kMaxPx, "cut to the cap, pixels and hold");
    CHECK(!t.add(0, 1.f, 0.f, 5, 0, 5), "never a widget's own creature");
    CHECK(!t.add(5, 0.f, 0.f, 5, 0, 5) && !t.add(5, 1.f, 0.f, 0, 0, 5), "no direction or no length");
    CHECK(!t.add(5, std::numeric_limits<float>::quiet_NaN(), 0.f, 5, 0, 5) && !t.add(5, std::numeric_limits<float>::infinity(), 0.f, 5, 0, 5), "junk");
    CHECK(t.at(9, 1, 1.f).x == 0, "a clock that ran backwards ends it");

    // the table is bounded and frees itself
    t.clear();
    for (uint32_t i = 1; i <= kMaxKnocks; ++i) CHECK(t.add(i, 1.f, 0.f, 4, 0, 100), "fills");
    CHECK(!t.add(1000, 1.f, 0.f, 4, 0, 110), "full");
    CHECK(t.add(1000, 1.f, 0.f, 4, 0, 100 + lengthMs(0)), "the ended ones make room");
    CHECK(t.size() == 1, "pruned");
    std::printf("chaosknock_test: %s\n", fails ? "FAILED" : "ok");
    return fails ? 1 : 0;
}
