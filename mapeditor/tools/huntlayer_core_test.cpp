// Test of "Regenerate checked (Refazer marcados)" of the full hunt (O883, patches 0143 and 0144): the per layer seeds
// patch 0143 adds to editor/core/cindershunt.h (O845, patch 0052) and editor/core/cindershuntlayer.h. A hunt with
// its first seeds is the hunt of the plain call; a new spawn seed moves only the spawns; a new stairs seed only the
// stairs (and what stands by them); a new tunnel seed keeps the mountain's footprint; a new mountain seed moves it; a
// new ground seed keeps the mountain and the tunnels and changes the ground; the hunt rules (3-wide tunnels, our stair
// rule, spawns on walkable cells) hold after each; the reroll is deterministic; diff() and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindershuntlayer.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

using namespace cinders_scenario;
namespace ch = cinders_hunt;
namespace hl = cinders_huntlayer;

static int fails = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                \
        }                                                                                                              \
    } while (0)

static Concept makeConcept(const std::string &key, std::vector<std::string> words, std::vector<Weighted> grounds)
{
    Concept c;
    c.key = key;
    c.words = std::move(words);
    c.grounds = std::move(grounds);
    return c;
}

static Table table()
{
    Table t;
    t.joiners = {"with", "com", "and", "e", "of", "de", "full"};
    t.stopwords = {"a", "an", "the"};
    t.concepts.push_back(makeConcept("grass", {"grass"}, {{4526, 1}}));
    t.concepts.push_back(makeConcept("cave", {"cave", "caverna"}, {{351, 1}, {352, 1}, {353, 1}}));
    t.concepts.push_back(makeConcept("earth", {"rock"}, {{101, 2}, {102, 1}, {103, 1}}));
    t.concepts.push_back(makeConcept("lava", {"lava"}, {{598, 1}}));
    t.concepts.push_back(makeConcept("mountain", {"mountain", "montanha"}, {{919, 1}}));
    t.concepts.push_back(makeConcept("water", {"water"}, {{36456, 1}}));
    t.concepts.back().role = "water";
    return t;
}

static ch::HuntTable hunts()
{
    ch::HuntTable ht;
    ht.words = {"hunt", "caca", "cacada"};
    ht.levelWords = {"level", "nivel"};
    for (const char *k : {"ridge", "jagged", "flat", "twin", "crater", "ramps", "stairs", "cave", "dense", "lake", "boss"})
        ht.recipes.push_back({k, {k}});
    ch::Theme dragon;
    dragon.key = "dragon";
    dragon.phrase = "dragon mountain";
    dragon.words = {"dragon", "dragao"};
    dragon.base = {"earth", "lava"};
    dragon.top = "earth";
    dragon.tunnel = "cave";
    dragon.liquid = "lava";
    dragon.decor = {DecorGroup{"bones", {{3115, 1}}, 0.05, false}};
    dragon.caveDecor = {DecorGroup{"stones", {{3610, 1}}, 0.05, false}};
    dragon.topDecor = {DecorGroup{"spikes", {{3628, 1}}, 0.04, true}};
    dragon.monsters = {{"Dragon", 120}, {"Drake", 300}, {"Wyrm", 250}, {"Dragon Hatchling", 40}};
    ht.themes = {dragon};
    return ht;
}

static Options box(uint32_t seed)
{
    Options o;
    o.width = 60;
    o.height = 50;
    o.seed = seed;
    o.floors = 3;
    o.organicEdge = false;
    return o;
}

// cells of a kind on a floor
static std::vector<uint8_t> kindMask(const ch::HuntResult &r, size_t f, int kind)
{
    std::vector<uint8_t> m;
    for (const Cell &c : r.scene.floors[f].cells) m.push_back(c.kind == kind ? 1 : 0);
    return m;
}

// two masks of floor 0 equal but next to the stairs of either hunt (a stair cuts a notch of three into the rock)
static bool sameOffStairs(const std::vector<uint8_t> &a, const std::vector<uint8_t> &b, const ch::HuntResult &x, const ch::HuntResult &y)
{
    const int w = x.scene.width;
    std::vector<uint8_t> near(a.size(), 0);
    for (const ch::HuntResult *r : {&x, &y})
        for (size_t i = 0; i < r->scene.floors[0].cells.size(); ++i)
            for (uint16_t id : r->scene.floors[0].cells[i].items)
                if (id == 3687 || id == 3688)
                    for (int dy = -1; dy <= 1; ++dy)
                        for (int dx = -1; dx <= 1; ++dx) {
                            const long j = static_cast<long>(i) + dy * w + dx;
                            if (j >= 0 && j < static_cast<long>(near.size())) near[static_cast<size_t>(j)] = 1;
                        }
    for (size_t i = 0; i < a.size(); ++i)
        if (!near[i] && a[i] != b[i]) return false;
    return true;
}

static std::set<std::pair<int, int>> stairsOf(const ch::HuntResult &r)
{
    std::set<std::pair<int, int>> s;
    const int w = r.scene.width;
    for (size_t f = 0; f < r.scene.floors.size(); ++f)
        for (size_t i = 0; i < r.scene.floors[f].cells.size(); ++i)
            for (uint16_t id : r.scene.floors[f].cells[i].items)
                if (id == 3687 || id == 3688) s.insert({static_cast<int>(f) * 100000 + static_cast<int>(i % w), static_cast<int>(i / w)});
    return s;
}

// the hunt rules that must hold after any reroll: spawns on walkable empty cells, the stair rule
static void rules(const Table &t, const ch::HuntResult &a)
{
    CHECK(a.scene.ok);
    if (!a.scene.ok) return;
    const int w = a.scene.width, rock = t.find("mountain");
    std::set<std::pair<int, std::pair<int, int>>> seen;
    for (const ch::Spawn &s : a.spawns) {
        const Floor &f = a.scene.floors[static_cast<size_t>(-s.dz)];
        for (const ch::Creature &c : s.creatures) {
            const Cell &cell = f.cells[static_cast<size_t>(c.y) * w + c.x];
            CHECK(cell.kind >= 0 && cell.kind != rock && cell.items.empty() && cell.kind != t.find("lava"));
            CHECK(seen.insert({s.dz, {c.x, c.y}}).second);
        }
    }
    for (size_t f = 0; f + 1 < a.scene.floors.size(); ++f)
        for (size_t i = 0; i < a.scene.floors[f].cells.size(); ++i)
            for (uint16_t id : a.scene.floors[f].cells[i].items)
                if (id == 3687 || id == 3688) CHECK(a.scene.floors[f + 1].cells[i].ground == 411);
    CHECK(a.stairs >= 1 && !a.spawns.empty());
}

int main()
{
    const Table t = table();
    const ch::HuntTable ht = hunts();
    const int rock = t.find("mountain"), cave = t.find("cave");

    // ---- texts and the seeds
    CHECK(std::string(hl::layerLabel(0).pt) == "Terreno base e bioma" && std::string(hl::layerLabel(0).en) == "Base terrain & biome");
    CHECK(std::string(hl::layerLabel(2).pt) == "Túneis e caverna" && std::string(hl::buttonLabel().pt) == "Refazer marcados");
    CHECK(hl::follows(hl::Mountain) == (hl::Tunnels | hl::Stairs | hl::Spawns) && hl::follows(hl::Spawns) == 0);
    CHECK(hl::follows(hl::All) == 0 && hl::followsText(hl::Spawns, true).empty());
    CHECK(hl::followsText(hl::Tunnels, true) == "Também se movem, com a semente mantida: Escadas, Spawns");
    CHECK(hl::followsText(hl::Tunnels, false) == "Also moves, seed kept: Stairs, Spawns");
    {
        const ch::StageSeeds s0 = hl::firstSeeds(42);
        const ch::StageSeeds s1 = hl::reroll(s0, hl::Spawns, 1), s1b = hl::reroll(s0, hl::Spawns, 1), s2 = hl::reroll(s0, hl::Spawns, 2);
        CHECK(s1.spawns == s1b.spawns && s1.spawns != s0.spawns && s1.spawns != 0 && s2.spawns != s1.spawns);
        CHECK(s1.ground == 42 && s1.mountain == 42 && s1.tunnels == 42 && s1.stairs == 42);
        const ch::StageSeeds all = hl::reroll(s0, hl::All, 3);
        for (int i = 0; i < hl::kLayers; ++i) CHECK(hl::seedOf(all, i) != 42 && hl::seedOf(all, i) != 0);
    }

    for (const char *text : {"dragon hunt with cave and ramps", "dragon hunt twin ridge stairs", "dragon hunt crater jagged boss"})
        for (uint32_t seed : {1u, 7u}) {
            const ch::HuntPrompt p = ch::parseHunt(t, ht, text);
            const Options o = box(seed);
            const ch::HuntResult plain = ch::generateHunt(t, ht, p, o);
            const ch::StageSeeds s0 = hl::firstSeeds(seed);
            const ch::HuntResult first = ch::generateHunt(t, ht, p, o, s0);
            rules(t, plain);
            // the first seeds are the plain hunt
            CHECK(hl::diff(plain, first).cells.empty() && !hl::diff(plain, first).spawnsChanged);

            // spawns only
            const ch::HuntResult sp = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Spawns, 1));
            rules(t, sp);
            const hl::Diff dsp = hl::diff(plain, sp);
            CHECK(dsp.cells.empty() && dsp.spawnsChanged);

            // stairs only: the mountain, the tunnels and the ground ids off the stairs stay
            const ch::HuntResult st = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Stairs, 1));
            rules(t, st);
            CHECK(sameOffStairs(kindMask(st, 0, rock), kindMask(plain, 0, rock), st, plain));
            CHECK(sameOffStairs(kindMask(st, 0, cave), kindMask(plain, 0, cave), st, plain));
            const hl::Diff dst = hl::diff(plain, st);
            CHECK(dst.cells.size() < plain.scene.floors[0].cells.size() / 10);

            // tunnels: the mountain stays where it was (its footprint on floor 0 is rock or tunnel)
            const ch::HuntResult tu = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Tunnels, 1));
            rules(t, tu);
            {
                const auto r0 = kindMask(plain, 0, rock), c0 = kindMask(plain, 0, cave), r1 = kindMask(tu, 0, rock), c1 = kindMask(tu, 0, cave);
                std::vector<uint8_t> f0(r0.size()), f1(r0.size());
                for (size_t i = 0; i < r0.size(); ++i) {
                    f0[i] = r0[i] || c0[i];
                    f1[i] = r1[i] || c1[i];
                }
                // a crater's bowl is cut with the tunnel seed: it moves with them
                if (!(p.flags & ch::Crater)) CHECK(sameOffStairs(f0, f1, plain, tu));
                CHECK(c0 != c1); // the tunnels moved
            }

            // mountain: the footprint moves
            const ch::HuntResult mo = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Mountain, 1));
            rules(t, mo);
            CHECK(kindMask(mo, 1, rock) != kindMask(plain, 1, rock) || kindMask(mo, 0, rock) != kindMask(plain, 0, rock));

            // ground: the mountain and the tunnels stay, the ground under them changes
            const ch::HuntResult gr = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Ground, 1));
            rules(t, gr);
            CHECK(sameOffStairs(kindMask(gr, 0, rock), kindMask(plain, 0, rock), gr, plain));
            CHECK(sameOffStairs(kindMask(gr, 0, cave), kindMask(plain, 0, cave), gr, plain));
            CHECK(!hl::diff(plain, gr).cells.empty());

            // deterministic
            const ch::HuntResult gr2 = ch::generateHunt(t, ht, p, o, hl::reroll(s0, hl::Ground, 1));
            CHECK(hl::diff(gr, gr2).cells.empty() && !hl::diff(gr, gr2).spawnsChanged);
            CHECK(stairsOf(gr) == stairsOf(gr2));
            const std::string pt = hl::summary(dsp, hl::Spawns, true), en = hl::summary(dsp, hl::Spawns, false);
            CHECK(pt == "Refeito: Spawns; 0 pisos mudaram, spawns novos." && en == "Regenerated: Spawns; 0 tiles changed, new spawns.");
        }

    if (fails) {
        std::printf("huntlayer core: %d failures\n", fails);
        return 1;
    }
    std::printf("huntlayer core: all checks passed\n");
    return 0;
}
