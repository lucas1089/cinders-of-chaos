// Test of editor/core/cindersblueprint.h (Cinders of Chaos, O957): building blueprints of the town builder.
// Build: d=$(mktemp -d); cut cindersjson.h, cinderstilecore.h, cindersreach.h, cindershousemake.h, cindersscenario.h,
// cindershouseprompt.h, cinderstown.h and cindersblueprint.h out of their patches (ci.yml);
// g++ -std=c++17 -Wall -Wextra -Werror -I $d mapeditor/tools/blueprint_core_test.cpp -o $d/t && $d/t
#include "cindersblueprint.h"

#include <cstdio>
#include <string>
#include <vector>

namespace bp = cinders_blueprint;
namespace ctw = cinders_town;
namespace hp = cinders_houseprompt;

static int failures = 0;
static int checks = 0;

#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        ++checks;                                                                                                      \
        if (!(cond)) {                                                                                                 \
            ++failures;                                                                                                \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                           \
        }                                                                                                              \
    } while (0)

static bool hasCode(const bp::Report &r, const std::string &code, bool error)
{
    for (const bp::Problem &p : r.problems)
        if (p.code == code && p.error == error) return true;
    return false;
}

static const ctw::Kit kit;

// a walled room of the kit: stone walls on the edge, marble inside, a wood door south in the middle
static bp::Blueprint room(bp::Kind kind, int w, int h)
{
    bp::Blueprint b = bp::blank(kind, w, h);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            bp::Cell &c = b.at(x, y);
            c.ground = kit.floor;
            const bool edge = x == 0 || y == 0 || x == w - 1 || y == h - 1;
            if (edge) bp::setItem(c, 1, (y == 0 || y == h - 1) ? kit.wallH : kit.wallV);
        }
    b.doorX = w / 2;
    b.doorY = h - 1;
    bp::setItem(b.at(b.doorX, b.doorY), 1, kit.doorH);
    return b;
}

static void testLabels()
{
    CHECK(bp::kKinds == 5, "five kinds");
    const char *keys[] = {"depot", "temple", "shop", "house", "park"};
    for (int k = 0; k < bp::kKinds; ++k) {
        CHECK(std::string(bp::kindKey(static_cast<bp::Kind>(k))) == keys[k], "key");
        bp::Kind out;
        CHECK(bp::kindOf(keys[k], out) && static_cast<int>(out) == k, "kindOf");
        CHECK(!std::string(bp::kindLabel(static_cast<bp::Kind>(k)).en).empty() && !std::string(bp::kindLabel(static_cast<bp::Kind>(k)).pt).empty(), "labels");
        CHECK(bp::fileName(static_cast<bp::Kind>(k)) == std::string(keys[k]) + ".json", "file name");
    }
    bp::Kind out;
    CHECK(!bp::kindOf("castle", out), "unknown key");
    CHECK(std::string(bp::menuLabel().en) == "Building blueprints..." && std::string(bp::menuLabel().pt) == "Plantas de prédios...", "menu label");
    CHECK(bp::dirSuffix() == ".blueprints", "folder");
    CHECK(std::string(bp::kindLabel(bp::Kind::Depot).pt) == "Depósito", "pt-BR");
}

static void testItems()
{
    bp::Cell c;
    bp::setItem(c, 3, 100);
    bp::setItem(c, 1, 200);
    bp::setItem(c, 2, 300);
    CHECK((bp::stackOf(c) == std::vector<int>{200, 300, 100}), "stack in layer order");
    bp::setItem(c, 2, 400);
    CHECK((bp::stackOf(c) == std::vector<int>{200, 400, 100}), "a layer is replaced");
    bp::setItem(c, 1, 0);
    CHECK((bp::stackOf(c) == std::vector<int>{400, 100}), "id 0 clears a layer");
    const bp::Blocks blocks = bp::kitBlocks();
    CHECK(blocks(kit.wallH) && blocks(kit.locker[0]) && blocks(kit.counterV), "kit blocks");
    CHECK(!blocks(kit.doorH) && !blocks(kit.torchH) && !blocks(kit.floor), "doors and torches do not block");
    const bp::Turn turn = bp::kitTurn();
    CHECK(turn(kit.wallH) == kit.wallV && turn(kit.wallV) == kit.wallH, "walls turn");
    CHECK(turn(kit.doorH) == kit.doorV, "doors turn");
    CHECK(turn(kit.locker[0]) == kit.locker[1] && turn(kit.locker[3]) == kit.locker[0], "a facing turns s -> w -> n -> e -> s");
    CHECK(turn(kit.floor) == kit.floor, "a ground stays");
}

static void testJson()
{
    bp::Blueprint b = room(bp::Kind::Temple, 7, 6);
    b.name = "Small chapel";
    b.at(3, 2).pz = true;
    b.at(1, 1).solid = true;
    bp::setItem(b.at(3, 1), 2, kit.altar);
    b.marks.push_back({bp::MarkTemple, 3, 3});
    const std::string text = bp::toJson(b);
    bp::Blueprint r;
    std::string en, pt;
    CHECK(bp::fromJson(text, r, en, pt), "round trip reads: " + en);
    CHECK(r.kind == bp::Kind::Temple && r.name == "Small chapel" && r.w == 7 && r.h == 6, "head");
    CHECK(r.doorX == 3 && r.doorY == 5, "door");
    CHECK(r.at(3, 2).pz && r.at(1, 1).solid && !r.at(2, 2).pz, "flags");
    CHECK((bp::stackOf(r.at(3, 1)) == std::vector<int>{kit.altar}), "items by layer");
    CHECK(r.marks.size() == 1 && r.marks[0].kind == bp::MarkTemple && r.marks[0].x == 3, "marks");
    CHECK(bp::toJson(r) == text, "writes the same text again");
    CHECK(text.find("\"version\": 1") != std::string::npos, "version written");
    // refusals
    CHECK(!bp::fromJson("[1,2]", r, en, pt) && en.find("JSON") != std::string::npos, "not an object");
    CHECK(!bp::fromJson("{\"version\":2,\"kind\":\"house\",\"w\":5,\"h\":5}", r, en, pt) && pt.find("versão") != std::string::npos, "version");
    CHECK(!bp::fromJson("{\"version\":1,\"kind\":\"tower\",\"w\":5,\"h\":5}", r, en, pt) && en.find("unknown kind") != std::string::npos, "kind");
    CHECK(!bp::fromJson("{\"version\":1,\"kind\":\"house\",\"w\":2,\"h\":5}", r, en, pt), "too small");
    CHECK(!bp::fromJson("{\"version\":1,\"kind\":\"house\",\"w\":49,\"h\":5}", r, en, pt), "too large");
    CHECK(!bp::fromJson("{\"version\":1,\"kind\":\"house\",\"w\":5,\"h\":5,\"cells\":[{\"x\":5,\"y\":0,\"ground\":406}]}", r, en, pt)
              && en.find("outside the footprint") != std::string::npos && pt.find("fora da planta") != std::string::npos,
          "cell outside the footprint");
    CHECK(!bp::fromJson("{\"version\":1,\"kind\":\"house\",\"w\":5,\"h\":5,\"cells\":[{\"x\":1,\"y\":1},{\"x\":1,\"y\":1}]}", r, en, pt), "a cell twice");
}

static void testValidate()
{
    const bp::Blocks blocks = bp::kitBlocks();
    bp::Blueprint house = room(bp::Kind::House, 6, 5);
    bp::Report r = bp::validate(house, blocks);
    CHECK(r.ok && r.errors == 0 && r.warnings == 0, "a plain room house is valid");
    CHECK(r.walkable == 4 * 3 + 1 && r.reached == r.walkable, "walkable cells reached");
    // a wall across cuts the way
    bp::Blueprint cut = house;
    for (int x = 1; x < 5; ++x) bp::setItem(cut.at(x, 2), 1, kit.wallH);
    r = bp::validate(cut, blocks);
    CHECK(!r.ok && hasCode(r, "unreached", true), "unreached cells are an error");
    // the door
    bp::Blueprint d = house;
    d.doorX = 0;
    d.doorY = 4;
    CHECK(hasCode(bp::validate(d, blocks), "door-edge", true), "a door on a corner");
    d = house;
    d.doorX = 2;
    d.doorY = 2;
    CHECK(hasCode(bp::validate(d, blocks), "door-edge", true), "a door inside");
    d = house;
    d.doorX = 9;
    CHECK(hasCode(bp::validate(d, blocks), "door-outside", true), "a door off the footprint");
    d = house;
    bp::setItem(d.at(3, 4), 1, kit.wallH);
    CHECK(hasCode(bp::validate(d, blocks), "door-blocked", true), "a blocked door");
    d = house;
    d.at(3, 4).items.clear();
    CHECK(hasCode(bp::validate(d, blocks), "door-item", true), "a house door needs a door item");
    // the outline
    bp::Blueprint gap = house;
    gap.at(0, 2).items.clear();
    r = bp::validate(gap, blocks);
    CHECK(hasCode(r, "open-outline", true), "a house with a hole in its wall");
    bp::Blueprint shop = room(bp::Kind::Shop, 6, 5);
    shop.at(0, 2).items.clear();
    shop.marks.push_back({bp::MarkNpc, 2, 2});
    r = bp::validate(shop, blocks);
    CHECK(r.ok && hasCode(r, "open-outline", false), "a shop with a hole is a warning");
    // layers and ids
    bp::Blueprint lay = house;
    lay.at(2, 2).items.push_back({1234, 1});
    lay.at(2, 2).items.push_back({1235, 1});
    CHECK(hasCode(bp::validate(lay, blocks), "layer-twice", true), "two items on one layer");
    lay = house;
    bp::setItem(lay.at(2, 2), 16, 1234);
    CHECK(hasCode(bp::validate(lay, blocks), "layer", true), "layer 16");
    lay = house;
    bp::setItem(lay.at(2, 2), 1, 70000);
    CHECK(hasCode(bp::validate(lay, blocks), "item", true), "an id over 65535");
    lay = house;
    lay.at(2, 2).ground = 0;
    bp::setItem(lay.at(2, 2), 1, 1234);
    CHECK(hasCode(bp::validate(lay, blocks), "no-ground", false), "items without a ground warn");
    // solid cells block
    bp::Blueprint sol = house;
    sol.at(1, 1).solid = true;
    CHECK(bp::validate(sol, blocks).walkable == 12, "a solid cell is not walkable");
    // marks
    bp::Blueprint mk = house;
    mk.marks.push_back({bp::MarkNpc, 0, 0});
    CHECK(hasCode(bp::validate(mk, blocks), "mark", true), "a mark on a wall");
    // kind needs
    bp::Blueprint depot = room(bp::Kind::Depot, 6, 5);
    CHECK(hasCode(bp::validate(depot, blocks), "no-locker", false), "a depot without a locker");
    bp::setItem(depot.at(2, 1), 1, kit.locker[0]);
    CHECK(!hasCode(bp::validate(depot, blocks), "no-locker", false), "a depot with a locker");
    bp::Blueprint temple = room(bp::Kind::Temple, 6, 5);
    CHECK(hasCode(bp::validate(temple, blocks), "no-temple-mark", false), "a temple without its mark");
    bp::Blueprint shop2 = room(bp::Kind::Shop, 6, 5);
    CHECK(hasCode(bp::validate(shop2, blocks), "no-npc-mark", false), "a shop without an NPC mark");
    // a park is open
    bp::Blueprint park = bp::builtIn(bp::Kind::Park, 9, 9);
    r = bp::validate(park, blocks);
    CHECK(r.ok && r.warnings == 0, "the built-in park is valid");
    // texts carry the place and pt-BR
    r = bp::validate(cut, blocks);
    bool both = false;
    for (const bp::Problem &p : r.problems)
        if (p.code == "unreached") both = p.en.find("cannot be reached") != std::string::npos && p.pt.find("não são alcançadas") != std::string::npos;
    CHECK(both, "English and pt-BR");
}

static void testRotate()
{
    const bp::Turn turn = bp::kitTurn();
    bp::Blueprint b = room(bp::Kind::House, 7, 5);
    bp::setItem(b.at(1, 1), 2, kit.bench[0]);
    b.marks.push_back({bp::MarkNpc, 2, 3});
    CHECK(bp::doorSide(b) == 's', "south door");
    bp::Blueprint r = bp::rotate(b, 1, turn);
    CHECK(r.w == 5 && r.h == 7, "size turns");
    CHECK(bp::doorSide(r) == 'w' && r.doorX == 0 && r.doorY == 3, "door south -> west");
    CHECK(r.at(r.doorX, r.doorY).items.front().id == kit.doorV, "the door item turns");
    CHECK(r.marks[0].x == 1 && r.marks[0].y == 2, "marks turn");
    CHECK(bp::stackOf(r.at(3, 1)).back() == kit.bench[1], "a bench turns s -> w");
    CHECK(bp::validate(r, bp::kitBlocks()).ok, "a turned room stays valid");
    bp::Blueprint back = bp::rotate(b, 4, turn);
    CHECK(bp::toJson(back) == bp::toJson(b), "four turns give it back");
    CHECK(bp::toJson(bp::rotate(b, -1, turn)) == bp::toJson(bp::rotate(b, 3, turn)), "a negative turn");
    for (char side : {'s', 'w', 'n', 'e'}) {
        const bp::Blueprint f = bp::facing(b, side, turn);
        CHECK(bp::doorSide(f) == side, std::string("facing ") + side);
    }
}

static void testBuiltIn()
{
    const bp::Blocks blocks = bp::kitBlocks();
    for (int k = 0; k < bp::kKinds; ++k) {
        const bp::Kind kind = static_cast<bp::Kind>(k);
        for (uint32_t seed = 1; seed <= 3; ++seed) {
            const bp::Blueprint b = bp::builtIn(kind, 11, 9, seed);
            const bp::Report r = bp::validate(b, blocks);
            std::string why;
            for (const bp::Problem &p : r.problems)
                if (p.error) why += " " + p.code + ":" + p.en;
            CHECK(r.ok, std::string("built-in ") + bp::kindKey(kind) + " seed " + std::to_string(seed) + why);
            CHECK(r.walkable > 0 && r.reached == r.walkable, std::string("built-in reached ") + bp::kindKey(kind));
            bp::Blueprint again;
            std::string en, pt;
            CHECK(bp::fromJson(bp::toJson(b), again, en, pt) && bp::toJson(again) == bp::toJson(b), "built-in round trip");
        }
    }
    const bp::Blueprint depot = bp::builtIn(bp::Kind::Depot, 11, 9);
    CHECK(!hasCode(bp::validate(depot, blocks), "no-locker", false), "the built-in depot has lockers");
    const bp::Blueprint temple = bp::builtIn(bp::Kind::Temple, 11, 9);
    CHECK(!hasCode(bp::validate(temple, blocks), "no-temple-mark", false), "the built-in temple has its mark");
}

static int fromBlueprint(const bp::Overlay &ov)
{
    int n = 0;
    for (uint8_t m : ov.mode) n += m == bp::FromBlueprint ? 1 : 0;
    return n;
}

static void testApply()
{
    const bp::Blocks blocks = bp::kitBlocks();
    const bp::Turn turn = bp::kitTurn();
    // a one-room shop from a blueprint, every door side
    bp::Blueprint shop = room(bp::Kind::Shop, 7, 6);
    bp::setItem(shop.at(3, 1), 1, kit.counterH);
    shop.marks.push_back({bp::MarkNpc, 3, 2});
    bp::Library lib;
    lib.put(shop);
    for (char side : {'s', 'w', 'n', 'e'}) {
        ctw::Options o;
        o.kind = ctw::Kind::Shop;
        o.door = side;
        ctw::Plan p = ctw::build(12, 10, o);
        CHECK(p.ok, "the shop plan");
        const bp::Overlay ov = bp::apply(p, lib, blocks, turn);
        CHECK(ov.buildings == 1 && ov.refused == 0, std::string("shop laid, door ") + side);
        CHECK(fromBlueprint(ov) == 7 * 6, "every cell of the blueprint");
        CHECK(p.walkable > 0 && p.reached == p.walkable, "the plan is reached");
        int npc = 0;
        for (const ctw::Mark &m : p.marks) npc += m.kind == ctw::MarkNpc ? 1 : 0;
        CHECK(npc == 1, "the blueprint's mark replaces the built-in ones");
        // the door stands on the building's door side
        const ctw::Building &bd = p.buildings.front();
        CHECK(ov.at(bd.door.x, bd.door.y) == bp::FromBlueprint, "the door on the building's door");
        bool doorThere = false;
        for (int id : ov.stack(bd.door.x, bd.door.y).items) doorThere = doorThere || id == kit.doorH || id == kit.doorV;
        CHECK(doorThere, "a door item on the door");
    }
    // a blueprint larger than the lot keeps the built-in layout
    {
        ctw::Options o;
        o.kind = ctw::Kind::Shop;
        ctw::Plan p = ctw::build(12, 10, o);
        CHECK(p.ok, "the shop plan");
        bp::Library big;
        big.put(room(bp::Kind::Shop, 14, 12));
        const std::vector<ctw::Cell> before = p.cells;
        const bp::Overlay ov = bp::apply(p, big, blocks, turn);
        CHECK(ov.buildings == 0 && fromBlueprint(ov) == 0, "too large: not laid");
        CHECK(!ov.notes.empty() && ov.notes.front().find("larger than its lot") != std::string::npos, "the note says why: " + (ov.notes.empty() ? std::string() : ov.notes.front()));
        bool same = before.size() == p.cells.size();
        for (size_t i = 0; same && i < before.size(); ++i) same = before[i].role == p.cells[i].role;
        CHECK(same, "the plan stays");
    }
    // an invalid blueprint is not used
    {
        ctw::Options o;
        o.kind = ctw::Kind::Shop;
        ctw::Plan p = ctw::build(12, 10, o);
        bp::Blueprint bad = shop;
        bad.doorX = 0;
        bad.doorY = 0;
        bp::Library l;
        l.put(bad);
        const bp::Overlay ov = bp::apply(p, l, blocks, turn);
        CHECK(ov.buildings == 0 && ov.refused == 1, "invalid: refused");
        CHECK(!ov.notes.empty() && ov.notes.front().find("not used") != std::string::npos, "invalid: noted");
    }
    // a capital with every kind: depot, temple and shop of the plaza, houses and a park
    {
        bp::Library all;
        bp::Blueprint depot = room(bp::Kind::Depot, 7, 6);
        bp::setItem(depot.at(2, 1), 1, kit.locker[0]);
        bp::setItem(depot.at(4, 1), 1, kit.locker[0]);
        bp::Blueprint temple = room(bp::Kind::Temple, 7, 6);
        bp::setItem(temple.at(3, 1), 1, kit.altar);
        temple.marks.push_back({bp::MarkTemple, 3, 3});
        all.put(depot);
        all.put(temple);
        all.put(shop);
        bp::Blueprint house = room(bp::Kind::House, 5, 5);
        house.name = "Cottage";
        all.put(house);
        all.put(bp::builtIn(bp::Kind::Park, 7, 7));
        for (uint32_t seed = 1; seed <= 4; ++seed)
            for (ctw::Kind kind : {ctw::Kind::Capital, ctw::Kind::Trade, ctw::Kind::Grid, ctw::Kind::District}) {
                ctw::Options o;
                o.kind = kind;
                o.seed = seed;
                o.houses = 6;
                ctw::Plan p = ctw::build(60, 56, o);
                if (!p.ok) {
                    CHECK(false, "town plan " + p.errEn);
                    continue;
                }
                const size_t houses = p.houses.size();
                const int plazaBuildings = static_cast<int>(p.buildings.size());
                const bp::Overlay ov = bp::apply(p, all, blocks, turn, seed);
                const std::string tag = std::string(ctw::kindKey(kind)) + " seed " + std::to_string(seed);
                CHECK(p.reached == p.walkable && p.walkable > 0, "town reached " + tag);
                CHECK(ov.buildings <= plazaBuildings, "buildings " + tag);
                CHECK(p.houses.size() == houses, "house count kept " + tag);
                if (kind == ctw::Kind::Capital || kind == ctw::Kind::Trade) CHECK(ov.buildings >= 1, "plaza buildings laid " + tag);
                if (houses > 0) CHECK(ov.houses >= 1, "houses from the blueprint " + tag);
                for (const hp::Plan &h : p.houses)
                    if (h.w == 5 && h.h == 5 && h.storeys.size() == 1) {
                        CHECK(h.houseTiles.size() == 10, "house tiles: the inside and the door " + tag);
                        CHECK(h.made.name.find("Cottage") == 0, "the blueprint's name " + tag);
                        const int ex = h.x + h.entry.x, ey = h.y + h.entry.y;
                        CHECK(p.in(ex, ey) && ctw::walkable(p.role(ex, ey)), "the entry is a walkable town tile " + tag);
                    }
                CHECK(fromBlueprint(ov) > 0 || ov.houses > 0, "something laid " + tag);
                // determinism
                ctw::Plan q = ctw::build(60, 56, o);
                const bp::Overlay ov2 = bp::apply(q, all, blocks, turn, seed);
                CHECK(ov2.mode == ov.mode && ov2.buildings == ov.buildings && ov2.houses == ov.houses && ov2.parks == ov.parks, "same seed, same overlay " + tag);
            }
    }
    // a park on the grass of a district
    {
        bp::Library l;
        l.put(bp::builtIn(bp::Kind::Park, 7, 7));
        int laid = 0;
        for (uint32_t seed = 1; seed <= 6; ++seed) {
            ctw::Options o;
            o.kind = ctw::Kind::District;
            o.seed = seed;
            o.houses = 2;
            ctw::Plan p = ctw::build(48, 40, o);
            const bp::Overlay ov = bp::apply(p, l, blocks, turn, seed);
            laid += ov.parks;
            CHECK(p.reached == p.walkable, "park: town reached");
            CHECK(ov.parks <= 1, "one park");
        }
        CHECK(laid >= 1, "a park fits a district");
    }
    // an empty library changes nothing
    {
        ctw::Options o;
        ctw::Plan p = ctw::build(40, 40, o);
        const bp::Overlay ov = bp::apply(p, bp::Library(), blocks, turn);
        CHECK(fromBlueprint(ov) == 0 && ov.buildings == 0 && ov.houses == 0, "empty library");
    }
    // summary
    bp::Overlay s;
    s.buildings = 2;
    s.houses = 6;
    s.parks = 1;
    CHECK(bp::summary(s, false) == "2 buildings, 6 houses and 1 parks from blueprints", "summary en");
    CHECK(bp::summary(s, true) == "2 prédios, 6 casas e 1 parques das plantas", "summary pt");
}

int main()
{
    testLabels();
    testItems();
    testJson();
    testValidate();
    testRotate();
    testBuiltIn();
    testApply();
    std::printf("%d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
