// Test of chaosdiagstep.h (base patch 0251, O1005): a player's diagonal step in a straight step's time while the server
// says playerDiagonalSameStep (server src-patch 0101), 7/5 of it without that (base patch 0029).
// Build: d=$(mktemp -d); for h in 0250-continuous-walking:chaosfreestep.h 0251-diagonal-same-step:chaosdiagstep.h; do
//   awk -v f="${h#*:}" '$0 == "+++ b/src/client/" f {p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//   client/base-patches/${h%%:*}.patch > $d/${h#*:}; done &&
//   g++ -std=c++17 -Wall -Wextra -Werror -I $d client/tools/chaosdiagstep_test.cpp -o $d/t && $d/t
// Besides the header's rules, a millisecond model of a held diagonal key through the send gate of base patch 0250
// (chaosfreestep.h): the client's step time comes from playerDiagonal, the server's cooldown from its own rule. With the
// flag matching the server the client sends a step the moment the server's cooldown ends (no stand, never early); with
// the stock 7/5 against a server of the same step it stands 2/5 of a step on every tile (the stutter of O1005).
#include "chaosdiagstep.h"
#include "chaosfreestep.h"

#include <cstdint>
#include <cstdio>

using namespace chaos;

static int g_fail = 0, g_checks = 0;
static void check(bool ok, const char* what)
{
    ++g_checks;
    if (!ok) {
        ++g_fail;
        std::printf("FAIL %s\n", what);
    }
}

// the server's rule, as src-patch 0101 writes it (ChaosFreestep::playerDiagonalStep)
static int64_t serverDiagonal(int64_t straight, bool sameStep, int64_t num, int64_t den)
{
    if (sameStep || den <= 0)
        return straight;
    return straight * num / den;
}

struct Run {
    int steps = 0;       // steps the server walked
    int early = 0;       // steps that reached the server before its cooldown ended (queued there)
    int64_t standMs = 0; // time the server stood ready while the client had not sent the next step yet
};

// a held diagonal key for totalMs; network one way latencyMs; clientSame / serverSame: the flags of both sides
static Run heldDiagonal(int straight, bool clientSame, bool serverSame, int latencyMs, int totalMs)
{
    const freestep::Config cfg;
    freestep::State st;
    Run r;
    const int clientStep = diagstep::playerDiagonal(straight, clientSame, 7, 5);
    const int64_t serverStep = serverDiagonal(straight, serverSame, 7, 5);
    int64_t serverReady = 0;  // the server may walk the next step from this time
    int64_t confirmAt[64] = {};
    int pending = 0, head = 0, tail = 0;
    for (int64_t now = 0; now < totalMs; ++now) {
        // the server's 0x6D of the oldest step arrives
        while (pending > 0 && confirmAt[head % 64] <= now) {
            ++head;
            --pending;
        }
        freestep::sync(st, (std::size_t)pending, now);
        if (freestep::gate(st, (std::size_t)pending, now, cfg).gate != freestep::Gate::Go)
            continue;
        freestep::noteSend(st, now, clientStep, true, cfg);
        const int64_t arrive = now + latencyMs;
        int64_t walk = arrive;
        if (arrive < serverReady) {
            ++r.early;
            walk = serverReady;
        } else if (r.steps > 0) {
            r.standMs += arrive - serverReady;
        }
        serverReady = walk + serverStep;
        ++r.steps;
        confirmAt[tail % 64] = walk + latencyMs;
        ++tail;
        ++pending;
        st.pendingAt.push_back(now);
    }
    return r;
}

int main()
{
    // ---------------------------------------------------------------- the rule
    check(diagstep::playerDiagonal(200, false, 7, 5) == 280, "7/5 without the flag");
    check(diagstep::playerDiagonal(200, true, 7, 5) == 200, "a straight step with the flag");
    check(diagstep::playerDiagonal(170, false, 7, 5) == 238, "7/5 truncated as the server does (170 -> 238)");
    check(diagstep::playerDiagonal(170, false, 7, 0) == 170, "a zero denominator gives the straight step");
    for (int s = 10; s <= 1000; s += 10) {
        for (int same = 0; same < 2; ++same) {
            if (diagstep::playerDiagonal(s, same != 0, 7, 5) != serverDiagonal(s, same != 0, 7, 5))
                check(false, "the client rule equals the server's playerDiagonalStep");
        }
    }
    check(diagstep::pathCost(false) == 1.4f, "path cost 1.4 without the flag (0029)");
    check(diagstep::pathCost(true) > 1.0f, "with the flag a diagonal still costs a hair more than a straight step");
    check(diagstep::pathCost(true) < 1.4f, "and less than before");
    check(2.0f * 1.0f > diagstep::pathCost(true) + 0.5f, "a diagonal beats two straight steps by far");

    // ---------------------------------------------------------------- a held diagonal key through the 0250 gate
    for (int straight : {120, 170, 230, 400}) {
        for (int lat : {20, 60, 140}) {
            // the 0250 window (2 steps ahead) covers a round trip up to two step times; a longer one waits for 0x6D there
            if (2 * lat >= 2 * straight)
                continue;
            const Run same = heldDiagonal(straight, true, true, lat, 20000);
            const Run stock = heldDiagonal(straight, false, true, lat, 20000);
            const Run old = heldDiagonal(straight, false, false, lat, 20000);
            char what[160];
            std::snprintf(what, sizeof what, "flag on, server same step (%d ms, %d ms): no step early", straight, lat);
            check(same.early == 0, what);
            std::snprintf(what, sizeof what, "flag on, server same step (%d ms, %d ms): no stand between steps", straight, lat);
            check(same.standMs <= same.steps, what);
            std::snprintf(what, sizeof what, "flag on (%d ms, %d ms): a step every straight step time", straight, lat);
            check(same.steps >= 20000 / straight - 2, what);
            std::snprintf(what, sizeof what, "stock 7/5 against the same step (%d ms, %d ms): stands 2/5 a step", straight, lat);
            check(stock.standMs >= (int64_t)(stock.steps - 1) * (straight * 2 / 5) - stock.steps, what);
            std::snprintf(what, sizeof what, "stock 7/5 against the same step (%d ms, %d ms): fewer steps", straight, lat);
            check(stock.steps < same.steps, what);
            std::snprintf(what, sizeof what, "flag off, server 7/5 (%d ms, %d ms): as before, nothing early", straight, lat);
            check(old.early == 0 && old.standMs <= old.steps, what);
        }
    }
    // the flag must follow the server: on against a 7/5 server the client sends early and the server queues each step
    const Run wrong = heldDiagonal(200, true, false, 60, 10000);
    check(wrong.early > 0, "flag on against a 7/5 server: steps arrive early (why the client waits for opcode 112)");

    std::printf("chaosdiagstep: %d checks, %d failures\n", g_checks, g_fail);
    return g_fail ? 1 : 0;
}
