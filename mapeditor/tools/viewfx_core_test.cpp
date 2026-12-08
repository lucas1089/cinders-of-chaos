// Test of the view polish core of the map editor (O939): cindersviewfx.h, cut from
// mapeditor/patches/0240-view-polish-core.patch, and the View > View polish rows that patch adds to cindersmenus.h
// (the header of 0197 with the 0240 part applied). Run from the repository root.

#include "cindersmenus.h"
#include "cindersviewfx.h"

#include <cstdio>
#include <set>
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

namespace V = cinders_viewfx;
namespace M = cinders_menus;

static std::vector<V::Tile> field(V::Family f, int n)
{
    std::vector<V::Tile> out;
    for (int y = 0; y < n; ++y)
        for (int x = 0; x < n; ++x) out.push_back({1000 + x, 1000 + y, f});
    return out;
}

int main()
{
    // ---- wind sway: what sways
    const V::ItemFacts plain;
    CHECK(V::classify("oak tree", plain) == V::Sway::Tree, "a tree");
    CHECK(V::classify("Palm Tree", plain) == V::Sway::Tree, "case");
    CHECK(V::classify("bushes", plain) == V::Sway::Tree, "a plural");
    CHECK(V::classify("tall grass", plain) == V::Sway::Grass, "grass");
    CHECK(V::classify("reeds", plain) == V::Sway::Grass, "reeds");
    CHECK(V::classify("fern", plain) == V::Sway::Grass, "fern");
    CHECK(V::classify("dead tree", plain) == V::Sway::None, "dead");
    CHECK(V::classify("tree stump", plain) == V::Sway::None, "stump");
    CHECK(V::classify("stone wall", plain) == V::Sway::None, "a wall by name");
    CHECK(V::classify("treasure chest", plain) == V::Sway::None, "a word inside another is no word");
    CHECK(V::classify("grassland", plain) == V::Sway::None, "whole words only");
    V::ItemFacts ground;
    ground.ground = true;
    CHECK(V::classify("grass", ground) == V::Sway::None, "a ground never sways");
    V::ItemFacts pickup;
    pickup.pickup = true;
    CHECK(V::classify("flower", pickup) == V::Sway::None, "a pickupable item never sways");
    V::ItemFacts wall;
    wall.wall = true;
    CHECK(V::classify("hedge", wall) == V::Sway::None, "a wall brush piece never sways");
    V::ItemFacts hang;
    hang.hangable = true;
    CHECK(V::classify("vine", hang) == V::Sway::None, "a hangable never sways");

    // ---- wind sway: offsets
    int maxTree = 0, minTree = 0, maxGrass = 0;
    std::set<int> seen;
    for (uint64_t s = 0; s < 48; ++s) {
        const int o = V::swayOffset(V::Sway::Tree, 100, 10, 20, s);
        maxTree = std::max(maxTree, o);
        minTree = std::min(minTree, o);
        maxGrass = std::max(maxGrass, std::abs(V::swayOffset(V::Sway::Grass, 100, 10, 20, s)));
        seen.insert(o);
        // one period later the same
        CHECK(o == V::swayOffset(V::Sway::Tree, 100, 10, 20, s + V::kTreePeriodMs / V::kSwayStepMs), "tree period");
        CHECK(V::swayOffset(V::Sway::Grass, 100, 10, 20, s) ==
                  V::swayOffset(V::Sway::Grass, 100, 10, 20, s + V::kGrassPeriodMs / V::kSwayStepMs),
              "grass period");
        CHECK(V::swayOffset(V::Sway::Tree, 0, 10, 20, s) == 0, "strength 0 is still");
        CHECK(V::swayOffset(V::Sway::None, 100, 10, 20, s) == 0, "not a swaying item");
        CHECK(std::abs(V::swayOffset(V::Sway::Tree, 30, 10, 20, s)) <= 1, "strength 30 at most 1 px");
        CHECK(V::swayOffset(V::Sway::Tree, 150, 10, 20, s) == o, "strength clamped to 100");
    }
    CHECK(maxTree == V::kTreeMaxPx && minTree == -V::kTreeMaxPx, "a tree swings 3 px each way");
    CHECK(maxGrass <= V::kGrassMaxPx && maxGrass >= 1, "grass at most 2 px");
    CHECK(seen.size() >= 5, "the offset moves");
    // neighbours have their own phase
    int differ = 0;
    for (int x = 0; x < 20; ++x)
        differ += V::swayOffset(V::Sway::Tree, 100, x, 5, 3) != V::swayOffset(V::Sway::Tree, 100, x + 1, 5, 3) ? 1 : 0;
    CHECK(differ >= 5, "neighbour phases differ: " + std::to_string(differ));
    // the trunk of a tall tree moves a third
    for (uint64_t s = 0; s < 24; ++s) {
        const int full = V::swayOffset(V::Sway::Tree, 100, 3, 4, s);
        CHECK(V::cellOffset(V::Sway::Tree, 100, 3, 4, s, 1, 2) == full, "the crown moves fully");
        CHECK(std::abs(V::cellOffset(V::Sway::Tree, 100, 3, 4, s, 0, 2)) <= 1, "the trunk moves at most 1 px");
        CHECK(V::cellOffset(V::Sway::Grass, 100, 3, 4, s, 0, 1) == V::swayOffset(V::Sway::Grass, 100, 3, 4, s),
              "a one-tile item moves whole");
    }
    CHECK(V::swayStep(0) == 0 && V::swayStep(119) == 0 && V::swayStep(120) == 1, "steps of 120 ms");

    // ---- ground particles: families
    CHECK(V::family("grass") == V::Family::Grass, "grass ground");
    CHECK(V::family("Dark Moss") == V::Family::Grass, "moss");
    CHECK(V::family("sand") == V::Family::Sand && V::family("desert ground") == V::Family::Sand, "sand");
    CHECK(V::family("lava") == V::Family::Lava && V::family("magma floor") == V::Family::Lava, "lava");
    CHECK(V::family("snow") == V::Family::Snow && V::family("ice") == V::Family::Snow, "snow and ice");
    CHECK(V::family("stone floor") == V::Family::None && V::family("wooden floor") == V::Family::None, "no family");
    CHECK(V::family("") == V::Family::None, "empty");
    // embers rise, snow falls, leaves fall, dust goes along
    CHECK(V::lookOf(V::Family::Lava).vy < 0 && V::lookOf(V::Family::Snow).vy > 0, "embers rise, snow falls");
    CHECK(V::lookOf(V::Family::Grass).vy > 0 && V::lookOf(V::Family::Sand).vx > V::lookOf(V::Family::Sand).vy,
          "leaves fall, dust is blown");

    // ---- ground particles: spawn, cap, determinism
    {
        V::Particles p(7);
        p.configure(100, 150);
        p.setTiles(field(V::Family::Grass, 40)); // 1600 tiles: far more than the cap wants
        for (int i = 0; i < 200; ++i) {
            p.advance(16);
            CHECK(static_cast<int>(p.count()) <= 150, "the cap holds");
        }
        CHECK(p.count() == 150, "full at the cap: " + std::to_string(p.count()));
        CHECK(p.spawned() >= 150, "spawned");
        p.configure(100, 40);
        CHECK(p.count() == 40, "a lower cap drops the oldest at once");
        for (const V::Dot &d : p.dots()) CHECK(d.size > 0 && d.a <= 220, "dots drawn with the family's colour");
    }
    {
        auto run = [](uint32_t seed, const std::vector<int> &frames) {
            V::Particles p(seed);
            p.configure(60, 300);
            std::vector<V::Tile> t = field(V::Family::Lava, 10);
            std::vector<V::Tile> s = field(V::Family::Snow, 5);
            for (V::Tile &x : s) x.x += 50;
            t.insert(t.end(), s.begin(), s.end());
            p.setTiles(t);
            for (int f : frames) p.advance(f);
            return p.dots();
        };
        std::vector<int> a(120, 25), b;
        for (int i = 0; i < 60; ++i) b.push_back(50); // the same time in other frame lengths
        const auto da = run(3, a), db = run(3, b), dc = run(4, a);
        bool same = da.size() == db.size() && !da.empty();
        for (size_t i = 0; same && i < da.size(); ++i) same = da[i].x == db[i].x && da[i].y == db[i].y && da[i].a == db[i].a;
        CHECK(same, "the same seed and time give the same particles, whatever the frame lengths");
        bool other = da.size() != dc.size();
        for (size_t i = 0; !other && i < da.size(); ++i) other = da[i].x != dc[i].x;
        CHECK(other, "another seed, other particles");
        bool embers = false, snow = false;
        for (const V::Dot &d : da) {
            embers = embers || (d.r == 255 && d.g == 140);
            snow = snow || (d.r == 240 && d.b == 255);
        }
        CHECK(embers && snow, "both families spawn");
    }
    {
        V::Particles p(1);
        p.configure(100, 500);
        p.setTiles(field(V::Family::None, 20));
        p.advance(1000);
        CHECK(p.count() == 0 && p.tileCount() == 0, "no family, no particle");
        p.setTiles(field(V::Family::Sand, 20));
        p.configure(0, 500);
        p.advance(1000);
        CHECK(p.count() == 0, "density 0, no particle");
        p.configure(50, 0);
        p.advance(1000);
        CHECK(p.count() == 0, "cap 0, no particle");
        // the rate: 400 tiles x 0.08 x 0.5 = 16 a second
        p.configure(50, 2000);
        p.advance(1000);
        CHECK(p.spawned() >= 15 && p.spawned() <= 17, "spawn rate: " + std::to_string(p.spawned()));
        // they live out their life once the tiles leave the view
        p.setTiles({});
        p.advance(1000);
        p.advance(1000);
        CHECK(p.count() == 0, "gone after their life");
        p.advance(-5);
        p.clear();
        CHECK(p.count() == 0, "clear");
        V::Particles q(1);
        q.configure(100, 2000);
        q.setTiles(field(V::Family::Grass, 10));
        q.advance(10);
        CHECK(q.spawned() == 0, "less than a slice waits");
        q.advance(15);
        CHECK(q.spawned() == 0 || q.spawned() == 1, "one slice");
    }

    // ---- creation effect themes
    CHECK(V::themeFromKey("FADE") == V::Theme::Fade && V::themeFromKey("rise") == V::Theme::Rise &&
              V::themeFromKey("sweep") == V::Theme::Sweep && V::themeFromKey("") == V::Theme::Sparkle &&
              V::themeFromKey("bogus") == V::Theme::Sparkle,
          "theme keys");
    for (V::Theme t : V::themes()) CHECK(V::themeFromKey(V::themeKey(t)) == t, "key round trip");
    CHECK(V::themes().size() == 4, "four themes");
    // Sparkle is the reveal of before
    for (int r = 0; r < 8; ++r) CHECK(V::wave(V::Theme::Sparkle, 3, 4, 20, 20, 8, 9, r) == r, "sparkle keeps the radial wave");
    CHECK(V::stepMs(V::Theme::Sparkle, 100) == 100 && V::stepMs(V::Theme::Sparkle, 280) == 280, "sparkle keeps the step");
    CHECK(V::sparkles(V::Theme::Sparkle) && !V::sparkles(V::Theme::Fade) && V::sparkles(V::Theme::Rise) &&
              V::sparkles(V::Theme::Sweep),
          "fade has no sparkle");
    // Sweep: west to east, one wave a column band; Rise: south to north
    CHECK(V::wave(V::Theme::Sweep, 0, 5, 16, 16, 8, 1, 3) == 0 && V::wave(V::Theme::Sweep, 15, 5, 16, 16, 8, 1, 3) == 7,
          "sweep west to east");
    CHECK(V::wave(V::Theme::Sweep, 7, 0, 16, 16, 8, 1, 0) == V::wave(V::Theme::Sweep, 7, 15, 16, 16, 8, 1, 7),
          "sweep: a column is one wave");
    CHECK(V::wave(V::Theme::Rise, 5, 15, 16, 16, 8, 1, 3) == 0 && V::wave(V::Theme::Rise, 5, 0, 16, 16, 8, 1, 3) == 7,
          "rise south to north");
    for (int x = 0; x + 1 < 16; ++x)
        CHECK(V::wave(V::Theme::Sweep, x, 3, 16, 16, 8, 1, 0) <= V::wave(V::Theme::Sweep, x + 1, 3, 16, 16, 8, 1, 0),
              "sweep never goes back");
    // Fade: scattered, every wave used, seeded
    std::vector<int> counts(8, 0);
    int moved = 0;
    for (int y = 0; y < 30; ++y)
        for (int x = 0; x < 30; ++x) {
            const int w = V::wave(V::Theme::Fade, x, y, 30, 30, 8, 5, 0);
            CHECK(w >= 0 && w < 8, "fade wave in range");
            ++counts[static_cast<size_t>(w)];
            moved += w != V::wave(V::Theme::Fade, x, y, 30, 30, 8, 6, 0) ? 1 : 0;
        }
    for (int c : counts) CHECK(c > 60 && c < 170, "fade spreads the tiles over the waves: " + std::to_string(c));
    CHECK(moved > 500, "fade follows the seed");
    CHECK(V::wave(V::Theme::Rise, 0, 0, 1, 1, 8, 1, 0) == 0 && V::wave(V::Theme::Fade, 0, 0, 5, 5, 1, 1, 0) == 0,
          "one wave or a one-tile box");
    // rise: from 12 px low to its place
    CHECK(V::riseOffset(V::Theme::Rise, 0, 10) == V::kRisePx && V::riseOffset(V::Theme::Rise, 9, 10) == 0, "rise ends");
    for (int f = 0; f + 1 < 10; ++f)
        CHECK(V::riseOffset(V::Theme::Rise, f, 10) >= V::riseOffset(V::Theme::Rise, f + 1, 10), "rise goes up");
    CHECK(V::riseOffset(V::Theme::Sparkle, 0, 10) == 0 && V::riseOffset(V::Theme::Sweep, 3, 10) == 0 &&
              V::riseOffset(V::Theme::Rise, 0, 1) == 0,
          "the others stay in place");
    // the whole reveal stays short: 8 waves under 1 s for every theme
    for (V::Theme t : V::themes()) CHECK(V::stepMs(t, 100) * 8 <= 900 && V::stepMs(t, 1) >= 1, "reveal length");

    // ---- frame time
    {
        V::FrameClock c;
        CHECK(V::frameText(c.report(0), false) == "Frame time: idle", "idle at the start");
        for (uint64_t t = 1000; t <= 2000; t += 16) c.frame(t);
        c.frame(2030); // one slow frame of 30 ms (the last was 1992)
        const V::FrameReport r = c.report(2030);
        CHECK(!r.idle && r.frames >= 60, "frames in the window");
        CHECK(r.worstMs == 38.0, "the worst frame: " + std::to_string(r.worstMs));
        CHECK(r.fps >= 60 && r.fps <= 63, "fps: " + std::to_string(r.fps));
        CHECK(V::frameText(r, false).find(" ms \xC2\xB7 ") != std::string::npos &&
                  V::frameText(r, false).find("worst 38.0 ms") != std::string::npos,
              "text: " + V::frameText(r, false));
        CHECK(V::frameText(r, true).find("pior 38,0 ms") != std::string::npos, "pt-BR decimal comma");
        CHECK(c.report(3500).idle, "idle a second after the last frame");
        CHECK(V::frameText(c.report(3500), true) == "Tempo de quadro: ocioso", "idle in pt-BR");
        CHECK(c.held() == 0, "the window empties");
        c.frame(4000);
        CHECK(V::frameText(c.report(4000), false) == "Frame time: measuring", "one frame: measuring");
        c.frame(10);
        CHECK(c.held() == 1, "a clock that goes back starts over");
        V::FrameReport e;
        e.idle = false;
        e.frames = 3;
        e.meanMs = 16.66;
        e.worstMs = 20.04;
        e.fps = 60;
        CHECK(V::frameText(e, false) == "16.7 ms \xC2\xB7 60 FPS \xC2\xB7 worst 20.0 ms", V::frameText(e, false));
    }

    // ---- words
    for (const V::Text &t : V::texts()) {
        CHECK(std::string(t.en).size() > 0 && std::string(t.pt).size() > 0, std::string("both words: ") + t.key);
        CHECK(M::width(t.en) <= 40 && M::width(t.pt) <= 40, std::string("short: ") + t.key);
    }
    CHECK(V::text("wind_sway", "pt-BR") == "Balanço do vento" && V::text("wind_sway", "en") == "Wind sway", "text");
    CHECK(V::text("theme_fade", "pt") == "Esmaecer" && V::text("nope", "en") == "nope", "text fallbacks");

    // ---- the menu rows of 0240 on the core of 0197
    for (const std::string &p : M::problems()) CHECK(false, "menu layout: " + p);
    const M::Row *polish = M::row("view_polish");
    CHECK(polish && polish->kind == M::Kind::Menu && std::string(polish->parent) == "view", "View > View polish");
    for (const char *k : {"cinders_wind_sway", "cinders_ground_particles", "cinders_frame_time", "cinders_view_polish"}) {
        const M::Row *r = M::row(k);
        CHECK(r && r->kind == M::Kind::Item && std::string(r->parent) == "view_polish", std::string("row: ") + k);
    }
    CHECK(M::text("cinders_wind_sway", "pt-BR") == V::text("wind_sway", "pt-BR"), "the menu and the panel agree");
    CHECK(M::find("Partículas do chão").en == "Ground particles", "the palette finds the pt-BR words");
    size_t viewTop = 0;
    for (const M::Row *r : M::children("view")) viewTop += r->kind == M::Kind::Sep ? 0 : 1;
    CHECK(viewTop <= 16, "View stays short: " + std::to_string(viewTop));

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("view polish core: ok\n");
    return 0;
}
