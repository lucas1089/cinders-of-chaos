// Test of the stamps and scatter brush core of our map editor (O836, patch 0025, editor/core/cindersstamps.h):
// stamps with weighted variations (random pick, turn and mirror where the items allow) and the scatter brush
// (density, minimum spacing, the same seed giving the same spread).
// The header is cut out of the patch (step "Map editor usage palettes, stamps and scatter" of
// .github/workflows/ci.yml) and built with g++ -std=c++17 -I DIR.
#include "cindersstamps.h"

#include <cstdio>
#include <cstdlib>
#include <map>
#include <set>
#include <string>
#include <vector>

using namespace cinders_stamps;

static int failures = 0;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond)) {                                                                 \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
            ++failures;                                                                \
        }                                                                              \
    } while (0)

static SourceItem src(int id, bool ground = false, bool border = false)
{
    SourceItem s;
    s.id = id;
    s.ground = ground;
    s.border = border;
    return s;
}

// a camp: a fire in the middle of a 3 x 2 selection, a bench (a cycle of 4) west of it, a log (cycle of 2) east,
// grass under all, a border piece on one tile, one empty tile
static std::vector<SourceTile> campTiles()
{
    std::vector<SourceTile> t;
    t.push_back({100, 50, {src(4526, true), src(1423)}});                 // bench
    t.push_back({101, 50, {src(4526, true), src(1484)}});                 // fire
    t.push_back({102, 50, {src(4526, true), src(4550, false, true), src(2110)}}); // border piece, log
    t.push_back({100, 51, {src(4526, true)}});                            // only ground
    t.push_back({101, 51, {src(4526, true), src(2700)}});                 // stone
    return t;
}

static Facts facts()
{
    Facts f;
    ItemFacts bench;
    bench.turn = Turn::Cycle;
    bench.cycle = {1423, 1424, 1425, 1426};
    for (int id : bench.cycle) f.items[id] = bench;
    ItemFacts log;
    log.turn = Turn::Cycle;
    log.cycle = {2110, 2111};
    for (int id : log.cycle) f.items[id] = log;
    ItemFacts wall;
    wall.turn = Turn::Fixed;
    f.items[1026] = wall;
    ItemFacts odd;
    odd.turn = Turn::Cycle;
    odd.cycle = {3000, 3001, 3002};
    for (int id : odd.cycle) f.items[id] = odd;
    return f;
}

static const Cell *cellAt(const std::vector<Cell> &cells, int x, int y)
{
    for (const Cell &c : cells)
        if (c.dx == x && c.dy == y) return &c;
    return nullptr;
}

static void testLabels()
{
    CHECK(label(Label::Stamps) == "Stamps" && label(Label::Stamps, "pt") == "Carimbos");
    CHECK(menuLabel(Label::SaveStamp) == "Save Selection as Stamp (Salvar sele\xC3\xA7\xC3\xA3o como carimbo)");
    CHECK(label(Label::ScatterBrush, "pt-BR") == "Pincel de espalhar");
    CHECK(label(Label::Spacing, "pt") == "Espa\xC3\xA7" "amento");
    for (Label l : {Label::Stamps, Label::SaveStamp, Label::AddVariant, Label::UseStamp, Label::PlaceStamp, Label::RandomTurn,
                    Label::RandomMirror, Label::KeepGround, Label::Weight, Label::ScatterBrush, Label::ScatterItems,
                    Label::Density, Label::Spacing})
        CHECK(!label(l).empty() && !label(l, "pt").empty() && label(l) != label(l, "pt"));
}

static void testFromTiles()
{
    std::string err;
    Variant v = variantFromTiles(campTiles(), false, err);
    CHECK(err.empty());
    // the ground-only tile is gone, the border piece left out, cells relative to 100, 50
    CHECK(v.cells.size() == 4);
    CHECK(width(v) == 3 && height(v) == 2);
    const Cell *log = cellAt(v.cells, 2, 0);
    CHECK(log && log->items == std::vector<int>{2110});
    CHECK(cellAt(v.cells, 0, 1) == nullptr);
    CHECK(itemCount(v) == 4);

    Variant g = variantFromTiles(campTiles(), true, err);
    CHECK(err.empty() && g.cells.size() == 5 && itemCount(g) == 9);
    CHECK(cellAt(g.cells, 0, 1) && cellAt(g.cells, 0, 1)->items == std::vector<int>{4526});
    CHECK(cellAt(g.cells, 2, 0)->items == (std::vector<int>{4526, 2110}));

    // only ground: nothing without keepGround
    std::vector<SourceTile> bare = {{5, 5, {src(4526, true)}}};
    CHECK(variantFromTiles(bare, false, err).cells.empty() && !err.empty());
    CHECK(!variantFromTiles(bare, true, err).cells.empty() && err.empty());
    // the top-left kept cell is 0, 0 even when the selection starts with an empty tile
    std::vector<SourceTile> shifted = {{10, 10, {src(4526, true)}}, {12, 11, {src(2700)}}, {11, 12, {src(2701)}}};
    Variant s = variantFromTiles(shifted, false, err);
    CHECK(err.empty() && width(s) == 2 && height(s) == 2 && cellAt(s.cells, 1, 0) && cellAt(s.cells, 0, 1));
    // too big
    std::vector<SourceTile> wide = {{0, 0, {src(1)}}, {kMaxSide, 0, {src(1)}}};
    CHECK(variantFromTiles(wide, false, err).cells.empty() && err.find("at most") == 0);
}

static Stamp camp()
{
    std::string err;
    Stamp s;
    s.name = "Camp";
    Variant a = variantFromTiles(campTiles(), false, err);
    a.weight = 3;
    Variant b;
    b.cells = {{0, 0, {1484}}, {1, 0, {2700}}};
    b.weight = 1;
    s.variants = {a, b};
    return s;
}

static void testValidate()
{
    Stamp s = camp();
    CHECK(validate(s).empty());
    Stamp n = s;
    n.name.clear();
    CHECK(!validate(n).empty());
    Stamp w = s;
    w.variants[1].weight = 0;
    CHECK(validate(w) == "variant 2: the weight is 1 to 100");
    w.variants[1].weight = kMaxWeight + 1;
    CHECK(!validate(w).empty());
    Stamp d = s;
    d.variants[1].cells.push_back({0, 0, {5}});
    CHECK(validate(d) == "variant 2: a tile twice");
    Stamp e = s;
    e.variants[1].cells[0].items.clear();
    CHECK(validate(e) == "variant 2: a tile without items");
    Stamp neg = s;
    neg.variants[1].cells[0].dx = -1;
    CHECK(!validate(neg).empty());
    Stamp none;
    none.name = "x";
    CHECK(validate(none) == "the stamp has no variant");
    Stamp many = s;
    many.variants.assign(kMaxVariants + 1, s.variants[1]);
    CHECK(!validate(many).empty());
    Stamp badId = s;
    badId.variants[1].cells[0].items = {70000};
    CHECK(validate(badId) == "variant 2: a bad item id");
}

static void testTurnAndMirror()
{
    const Facts f = facts();
    CHECK(turnedId(1423, f, 1) == 1424 && turnedId(1426, f, 1) == 1423 && turnedId(1424, f, 2) == 1426);
    CHECK(turnedId(1423, f, -1) == 1426);
    CHECK(turnedId(2110, f, 1) == 2111 && turnedId(2110, f, 2) == 2110);
    CHECK(turnedId(2700, f, 1) == 2700);
    CHECK(turnedId(1026, f, 1) == 1026);

    const Stamp s = camp();
    const Variant &v = s.variants[0];
    CHECK(canTurn(v, f, 0) && canTurn(v, f, 1) && canTurn(v, f, 2) && canTurn(v, f, 3));
    // the bench has a cycle of 4: no mirror (the cycle does not say which piece faces east)
    CHECK(!canMirror(v, f));
    CHECK(canMirror(s.variants[1], f));
    Variant logOnly;
    logOnly.cells = {{0, 0, {2110}}, {1, 0, {2700}}};
    CHECK(canMirror(logOnly, f));
    Variant wall;
    wall.cells = {{0, 0, {1026}}};
    CHECK(canTurn(wall, f, 0) && !canTurn(wall, f, 1) && !canTurn(wall, f, 2) && !canMirror(wall, f));
    Variant odd;
    odd.cells = {{0, 0, {3000}}};
    CHECK(!canTurn(odd, f, 1) && !canMirror(odd, f));

    // a quarter turn clockwise: 3 x 2 becomes 2 x 3; (0,0) -> (1,0), (2,0) -> (1,2), (1,1) -> (0,1)
    const Variant t = transformed(v, f, 1, false);
    CHECK(width(t) == 2 && height(t) == 3);
    CHECK(cellAt(t.cells, 1, 0) && cellAt(t.cells, 1, 0)->items == std::vector<int>{1424}); // the bench turned
    CHECK(cellAt(t.cells, 1, 2) && cellAt(t.cells, 1, 2)->items == std::vector<int>{2111}); // the log turned
    CHECK(cellAt(t.cells, 0, 1) && cellAt(t.cells, 0, 1)->items == std::vector<int>{2700});
    CHECK(cellAt(t.cells, 1, 1) && cellAt(t.cells, 1, 1)->items == std::vector<int>{1484});
    // four quarter turns are the stamp again
    Variant r = v;
    for (int i = 0; i < 4; ++i) r = transformed(r, f, 1, false);
    CHECK(r.cells.size() == v.cells.size());
    for (const Cell &c : v.cells) CHECK(cellAt(r.cells, c.dx, c.dy) && cellAt(r.cells, c.dx, c.dy)->items == c.items);
    // a half turn equals two quarter turns
    const Variant h1 = transformed(v, f, 2, false), h2 = transformed(transformed(v, f, 1, false), f, 1, false);
    CHECK(h1.cells.size() == h2.cells.size());
    for (const Cell &c : h1.cells) CHECK(cellAt(h2.cells, c.dx, c.dy) && cellAt(h2.cells, c.dx, c.dy)->items == c.items);
    // a mirror swaps left and right
    const Variant m = transformed(logOnly, f, 0, true);
    CHECK(cellAt(m.cells, 0, 0)->items == std::vector<int>{2700} && cellAt(m.cells, 1, 0)->items == std::vector<int>{2110});
    CHECK(transformed(v, f, 0, false).weight == v.weight);
}

static void testPlace()
{
    const Facts f = facts();
    Stamp s = camp();
    // the weights 3 : 1 over many seeds
    int counts[2] = {0, 0};
    for (uint32_t seed = 1; seed <= 4000; ++seed) {
        const Placement p = place(s, f, seed, 0, 0);
        CHECK(p.ok());
        if (p.ok()) ++counts[p.variant];
        CHECK(p.quarter == 0 && !p.mirror); // the stamp does not ask for turns
    }
    CHECK(counts[0] > 2800 && counts[0] < 3200 && counts[0] + counts[1] == 4000);
    // the same seed, the same placement
    const Placement a = place(s, f, 77, 10, 20), b = place(s, f, 77, 10, 20);
    CHECK(a.variant == b.variant && a.cells.size() == b.cells.size() && a.x0 == b.x0 && a.y0 == b.y0);
    // the anchor is the centre cell: the 3 x 2 variant at 10, 20 starts at 9, 19
    Stamp one = s;
    one.variants.resize(1);
    const Placement c = place(one, f, 5, 10, 20);
    CHECK(c.x0 == 9 && c.y0 == 19);
    CHECK(cellAt(c.cells, 10, 19) && cellAt(c.cells, 10, 19)->items == std::vector<int>{1484});
    // random turns: all four show up, every one keeps the cells
    one.randomTurn = true;
    std::set<int> quarters;
    for (uint32_t seed = 1; seed <= 200; ++seed) {
        const Placement p = place(one, f, seed, 0, 0);
        quarters.insert(p.quarter);
        CHECK(p.cells.size() == 4 && !p.mirror);
    }
    CHECK(quarters.size() == 4);
    // random mirror on a stamp that cannot mirror: never
    one.randomMirror = true;
    for (uint32_t seed = 1; seed <= 50; ++seed) CHECK(!place(one, f, seed, 0, 0).mirror);
    // a wall stamp with random turns stays as drawn
    Stamp w;
    w.name = "Wall";
    w.randomTurn = true;
    w.randomMirror = true;
    Variant wv;
    wv.cells = {{0, 0, {1026}}, {1, 0, {1026}}};
    w.variants = {wv};
    for (uint32_t seed = 1; seed <= 50; ++seed) {
        const Placement p = place(w, f, seed, 0, 0);
        CHECK(p.quarter == 0 && !p.mirror);
    }
    // a mirrorable stamp mirrors about half the time
    Stamp lm;
    lm.name = "Log";
    lm.randomMirror = true;
    Variant lv;
    lv.cells = {{0, 0, {2110}}, {1, 0, {2700}}};
    lm.variants = {lv};
    int mirrored = 0;
    for (uint32_t seed = 1; seed <= 400; ++seed) mirrored += place(lm, f, seed, 0, 0).mirror ? 1 : 0;
    CHECK(mirrored > 150 && mirrored < 250);
    // an invalid stamp is refused
    Stamp bad;
    bad.name = "x";
    CHECK(!place(bad, f, 1, 0, 0).ok());
    CHECK(pickVariant(s, 0.0) == 0 && pickVariant(s, 0.74) == 0 && pickVariant(s, 0.76) == 1 && pickVariant(s, 0.9999) == 1);
}

static void testJson()
{
    Stamp s;
    s.name = "Camp \"A\"";
    s.randomTurn = true;
    Variant v;
    v.weight = 2;
    v.cells = {{0, 0, {1484, 2700}}, {1, 0, {2110}}};
    s.variants = {v};
    CHECK(stampJson(s) == "{\"v\":1,\"name\":\"Camp \\\"A\\\"\",\"randomTurn\":true,\"randomMirror\":false,\"variants\":"
                          "[{\"weight\":2,\"cells\":[[0,0,[1484,2700]],[1,0,[2110]]]}]}");
    CHECK(stampsJson({}) == "[]");
    CHECK(stampsJson({s, s}).size() == 2 * stampJson(s).size() + 3);
    const Facts f = facts();
    CHECK(describe(s, f) == "Camp \"A\" (1 variant, 2 x 1, turns)");
    CHECK(describe(camp(), f) == "Camp (2 variants, 3 x 2)");
}

static std::vector<Pos> square(int x0, int y0, int n)
{
    std::vector<Pos> out;
    for (int y = y0; y < y0 + n; ++y)
        for (int x = x0; x < x0 + n; ++x) out.push_back({x, y});
    return out;
}

static void testScatter()
{
    const std::vector<ScatterItem> items = {{2700, 3}, {2701, 1}};
    ScatterOptions o;
    o.density = 0.25;
    o.spacing = 0;
    o.seed = 9;
    // 20 x 20 free tiles, density 25%, no spacing: 100 items
    ScatterPlan p = scatter(square(0, 0, 20), items, {}, {}, o);
    CHECK(p.ok() && p.eligible == 400 && p.target == 100 && p.placed.size() == 100);
    std::set<Pos> seen;
    int big = 0;
    for (const auto &pi : p.placed) {
        CHECK(seen.insert(pi.first).second); // one item a tile
        CHECK(pi.second == 2700 || pi.second == 2701);
        big += pi.second == 2700;
    }
    CHECK(big > 60 && big < 90); // weight 3 : 1
    // the same seed, the same spread; another seed, another
    const ScatterPlan q = scatter(square(0, 0, 20), items, {}, {}, o);
    CHECK(q.placed == p.placed);
    o.seed = 10;
    CHECK(scatter(square(0, 0, 20), items, {}, {}, o).placed != p.placed);

    // spacing 3: no two items closer than 3 tiles, the target cannot be reached
    o.spacing = 3;
    o.density = 1.0;
    p = scatter(square(0, 0, 20), items, {}, {}, o);
    CHECK(p.target == 400 && p.placed.size() < 100 && p.placed.size() > 20 && p.tooClose > 0);
    for (size_t i = 0; i < p.placed.size(); ++i)
        for (size_t j = i + 1; j < p.placed.size(); ++j) {
            const int dx = p.placed[i].first.x - p.placed[j].first.x, dy = p.placed[i].first.y - p.placed[j].first.y;
            CHECK(dx * dx + dy * dy >= 9);
        }

    // blocked tiles take nothing; occupied ones keep the spacing
    o.spacing = 2;
    o.density = 1.0;
    std::vector<Pos> blocked = square(0, 0, 5);
    blocked.erase(blocked.begin()); // 0, 0 stays free
    const std::vector<Pos> occupied = {{0, 2}};
    p = scatter(square(0, 0, 5), items, blocked, occupied, o);
    CHECK(p.blocked == 24 && p.eligible == 1);
    CHECK(p.placed.size() == 1 && p.placed[0].first == (Pos{0, 0}));
    p = scatter(square(0, 0, 5), items, blocked, {{0, 1}}, o);
    CHECK(p.placed.empty() && p.tooClose == 1);
    // an occupied tile in the area is never filled again, even with spacing 0
    o.spacing = 0;
    p = scatter({{3, 3}}, items, {}, {{3, 3}}, o);
    CHECK(p.placed.empty());

    // density on one tile: by chance, about the density over many seeds
    o.density = 0.3;
    int hits = 0;
    for (uint32_t seed = 1; seed <= 2000; ++seed) {
        o.seed = seed;
        hits += static_cast<int>(scatter({{0, 0}}, items, {}, {}, o).placed.size());
    }
    CHECK(hits > 500 && hits < 700);

    // refusals and clamps
    CHECK(!scatter(square(0, 0, 3), {}, {}, {}, o).ok());
    CHECK(!scatter(square(0, 0, 3), {{0, 5}, {7, 0}}, {}, {}, o).ok());
    CHECK(scatter({}, items, {}, {}, o).placed.empty());
    CHECK(clampDensity(5.0) == 1.0 && clampDensity(0.0) == 0.01 && clampDensity(-1.0) == 0.01);
    CHECK(clampSpacing(-2) == 0 && clampSpacing(99) == kMaxSpacing);
    // duplicates in the area count once
    o.density = 1.0;
    o.spacing = 0;
    p = scatter({{1, 1}, {1, 1}, {2, 1}}, items, {}, {}, o);
    CHECK(p.eligible == 2 && p.placed.size() == 2);
    // negative positions work
    o.spacing = 2;
    p = scatter(square(-10, -10, 8), items, {}, {}, o);
    CHECK(!p.placed.empty());
    for (size_t i = 0; i < p.placed.size(); ++i)
        for (size_t j = i + 1; j < p.placed.size(); ++j) {
            const int dx = p.placed[i].first.x - p.placed[j].first.x, dy = p.placed[i].first.y - p.placed[j].first.y;
            CHECK(dx * dx + dy * dy >= 4);
        }
    CHECK(pickItem(items, 0.0) == 2700 && pickItem(items, 0.76) == 2701 && pickItem({}, 0.5) == 0);
}

int main()
{
    testLabels();
    testFromTiles();
    testValidate();
    testTurnAndMirror();
    testPlace();
    testJson();
    testScatter();
    if (failures) {
        std::fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("stamps core: all checks passed\n");
    return 0;
}
