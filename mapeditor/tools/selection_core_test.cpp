// Test of the selection tools core of our map editor (O824, patch 0022, editor/core/cindersselection.h):
// Learn from Map, Auto-complete Selection, Auto-organize Selection.
// The header and cindersscenario.h (patch 0017) are cut out of the patches (step "Map editor selection tools" of
// .github/workflows/ci.yml) and built with g++ -std=c++17 -I DIR.
#include "cindersselection.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

using namespace cinders_select;
namespace cs = cinders_scenario;

static int failures = 0;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond)) {                                                                 \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
            ++failures;                                                                \
        }                                                                              \
    } while (0)

static bool near(double a, double b, double tol) { return a > b - tol && a < b + tol; }

static StackItem ground(int id, const std::string &brush)
{
    StackItem it;
    it.id = id;
    it.kind = Kind::Ground;
    it.brush = brush;
    it.category = 0;
    return it;
}

static StackItem item(int id, Kind kind, const std::string &brush, int category = 2, int topOrder = 0, bool block = false)
{
    StackItem it;
    it.id = id;
    it.kind = kind;
    it.brush = brush;
    it.category = category;
    it.topOrder = topOrder;
    it.block = block;
    return it;
}

static cs::Table table()
{
    cs::Table t;
    t.joiners = {"with", "com", "and", "e"};
    t.stopwords = {"a", "the"};
    cs::Concept cave;
    cave.key = "cave";
    cave.words = {"cave", "caverna"};
    cave.grounds = {{351, 1}};
    t.concepts.push_back(cave);
    cs::Concept earth;
    earth.key = "earth";
    earth.words = {"rock"};
    earth.grounds = {{101, 1}};
    t.concepts.push_back(earth);
    cs::Concept road;
    road.key = "road";
    road.words = {"road", "estrada"};
    road.role = "path";
    road.grounds = {{3152, 1}};
    t.concepts.push_back(road);
    return t;
}

// a 20 x 20 painted area: grass (two ids, mixed per tile) with a mud pond of 6 x 5 in a corner, trees on grass,
// stones on mud, a border piece on the mud edge, a wall along part of the top row
static std::vector<Tile> painted(std::vector<int> *grid = nullptr)
{
    std::vector<Tile> tiles;
    if (grid) grid->assign(400, 0);
    for (int y = 0; y < 20; ++y)
        for (int x = 0; x < 20; ++x) {
            Tile t;
            t.x = 1000 + x;
            t.y = 2000 + y;
            const bool mud = x >= 14 && y >= 15;
            const uint32_t h = cs::hash4(5, x, y, 1);
            const int gid = mud ? 103 : (h % 3 == 0 ? 4527 : 4526);
            t.items.push_back(ground(gid, mud ? "mud" : "grass"));
            if (grid) (*grid)[static_cast<size_t>(y) * 20 + x] = gid;
            if (mud && x == 14) t.items.push_back(item(4600, Kind::Border, "", 1, 1));
            if (y == 0 && x < 5) t.items.push_back(item(1026, Kind::Wall, "stone wall", 1, 2, true));
            if (!mud && y > 0 && h % 5 == 1) t.items.push_back(item(h % 2 ? 2700 : 2703, Kind::Decor, "doodad:trees", 2, 0, true));
            if (mud && h % 3 == 1) t.items.push_back(item(3610, Kind::Decor, "", 2));
            tiles.push_back(t);
        }
    return tiles;
}

static std::vector<int> applySteps(std::vector<int> v, const std::vector<std::pair<int, int>> &steps)
{
    for (const auto &s : steps) {
        const int value = v[static_cast<size_t>(s.first)];
        v.erase(v.begin() + s.first);
        v.insert(v.begin() + s.second, value);
    }
    return v;
}

int main()
{
    // ---- labels
    {
        CHECK(actionName(Action::LearnFromMap) == "Learn from Map");
        CHECK(actionName(Action::LearnFromMap, "pt") == "Aprender do mapa");
        CHECK(actionName(Action::AutoComplete, "pt") == "Auto-completar sele\xC3\xA7\xC3\xA3o");
        CHECK(actionName(Action::AutoOrganize, "pt-BR") == "Auto-organizar sele\xC3\xA7\xC3\xA3o");
        CHECK(actionName(Action::AutoOrganize) == "Auto-organize Selection");
        CHECK(menuLabel(Action::AutoComplete) == "Auto-complete Selection (Auto-completar sele\xC3\xA7\xC3\xA3o)");
        Action a = Action::LearnFromMap;
        CHECK(actionFromKey("autoorganize", a) && a == Action::AutoOrganize);
        CHECK(actionFromKey("AutoCompletar", a) && a == Action::AutoComplete);
        CHECK(actionFromKey("aprender", a) && a == Action::LearnFromMap);
        CHECK(!actionFromKey("delete", a));
        CHECK(slug("Minha Caverna!") == "minhacaverna");
        CHECK(slug("P\xC3\xA2ntano 2") == "pantano2");
        CHECK(slug("  !! ").empty());
        CHECK(slug(std::string(50, 'a')).size() == 32);
    }

    // ---- learn: shares and statistics
    {
        const std::vector<Tile> tiles = painted();
        const Profile p = learn(tiles, "Green Mire");
        CHECK(p.ok());
        CHECK(p.word == "greenmire");
        CHECK(p.tiles == 400 && p.groundTiles == 400);
        CHECK(p.grounds.size() == 2);
        CHECK(p.grounds[0].brush == "grass" && p.grounds[0].tiles == 370 && near(p.grounds[0].share, 0.925, 1e-9));
        CHECK(p.grounds[1].brush == "mud" && p.grounds[1].tiles == 30 && p.grounds[1].ids.size() == 1);
        CHECK(p.grounds[0].ids.size() == 2 && p.grounds[0].ids[0].id == 4526 && p.grounds[0].ids[0].weight > p.grounds[0].ids[1].weight);
        CHECK(p.borderItems == 5);
        CHECK(p.walls.size() == 1 && p.walls[0].brush == "stone wall" && p.walls[0].tiles == 5);
        CHECK(p.decor.size() == 2);
        const DecorShare *trees = nullptr, *stones = nullptr;
        for (const DecorShare &d : p.decor) {
            if (d.group == "doodad:trees") trees = &d;
            if (d.group == "item:3610") stones = &d;
        }
        CHECK(trees && stones);
        if (trees && stones) {
            CHECK(trees->ground == "grass" && trees->block && trees->ids.size() == 2);
            CHECK(stones->ground == "mud" && !stones->block);
            CHECK(near(trees->density, static_cast<double>(trees->tiles) / 370.0, 1e-9));
            CHECK(trees->density > 0.1 && trees->density < 0.3);
            CHECK(near(stones->density, static_cast<double>(stones->tiles) / 30.0, 1e-9));
        }
        CHECK(near(p.decorDensity, static_cast<double>(p.decorTiles) / 400.0, 1e-9));
        const std::vector<std::string> lines = summary(p);
        CHECK(lines.size() == 5 && lines[0].find("greenmire") != std::string::npos);
        CHECK(lines[3].find("stone wall") != std::string::npos);

        // too few tiles, no name, a tile with no ground counts for the total only
        std::vector<Tile> few(tiles.begin(), tiles.begin() + 20);
        CHECK(!learn(few, "small").ok());
        CHECK(!learn(tiles, "!!").ok());
        std::vector<Tile> withEmpty = tiles;
        withEmpty.push_back(Tile{5, 5, false, {item(2700, Kind::Decor, "doodad:trees")}});
        const Profile q = learn(withEmpty, "x");
        CHECK(q.ok() && q.tiles == 401 && q.groundTiles == 400 && q.decor.size() == 2);
    }

    // ---- JSON: counts and shares, no position
    {
        const Profile p = learn(painted(), "Green \"Mire\"\\");
        const std::string j = profileJson(p);
        CHECK(j.compare(0, 7, "{\"v\":1,") == 0);
        CHECK(j.find("\"name\":\"Green \\\"Mire\\\"\\\\\"") != std::string::npos);
        CHECK(j.find("\"word\":\"greenmire\"") != std::string::npos);
        CHECK(j.find("\"brush\":\"grass\"") != std::string::npos);
        CHECK(j.find("\"group\":\"doodad:trees\"") != std::string::npos);
        CHECK(j.find("\"x\"") == std::string::npos && j.find("\"y\"") == std::string::npos);
        CHECK(j.find("1000") == std::string::npos && j.find("2000") == std::string::npos); // no coordinate
        CHECK(j.back() == '}');
    }

    // ---- validate a profile read back
    {
        Profile p = learn(painted(), "Green Mire");
        p.word.clear();
        p.grounds[0].share = 3.0;
        p.decor[0].ids.push_back({0, 1});
        p.decor[0].ids.push_back({70000, 1});
        const size_t before = p.decor[0].ids.size();
        CHECK(validate(p).empty());
        CHECK(p.word == "greenmire" && p.grounds[0].share == 1.0 && p.decor[0].ids.size() == before - 2);
        Profile bad;
        bad.name = "x";
        CHECK(!validate(bad).empty());
    }

    // ---- the profile in the table, the prompt, the area it makes
    {
        cs::Table t = table();
        const Profile p = learn(painted(), "Green Mire");
        CHECK(wordTaken(t, "caves") == "cave");
        CHECK(wordTaken(t, "greenmire").empty());
        const size_t stock = t.concepts.size();
        const int main = addToTable(t, p);
        CHECK(main == static_cast<int>(stock));
        CHECK(t.concepts.size() == stock + 2);
        CHECK(t.concepts[static_cast<size_t>(main)].key == "learned:greenmire");
        CHECK(t.concepts[stock + 1].key == "learned:greenmire/mud");
        CHECK(t.concepts[stock + 1].words.empty()); // a patch is not a word of its own
        CHECK(wordTaken(t, "greenmire").empty());   // learned words are not taken
        CHECK(t.concepts[static_cast<size_t>(main)].decor.size() == 1);
        CHECK(t.concepts[static_cast<size_t>(main)].decor[0].block);
        CHECK(t.concepts[stock + 1].decor.size() == 1 && t.concepts[stock + 1].decor[0].name == "item:3610");
        // learning the same word again replaces it
        CHECK(addToTable(t, p) == static_cast<int>(stock) && t.concepts.size() == stock + 2);
        Profile second = learn(painted(), "Other");
        addToTable(t, second);
        CHECK(t.concepts.size() == stock + 4);
        removeLearned(t, "greenmire");
        CHECK(t.concepts.size() == stock + 2 && t.find("learned:other") == static_cast<int>(stock));
        removeLearned(t);
        CHECK(t.concepts.size() == stock);
        addToTable(t, p);

        cs::Prompt pr = expandLearned(t, cs::parsePrompt(t, "greenmire with road"));
        CHECK(pr.concepts.size() == 3);
        CHECK(pr.concepts[0] == t.find("learned:greenmire") && pr.concepts[1] == t.find("learned:greenmire/mud")
              && pr.concepts[2] == t.find("road"));
        CHECK(expandLearned(t, cs::parsePrompt(t, "cave with road")).concepts.size() == 2);

        cs::Options o;
        o.width = 60;
        o.height = 60;
        o.seed = 11;
        o.organicEdge = false;
        const cs::Prompt only = expandLearned(t, cs::parsePrompt(t, "greenmire"));
        const cs::Result r = cs::generate(t, only, o);
        CHECK(r.ok);
        int grass = 0, mud = 0, trees = 0, other = 0;
        std::vector<int> out(static_cast<size_t>(o.width) * o.height, 0);
        for (size_t i = 0; i < r.floors[0].cells.size(); ++i) {
            const cs::Cell &c = r.floors[0].cells[i];
            out[i] = c.ground;
            if (c.ground == 4526 || c.ground == 4527) ++grass;
            else if (c.ground == 103) ++mud;
            else ++other;
            for (uint16_t id : c.items)
                if (id == 2700 || id == 2703) ++trees;
        }
        CHECK(other == 0);
        const double mudShare = static_cast<double>(mud) / (grass + mud);
        CHECK(mudShare > 0.03 && mudShare < 0.15); // learned 7.5%
        const double treeShare = static_cast<double>(trees) / grass;
        CHECK(treeShare > 0.08 && treeShare < 0.30);
        // the copy guard: no 8 x 8 window of the area repeats one of the source
        std::vector<int> ref;
        painted(&ref);
        CHECK(!copiesWindow(ref, 20, 20, out, o.width, o.height, 8));
        CHECK(copiesWindow(ref, 20, 20, ref, 20, 20, 8)); // the guard sees a real copy
    }

    // ---- decoration chances in order
    {
        const std::vector<double> c = detail::sequentialChances({0.2, 0.2, 0.6});
        CHECK(near(c[0], 0.2, 1e-9) && near(c[1], 0.25, 1e-9) && near(c[2], 1.0, 1e-9));
        CHECK(detail::sequentialChances({1.0, 0.5})[1] == 0.0);
    }

    // ---- auto-complete
    {
        // a 5 x 4 selection of grass with one sand tile, a tile with no ground, a house tile with no ground and a hole
        std::vector<Tile> sel;
        for (int y = 0; y < 4; ++y)
            for (int x = 0; x < 5; ++x) {
                if (x == 2 && y == 1) continue; // the hole
                Tile t;
                t.x = 100 + x;
                t.y = 200 + y;
                if (x == 4 && y == 3) t.items.push_back(ground(231, "sand"));
                else if (x == 0 && y == 2) t.items.push_back(item(2700, Kind::Decor, "doodad:trees"));
                else if (x == 1 && y == 3) t.house = true;
                else t.items.push_back(ground(y == 0 ? 4527 : 4526, "grass"));
                sel.push_back(t);
            }
        const auto dom = dominantGround(sel);
        CHECK(dom.first == "grass" && dom.second == 4526);
        FillPlan plan = fillPlan(sel, Rect{});
        CHECK(plan.ok() && !plan.usedRect);
        CHECK(plan.fromSelected == 1 && plan.houseSkipped == 1 && plan.fromHoles == 1);
        CHECK(plan.targets.size() == 2);
        CHECK(plan.targets[0] == std::make_pair(102, 201) && plan.targets[1] == std::make_pair(100, 202));
        // a dragged rectangle a row wider: the empty row is filled as well
        plan = fillPlan(sel, Rect{true, 100, 200, 104, 204});
        CHECK(plan.ok() && plan.usedRect && plan.fromHoles == 6 && plan.targets.size() == 7);
        // a rectangle that does not hold the selection is not the area
        plan = fillPlan(sel, Rect{true, 101, 200, 104, 204});
        CHECK(plan.ok() && !plan.usedRect && plan.targets.size() == 2);
        // a gap open to the outside is no hole
        std::vector<uint8_t> mask{1, 1, 1, 1, 0, 1, 1, 1, 1};
        CHECK(enclosedHoles(mask, 3, 3)[4] == 1);
        mask = {1, 0, 1, 1, 0, 1, 1, 1, 1};
        CHECK(enclosedHoles(mask, 3, 3)[4] == 0);
        // nothing to copy, nothing selected
        std::vector<Tile> bare{Tile{1, 1, false, {}}};
        CHECK(!fillPlan(bare, Rect{}).ok());
        CHECK(!fillPlan({}, Rect{}).ok());
        // a ground without a brush is keyed by its id
        std::vector<Tile> raw{Tile{1, 1, false, {ground(900, "")}}, Tile{2, 1, false, {ground(900, "")}}, Tile{3, 1, false, {}}};
        plan = fillPlan(raw, Rect{});
        CHECK(plan.ok() && plan.brush == "id:900" && plan.groundId == 900 && plan.targets.size() == 1);
    }

    // ---- auto-organize
    {
        // decor, border (top order 1), ground, wall (top order 2), border again, decor duplicate, a second ground
        std::vector<StackItem> stack{item(2700, Kind::Decor, "doodad:trees"),
                                     item(4600, Kind::Border, "", 1, 1),
                                     ground(4526, "grass"),
                                     item(1026, Kind::Wall, "stone wall", 1, 2),
                                     item(4600, Kind::Border, "", 1, 1),
                                     item(2700, Kind::Decor, "doodad:trees"),
                                     ground(4527, "grass"),
                                     item(3031, Kind::Decor, "", 2)};
        stack[7].count = 5;
        StackPlan plan = organizeStack(stack);
        CHECK(plan.changed && plan.duplicates == 2 && plan.extraGrounds == 1);
        CHECK(plan.order == (std::vector<int>{2, 1, 3, 0, 7}));
        CHECK(plan.removed == (std::vector<int>{6, 5, 4}));
        std::vector<int> cur;
        for (int i = 0; i < static_cast<int>(stack.size()); ++i)
            if (std::find(plan.removed.begin(), plan.removed.end(), i) == plan.removed.end()) cur.push_back(i);
        CHECK(applySteps(cur, moveSteps(cur, plan.order)) == plan.order);

        // attributes keep an item: a second ground with an action id stays above the first, a copy with text stays
        stack[6].extra = true;
        stack[5].extra = true;
        plan = organizeStack(stack);
        CHECK(plan.extraGrounds == 0 && plan.duplicates == 1);
        CHECK(plan.order == (std::vector<int>{2, 6, 1, 3, 0, 5, 7}));
        // a different count is no duplicate
        std::vector<StackItem> coins{ground(4526, "grass"), item(3031, Kind::Decor, ""), item(3031, Kind::Decor, "")};
        coins[2].count = 7;
        CHECK(organizeStack(coins).duplicates == 0 && !organizeStack(coins).changed);
        coins[2].count = 1;
        CHECK(organizeStack(coins).duplicates == 1);
        // a tidy stack stays as it is
        std::vector<StackItem> tidy{ground(4526, "grass"), item(4600, Kind::Border, "", 1, 1), item(1026, Kind::Wall, "w", 1, 2),
                                    item(2700, Kind::Decor, "doodad:trees")};
        plan = organizeStack(tidy);
        CHECK(!plan.changed && plan.removed.empty() && moveSteps({0, 1, 2, 3}, plan.order).empty());
        // equal top orders keep their order; the common items keep theirs
        std::vector<StackItem> same{item(5, Kind::Decor, "", 2), item(4, Kind::Border, "", 1, 1), item(3, Kind::Border, "", 1, 1),
                                    item(2, Kind::Decor, "", 2)};
        CHECK(organizeStack(same).order == (std::vector<int>{1, 2, 0, 3}));
        CHECK(organizeStack({}).order.empty() && !organizeStack({}).changed);

        // the moves reach any order
        uint32_t s = 1;
        for (int round = 0; round < 200; ++round) {
            const int n = 1 + static_cast<int>(cs::hash4(9, round, 0, 3) % 9);
            std::vector<int> from(static_cast<size_t>(n)), to;
            for (int i = 0; i < n; ++i) from[static_cast<size_t>(i)] = i;
            to = from;
            for (int i = n - 1; i > 0; --i) {
                s = cs::mix32(s + static_cast<uint32_t>(round));
                std::swap(to[static_cast<size_t>(i)], to[s % static_cast<uint32_t>(i + 1)]);
            }
            const auto steps = moveSteps(from, to);
            CHECK(applySteps(from, steps) == to);
            CHECK(static_cast<int>(steps.size()) < n);
        }
    }

    if (failures) {
        std::fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("selection core: all checks passed\n");
    return 0;
}
