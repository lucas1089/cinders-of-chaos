// Test of "Regenerate checked" of the full hunt: cinderslayerregen.h (patch 0171, O884). Two synthetic runs of one
// hunt (a mountain block in another place in each): the closure ties mountain, tunnels and stairs together, ground
// alone changes only cells that are ground in both runs, a new mountain brings its cells, its floor above and the
// ground the old mountain covered, spawns follow their own cells, the merge writes only what differs, the labels.

#include "cinderslayerregen.h"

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

namespace L = cinders_layerregen;

constexpr int W = 10, H = 6;

// a run: ground everywhere, a mountain box x0..x0+2, y 1..3 with a tunnel cell in the middle and a stairs cell
static std::vector<L::FloorStages> run(int x0)
{
    std::vector<L::FloorStages> f(2);
    for (auto &fl : f) {
        fl.stage.assign(W * H, L::Ground);
        fl.on.assign(W * H, 1);
    }
    f[1].on.assign(W * H, 0);
    for (int y = 1; y <= 3; ++y)
        for (int x = x0; x <= x0 + 2; ++x) {
            f[0].stage[y * W + x] = L::Mountain;
            f[1].stage[y * W + x] = L::Mountain;
            f[1].on[y * W + x] = 1;
        }
    f[0].stage[2 * W + x0 + 1] = L::Tunnels;
    f[0].stage[3 * W + x0 + 1] = L::Stairs;
    return f;
}

static void testClosure()
{
    CHECK(L::closure(L::bit(L::Tunnels)) == L::kMountainBlock, "tunnels redo the mountain and its stairs");
    CHECK(L::closure(L::bit(L::Ground)) == L::bit(L::Ground), "ground alone");
    CHECK(L::closure(L::bit(L::Spawns)) == L::bit(L::Spawns), "spawns alone");
    CHECK(L::closure(0xffu) == 0x1fu, "only the five stages");
}

static void testGroundOnly()
{
    const auto a = run(1), b = run(6);
    const L::Plan p = L::plan(a, b, L::bit(L::Ground));
    CHECK(p.take[0][1 * W + 2] == 0, "the kept mountain is not touched");
    CHECK(p.take[0][1 * W + 7] == 0, "where the new mountain would be, the old ground stays");
    CHECK(p.take[0][0] == 1, "ground in both runs: new");
    for (int i = 0; i < W * H; ++i) CHECK(p.take[1][i] == 0, "the floor above stays");
}

static void testMountain()
{
    const auto a = run(1), b = run(6);
    const L::Plan p = L::plan(a, b, L::bit(L::Stairs));
    CHECK(p.stages == L::kMountainBlock, "stairs pull the mountain in");
    CHECK(p.take[0][1 * W + 2] == 1, "the old mountain's cells take the new run's ground");
    CHECK(p.take[0][1 * W + 7] == 1, "the new mountain comes");
    CHECK(p.take[0][0] == 0, "the ground round stays (ground not checked)");
    CHECK(p.take[1][1 * W + 7] == 1 && p.take[1][1 * W + 2] == 1, "the floor above comes from the new run");
    const L::Plan q = L::plan(a, b, L::bit(L::Mountain) | L::bit(L::Ground));
    CHECK(q.take[0][0] == 1, "with ground checked the ground comes too");
}

static void testSpawns()
{
    const auto a = run(1), b = run(6);
    const std::vector<L::SpawnRef> olds{{0, 0, 0}, {2, 2, 1}, {8, 0, 0}}, news{{0, 5, 0}, {7, 2, 1}, {2, 2, 0}};
    std::vector<uint8_t> ko, kn;
    // spawns only: the new ones on plain ground in both runs; not the one on the kept mountain's top
    L::spawns(L::plan(a, b, L::bit(L::Spawns)), W, a, b, olds, news, ko, kn);
    CHECK(ko == std::vector<uint8_t>({0, 0, 0}), "the old spawns go");
    CHECK(kn[0] == 1, "a new spawn on ground in both runs stays");
    CHECK(kn[1] == 0, "a new spawn on a top the old mountain does not have goes");
    CHECK(kn[2] == 0, "a new spawn inside the kept mountain goes");
    // mountain only: old spawns off the new mountain stay, the new mountain's spawns come
    L::spawns(L::plan(a, b, L::bit(L::Mountain)), W, a, b, olds, news, ko, kn);
    CHECK(ko[0] == 1 && ko[2] == 1, "old spawns on kept ground stay");
    CHECK(ko[1] == 0, "the old top's spawn goes with its mountain");
    CHECK(kn[1] == 1, "the new top's spawn comes");
    CHECK(kn[0] == 0, "a new spawn on kept ground does not double the old ones");
}

static void testMerge()
{
    const auto a = run(1), b = run(6);
    std::vector<std::vector<int>> oldCells(2, std::vector<int>(W * H, 1)), newCells(2, std::vector<int>(W * H, 1));
    newCells[0][0] = 2;
    newCells[0][1 * W + 7] = 9;
    const L::Plan p = L::plan(a, b, L::bit(L::Mountain));
    const auto changed = L::merge(p, oldCells, newCells, [](int x, int y) { return x == y; });
    CHECK(changed.size() == 1 && changed[0].second == 1 * W + 7, "only the cell that differs and is taken");
    CHECK(oldCells[0][0] == 1, "a cell not taken keeps its value");
    CHECK(L::summary(p.stages, 17, 12, 3, false) == "Regenerated: mountain, tunnels, stairs (seed 17), 12 tiles, 3 spawns.",
          "summary EN: " + L::summary(p.stages, 17, 12, 3, false));
    CHECK(L::summary(p.stages, 17, 12, 3, true).find("Regenerado: montanha, túneis, escadas") == 0, "summary pt-BR");
    CHECK(L::summary(0, 1, 0, 0, true) == "Nada marcado.", "nothing checked");
}

// Generate here's ticks, stages read back and the next seed (O884 follow-up)
static void testHere()
{
    const auto ticks = L::hereTicks();
    CHECK(ticks.size() == 3 && ticks[0].bits == L::bit(L::Ground) && ticks[1].bits == L::kMountainBlock && ticks[2].bits == L::bit(L::Spawns),
          "three ticks over the stages");
    CHECK(L::stageOf(true, true) == L::Stairs && L::stageOf(false, true) == L::Mountain && L::stageOf(false, false) == L::Ground,
          "stages read back");
    const long long a = L::reseed(861, 1), b = L::reseed(861, 2);
    CHECK(a >= 1 && a <= 2147483647LL && a != 861 && a != b && L::reseed(861, 1) == a, "a new seed per run, the same for the same run");
    CHECK(std::string(L::buttonLabel().pt) == "Refazer marcados", "button pt-BR");
}

int main()
{
    testHere();
    testClosure();
    testGroundOnly();
    testMountain();
    testSpawns();
    testMerge();
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("layerregen core: all checks passed\n");
    return 0;
}
