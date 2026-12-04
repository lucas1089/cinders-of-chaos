// Test of the light coverage core of the map editor: cinderslightfill.h (with cindersfurnish.h, cinderstilecore.h
// and cindersjson.h). Synthetic rooms and a small kit only.

#include "cinderslightfill.h"

#include <cmath>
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

namespace L = cinders_lightfill;

static const int TORCH_H = 2100, TORCH_V = 2101, BRAZIER = 2200, CANDLE = 2300;

// a w x h room: wall ring, floor inside; torches may hang on the north wall (room south) and the west wall (room east)
static L::Input room(int w, int h)
{
    L::Input in;
    in.w = w;
    in.h = h;
    const size_t n = static_cast<size_t>(w * h);
    in.walkable.assign(n, 0);
    in.hung.assign(n, 0);
    in.standing.assign(n, 0);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            const size_t i = static_cast<size_t>(y * w + x);
            const bool wall = x == 0 || y == 0 || x == w - 1 || y == h - 1;
            if (!wall) {
                in.walkable[i] = 1;
                in.standing[i] = 1;
            } else if (y == 0 && x > 0 && x < w - 1) {
                in.hung[i] = 1 + L::WallNorth;
            } else if (x == 0 && y > 0 && y < h - 1) {
                in.hung[i] = 1 + L::WallWest;
            }
        }
    return in;
}

static std::vector<L::Prop> props()
{
    std::vector<L::Prop> p(3);
    p[0] = {TORCH_H, 6.0, 1.0, L::Kind::Hung, 2, L::WallNorth, "torch_h"};
    p[1] = {TORCH_V, 6.0, 1.0, L::Kind::Hung, 2, L::WallWest, "torch_v"};
    p[2] = {BRAZIER, 6.0, 1.0, L::Kind::Standing, 1, L::AnySide, "brazier"};
    return p;
}

int main()
{
    // a dark room gets lit with few lights
    const L::Input in = room(26, 18);
    L::Options o;
    o.target = 0.3;
    o.spacing = 4.0;
    o.seed = 7;
    const L::Result r = L::fill(in, props(), o);
    CHECK(r.error.empty(), "no error: " + r.error);
    CHECK(r.walkable == 24 * 16 && r.darkBefore == r.walkable, "all dark before");
    CHECK(r.darkAfter == 0, "all lit after: " + std::to_string(r.darkAfter));
    CHECK(!r.placements.empty() && r.placements.size() <= 16, "few lights (a disc lights about 55 tiles, 384 dark): " + std::to_string(r.placements.size()));
    int hung = 0;
    for (const auto &p : r.placements) {
        const size_t i = static_cast<size_t>(p.y * in.w + p.x);
        if (p.kind == L::Kind::Hung) {
            ++hung;
            CHECK(in.hung[i] != 0, "hung light on a hung candidate");
            CHECK((p.id == TORCH_H) == (in.hung[i] == 1 + L::WallNorth), "the torch fits its wall");
        } else {
            CHECK(in.standing[i] != 0 && in.walkable[i], "standing light on the floor");
        }
        CHECK(p.lifted > 0, "every light lifts something");
    }
    CHECK(hung > 0, "hung lights used");
    for (size_t a = 0; a < r.placements.size(); ++a)
        for (size_t b = a + 1; b < r.placements.size(); ++b) {
            const double dx = r.placements[a].x - r.placements[b].x, dy = r.placements[a].y - r.placements[b].y;
            CHECK(std::sqrt(dx * dx + dy * dy) >= 4.0 - 1e-9, "spacing kept");
        }
    for (size_t i = 0; i < r.light.size(); ++i)
        if (in.walkable[i]) CHECK(r.light[i] >= o.target - 1e-9, "overlay agrees");
    // greedy: the lifts never grow
    for (size_t k = 1; k < r.placements.size(); ++k)
        CHECK(r.placements[k].lifted <= r.placements[k - 1].lifted, "greedy order");

    // determinism, and another seed is still a full cover
    const L::Result again = L::fill(in, props(), o);
    bool same = again.placements.size() == r.placements.size();
    for (size_t k = 0; same && k < r.placements.size(); ++k)
        same = again.placements[k].x == r.placements[k].x && again.placements[k].y == r.placements[k].y &&
               again.placements[k].id == r.placements[k].id;
    CHECK(same, "deterministic");
    o.seed = 8;
    CHECK(L::fill(in, props(), o).darkAfter == 0, "another seed lights it too");
    o.seed = 7;

    // nothing placed when already lit; existing lights count for spacing
    {
        L::Input lit = in;
        for (const auto &p : r.placements) lit.existing.push_back({p.x, p.y, p.radius, p.level});
        const L::Result none = L::fill(lit, props(), o);
        CHECK(none.placements.empty() && none.darkBefore == 0 && none.darkAfter == 0, "already lit: nothing placed");
        L::Input ambient = in;
        L::Options oa = o;
        oa.ambient = 0.5;
        CHECK(L::fill(ambient, props(), oa).placements.empty(), "ambient over the target: nothing placed");
        L::Input half = in;
        half.existing.push_back({5, 5, 6.0, 1.0});
        const L::Result rest = L::fill(half, props(), o);
        for (const auto &p : rest.placements) {
            const double dx = p.x - 5, dy = p.y - 5;
            CHECK(std::sqrt(dx * dx + dy * dy) >= 4.0 - 1e-9, "spacing from an existing light");
        }
        CHECK(rest.darkBefore < r.darkBefore && rest.darkAfter == 0, "an existing light lifts its tiles");
    }
    // hung before standing at equal gain: a 1-tile corridor reached as well from the wall as from the floor
    {
        L::Input c;
        c.w = 5;
        c.h = 3;
        c.walkable = {0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0};
        c.hung = {0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
        c.standing = c.walkable;
        std::vector<L::Prop> p = {{TORCH_H, 3.0, 1.0, L::Kind::Hung, 1, L::AnySide, "t"},
                                  {BRAZIER, 3.0, 1.0, L::Kind::Standing, 9, L::AnySide, "b"}};
        L::Options oc;
        oc.target = 0.4;
        const L::Result rc = L::fill(c, p, oc);
        CHECK(rc.placements.size() == 1 && rc.placements[0].kind == L::Kind::Hung, "hung first at equal gain");
        // only standing candidates: standing lights only on them
        c.hung.assign(15, 0);
        const L::Result rs = L::fill(c, p, oc);
        CHECK(rs.placements.size() == 1 && rs.placements[0].kind == L::Kind::Standing && rs.placements[0].y == 1,
              "standing when no wall");
    }
    // the cap
    {
        L::Options oc = o;
        oc.cap = 2;
        const L::Result rc = L::fill(in, props(), oc);
        CHECK(rc.placements.size() == 2 && rc.capped && rc.darkAfter > 0, "cap reached, named");
    }
    // props from a kit
    {
        cinders_json::Value v;
        std::string err;
        const bool ok = cinders_json::parse(
            "{\"groups\": {\"torch_h\": {\"ids\": [" + std::to_string(TORCH_H) + "], \"light\": 6},"
            " \"torch_v\": {\"ids\": [" + std::to_string(TORCH_V) + "], \"light\": 6},"
            " \"coal_basin\": {\"ids\": [" + std::to_string(BRAZIER) + "], \"light\": 8, \"block\": true},"
            " \"candles\": {\"ids\": [" + std::to_string(CANDLE) + "], \"light\": 4},"
            " \"skull\": {\"ids\": [9], \"light\": 0}},"
            " \"kits\": {\"crypt\": {\"light_wall_h\": [[\"torch_h\", 3]], \"light_wall_v\": [[\"torch_v\", 3]],"
            " \"light_floor\": [[\"coal_basin\", 2], [\"skull\", 5]], \"light_small\": [[\"candles\", 1]]}}}",
            v, &err);
        CHECK(ok, "kit json: " + err);
        cinders_furnish::Kits kits;
        CHECK(kits.fromJson(v, &err), "kits read");
        const std::vector<L::Prop> kp = L::propsFromKit(kits, "crypt");
        CHECK(kp.size() == 4, "four light props, the skull without light left out");
        CHECK(kp.size() == 4 && kp[0].kind == L::Kind::Hung && kp[0].side == L::WallNorth && kp[1].side == L::WallWest &&
                  kp[2].kind == L::Kind::Standing && kp[2].radius == 8.0,
              "roles to kinds");
        CHECK(L::propsFromKit(kits, "nope").empty(), "unknown kit: no props");
        const L::Result rk = L::fill(in, kp, o);
        CHECK(rk.darkAfter == 0, "the kit lights the room");
    }
    // bad input named
    {
        L::Input bad = in;
        bad.walkable.pop_back();
        CHECK(!L::fill(bad, props(), o).error.empty(), "wrong mask size refused");
        L::Options ob = o;
        ob.target = 0;
        CHECK(!L::fill(in, props(), ob).error.empty(), "target 0 refused");
    }
    CHECK(std::string(L::kindLabel(L::Kind::Hung).pt) == "Luz pendurada", "pt-BR label");

    if (fails) {
        std::printf("lightfill core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("lightfill core: all checks passed\n");
    return 0;
}
