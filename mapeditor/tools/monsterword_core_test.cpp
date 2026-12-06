// Test of monster names in a scenario prompt (O883, patch 0142, editor/core/cindersmonsterword.h) on
// cindersspawnfill.h (0062) and cindersscenario.h (0017): whole names, words of names, pt-BR aliases and plurals,
// spawn words, counts, the level band of the spawn fill, table words left to the scene, placement on the walkable
// cells only (off the edge ring and floor changes, words kept apart), an asked count, determinism and the texts.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersmonsterword.h"

#include <cstdio>
#include <set>
#include <string>

namespace mw = cinders_monsterword;

static int fails = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                \
        }                                                                                                              \
    } while (0)

static mw::Index index()
{
    mw::Index ix;
    ix.menu = {{"Wolf", 7},        {"War Wolf", 60},     {"Elf", 10},           {"Elf Scout", 25},  {"Elf Arcanist", 40},
               {"Vampire Pig", 21}, {"Dragon", 120},      {"Dragon Lord", 300},  {"Giant Spider", 85}, {"Spider", 3},
               {"Frost Troll", 8},  {"Swamp Troll", 12},  {"Troll", 15}};
    ix.aliases = {{"lobo", "wolf"}, {"elfo", "elf"}, {"porco", "pig"}, {"dragao", "dragon"}, {"aranha", "spider"}, {"troll", "troll"}};
    return ix;
}

static const std::vector<std::string> kLevel = {"level", "nivel", "lvl", "lv", "nv"};

static bool known(const std::string &w)
{
    static const std::set<std::string> table = {"grass", "grama", "forest", "floresta", "with", "com", "and", "e", "de", "of", "swamp"};
    return table.count(w) > 0;
}

static std::vector<mw::Monster> namesOf(const mw::Parsed &p, size_t k) { return k < p.matches.size() ? p.matches[k].monsters : std::vector<mw::Monster>{}; }

int main()
{
    const mw::Index ix = index();

    // ---- lookup
    {
        bool exact = false;
        CHECK(mw::lookup(ix, {"wolf"}, &exact).size() == 1 && exact);
        CHECK(mw::lookup(ix, {"wolves"}, &exact).size() == 1 && exact);
        CHECK(mw::lookup(ix, {"war", "wolf"}, &exact).size() == 1 && exact);
        CHECK(mw::lookup(ix, {"elfos"}, &exact).size() == 1 && exact); // elfo -> elf, the whole name first
        const auto pigs = mw::lookup(ix, {"porcos"}, &exact);
        CHECK(pigs.size() == 1 && pigs[0].name == "Vampire Pig" && !exact); // a word of a name
        CHECK(mw::lookup(ix, {"scout"}, &exact).size() == 1 && !exact);
        CHECK(mw::lookup(ix, {"aranhas"}, &exact).size() == 1 && exact); // aranha -> spider: the whole name Spider
        CHECK(mw::lookup(ix, {"ox"}, &exact).empty());                    // short words never match a part
        CHECK(mw::lookup(ix, {"lord"}, &exact).size() == 1);
    }

    // ---- parsing
    {
        const mw::Parsed p = mw::parse(ix, "grass with pig spawn", kLevel, known);
        CHECK(p.matches.size() == 1 && p.matches[0].word == "pig" && namesOf(p, 0)[0].name == "Vampire Pig");
        CHECK(p.spawnWords.size() == 1 && p.rest.size() == 2 && p.rest[0] == "grass");
        const mw::Parsed q = mw::parse(ix, "floresta com elfos e 3 lobos", kLevel, known);
        CHECK(q.matches.size() == 2 && q.matches[0].word == "elfos" && q.matches[1].spawns == 3 && namesOf(q, 1)[0].name == "Wolf");
        CHECK(q.rest.size() == 3); // floresta com e
        const mw::Parsed r = mw::parse(ix, "forest with elf scout and dragon lord", kLevel, known);
        CHECK(r.matches.size() == 2 && r.matches[0].word == "elf scout" && r.matches[0].exact && r.matches[1].word == "dragon lord");
        // swamp is a table word: never a monster, troll is
        const mw::Parsed s = mw::parse(ix, "swamp troll", kLevel, known);
        CHECK(s.matches.size() == 1 && s.matches[0].word == "troll" && s.rest.size() == 1 && s.rest[0] == "swamp");
    }

    // ---- the level band
    {
        const mw::Parsed a = mw::parse(ix, "dragon spawn level 280", kLevel, known);
        CHECK(a.level == 280 && a.matches.size() == 1);
        // "dragon" is a whole name (Dragon): the band around 280 keeps the 3 nearest when none lie in it
        CHECK(!namesOf(a, 0).empty() && namesOf(a, 0)[0].name == "Dragon");
        const mw::Parsed b = mw::parse(ix, "scout spawns nível 30", kLevel, known);
        CHECK(b.level == 30 && namesOf(b, 0).size() == 1 && namesOf(b, 0)[0].name == "Elf Scout");
        const mw::Parsed c = mw::parse(ix, "lord nv 2000", kLevel, known);
        CHECK(c.level == 2000 && namesOf(c, 0).size() == 1); // the nearest kept, the spawn fill's rule
    }

    // ---- placement
    {
        const int W = 40, H = 30;
        std::vector<uint8_t> walk(static_cast<size_t>(W) * H, 1), change(static_cast<size_t>(W) * H, 0), area(static_cast<size_t>(W) * H, 1);
        for (int y = 0; y < H; ++y)
            for (int x = 18; x < 22; ++x) walk[static_cast<size_t>(y) * W + x] = 0; // water
        change[static_cast<size_t>(10) * W + 10] = 1;                              // a ladder
        const mw::Parsed p = mw::parse(ix, "grass with wolves and elves", kLevel, known);
        mw::PlaceOptions o;
        o.seed = 7;
        const mw::Placement r = mw::place(p, W, H, walk, change, area, o);
        CHECK(r.total > 0 && r.perWord.size() == 2 && r.perWord[0].second > 0 && r.perWord[1].second > 0);
        CHECK(r.creatures.count("Wolf") && r.creatures.count("Elf"));
        std::set<std::pair<int, int>> taken;
        for (const auto &s : r.spawns)
            for (const auto &c : s.creatures) {
                const int x = s.x + c.dx, y = s.y + c.dy;
                CHECK(x >= 2 && y >= 2 && x < W - 2 && y < H - 2);              // off the edge ring
                CHECK(walk[static_cast<size_t>(y) * W + x]);                     // walkable only
                CHECK(!(std::abs(x - 10) <= 1 && std::abs(y - 10) <= 1));       // off the ladder
                CHECK(taken.insert({x, y}).second);                              // one creature a tile
            }
        const mw::Placement again = mw::place(p, W, H, walk, change, area, o);
        CHECK(again.total == r.total && again.spawns.size() == r.spawns.size());
        for (size_t i = 0; i < r.spawns.size() && i < again.spawns.size(); ++i) CHECK(r.spawns[i].x == again.spawns[i].x && r.spawns[i].y == again.spawns[i].y);
        o.seed = 8;
        const mw::Placement other = mw::place(p, W, H, walk, change, area, o);
        bool differs = other.spawns.size() != r.spawns.size();
        for (size_t i = 0; i < r.spawns.size() && i < other.spawns.size(); ++i) differs = differs || r.spawns[i].x != other.spawns[i].x;
        CHECK(differs);
        // an asked count
        const mw::Parsed two = mw::parse(ix, "2 wolf spawns", kLevel, known);
        const mw::Placement r2 = mw::place(two, W, H, walk, change, area, o);
        CHECK(r2.spawns.size() == 2);
        // an area mask: nothing outside it
        std::vector<uint8_t> half(static_cast<size_t>(W) * H, 0);
        for (int y = 0; y < H; ++y)
            for (int x = 0; x < 18; ++x) half[static_cast<size_t>(y) * W + x] = 1;
        const mw::Placement r3 = mw::place(p, W, H, walk, change, half, o);
        for (const auto &s : r3.spawns)
            for (const auto &c : s.creatures) CHECK(s.x + c.dx < 16);
        // bad masks and an empty band
        CHECK(!mw::place(p, W, H, {}, change, area, o).notes.empty());
        std::string pt = mw::summary(r, true), en = mw::summary(r, false);
        CHECK(pt.find("Wolf") != std::string::npos && en.find("spawns: ") == 0);
        CHECK(mw::summary(mw::Placement(), true) == "nenhuma criatura" && mw::summary(mw::Placement(), false) == "no creature");
    }

    if (fails) {
        std::printf("monsterword core: %d failures\n", fails);
        return 1;
    }
    std::printf("monsterword core: all checks passed\n");
    return 0;
}
