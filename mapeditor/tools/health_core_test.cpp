// Test of the map health score core (O959 #68, patch 0330): editor/core/cindershealth.h.
// Build: the CI line in .github/workflows/ci.yml cuts the header out of 0330 and runs this.
#include "cindershealth.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

namespace h = cinders_health;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

int main()
{
    // a clean map is 100 in every category
    {
        const h::Report r = h::score(5000, {});
        CHECK(r.score == 100);
        for (const auto &c : r.categories) CHECK(c.score == 100 && c.findings == 0);
        CHECK(r.worst.empty());
        CHECK(h::headline(r, false) == "Map health 100 / 100 \xC2\xB7 Healthy");
        CHECK(h::headline(r, true) == "Saúde do mapa 100 / 100 \xC2\xB7 Saudável");
    }
    // every code of the table is unique and has a known category
    {
        std::set<std::string> seen;
        for (const auto &r : h::rules()) {
            CHECK(seen.insert(r.code).second);
            CHECK(r.weight >= 0 && r.weight <= 5);
        }
    }
    // the scale: four weight-5 findings in 1000 tiles put a category at 50
    {
        const h::Report r = h::score(1000, {{h::Source::Lint, "NO_GROUND", 4}});
        CHECK(r.categories[0].score == 50);
        CHECK(r.categories[0].findings == 4);
        CHECK(r.worstCategory == 0);
        // the map is at most the worst category + 10
        CHECK(r.score <= 60);
        CHECK(r.worst.size() == 1 && r.worst[0].code == "NO_GROUND");
    }
    // a small map counts as 1000 tiles; a larger map spreads the same findings thinner
    {
        const h::Report small = h::score(50, {{h::Source::Lint, "NO_GROUND", 4}});
        const h::Report big = h::score(10000, {{h::Source::Lint, "NO_GROUND", 4}});
        CHECK(small.categories[0].score == 50);
        CHECK(big.categories[0].score > small.categories[0].score);
        CHECK(big.score > small.score);
    }
    // weights: a duplicate item hurts less than a missing ground
    {
        const h::Report a = h::score(1000, {{h::Source::Lint, "DUP_ITEM", 10}});
        const h::Report b = h::score(1000, {{h::Source::Lint, "NO_GROUND", 10}});
        CHECK(a.score > b.score);
    }
    // a zero-weight code is counted as a finding but costs nothing
    {
        const h::Report r = h::score(1000, {{h::Source::Presave, "HOUSES", 7}});
        CHECK(r.score == 100);
        CHECK(r.categories[static_cast<int>(h::Category::Houses)].findings == 7);
        CHECK(r.worst.empty());
    }
    // an unknown code falls in the source's category at weight 1
    {
        bool known = true;
        const h::CodeRule c = h::ruleOf("SOMETHING_NEW", h::Source::SafeSpots, &known);
        CHECK(!known);
        CHECK(c.category == h::Category::Spawns && c.weight == 1.0);
        const h::Report r = h::score(1000, {{h::Source::SafeSpots, "SOMETHING_NEW", 3}});
        CHECK(r.categories[static_cast<int>(h::Category::Spawns)].findings == 3);
        CHECK(!r.worst.empty() && !r.worst[0].known);
    }
    // the same code twice adds up; zero and negative counts are ignored
    {
        const h::Report r = h::score(1000, {{h::Source::Lint, "WALL_MISMATCH", 2},
                                            {h::Source::Lint, "WALL_MISMATCH", 3},
                                            {h::Source::Lint, "NO_GROUND", 0},
                                            {h::Source::Lint, "NO_GROUND", -4}});
        CHECK(r.worst.size() == 1 && r.worst[0].count == 5);
    }
    // worst list: heaviest first, ties by code
    {
        const h::Report r = h::score(1000, {{h::Source::Audit, "AUDIT_BAD_TELEPORT", 1},
                                            {h::Source::Audit, "AUDIT_NO_LOOK", 1},
                                            {h::Source::Presave, "POCKET_LARGE", 2}});
        CHECK(r.worst.size() == 3);
        CHECK(r.worst[0].code == "POCKET_LARGE");
        CHECK(r.worst[1].code == "AUDIT_BAD_TELEPORT" && r.worst[2].code == "AUDIT_NO_LOOK");
    }
    // grades and colours by band
    {
        CHECK(std::string(h::gradeLabel(95).en) == "Healthy");
        CHECK(std::string(h::gradeLabel(80).pt) == "Bom");
        CHECK(std::string(h::gradeLabel(60).en) == "Needs work");
        CHECK(std::string(h::gradeLabel(10).pt) == "Ruim");
        CHECK(std::string(h::gradeColour(90)) == "#2ea043");
        CHECK(std::string(h::gradeColour(49)) == "#f85149");
    }
    // the category line
    {
        h::CategoryScore c;
        c.category = h::Category::Reach;
        c.score = 62;
        c.findings = 1;
        CHECK(h::categoryLine(c, false) == "Reach  62  (1 finding)");
        c.findings = 3;
        CHECK(h::categoryLine(c, true) == "Alcance  62  (3 achados)");
    }
    // gain if fixed: fixing the only bad category gives back the points
    {
        const std::vector<h::Count> counts = {{h::Source::Presave, "POCKET_LARGE", 5}, {h::Source::Lint, "DUP_ITEM", 1}};
        const int before = h::score(1000, counts).score;
        const int gain = h::gainIfFixed(1000, counts, h::Category::Reach);
        CHECK(gain > 0);
        CHECK(before + gain <= 100);
        CHECK(h::gainIfFixed(1000, counts, h::Category::Houses) == 0);
    }
    // the score never leaves 0..100, even with a flood of findings
    {
        const h::Report r = h::score(1000, {{h::Source::Lint, "NO_GROUND", 1000000}});
        CHECK(r.score >= 0 && r.score <= 100);
        CHECK(r.categories[0].score >= 0);
    }
    // texts: every key in both languages, no empty word
    {
        std::set<std::string> keys;
        for (const auto &kv : h::texts()) {
            CHECK(keys.insert(kv.first).second);
            CHECK(std::string(kv.second.en).size() > 0 && std::string(kv.second.pt).size() > 0);
            CHECK(h::text(kv.first, false) == kv.second.en);
        }
        CHECK(h::text("no_such_key", true) == "no_such_key");
        for (const h::Category c : h::categories()) {
            CHECK(std::string(h::categoryLabel(c).en).size() > 0);
            CHECK(std::string(h::categoryKey(c)).size() > 0);
        }
    }
    std::printf("health core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
