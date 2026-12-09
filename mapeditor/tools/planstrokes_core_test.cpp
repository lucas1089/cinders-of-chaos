// Test of the session's road and river strokes in the area plan export: cindersplanstrokes.h (patch 0280, O839
// follow-up). Roads split where they leave the region, rivers kept whole, other floors and outside strokes left out
// with a note, local tiles, and a river stroke that reaches the export's water section.

#include "cindersplanstrokes.h"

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

namespace S = cinders_planstrokes;
namespace P = cinders_path;

int main()
{
    P::Region r;
    r.x = 100;
    r.y = 200;
    r.z = 7;
    r.w = 40;
    r.h = 30;

    // a road inside: local tiles, width kept
    {
        const S::Clipped c = S::clip({S::Recorded{{{105, 205}, {120, 205}, {120, 220}}, 7, 2}}, r, S::Kind::Road);
        CHECK(c.strokes.size() == 1 && c.notes.empty(), "road inside");
        CHECK(c.strokes[0].points.size() == 3 && c.strokes[0].points[0].x == 5 && c.strokes[0].points[2].y == 20, "local");
        CHECK(c.strokes[0].width == 2, "width");
    }
    // a road that leaves and comes back: two paths
    {
        const S::Clipped c = S::clip({S::Recorded{{{105, 205}, {110, 205}, {150, 205}, {130, 210}, {135, 215}}, 7, 1}}, r, S::Kind::Road);
        CHECK(c.strokes.size() == 2, "road split");
        CHECK(c.notes.size() == 1 && c.notes[0] == "road 1 leaves the region: split into 2 paths", "split note");
    }
    // the same points as a river: one stroke, the outside point noted
    {
        const S::Clipped c = S::clip({S::Recorded{{{105, 205}, {110, 205}, {150, 205}, {130, 210}, {135, 215}}, 7, 4}}, r, S::Kind::River);
        CHECK(c.strokes.size() == 1 && c.strokes[0].points.size() == 4 && c.strokes[0].width == 4, "river whole");
        CHECK(c.notes.size() == 1 && c.notes[0] == "river 1: 1 point(s) outside the region left out", "river note");
    }
    // outside, another floor, one point inside
    {
        const S::Clipped c = S::clip({S::Recorded{{{10, 10}, {20, 10}}, 7, 1}, S::Recorded{{{105, 205}, {110, 205}}, 6, 1},
                                      S::Recorded{{{105, 205}, {500, 205}}, 7, 1}},
                                     r, S::Kind::River);
        CHECK(c.strokes.empty() && c.notes.size() == 3, "three left out");
        CHECK(c.notes[0] == "river 1 lies outside the region: left out", "outside note");
        CHECK(c.notes[1] == "river 2 is on floor 6, not the region's: left out", "floor note");
        CHECK(c.notes[2] == "river 3 has fewer than two points inside the region: left out", "one point note");
    }
    // edges: x + w is outside
    CHECK(S::inside(r, P::Pt{139, 229}) && !S::inside(r, P::Pt{140, 229}) && !S::inside(r, P::Pt{100, 230}), "edges");
    // a clipped river reaches the plan's water section
    {
        P::ExportInput in;
        in.id = "river_test";
        in.name = "River test";
        in.biome = "forest";
        in.region = r;
        P::ZoneMark z;
        z.id = "camp";
        z.x = 4;
        z.y = 4;
        z.w = 10;
        z.h = 10;
        in.zones.push_back(z);
        in.rivers = S::clip({S::Recorded{{{100, 214}, {120, 216}, {139, 215}}, 7, 4}}, r, S::Kind::River).strokes;
        const P::Export ex = P::exportPlan(in);
        CHECK(ex.error.empty(), "export ok: " + ex.error);
        const cinders_json::Value *plan = ex.doc.get("plan");
        const cinders_json::Value *water = plan ? plan->get("water") : nullptr;
        const cinders_json::Value *rivers = water ? water->get("rivers") : nullptr;
        CHECK(rivers && rivers->arr.size() == 1, "one river in the plan");
        if (rivers && rivers->arr.size() == 1) CHECK(rivers->arr[0].stringOr("course", "") == "west-east", "course");
    }
    CHECK(S::sessionLine(2, 1, false) == "2 roads and 1 river of this session", "line en");
    CHECK(S::sessionLine(1, 0, true) == "1 estrada e 0 rios desta sess\xC3\xA3o", "line pt");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("planstrokes core: all checks passed\n");
    return 0;
}
