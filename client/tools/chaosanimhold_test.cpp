// Unit test of the per-creature animation hold of hit stop (base patch 0231, O872, client/BASE.md "0231").
//   g++ -std=c++17 -I DIR client/tools/chaosanimhold_test.cpp -o t   (DIR holds chaosanimhold.h, extracted from the patch)
// Checks: a hold catches the walk frame of its first draw and gives it back until it ends, then the live frame again; a new
// hold keeps the caught frame and the later end; 0 ms lets go; the cap of 250 ms; id 0 never held; the table cap and prune;
// the glue functions on the real clock.
#include "chaosanimhold.h"
#include <cstdio>

using namespace chaos::animhold;

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { ++failures; std::printf("FAIL line %d: %s  ", __LINE__, #cond); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

int main()
{
    Table t;
    int phase = 3;
    CHECK(!t.phaseAt(7, 1000, phase) && phase == 3, "nothing held: the live frame %d", phase);
    CHECK(t.hold(7, 50, 1000), "a hold of 50 ms");
    CHECK(t.remaining(7, 1000) == 50, "50 ms left: %d", t.remaining(7, 1000));
    phase = 2;
    CHECK(t.phaseAt(7, 1010, phase) && phase == 2, "the first draw catches the live frame 2: %d", phase);
    phase = 5;
    CHECK(t.phaseAt(7, 1040, phase) && phase == 2, "later draws keep frame 2, not the live 5: %d", phase);
    phase = 6;
    CHECK(!t.phaseAt(7, 1050, phase) && phase == 6, "at the end the live frame comes back: %d", phase);
    CHECK(t.size() == 0, "an ended hold is dropped at its draw");

    // a second hold during the first keeps the caught frame and ends at the later end
    t.hold(9, 40, 2000);
    phase = 1;
    t.phaseAt(9, 2001, phase);
    CHECK(t.hold(9, 60, 2020), "held again");
    CHECK(t.remaining(9, 2020) == 60, "the later end: %d", t.remaining(9, 2020));
    phase = 4;
    CHECK(t.phaseAt(9, 2070, phase) && phase == 1, "still the first caught frame: %d", phase);
    CHECK(t.hold(9, 5, 2071) && t.remaining(9, 2071) == 9, "a shorter hold never cuts the end: %d", t.remaining(9, 2071));
    CHECK(!t.hold(9, 0, 2072) && t.remaining(9, 2072) == 0, "0 ms lets go");
    CHECK(!t.hold(9, -5, 2072), "a negative hold lets go");

    // a creature held after an old hold ended catches a new frame
    t.hold(11, 30, 3000);
    phase = 1;
    t.phaseAt(11, 3001, phase);
    t.hold(11, 30, 3100);
    phase = 7;
    CHECK(t.phaseAt(11, 3101, phase) && phase == 7, "a fresh hold catches the frame of its own first draw: %d", phase);

    // a negative live frame (no walk) draws frame 0
    t.hold(12, 30, 4000);
    phase = -1;
    CHECK(t.phaseAt(12, 4001, phase) && phase == 0, "no walk frame: 0, got %d", phase);

    // caps
    CHECK(t.hold(13, 5000, 5000) && t.remaining(13, 5000) == kMaxMs, "the cap of %d ms: %d", kMaxMs, t.remaining(13, 5000));
    CHECK(!t.hold(0, 50, 5000) && t.remaining(0, 5000) == 0, "id 0 is never held");

    Table full;
    for (uint32_t i = 1; i <= kMaxHolds; ++i)
        full.hold(i, 100, 6000);
    CHECK(full.size() == kMaxHolds, "full: %zu", full.size());
    CHECK(!full.hold(100000, 100, 6050), "a full table refuses a new creature");
    CHECK(full.hold(5, 100, 6050), "a held creature may still be held again");
    CHECK(full.hold(100000, 100, 6200) && full.size() == 1, "ended holds are pruned to make room: %zu", full.size());
    full.clear();
    CHECK(full.size() == 0, "clear");

    // the glue on the real clock
    clear();
    phase = 4;
    CHECK(!phaseFor(21, phase) && phase == 4, "glue: nothing held");
    CHECK(hold(21, 200), "glue: hold");
    CHECK(remaining(21) > 0 && remaining(21) <= 200, "glue: remaining %d", remaining(21));
    CHECK(phaseFor(21, phase) && phase == 4, "glue: the caught frame %d", phase);
    phase = 9;
    CHECK(phaseFor(21, phase) && phase == 4, "glue: kept %d", phase);
    CHECK(!hold(21, 0) && remaining(21) == 0, "glue: let go");
    clear();

    if (failures) {
        std::printf("%d failed\n", failures);
        return 1;
    }
    std::printf("chaosanimhold tests: ok\n");
    return 0;
}
