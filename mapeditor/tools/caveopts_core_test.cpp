// Test of the Cave hunt dialog of the map editor: cinderscaveopts.h (patch 0179, O884). The form rules (the same as
// noiseTerrain() of the editor script pack), the run script hands every value to noise_terrain.lua and quotes names,
// the built-in presets are valid and go through the preset store and back. The walls and borders review: a mask
// of height rows of width 0 / 1 goes into the run script; a wrong or empty mask is refused.

#include "cinderscaveopts.h"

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

namespace C = cinders_caveopts;

int main()
{
    C::Options o;
    CHECK(C::problems(o).empty(), "the defaults are valid");
    C::Options bad = o;
    bad.fill = 0.9;
    bad.maxRoom = 2;
    bad.minRoom = 4;
    bad.floor = 0;
    bad.floorsAbove = 1;
    bad.preset = "ice";
    CHECK(C::problems(bad).size() == 4, "fill, rooms, floor and preset named (" + std::to_string(C::problems(bad).size()) + ")");
    C::Options big = o;
    big.width = big.height = 300;
    big.floorsBelow = 1;
    CHECK(C::problems(big).size() == 1, "too many tiles for one run");

    C::Options s = o;
    s.ground2 = "mud";
    s.ground2Chance = 15;
    s.floorsBelow = 1;
    s.seed = 99;
    const std::string script = C::runScript(s);
    for (const char *want : {"CINDERS_PARAMS = {", "preset = \"cave\"", "algorithm = \"automata\"", "fill = 0.45",
                             "ground2 = \"mud\", ground2Chance = 15", "minRoom = 4, maxRoom = 0", "floorsAbove = 0, floorsBelow = 1",
                             "seed = 99", "return dofile(\"noise_terrain.lua\")"})
        CHECK(script.find(want) != std::string::npos, std::string("script has ") + want);
    s.ground2 = "a\"b";
    CHECK(C::runScript(s).find("\"a\\\"b\"") != std::string::npos, "names quoted");
    s.ground2Chance = 0;
    CHECK(C::runScript(s).find("ground2") == std::string::npos, "no second ground at 0%");
    CHECK(C::runScript(o).find("seed =") == std::string::npos, "seed 0: the editor's seed");

    const auto presets = C::builtIn();
    CHECK(presets.size() == 5, "five built-in presets");
    std::vector<cinders_polish::Preset> store;
    for (const auto &p : presets) {
        CHECK(p.kind == "cave" && cinders_polish::iconOf(p.icon), "kind and a known icon");
        CHECK(C::problems(C::fromValues(p.values)).empty(), p.name + " is valid");
        cinders_polish::upsert(store, p);
    }
    const auto back = cinders_polish::fromJson(cinders_polish::toJson(store));
    CHECK(back.size() == 5 && C::fromValues(back[1].values).ground2 == "mud" && C::fromValues(back[4].values).floorsBelow == 2,
          "presets through the store and back");
    CHECK(std::string(C::menuLabel().pt) == "Caverna...", "label pt-BR");
    // a seed per layer (O884 follow-up, "Regenerate checked")
    {
        C::Options o;
        CHECK(C::runScript(o).find("groundSeed") == std::string::npos, "no layer seed: the cave of one seed");
        const C::Options a = C::reroll(o, C::LayerGrounds, 1, 47);
        CHECK(a.seed == 47 && a.floorsSeed == 47 && a.groundSeed > 0 && a.groundSeed != 47, "grounds ticked: new ground seed, the others pinned");
        const std::string s = C::runScript(a);
        CHECK(s.find("\tseed = 47,") != std::string::npos && s.find("groundSeed = " + std::to_string(a.groundSeed)) != std::string::npos
                  && s.find("floorsSeed = 47,") != std::string::npos,
              "the run script names every layer seed");
        const C::Options b = C::reroll(a, C::LayerShape | C::LayerFloors, 2, 47);
        CHECK(b.seed != 47 && b.floorsSeed != 47 && b.groundSeed == a.groundSeed, "shape and floors ticked: the grounds keep theirs");
        const C::Options c = C::reroll(a, C::LayerShape | C::LayerFloors, 2, 47);
        CHECK(c.seed == b.seed && c.floorsSeed == b.floorsSeed, "the same run, the same seeds");
        const C::Options d = C::reroll(o, 0, 3, 0);
        CHECK(d.seed == 1 && d.groundSeed == 1 && d.floorsSeed == 1, "nothing ticked: the seeds kept (the window's seed 0 reads 1)");
        CHECK(C::layers().size() == 3 && std::string(C::layers()[0].second.pt) == "Forma da rocha", "three layers, pt-BR");
    }
    {
        C::Options m;
        m.width = 8;
        m.height = 8;
        m.mask.assign(8, "00111100");
        CHECK(C::problems(m).empty(), "a mask of the box size passes");
        const std::string s = C::runScript(m);
        CHECK(s.find("\tmask = {\n\t\t\"00111100\",\n") != std::string::npos, "the mask rows in the run script");
        C::Options wrong = m;
        wrong.mask.pop_back();
        CHECK(C::problems(wrong).size() == 1 && C::problems(wrong).front().find("height rows") != std::string::npos, "a short mask refused");
        wrong = m;
        wrong.mask[2] = "0011x100";
        CHECK(C::problems(wrong).size() == 1, "a mask with another character refused");
        wrong = m;
        wrong.mask.assign(8, "00000000");
        CHECK(C::problems(wrong).size() == 1 && C::problems(wrong).front() == "the mask has no tile", "an empty mask refused");
        CHECK(C::runScript(C::Options()).find("mask") == std::string::npos, "no mask: the whole box");
    }
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("caveopts core: all checks passed\n");
    return 0;
}
