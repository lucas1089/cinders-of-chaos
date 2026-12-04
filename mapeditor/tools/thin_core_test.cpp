// Test of the decoration thinning and density brush core of the map editor: cindersthin.h (with cinderstilecore.h and
// cindersjson.h). Synthetic regions only.

#include "cindersthin.h"

#include <algorithm>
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

namespace H = cinders_thin;

static const int TUFT = 10, BONES = 11, BARREL = 20, TORCH = 30, LEVER = 40;

// 40 x 30 walkable, a dense 8 x 8 cluster of decor in the north-west, sparse decor elsewhere, lights and levers
static H::Input region(uint32_t seed)
{
    H::Input in;
    in.w = 40;
    in.h = 30;
    const size_t n = 1200;
    in.walkable.assign(n, 1);
    in.pieces.assign(n, {});
    for (int y = 0; y < 30; ++y)
        for (int x = 0; x < 40; ++x) {
            auto &p = in.pieces[static_cast<size_t>(y * 40 + x)];
            const bool cluster = x >= 2 && x < 10 && y >= 2 && y < 10;
            const double u = cinders_tile::unit(seed, x, y, 3);
            if (cluster && u < 0.8) p.push_back({TUFT, H::Kind::Decor, false});
            else if (!cluster && u < 0.06) p.push_back({BONES, H::Kind::Decor, false});
            else if (!cluster && u < 0.08) p.push_back({BARREL, H::Kind::Blocking, false});
            if (x % 9 == 4 && y % 7 == 3) p.push_back({TORCH, H::Kind::Light, false});
            if (x == 5 && y == 5) p.push_back({LEVER, H::Kind::Required, true});
        }
    return in;
}

static int countIn(const std::vector<H::Change> &v, int x0, int y0, int x1, int y1)
{
    int c = 0;
    for (const auto &ch : v) c += ch.x >= x0 && ch.x < x1 && ch.y >= y0 && ch.y < y1;
    return c;
}

int main()
{
    // thinning hits the target, keeps lights and required pieces, and the densest windows go first
    {
        const H::Input in = region(5);
        H::Options o;
        o.target = 4.0;
        o.seed = 2;
        const H::Result r = H::thin(in, o);
        CHECK(r.error.empty(), "no error: " + r.error);
        CHECK(r.walkable == 1200 && r.targetCount == 48, "target count 4 per 100 of 1200");
        CHECK(r.reached && std::abs(r.after - r.targetCount) <= r.targetCount * 0.05, "target within 5 %");
        CHECK(static_cast<int>(r.removals.size()) == r.before - r.after, "removals count");
        for (const auto &c : r.removals) {
            const auto &p = in.pieces[static_cast<size_t>(c.y * 40 + c.x)][static_cast<size_t>(c.index)];
            CHECK(p.id == c.id && (p.kind == H::Kind::Decor || p.kind == H::Kind::Blocking), "only decor and blocking removed");
            CHECK(c.id != TORCH && c.id != LEVER, "lights and required kept");
        }
        // the cluster loses a larger share than the open floor
        int clusterBefore = 0, openBefore = 0;
        for (int y = 0; y < 30; ++y)
            for (int x = 0; x < 40; ++x)
                for (const auto &p : in.pieces[static_cast<size_t>(y * 40 + x)])
                    if (H::counted(p)) ((x >= 2 && x < 10 && y >= 2 && y < 10) ? clusterBefore : openBefore)++;
        const int clusterGone = countIn(r.removals, 2, 2, 10, 10);
        const int openGone = static_cast<int>(r.removals.size()) - clusterGone;
        CHECK(static_cast<double>(clusterGone) / clusterBefore > static_cast<double>(openGone) / openBefore,
              "the cluster thinned first: " + std::to_string(clusterGone) + "/" + std::to_string(clusterBefore) + " against " +
                  std::to_string(openGone) + "/" + std::to_string(openBefore));
        // the first removals all come from the cluster
        bool firstInCluster = true;
        for (size_t k = 0; k < 10 && k < r.removals.size(); ++k)
            firstInCluster = firstInCluster && r.removals[k].x >= 1 && r.removals[k].x < 11 && r.removals[k].y >= 1 && r.removals[k].y < 11;
        CHECK(firstInCluster, "the densest window goes first");
        // determinism
        const H::Result again = H::thin(in, o);
        bool same = again.removals.size() == r.removals.size();
        for (size_t k = 0; same && k < r.removals.size(); ++k)
            same = again.removals[k].x == r.removals[k].x && again.removals[k].y == r.removals[k].y && again.removals[k].index == r.removals[k].index;
        CHECK(same, "deterministic");
        // blocking pieces kept when asked
        H::Options ob = o;
        ob.removeBlocking = false;
        for (const auto &c : H::thin(in, ob).removals) CHECK(c.id != BARREL, "blocking kept when asked");
        // without clusters: an even share by hash
        H::Options oe = o;
        oe.keepClusters = false;
        const H::Result re = H::thin(in, oe);
        CHECK(re.after == r.after && re.reached, "same target without the cluster rule");
        // already under the target: nothing
        H::Options low = o;
        low.target = 50;
        CHECK(H::thin(in, low).removals.empty(), "under the target: nothing removed");
        // a target out of reach is named
        H::Input onlyRequired = in;
        for (auto &p : onlyRequired.pieces)
            for (auto &q : p)
                if (q.kind == H::Kind::Decor) q.kind = H::Kind::Required;
        H::Options zero = ob;
        zero.target = 0;
        const H::Result rz = H::thin(onlyRequired, zero);
        CHECK(!rz.reached && rz.after > 0, "not enough removable pieces: not reached");
    }
    // the density brush: spacing, walkability, free tiles only, joined ways
    {
        H::Input in;
        in.w = 30;
        in.h = 20;
        in.walkable.assign(600, 1);
        in.pieces.assign(600, {});
        for (int x = 0; x < 30; ++x) in.walkable[static_cast<size_t>(10 * 30 + x)] = 0; // a river
        in.walkable[static_cast<size_t>(10 * 30 + 15)] = 1;                              // a ford
        in.pieces[static_cast<size_t>(3 * 30 + 3)].push_back({LEVER, H::Kind::Required, false});
        in.mask.assign(600, 1);
        for (int y = 15; y < 20; ++y)
            for (int x = 0; x < 30; ++x) in.mask[static_cast<size_t>(y * 30 + x)] = 0;
        std::vector<H::AddItem> items = {{TUFT, 3, H::Kind::Decor}, {BARREL, 1, H::Kind::Blocking}, {99, 0, H::Kind::Decor}};
        H::AddOptions o;
        o.target = 8.0;
        o.spacing = 2;
        o.seed = 4;
        const H::Result r = H::add(in, items, o);
        CHECK(r.error.empty(), "no error: " + r.error);
        CHECK(r.reached && std::abs(r.after - r.targetCount) <= std::max(1.0, r.targetCount * 0.05), "density target reached");
        for (size_t a = 0; a < r.additions.size(); ++a) {
            const auto &c = r.additions[a];
            const size_t i = static_cast<size_t>(c.y * 30 + c.x);
            CHECK(in.walkable[i] && in.mask[i] && in.pieces[i].empty(), "on a free walkable tile of the mask");
            CHECK(c.id != 99, "weight 0 never added");
            CHECK(std::max(std::abs(c.x - 3), std::abs(c.y - 3)) >= 2, "spaced from the lever");
            CHECK(!(c.x == 15 && c.y == 10 && c.id == BARREL), "the ford stays open");
            for (size_t b = a + 1; b < r.additions.size(); ++b)
                CHECK(std::max(std::abs(c.x - r.additions[b].x), std::abs(c.y - r.additions[b].y)) >= 2, "spacing kept");
        }
        // the blocking test of a ford tile directly
        std::vector<uint8_t> pass(600);
        for (size_t i = 0; i < 600; ++i) pass[i] = in.walkable[i];
        CHECK(!H::keepsJoined(pass, 30, 20, 15, 10), "a barrel on the ford cuts the way");
        CHECK(H::keepsJoined(pass, 30, 20, 5, 5), "a barrel on open floor cuts nothing");
        const H::Result again = H::add(in, items, o);
        bool same = again.additions.size() == r.additions.size();
        for (size_t k = 0; same && k < r.additions.size(); ++k)
            same = again.additions[k].x == r.additions[k].x && again.additions[k].y == r.additions[k].y && again.additions[k].id == r.additions[k].id;
        CHECK(same, "deterministic");
        // a wide spacing cannot reach a high target: named
        H::AddOptions wide = o;
        wide.spacing = 8;
        wide.target = 30;
        CHECK(!H::add(in, items, wide).reached, "spacing too wide for the target: not reached");
        CHECK(!H::add(in, {{99, 0, H::Kind::Decor}}, o).error.empty(), "no usable item named");
        // thinning back to the start density after an add takes the same count away
        H::Input dressed = in;
        for (const auto &c : r.additions) {
            const auto it = std::find_if(items.begin(), items.end(), [&](const H::AddItem &a) { return a.id == c.id; });
            dressed.pieces[static_cast<size_t>(c.y * 30 + c.x)].push_back({c.id, it->kind, false});
        }
        CHECK(std::fabs(H::density(dressed) - 100.0 * r.after / r.walkable) < 1e-9, "density of the result");
    }
    // bad input named
    {
        H::Input bad;
        bad.w = 4;
        bad.h = 4;
        bad.walkable.assign(16, 1);
        CHECK(!H::thin(bad, H::Options()).error.empty(), "pieces of the wrong size refused");
    }
    CHECK(std::string(H::brushLabel().pt) == "Pincel de densidade", "pt-BR label");

    if (fails) {
        std::printf("thin core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("thin core: all checks passed\n");
    return 0;
}
