// Test of the full hunt generator core of our map editor (O845, patch 0052, editor/core/cindershunt.h).
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.
#include "cindershunt.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

using namespace cinders_scenario;
namespace ch = cinders_hunt;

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
    t.joiners = {"with", "com", "and", "e", "of", "de", "full"};
    t.stopwords = {"a", "an", "the", "um", "uma", "completa"};
    DecorGroup tufts{"tufts", {{6216, 1}}, 0.10, false};
    t.concepts.push_back(makeConcept("grass", {"grass", "grama"}, "area", {{4526, 1}}, {tufts}));
    t.concepts.push_back(makeConcept("cave", {"cave", "caverna"}, "area", {{351, 1}}));
    t.concepts.push_back(makeConcept("earth", {"rock"}, "area", {{101, 1}}));
    t.concepts.push_back(makeConcept("lava", {"lava"}, "area", {{598, 1}}));
    t.concepts.push_back(makeConcept("snow", {"snow", "neve"}, "area", {{36443, 1}}));
    t.concepts.push_back(makeConcept("mountain", {"mountain", "montanha"}, "area", {{919, 1}}));
    t.concepts.push_back(makeConcept("river", {"river", "rio"}, "river", {{36456, 1}}));
    t.concepts.push_back(makeConcept("water", {"water", "agua", "lake"}, "water", {{36456, 1}}));
    return t;
}

static ch::HuntTable hunts()
{
    ch::HuntTable ht;
    ht.words = {"hunt", "caca", "cacada", "hunting"};
    ht.levelWords = {"level", "nivel", "lvl"};
    for (const char *k : {"ridge", "jagged", "flat", "twin", "crater", "ramps", "stairs", "cave", "dense", "lake", "boss"})
        ht.recipes.push_back({k, {k}});
    ht.recipes[1].words.push_back("pontiaguda");
    ht.recipes[7].words.push_back("gruta");
    ch::Theme dragon;
    dragon.key = "dragon";
    dragon.phrase = "dragon mountain";
    dragon.words = {"dragon", "dragao", "drake"};
    dragon.base = {"earth", "lava"};
    dragon.top = "earth";
    dragon.tunnel = "cave";
    dragon.liquid = "lava";
    dragon.decor = {DecorGroup{"bones", {{3115, 1}}, 0.05, false}};
    dragon.caveDecor = {DecorGroup{"stones", {{3610, 1}}, 0.05, false}};
    dragon.topDecor = {DecorGroup{"spikes", {{3628, 1}}, 0.04, true}};
    dragon.monsters = {{"Dragon", 120}, {"Drake", 300}, {"Wyrm", 250}, {"Dragon Hatchling", 40}, {"Elder Wyrm", 600}};
    ch::Theme ice;
    ice.key = "ice";
    ice.phrase = "ice mountain";
    ice.words = {"ice", "gelo", "frost"};
    ice.base = {"snow", "water"};
    ice.top = "snow";
    ice.tunnel = "cave";
    ice.liquid = "water";
    ice.monsters = {{"Frost Troll", 8}, {"Ice Golem", 90}};
    ht.themes = {dragon, ice};
    return ht;
}

static bool sameHunt(const ch::HuntResult &a, const ch::HuntResult &b)
{
    if (a.scene.floors.size() != b.scene.floors.size() || a.spawns.size() != b.spawns.size()) return false;
    for (size_t f = 0; f < a.scene.floors.size(); ++f)
        for (size_t i = 0; i < a.scene.floors[f].cells.size(); ++i) {
            const Cell &x = a.scene.floors[f].cells[i], &y = b.scene.floors[f].cells[i];
            if (x.kind != y.kind || x.ground != y.ground || x.items != y.items) return false;
        }
    for (size_t s = 0; s < a.spawns.size(); ++s)
        if (a.spawns[s].x != b.spawns[s].x || a.spawns[s].creatures.size() != b.spawns[s].creatures.size()) return false;
    return true;
}

static Options box(int w, int h, uint32_t seed, int floors)
{
    Options o;
    o.width = w;
    o.height = h;
    o.seed = seed;
    o.floors = floors;
    o.organicEdge = false;
    return o;
}

static int idx(const Floor &f, int w, int x, int y) { (void)f; return y * w + x; }

int main()
{
    const Table t = table();
    const ch::HuntTable ht = hunts();

    // ---- parsing: hunt word, theme, recipes, level, concepts, unknown words
    {
        const ch::HuntPrompt p = ch::parseHunt(t, ht, "generate a full hunt of dragon mountain, ridge with cave, level 300");
        CHECK(p.hunt);
        CHECK(p.theme == 0);
        CHECK(p.flags & ch::Ridge);
        CHECK(p.flags & ch::Cave);
        CHECK(p.level == 300);
        CHECK(p.concepts.empty()); // "mountain" is the hunt's own shape
        bool unknownGenerate = false, themeMountain = false;
        for (const ch::WordUse &u : p.words) {
            if (u.word == "generate") unknownGenerate = u.kind == "unknown";
            if (u.word == "mountain") themeMountain = u.kind == "theme";
        }
        CHECK(unknownGenerate);
        CHECK(themeMountain);
    }
    {
        const ch::HuntPrompt p = ch::parseHunt(t, ht, "Caçada completa de montanha de gelo com rio, nível 90, gruta pontiaguda");
        CHECK(p.hunt);
        CHECK(p.theme == 1);
        CHECK(p.level == 90);
        CHECK(p.flags & ch::Cave);
        CHECK(p.flags & ch::Jagged);
        CHECK(p.concepts.size() == 1 && t.concepts[static_cast<size_t>(p.concepts[0])].key == "river");
    }
    {
        // no hunt word: a plain scenario prompt
        CHECK(!ch::isHuntPrompt(t, ht, "cave with grass"));
        CHECK(ch::isHuntPrompt(t, ht, "hunt"));
        // no theme word: the theme whose base starts with a named concept, else the first
        CHECK(ch::parseHunt(t, ht, "snow hunt").theme == 1);
        CHECK(ch::parseHunt(t, ht, "hunt").theme == 0);
    }
    {
        const std::string re = ch::reformulate(t, ht, "caça dragão twin crater rampas nivel 250");
        CHECK(re.rfind("full hunt: dragon mountain", 0) == 0);
        CHECK(re.find("twin") != std::string::npos && re.find("crater") != std::string::npos);
        CHECK(re.find("level 250") != std::string::npos);
    }

    // ---- generation: floors, rock, tunnels 3 wide, stairs by our rule, spawns on walkable cells
    for (const char *text : {"dragon hunt with cave and ramps", "dragon hunt twin ridge stairs dense", "dragon hunt crater jagged",
                             "ice hunt flat lake boss cave", "dragon hunt level 280 jagged cave boss"}) {
        for (uint32_t seed : {1u, 7u, 4242u}) {
            const ch::HuntPrompt p = ch::parseHunt(t, ht, text);
            const Options o = box(60, 50, seed, 3);
            const ch::HuntResult a = ch::generateHunt(t, ht, p, o);
            CHECK(a.scene.ok);
            if (!a.scene.ok) {
                std::fprintf(stderr, "  %s seed %u: %s\n", text, seed, a.scene.error.c_str());
                continue;
            }
            const ch::HuntResult b = ch::generateHunt(t, ht, p, o);
            CHECK(sameHunt(a, b)); // deterministic
            const int w = a.scene.width;
            CHECK(w == 60 && a.scene.height == 50);
            CHECK(a.scene.floors.front().dz == 0);
            CHECK(a.scene.floors.size() >= 2 && a.scene.floors[1].dz == -1);
            CHECK(a.stage.size() == a.scene.floors.size());
            if (p.flags & ch::Flat) CHECK(a.tiers == 1 && a.scene.floors.size() == 2);
            const int rock = t.find("mountain"), cave = t.find("cave");
            const Floor &f0 = a.scene.floors[0];
            int rocks = 0, caves = 0;
            for (const Cell &c : f0.cells) {
                rocks += c.kind == rock;
                caves += c.kind == cave;
            }
            CHECK(rocks > 60);
            CHECK(caves > 0); // tunnels
            // a tunnel cell has a 3-wide run of tunnel through it, across or along (no 1-wide crack)
            int narrow = 0;
            for (int y = 1; y < a.scene.height - 1; ++y)
                for (int x = 1; x < w - 1; ++x) {
                    if (f0.cells[static_cast<size_t>(idx(f0, w, x, y))].kind != cave) continue;
                    bool wide = false;
                    for (int oy = -1; oy <= 1 && !wide; ++oy)
                        for (int ox = -1; ox <= 1 && !wide; ++ox) {
                            bool all = true;
                            for (int dy = -1; dy <= 1 && all; ++dy)
                                for (int dx = -1; dx <= 1 && all; ++dx) {
                                    const int ax = x + ox + dx, ay = y + oy + dy;
                                    if (ax < 0 || ay < 0 || ax >= w || ay >= a.scene.height) { all = false; break; }
                                    const int k = f0.cells[static_cast<size_t>(idx(f0, w, ax, ay))].kind;
                                    if (k == rock) all = false;
                                }
                            wide = all;
                        }
                    if (!wide) ++narrow;
                }
            CHECK(narrow == 0);
            // stairs: 3687 up north (the stairs ground 411 above it, walkable top one north), 3688 up west
            int stairs = 0;
            for (size_t f = 0; f + 1 < a.scene.floors.size(); ++f) {
                const Floor &lo = a.scene.floors[f], &up = a.scene.floors[f + 1];
                for (int y = 1; y < a.scene.height - 1; ++y)
                    for (int x = 1; x < w - 1; ++x) {
                        const Cell &c = lo.cells[static_cast<size_t>(idx(lo, w, x, y))];
                        for (uint16_t id : c.items) {
                            if (id != 3687 && id != 3688) continue;
                            ++stairs;
                            const bool west = id == 3688;
                            CHECK(up.cells[static_cast<size_t>(idx(up, w, x, y))].ground == 411);
                            const Cell &arrive = up.cells[static_cast<size_t>(idx(up, w, west ? x - 1 : x, west ? y : y - 1))];
                            CHECK(arrive.kind >= 0 && arrive.kind != rock && arrive.items.empty());
                            const Cell &land = lo.cells[static_cast<size_t>(idx(lo, w, west ? x + 1 : x, west ? y : y + 1))];
                            CHECK(land.kind >= 0 && land.kind != rock && land.items.empty());
                            CHECK(land.kind != t.find("lava") && land.kind != t.find("water"));
                        }
                    }
            }
            CHECK(stairs == a.stairs);
            CHECK(stairs >= 1);
            if (p.flags & ch::Ramps) CHECK(stairs >= 2);
            // spawns: creatures on walkable, empty cells of their floor, inside the spawn radius, monsters of the theme
            CHECK(!a.spawns.empty());
            const ch::Theme &th = ht.themes[static_cast<size_t>(p.theme)];
            std::set<std::string> names;
            for (const ch::Monster &m : th.monsters) names.insert(m.name);
            std::set<std::pair<int, std::pair<int, int>>> seen;
            int creatures = 0;
            for (const ch::Spawn &s : a.spawns) {
                CHECK(s.dz <= 0 && -s.dz < static_cast<int>(a.scene.floors.size()));
                const Floor &f = a.scene.floors[static_cast<size_t>(-s.dz)];
                for (const ch::Creature &c : s.creatures) {
                    ++creatures;
                    CHECK(names.count(c.name) == 1);
                    CHECK(std::abs(c.x - s.x) <= s.radius && std::abs(c.y - s.y) <= s.radius);
                    const Cell &cell = f.cells[static_cast<size_t>(idx(f, w, c.x, c.y))];
                    CHECK(cell.kind >= 0 && cell.kind != rock && cell.items.empty());
                    CHECK(cell.kind != t.find("lava") && cell.kind != t.find("water") && cell.kind != t.find("river"));
                    CHECK(seen.insert({s.dz, {c.x, c.y}}).second); // one creature a tile
                }
            }
            CHECK(creatures == a.creatures);
            int counted = 0;
            for (const auto &kv : a.monsterCount) counted += kv.second;
            CHECK(counted == a.creatures);
            if ((p.flags & ch::Boss) && !(p.flags & ch::Crater)) {
                bool boss = false;
                for (const ch::Spawn &s : a.spawns)
                    if (s.zone == "boss") boss = s.creatures.size() == 1;
                CHECK(boss);
            }
            if (p.level > 0)
                for (const ch::Spawn &s : a.spawns)
                    for (const ch::Creature &c : s.creatures)
                        CHECK(c.name != "Dragon Hatchling");
        }
    }

    // ---- the monster menu: chosen monsters replace the theme's own
    {
        ch::HuntTable menu = ht;
        menu.menu = {{"Rat", 4}, {"Cave Rat", 5}, {"Ice Golem", 90}, {"Dragon", 120}};
        CHECK(ch::useMonsters(menu, 0, {"Unknown Thing"}) == 0);
        CHECK(menu.themes[0].monsters.size() == ht.themes[0].monsters.size());
        CHECK(ch::useMonsters(menu, 0, {"Dragon", "Rat", "Rat", "Nope"}) == 2);
        CHECK(menu.themes[0].monsters.size() == 2 && menu.themes[0].monsters[0].name == "Rat");
        CHECK(ch::useMonsters(menu, 7, {"Rat"}) == 0);
        const ch::HuntPrompt p = ch::parseHunt(t, menu, "dragon hunt cave");
        const ch::HuntResult a = ch::generateHunt(t, menu, p, box(60, 50, 3, 2));
        CHECK(a.scene.ok && a.creatures > 0);
        for (const auto &kv : a.monsterCount) CHECK(kv.first == "Rat" || kv.first == "Dragon");
    }

    // ---- a different seed gives a different hunt; refusals
    {
        const ch::HuntPrompt p = ch::parseHunt(t, ht, "dragon hunt cave");
        CHECK(!sameHunt(ch::generateHunt(t, ht, p, box(60, 50, 1, 2)), ch::generateHunt(t, ht, p, box(60, 50, 2, 2))));
        CHECK(!ch::generateHunt(t, ht, p, box(20, 20, 1, 2)).scene.ok);
        ch::HuntPrompt none = p;
        none.theme = 9;
        CHECK(!ch::generateHunt(t, ht, none, box(60, 50, 1, 2)).scene.ok);
        CHECK(std::string(ch::stageText(ch::StageTunnels)) == "Carving tunnels...");
    }

    if (failures) {
        std::fprintf(stderr, "%d failure(s)\n", failures);
        return 1;
    }
    std::printf("hunt core: all checks passed\n");
    return 0;
}
