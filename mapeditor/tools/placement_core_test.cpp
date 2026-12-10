// Test of the doodad placement profiles and the multi-pick mix of the map editor: cindersplacement.h (with
// cindersjson.h and cinderstilecore.h). Synthetic windows only.

#include "cindersplacement.h"

#include <cmath>
#include <cstdio>
#include <map>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace P = cinders_placement;

constexpr int TREE = 2700, BUSH = 2767, STONE = 1770, REED = 2771;

// a window of w x h at (100, 200); rock on the west `rock` columns, water on the east `water` columns
static P::Env window(int w, int h, int rock, int water)
{
    P::Env e;
    e.x0 = 100;
    e.y0 = 200;
    e.w = w;
    e.h = h;
    e.terrain.assign(static_cast<size_t>(w * h), 0);
    e.blocked.assign(static_cast<size_t>(w * h), 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            if (x < rock) e.terrain[static_cast<size_t>(y * w + x)] = static_cast<uint8_t>(P::Terrain::Mountain);
            if (x >= w - water) e.terrain[static_cast<size_t>(y * w + x)] = static_cast<uint8_t>(P::Terrain::Water);
        }
    return e;
}

static std::vector<P::Pos> all(const P::Env &e)
{
    std::vector<P::Pos> out;
    for (int y = 0; y < e.h; ++y)
        for (int x = 0; x < e.w; ++x) out.push_back({e.x0 + x, e.y0 + y});
    return out;
}

static P::Pick pick(int id, double density, int cluster = 1)
{
    P::Pick p;
    p.id = id;
    p.profile.density = density;
    p.profile.cluster = cluster;
    return p;
}

int main()
{
    // JSON round trip, defaults, clamping and bad keys
    {
        P::Profiles ps;
        P::Profile a;
        a.density = 0.35;
        a.cluster = 5;
        a.noiseScale = 12;
        a.noiseAmount = 0.6;
        a.anchor = P::Anchor::Mountain;
        a.anchorReach = 2;
        a.rotation = P::Rotation::Auto;
        a.spacing = 2;
        a.weight = 3;
        ps[TREE] = a;
        ps[BUSH] = P::Profile();
        const std::string text = P::toJson(ps);
        P::Profiles back;
        std::string err;
        CHECK(P::fromJson(text, back, &err), "round trip parses: " + err);
        CHECK(back.size() == 2 && back[TREE] == a && back[BUSH] == P::Profile(), "round trip keeps every field");
        CHECK(P::fromJson("", back) && back.empty(), "empty text: no profile");
        CHECK(!P::fromJson("[1,2]", back), "an array refused");
        CHECK(!P::fromJson("{bad", back), "broken JSON refused");
        CHECK(P::fromJson("{\"2700\": {\"density\": 7, \"cluster\": 99, \"turn\": -1, \"anchor\": \"lava\"}, \"tree\": {}, "
                          "\"70000\": {}, \"12\": 5}",
                          back),
              "odd values read");
        CHECK(back.size() == 1 && back.count(TREE), "only server id keys with objects");
        CHECK(back[TREE].density == 1.0 && back[TREE].cluster == P::kMaxCluster && back[TREE].turn == 3 &&
                  back[TREE].anchor == P::Anchor::None && back[TREE].noiseScale == 6.0,
              "clamped, unknown anchor = none, missing = default");
    }
    // terrain words
    CHECK(P::terrainOfName("cinders mountain") == P::Terrain::Mountain, "mountain");
    CHECK(P::terrainOfName("sea water") == P::Terrain::Water, "water");
    CHECK(P::terrainOfName("grass") == P::Terrain::Other, "other");

    // density: about the share asked of an open field
    {
        const P::Env e = window(40, 40, 0, 0);
        const P::Plan p = P::place(all(e), {pick(TREE, 0.2)}, e, 7);
        CHECK(p.ok() && p.eligible == 1600, "all tiles eligible");
        const double share = static_cast<double>(p.placed.size()) / 1600.0;
        CHECK(share > 0.10 && share < 0.25, "density about 0.2 (spacing 1 keeps every tile)");
        CHECK(P::place(all(e), {pick(TREE, 0.2)}, e, 7).placed.size() == p.placed.size(), "deterministic");
        const P::Plan dense = P::place(all(e), {pick(TREE, 0.6)}, e, 7);
        CHECK(dense.placed.size() > p.placed.size(), "more density, more items");
    }
    // clusters: the same count roughly, but in clumps (more neighbours each)
    {
        const P::Env e = window(48, 48, 0, 0);
        auto neighbours = [](const P::Plan &p) {
            std::map<std::pair<int, int>, int> at;
            for (const P::Placed &q : p.placed) at[{q.at.x, q.at.y}] = 1;
            double sum = 0;
            for (const P::Placed &q : p.placed)
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx)
                        if ((dx || dy) && at.count({q.at.x + dx, q.at.y + dy})) sum += 1;
            return p.placed.empty() ? 0.0 : sum / p.placed.size();
        };
        P::Pick lone = pick(BUSH, 0.15, 1), grove = pick(BUSH, 0.15, 8);
        lone.profile.spacing = 0;
        grove.profile.spacing = 0;
        const P::Plan a = P::place(all(e), {lone}, e, 3), b = P::place(all(e), {grove}, e, 3);
        CHECK(b.placed.size() > a.placed.size() / 2 && b.placed.size() < a.placed.size() * 2, "cluster keeps the density");
        CHECK(neighbours(b) > neighbours(a) * 2, "cluster: items gather");
        CHECK(b.centres < a.centres, "cluster: fewer starts");
    }
    // noise: patches - with full noise the items crowd into the high half of the field
    {
        const P::Env e = window(64, 64, 0, 0);
        P::Pick n = pick(TREE, 0.3);
        n.profile.noiseAmount = 1.0;
        n.profile.noiseScale = 10;
        const P::Plan p = P::place(all(e), {n}, e, 21);
        int high = 0;
        for (const P::Placed &q : p.placed) {
            const double f = cinders_tile::fractal(21, 0x4e4f4953u + TREE, q.at.x, q.at.y, 10);
            high += f > 0.5 ? 1 : 0;
        }
        CHECK(!p.placed.empty() && high > static_cast<int>(p.placed.size()) * 3 / 4, "noise: most items in the high patches");
    }
    // anchors
    {
        const P::Env e = window(30, 20, 4, 4); // rock x 0-3, water x 26-29
        P::Pick m = pick(STONE, 0.5);
        m.profile.anchor = P::Anchor::Mountain;
        m.profile.anchorReach = 2;
        const P::Plan pm = P::place(all(e), {m}, e, 5);
        CHECK(!pm.placed.empty(), "mountain anchor: items placed");
        for (const P::Placed &q : pm.placed) CHECK(q.at.x - e.x0 >= 4 && q.at.x - e.x0 <= 5, "near the rock only, never on it");
        CHECK(pm.refusedAnchor > 0, "far tiles refused by the anchor");
        P::Pick w = pick(REED, 0.5);
        w.profile.anchor = P::Anchor::Water;
        w.profile.anchorReach = 1;
        for (const P::Placed &q : P::place(all(e), {w}, e, 5).placed) CHECK(q.at.x - e.x0 == 25, "reeds on the shore");
        P::Pick o = pick(TREE, 0.5);
        o.profile.anchor = P::Anchor::Open;
        o.profile.anchorReach = 3;
        for (const P::Placed &q : P::place(all(e), {o}, e, 5).placed) {
            const int lx = q.at.x - e.x0;
            CHECK(lx >= 7 && lx <= 22, "open ground: away from rock and water");
        }
    }
    // rotation: fixed, auto uses all four turns, facing away from the rock
    {
        const P::Env e = window(30, 30, 3, 0);
        P::Pick f = pick(TREE, 0.4);
        f.profile.turn = 2;
        for (const P::Placed &q : P::place(all(e), {f}, e, 1).placed) CHECK(q.turn == 2, "fixed turn");
        P::Pick a = pick(TREE, 0.4);
        a.profile.rotation = P::Rotation::Auto;
        int seen[4] = {0, 0, 0, 0};
        for (const P::Placed &q : P::place(all(e), {a}, e, 1).placed) ++seen[q.turn & 3];
        CHECK(seen[0] && seen[1] && seen[2] && seen[3], "auto: 0, 90, 180 and 270 all used");
        P::Pick fa = pick(STONE, 0.6);
        fa.profile.anchor = P::Anchor::Mountain;
        fa.profile.anchorReach = 2;
        fa.profile.rotation = P::Rotation::Facing;
        const P::Plan pf = P::place(all(e), {fa}, e, 1);
        CHECK(!pf.placed.empty(), "facing: placed");
        for (const P::Placed &q : pf.placed) CHECK(q.turn == 1, "facing east, away from the rock on the west");
    }
    // spacing and blocked tiles, occupied tiles
    {
        P::Env e = window(30, 30, 0, 0);
        for (int y = 0; y < 30; ++y) e.blocked[static_cast<size_t>(y * 30 + 15)] = 1;
        e.occupied.assign(900, 0);
        e.occupied[static_cast<size_t>(5 * 30 + 5)] = 1;
        P::Pick s = pick(TREE, 1.0);
        s.profile.spacing = 3;
        const P::Plan p = P::place(all(e), {s}, e, 8);
        CHECK(p.refusedSpacing > 0, "spacing refuses some");
        for (size_t i = 0; i < p.placed.size(); ++i) {
            CHECK(p.placed[i].at.x - e.x0 != 15, "a blocked column takes nothing");
            const int ox = p.placed[i].at.x - (e.x0 + 5), oy = p.placed[i].at.y - (e.y0 + 5);
            CHECK(ox * ox + oy * oy >= 9, "spacing kept from the item already standing");
            for (size_t j = i + 1; j < p.placed.size(); ++j) {
                const int dx = p.placed[i].at.x - p.placed[j].at.x, dy = p.placed[i].at.y - p.placed[j].at.y;
                CHECK(dx * dx + dy * dy >= 9, "spacing kept between new items");
            }
        }
    }
    // the mix: each item about its weight's share
    {
        const P::Env e = window(60, 60, 0, 0);
        P::Pick a = pick(TREE, 0.3), b = pick(BUSH, 0.3), c = pick(STONE, 0.3);
        a.profile.weight = 6;
        b.profile.weight = 3;
        c.profile.weight = 1;
        const P::Plan p = P::place(all(e), {a, b, c}, e, 4);
        std::map<int, int> n;
        for (const P::Placed &q : p.placed) ++n[q.id];
        CHECK(n[TREE] > n[BUSH] && n[BUSH] > n[STONE] && n[STONE] > 0, "mix by weight");
        CHECK(n.size() == 3, "all three in one stroke");
    }
    // the area: only its tiles; refusals
    {
        const P::Env e = window(20, 20, 0, 0);
        std::vector<P::Pos> area;
        for (int x = 0; x < 20; ++x) area.push_back({e.x0 + x, e.y0 + 10});
        area.push_back({0, 0}); // outside the window: ignored
        const P::Plan p = P::place(area, {pick(TREE, 1.0)}, e, 2);
        CHECK(p.eligible == 20, "outside the window not eligible");
        for (const P::Placed &q : p.placed) CHECK(q.at.y == e.y0 + 10, "only the area");
        CHECK(!P::place(area, {}, e, 2).ok(), "no item refused");
        P::Env bad = e;
        bad.blocked.pop_back();
        CHECK(!P::place(area, {pick(TREE, 1.0)}, bad, 2).ok(), "a short window refused");
    }
    CHECK(P::mixStatus(3, true).find("mistura aleatória") != std::string::npos, "pt-BR mix status");
    CHECK(std::string(P::anchorName(P::Anchor::Mountain, true)) == "Perto de montanha", "pt-BR anchor");
    CHECK(std::string(P::rotationName(P::Rotation::Auto, false)) == "Auto (0/90/180/270)", "rotation name");

    if (fails) {
        std::printf("placement core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("placement core: all checks passed\n");
    return 0;
}
