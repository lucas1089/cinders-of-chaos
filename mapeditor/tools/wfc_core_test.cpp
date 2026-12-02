// Test of the fill by example core of the map editor (O837): cinderswfc.h, cut from
// mapeditor/patches/0042-wfc-core.patch (with cindersjson.h and cinderstilecore.h of 0040).

#include "cinderswfc.h"

#include <cstdio>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace T = cinders_tile;
namespace F = cinders_wfc;

// every pair of laid neighbours is one the sample had
static bool valid(const F::Model &m, const F::Result &r)
{
    for (int y = 0; y < r.h; ++y)
        for (int x = 0; x < r.w; ++x) {
            const int a = r.label[size_t(y * r.w + x)];
            if (a < 0) continue;
            if (x + 1 < r.w) {
                const int b = r.label[size_t(y * r.w + x + 1)];
                if (b >= 0 && !m.allowed(F::E, a, b)) return false;
            }
            if (y + 1 < r.h) {
                const int b = r.label[size_t((y + 1) * r.w + x)];
                if (b >= 0 && !m.allowed(F::S, a, b)) return false;
            }
        }
    return true;
}

// a sample: grass with a stream of water (water never touches grass: sand lies between), stones on some grass
static T::Grid stream(int w, int h)
{
    T::Grid g(w, h);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            const int c = 6 + (y % 5 == 0 ? 1 : 0) + (y / 7) % 2;
            const int d = std::abs(x - c);
            T::Tile &t = g.at(x, y);
            t.ground = d <= 1 ? 4664 : d == 2 ? 231 : 36300;
            if (t.ground == 36300 && T::unit(5, x, y, 1) < 0.15) t.items = {3610};
            if (t.ground == 36300 && T::unit(5, x, y, 2) < 0.1) t.items.push_back(36301); // a border piece: not kept
        }
    return g;
}

// dominoes by hand: L must have R to its east, U must have D to its south, X is a wall round the region
static F::Model dominoes()
{
    F::Model m;
    m.keys = {"L", "R", "U", "D", "X"};
    m.weight = {1, 1, 1, 1, 1};
    m.tiles.resize(5);
    const int L = 5;
    for (auto &a : m.allow) a.assign(size_t(L * L), 0);
    for (int a = 0; a < L; ++a)
        for (int b = 0; b < L; ++b) {
            const bool e = (a == 0) == (b == 1), s = (a == 2) == (b == 3);
            m.allow[F::E][size_t(a * L + b)] = m.allow[F::W][size_t(b * L + a)] = e;
            m.allow[F::S][size_t(a * L + b)] = m.allow[F::N][size_t(b * L + a)] = s;
        }
    return m;
}

static std::vector<int> walled(int n)
{
    const int W = n + 2;
    std::vector<int> k(size_t(W * W), F::FILL);
    for (int y = 0; y < W; ++y)
        for (int x = 0; x < W; ++x)
            if (x == 0 || y == 0 || x == W - 1 || y == W - 1) k[size_t(y * W + x)] = 4;
    return k;
}

int main()
{
    const T::Grid sample = stream(16, 20);
    auto keep = [](int id) { return id != 36301; };
    const F::Model m = F::learn(sample, nullptr, keep);
    CHECK(m.error.empty() && m.size() == 4, "four labels: water, sand, grass, grass with a stone: " + std::to_string(m.size()));
    const int water = m.find("g4664"), sand = m.find("g231"), grass = m.find("g36300"), stone = m.find("g36300,3610");
    CHECK(water >= 0 && sand >= 0 && grass >= 0 && stone >= 0, "the labels by key (border pieces left out)");
    CHECK(!m.allowed(F::E, water, grass) && !m.allowed(F::W, grass, water) && m.allowed(F::E, water, sand) &&
              m.allowed(F::E, sand, grass),
          "water never beside grass; sand between");
    CHECK(m.weight[size_t(grass)] > m.weight[size_t(water)], "grass is the most frequent");
    CHECK(F::labelOf(m, sample.at(0, 0), keep) >= 0 && F::labelOf(m, T::Tile{999, {}}) == -1, "labels of tiles");

    // ---- an open fill: valid, deterministic, by the sample's frequencies
    const int W = 30, H = 24;
    std::vector<int> kind(size_t(W * H), F::FILL);
    F::Options o;
    o.seed = 12;
    const F::Result r = F::solve(m, W, H, kind, o);
    CHECK(r.error.empty() && r.solved && valid(m, r) && r.disagreements == 0, "an open fill is solved and valid");
    const F::Result r2 = F::solve(m, W, H, kind, o);
    CHECK(r2.label == r.label, "the same seed gives the same fill");
    F::Options o2 = o;
    o2.seed = 13;
    CHECK(F::solve(m, W, H, kind, o2).label != r.label, "another seed gives another fill");
    int nGrass = 0;
    for (int l : r.label)
        if (l == grass || l == stone) ++nGrass;
    CHECK(nGrass > W * H / 3, "grass stays the most common: " + std::to_string(nGrass));
    const T::Grid out = F::tiles(m, r);
    CHECK(out.at(0, 0).ground != 0, "the result as tiles");

    // ---- a hole with fixed borders: the border is kept and agreed with
    {
        std::vector<int> k(size_t(W * H), F::OUTSIDE);
        for (int y = 2; y < 14; ++y)
            for (int x = 2; x < 20; ++x) k[size_t(y * W + x)] = (x == 2 || y == 2 || x == 19 || y == 13) ? grass : F::FILL;
        for (int y = 2; y < 14; ++y) k[size_t(y * W + 10)] = (y == 2 || y == 13) ? water : k[size_t(y * W + 10)];
        // water at the top and bottom of column 10 needs sand on both sides there: fix sand too
        k[size_t(2 * W + 9)] = k[size_t(2 * W + 11)] = sand;
        k[size_t(13 * W + 9)] = k[size_t(13 * W + 11)] = sand;
        k[size_t(2 * W + 8)] = k[size_t(2 * W + 12)] = grass;
        const F::Result rh = F::solve(m, W, H, k, o);
        bool kept = true;
        for (int c = 0; c < W * H; ++c) {
            if (k[size_t(c)] >= 0 && rh.label[size_t(c)] != k[size_t(c)]) kept = false;
            if (k[size_t(c)] == F::OUTSIDE && rh.label[size_t(c)] != -1) kept = false;
        }
        CHECK(rh.solved && kept && valid(m, rh), "fixed cells are kept, outside cells stay empty, the fill agrees with them");
    }

    // ---- a contradiction: water fixed right beside grass, one cell between -> the fallback fills and reports
    {
        std::vector<int> k(size_t(5), F::FILL);
        k[0] = water;
        k[1] = grass;
        k[3] = water;
        const F::Result rc = F::solve(m, 5, 1, k, o);
        CHECK(!rc.solved && rc.fallbackCells == 2 && rc.disagreements >= 1 && rc.label[0] == water && rc.label[1] == grass,
              "an impossible border falls back and counts the disagreements");
        CHECK(rc.label[2] >= 0 && rc.label[4] >= 0, "the fallback lays every fill cell");
    }

    // ---- backtracking: three colours that may not touch themselves (a sample coloured so) on a long strip
    {
        T::Grid col(9, 9);
        for (int y = 0; y < 9; ++y)
            for (int x = 0; x < 9; ++x) col.at(x, y).ground = 100 + (x + 2 * y) % 3;
        const F::Model mc = F::learn(col);
        CHECK(mc.size() == 3 && !mc.allowed(F::E, 0, 0) && !mc.allowed(F::S, 1, 1), "a three colour model");
        int solved = 0;
        for (uint32_t s = 1; s <= 12; ++s) {
            F::Options oc;
            oc.seed = s;
            const F::Result rc = F::solve(mc, 14, 14, std::vector<int>(196, F::FILL), oc);
            if (rc.solved && valid(mc, rc)) ++solved;
        }
        CHECK(solved == 12, "every seed solves the colouring: " + std::to_string(solved));
    }

    // ---- backtracking: domino tilings need it now and then; an odd room has none and falls back
    {
        const F::Model md = dominoes();
        int solved = 0, bt = 0, bare = 0;
        for (uint32_t s = 1; s <= 10; ++s) {
            F::Options od;
            od.seed = s;
            od.exclude = {4};
            const F::Result rd = F::solve(md, 10, 10, walled(8), od);
            if (rd.solved && valid(md, rd)) ++solved;
            bt += rd.backtracks;
            F::Options z = od;
            z.maxBacktracks = 0;
            z.restarts = 0;
            if (F::solve(md, 10, 10, walled(8), z).solved) ++bare;
        }
        CHECK(solved == 10 && bt > 0 && bare < 10,
              "an 8 x 8 domino room: solved by every seed, backtracking used (" + std::to_string(bt) +
                  "), not every seed without it (" + std::to_string(bare) + ")");
        F::Options od;
        od.exclude = {4};
        const F::Result odd = F::solve(md, 7, 7, walled(5), od);
        bool noX = true;
        for (int y = 1; y < 6; ++y)
            for (int x = 1; x < 6; ++x)
                if (odd.label[size_t(y * 7 + x)] == 4) noX = false;
        CHECK(!odd.solved && odd.attempts == od.restarts + 1 && odd.disagreements > 0 && noX,
              "a 5 x 5 room has no tiling: every attempt fails, the fallback never lays an excluded label");
    }

    // ---- the copy guard: no 8 x 8 window of a big fill equals an 8 x 8 window of a varied sample
    {
        T::Grid v(24, 24);
        for (int y = 0; y < 24; ++y)
            for (int x = 0; x < 24; ++x) {
                const double n = T::fractal(3, 1, x, y, 5);
                v.at(x, y).ground = n < 0.35 ? 231 : n < 0.6 ? 36300 : 36313;
                if (T::unit(3, x, y, 9) < 0.2) v.at(x, y).items = {3610 + int(T::unit(3, x, y, 8) * 3)};
            }
        const F::Model mv = F::learn(v);
        const F::Result rv = F::solve(mv, 40, 40, std::vector<int>(1600, F::FILL), o);
        std::set<std::string> windows;
        auto win = [](const std::vector<std::string> &keys, int w, int x0, int y0) {
            std::string s;
            for (int y = y0; y < y0 + 8; ++y)
                for (int x = x0; x < x0 + 8; ++x) s += keys[size_t(y * w + x)] + ";";
            return s;
        };
        std::vector<std::string> sk;
        for (const auto &t : v.t) sk.push_back(F::keyOf(t));
        for (int y = 0; y + 8 <= 24; ++y)
            for (int x = 0; x + 8 <= 24; ++x) windows.insert(win(sk, 24, x, y));
        std::vector<std::string> ok;
        for (int l : rv.label) ok.push_back(mv.keys[size_t(l)]);
        int copies = 0;
        for (int y = 0; y + 8 <= 40; ++y)
            for (int x = 0; x + 8 <= 40; ++x)
                if (windows.count(win(ok, 40, x, y))) ++copies;
        CHECK(rv.solved && copies == 0, "no 8 x 8 window copied from the sample: " + std::to_string(copies));
    }

    // ---- refusals
    CHECK(!F::solve(m, 0, 5, {}, o).error.empty(), "an empty region is refused");
    CHECK(!F::solve(m, 2, 1, {99, F::FILL}, o).error.empty(), "an unknown fixed label is refused");
    CHECK(!F::solve(F::learn(T::Grid(3, 3)), 2, 1, {F::FILL, F::FILL}, o).error.empty(), "an empty sample is refused");
    CHECK(std::string(F::menuLabel().pt) == "Preencher como a amostra (WFC)", "pt-BR label");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("wfc core: all checks passed (%d backtracks on the open fill)\n", r.backtracks);
    return 0;
}
