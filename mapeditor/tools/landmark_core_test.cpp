// Test of editor/core/cinderslandmark.h (Cinders of Chaos, O957): the landmark structures of the town builder dialog.
// Build: d=$(mktemp -d); cut cindersreach.h, cinderstilecore.h, cindersjson.h and cinderslandmark.h out of their patches
// (ci.yml); g++ -std=c++17 -Wall -Wextra -Werror -I $d mapeditor/tools/landmark_core_test.cpp -o $d/t && $d/t
#include "cinderslandmark.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>
#include <vector>

namespace lm = cinders_landmark;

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

static std::string tag(lm::Shape s, int w, int h, char door, uint32_t seed)
{
    return std::string(lm::shapeKey(s)) + " " + std::to_string(w) + "x" + std::to_string(h) + " door " + door + " seed " + std::to_string(seed);
}

// a plain 4-way flood from the start: every walkable tile and every stairs tile is reached
static bool plainFlood(const lm::Plan &p)
{
    auto pass = [&](int x, int y) { return p.in(x, y) && (lm::walkable(p.at(x, y).role) || p.at(x, y).role == lm::Stairs); };
    int total = 0;
    for (const lm::Cell &c : p.cells) total += (lm::walkable(c.role) || c.role == lm::Stairs) ? 1 : 0;
    if (!pass(p.start.x, p.start.y)) return false;
    std::vector<uint8_t> seen(p.cells.size(), 0);
    std::vector<int> q{p.start.y * p.w + p.start.x};
    seen[static_cast<size_t>(q[0])] = 1;
    for (size_t k = 0; k < q.size(); ++k) {
        const int x = q[k] % p.w, y = q[k] / p.w;
        if (p.at(x, y).role == lm::Stairs) continue; // a way out, not a way through
        const int nx[4] = {x, x + 1, x, x - 1}, ny[4] = {y - 1, y, y + 1, y};
        for (int d = 0; d < 4; ++d) {
            if (!pass(nx[d], ny[d])) continue;
            const size_t i = static_cast<size_t>(ny[d]) * static_cast<size_t>(p.w) + static_cast<size_t>(nx[d]);
            if (seen[i]) continue;
            seen[i] = 1;
            q.push_back(static_cast<int>(i));
        }
    }
    return static_cast<int>(q.size()) == total;
}

// the outline is closed: a floor tile never touches the outside, even across a corner (open shapes excepted)
static int openTouches(const lm::Plan &p)
{
    int n = 0;
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            const uint8_t r = p.at(x, y).role;
            if (!(r == lm::Floor || r == lm::Accent || r == lm::Yard || r == lm::Throne)) continue;
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                    if ((dx || dy) && (!p.in(x + dx, y + dy) || p.at(x + dx, y + dy).role == lm::Keep)) ++n;
        }
    return n;
}

static void checkPlan(const lm::Plan &p, const std::string &t)
{
    CHECK(p.ok, t + ": " + p.errEn);
    if (!p.ok) return;
    CHECK(p.walkable > 0 && p.reached == p.walkable, t + " reach core");
    CHECK(plainFlood(p), t + " plain flood");
    if (p.shape != lm::Shape::Colonnade && p.shape != lm::Shape::RuinedCastle) CHECK(openTouches(p) == 0, t + " closed outline");
    // the main door is on the side asked
    const int ox = p.door == 'e' ? 1 : p.door == 'w' ? -1 : 0, oy = p.door == 's' ? 1 : p.door == 'n' ? -1 : 0;
    const int dx = p.mainDoor.x + ox, dy = p.mainDoor.y + oy;
    CHECK(!p.in(dx, dy) || p.at(dx, dy).role == lm::Keep, t + " main door faces the outside");
    const uint8_t md = p.role(p.mainDoor.x, p.mainDoor.y);
    CHECK(md == (p.shape == lm::Shape::Colonnade ? lm::Opening : lm::Door), t + " main door role");
    // every wall has a piece, torches only on straight pieces
    for (const lm::Cell &c : p.cells) {
        if (c.role == lm::Wall) CHECK(c.piece != lm::NoPiece, t + " wall piece");
        if (c.torch) CHECK(c.role == lm::Wall && (c.piece == lm::PieceH || c.piece == lm::PieceV), t + " torch on a straight piece");
    }
    // the stairs rule
    for (const lm::Exit &e : p.exits) {
        CHECK(p.role(e.stairs.x, e.stairs.y) == lm::Stairs, t + " stairs tile");
        CHECK(p.role(e.stairs.x, e.stairs.y - 1) == lm::Wall, t + " wall north of the stairs");
        const uint8_t land = p.role(e.landing.x, e.landing.y);
        CHECK(lm::walkable(land) && land != lm::Door && land != lm::Opening, t + " clear landing south");
        CHECK(e.landing.x == e.stairs.x && e.landing.y == e.stairs.y + 1 && e.arrival.y == e.stairs.y - 1 && e.above == e.stairs, t + " exit points");
        for (int d = 0; d < 4; ++d) {
            const uint8_t n = p.role(e.stairs.x + (d == 1) - (d == 3), e.stairs.y + (d == 2) - (d == 0));
            CHECK(n != lm::Door && n != lm::Opening, t + " no doorway beside the stairs");
        }
    }
    int stairs = 0;
    for (const lm::Cell &c : p.cells) stairs += c.role == lm::Stairs ? 1 : 0;
    CHECK(stairs == static_cast<int>(p.exits.size()), t + " stairs counted");
    // a door stands in a wall run with a walkable tile on each side
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            const lm::Cell &c = p.at(x, y);
            if (c.role != lm::Door) continue;
            const bool h = c.dir == 'h';
            CHECK(c.dir == 'h' || c.dir == 'v', t + " door run");
            const int ax = h ? x : x - 1, ay = h ? y - 1 : y, bx = h ? x : x + 1, by = h ? y + 1 : y;
            const bool front = p.in(ax, ay) && p.in(bx, by);
            const bool outside = !p.in(ax, ay) || !p.in(bx, by) || p.at(ax, ay).role == lm::Keep || p.at(bx, by).role == lm::Keep;
            CHECK(outside || (front && lm::walkable(p.at(ax, ay).role) && lm::walkable(p.at(bx, by).role)), t + " door between floors");
        }
    // every cell turns into a stack: nothing outside, a ground everywhere else
    const lm::Kit kit = lm::kitOf(p);
    for (int y = 0; y < p.h; ++y)
        for (int x = 0; x < p.w; ++x) {
            const lm::Stack s = lm::itemsOf(p, x, y, kit);
            if (p.at(x, y).role == lm::Keep) CHECK(s.ground == 0 && s.items.empty(), t + " keep is untouched");
            else CHECK(s.ground > 0, t + " ground");
        }
}

static bool samePlan(const lm::Plan &a, const lm::Plan &b)
{
    if (a.w != b.w || a.h != b.h || a.cells.size() != b.cells.size()) return false;
    for (size_t i = 0; i < a.cells.size(); ++i) {
        const lm::Cell &x = a.cells[i], &y = b.cells[i];
        if (x.role != y.role || x.dir != y.dir || x.piece != y.piece || x.torch != y.torch || x.under != y.under) return false;
    }
    return true;
}

static int count(const lm::Plan &p, uint8_t role)
{
    int n = 0;
    for (const lm::Cell &c : p.cells) n += c.role == role ? 1 : 0;
    return n;
}

int main()
{
    const char sides[4] = {'s', 'e', 'n', 'w'};

    // labels and keys
    {
        std::set<std::string> keys, en, pt;
        for (int s = 0; s < lm::kShapes; ++s) {
            const lm::Shape sh = static_cast<lm::Shape>(s);
            keys.insert(lm::shapeKey(sh));
            en.insert(lm::shapeLabel(sh).en);
            pt.insert(lm::shapeLabel(sh).pt);
            CHECK(std::string(lm::shapeLabel(sh).en) != lm::shapeLabel(sh).pt, std::string("pt-BR label of ") + lm::shapeKey(sh));
        }
        CHECK(keys.size() == lm::kShapes && en.size() == lm::kShapes && pt.size() == lm::kShapes, "shape keys and labels unique");
        CHECK(std::string(lm::menuLabel().en) == "Landmark structure..." && std::string(lm::menuLabel().pt) == "Estrutura marcante...", "menu label");
        std::set<std::string> tk;
        for (int t = 0; t < lm::kThemes; ++t) tk.insert(lm::theme(t).key);
        CHECK(tk.size() == lm::kThemes, "theme keys unique");
        CHECK(std::string(lm::wallSet(0).key) == "stone" && lm::wallSet(0).h == 1050 && lm::wallSet(2).v == 25200, "wall sets");
    }

    // every shape at its least size, a few sizes up, every door side, six seeds
    for (int s = 0; s < lm::kShapes; ++s) {
        const lm::Shape sh = static_cast<lm::Shape>(s);
        const auto m = lm::minSize(sh);
        const int sizes[5][2] = {{m.first, m.second}, {m.first + 1, m.second + 2}, {m.first + 6, m.second + 5}, {40, 44}, {63, 57}};
        for (const auto &sz : sizes)
            for (char door : sides)
                for (uint32_t seed = 1; seed <= 6; ++seed) {
                    lm::Options o;
                    o.shape = sh;
                    o.door = door;
                    o.seed = seed;
                    const bool across = door == 'e' || door == 'w';
                    const int w = across ? sz[1] : sz[0], h = across ? sz[0] : sz[1];
                    const lm::Plan p = lm::build(w, h, o);
                    checkPlan(p, tag(sh, w, h, door, seed));
                    CHECK(p.w == w && p.h == h, tag(sh, w, h, door, seed) + " size kept");
                }
        // one tile less is refused, in English and pt-BR
        lm::Options o;
        o.shape = sh;
        lm::Plan a = lm::build(m.first - 1, m.second, o), b = lm::build(m.first, m.second - 1, o);
        CHECK(!a.ok && !b.ok, std::string(lm::shapeKey(sh)) + " one less refused");
        CHECK(a.errEn.find("needs at least") != std::string::npos && a.errPt.find("precisa de no mínimo") != std::string::npos, "refusal words");
        o.door = 'e';
        CHECK(!lm::build(m.second, m.first - 1, o).ok && lm::build(m.second, m.first, o).ok, std::string(lm::shapeKey(sh)) + " least size turned");
        // the largest box
        o.door = 's';
        checkPlan(lm::build(lm::kMaxSide, lm::kMaxSide, o), std::string(lm::shapeKey(sh)) + " 128x128");
        const lm::Plan big = lm::build(lm::kMaxSide + 1, 40, o);
        CHECK(!big.ok && big.errEn.find("larger than") != std::string::npos, "too large refused");
        // determinism: the same seed gives the same plan
        o.seed = 77;
        CHECK(samePlan(lm::build(m.first + 9, m.second + 9, o), lm::build(m.first + 9, m.second + 9, o)), std::string(lm::shapeKey(sh)) + " same seed same plan");
        // props off: no loose pieces
        o.props = false;
        const lm::Plan bare = lm::build(m.first + 4, m.second + 4, o);
        checkPlan(bare, std::string(lm::shapeKey(sh)) + " bare");
        for (uint8_t r : {lm::Altar, lm::Statue, lm::Brazier, lm::Throne, lm::Shelf, lm::Prop})
            CHECK(count(bare, r) == 0, std::string(lm::shapeKey(sh)) + " no props when off");
    }

    // other seeds give other plans (over the shapes with seeded parts)
    {
        int differ = 0;
        for (lm::Shape sh : {lm::Shape::Cathedral, lm::Shape::Citadel, lm::Shape::Cloister, lm::Shape::Forge, lm::Shape::RuinedCastle}) {
            lm::Options a, b;
            a.shape = b.shape = sh;
            a.seed = 3;
            b.seed = 4;
            bool any = false;
            for (uint32_t s = 4; s < 12 && !any; ++s) {
                b.seed = s;
                any = !samePlan(lm::build(41, 47, a), lm::build(41, 47, b));
            }
            differ += any ? 1 : 0;
        }
        CHECK(differ >= 4, "seeds change the plans");
    }

    // shape traits (door south, a roomy box)
    auto plan = [](lm::Shape sh, int w, int h, uint32_t seed = 5) {
        lm::Options o;
        o.shape = sh;
        o.seed = seed;
        return lm::build(w, h, o);
    };
    {
        const lm::Plan p = plan(lm::Shape::Cathedral, 25, 35);
        CHECK(count(p, lm::Altar) == 1 && count(p, lm::Bench) >= 8 && count(p, lm::Accent) >= 15, "cathedral altar, benches, aisle");
        bool north = true;
        for (const lm::Cell &c : p.cells)
            if (c.role == lm::Bench && c.dir != 'n') north = false;
        CHECK(north, "cathedral benches face the altar");
        CHECK(count(p, lm::Statue) == 2, "cathedral transept statues");
        // the altar is at the back, in the column of the door
        int ay = -1, ax = -1;
        for (int y = 0; y < p.h; ++y)
            for (int x = 0; x < p.w; ++x)
                if (p.at(x, y).role == lm::Altar) {
                    ax = x;
                    ay = y;
                }
        CHECK(ax == p.mainDoor.x && ay < p.h / 4, "cathedral altar at the back of the aisle");
        // turned: the door on the east, the altar on the west
        lm::Options o;
        o.shape = lm::Shape::Cathedral;
        o.seed = 5;
        o.door = 'e';
        const lm::Plan e = lm::build(35, 25, o);
        CHECK(e.ok && e.mainDoor.x == 34, "cathedral door east");
        bool west = true;
        for (const lm::Cell &c : e.cells)
            if (c.role == lm::Bench && c.dir != 'w') west = false;
        CHECK(west, "cathedral turned: benches face west");
        CHECK(count(e, lm::Floor) + count(e, lm::Accent) + count(e, lm::Stairs) == count(p, lm::Floor) + count(p, lm::Accent) + count(p, lm::Stairs),
              "a turned plan keeps its floor");
    }
    {
        const lm::Plan p = plan(lm::Shape::Arena, 41, 31);
        CHECK(count(p, lm::Opening) >= 2 && count(p, lm::Bench) >= 20 && count(p, lm::Accent) >= 60, "arena gates, tiers, sand");
        CHECK(count(p, lm::Brazier) == 4, "arena braziers");
        int towardCentre = 0, benches = 0;
        for (int y = 0; y < p.h; ++y)
            for (int x = 0; x < p.w; ++x) {
                const lm::Cell &c = p.at(x, y);
                if (c.role != lm::Bench) continue;
                ++benches;
                const int fx = c.dir == 'e' ? 1 : c.dir == 'w' ? -1 : 0, fy = c.dir == 's' ? 1 : c.dir == 'n' ? -1 : 0;
                if ((p.w / 2 - x) * fx + (p.h / 2 - y) * fy > 0) ++towardCentre;
            }
        CHECK(towardCentre == benches, "arena benches face the sand");
    }
    for (lm::Shape sh : {lm::Shape::Citadel, lm::Shape::FrostCitadel}) {
        const lm::Plan p = plan(sh, 41, 41);
        CHECK(p.regions == 6, "citadel: bailey, four towers, keep");
        CHECK(count(p, lm::Throne) == 1 && count(p, lm::Yard) > 200, "citadel throne and bailey");
        CHECK(p.exits.size() == 4, "citadel stairs in each tower");
        CHECK(p.doors >= 6, "citadel doors: gate, towers, keep");
        for (const lm::Exit &e : p.exits) CHECK(p.at(e.stairs.x, e.stairs.y).region >= 2 && p.at(e.stairs.x, e.stairs.y).region <= 5, "citadel stairs in a tower");
    }
    CHECK(count(plan(lm::Shape::FrostCitadel, 41, 41), lm::Prop) > 0, "frost citadel ice blocks");
    {
        lm::Options o;
        o.shape = lm::Shape::RuinedCastle;
        o.ruin = 60;
        int rubble = 0, fallen = 0;
        for (uint32_t s = 1; s <= 8; ++s) {
            o.seed = s;
            const lm::Plan p = lm::build(45, 45, o);
            checkPlan(p, "ruined 45x45 seed " + std::to_string(s));
            rubble += p.rubble;
            fallen += p.regions == 5 ? 1 : 0;
        }
        CHECK(rubble > 20 && fallen == 8, "ruined castle: rubble, a fallen tower");
        o.ruin = 0;
        o.seed = 2;
        const lm::Plan whole = lm::build(45, 45, o);
        CHECK(whole.ok && whole.rubble == 0 && whole.regions == 6, "ruin 0: whole walls");
    }
    {
        const lm::Plan p = plan(lm::Shape::Cloister, 27, 27);
        CHECK(count(p, lm::Pillar) >= 8 && count(p, lm::Opening) >= 8 && count(p, lm::Pool) == 1, "cloister arcade and fountain");
        CHECK(count(p, lm::Yard) > 30, "cloister court");
    }
    {
        const lm::Plan p = plan(lm::Shape::Colonnade, 13, 31);
        CHECK(p.doors == 0 && count(p, lm::Opening) == 9 && count(p, lm::Pillar) >= 20 && count(p, lm::Statue) == 1, "colonnade avenue, arch, monument");
        CHECK(count(p, lm::Keep) == 0, "colonnade fills its box");
    }
    {
        const lm::Plan p = plan(lm::Shape::Observatory, 25, 25);
        CHECK(p.exits.size() == 1 && p.at(p.exits[0].stairs.x, p.exits[0].stairs.y).region == 2, "observatory stairs in the tower");
        CHECK(count(p, lm::Shelf) >= 5, "observatory shelves");
    }
    {
        const lm::Plan p = plan(lm::Shape::RitualHall, 27, 27);
        CHECK(p.role(13, 13) == lm::Altar, "ritual hall altar in the middle");
        CHECK(count(p, lm::Accent) >= 60 && count(p, lm::Pillar) == 8, "ritual hall star and its tips");
        CHECK(p.at(0, 0).role == lm::Keep && p.at(26, 26).role == lm::Keep, "ritual hall octagon corners");
    }
    {
        const lm::Plan p = plan(lm::Shape::Forge, 25, 21);
        CHECK(count(p, lm::Pool) >= 20 && count(p, lm::Brazier) >= 3 && p.regions == 2, "forge channel, forges, store");
        const int corner = lm::itemsOf(p, 0, 0, lm::kitOf(p)).items.front(), side = lm::itemsOf(p, 5, 0, lm::kitOf(p)).items.front();
        CHECK(corner == 25202 && side == 25201, "forge walls of dark stone");
    }
    {
        const lm::Plan p = plan(lm::Shape::DesertTemple, 25, 31);
        CHECK(p.regions == 3 && count(p, lm::Yard) > 100 && count(p, lm::Statue) >= 4 && count(p, lm::Altar) == 1, "desert court, obelisks, shrine");
    }
    {
        const lm::Plan p = plan(lm::Shape::Crypt, 25, 27);
        CHECK(p.regions >= 5 && count(p, lm::Prop) >= 6 && count(p, lm::Altar) == 1, "crypt chambers and sarcophagi");
    }

    // themes and wall sets
    {
        lm::Options o;
        o.shape = lm::Shape::Cathedral;
        o.theme = 2;
        o.wallSet = 1;
        const lm::Plan p = lm::build(21, 27, o);
        CHECK(p.ok && p.theme == 2 && p.wallSet == 1, "theme and wall set asked");
        const lm::Kit k = lm::kitOf(p);
        bool ruinWalls = true, snow = false;
        for (int y = 0; y < p.h; ++y)
            for (int x = 0; x < p.w; ++x) {
                const lm::Stack s = lm::itemsOf(p, x, y, k);
                if (p.at(x, y).role == lm::Wall && (s.items.empty() || (s.items.front() < 3361 || s.items.front() > 3365))) ruinWalls = false;
                if (p.at(x, y).role == lm::Accent && s.ground == 36443) snow = true;
            }
        CHECK(ruinWalls && snow, "the walls and accent of the asked set");
        lm::Kit custom = k;
        custom.theme.floor = 12345;
        CHECK(lm::itemsOf(p, p.start.x, p.start.y, custom).ground == 12345 || p.at(p.start.x, p.start.y).role != lm::Floor, "a kit floor swapped");
        CHECK(lm::itemsOf(p, p.mainDoor.x, p.mainDoor.y, k).items.front() == 1213, "door id");
    }

    // the summary lines
    {
        const lm::Plan p = plan(lm::Shape::Citadel, 41, 41);
        const std::string en = lm::summary(p, false), pt = lm::summary(p, true);
        CHECK(en.find("Royal citadel (Stone) 41 x 41:") == 0 && en.find("4 stairs") != std::string::npos, "summary en: " + en);
        CHECK(pt.find("Cidadela real (Pedra) 41 x 41:") == 0 && pt.find("pisos andáveis alcançados") != std::string::npos, "summary pt: " + pt);
        lm::Plan bad = plan(lm::Shape::Citadel, 10, 10);
        CHECK(lm::summary(bad, true) == bad.errPt, "summary of a refusal");
    }

    std::printf("%d checks, %d failures\n", checks, failures);
    return failures == 0 ? 0 : 1;
}
