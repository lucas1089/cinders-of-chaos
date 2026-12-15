// Test of chaosfreestep.h (base patch 0250, O1003 "freestep"): continuous walking of the own character.
// Build: d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaosfreestep\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//   client/base-patches/0250-continuous-walking.patch > $d/chaosfreestep.h &&
//   g++ -std=c++17 -Wall -Wextra -Werror -I $d client/tools/chaosfreestep_test.cpp -o $d/t && $d/t
// Besides the header's rules, a millisecond model of a held key and of a clicked path: the client (the prewalk list, the
// step animation, the gate of the header) against a model of the server (one queued walk direction that a newer packet
// replaces, a cooldown of the last step's time, a refused step sends 0xB5), over a network with a fixed or a varying
// delay. The stock rule (one step ahead, the next one only after the server's 0x6D and the end of the animation) is
// measured next to it: it stands at the end of every step for the part of the round trip longer than the step.
#include "chaosfreestep.h"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <set>
#include <utility>
#include <vector>

using namespace chaos::freestep;

static int g_fail = 0, g_checks = 0;
static void check(bool ok, const char* what)
{
    ++g_checks;
    if (!ok) {
        ++g_fail;
        std::printf("FAIL %s\n", what);
    }
}

struct P {
    int x = 0, y = 0;
    bool operator==(const P& o) const { return x == o.x && y == o.y; }
    bool operator!=(const P& o) const { return !(*this == o); }
    bool operator<(const P& o) const { return x != o.x ? x < o.x : y < o.y; }
};
static P add(P p, P d) { return {p.x + d.x, p.y + d.y}; }
static bool diagonal(P d) { return d.x != 0 && d.y != 0; }
// the step time of base patch 0029 / server src-patch 0018: a player's diagonal takes 7/5 of a straight step
static int stepTime(int straight, P d) { return diagonal(d) ? straight * 7 / 5 : straight; }

// ------------------------------------------------------------------ the header's rules
static void testRules()
{
    Config c;
    State s;
    check(gate(s, 0, 1000, c).gate == Gate::Go, "nothing sent yet: go");
    noteSend(s, 1000, 200, true, c);
    Decision d = gate(s, 0, 1100, c);
    check(d.gate == Gate::Wait && d.waitMs == 100, "half a step after the send: wait the other half");
    check(gate(s, 1, 1199, c).gate == Gate::Wait, "1 ms before the step time: wait");
    check(gate(s, 1, 1200, c).gate == Gate::Go, "the whole step time since the send: go, one step unconfirmed");
    check(gate(s, 2, 5000, c).gate == Gate::Full, "two steps unconfirmed: the window is full");
    check(gate(s, 2, 5000, c).waitMs == c.pollMs, "a full window tries again after pollMs");
    noteSend(s, 2000, 200, false, c);
    check(gate(s, 0, 2399, c).gate == Gate::Wait && gate(s, 0, 2400, c).gate == Gate::Go,
          "a step the client could not predict (stairs) waits twice the step time");

    State p;
    sync(p, 2, 10);
    check(p.pendingAt.size() == 2 && p.pendingAt.front() == 10, "sync adds the steps it did not see begin");
    p.pendingAt.back() = 300;
    sync(p, 1, 400);
    check(p.pendingAt.size() == 1 && p.pendingAt.front() == 300, "a confirmation drops the oldest step");
    check(!stale(p, 300 + 2 * 200 + 1000, 200, c), "not stale at two steps and a second");
    check(stale(p, 300 + 2 * 200 + 1001, 200, c), "stale after two steps and a second");
    cancel(p);
    check(p.pendingAt.empty() && !stale(p, 99999, 200, c), "cancel clears the predicted steps");
    State q = s;
    cancel(q);
    check(q.sent && q.lastSendMs == 2000, "cancel keeps the send time: the server's cooldown still holds");

    check(predict(0, 200, 200, c) && predict(1, 250, 200, c), "a path step is predicted at the end of the step");
    check(!predict(1, 199, 200, c), "not before the end of the step");
    check(!predict(2, 900, 200, c), "not with the window full");

    std::vector<P> path{{0, 0}, {1, 0}, {2, 1}, {3, 1}};
    check(nextOnPath(path, P{0, 0}) == 1, "the start of a path: its first step next");
    check(nextOnPath(path, P{2, 1}) == 3, "a step on the path: the one after it");
    check(nextOnPath(path, P{3, 1}) == -1, "the end of the path: nothing");
    check(nextOnPath(path, P{5, 5}) == -1, "off the path: nothing");
}

// ------------------------------------------------------------------ the model
struct Msg {
    int64_t at;
    int kind; // 0 walk packet (client -> server), 1 path packet, 2 0x6D move, 3 0xB5 cancel, 4 stop
    P a;
};

struct Net {
    std::vector<Msg> inFlight;
    uint32_t seed = 12345;
    int base = 25, spread = 0;
    int delay()
    {
        if (spread == 0)
            return base;
        seed = seed * 1103515245u + 12345u;
        return base + (int)((seed >> 16) % (uint32_t)(spread + 1));
    }
    void send(int64_t now, int kind, P a) { inFlight.push_back({now + delay(), kind, a}); }
    std::vector<Msg> take(int64_t now, bool toServer)
    {
        std::vector<Msg> out, keep;
        for (auto& m : inFlight) {
            const bool forServer = m.kind == 0 || m.kind == 1 || m.kind == 4;
            if (forServer == toServer && m.at <= now)
                out.push_back(m);
            else
                keep.push_back(m);
        }
        inFlight.swap(keep);
        std::stable_sort(out.begin(), out.end(), [](const Msg& l, const Msg& r) { return l.at < r.at; });
        return out;
    }
};

struct Server {
    int straight = 200;
    P pos;
    int64_t lastExec = -100000;
    int lastD = 0;
    bool queued = false;
    P queuedDir;
    std::deque<P> path; // a path command
    int64_t eventAt = 0;
    std::set<P> blocked;
    std::vector<int64_t> execs;
    std::vector<int> execD;

    void schedule(int64_t now)
    {
        // Creature::addEventWalk: no event while one waits (the list is replaced), else after the walk delay
        if (!queued && path.empty())
            eventAt = std::max(now, lastExec + lastD);
    }
    void receive(const Msg& m, int64_t now)
    {
        if (m.kind == 4) { // stop
            queued = false;
            path.clear();
            return;
        }
        const bool idle = !queued && path.empty();
        if (m.kind == 0) {
            path.clear();
            if (idle)
                schedule(now);
            queued = true;
            queuedDir = m.a;
        }
    }
    void startPath(const std::vector<P>& dirs, int64_t now)
    {
        queued = false;
        const bool idle = path.empty();
        path.assign(dirs.begin(), dirs.end());
        if (idle)
            eventAt = std::max(now, lastExec + lastD);
    }
    void tick(int64_t now, Net& net)
    {
        if ((!queued && path.empty()) || now < eventAt)
            return;
        P dir;
        if (queued) {
            dir = queuedDir;
            queued = false;
        } else {
            dir = path.front();
            path.pop_front();
        }
        const P to = add(pos, dir);
        if (blocked.count(to)) {
            path.clear();
            net.send(now, 3, dir);
            return;
        }
        pos = to;
        lastExec = now;
        lastD = stepTime(straight, dir);
        execs.push_back(now);
        execD.push_back(lastD);
        net.send(now, 2, to);
        if (!path.empty())
            eventAt = now + lastD;
    }
};

struct Client {
    bool freestep = true;
    int straight = 200;
    Config cfg;
    State st;
    P confirmed;
    std::deque<P> pre;
    int64_t animStart = -1;
    int animD = 0;
    bool serverWalking = false;
    std::vector<P> path;
    std::vector<int64_t> sends;
    int64_t idleMs = 0;
    int cancels = 0, staleDrops = 0;

    P head() const { return pre.empty() ? confirmed : pre.back(); }
    bool animating(int64_t now) const { return animStart >= 0 && now < animStart + animD; }
    void startStep(P from, P to, int64_t now)
    {
        animStart = now;
        animD = stepTime(straight, P{to.x - from.x, to.y - from.y});
    }
    void deliver(const Msg& m, int64_t now)
    {
        if (m.kind == 2) {
            const P from = confirmed;
            confirmed = m.a;
            auto it = std::find(pre.begin(), pre.end(), m.a);
            if (it != pre.end()) {
                pre.erase(pre.begin(), it + 1); // LocalPlayer::walk: a confirmed prewalk
            } else {
                pre.clear(); // an invalid prewalk or the server's own step: walk it from the server
                startStep(from, m.a, now);
            }
        } else if (m.kind == 3) { // cancelNewWalk -> stopWalk: back to the server's tile
            pre.clear();
            cancel(st);
            path.clear();
            animStart = -1;
            serverWalking = false;
            ++cancels;
        }
    }
    void prewalk(P dir, int64_t now)
    {
        const P from = head();
        pre.push_back(add(from, dir));
        if (freestep)
            st.pendingAt.push_back(now);
        else
            cancel(st);
        startStep(from, add(from, dir), now);
        update(now); // Creature::walk calls nextWalkUpdate synchronously
    }
    // a held key: returns true when a step went out this millisecond
    bool key(P dir, int64_t now, Net& net)
    {
        bool can;
        if (freestep) {
            sync(st, pre.size(), now);
            can = gate(st, pre.size(), now, cfg).gate == Gate::Go;
        } else {
            can = pre.empty() && !animating(now); // the stock rule: confirmed and the animation done
        }
        if (!can)
            return false;
        prewalk(dir, now);
        noteSend(st, now, animD, true, cfg);
        sends.push_back(now);
        net.send(now, 0, dir);
        return true;
    }
    void update(int64_t now)
    {
        if (!freestep)
            return;
        sync(st, pre.size(), now);
        if (stale(st, now, std::max(animD, 1), cfg)) {
            pre.clear();
            cancel(st);
            animStart = -1;
            ++staleDrops;
            return;
        }
        if (!serverWalking || path.empty() || animStart < 0)
            return;
        if (!predict(pre.size(), now - animStart, animD, cfg))
            return;
        const int next = nextOnPath(path, head());
        if (next < 0)
            return;
        prewalk(P{path[next].x - head().x, path[next].y - head().y}, now);
    }
    // the character drawn on the tile it walks to (or stands on)
    P drawn() const { return pre.empty() ? confirmed : pre.back(); }
};

struct Run {
    int64_t idlePerStep10 = 0; // idle ms per step, times 10
    int steps = 0;
    int64_t minExecGap = 1 << 30, minSendGap = 1 << 30;
    bool execTooFast = false, sendTooFast = false;
    bool endsTogether = false;
    int cancels = 0, staleDrops = 0;
};

// hold `dirs[i]` for `holdMs` each, then let go and let everything settle
static Run holdKeys(bool freestep, int straight, int netBase, int netSpread, const std::vector<P>& dirs, int holdMs,
                    const std::set<P>& blocked = {}, const std::vector<std::pair<int64_t, P>>& blockAt = {})
{
    Net net;
    net.base = netBase;
    net.spread = netSpread;
    Server srv;
    srv.straight = straight;
    srv.blocked = blocked;
    Client cl;
    cl.freestep = freestep;
    cl.straight = straight;
    const int64_t end = (int64_t)dirs.size() * holdMs;
    for (int64_t now = 0; now < end + 5000; ++now) {
        for (auto& b : blockAt)
            if (b.first == now)
                srv.blocked.insert(b.second);
        for (auto& m : net.take(now, true))
            srv.receive(m, now);
        srv.tick(now, net);
        for (auto& m : net.take(now, false))
            cl.deliver(m, now);
        cl.update(now);
        if (now < end) {
            const P dir = dirs[(size_t)(now / holdMs)];
            const bool walked = cl.key(dir, now, net);
            // the character stands at the end of a step while a key is held and no step starts
            if (!walked && cl.animStart >= 0 && !cl.animating(now) && now > 0)
                ++cl.idleMs;
        }
    }
    Run r;
    r.steps = (int)cl.sends.size();
    r.idlePerStep10 = r.steps ? cl.idleMs * 10 / r.steps : 0;
    for (size_t i = 1; i < srv.execs.size(); ++i) {
        const int64_t gap = srv.execs[i] - srv.execs[i - 1];
        r.minExecGap = std::min(r.minExecGap, gap);
        if (gap < srv.execD[i - 1])
            r.execTooFast = true;
    }
    for (size_t i = 1; i < cl.sends.size(); ++i) {
        const int64_t gap = cl.sends[i] - cl.sends[i - 1];
        r.minSendGap = std::min(r.minSendGap, gap);
        // the gate: never sooner than the step time of the step before (straight, or 7/5 after a diagonal)
        const P d = dirs[(size_t)(cl.sends[i - 1] / holdMs)];
        if (gap < stepTime(straight, d))
            r.sendTooFast = true;
    }
    r.endsTogether = cl.pre.empty() && cl.confirmed == srv.pos && cl.drawn() == srv.pos;
    r.cancels = cl.cancels;
    r.staleDrops = cl.staleDrops;
    return r;
}

static void testHeldKey()
{
    const std::vector<P> east(1, P{1, 0});
    char buf[200];
    for (int oneWay : {10, 60, 150, 190}) { // round trips of 20, 120, 300, 380 ms against a 200 ms step
        Run f = holdKeys(true, 200, oneWay, 0, east, 6000);
        Run s = holdKeys(false, 200, oneWay, 0, east, 6000);
        std::snprintf(buf, sizeof buf, "held key, round trip %d ms: no stand between steps (freestep %lld/10 ms a step)",
                      2 * oneWay, (long long)f.idlePerStep10);
        check(f.idlePerStep10 == 0, buf);
        std::snprintf(buf, sizeof buf, "held key, round trip %d ms: the server never steps faster than its cooldown",
                      2 * oneWay);
        check(!f.execTooFast && !f.sendTooFast && f.minSendGap >= 200, buf);
        std::snprintf(buf, sizeof buf, "held key, round trip %d ms: client and server end on the same tile", 2 * oneWay);
        check(f.endsTogether && f.cancels == 0 && f.staleDrops == 0, buf);
        check(f.steps >= 29 && f.steps <= 30, "held key: 6 s of 200 ms steps is 30 steps");
        if (2 * oneWay > 200) {
            std::snprintf(buf, sizeof buf, "stock, round trip %d ms: stands about the round trip minus the step (%lld/10)",
                          2 * oneWay, (long long)s.idlePerStep10);
            check(s.idlePerStep10 >= (2 * oneWay - 200) * 8, buf); // most of it: the first step does not stand
            check(s.steps < f.steps, "stock walks fewer steps in the same time");
        }
        check(s.endsTogether, "stock model ends on the server's tile too");
    }
    // a round trip over two steps: the window (2 steps) holds, the client waits for the server, nothing runs away
    Run slow = holdKeys(true, 100, 150, 0, east, 3000);
    check(!slow.execTooFast && !slow.sendTooFast && slow.endsTogether, "round trip 300 ms on 100 ms steps: still in step");
    check(slow.idlePerStep10 > 0, "round trip over two steps: the window makes it wait (no runaway prediction)");
}

static void testDiagonals()
{
    // east, south-east, south, north-east: the diagonals chain like straight steps, at 7/5 of the step time
    const std::vector<P> dirs{{1, 0}, {1, 1}, {0, 1}, {1, -1}};
    Run f = holdKeys(true, 200, 60, 0, dirs, 1400);
    check(f.idlePerStep10 == 0, "diagonal steps chain with no stand");
    check(!f.execTooFast && !f.sendTooFast, "a diagonal waits its 7/5 before the next send");
    check(f.endsTogether, "diagonals: client and server end on the same tile");
}

static void testJitter()
{
    // a network delay of 20 to 120 ms each way on 100 ms steps
    const std::vector<P> east(1, P{1, 0});
    Run f = holdKeys(true, 100, 20, 100, east, 8000);
    check(!f.execTooFast, "jitter: the server never walks faster than its cooldown");
    check(!f.sendTooFast && f.minSendGap >= 100, "jitter: the client never sends two steps closer than the step time");
    check(f.endsTogether, "jitter: client and server end on the same tile (a lost step is dropped as stale)");
}

static void testRefused()
{
    // a creature steps onto the 8th tile east after 1 s: the server refuses, the client snaps back to the server's tile
    const std::vector<P> east(1, P{1, 0});
    Run f = holdKeys(true, 200, 60, 0, east, 1700, {}, {{1000, P{7, 0}}});
    check(f.cancels >= 1, "a refused step reaches the client (0xB5)");
    check(f.endsTogether, "after a refused step client and server stand on the same tile");
}

// a clicked path: one path command; the server walks it, the client predicts its next steps
static void testPath(int oneWay, int spread, bool freestep, int64_t& idleOut, bool& together)
{
    Net net;
    net.base = oneWay;
    net.spread = spread;
    Server srv;
    Client cl;
    cl.freestep = freestep;
    std::vector<P> dirs;
    for (int i = 0; i < 20; ++i)
        dirs.push_back(i % 5 == 4 ? P{1, 1} : P{1, 0});
    // Game::autoWalk: the first step prewalked, the path handed to the client (base patch 0250), one packet
    cl.path.push_back(cl.confirmed);
    for (auto& d : dirs)
        cl.path.push_back(add(cl.path.back(), d));
    cl.prewalk(dirs[0], 0);
    cl.serverWalking = true;
    std::vector<Msg> pathMsg;
    const int64_t arrive = net.delay();
    int64_t lastStep = 0;
    for (int64_t now = 0; now < 12000; ++now) {
        if (now == arrive)
            srv.startPath(dirs, now);
        for (auto& m : net.take(now, true))
            srv.receive(m, now);
        srv.tick(now, net);
        for (auto& m : net.take(now, false))
            cl.deliver(m, now);
        const size_t before = cl.pre.size();
        const int64_t startBefore = cl.animStart;
        cl.update(now);
        const bool started = cl.pre.size() > before || cl.animStart != startBefore;
        if (cl.confirmed != cl.path.back() && !started && cl.animStart >= 0 && !cl.animating(now))
            ++cl.idleMs;
        if (cl.confirmed == cl.path.back() && lastStep == 0)
            lastStep = now;
    }
    idleOut = cl.idleMs;
    together = cl.pre.empty() && cl.confirmed == srv.pos && srv.pos == cl.path.back();
    for (size_t i = 1; i < srv.execs.size(); ++i)
        if (srv.execs[i] - srv.execs[i - 1] < srv.execD[i - 1])
            together = false;
}

static void testClickedPath()
{
    int64_t idleF = 0, idleS = 0;
    bool togetherF = false, togetherS = false;
    testPath(60, 0, true, idleF, togetherF);
    testPath(60, 0, false, idleS, togetherS);
    check(togetherF && togetherS, "a clicked path ends on its last tile on both sides, at the server's pace");
    check(idleF == 0, "clicked path, fixed delay: the predicted steps leave no stand");
    check(idleS >= 100, "stock clicked path stands at least one round trip (the first step waits for the server)");
    testPath(20, 100, true, idleF, togetherF);
    testPath(20, 100, false, idleS, togetherS);
    check(togetherF, "clicked path with jitter: ends together");
    check(idleF < idleS, "clicked path with jitter: freestep stands less than the stock walk");
}

// interrupting a clicked path (Bug #5): endPath must clear predicted steps so manual walking does not stay ahead
static void testInterruptedClickedPath()
{
    Net net;
    net.base = 120;
    net.spread = 0;
    Server srv;
    Client cl;
    cl.freestep = true;
    std::vector<P> dirs(6, P{1, 0});
    cl.path.push_back(cl.confirmed);
    for (auto& d : dirs)
        cl.path.push_back(add(cl.path.back(), d));
    cl.prewalk(dirs[0], 0);
    cl.serverWalking = true;
    const int64_t arrive = net.delay();
    bool interrupted = false;
    bool clearedOnEnd = false;
    bool movedSouth = false;
    for (int64_t now = 0; now < 3000; ++now) {
        if (now == arrive)
            srv.startPath(dirs, now);
        for (auto& m : net.take(now, true))
            srv.receive(m, now);
        srv.tick(now, net);
        for (auto& m : net.take(now, false))
            cl.deliver(m, now);
        cl.update(now);
        if (!interrupted && now >= 195 && !cl.pre.empty()) {
            // mimics LocalPlayer::chaosFreestepEndPath() + Game::stop() when user interrupts autoWalk
            const bool hadPredicted = !cl.path.empty() && !cl.pre.empty();
            cl.path.clear();
            if (hadPredicted) {
                cl.pre.clear();
                cancel(cl.st);
                cl.animStart = -1;
            }
            cl.serverWalking = false;
            clearedOnEnd = cl.pre.empty() && cl.st.pendingAt.empty();
            net.send(now, 4, P{0, 0});
            interrupted = true;
        }
        if (interrupted && !movedSouth && now >= 400)
            movedSouth = cl.key(P{0, 1}, now, net);
    }
    check(interrupted && clearedOnEnd, "interrupted clicked path: endPath clears predicted prewalks and pending window");
    check(movedSouth, "interrupted clicked path: player can immediately manual-step afterward");
    check(cl.pre.empty() && cl.confirmed == srv.pos && cl.drawn() == srv.pos && cl.staleDrops == 0,
          "interrupted clicked path: client and server settle on the exact same tile without stale drops");
}

static void testPrewalkTimes()
{
    Client cl;
    cl.prewalk({1, 0}, 0);
    cl.update(100);
    cl.prewalk({1, 0}, 200);
    check(cl.st.pendingAt.size() == 2, "one timestamp per prewalk after synchronous updates");
    cl.update(1401);
    check(cl.staleDrops == 1 && cl.pre.empty(), "oldest unconfirmed step expires on its own clock");
    cl.freestep = false;
    for (int i = 0; i < 10000; ++i) {
        int now = 2000 + 200 * i;
        cl.prewalk({1, 0}, now);
        cl.deliver({now + 100, 2, cl.head()}, now + 100);
    }
    check(cl.st.pendingAt.empty(), "stock steps do not accumulate prediction timestamps");
}

int main()
{
    testPrewalkTimes();
    testRules();
    testHeldKey();
    testDiagonals();
    testJitter();
    testRefused();
    testClickedPath();
    testInterruptedClickedPath();
    if (g_fail) {
        std::printf("%d of %d checks failed\n", g_fail, g_checks);
        return 1;
    }
    std::printf("continuous walking (0250): %d checks ok\n", g_checks);
    return 0;
}
