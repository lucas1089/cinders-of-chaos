// Test of client base patch 0243 (owner bug 2026-12-08: "os efeitos em hd ficam dando flicker"): src/framework/graphics/
// chaosglownest.h (additive ranges that nest) and src/client/chaoshdfxglow.h (the glow batch split). ci.yml cuts both headers
// out of the patch:
//   g++ -std=c++17 -I DIR client/tools/chaoshdfxglow_test.cpp
// `drawBlends` below is the condition loop of DrawQueue::draw (sort by start then end, a stack, a range ends when it is on
// top and its end is reached) with the glow condition's start / end as the stock code had them or as 0243 has them.
#include "chaosglownest.h"
#include "chaoshdfxglow.h"

#include <algorithm>
#include <cstdio>
#include <memory>
#include <stack>
#include <string>
#include <vector>

static int fails = 0;
static void check(bool ok, const std::string& what)
{
    if (!ok) {
        ++fails;
        std::printf("FAIL %s\n", what.c_str());
    }
}

enum Blend { Normal = 0, Add = 1 };

struct Range {
    size_t start, end;
};

// the blend each of `items` queue items is drawn with; `nested` picks the 0243 glow condition (chaos::glownest::Depth), else
// the stock one (start: additive, end: normal)
static std::vector<int> drawBlends(size_t items, std::vector<Range> ranges, bool nested)
{
    std::sort(ranges.begin(), ranges.end(), [](const Range& a, const Range& b) {
        return a.start == b.start ? a.end < b.end : a.start < b.start;
    });
    int blend = Normal;
    chaos::glownest::Depth depth;
    auto start = [&]() {
        if (!nested || depth.enter())
            blend = Add;
    };
    auto end = [&]() {
        if (!nested || depth.leave())
            blend = Normal;
    };
    std::vector<int> out;
    std::stack<const Range*> active;
    size_t next = 0;
    for (size_t i = 0; i < items; ++i) {
        while (!active.empty() && active.top()->end <= i) {
            end();
            active.pop();
        }
        while (next < ranges.size() && ranges[next].start <= i) {
            start();
            active.push(&ranges[next]);
            ++next;
        }
        out.push_back(blend);
    }
    while (!active.empty()) {
        end();
        active.pop();
    }
    out.push_back(blend); // what is drawn after the queue
    return out;
}

// one effect of a floor's glow batch: does it draw from an HD sheet, and its row's add
struct Fx {
    std::string name;
    bool hd;
    bool add;
};

// the glow batch as MapView::drawFloor queued it before 0243: every effect in one additive range, an HD additive row
// marking its own range of one item inside it
static std::vector<int> batchBefore(const std::vector<Fx>& fx, bool nested)
{
    std::vector<Range> ranges;
    for (size_t i = 0; i < fx.size(); ++i)
        if (fx[i].hd && fx[i].add)
            ranges.push_back({ i, i + 1 });
    ranges.push_back({ 0, fx.size() });
    std::vector<int> b = drawBlends(fx.size(), ranges, nested);
    b.pop_back();
    return b;
}

// with 0243: the sprite effects in the additive range, then the HD ones each with its own row's range; returns the blend of
// each effect in batch order
static std::vector<int> batchAfter(const std::vector<Fx>& fx)
{
    std::vector<size_t> glow, own;
    chaos::hdfx::splitGlowBatch(fx, [](const Fx& f) { return f.hd; }, glow, own);
    std::vector<Range> ranges;
    if (!glow.empty())
        ranges.push_back({ 0, glow.size() });
    for (size_t k = 0; k < own.size(); ++k)
        if (fx[own[k]].add)
            ranges.push_back({ glow.size() + k, glow.size() + k + 1 });
    std::vector<int> queued = drawBlends(fx.size(), ranges, true);
    std::vector<int> out(fx.size());
    for (size_t k = 0; k < glow.size(); ++k)
        out[glow[k]] = queued[k];
    for (size_t k = 0; k < own.size(); ++k)
        out[own[k]] = queued[glow.size() + k];
    return out;
}

static std::string str(const std::vector<int>& v)
{
    std::string s;
    for (int b : v)
        s += b == Add ? 'A' : 'N';
    return s;
}

int main()
{
    // Depth: the first open range turns the blend additive, the last close turns it normal
    {
        chaos::glownest::Depth d;
        check(d.enter(), "the first range opens the blend");
        check(!d.enter(), "a range inside it changes nothing");
        check(!d.leave(), "its end changes nothing");
        check(d.leave(), "the last end closes the blend");
        check(!d.leave() && d.depth() == 0, "an end with none open does nothing");
        d.enter();
        d.reset();
        check(d.depth() == 0 && d.enter(), "reset at the start of a draw");
    }

    // the queue loop: an outer batch [0, 4) with a range of one item at 1 (an HD additive row inside the glow batch)
    {
        const std::vector<int> stock = drawBlends(4, { { 0, 4 }, { 1, 2 } }, false);
        check(str(stock) == "AANNN", "stock: the inner end turned items 2 and 3 of the batch normal: " + str(stock));
        const std::vector<int> fixed = drawBlends(4, { { 0, 4 }, { 1, 2 } }, true);
        check(str(fixed) == "AAAAN", "0243: the batch stays additive to its end, normal after: " + str(fixed));
        // the inner range at the batch's first item: sorted before the outer one, so it closes only after it
        check(str(drawBlends(4, { { 0, 4 }, { 0, 1 } }, false)) == "AAAAN", "stock: an inner range at the start did no harm");
        check(str(drawBlends(4, { { 0, 4 }, { 0, 1 } }, true)) == "AAAAN", "0243: the same");
        // ranges side by side and none
        check(str(drawBlends(5, { { 0, 2 }, { 3, 4 } }, true)) == "AANANN", "0243: two separate ranges, normal after");
        check(str(drawBlends(3, {}, true)) == "NNNN", "no range: normal");
    }

    // the flicker of the owner's video: four HD arcane orbs of the glow list (rows of a normal blend, drawn additive by the
    // batch) and, in every other frame, an HD hit of an additive row ahead of them in the batch (a hit comes and goes)
    {
        const std::vector<Fx> calm = { { "orb", true, false }, { "orb", true, false }, { "orb", true, false }, { "orb", true, false } };
        std::vector<Fx> hit = calm;
        hit.insert(hit.begin() + 1, Fx{ "hit", true, true });
        const std::vector<int> a = batchBefore(calm, false), b = batchBefore(hit, false);
        // the orbs of frame b without the hit
        const std::vector<int> bOrbs = { b[0], b[2], b[3], b[4] };
        check(str(a) == "AAAA", "stock, frame without the hit: the orbs added: " + str(a));
        check(str(bOrbs) == "ANNN", "stock, frame with the hit: the orbs after it covering (the flicker): " + str(bOrbs));
        const std::vector<int> na = batchBefore(calm, true), nb = batchBefore(hit, true);
        check(str(na) == "AAAA" && str(nb) == "AAAAA", "the nested depth alone: the same blend in both frames");
        // 0243 with the split: every HD effect has its row's blend, whatever else is in the batch
        const std::vector<int> fa = batchAfter(calm), fb = batchAfter(hit);
        check(str(fa) == "NNNN", "0243, frame without the hit: the orbs with their rows' normal blend: " + str(fa));
        check(str(fb) == "NANNN", "0243, frame with the hit: the hit added, the orbs as before: " + str(fb));
        // a sprite effect of the glow list (no HD row, or the option off) stays in the additive range
        const std::vector<Fx> mixed = { { "spark", false, false }, { "orb", true, false }, { "hit", true, true }, { "flame", false, false } };
        check(str(batchAfter(mixed)) == "ANAA", "sprites added, HD rows by their own blend: " + str(batchAfter(mixed)));
    }

    // the split keeps the batch order inside each group
    {
        const std::vector<int> v = { 1, 0, 1, 1, 0 };
        std::vector<size_t> glow, own;
        chaos::hdfx::splitGlowBatch(v, [](int x) { return x == 1; }, glow, own);
        check(glow == std::vector<size_t>({ 1, 4 }) && own == std::vector<size_t>({ 0, 2, 3 }), "the split keeps the order");
        chaos::hdfx::splitGlowBatch(std::vector<int>(), [](int) { return true; }, glow, own);
        check(glow.empty() && own.empty(), "an empty batch");
    }

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("chaoshdfxglow tests: ok\n");
    return 0;
}
