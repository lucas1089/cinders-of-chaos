// Test of the town readiness check of the map editor: cinderstowncheck.h (with cindersjson.h and cinderstilecore.h
// of 0040). A synthetic world of three floors: a ready town, a town with every kind of fault (NPC by a door, a house
// entry inside the house, travel to nowhere and to itself, an empty sign, an NPC upstairs behind a floor change), a
// town on an island, a depot on a wall, a far and a closed depot, a 1-wide town, bad input, the walk's tile limit and
// a 512 x 512 open floor under a time budget. Run from the repository root.

#include "cinderstowncheck.h"

#include <chrono>
#include <cstdio>
#include <map>
#include <string>

// the speed budget (1 s) holds for an optimized build; an unoptimized or sanitized build gets a loose bound
#if defined(__SANITIZE_ADDRESS__) || !defined(__OPTIMIZE__)
static const double kBudget = 15.0;
#else
static const double kBudget = 1.0;
#endif

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace TC = cinders_towncheck;

// a fake map: floors 0-15 of W x W cells
struct World {
    struct Cell {
        bool walk = false, door = false, fc = false;
        int house = 0;
        bool link = false;
        TC::Pos to;
    };
    int W;
    std::map<int, std::vector<Cell>> floors;
    explicit World(int w) : W(w) {}
    Cell *at(int x, int y, int z)
    {
        if (x < 0 || y < 0 || x >= W || y >= W) return nullptr;
        auto &f = floors[z];
        if (f.empty()) f.resize(size_t(W) * size_t(W));
        return &f[size_t(y) * size_t(W) + size_t(x)];
    }
    void rect(int x0, int y0, int x1, int y1, int z, bool walk)
    {
        for (int y = y0; y <= y1; ++y)
            for (int x = x0; x <= x1; ++x) at(x, y, z)->walk = walk;
    }
    TC::MapView view()
    {
        TC::MapView v;
        v.walkable = [this](int x, int y, int z) { Cell *c = at(x, y, z); return c && c->walk; };
        v.house = [this](int x, int y, int z) { Cell *c = at(x, y, z); return c ? c->house : 0; };
        v.door = [this](int x, int y, int z) { Cell *c = at(x, y, z); return c && c->door; };
        v.floorChange = [this](int x, int y, int z) { Cell *c = at(x, y, z); return c && c->fc; };
        v.floorLink = [this](int x, int y, int z, TC::Pos &to) {
            Cell *c = at(x, y, z);
            if (!c || !c->link) return false;
            to = c->to;
            return true;
        };
        return v;
    }
};

static TC::Pos P(int x, int y, int z) { return TC::Pos{x, y, z}; }

static World makeWorld()
{
    World w(100);
    // floor 7: Cinderhold 0-59, a wall at x 60 with a gap at y 30, the hunt beyond
    w.rect(0, 0, 59, 59, 7, true);
    w.rect(61, 0, 99, 99, 7, true);
    w.at(60, 30, 7)->walk = true;
    // a door by Bram
    w.at(12, 10, 7)->door = true;
    // house 5: 40-44 x 40-44, its door (42, 40) is a house tile
    for (int y = 40; y <= 44; ++y)
        for (int x = 40; x <= 44; ++x) w.at(x, y, 7)->house = 5;
    // stairs at (50, 50, 7) to (50, 50, 6); floor 6 open 45-55
    w.at(50, 50, 7)->fc = true;
    w.at(50, 50, 7)->link = true;
    w.at(50, 50, 7)->to = P(50, 50, 6);
    w.rect(45, 45, 55, 55, 6, true);
    // floor 5: Emberfall, an island 80-99, the temple tile in house 9
    w.rect(80, 80, 99, 99, 5, true);
    w.at(90, 90, 5)->house = 9;
    // floor 4: Ashgate 0-30 with a closed room 20-24 x 20-24 (walls round it)
    w.rect(0, 0, 30, 30, 4, true);
    for (int i = 19; i <= 25; ++i) {
        w.at(i, 19, 4)->walk = false;
        w.at(i, 25, 4)->walk = false;
        w.at(19, i, 4)->walk = false;
        w.at(25, i, 4)->walk = false;
    }
    return w;
}

static std::vector<TC::Town> makeTowns()
{
    TC::Town c;
    c.name = "Cinderhold";
    c.temple = P(20, 20, 7);
    c.depots = {P(25, 20, 7)};
    c.npcs = {{"Marla", P(30, 30, 7), 2}, {"Bram", P(10, 10, 7), 3}, {"Upper", P(52, 52, 6), 1}};
    c.houses = {{"Ash Row 1", P(42, 39, 7)}, {"Ash Row 2", P(43, 42, 7)}};
    TC::Travel t1;
    t1.destination = "Emberfall";
    t1.hasPos = true;
    t1.pos = P(5, 50, 7);
    TC::Travel t2;
    t2.destination = "Nowhere";
    t2.kind = TC::TravelKind::Carpet;
    TC::Travel t3;
    t3.destination = "Cinderhold";
    c.travels = {t1, t2, t3};
    c.signs = {{P(21, 21, 7), "Welcome"}, {P(22, 21, 7), "  "}};

    TC::Town e;
    e.name = "Emberfall";
    e.temple = P(90, 90, 5);

    TC::Town a;
    a.name = "Ashgate";
    a.temple = P(10, 10, 4);
    a.depots = {P(12, 10, 4)};
    a.npcs = {{"Odo", P(5, 5, 4), 2}};
    return {c, e, a};
}

static std::vector<TC::Area> hunts() { return {{"Gloomwood", P(61, 0, 7), P(99, 99, 7)}, {"Ash Flats", P(28, 0, 4), P(30, 30, 4)}}; }

static void testEmpty()
{
    World w(10);
    const TC::Report r = TC::check({}, {}, w.view());
    CHECK(r.findings.empty() && r.towns.empty() && r.notes.empty(), "no town");
    const TC::Report n = TC::check(makeTowns(), hunts(), TC::MapView{});
    CHECK(n.notes.size() == 1 && n.towns.size() == 3 && n.towns[0].score == 0, "no walkable callback");
}

static void testWorld()
{
    World w = makeWorld();
    const TC::Report r = TC::check(makeTowns(), hunts(), w.view());
    CHECK(r.towns.size() == 3, "three towns");

    // Cinderhold
    const TC::TownScore &c = r.towns[0];
    CHECK(c.nearestDepot == 5 && c.huntExit, "depot 5 steps, the hunt through the gap");
    CHECK(r.count("NPC_UNREACHABLE") == 0, "Upper is reached by the stairs");
    const TC::Finding *wander = r.first("NPC_WANDER", 0);
    CHECK(wander && wander->at == P(12, 10, 7), "Bram can walk onto the door");
    CHECK(wander && wander->en == "Cinderhold: Bram can walk onto the door at 12,10,7 (radius 3)", "wander text: " + (wander ? wander->en : ""));
    CHECK(wander && wander->pt == "Cinderhold: Bram pode andar até a porta em 12,10,7 (raio 3)", "wander pt");
    CHECK(r.count("NPC_WANDER") == 1, "only Bram: the stairs are on another floor than Upper");
    CHECK(r.first("HOUSE_ENTRY_INSIDE", 0) && r.first("HOUSE_ENTRY_INSIDE", 0)->at == P(43, 42, 7), "an entry inside the house");
    CHECK(!r.first("HOUSE_ENTRY_UNREACHABLE", 0), "the other entry is reached");
    const TC::Finding *unk = r.first("TRAVEL_UNKNOWN", 0);
    CHECK(unk && unk->en == "Cinderhold: the carpet goes to \"Nowhere\", a town that does not exist", "unknown travel text");
    CHECK(unk && unk->pt == "Cinderhold: o tapete vai para \"Nowhere\", uma cidade que não existe", "unknown travel pt");
    CHECK(r.first("TRAVEL_SELF", 0) && r.first("TRAVEL_SELF", 0)->pt == "Cinderhold: o barco vai para a própria cidade", "travel to itself");
    CHECK(!r.first("TRAVEL_UNREACHABLE", 0), "the dock is reached");
    CHECK(r.first("SIGN_EMPTY", 0) && r.count("SIGN_EMPTY") == 1, "one empty sign");
    CHECK(c.errors == 2 && c.warnings == 2 && c.infos == 1, "Cinderhold counts: " + std::to_string(c.errors) + " " + std::to_string(c.warnings) + " "
                                                               + std::to_string(c.infos));
    CHECK(c.score == 100 - 50 - 16 - 2 && std::string(c.grade.en) == "Not ready", "Cinderhold score " + std::to_string(c.score));

    // Emberfall: temple in a house, no depot, no hunt exit
    const TC::TownScore &e = r.towns[1];
    CHECK(r.first("TEMPLE_IN_HOUSE", 1) && r.first("NO_DEPOT", 1) && r.first("NO_HUNT_EXIT", 1), "Emberfall faults");
    CHECK(e.score == 100 - 25 - 16 && std::string(e.grade.pt) == "Não está pronta", "Emberfall score " + std::to_string(e.score));

    // Ashgate: ready
    const TC::TownScore &a = r.towns[2];
    CHECK(a.score == 100 && a.errors == 0 && a.warnings == 0 && std::string(a.grade.pt) == "Pronta", "Ashgate ready: " + std::to_string(a.score));

    // order: by town, then severity
    bool sorted = true;
    for (size_t i = 1; i < r.findings.size(); ++i)
        if (r.findings[i].town < r.findings[i - 1].town ||
            (r.findings[i].town == r.findings[i - 1].town && int(r.findings[i].severity) < int(r.findings[i - 1].severity)))
            sorted = false;
    CHECK(sorted, "sorted by town and severity");
    const std::string t = r.text();
    CHECK(t.find("Ashgate: 100 (Ready), 0 errors, 0 warnings\n") != std::string::npos, "text line: " + t);
    CHECK(r.text(true).find("Ashgate: 100 (Pronta), 0 erros, 0 avisos\n") != std::string::npos, "text pt");
    CHECK(TC::check(makeTowns(), hunts(), w.view()).text() == t, "deterministic");
}

static void testStairsAndDepots()
{
    World w = makeWorld();
    TC::MapView v = w.view();
    v.floorLink = nullptr;
    const TC::Report r = TC::check(makeTowns(), hunts(), v);
    const TC::Finding *up = r.first("NPC_UNREACHABLE", 0);
    CHECK(up && up->at == P(52, 52, 6), "without floor links Upper is out of reach");

    // a depot far away, a depot in the closed room, a locker on a wall
    std::vector<TC::Town> ts = makeTowns();
    TC::Town &a = ts[2];
    a.depots = {P(22, 22, 4), P(30, 30, 4)};
    TC::Options o;
    o.depotSteps = 10;
    const TC::Report r2 = TC::check(ts, hunts(), w.view(), o);
    CHECK(r2.first("DEPOT_UNREACHABLE", 2) && r2.first("DEPOT_UNREACHABLE", 2)->at == P(22, 22, 4), "the closed depot");
    const TC::Finding *far = r2.first("DEPOT_FAR", 2);
    CHECK(far && r2.towns[2].nearestDepot >= 20, "the far depot, round the closed room: " + std::to_string(r2.towns[2].nearestDepot));
    CHECK(far && far->pt.find("passos do templo (mais de 10)") != std::string::npos, "far text pt");
    a.depots = {P(22, 22, 4)};
    const TC::Report r3 = TC::check(ts, hunts(), w.view());
    CHECK(r3.first("DEPOT_NONE_REACHABLE", 2) && r3.towns[2].nearestDepot == -1, "no depot reached is an error");
    // a locker on the wall at (19, 22): the tile beside it is reached
    a.depots = {P(19, 22, 4)};
    const TC::Report r4 = TC::check(ts, hunts(), w.view());
    CHECK(!r4.first("DEPOT_UNREACHABLE", 2) && r4.towns[2].nearestDepot == 12, "a locker beside a reached tile: " + std::to_string(r4.towns[2].nearestDepot));
    // the NPC in the closed room, a temple on a wall
    ts = makeTowns();
    ts[2].npcs.push_back({"Shut", P(22, 22, 4), 1});
    ts[2].temple = P(5, 20, 4);
    World w5 = makeWorld();
    w5.at(5, 20, 4)->walk = false;
    const TC::Report r5 = TC::check(ts, hunts(), w5.view());
    CHECK(r5.first("NPC_UNREACHABLE", 2) && r5.first("TEMPLE_NOT_WALKABLE", 2), "a shut NPC and a temple on a wall");
}

static void testBadInputAndOneWide()
{
    World w(60);
    w.rect(0, 0, 0, 49, 7, true); // a 1-wide street
    TC::Town t;
    t.temple = P(0, 0, 7);
    t.depots = {P(0, 3, 7)};
    t.npcs = {{"", P(0, 40, 7), -2}};
    t.signs = {{P(5, 45, 7), "Far"}};
    TC::Town dup = t;
    const TC::Report r = TC::check({t, dup}, {}, w.view());
    CHECK(r.towns[0].name == "town 0" && r.towns[1].name == "town 1", "names given");
    // notes: no hunts, two unnamed towns, a radius below 0 in each
    CHECK(r.notes.size() == 5, "notes: " + std::to_string(r.notes.size()));
    CHECK(r.towns[0].nearestDepot == 3 && r.towns[0].reachedTiles == 50, "the street is walked");
    CHECK(r.first("SIGN_UNREACHABLE", 0), "a sign 5 tiles off the street");
    CHECK(!r.first("NPC_UNREACHABLE", 0), "the NPC at the far end is reached");
    // the walk's limits
    TC::Options o;
    o.maxTiles = 10;
    const TC::Report rl = TC::check({t}, {}, w.view(), o);
    bool cutNote = false;
    for (const std::string &n : rl.notes) cutNote = cutNote || n.find("the walk stopped at 10 tiles") != std::string::npos;
    CHECK(rl.towns[0].reachedTiles == 10 && cutNote, "tile limit");
    TC::Options s;
    s.searchSteps = 20;
    const TC::Report rs = TC::check({t}, {}, w.view(), s);
    CHECK(rs.first("NPC_UNREACHABLE", 0) && rs.towns[0].reachedTiles == 21, "step limit");
}

static void testBig()
{
    World w(512);
    w.rect(0, 0, 511, 511, 7, true);
    TC::Town t;
    t.name = "Wide";
    t.temple = P(256, 256, 7);
    t.depots = {P(260, 256, 7)};
    for (int i = 0; i < 50; ++i) t.npcs.push_back({"N" + std::to_string(i), P(10 * i, 500, 7), 2});
    for (int i = 0; i < 200; ++i) t.houses.push_back({"H", P(i * 2, 5, 7)});
    const auto t0 = std::chrono::steady_clock::now();
    const TC::Report r = TC::check({t}, {{"Edge", P(0, 0, 7), P(3, 3, 7)}}, w.view());
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("512 x 512 town walk: %.3f s, %ld tiles, score %d\n", secs, r.towns[0].reachedTiles, r.towns[0].score);
    CHECK(secs < kBudget, "under the time budget: " + std::to_string(secs) + " s");
    CHECK(r.towns[0].reachedTiles == 512L * 512L && r.towns[0].huntExit && r.towns[0].score == 100, "the whole floor walked");
}

int main()
{
    testEmpty();
    testWorld();
    testStairsAndDepots();
    testBadInputAndOneWide();
    testBig();
    CHECK(std::string(TC::panelTitle().pt) == "Prontidão da cidade...", "panel title");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("towncheck core: all checks passed\n");
    return 0;
}
