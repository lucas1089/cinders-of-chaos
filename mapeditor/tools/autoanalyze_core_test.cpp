// Test of "Auto-analyze map" of the map editor: cindersautoanalyze.h (patch 0172, O884). Synthetic monsters: two hunts
// on one floor and one on another are found with their boxes and level bands, a thin scatter is no hunt, a hunt
// inside a zone of the map is not offered again, a long hunt is split by the box side, names stay unique, unknown
// monsters give no band and are named, the walkable counter is asked, the order and the summary.

#include "cindersautoanalyze.h"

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

namespace A = cinders_autoanalyze;
namespace Z = cinders_huntzone;

static void pack(std::vector<Z::Creature> &out, const std::string &name, int x, int y, int z, int n)
{
    for (int i = 0; i < n; ++i) out.push_back({name, x + (i % 4) * 3, y + (i / 4) * 3, z});
}

int main()
{
    const std::map<std::string, int> levels{{"dragon", 300}, {"dragon lord", 520}, {"rat", 5}, {"cave rat", 8}};
    std::vector<Z::Creature> cs;
    pack(cs, "dragon", 100, 100, 7, 10);
    pack(cs, "dragon lord", 106, 104, 7, 3);
    pack(cs, "rat", 400, 400, 7, 8);
    pack(cs, "cave rat", 100, 100, 8, 6);
    // a thin scatter: 5 monsters 30 tiles apart
    for (int i = 0; i < 5; ++i) cs.push_back({"rat", 700 + i * 30, 100, 7});
    int asked = 0;
    A::Options o;
    const A::Report r = A::analyze(cs, levels, {}, o, [&](int x1, int y1, int x2, int y2, int) {
        ++asked;
        return (x2 - x1 + 1) * (y2 - y1 + 1);
    });
    CHECK(r.rows.size() == 3, "three hunts (" + std::to_string(r.rows.size()) + ")");
    CHECK(asked == 3, "the walkable counter asked once a row");
    const A::Candidate &d = r.rows[0];
    CHECK(d.creatures == 13 && d.zone.name == "Dragon hunt", "the dragon hunt first: " + d.zone.name);
    CHECK(d.zone.boxes.size() == 1 && d.zone.boxes[0].x1 == 97 && d.zone.boxes[0].y1 == 97, "box grown by the margin");
    CHECK(d.zone.boxes[0].z == 7 && d.zone.floors == std::vector<int>{7}, "its floor");
    CHECK(d.levelKnown && d.zone.levelMin == 250 && d.zone.levelMax == 630,
          "band " + std::to_string(d.zone.levelMin) + "-" + std::to_string(d.zone.levelMax));
    CHECK(d.monsters.at("dragon lord") == 3, "monster counts");
    bool floor8 = false;
    for (const auto &row : r.rows) floor8 = floor8 || (row.zone.floors[0] == 8 && row.zone.name == "Cave Rat hunt");
    CHECK(floor8, "the other floor is its own hunt");
    CHECK(Z::validate(d.zone).empty(), "a valid zone");

    // a zone of the map holds the dragons: not offered again
    Z::Zone have;
    have.name = "Dragon hunt";
    have.floors = {7};
    have.boxes.push_back({90, 90, 130, 130, 7});
    have.levelMin = 200;
    have.levelMax = 600;
    const A::Report r2 = A::analyze(cs, levels, {have}, o);
    CHECK(r2.rows.size() == 2 && r2.known == 1, "the known hunt left out");

    // unknown monsters, unique names, split
    std::vector<Z::Creature> more;
    pack(more, "ghoul shaman", 10, 10, 7, 8);
    pack(more, "ghoul shaman", 60, 10, 7, 8);
    for (int x = 0; x < 600; x += 6) more.push_back({"rat", 1000 + x, 50, 7});
    A::Options small;
    small.maxSide = 200;
    const A::Report r3 = A::analyze(more, levels, {}, small);
    int ghouls = 0, rats = 0;
    for (const auto &row : r3.rows) {
        if (row.zone.name.find("Ghoul Shaman hunt") == 0) {
            ++ghouls;
            CHECK(!row.levelKnown && !row.note.empty(), "no band for an unknown monster");
        }
        if (row.zone.name.find("Rat hunt") == 0) {
            ++rats;
            CHECK(row.zone.boxes[0].x2 - row.zone.boxes[0].x1 + 1 <= small.maxSide, "split under the side");
        }
    }
    CHECK(ghouls == 2, "two ghoul hunts");
    CHECK(rats >= 3, "the long rat line split (" + std::to_string(rats) + ")");
    std::set<std::string> names;
    for (const auto &row : r3.rows) names.insert(row.zone.name);
    CHECK(names.size() == r3.rows.size(), "names unique");
    CHECK(r3.unknownMonsters == std::vector<std::string>{"ghoul shaman"}, "unknown monster named");
    CHECK(A::summary(r2, false) == "2 hunts found (1 already a zone).", "summary EN: " + A::summary(r2, false));
    CHECK(A::summary(r3, true).find("monstros sem nível") != std::string::npos, "summary pt-BR");
    int lo = 0, hi = 0;
    CHECK(!A::band({}, lo, hi), "no levels, no band");
    CHECK(A::band({40}, lo, hi) && lo == 30 && hi == 50, "one level");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("autoanalyze core: all checks passed\n");
    return 0;
}
