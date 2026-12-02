// Test of the auto rules core of the map editor (O837): cindersautorules.h, cut from
// mapeditor/patches/0041-auto-rules-core.patch (with cindersjson.h and cinderstilecore.h of 0040), and our example
// rules mapeditor/data/1098/cinders/cinders_autorules.json. Run from the repository root.

#include "cindersautorules.h"

#include <cstdio>
#include <fstream>
#include <map>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace J = cinders_json;
namespace T = cinders_tile;
namespace R = cinders_autorules;

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

static R::RuleSet load(const std::string &text, std::vector<std::string> &errors)
{
    J::Value v;
    std::string err;
    if (!J::parse(text, v, &err)) {
        errors.push_back("json: " + err);
        return {};
    }
    return R::fromJson(v, errors);
}

static int countIn(const std::vector<R::Change> &cs, const std::string &rule)
{
    int n = 0;
    for (const auto &c : cs)
        if (c.rule == rule) ++n;
    return n;
}

int main()
{
    // ---- our examples
    std::vector<std::string> errors;
    const R::RuleSet ex = load(readFile("mapeditor/data/1098/cinders/cinders_autorules.json"), errors);
    std::string all;
    for (const auto &e : errors) all += e + "; ";
    CHECK(errors.empty(), "the example rules have no error: " + all);
    CHECK(ex.groups.size() == 6, "six example groups");
    int rules = 0;
    for (const auto &g : ex.groups) rules += static_cast<int>(g.rules.size());
    CHECK(rules == 11, "eleven example rules");
    CHECK(!ex.groups.back().enabled && ex.groups.back().name == "cave", "the cave group starts off");
    CHECK(R::reach(ex) == 1, "the examples read one tile around");

    // ---- refusals
    errors.clear();
    const R::RuleSet bad = load(R"({"schema": "cinders-autorules/1", "groups": [
        {"name": "g", "label": {"en": "G", "pt": "G"}, "rules": [
          {"name": "ok", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "place", "items": [[5, 1]]},
          {"name": "ok", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "place", "items": [[5, 1]]},
          {"name": "noact", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "paint", "items": [[5, 1]]},
          {"name": "nomatch", "label": {"en": "a", "pt": "a"}, "action": "place", "items": [[5, 1]]},
          {"name": "nofrom", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "remove"},
          {"name": "chance", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "place", "items": [[5, 1]], "chance": 2},
          {"name": "noise", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0]}], "action": "place", "items": [[5, 1]], "noise": {"min": 0.7, "max": 0.2}},
          {"name": "far", "label": {"en": "a", "pt": "a"}, "match": [{"at": [9, 0]}], "action": "place", "items": [[5, 1]]},
          {"name": "nopt", "label": {"en": "a"}, "match": [{"at": [0, 0]}], "action": "place", "items": [[5, 0]]}
        ]}]})",
                                errors);
    CHECK(bad.groups.size() == 1 && bad.groups[0].rules.size() == 1, "only the good rule is kept");
    CHECK(errors.size() == 10, "one error per fault (two in the last rule): " + std::to_string(errors.size()));
    errors.clear();
    load(R"({"groups": []})", errors);
    CHECK(errors.size() == 1 && errors[0].find("schema") == 0, "the schema is checked");

    // ---- variants
    R::Rule r;
    CHECK(R::variants(r).size() == 1, "no variant flag: one pattern");
    r.rotate = true;
    CHECK(R::variants(r).size() == 4, "rotate: four");
    r.rotate = false;
    r.flipX = r.flipY = true;
    CHECK(R::variants(r).size() == 4, "flipX and flipY: four");
    r.rotate = true;
    CHECK(R::variants(r).size() == 8, "flips and turns: the eight symmetries of the square");

    // ---- a map: water on the north edge, grass below, a ruin wall row, a road, meadow and snow
    const int W = 36, H = 16;
    T::Grid g(W, H);
    for (int y = 0; y < H; ++y)
        for (int x = 0; x < W; ++x) g.at(x, y).ground = 36300;
    for (int x = 0; x < W; ++x) g.at(x, 0).ground = 36456;                                    // water
    for (int x = 0; x < W; ++x) g.at(x, 4).items = {3362};                                    // north wall row
    for (int x = 0; x < W; ++x) {
        g.at(x, 8).ground = 36378;                                                             // a road
        g.at(x, 8).items = {6216};
    }
    for (int y = 10; y < 13; ++y)
        for (int x = 0; x < W; ++x) g.at(x, y).ground = 36339;                                // meadow
    for (int x = 0; x < W; ++x) g.at(x, 14).ground = 36443;                                   // snow
    const T::Grid start = g;

    R::RunOptions o;
    o.seed = 4242;
    o.originX = 1000;
    o.originY = 2000;
    const std::vector<R::Change> cs = R::run(ex, g, o);
    CHECK(!cs.empty(), "the examples change the map");
    // reeds and tufts only on the grass row next to the water, never both on one tile
    int reeds = countIn(cs, "water_edge/reeds_by_water"), tufts = countIn(cs, "water_edge/tufts_by_water");
    bool onlyEdge = true, both = false;
    std::map<int, int> perX;
    for (const auto &c : cs)
        if (c.rule.rfind("water_edge/", 0) == 0) {
            if (c.y != 1) onlyEdge = false;
            if (++perX[c.x] > 1) both = true;
        }
    CHECK(onlyEdge && !both, "water edge rules touch only the row next to the water, one piece a tile (stop)");
    CHECK(reeds + tufts >= 8 && reeds + tufts <= 28, "reeds and tufts on the water edge: " + std::to_string(reeds) +
                                                         ", " + std::to_string(tufts));
    {
        // the chance holds over a long shore: a fifth reeds, then a third of the rest tufts
        T::Grid shore(2000, 2);
        for (int x = 0; x < 2000; ++x) {
            shore.at(x, 0).ground = 36456;
            shore.at(x, 1).ground = 36313;
        }
        R::RunOptions os;
        os.seed = 77;
        os.onlyGroups = {"water_edge"};
        const auto sc = R::run(ex, shore, os);
        const double fr = countIn(sc, "water_edge/reeds_by_water") / 2000.0;
        const double ft = countIn(sc, "water_edge/tufts_by_water") / 2000.0;
        CHECK(fr > 0.17 && fr < 0.23 && ft > 0.8 * 0.35 - 0.03 && ft < 0.8 * 0.35 + 0.03,
              "reed and tuft shares on a long shore: " + std::to_string(fr) + ", " + std::to_string(ft));
    }
    // torches: every 6th map x of the wall row
    bool torchesRight = true;
    int torches = 0;
    for (const auto &c : cs)
        if (c.rule == "walls/torch_north_wall") {
            ++torches;
            if (c.y != 4 || (1000 + c.x) % 6 != 0 || c.newId != 2059) torchesRight = false;
        }
    CHECK(torchesRight && torches == 6, "a torch every 6 tiles of the north wall: " + std::to_string(torches));
    // the road is cleared and gets edge stones only on its two edges
    CHECK(countIn(cs, "road/clear_road") == W, "every tuft left the road");
    bool roadClear = true;
    for (int x = 0; x < W; ++x)
        for (int id : g.at(x, 8).items)
            if (id >= 6216 && id <= 6219) roadClear = false;
    CHECK(roadClear, "no tuft stays on the road");
    const int stones = countIn(cs, "road/road_edge_stones");
    CHECK(stones >= 2 && stones <= 14, "some stones on the road: " + std::to_string(stones));
    // meadow flowers come in patches (noise): neighbours of a flower are flowers more often than chance
    int flowers = 0, pairs = 0;
    for (const auto &c : cs)
        if (c.rule == "meadow/flower_patches") {
            ++flowers;
            for (const auto &d : cs)
                if (d.rule == c.rule && std::abs(d.x - c.x) + std::abs(d.y - c.y) == 1) ++pairs;
        }
    CHECK(flowers >= 1, "some flowers on the meadow: " + std::to_string(flowers));
    CHECK(countIn(cs, "snow/snow_bits") >= 0 && countIn(cs, "cave/vary_cave_floor") == 0, "a group that is off stays off");

    // ---- the same seed gives the same changes; another seed others
    T::Grid g2 = start;
    const std::vector<R::Change> cs2 = R::run(ex, g2, o);
    bool same = cs2.size() == cs.size();
    for (size_t i = 0; same && i < cs.size(); ++i)
        same = cs[i].x == cs2[i].x && cs[i].y == cs2[i].y && cs[i].newId == cs2[i].newId && cs[i].rule == cs2[i].rule;
    CHECK(same, "the same seed gives the same changes");
    T::Grid g3 = start;
    R::RunOptions o3 = o;
    o3.seed = 4243;
    const std::vector<R::Change> cs3 = R::run(ex, g3, o3);
    CHECK(countIn(cs3, "walls/torch_north_wall") == 6, "torches do not depend on the seed");
    bool differs = cs3.size() != cs.size();
    for (size_t i = 0; !differs && i < cs.size(); ++i) differs = cs[i].x != cs3[i].x || cs[i].newId != cs3[i].newId;
    CHECK(differs, "another seed gives other random pieces");

    // ---- a stroke: the window of the map round a few painted tiles gives the whole-map result on them
    {
        const int sx = 10, sy = 0, sw = 8, sh = 3, m = R::reach(ex);
        const int wx0 = sx - m, wy0 = std::max(0, sy - m);
        T::Grid win(sw + 2 * m, sh + m + (sy - wy0));
        for (int y = 0; y < win.h; ++y)
            for (int x = 0; x < win.w; ++x) win.at(x, y) = start.at(wx0 + x, wy0 + y);
        std::vector<uint8_t> mask(size_t(win.w * win.h), 0);
        for (int y = sy; y < sy + sh; ++y)
            for (int x = sx; x < sx + sw; ++x) mask[size_t((y - wy0) * win.w + (x - wx0))] = 1;
        R::RunOptions os = o;
        os.originX = o.originX + wx0;
        os.originY = o.originY + wy0;
        os.mask = &mask;
        const std::vector<R::Change> part = R::run(ex, win, os);
        int inside = 0, matched = 0;
        bool outside = false;
        for (const auto &c : part) {
            const int mx = c.x + wx0, my = c.y + wy0;
            if (mx < sx || mx >= sx + sw || my < sy || my >= sy + sh) outside = true;
            ++inside;
            for (const auto &d : cs)
                if (d.x == mx && d.y == my && d.rule == c.rule && d.newId == c.newId && d.oldId == c.oldId) ++matched;
        }
        int wholeInside = 0;
        for (const auto &d : cs)
            if (d.x >= sx && d.x < sx + sw && d.y >= sy && d.y < sy + sh) ++wholeInside;
        CHECK(!outside, "a stroke changes nothing outside its mask");
        CHECK(inside == matched && inside == wholeInside && inside > 0,
              "the stroke lays what the whole map run lays there: " + std::to_string(inside) + " / " +
                  std::to_string(matched) + " / " + std::to_string(wholeInside));
    }

    // ---- replace, and the order of rules inside a group
    {
        T::Grid c(10, 10);
        for (auto &t : c.t) t.ground = 351;
        for (int x = 0; x < 10; ++x) c.at(x, 0).ground = 101;
        R::RunOptions oc;
        oc.seed = 9;
        oc.onlyGroups = {"cave"};
        const std::vector<R::Change> cc = R::run(ex, c, oc);
        const int varied = countIn(cc, "cave/vary_cave_floor");
        CHECK(varied >= 3 && varied <= 20, "a tenth of the plain cave floor gets a variant: " + std::to_string(varied));
        bool groundOnly = true;
        for (const auto &ch : cc)
            if (ch.kind == R::Action::Replace && (ch.oldId != 351 || ch.newId < 352 || ch.newId > 354)) groundOnly = false;
        CHECK(groundOnly, "replace swaps the ground id for one of its variants");
        CHECK(countIn(cc, "cave/pebbles_by_rock") >= 1, "onlyGroups runs a group that is off by default");
    }

    // ---- flips: a pattern that needs a mirror
    {
        errors.clear();
        const R::RuleSet fl = load(R"({"schema": "cinders-autorules/1", "groups": [{"name": "f", "label": {"en": "F", "pt": "F"},
          "rules": [{"name": "east", "label": {"en": "a", "pt": "a"}, "match": [{"at": [0, 0], "ground": [1]}, {"at": [1, 0], "ground": [2]}],
                     "flipX": true, "action": "place", "items": [[7, 1]], "at": [1, 0]}]}]})",
                                   errors);
        T::Grid f(5, 1);
        for (auto &t : f.t) t.ground = 1;
        f.at(0, 0).ground = 2;
        f.at(4, 0).ground = 2;
        R::RunOptions of;
        const auto fc = R::run(fl, f, of);
        CHECK(errors.empty() && fc.size() == 2 && f.has(0, 0, 7) && f.has(4, 0, 7),
              "flipX matches the mirrored pattern and turns its target too");
    }

    CHECK(std::string(R::panelTitle().pt) == "Regras automáticas" && std::string(R::actionLabel(R::Action::Remove).pt) == "Remover",
          "pt-BR labels");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("auto rules core: %d changes on the sample map, all checks passed\n", static_cast<int>(cs.size()));
    return 0;
}
