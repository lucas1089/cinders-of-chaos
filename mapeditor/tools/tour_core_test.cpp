// Test of the guided tours core (O959 #79, patch 0330): editor/core/cinderstour.h.
#include "cinderstour.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

namespace tr = cinders_tour;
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
    // the three tours, every step worded in both languages, the command keys the UI watches
    CHECK(tr::tours().size() == 3);
    std::set<std::string> keys;
    for (const tr::Tour &t : tr::tours()) {
        CHECK(keys.insert(t.key).second);
        CHECK(t.steps.size() >= 5 && t.steps.size() <= 7);
        CHECK(std::string(t.title.pt).size() > 0 && std::string(t.blurb.en).size() > 0);
        CHECK(t.steps.front().check == tr::Check::MapLoaded);
        for (const tr::Step &s : t.steps) {
            CHECK(std::string(s.title.en).size() > 0 && std::string(s.title.pt).size() > 0);
            CHECK(std::string(s.body.en).size() > 0 && std::string(s.body.pt).size() > 0);
            CHECK((s.check == tr::Check::Opened) == !s.keys.empty());
            CHECK(std::string(s.find.en).empty() == std::string(s.find.pt).empty());
        }
    }
    // the command keys the tours watch: the UI has a watcher for each of these (patch 0335)
    {
        const std::set<std::string> watched = {"scenario_panel", "smooth_ground_edges", "thin_decoration", "check_reach",
                                               "safe_spots",     "plan_hunt_route",     "check_towns",     "map_health"};
        for (const tr::Tour &t : tr::tours())
            for (const tr::Step &s : t.steps)
                for (const std::string &k : s.keys) CHECK(watched.count(k));
    }
    CHECK(tr::tourIndex("hunt") == 1 && tr::tourIndex("nope") == -1);

    // a walk through the forest tour
    tr::Facts f;
    tr::State s = tr::start(tr::tourIndex("forest"), 0, f);
    CHECK(s.tour == 0 && s.step == 0 && !s.done);
    CHECK(tr::stepCounter(s, false) == "Step 1 of 5");
    CHECK(tr::stepCounter(s, true) == "Passo 1 de 5");
    CHECK(!tr::update(s, f));
    f.mapLoaded = true;
    CHECK(tr::update(s, f) && s.step == 1);
    f.selection = 99;
    CHECK(!tr::update(s, f));
    f.selection = 400;
    CHECK(tr::update(s, f) && s.step == 2);
    f.opened.insert("smooth_ground_edges"); // a key of a later step does not count here
    CHECK(!tr::update(s, f));
    f.opened.insert("scenario_panel");
    CHECK(tr::update(s, f) && s.step == 3);
    f.tilesChanged = 49;
    CHECK(!tr::update(s, f));
    f.tilesChanged = 60;
    CHECK(tr::update(s, f) && s.step == 4);
    // the key was opened before this step began: it must be opened again (the base holds it)
    CHECK(!tr::met(s, f));
    f.opened.erase("smooth_ground_edges");
    s.base = f;
    f.opened.insert("thin_decoration");
    CHECK(tr::update(s, f) && s.done);
    CHECK(tr::stepCounter(s, false) == "Done");
    CHECK(!tr::update(s, f));
    // back from done
    tr::back(s, f);
    CHECK(!s.done && s.step == 3);
    tr::next(s, f);
    CHECK(s.step == 4);
    // two steps met at once move on twice in one update
    {
        tr::Facts g;
        g.mapLoaded = true;
        g.selection = 1000;
        tr::State h = tr::start(tr::tourIndex("city"), 0, g);
        CHECK(tr::update(h, g) && h.step == 2);
    }
    // counts measured from the step's start
    {
        tr::Facts g;
        g.mapLoaded = true;
        g.spawns = 10;
        tr::State h = tr::start(tr::tourIndex("hunt"), 3, g);
        CHECK(!tr::met(h, g));
        g.spawns = 13;
        CHECK(tr::met(h, g));
    }
    // a Next step only moves on with the button
    CHECK(tr::start(-1, 0, f).tour == -1);
    CHECK(tr::start(0, 99, f).step == 4);

    // progress text
    {
        std::map<std::string, int> p = tr::parseProgress("forest:3;hunt:done;city:x;moon:1;city:99;;bad");
        CHECK(p.size() == 2 && p["forest"] == 3 && p["hunt"] == -1);
        tr::State c = tr::start(2, 1, f);
        tr::record(p, c);
        CHECK(tr::progressText(p) == "forest:3;hunt:done;city:1");
        CHECK(tr::parseProgress(tr::progressText(p)) == p);
        CHECK(tr::progressText({}).empty());
    }
    for (const auto &kv : tr::texts()) CHECK(tr::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
    std::printf("tour core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
