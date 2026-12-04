// Test of the "Review grounds (Revisar chãos)" step of Learn from Map in the map editor: cinderslearnreview.h
// (patch 0087), on the learner of cindersselection.h (0022). Rows by ground id with the learner's class, the class
// list, refused overrides, the overrides on the tiles and the profile learned from them.

#include "cinderslearnreview.h"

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

namespace L = cinders_learnreview;
namespace S = cinders_select;

static S::StackItem ground(int id, const std::string &brush)
{
    S::StackItem it;
    it.id = id;
    it.kind = S::Kind::Ground;
    it.category = 0;
    it.brush = brush;
    return it;
}

static S::StackItem decor(int id, const std::string &group)
{
    S::StackItem it;
    it.id = id;
    it.kind = S::Kind::Decor;
    it.brush = group;
    return it;
}

// a 10 x 6 box: 30 tiles of grass (ids 4526 and 4527), 20 of 351 with no brush (a cave floor the brushes miss),
// 10 of 103 "dirt"; trees on half the grass
static std::vector<S::Tile> box()
{
    std::vector<S::Tile> tiles;
    for (int y = 0; y < 6; ++y)
        for (int x = 0; x < 10; ++x) {
            S::Tile t;
            t.x = 100 + x;
            t.y = 200 + y;
            const int i = y * 10 + x;
            if (i < 30) {
                t.items.push_back(ground(i % 3 == 0 ? 4527 : 4526, "grass"));
                if (i % 2 == 0) t.items.push_back(decor(2700, "doodad:Trees"));
            } else if (i < 50) {
                t.items.push_back(ground(351, ""));
            } else {
                t.items.push_back(ground(103, "dirt"));
            }
            tiles.push_back(t);
        }
    return tiles;
}

static const S::GroundShare *share(const S::Profile &p, const std::string &brush)
{
    for (const S::GroundShare &g : p.grounds)
        if (g.brush == brush) return &g;
    return nullptr;
}

int main()
{
    const std::vector<S::Tile> tiles = box();

    // rows: one a ground id, the most tiles first
    const std::vector<L::Row> rs = L::rows(tiles);
    CHECK(rs.size() == 4, "four ground ids");
    if (rs.size() == 4) {
        CHECK(rs[0].id == 351 && rs[0].tiles == 20 && rs[0].learned == "id:351", "a tie keeps the lower id; no brush is id:N");
        CHECK(rs[1].id == 4526 && rs[1].tiles == 20 && rs[1].learned == "grass", "grass 4526");
        CHECK(rs[2].id == 103 && rs[2].tiles == 10 && rs[2].learned == "dirt", "dirt");
        CHECK(rs[3].id == 4527 && rs[3].tiles == 10 && rs[3].learned == "grass", "grass 4527");
    }
    // the first ground item only, a tile without a ground is no row
    {
        std::vector<S::Tile> odd(2);
        odd[0].items = {ground(10, "a"), ground(11, "b")};
        odd[1].items = {decor(2700, "doodad:Trees")};
        const std::vector<L::Row> r = L::rows(odd);
        CHECK(r.size() == 1 && r[0].id == 10, "the first ground of a stack is the one read");
    }

    // the class list: leave out first, the learned classes, then the brushes, each once, no id class from outside
    const std::vector<std::string> classes = L::classList(rs, {"cave", "grass", "", "id:9", "snow"});
    CHECK(classes.size() == 6 && classes[0] == L::kLeaveOut && classes[1] == "dirt" && classes[2] == "grass" && classes[3] == "id:351"
              && classes[4] == "cave" && classes[5] == "snow",
          "class list");

    // refusals
    CHECK(L::check(rs, classes, {{351, "cave"}, {4527, L::kLeaveOut}}).empty(), "good overrides");
    CHECK(L::check(rs, classes, {{4526, "id:4526"}}).empty(), "its own id as a class");
    CHECK(!L::check(rs, classes, {{999, "cave"}}).empty(), "an id not in the selection");
    CHECK(!L::check(rs, classes, {{4526, "id:351"}}).empty(), "another id's class");
    CHECK(!L::check(rs, classes, {{4526, "lava"}}).empty(), "a class not in the list");

    // changed rows
    CHECK(L::changed(rs, {{351, "cave"}, {4526, "grass"}}) == 1, "the same class is no change");

    // the learner without and with the review
    const S::Profile before = S::learn(tiles, "Test");
    CHECK(before.ok() && before.groundTiles == 60, "learned");
    CHECK(share(before, "id:351") && share(before, "id:351")->tiles == 20, "the cave floor as its id");

    // the cave floor becomes "cave", the second grass id leaves, dirt becomes grass
    const L::Overrides over = {{351, "cave"}, {4527, L::kLeaveOut}, {103, "grass"}};
    const std::vector<S::Tile> reviewed = L::apply(tiles, over);
    CHECK(reviewed.size() == tiles.size(), "no tile is dropped, the total stays");
    const S::Profile after = S::learn(reviewed, "Test");
    CHECK(after.ok(), "learned after the review: " + after.error);
    CHECK(after.tiles == 60 && after.groundTiles == 50, "left out tiles count for the total only");
    CHECK(!share(after, "id:351") && share(after, "cave") && share(after, "cave")->tiles == 20, "the cave class");
    CHECK(!share(after, "dirt"), "dirt is gone");
    const S::GroundShare *g = share(after, "grass");
    CHECK(g && g->tiles == 30, "grass: 20 of 4526 and 10 of 103");
    bool has4527 = false, has103 = false;
    if (g)
        for (const auto &w : g->ids) {
            if (w.id == 4527) has4527 = true;
            if (w.id == 103) has103 = true;
        }
    CHECK(!has4527 && has103, "the ids of a class follow the review");
    // the trees stood on 4527 tiles too (i % 6 == 0): those are left out of the grass they stand on
    for (const S::DecorShare &d : after.decor)
        if (d.group == "doodad:Trees") CHECK(d.ground == "grass" && d.tiles == 10, "trees on the kept grass only");

    // id:<own id> clears the brush
    const std::vector<S::Tile> asId = L::apply(tiles, {{4526, "id:4526"}});
    const S::Profile p3 = S::learn(asId, "Test");
    CHECK(share(p3, "id:4526") && share(p3, "id:4526")->tiles == 20 && share(p3, "grass")->tiles == 10, "a class back to its id");

    // no overrides: the same tiles
    const std::vector<S::Tile> same = L::apply(tiles, {});
    CHECK(same.size() == tiles.size() && same[0].items.size() == tiles[0].items.size(), "no override changes nothing");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("learn review core: all checks pass\n");
    return 0;
}
