// Test of the palette groups and item cards core of our map editor (O825, patch 0019,
// editor/core/cinderspalettecard.h). The header is cut out of the patch (see the CLAUDE.md line) and built with
// g++ -std=c++17 -I DIR.
#include "cinderspalettecard.h"

#include <cstdio>
#include <map>
#include <set>
#include <string>

using namespace cinders_palettecard;

static int failures = 0;
#define CHECK(cond)                                                                    \
    do {                                                                               \
        if (!(cond)) {                                                                 \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);       \
            ++failures;                                                                \
        }                                                                              \
    } while (0)

static bool hasKey(const std::vector<Attribute> &list, const std::string &key)
{
    for (const Attribute &a : list)
        if (a.key == key) return true;
    return false;
}

static const Property *findProperty(const std::vector<Property> &list, const std::string &key)
{
    for (const Property &p : list)
        if (p.key == key) return &p;
    return nullptr;
}

static void testKinds()
{
    CHECK(kindName(Kind::Carpet) == "Carpet");
    CHECK(kindName(Kind::Carpet, "pt") == "Tapete");
    CHECK(kindName(Kind::Doodad, "pt") == "Decoração");
    Kind k = Kind::Item;
    CHECK(kindFromName("Wall", k) && k == Kind::Wall);
    CHECK(kindFromName("paredes", k) && k == Kind::Wall);
    CHECK(kindFromName("chão", k) && k == Kind::Ground);
    CHECK(kindFromName("RAW", k) && k == Kind::Item);
    CHECK(kindFromName("doodads", k) && k == Kind::Doodad);
    CHECK(!kindFromName("monster", k));
    CHECK(allKinds().size() == 7);
    // every kind has a name in both languages and finds itself back
    for (Kind kind : allKinds()) {
        Kind back = Kind::Item;
        CHECK(kindFromName(kindName(kind), back) && back == kind);
        CHECK(kindFromName(kindName(kind, "pt"), back) && back == kind);
    }
}

static void testKindLine()
{
    CHECK(kindLine(Kind::Carpet, 4398, 4858) == "Carpet | SID 4398 / CID 4858");
    CHECK(kindLine(Kind::Item, 100, 0) == "Item | SID 100");
    CHECK(kindLine(Kind::Wall, 1026, 1050, "pt") == "Parede | SID 1026 / CID 1050");
}

static void testColours()
{
    CHECK(hexColour(paletteRgb(0)) == "#000000");
    CHECK(hexColour(paletteRgb(215)) == "#ffffff");
    CHECK(hexColour(paletteRgb(24)) == "#00cc00"); // 0*36 + 4*6 + 0: green 4 steps of 51
    CHECK(hexColour(paletteRgb(180)) == "#ff0000");
    CHECK(hexColour(paletteRgb(210)) == "#ffff00");
    CHECK(hexColour(paletteRgb(5)) == "#0000ff");
    CHECK(hexColour(paletteRgb(216)) == "#000000");
    CHECK(hexColour(paletteRgb(-1)) == "#000000");
    const Rgb c = paletteRgb(129); // 3, 3, 3
    CHECK(c.r == 153 && c.g == 153 && c.b == 153);
}

static void testAttributes()
{
    ItemFacts grass;
    grass.ground = true;
    grass.moveable = false;
    const auto a = attributes(grass);
    CHECK(hasKey(a, "walkable"));
    CHECK(!hasKey(a, "unpassable"));
    CHECK(hasKey(a, "unmovable"));
    CHECK(a.front().key == "walkable");
    CHECK(a.front().colour == "#3fb950");

    ItemFacts wall;
    wall.unpassable = true;
    wall.moveable = false;
    wall.blocksMissiles = true;
    const auto w = attributes(wall);
    CHECK(!hasKey(w, "walkable"));
    CHECK(w.size() == 3);
    CHECK(w[0].key == "unpassable" && w[1].key == "unmovable" && w[2].key == "blocksmissiles");
    CHECK(attributes(wall, "pt")[0].label == "Bloqueia passagem");

    ItemFacts coin;
    coin.pickupable = true;
    coin.stackable = true;
    const auto c = attributes(coin);
    CHECK(hasKey(c, "walkable") && hasKey(c, "pickupable") && hasKey(c, "stackable"));
    CHECK(!hasKey(c, "unmovable"));

    // tags are the attribute keys, plus minimap
    coin.hasMinimap = true;
    const auto tags = tagsOf(coin);
    CHECK(std::find(tags.begin(), tags.end(), "minimap") != tags.end());
    CHECK(std::find(tags.begin(), tags.end(), "stackable") != tags.end());
    // every tag of a full item is a toolbar tag key
    ItemFacts all;
    all.unpassable = all.blocksMissiles = all.pickupable = all.stackable = all.hangable = all.rotatable = true;
    all.moveable = false;
    all.lightLevel = 3;
    all.hasMinimap = true;
    const std::set<std::string> keys(tagKeys().begin(), tagKeys().end());
    for (const std::string &t : tagsOf(all)) CHECK(keys.count(t) == 1);
    CHECK(tagsOf(all).size() == keys.size() - 1); // walkable and unpassable never both
    for (const std::string &k : tagKeys()) CHECK(attributeLabel(k) != k || k == "minimap");
}

static void testProperties()
{
    ItemFacts f;
    CHECK(properties(f).empty()); // nothing known, nothing shown (no decay data: never on the card)
    f.hasMinimap = true;
    f.minimapIndex = 24;
    const auto p = properties(f);
    CHECK(p.size() == 1);
    CHECK(p[0].key == "minimap" && p[0].value == "24" && p[0].colour == "#00cc00");

    f.rotateIndex = 2;
    f.rotateCount = 8;
    f.rotateTo = 1235;
    const auto fp = properties(f);
    const Property *r = findProperty(fp, "rotates");
    CHECK(r && r->label == "Rotates (2/8)" && r->value == "1235");
    const auto fpt = properties(f, "pt");
    const Property *rpt = findProperty(fpt, "rotates");
    CHECK(rpt && rpt->label == "Gira (2/8)");

    ItemFacts chain;
    chain.rotateTo = 500;
    const auto cp = properties(chain);
    const Property *to = findProperty(cp, "rotates");
    CHECK(to && to->label == "Rotates to" && to->value == "500");

    ItemFacts torch;
    torch.lightLevel = 6;
    torch.lightColour = 206;
    const auto tp = properties(torch);
    const Property *l = findProperty(tp, "light");
    CHECK(l && l->value == "6 / 206" && !l->colour.empty());

    ItemFacts mud;
    mud.ground = true;
    mud.groundSpeed = 250;
    const auto mp = properties(mud);
    CHECK(findProperty(mp, "speed") != nullptr);
    mud.ground = false;
    const auto mp2 = properties(mud);
    CHECK(findProperty(mp2, "speed") == nullptr);
}

static void testRotateCycle()
{
    std::map<int, int> next{{10, 11}, {11, 12}, {12, 13}, {13, 10}, {20, 21}, {21, 0}, {30, 31}, {31, 32}, {32, 31},
                            {40, 40}};
    const auto step = [&](int id) {
        const auto it = next.find(id);
        return it == next.end() ? 0 : it->second;
    };
    CHECK(rotateCycle(10, step) == std::make_pair(1, 4));
    CHECK(rotateCycle(11, step) == std::make_pair(2, 4));
    CHECK(rotateCycle(13, step) == std::make_pair(4, 4));
    CHECK(rotateCycle(20, step) == std::make_pair(0, 0)); // a chain that ends
    CHECK(rotateCycle(30, step) == std::make_pair(0, 0)); // a loop that does not come back
    CHECK(rotateCycle(31, step) == std::make_pair(1, 2));
    CHECK(rotateCycle(40, step) == std::make_pair(0, 0)); // turns into itself
    CHECK(rotateCycle(99, step) == std::make_pair(0, 0));
    CHECK(rotateCycle(0, step) == std::make_pair(0, 0));
    // a long cycle stops at the cap
    const auto ring = [](int id) { return id >= 1000 ? 1 : id + 1; };
    CHECK(rotateCycle(1, ring, 64) == std::make_pair(0, 0));
    CHECK(rotateCycle(1, ring, 2000).second == 1000);
}

static void testThumbs()
{
    const Thumbs none = thumbs({});
    CHECK(none.shown.empty() && none.more.empty());
    const Thumbs three = thumbs({1, 2, 3});
    CHECK(three.shown.size() == 3 && three.more.empty());
    const Thumbs eight = thumbs({1, 2, 3, 4, 5, 6, 7, 8});
    CHECK(eight.shown.size() == 3 && eight.shown[2] == 3);
    CHECK(eight.more == "5+");
    CHECK(thumbs({1, 2, 3, 4}, 2).more == "2+");
}

static void testLayouts()
{
    const auto &carpet = carpetLayout();
    const char *labels[] = {"CNW", "N", "CNE", "W", "center", "E", "CSW", "S", "CSE"};
    for (int i = 0; i < 9; ++i) CHECK(carpet[static_cast<std::size_t>(i)].label == labels[i]);
    CHECK(carpet[4].key == "center");
    // carpet keys are slots of the carpet brush format
    const std::set<std::string> carpetSlots{"n", "e", "s", "w", "cnw", "cne", "cse", "csw", "dnw", "dne", "dse", "dsw", "center"};
    for (const Slot &s : carpet) CHECK(carpetSlots.count(s.key) == 1);

    // wall pieces: every slot 0-16 once, labels unique
    std::set<std::string> keys, seenLabels;
    for (const Slot &s : wallPieces()) {
        keys.insert(s.key);
        seenLabels.insert(s.label);
    }
    CHECK(keys.size() == 17 && seenLabels.size() == 17);
    for (int i = 0; i <= 16; ++i) CHECK(keys.count(std::to_string(i)) == 1);
    CHECK(wallPieces().front().label == "Pole");
    CHECK(wallPieceLabel(0) == "Pole");
    CHECK(wallPieceLabel(6) == "H");     // west and east
    CHECK(wallPieceLabel(9) == "V");     // north and south
    CHECK(wallPieceLabel(12) == "NW");   // east and south: the north-west corner
    CHECK(wallPieceLabel(3) == "SE");    // north and west
    CHECK(wallPieceLabel(17) == "");

    const std::set<std::string> tableSlots{"alone", "horizontal", "vertical", "east", "west", "north", "south"};
    CHECK(tablePieces().size() == tableSlots.size());
    for (const Slot &s : tablePieces()) CHECK(tableSlots.count(s.key) == 1);
}

static void testBadgesAndSections()
{
    CHECK(badgeFor(Kind::Item, 1, false) == Badge::None);
    CHECK(badgeFor(Kind::Ground, 3, false) == Badge::Group);
    CHECK(badgeFor(Kind::Doodad, 1, true) == Badge::Composite);
    CHECK(badgeFor(Kind::Doodad, 5, true) == Badge::Composite);
    CHECK(badgeFor(Kind::Wall, 12, false) == Badge::Group);
    CHECK(badgeFor(Kind::Ground, 3, true) == Badge::Group); // only a doodad has a composite badge
    CHECK(badgeName(Badge::Group) == "group" && badgeName(Badge::Composite) == "composite" && badgeName(Badge::None).empty());

    CHECK(rightSection(Kind::Wall, 1, false, false) == "wall");
    CHECK(rightSection(Kind::Carpet, 9, false, false) == "carpet");
    CHECK(rightSection(Kind::Table, 7, false, false) == "table");
    CHECK(rightSection(Kind::Doodad, 4, true, false) == "composite");
    CHECK(rightSection(Kind::Doodad, 4, false, false) == "variants");
    CHECK(rightSection(Kind::Doodad, 1, false, false) == "");
    CHECK(rightSection(Kind::Ground, 3, false, false) == "variants");
    CHECK(rightSection(Kind::Ground, 1, false, false) == "");
    CHECK(rightSection(Kind::Door, 1, false, true) == "door");
    CHECK(rightSection(Kind::Door, 1, false, false) == "");
    CHECK(rightSection(Kind::Item, 1, false, false) == "");
}

static Entry entry(int id, const std::string &name, Kind kind, const std::string &group, std::vector<std::string> tags = {})
{
    Entry e;
    e.serverId = id;
    e.name = name;
    e.kind = kind;
    e.groupKey = group;
    e.tags = std::move(tags);
    return e;
}

static std::vector<int> ids(const std::vector<Cell> &cells)
{
    std::vector<int> out;
    for (const Cell &c : cells) out.push_back(c.serverId);
    return out;
}

static void testArrange()
{
    const std::vector<Entry> palette{
        entry(405, "red carpet", Kind::Carpet, "carpet:red", {"walkable"}),
        entry(102, "grass", Kind::Ground, "ground:grass", {"walkable", "unmovable"}),
        entry(406, "red carpet", Kind::Carpet, "carpet:red", {"walkable"}),
        entry(103, "Grass", Kind::Ground, "ground:grass", {"walkable", "unmovable"}),
        entry(1026, "stone wall", Kind::Wall, "wall:stone", {"unpassable", "unmovable"}),
        entry(3000, "apple", Kind::Item, "", {"walkable", "pickupable"}),
        entry(1027, "stone wall", Kind::Wall, "wall:stone", {"unpassable", "unmovable"}),
        entry(3001, "Bone", Kind::Item, "", {"walkable", "pickupable"}),
        entry(102, "grass", Kind::Ground, "ground:grass", {"walkable", "unmovable"}), // twice in a palette
    };

    Options plain;
    CHECK(ids(arrange(palette, plain)) == (std::vector<int>{405, 102, 406, 103, 1026, 3000, 1027, 3001}));
    for (const Cell &c : arrange(palette, plain)) CHECK(c.members.size() == 1 && c.members[0] == c.serverId);

    Options grouped;
    grouped.grouped = true;
    const auto g = arrange(palette, grouped);
    CHECK(ids(g) == (std::vector<int>{405, 102, 1026, 3000, 3001}));
    CHECK(g[0].members == (std::vector<int>{405, 406}));
    CHECK(g[1].members == (std::vector<int>{102, 103}));
    CHECK(g[2].members == (std::vector<int>{1026, 1027}));
    CHECK(g[3].members == (std::vector<int>{3000}));

    // while searching nothing is grouped
    Options searching = grouped;
    searching.searching = true;
    CHECK(arrange(palette, searching).size() == 8);

    Options byId;
    byId.sort = "id";
    CHECK(ids(arrange(palette, byId)) == (std::vector<int>{102, 103, 405, 406, 1026, 1027, 3000, 3001}));

    Options byName;
    byName.sort = "name";
    CHECK(ids(arrange(palette, byName)) == (std::vector<int>{3000, 3001, 102, 103, 405, 406, 1026, 1027}));

    Options byKind;
    byKind.sort = "kind";
    CHECK(ids(arrange(palette, byKind)) == (std::vector<int>{3000, 3001, 102, 103, 1026, 1027, 405, 406}));

    Options byKindGrouped = byKind;
    byKindGrouped.grouped = true;
    CHECK(ids(arrange(palette, byKindGrouped)) == (std::vector<int>{3000, 3001, 102, 1026, 405}));

    Options walls;
    walls.kind = "wall";
    CHECK(ids(arrange(palette, walls)) == (std::vector<int>{1026, 1027}));
    walls.kind = "Parede";
    CHECK(ids(arrange(palette, walls)) == (std::vector<int>{1026, 1027}));
    walls.kind = "nothing";
    CHECK(arrange(palette, walls).empty());

    Options pickup;
    pickup.tag = "pickupable";
    CHECK(ids(arrange(palette, pickup)) == (std::vector<int>{3000, 3001}));
    Options unpassable;
    unpassable.tag = "Unpassable";
    unpassable.grouped = true;
    const auto u = arrange(palette, unpassable);
    CHECK(u.size() == 1 && u[0].members.size() == 2);

    // an empty palette and bad ids
    CHECK(arrange({}, grouped).empty());
    CHECK(arrange({entry(0, "x", Kind::Item, "")}, plain).empty());
}

int main()
{
    testKinds();
    testKindLine();
    testColours();
    testAttributes();
    testProperties();
    testRotateCycle();
    testThumbs();
    testLayouts();
    testBadgesAndSections();
    testArrange();
    if (failures) {
        std::fprintf(stderr, "%d failures\n", failures);
        return 1;
    }
    std::printf("palette card core: all checks passed\n");
    return 0;
}
