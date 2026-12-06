// Test of "Extract hunt to template" of the map editor: cindershuntextract.h (patch 0173, O884). A synthetic hunt
// becomes a template with its level band, monsters, density and learned profile; the JSON goes out and back the
// same; ids are unique; a template with no profile or no area is refused; a file of another format is refused; the
// panel line in English and pt-BR.

#include "cindershuntextract.h"

#include <cstdio>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace E = cinders_huntextract;
namespace J = cinders_json;

int main()
{
    std::vector<cinders_huntzone::Creature> cs;
    for (int i = 0; i < 10; ++i) cs.push_back({"dragon", 100 + i, 100, 7});
    for (int i = 0; i < 3; ++i) cs.push_back({"dragon lord", 110 + i, 104, 7});
    J::Value profile;
    CHECK(J::parse(R"({"name":"lair","grounds":[["cinders scorched earth",0.7]],"decor":[]})", profile), "profile parses");
    const std::map<std::string, int> levels{{"dragon", 300}, {"dragon lord", 520}};
    E::Template t = E::make("Dragon Lair!", cs, levels, 620, 90, 90, 137, 125, {7, 6}, profile, {"dragon_lair"});
    CHECK(t.id == "dragon_lair_2", "id unique: " + t.id);
    CHECK(t.word == "dragon lair 2", "the panel word: " + t.word);
    CHECK(t.width == 48 && t.height == 36, "size");
    CHECK(t.levelMin == 250 && t.levelMax == 630, "band from the monsters");
    CHECK(t.creatures == 13 && t.monsters.at("dragon") == 10, "monsters");
    CHECK(t.density == 2.1, "density per 100 walkable tiles");
    CHECK(E::problems(t).empty(), "a good template");
    t.room = "dragon_lair_2";
    t.sourceMap = "forgotten.otbm";

    const std::string text = J::dump(E::toJson(t), 2);
    J::Value back;
    CHECK(J::parse(text, back), "the file parses");
    E::Template u;
    std::string why;
    CHECK(E::fromJson(back, u, &why), "read back: " + why);
    CHECK(u.id == t.id && u.name == t.name && u.width == 48 && u.floors == t.floors && u.levelMax == 630
              && u.monsters == t.monsters && u.room == t.room && u.sourceMap == t.sourceMap && u.x2 == 137 && u.density == 2.1,
          "the same template");
    CHECK(J::dump(u.profile) == J::dump(profile), "the profile kept as it was");

    E::Template bad = t;
    bad.profile = J::Value();
    CHECK(!E::problems(bad).empty(), "no profile refused");
    J::Value other = J::Value::object();
    other.set("format", J::Value::string("cinders-room/1"));
    CHECK(!E::fromJson(other, u, &why) && why.find("not a") == 0, "another format refused");
    CHECK(E::slug("  ", {}) == "hunt", "an empty name gets a word");
    CHECK(E::line(t, false) == "Dragon Lair!: 48 x 36, level 250-630, 13 monsters (2.1 per 100), room + style",
          "line EN: " + E::line(t, false));
    t.room.clear();
    CHECK(E::line(t, true).find("só estilo") != std::string::npos, "line pt-BR");
    CHECK(std::string(E::menuLabel().pt) == "Extrair hunt para modelo...", "label pt-BR");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("huntextract core: all checks passed\n");
    return 0;
}
