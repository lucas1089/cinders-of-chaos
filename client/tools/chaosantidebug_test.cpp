// Test of src/client/chaosantidebug.h (client base patch 0225, O828): the anti-debug verdict from the probes' inputs.
// The header is only in the patch; ci.yml cuts it out:
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaosantidebug\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//     < client/base-patches/0225-anti-debug.patch > $d/chaosantidebug.h && g++ -std=c++17 -I $d client/tools/chaosantidebug_test.cpp -o $d/t && $d/t
#include <chaosantidebug.h>

#include <cstdio>
#include <cstdlib>

using namespace chaosantidebug;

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
    // 1. TracerPid of /proc/self/status
    CHECK(parseTracerPid("Name:\tclient\nState:\tR\nTracerPid:\t0\nUid:\t1000\n") == 0);
    CHECK(parseTracerPid("Name:\tclient\nTracerPid:\t4242\n") == 4242);
    CHECK(parseTracerPid("TracerPid: 17") == 17);
    CHECK(parseTracerPid("TracerPid:\t12\r\n") == 12);
    CHECK(parseTracerPid("Name:\tclient\n") == -1);
    CHECK(parseTracerPid("") == -1);
    CHECK(parseTracerPid("TracerPid:\t\n") == -1);
    CHECK(parseTracerPid("TracerPid:\tx1\n") == -1);
    CHECK(parseTracerPid("TracerPid:\t12x\n") == -1);
    CHECK(parseTracerPid("TracerPid:\t99999999999999999999\n") == -1);
    CHECK(parseTracerPid("XTracerPid:\t5\nTracerPid:\t6\n") == 6); // only a line that starts with the key

    // 2. nothing known: clean
    Inputs none;
    CHECK(decide(none).verdict == Verdict::Clean);
    CHECK(summary(decide(none)) == "clean");

    // 3. each strong signal alone: debugger
    {
        Inputs a; a.isDebuggerPresent = Tri::Yes;
        CHECK(decide(a).verdict == Verdict::Debugger);
        CHECK(summary(decide(a)) == "debugger:present");
        Inputs b; b.remoteDebugger = Tri::Yes;
        CHECK(summary(decide(b)) == "debugger:remote");
        Inputs c; c.pebBeingDebugged = Tri::Yes;
        CHECK(summary(decide(c)) == "debugger:peb");
        Inputs d; d.tracerPid = 311;
        CHECK(summary(decide(d)) == "debugger:tracer");
        Inputs e; e.isDebuggerPresent = Tri::Yes; e.pebBeingDebugged = Tri::Yes; e.tracerPid = 9;
        CHECK(summary(decide(e)) == "debugger:present,peb,tracer");
    }
    // a normal Windows player: every probe answered No
    {
        Inputs w; w.isDebuggerPresent = Tri::No; w.remoteDebugger = Tri::No; w.pebBeingDebugged = Tri::No;
        w.timingNs = { 30000, 25000, 27000 };
        CHECK(decide(w).verdict == Verdict::Clean);
    }
    // a normal Linux player: TracerPid 0, the probe attached
    {
        Inputs l; l.tracerPid = 0; l.probe = Probe::Attached; l.timingNs = { 20000, 21000, 19000 };
        CHECK(decide(l).verdict == Verdict::Clean);
    }

    // 4. timing: the fastest of at least 3 runs over 250 ms; weak only
    Rules rules;
    CHECK(!timingOver({}, rules));
    CHECK(!timingOver({ 900000000, 900000000 }, rules));                  // too few runs
    CHECK(!timingOver({ 900000000, 20000, 900000000 }, rules));           // one fast run: a scheduler hiccup
    CHECK(timingOver({ 300000000, 400000000, 260000000 }, rules));        // every run slow: single stepping
    CHECK(!timingOver({ 250000000, 250000000, 250000000 }, rules));       // the budget itself is not over
    CHECK(!timingOver({ 300000000, -1, 400000000 }, rules));              // a clock going backwards: no conclusion
    {
        Inputs t; t.timingNs = { 300000000, 400000000, 260000000 };
        CHECK(decide(t).verdict == Verdict::Suspect);
        CHECK(summary(decide(t)) == "suspect:timing");
        t.tracerPid = 7;
        CHECK(summary(decide(t)) == "debugger:tracer,timing"); // a strong signal wins, the weak one is still named
    }

    // 5. the self-attach probe: a refusal only counts when /proc could not tell, and then only as suspect
    {
        Inputs p; p.probe = Probe::Refused; p.tracerPid = 0; // Yama ptrace_scope 2-3 or a container: normal
        CHECK(decide(p).verdict == Verdict::Clean);
        p.tracerPid = -1;
        CHECK(summary(decide(p)) == "suspect:probe");
        p.probe = Probe::TimedOut;
        CHECK(decide(p).verdict == Verdict::Clean);
        p.probe = Probe::Attached;
        CHECK(decide(p).verdict == Verdict::Clean);
    }

    // 6. what acts: only "debugger" in a release build; "suspect" never blocks a player
    CHECK(blocksPairKey(Verdict::Debugger, true));
    CHECK(!blocksPairKey(Verdict::Debugger, false));
    CHECK(!blocksPairKey(Verdict::Suspect, true));
    CHECK(!blocksPairKey(Verdict::Clean, true));

    // 7. the worst verdict of the session is kept
    CHECK(worse(Verdict::Clean, Verdict::Suspect) == Verdict::Suspect);
    CHECK(worse(Verdict::Debugger, Verdict::Suspect) == Verdict::Debugger);
    CHECK(worse(Verdict::Clean, Verdict::Clean) == Verdict::Clean);
    CHECK(std::string(verdictName(Verdict::Suspect)) == "suspect");

    // 8. the workload is deterministic and depends on its seed
    CHECK(timingWork(1) == timingWork(1));
    CHECK(timingWork(1) != timingWork(2));
    CHECK(timingWork(5, 0) == 5);

    if (g_fail) {
        std::printf("%d checks failed\n", g_fail);
        return 1;
    }
    std::printf("chaosantidebug: all checks passed\n");
    return 0;
}
