// Test of the scenario generator core of our map editor (O824, patch 0018, editor/core/cindersscenario.h).
// The header is cut out of the patch (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.
#include "cindersscenario.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

using namespace cinders_scenario;

static int failures = 0;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond)) {                                                                 \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
            ++failures;                                                                \
        }                                                                              \
    } while (0)

static Concept makeConcept(const std::string &key, std::vector<std::string> words, const std::string &role,
                       std::vector<Weighted> grounds, std::vector<DecorGroup> decor = {})
{
    Concept c;
    c.key = key;
    c.words = std::move(words);
    c.role = role;
    c.grounds = std::move(grounds);
    c.decor = std::move(decor);
    return c;
}

static Table table()
{
    Table t;
    t.joiners = {"with", "com", "and", "e", "of", "de"};
    t.stopwords = {"a", "an", "the", "um", "uma", "some"};
    DecorGroup trees{"trees", {{2700, 2}, {2703, 1}}, 0.20, true};
    DecorGroup tufts{"tufts", {{6216, 1}, {6217, 1}}, 0.10, false};
    DecorGroup stones{"stones", {{3610, 1}}, 0.08, false};
    t.concepts.push_back(makeConcept("grass", {"grass", "grama", "plains"}, "area", {{4526, 3}, {4527, 1}}, {tufts}));
    t.concepts.push_back(makeConcept("forest", {"forest", "floresta", "woods"}, "area", {{4526, 1}}, {trees, tufts}));
    t.concepts.push_back(makeConcept("cave", {"cave", "caverna"}, "area", {{351, 6}, {352, 1}}, {stones}));
    t.concepts.push_back(makeConcept("earth", {"rock"}, "area", {{101, 1}}));
    t.concepts.push_back(makeConcept("desert", {"desert", "deserto"}, "area", {{231, 1}}));
    t.concepts.push_back(makeConcept("swamp", {"swamp", "pantano", "mire"}, "area", {{11561, 1}}));
    t.concepts.push_back(makeConcept("road", {"road", "estrada", "caminho", "path"}, "path", {{3152, 1}}));
    t.concepts.push_back(makeConcept("river", {"river", "rio"}, "river", {{36456, 1}}));
    t.concepts.push_back(makeConcept("water", {"water", "agua", "lake"}, "water", {{36456, 1}}));
    t.concepts[6].width = 2;
    t.shore = {{"n", 36495}, {"e", 36483}, {"s", 36498}, {"w", 36501}, {"ne", 36496}, {"nw", 36497},
               {"se", 36499}, {"sw", 36500}, {"in_ne", 36485}, {"in_nw", 36491}, {"in_se", 36492},
               {"in_sw", 36494}, {"in_ns", 36487}, {"in_ew", 36484}, {"in_nse", 36488}, {"in_new", 36486},
               {"in_nsw", 36490}, {"in_sew", 36493}, {"in_nsew", 36489}};
    return t;
}

static bool sameResult(const Result &a, const Result &b)
{
    if (a.floors.size() != b.floors.size() || a.tiles != b.tiles || a.decorations != b.decorations) return false;
    for (size_t f = 0; f < a.floors.size(); ++f)
        for (size_t i = 0; i < a.floors[f].cells.size(); ++i) {
            const Cell &x = a.floors[f].cells[i], &y = b.floors[f].cells[i];
            if (x.kind != y.kind || x.ground != y.ground || x.items != y.items || x.path != y.path) return false;
        }
    return true;
}

static int countConcept(const Result &r, int c, size_t floor = 0)
{
    int n = 0;
    for (const Cell &cell : r.floors[floor].cells)
        if (cell.kind == c) ++n;
    return n;
}

int main()
{
    const Table t = table();
    const int grass = t.find("grass"), forest = t.find("forest"), cave = t.find("cave"), desert = t.find("desert");
    const int road = t.find("road"), river = t.find("river"), water = t.find("water"), swamp = t.find("swamp");

    // ---- prompt
    {
        CHECK(normalise("PÂNTANO Água") == "pantano agua");
        Prompt p = parsePrompt(t, "cave with forest");
        CHECK(p.concepts.size() == 2 && p.concepts[0] == cave && p.concepts[1] == forest);
        p = parsePrompt(t, "deserto com cavernas");
        CHECK(p.concepts.size() == 2 && p.concepts[0] == desert && p.concepts[1] == cave);
        p = parsePrompt(t, "Pântano, rio e floresta");
        CHECK(p.concepts.size() == 3 && p.concepts[0] == swamp && p.concepts[1] == river && p.concepts[2] == forest);
        p = parsePrompt(t, "mire + grass & the road");
        CHECK(p.concepts.size() == 3 && p.concepts[2] == road && p.unknown.empty());
        p = parsePrompt(t, "cave with cave and dragons");
        CHECK(p.concepts.size() == 1 && p.unknown.size() == 1 && p.unknown[0] == "dragons");
        p = parsePrompt(t, "nothing here");
        CHECK(p.concepts.empty() && !p.error.empty());
        CHECK(parsePrompt(t, "Água").concepts == std::vector<int>{water});
    }

    // ---- base plus patches, deterministic, a new seed a new map
    {
        Options o;
        o.width = 40;
        o.height = 40;
        o.seed = 47;
        const Prompt p = parsePrompt(t, "cave with forest");
        const Result a = generate(t, p, o), b = generate(t, p, o);
        CHECK(a.ok && b.ok);
        CHECK(sameResult(a, b));
        o.seed = 48;
        const Result c = generate(t, p, o);
        CHECK(c.ok && !sameResult(a, c));
        const int nCave = countConcept(a, cave), nForest = countConcept(a, forest);
        CHECK(nCave > 0 && nForest > 0);
        CHECK(nCave > nForest);                 // the base is the main ground
        CHECK(nForest > a.tiles / 12);          // the patches are not a speck
        CHECK(a.counts.size() == 2 && a.counts[0].first == cave);
        CHECK(a.tiles == nCave + nForest);
        CHECK(a.tiles < 40 * 40 && a.tiles > 40 * 40 * 3 / 4); // the organic edge eats a little of the box
        CHECK(!a.log.empty() && a.log[0].find("cave: ") == 0 && a.log[0].find(" SQMs") != std::string::npos);
        // every ground comes from its kind
        for (const Cell &cell : a.floors[0].cells) {
            if (cell.kind < 0) continue;
            bool known = false;
            for (const Weighted &g : t.concepts[static_cast<size_t>(cell.kind)].grounds)
                if (g.id == cell.ground) known = true;
            CHECK(known);
        }
        // the forest patches are blobs: most forest cells have 3+ forest neighbours of 4
        int inner = 0;
        for (int y = 1; y < 39; ++y)
            for (int x = 1; x < 39; ++x) {
                if (a.floors[0].cells[static_cast<size_t>(y * 40 + x)].kind != forest) continue;
                int n = 0;
                n += a.floors[0].cells[static_cast<size_t>(y * 40 + x - 1)].kind == forest;
                n += a.floors[0].cells[static_cast<size_t>(y * 40 + x + 1)].kind == forest;
                n += a.floors[0].cells[static_cast<size_t>((y - 1) * 40 + x)].kind == forest;
                n += a.floors[0].cells[static_cast<size_t>((y + 1) * 40 + x)].kind == forest;
                if (n >= 3) ++inner;
            }
        CHECK(inner * 10 > nForest * 6);
    }

    // ---- decoration: by kind, one piece a tile, trees never side by side, density scales it
    {
        Options o;
        o.width = 60;
        o.height = 40;
        o.seed = 5;
        const Prompt p = parsePrompt(t, "forest");
        const Result r = generate(t, p, o);
        CHECK(r.ok && r.decorations > 50);
        int trees = 0;
        for (int y = 0; y < 40; ++y)
            for (int x = 0; x < 60; ++x) {
                const Cell &cell = r.floors[0].cells[static_cast<size_t>(y * 60 + x)];
                CHECK(cell.items.size() <= 1);
                if (cell.items.empty()) continue;
                const int id = cell.items[0];
                CHECK(id == 2700 || id == 2703 || id == 6216 || id == 6217);
                if (id != 2700 && id != 2703) continue;
                ++trees;
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx) {
                        if (!dx && !dy) continue;
                        const int ax = x + dx, ay = y + dy;
                        if (ax < 0 || ay < 0 || ax >= 60 || ay >= 40) continue;
                        const Cell &n = r.floors[0].cells[static_cast<size_t>(ay * 60 + ax)];
                        CHECK(n.items.empty() || (n.items[0] != 2700 && n.items[0] != 2703));
                    }
            }
        CHECK(trees > 20);
        o.density = 0.0;
        CHECK(generate(t, p, o).decorations == 0);
        o.density = 2.0;
        CHECK(generate(t, p, o).decorations > r.decorations);
        // stones on the cave ground, nothing of the forest
        const Result c = generate(t, parsePrompt(t, "cave"), o);
        for (const Cell &cell : c.floors[0].cells)
            for (uint16_t id : cell.items) CHECK(id == 3610);
    }

    // ---- road: a connected path across the long side, no decoration on it; a road alone lies on grass
    {
        Options o;
        o.width = 50;
        o.height = 30;
        o.seed = 3;
        o.organicEdge = false;
        const Result r = generate(t, parsePrompt(t, "forest with road"), o);
        CHECK(r.ok);
        for (int x = 0; x < 50; ++x) {
            int n = 0;
            for (int y = 0; y < 30; ++y) {
                const Cell &cell = r.floors[0].cells[static_cast<size_t>(y * 50 + x)];
                if (cell.kind == road) {
                    ++n;
                    CHECK(cell.path && cell.ground == 3152 && cell.items.empty());
                }
            }
            CHECK(n >= 2); // every column is crossed
        }
        // 4-connected from the west side to the east side
        std::vector<uint8_t> seen(50 * 30, 0);
        std::vector<int> stack;
        for (int y = 0; y < 30; ++y)
            if (r.floors[0].cells[static_cast<size_t>(y * 50)].kind == road) { seen[static_cast<size_t>(y * 50)] = 1; stack.push_back(y * 50); }
        bool east = false;
        while (!stack.empty()) {
            const int i = stack.back();
            stack.pop_back();
            const int x = i % 50, y = i / 50;
            if (x == 49) east = true;
            const int nx[4] = {x - 1, x + 1, x, x}, ny[4] = {y, y, y - 1, y + 1};
            for (int k = 0; k < 4; ++k) {
                if (nx[k] < 0 || ny[k] < 0 || nx[k] >= 50 || ny[k] >= 30) continue;
                const int j = ny[k] * 50 + nx[k];
                if (seen[static_cast<size_t>(j)] || r.floors[0].cells[static_cast<size_t>(j)].kind != road) continue;
                seen[static_cast<size_t>(j)] = 1;
                stack.push_back(j);
            }
        }
        CHECK(east);
        const Result alone = generate(t, parsePrompt(t, "estrada"), o);
        CHECK(alone.ok && alone.counts[0].first == grass && countConcept(alone, road) > 0);
    }

    // ---- water: shore pieces only on water next to land, never on dry ground; a river is a water path
    {
        Options o;
        o.width = 40;
        o.height = 40;
        o.seed = 11;
        const Result r = generate(t, parsePrompt(t, "grass with water"), o);
        CHECK(r.ok && r.shores > 0 && countConcept(r, water) > 0);
        std::set<int> shoreIds;
        for (const auto &kv : t.shore) shoreIds.insert(kv.second);
        for (int y = 0; y < 40; ++y)
            for (int x = 0; x < 40; ++x) {
                const Cell &cell = r.floors[0].cells[static_cast<size_t>(y * 40 + x)];
                for (uint16_t id : cell.items) {
                    if (shoreIds.count(id)) CHECK(cell.kind == water);
                    else CHECK(cell.kind != water);
                }
            }
        const Result rv = generate(t, parsePrompt(t, "grass with river"), o);
        CHECK(rv.ok && countConcept(rv, river) > 30 && rv.shores > 0);
        // shore names follow the land sides
        CHECK(shorePieces(true, false, false, false, false, false, false, false) == std::vector<std::string>{"n"});
        CHECK(shorePieces(true, true, true, true, true, true, true, true) == std::vector<std::string>{"in_nsew"});
        CHECK(shorePieces(true, true, true, false, true, false, true, false) == std::vector<std::string>{"in_nse"});
        CHECK(shorePieces(false, true, false, true, false, false, false, false) == std::vector<std::string>{"in_ew"});
        CHECK(shorePieces(false, false, false, false, true, false, false, true)
              == (std::vector<std::string>{"ne", "sw"}));
        CHECK(shorePieces(true, true, false, false, true, false, false, false) == std::vector<std::string>{"in_ne"});
    }

    // ---- mask: only the selected cells change
    {
        Options o;
        o.width = 20;
        o.height = 20;
        o.seed = 9;
        o.mask.assign(400, 0);
        for (int y = 5; y < 15; ++y)
            for (int x = 2; x < 18; ++x) o.mask[static_cast<size_t>(y * 20 + x)] = 1;
        const Result r = generate(t, parsePrompt(t, "desert with cave"), o);
        CHECK(r.ok);
        for (int i = 0; i < 400; ++i)
            if (!o.mask[static_cast<size_t>(i)]) CHECK(r.floors[0].cells[static_cast<size_t>(i)].kind < 0);
        CHECK(r.tiles > 100 && r.tiles <= 160);
        o.mask.resize(10);
        CHECK(!generate(t, parsePrompt(t, "desert"), o).ok);
    }

    // ---- floors below: cave and rock only, the open share falls, refused limits
    {
        Options o;
        o.width = 40;
        o.height = 40;
        o.seed = 21;
        o.floors = 3;
        const Result r = generate(t, parsePrompt(t, "grass"), o);
        CHECK(r.ok && r.floors.size() == 3 && r.floors[1].dz == 1 && r.floors[2].dz == 2);
        const int earth = t.find("earth");
        for (size_t f = 1; f < 3; ++f)
            for (const Cell &cell : r.floors[f].cells) CHECK(cell.kind < 0 || cell.kind == cave || cell.kind == earth);
        CHECK(countConcept(r, cave, 1) > 0 && countConcept(r, earth, 1) > 0);
        // the area below is the area of floor 0
        for (size_t i = 0; i < r.floors[0].cells.size(); ++i)
            CHECK((r.floors[0].cells[i].kind < 0) == (r.floors[1].cells[i].kind < 0));
        o.floors = 9; // clamped to 3
        CHECK(generate(t, parsePrompt(t, "grass"), o).floors.size() == 3);
        o.width = 300;
        o.height = 300;
        o.floors = 2;
        CHECK(!generate(t, parsePrompt(t, "grass"), o).ok);
        o.floors = 1;
        CHECK(generate(t, parsePrompt(t, "grass"), o).ok); // 90000 tiles on one floor is fine
        o.width = 400;
        CHECK(!generate(t, parsePrompt(t, "grass"), o).ok); // 120000 is not
    }

    // ---- organic brush footprint and the animation waves
    {
        CHECK(blobCovers(0, 0, 0, 1) && !blobCovers(1, 0, 0, 1));
        for (uint32_t seed = 1; seed < 40; ++seed) {
            const int size = 5;
            int n = 0;
            for (int dy = -size; dy <= size; ++dy)
                for (int dx = -size; dx <= size; ++dx) n += blobCovers(dx, dy, size, seed);
            CHECK(blobCovers(0, 0, size, seed) && blobCovers(2, 2, size, seed)); // the core is always in
            CHECK(!blobCovers(size, size, size, seed));                          // never the square corner
            CHECK(n > 40 && n < 121);
        }
        int differ = 0;
        for (int dy = -6; dy <= 6; ++dy)
            for (int dx = -6; dx <= 6; ++dx) differ += blobCovers(dx, dy, 6, 1) != blobCovers(dx, dy, 6, 2);
        CHECK(differ > 0); // a new seed, a new shape
        CHECK(waveOf(20, 20, 41, 41, 8, 1) == 0);
        CHECK(waveOf(0, 0, 41, 41, 8, 1) >= 6);
        CHECK(waveOf(3, 3, 10, 10, 1, 1) == 0);
    }

    if (failures) {
        std::fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    std::printf("scenario core: all checks passed\n");
    return 0;
}
