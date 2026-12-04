// Test of "Place only on empty tiles (Só em tiles vazios)" of the map editor: cindersemptytile.h (patch 0088). The
// empty rule by layer, the setting off, the count of kept places and the status words.

#include "cindersemptytile.h"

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

namespace E = cinders_emptytile;

int main()
{
    E::Facts none;
    CHECK(E::isEmpty(none, E::Layer::Ground) && E::isEmpty(none, E::Layer::Decor) && E::isEmpty(none, E::Layer::Creature),
          "a tile that does not exist is empty for every layer");

    E::Facts bare;
    bare.exists = true;
    CHECK(E::isEmpty(bare, E::Layer::Ground), "a tile with nothing on it");

    E::Facts grass = bare;
    grass.ground = true;
    CHECK(!E::isEmpty(grass, E::Layer::Ground), "a ground is not empty for a ground");
    CHECK(E::isEmpty(grass, E::Layer::Decor), "a bare ground is empty for decoration");
    CHECK(E::isEmpty(grass, E::Layer::Creature), "a bare ground is empty for a creature");

    E::Facts bordered = grass;
    bordered.borders = 2;
    CHECK(E::isEmpty(bordered, E::Layer::Decor), "borders are part of the ground");
    E::Facts onlyBorder = bare;
    onlyBorder.borders = 1;
    CHECK(!E::isEmpty(onlyBorder, E::Layer::Ground), "a border with no ground still keeps the tile for a ground");

    E::Facts tree = grass;
    tree.items = 1;
    CHECK(!E::isEmpty(tree, E::Layer::Decor), "an item on the ground");
    CHECK(E::isEmpty(tree, E::Layer::Creature), "an item is no creature");
    E::Facts loose = bare;
    loose.items = 1;
    CHECK(!E::isEmpty(loose, E::Layer::Ground), "an item with no ground keeps the tile for a ground");

    E::Facts monster = grass;
    monster.creature = true;
    CHECK(!E::isEmpty(monster, E::Layer::Creature), "a creature");
    CHECK(E::isEmpty(monster, E::Layer::Decor), "a creature is no item");
    E::Facts centre = grass;
    centre.spawn = true;
    CHECK(!E::isEmpty(centre, E::Layer::Creature), "a spawn centre");

    E::Facts house = bare;
    house.house = true;
    CHECK(!E::isEmpty(house, E::Layer::Ground) && !E::isEmpty(house, E::Layer::Decor) && !E::isEmpty(house, E::Layer::Creature),
          "a house tile is never empty");

    CHECK(E::mayWrite(false, tree, E::Layer::Decor), "setting off: everything is written");
    CHECK(!E::mayWrite(true, tree, E::Layer::Decor), "setting on: kept");
    CHECK(E::mayWrite(true, grass, E::Layer::Decor), "setting on: an empty tile is written");

    E::Kept kept;
    kept.add(1, 2, 7);
    kept.add(1, 2, 7);
    kept.add(1, 2, 6);
    CHECK(kept.count() == 2 && kept.has(1, 2, 6) && !kept.has(2, 1, 7), "one count a place");

    CHECK(E::line(0).empty(), "nothing kept: no words");
    CHECK(E::line(1) == "1 tile kept (1 tile mantido)", "one");
    CHECK(E::line(12) == "12 tiles kept (12 tiles mantidos)", "many: " + E::line(12));

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("empty tile core: all checks pass\n");
    return 0;
}
