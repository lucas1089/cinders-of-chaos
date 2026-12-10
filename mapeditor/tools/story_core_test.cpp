// Test of the map story overlay core (O959 #26, patch 0330): editor/core/cindersstory.h (with cindersjson.h of 0040).
#include "cindersstory.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

namespace st = cinders_story;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

static const char *kRegions = R"({"regions": [
  {"label": "Cinderhold", "kind": "city", "box": [100, 100, 140, 130], "z": 7, "confidence": 0.93, "sprite": 1987},
  {"label": "Ash Caves", "kind": "cave", "box": [200, 100, 220, 120], "z": 8},
  {"label": "Near Wood", "kind": "forest", "box": [90, 90, 96, 96], "z": 7, "confidence": 0.4},
  {"label": "", "kind": "swampy", "box": [300, 300, 310, 310]},
  {"label": "bad box", "box": [10, 10, 5, 20]},
  {"label": "bad floor", "box": [1, 1, 2, 2], "z": 16},
  {"label": "short box", "box": [1, 1, 2]},
  {"label": "Bad sprite", "box": [400, 400, 401, 401], "sprite": -4, "confidence": 9}
]})";

int main()
{
    const st::ReadResult r = st::readRegions(kRegions);
    CHECK(r.ok);
    CHECK(r.regions.size() == 5);
    CHECK(r.skipped == 3);
    CHECK(r.regions[0].sprite == 1987 && r.regions[0].confidence == 0.93);
    CHECK(r.regions[3].label == "swampy" && r.regions[3].z == 7);
    CHECK(r.regions[4].sprite == 0 && r.regions[4].confidence == 1.0);
    CHECK(r.regions[0].cx() == 120 && r.regions[0].cy() == 115);
    // a bare array works; other roots fail
    CHECK(st::readRegions("[{\"label\":\"a\",\"box\":[0,0,1,1]}]").regions.size() == 1);
    CHECK(!st::readRegions("{\"other\": []}").ok);
    CHECK(!st::readRegions("nope").ok);
    CHECK(st::cleanText(std::string("a\x01" "b"), 10) == "ab");

    // order: the shown floor first, nearest next
    const std::vector<int> ord = st::order(r.regions, 95, 95, 7);
    CHECK(ord.size() == 5);
    CHECK(ord[0] == 2); // Near Wood is at the start
    CHECK(ord[1] == 0); // then the city
    CHECK(ord.back() == 1); // the floor 8 cave last
    {
        const std::vector<int> confident = st::order(r.regions, 95, 95, 7, 0.5);
        CHECK(confident.size() == 4);
        CHECK(confident[0] == 0);
    }
    // the cap
    {
        std::vector<st::Region> many(100);
        for (size_t i = 0; i < many.size(); ++i) {
            many[i].x0 = many[i].x1 = static_cast<int>(i);
            many[i].label = "r";
        }
        CHECK(st::order(many, 0, 0, 7).size() == st::kMaxRegions);
        // equal distance: the label order decides, then the index
        std::vector<st::Region> tie(2);
        tie[0].x0 = tie[0].x1 = 10;
        tie[0].label = "b";
        tie[1].x0 = tie[1].x1 = -10;
        tie[1].label = "a";
        CHECK(st::order(tie, 0, 0, 7)[0] == 1);
    }

    // plan and frames
    const st::Plan p = st::plan(r.regions, ord, 95, 95);
    CHECK(p.legs.size() == 5);
    CHECK(p.legs[0].move == st::kMinMoveMs); // a short first hop
    for (const st::Leg &l : p.legs) CHECK(l.move >= st::kMinMoveMs && l.move <= st::kMaxMoveMs && l.hold == st::kHoldMs);
    CHECK(p.total == p.legs.back().start + p.legs.back().move + p.legs.back().hold);
    CHECK(st::moveMs(1000) == st::kMaxMoveMs);
    {
        st::Frame f = st::frame(r.regions, p, 0, 95, 95, 7);
        CHECK(!f.done && f.leg == 0 && f.camX == 95 && f.labelAlpha == 0);
        f = st::frame(r.regions, p, p.legs[0].move + st::kHoldMs / 2, 95, 95, 7);
        CHECK(f.region == 2 && f.camX == 93 && f.boxAlpha == 1.0 && f.labelAlpha == 1.0);
        f = st::frame(r.regions, p, p.legs[0].move + 30, 95, 95, 7);
        CHECK(f.labelAlpha > 0 && f.labelAlpha < 1);
        f = st::frame(r.regions, p, p.legs[1].start + p.legs[1].move / 2 + 1, 95, 95, 7);
        CHECK(f.leg == 1 && f.camX > 93 && f.camX < 120);
        CHECK(f.trail.size() == 3);
        // the leg to the floor 8 cave turns the floor half way
        const st::Leg &last = p.legs.back();
        f = st::frame(r.regions, p, last.start + 10, 95, 95, 7);
        CHECK(f.camZ == 7);
        f = st::frame(r.regions, p, last.start + last.move - 10, 95, 95, 7);
        CHECK(f.camZ == 8 && f.boxAlpha > 0);
        f = st::frame(r.regions, p, p.total + 5, 95, 95, 7);
        CHECK(f.done && f.camZ == 8 && f.trail.size() == 6);
        CHECK(st::frame(r.regions, st::Plan{}, 0, 0, 0, 7).done);
    }
    CHECK(st::ease(0) == 0 && st::ease(1) == 1 && st::ease(0.5) == 0.5 && st::ease(3) == 1);

    // captions
    CHECK(st::caption(r.regions[0], false) == "Cinderhold \xC2\xB7 city \xC2\xB7 93 %");
    CHECK(st::caption(r.regions[0], true) == "Cinderhold \xC2\xB7 cidade \xC2\xB7 93 %");
    CHECK(st::caption(r.regions[1], true) == "Ash Caves \xC2\xB7 caverna");
    CHECK(st::caption(r.regions[3], false) == "swampy");
    {
        st::Region g;
        g.label = "X";
        g.kind = "ruin";
        CHECK(st::caption(g, true) == "X \xC2\xB7 ruin");
    }
    {
        std::set<std::string> keys;
        for (const auto &kv : st::texts()) {
            CHECK(keys.insert(kv.first).second);
            CHECK(st::text(kv.first, false) == kv.second.en);
        }
    }
    std::printf("story core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
