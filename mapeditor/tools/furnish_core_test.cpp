// Test of the room furnishing core of the map editor (O837): cindersfurnish.h, cut from
// mapeditor/patches/0045-room-furnish-core.patch (with cindersjson.h and cinderstilecore.h of 0040).
// Run from the repository root: it reads the area planner's kits, server/tools/areaplan/decor_kits.json.

#include "cindersfurnish.h"
#include "cindersjson.h"

#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

namespace J = cinders_json;
namespace F = cinders_furnish;

// one decoration piece per tile, nothing on a door, no blocking piece on the door path, every walkable tile reached
static std::string rules(const F::Room &room, const F::Kits &kits, const F::Result &r)
{
    std::set<std::pair<int, int>> seen;
    for (const auto &p : r.placed) {
        if (!seen.insert({p.x, p.y}).second) return "two pieces on one tile";
        if (room.at(p.x, p.y) == F::Door) return "a piece on a door";
        if (p.block && r.reserved[size_t(p.y * room.w + p.x)]) return "a blocking piece on the door path";
        const F::Group &g = kits.groups.at(p.group);
        if (std::find(g.ids.begin(), g.ids.end(), p.id) == g.ids.end()) return "an id not of its group";
        if (g.size >= 2 && (room.at(p.x - 1, p.y) == F::Door || room.at(p.x, p.y - 1) == F::Door || room.at(p.x - 1, p.y - 1) == F::Door))
            return "a big picture over a door";
        if (room.at(p.x, p.y) == F::Wall && p.role != "wall decor" && p.role != "wall lights") return "a floor piece on a wall";
        if (room.busy[size_t(p.y * room.w + p.x)]) return "a piece on a busy tile";
    }
    if (r.reachable != r.walkable) return "cut off: " + std::to_string(r.walkable - r.reachable) + " tiles";
    return "";
}

int main()
{
    J::Value root;
    std::string err;
    F::Kits kits;
    CHECK(J::parse(readFile("server/tools/areaplan/decor_kits.json"), root, &err) && kits.fromJson(root, &err),
          "the planner's kits load");
    CHECK(kits.kits.count("crypt") && kits.kits.count("vault") && kits.kits.count("cave"), "crypt, vault and cave kits");
    CHECK(kits.kits.at("lava").rates.at("wall_side") == 2.0, "kit rates are read");

    // ---- a crypt 16 x 12 with a door south and one east
    F::Room room = F::Room::box(16, 12);
    room.set(7, 11, F::Door);
    room.set(15, 5, F::Door);
    room.busy[size_t(3 * 16 + 3)] = true; // the mapper's own chest
    F::Options o;
    o.seed = 5;
    const F::Result r = F::furnish(room, kits, "crypt", o);
    CHECK(r.error.empty() && r.placed.size() > 10, "a crypt is furnished: " + std::to_string(r.placed.size()) + " pieces");
    const std::string bad = rules(room, kits, r);
    CHECK(bad.empty(), "the rules hold: " + bad);
    CHECK(r.counts.count("wall decor") || r.counts.count("wall lights"), "pieces hung on the walls");
    CHECK(r.counts.count("wall props") && r.counts.count("floor detail"), "props against the walls and floor detail");
    CHECK(r.reserved[size_t(10 * 16 + 7)] && r.reserved[size_t(5 * 16 + 14)] && r.reserved[size_t(5 * 16 + 10)],
          "the walk between the doors is reserved");
    const F::Result r2 = F::furnish(room, kits, "crypt", o);
    bool same = r2.placed.size() == r.placed.size();
    for (size_t i = 0; same && i < r.placed.size(); ++i) same = r.placed[i].x == r2.placed[i].x && r.placed[i].id == r2.placed[i].id;
    CHECK(same, "the same seed gives the same room");
    F::Options o2 = o;
    o2.seed = 6;
    const F::Result r3 = F::furnish(room, kits, "crypt", o2);
    bool differ = r3.placed.size() != r.placed.size();
    for (size_t i = 0; !differ && i < r.placed.size(); ++i) differ = r.placed[i].x != r3.placed[i].x || r.placed[i].id != r3.placed[i].id;
    CHECK(differ, "another seed gives another room");

    // hung pieces only on a wall with the room south (horizontal) or east (vertical) of it, never on a corner
    for (const auto &p : r.placed)
        if (room.at(p.x, p.y) == F::Wall) {
            const bool h = room.at(p.x, p.y + 1) == F::Floor, v = room.at(p.x + 1, p.y) == F::Floor;
            CHECK(h || v, "a hung piece faces the room");
            CHECK(!(p.x == 0 && p.y == 0), "no hung piece on a corner");
        }

    // ---- density: more at 2.0 than at 0.5, the rules hold for every theme and many seeds
    long low = 0, high = 0;
    int checked = 0;
    for (const std::string &theme : kits.names())
        for (uint32_t s = 1; s <= 8; ++s) {
            F::Options a;
            a.seed = s;
            a.density = 0.5;
            F::Options b = a;
            b.density = 2.0;
            const F::Result ra = F::furnish(room, kits, theme, a), rb = F::furnish(room, kits, theme, b);
            low += long(ra.placed.size());
            high += long(rb.placed.size());
            const std::string ea = rules(room, kits, ra), eb = rules(room, kits, rb);
            CHECK(ea.empty() && eb.empty(), theme + " seed " + std::to_string(s) + ": " + ea + eb);
            ++checked;
        }
    CHECK(checked == 72 && high > low * 2, "density 2.0 lays more than twice density 0.5: " + std::to_string(low) + " / " + std::to_string(high));

    // ---- a narrow L room: a corridor one tile wide never gets a blocking piece that would cut it
    {
        F::Room l(12, 12);
        for (int y = 0; y < 12; ++y)
            for (int x = 0; x < 12; ++x) l.set(x, y, F::Wall);
        for (int y = 1; y < 11; ++y) l.set(1, y, F::Floor);        // a 1-wide corridor down
        for (int y = 6; y < 11; ++y)
            for (int x = 2; x < 11; ++x) l.set(x, y, F::Floor);    // a room at its foot
        l.set(1, 0, F::Door);
        for (uint32_t s = 1; s <= 20; ++s) {
            F::Options a;
            a.seed = s;
            a.density = 2.5;
            const F::Result rl = F::furnish(l, kits, "cave", a);
            const std::string e = rules(l, kits, rl);
            CHECK(e.empty(), "L room seed " + std::to_string(s) + ": " + e);
            for (const auto &p : rl.placed) CHECK(!(p.block && p.x == 1 && p.y < 6), "nothing blocks the corridor");
        }
    }

    // ---- a lone door: its walk to the middle is reserved
    {
        F::Room one = F::Room::box(11, 9);
        one.set(0, 4, F::Door);
        const F::Result ro = F::furnish(one, kits, "vault", o);
        CHECK(rules(one, kits, ro).empty() && ro.reserved[size_t(4 * 11 + 1)] && ro.reserved[size_t(4 * 11 + 5)],
              "a lone door's walk to the middle is reserved");
    }

    // ---- light 0: no light pieces
    {
        F::Options dark = o;
        dark.light = 0;
        const F::Result rd = F::furnish(room, kits, "crypt", dark);
        CHECK(!rd.counts.count("wall lights") && !rd.counts.count("light props") && !rd.counts.count("small lights"),
              "light 0 lays no light piece");
    }

    // ---- refusals and words
    CHECK(!F::furnish(room, kits, "castle", o).error.empty(), "an unknown theme is refused");
    F::Options wild = o;
    wild.density = 9;
    CHECK(!F::furnish(room, kits, "crypt", wild).error.empty(), "a density out of range is refused");
    CHECK(!F::furnish(F::Room(), kits, "crypt", o).error.empty(), "an empty room is refused");
    CHECK(std::string(F::menuLabel().pt) == "Mobiliar sala por tema..." && std::string(F::themeLabel("crypt").pt) == "Cripta" &&
              std::string(F::roleLabel("corners").pt) == "Cantos",
          "pt-BR words");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("furnish core: all checks passed (%zu pieces in the crypt)\n", r.placed.size());
    return 0;
}
