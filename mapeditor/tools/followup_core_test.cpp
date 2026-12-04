// Test of the map editor follow-ups (O852): cindersfollowup.h (patch 0089) on top of cinderspresave.h (patch 0074),
// cinderssafespot.h (patch 0075) and cinderstilecore.h / cindersjson.h (patch 0040). The pick of teleport B with Esc,
// the hole and ladder ids against the item types, the safe spot rows of the check before saving, the bridge items
// picked by name.

#include "cindersfollowup.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace F = cinders_followup;
namespace P = cinders_presave;
namespace S = cinders_safespot;

static bool has(const std::string &s, const char *w) { return s.find(w) != std::string::npos; }

static void testPick()
{
    F::PickStep s = F::pickStep(true, F::PickInput::Escape);
    CHECK(s.consumed && s.cancel && !s.take, "Esc cancels the pick and is used up");
    s = F::pickStep(true, F::PickInput::LeftClick);
    CHECK(s.consumed && s.take && !s.cancel, "a left click takes B");
    s = F::pickStep(true, F::PickInput::RightClick);
    CHECK(!s.consumed && s.cancel && !s.take, "a right-click cancels and the menu still opens");
    s = F::pickStep(true, F::PickInput::OtherButton);
    CHECK(s.consumed && s.cancel, "another button cancels");
    s = F::pickStep(true, F::PickInput::OtherKey);
    CHECK(!s.consumed && !s.cancel && !s.take, "another key goes on to the map");
    for (F::PickInput in : {F::PickInput::Escape, F::PickInput::LeftClick, F::PickInput::RightClick, F::PickInput::OtherKey}) {
        s = F::pickStep(false, in);
        CHECK(!s.consumed && !s.cancel && !s.take, "nothing while not picking");
    }
    CHECK(has(F::pickPrompt().en, "Esc") && has(F::pickPrompt().pt, "Esc"), "the prompt names Esc in both languages");
    CHECK(has(F::pickCancelled().pt, "cancelada"), "the cancel line in pt-BR");
}

static void testLadder()
{
    F::ItemFacts hole{true, F::kFloorChangeDown, false, "hole"};
    F::ItemFacts ladder{true, 0, true, "ladder"};
    CHECK(F::checkHoleAndLadder(8972, hole, 1386, ladder).ok, "a down hole and a usable ladder pass");

    F::IdCheck c = F::checkHole(8972, F::ItemFacts{});
    CHECK(!c.ok && has(c.en, "8972") && has(c.en, "not in the loaded item types") && has(c.pt, "não está"), "a missing hole");
    c = F::checkHole(8972, F::ItemFacts{true, 1u << 9, false, "hole"});
    CHECK(!c.ok && has(c.en, "down"), "a hole that leads north is refused");
    c = F::checkHole(0, hole);
    CHECK(!c.ok, "id 0 is refused");

    c = F::checkLadder(1386, F::ItemFacts{true, 0, false, "wooden pole"});
    CHECK(!c.ok && has(c.en, "usable") && has(c.pt, "usável"), "a ladder that is not usable");
    CHECK(F::checkLadder(1386, F::ItemFacts{true, 0, false, "Ladder"}).ok, "a ladder named so passes without the flag");
    c = F::checkLadder(1386, F::ItemFacts{true, F::kFloorChangeDown, true, "ladder"});
    CHECK(!c.ok && has(c.en, "changes the floor"), "a ladder must not change the floor itself");

    c = F::checkHoleAndLadder(8972, F::ItemFacts{}, 1386, F::ItemFacts{});
    CHECK(!c.ok && has(c.en, "hole item 8972") && has(c.en, "ladder item 1386") && has(c.en, "; "), "both reasons");
    c = F::checkHoleAndLadder(8972, hole, 1386, F::ItemFacts{});
    CHECK(!c.ok && has(c.en, "ladder") && !has(c.en, "hole item"), "only the ladder's reason");
}

static void testPresave()
{
    P::Inputs in;
    in.lint["DUP_ITEM"] = 2;
    P::Report rep = P::check(in);
    CHECK(rep.verdict == 1 && rep.warnings == 1, "a warning before the safe rows");

    // a spawn sealed in a 3 x 3 room of a wider floor is stuck; a spawn on a wall is blocked
    S::Input si;
    si.w = 12;
    si.h = 7;
    si.cells.assign(size_t(si.w) * si.h, S::Cell{});
    for (int y = 0; y < si.h; ++y)
        for (int x = 0; x < si.w; ++x) {
            const bool wall = x == 0 || y == 0 || x == 4 || y == si.h - 1 || (x < 4 && y > 3);
            si.cells[size_t(y) * si.w + x].walkable = wall ? 0 : 1;
        }
    si.spawns.push_back({2, 2, 1});
    si.spawns.push_back({4, 2, 1});
    const S::Report sr = S::analyze(si);
    F::SafeTotals t;
    F::addTotals(t, sr);
    CHECK(t.floors == 1 && t.blocked == 1 && t.stuck == 1, "a blocked and a stuck spawn counted");

    F::addSafeRows(rep, t);
    CHECK(rep.verdict == 2 && rep.errors == 1, "a blocked spawn is an error: fix first");
    CHECK(rep.rows.front().code == "SPAWN_BLOCKED", "the error row first");
    bool stuck = false;
    for (const P::Row &r : rep.rows) stuck = stuck || (r.code == "SPAWN_STUCK" && r.severity == P::Severity::Warning && r.count == 1);
    CHECK(stuck, "the stuck spawn row is a warning");
    CHECK(rep.warnings == 2, "warnings counted again");
    CHECK(has(P::text(rep, true), "Spawns presos"), "the pt-BR text has the row");

    P::Report clean = P::check(P::Inputs{});
    F::addSafeRows(clean, F::SafeTotals{});
    CHECK(clean.rows.empty() && clean.verdict == 0, "no finding adds no row");
    F::SafeTotals info;
    info.pillar = 3;
    info.camp = 1;
    F::addSafeRows(clean, info);
    CHECK(clean.verdict == 0 && clean.infos == 2, "pillars and camping are info only");
    F::SafeTotals safe;
    safe.safe = 2;
    safe.safeTiles = 7;
    F::addSafeRows(clean, safe);
    CHECK(clean.verdict == 1 && clean.rows.front().code == "SAFE_SPOT" && has(clean.rows.front().en, "7 tiles"), "safe spots warn with their tiles");
}

static void testBridges()
{
    CHECK(F::bridgeHeading("bridge (horizontal)") == 1 && F::bridgeHeading("north bridge") == 2, "headings");
    CHECK(F::bridgeHeading("wooden bridge") == 0 && F::bridgeHeading("bridge east north") == 0, "no heading or both");

    const std::vector<F::NamedItem> items = {{5000, "stone bridge (vertical)"}, {100, "grass"}, {4000, "wooden bridge"},
                                             {4500, "stone bridge (horizontal)"}, {300, "Bridge Rail"}};
    F::BridgePick p = F::pickBridges(items, 100, 300);
    CHECK(p.h == 100 && p.v == 300 && p.notes.empty() && !p.hByName && !p.vByName, "configured ids that exist are kept");

    p = F::pickBridges(items, 9999, 9998);
    CHECK(p.h == 4500 && p.v == 5000 && p.hByName && p.vByName, "missing ids: the bridges by their heading");
    CHECK(p.notes.size() == 2 && has(p.notes[0].first, "9999") && has(p.notes[0].first, "4500") && has(p.notes[0].second, "escolhido pelo nome"),
          "the notes name the old and the new id");

    p = F::pickBridges(items, 0, 0);
    CHECK(p.h == 0 && p.v == 0 && p.notes.empty(), "no bridge wanted stays none");
    p = F::pickBridges(items, 0, 0, true);
    CHECK(p.h == 4500 && p.v == 5000 && p.notes.empty(), "the brush defaults by heading");

    const std::vector<F::NamedItem> plain = {{7, "bridge"}, {3, "old bridge"}, {9, "rope"}};
    p = F::pickBridges(plain, 0, 0, true);
    CHECK(p.h == 3 && p.v == 7, "no heading: the first two plain bridges");
    p = F::pickBridges({{3, "bridge"}}, 1, 2);
    CHECK(p.h == 3 && p.v == 3, "one bridge serves both");
    p = F::pickBridges({{3, "grass"}}, 1, 0);
    CHECK(p.h == 0 && p.v == 0 && p.notes.size() == 1 && has(p.notes[0].first, "no item is named a bridge"), "no bridge at all");
}

int main()
{
    testPick();
    testLadder();
    testPresave();
    testBridges();
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("followup core: all checks passed\n");
    return 0;
}
