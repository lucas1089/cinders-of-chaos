// Test of "Save concept..." and the variations of the map editor (O881): cindersconcept.h (patch 0111) on top of
// cindersscenario.h (0017), cindersselection.h (0022) and cindersjson.h / cinderstilecore.h (0040). A synthetic swamp
// selection (grass, moss and mud, trees, bushes, flowers, a stone with a flower, a short ruin wall, border pieces) is
// learned; four seeds make four different plans in an oval of open water, each with the source's ground shares and
// densities within tolerance, nothing off the mask, no 8 x 8 window of the source, moss and mud kept apart as in the
// source, borders on the new grounds and on the water round them; the JSON round trip, the guard forcing a new try,
// the same plans from worker threads, the errors, the names and the English and pt-BR texts; a user concept file of
// O883 (cindersconceptstore.h) read with its unknown keys kept.

#include "cindersconcept.h"

#include <cstdio>
#include <set>
#include <string>
#include <thread>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace C = cinders_concept;
namespace cs = cinders_scenario;
namespace csel = cinders_select;
namespace ct = cinders_tile;

static const int GRASS = 100, GRASS2 = 101, MOSS = 110, MUD = 120, WATER = 500;
static const int TREE = 300, TREE2 = 301, BUSH = 310, FLOWER = 320, STONE = 330, WALL_H = 400, WALL_V = 401;

// the swamp: grass and moss by noise, mud only deep inside grass (so mud never touches moss)
struct Source {
    int w = 48, h = 40;
    std::vector<int> kind; // 0 grass, 1 moss, 2 mud
    std::vector<csel::Tile> tiles;
    std::vector<uint32_t> codes;
};

static csel::StackItem ground(int id, const char *brush)
{
    csel::StackItem it;
    it.id = id;
    it.kind = csel::Kind::Ground;
    it.category = 0;
    it.brush = brush;
    return it;
}

static csel::StackItem item(int id, const char *brush, bool block)
{
    csel::StackItem it;
    it.id = id;
    it.kind = csel::Kind::Decor;
    it.brush = brush;
    it.block = block;
    return it;
}

static Source makeSource()
{
    Source s;
    s.kind.assign(static_cast<size_t>(s.w * s.h), 0);
    for (int y = 0; y < s.h; ++y)
        for (int x = 0; x < s.w; ++x)
            s.kind[static_cast<size_t>(y * s.w + x)] = cs::fractal(999u, 1u, x, y, 7.0) < 0.55 ? 0 : 1;
    std::vector<int> mud = s.kind;
    for (int y = 1; y < s.h - 1; ++y)
        for (int x = 1; x < s.w - 1; ++x) {
            bool allGrass = true;
            for (int dy = -1; dy <= 1; ++dy)
                for (int dx = -1; dx <= 1; ++dx)
                    if (s.kind[static_cast<size_t>((y + dy) * s.w + x + dx)] != 0) allGrass = false;
            if (allGrass && cs::fractal(999u, 2u, x, y, 4.0) > 0.62) mud[static_cast<size_t>(y * s.w + x)] = 2;
        }
    s.kind = mud;
    // a ruin: three horizontal runs of four and one vertical run of three, on grass
    std::set<std::pair<int, int>> walls;
    const int runs[4][4] = {{5, 4, 1, 4}, {30, 12, 1, 4}, {12, 30, 1, 4}, {40, 22, 0, 3}};
    for (const auto &r : runs)
        for (int t = 0; t < r[3]; ++t) walls.insert({r[0] + (r[2] ? t : 0), r[1] + (r[2] ? 0 : t)});
    s.codes.assign(s.kind.size(), 0);
    for (int y = 0; y < s.h; ++y)
        for (int x = 0; x < s.w; ++x) {
            csel::Tile t;
            t.x = 1000 + x;
            t.y = 2000 + y;
            const int k = s.kind[static_cast<size_t>(y * s.w + x)];
            const int gid = k == 0 ? ((x * 7 + y * 3) % 5 == 0 ? GRASS2 : GRASS) : k == 1 ? MOSS : MUD;
            t.items.push_back(ground(gid, k == 0 ? "grass" : k == 1 ? "moss" : "mud"));
            if (k == 1 && x > 0 && s.kind[static_cast<size_t>(y * s.w + x - 1)] == 0) {
                csel::StackItem b;
                b.id = 202; // a border piece of the old map: never learned as an item
                b.kind = csel::Kind::Border;
                t.items.push_back(b);
            }
            const double u = cs::unit(4242u, x, y, 1u);
            std::vector<int> items;
            if (walls.count({x, y})) {
                csel::StackItem wi;
                const bool vertical = x == 40;
                wi.id = vertical ? WALL_V : WALL_H;
                wi.kind = csel::Kind::Wall;
                wi.brush = "stone wall";
                wi.block = true;
                t.items.push_back(wi);
                items.push_back(wi.id);
            } else if (k == 0 && u < 0.06 && x % 2 == 0 && y % 2 == 0) {
                const int id = u < 0.03 ? TREE : TREE2;
                t.items.push_back(item(id, "doodad:Trees", true));
                items.push_back(id);
            } else if (k == 0 && u < 0.14) {
                t.items.push_back(item(FLOWER, "", false));
                items.push_back(FLOWER);
            } else if (k == 1 && u < 0.10) {
                t.items.push_back(item(BUSH, "doodad:Bushes", false));
                items.push_back(BUSH);
            } else if (k == 2 && u < 0.20) {
                t.items.push_back(item(STONE, "", false));
                t.items.push_back(item(FLOWER, "", false));
                items.push_back(STONE);
                items.push_back(FLOWER);
            }
            s.codes[static_cast<size_t>(y * s.w + x)] = C::detail::tileCode(gid, items);
            s.tiles.push_back(std::move(t));
        }
    return s;
}

static ct::GroundTable makeTable()
{
    const char *json = "{\"grounds\":{"
                       "\"grass\":{\"zorder\":3700,\"items\":[[100,80],[101,20]],\"borders\":[{\"align\":\"outer\",\"border\":\"gb\"}]},"
                       "\"moss\":{\"zorder\":3600,\"items\":[[110,100]],\"borders\":[{\"align\":\"outer\",\"border\":\"mb\"}]},"
                       "\"mud\":{\"zorder\":3500,\"items\":[[120,100]],\"borders\":[{\"align\":\"outer\",\"border\":\"db\"}]},"
                       "\"water\":{\"zorder\":100,\"items\":[[500,100]]}},"
                       "\"borders\":{\"gb\":[0,201,202,203,204,205,206,207,208,209,210,211,212],"
                       "\"mb\":[0,221,222,223,224,225,226,227,228,229,230,231,232],"
                       "\"db\":[0,241,242,243,244,245,246,247,248,249,250,251,252]}}";
    cinders_json::Value root;
    cinders_json::parse(json, root);
    ct::GroundTable t;
    t.fromBrushes(root);
    return t;
}

// an oval of open water: the mask, and the water round it on every tile of the box and the rings
static C::Area makeArea(int w, int h)
{
    C::Area a;
    a.w = w;
    a.h = h;
    a.mask.assign(static_cast<size_t>(w * h), 0);
    const double cx = (w - 1) / 2.0, cy = (h - 1) / 2.0;
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            const double dx = (x - cx) / (w / 2.0), dy = (y - cy) / (h / 2.0);
            a.mask[static_cast<size_t>(y * w + x)] = dx * dx + dy * dy <= 0.92 ? 1 : 0;
        }
    a.outside.assign(static_cast<size_t>((w + 2 * C::kRing) * (h + 2 * C::kRing)), WATER);
    return a;
}

static std::string planKey(const C::Plan &p)
{
    std::string out;
    for (const C::Cell &c : p.cells) {
        out += std::to_string(c.ground) + ":";
        for (int id : C::tileItems(c)) out += std::to_string(id) + ",";
        out += ";";
    }
    for (const C::RingCell &r : p.ring) {
        out += "r" + std::to_string(r.x) + "/" + std::to_string(r.y) + ":";
        for (int id : r.borders) out += std::to_string(id) + ",";
    }
    return out;
}

static bool inSet(int id, int base) { return id > base && id <= base + 12; }

static void testTexts()
{
    CHECK(C::text(C::Text::Menu) == "Save concept...", "menu en");
    CHECK(C::text(C::Text::Menu, "pt") == "Salvar conceito...", "menu pt");
    CHECK(C::text(C::Text::DialogTitle) == "Save concept from selection", "dialog title en");
    CHECK(C::text(C::Text::DialogTitle, "pt-BR") == "Salvar conceito da sele\xC3\xA7\xC3\xA3o", "dialog title pt");
    CHECK(C::text(C::Text::DialogHelp).find("grounds, decoration items, walls, loose items and their proportions") != std::string::npos,
          "the dialog says what is captured");
    CHECK(C::text(C::Text::DialogHelp, "pt").find("itens soltos") != std::string::npos, "pt help");
    CHECK(C::text(C::Text::Cancel, "pt") == "Cancelar" && C::text(C::Text::Save, "pt") == "Salvar", "buttons pt");
    CHECK(C::generateText(4) == "Generate 4\xC3\x97", "Generate 4x");
    CHECK(C::generateText(4, "pt") == "Gerar 4\xC3\x97", "Gerar 4x");
    CHECK(C::moreText(4) == "+4", "+4");
    CHECK(C::progressText(4, 35) == "Generating 4 variations in parallel\xE2\x80\xA6 35%", "progress en");
    CHECK(C::progressText(4, 135, "pt") == "Gerando 4 varia\xC3\xA7\xC3\xB5" "es em paralelo\xE2\x80\xA6 100%", "progress pt, capped");
    CHECK(C::confirmText(3) == "Confirm V3" && C::confirmText(2, "pt") == "Confirmar V2", "confirm");
    CHECK(C::errorText("few_tiles").find("25") != std::string::npos, "error en");
    CHECK(C::errorText("guard", "pt").find("8 x 8") != std::string::npos, "error pt");
    for (const char *code : {"name", "few_tiles", "many_tiles", "box", "mask", "empty", "concept", "guard", "schema", "json", "unknown"})
        CHECK(C::errorText(code) != code && C::errorText(code, "pt") != C::errorText(code), std::string("both texts of ") + code);
}

static void testNames()
{
    CHECK(C::conceptDir("/maps/world.otbm", "/u") == "/maps/world.concepts", "the folder next to the map");
    CHECK(C::conceptDir("C:\\maps\\my.map.otbm", "") == "C:\\maps/my.map.concepts", "a Windows path, the last dot only");
    CHECK(C::conceptDir("", "/home/me/.local/share/editor") == "/home/me/.local/share/editor/concepts", "no map file: user data");
    CHECK(C::conceptDir("", "").empty(), "nowhere");
    CHECK(C::conceptFile("/m/w.concepts", "P\xC3\xA2ntano") == "/m/w.concepts/pantano.json", "the file of a name");
    CHECK(C::conceptFile("/m/w.concepts", "!!!").empty(), "no word, no file");
    const std::vector<std::string> names{"swamp pantano", "cave", "P\xC3\xA2ntano escuro", "pantano"};
    const std::vector<std::string> m = C::matchNames(names, "pan");
    CHECK(m.size() == 3 && m[0] == "pantano" && m[1] == "P\xC3\xA2ntano escuro" && m[2] == "swamp pantano", "completion order");
    CHECK(C::matchNames(names, "").size() == 4, "an empty prompt lists all");
    CHECK(C::matchNames(names, "xyz").empty(), "no match");
    CHECK(C::promptConcept(names, "P\xC3\x82NTANO") == "pantano", "the prompt names a concept");
    CHECK(C::promptConcept(names, "pantano com rio").empty(), "a longer prompt is no concept");
}

static void testLearn(const Source &s, C::Concept &c)
{
    c = C::learn(s.tiles, "P\xC3\xA2ntano");
    CHECK(c.ok(), "learned: " + c.error);
    CHECK(c.word == "pantano", "the word");
    CHECK(c.groundTiles == s.w * s.h, "every tile counted");
    CHECK(c.grounds.size() == 3 && c.grounds[0].brush == "grass", "three grounds, grass first");
    int counts[3] = {0, 0, 0};
    for (int k : s.kind) ++counts[k];
    for (size_t g = 0; g < c.grounds.size(); ++g) {
        const int k = c.grounds[g].brush == "grass" ? 0 : c.grounds[g].brush == "moss" ? 1 : 2;
        CHECK(c.grounds[g].tiles == counts[k], "ground tiles of " + c.grounds[g].brush);
    }
    CHECK(c.grounds[0].ids.size() == 2 && c.grounds[0].ids[0].id == GRASS, "both grass ids, the common one first");
    CHECK(c.grounds[0].clump > 0.7, "grass is clumped");
    const int moss = c.grounds[1].brush == "moss" ? 1 : 2, mud = 3 - moss;
    CHECK(c.adjacencyOf(moss, mud) == 0.0 && c.adjacencyOf(0, moss) > 0.5, "moss and mud never met");
    CHECK(c.borderItems > 0, "border pieces counted and left out");
    bool tree = false, bush = false, flower = false, pair = false, border = false;
    for (const C::StackPart &st : c.stacks) {
        if (st.ids == std::vector<int>{TREE}) tree = st.kind == "decor" && st.block && st.group == "doodad:Trees";
        if (st.ids == std::vector<int>{BUSH}) bush = st.kind == "decor" && !st.block;
        if (st.ids == std::vector<int>{FLOWER} && st.ground == 0) flower = st.kind == "loose" && st.group == "item:320";
        if (st.ids == std::vector<int>{STONE, FLOWER}) pair = st.kind == "loose" && st.ground == mud;
        for (int id : st.ids) border = border || id == 202 || id == WALL_H;
    }
    CHECK(tree && bush && flower && pair, "decoration and loose stacks with their kinds");
    CHECK(!border, "no border piece and no wall in a stack");
    CHECK(c.walls.size() == 1 && c.walls[0].brush == "stone wall" && c.walls[0].tiles == 15, "the wall");
    CHECK(std::abs(c.walls[0].run - 15.0 / 4.0) < 1e-9, "four runs");
    CHECK(c.walls[0].pieces.count("horizontal") && c.walls[0].pieces.at("horizontal")[0].id == WALL_H
              && c.walls[0].pieces.count("vertical") && c.walls[0].pieces.at("vertical")[0].id == WALL_V,
          "the piece of each wall id");
    CHECK(!c.guard.empty() && !c.guardCapped, "the copy guard holds the source's windows");
    CHECK(std::is_sorted(c.guard.begin(), c.guard.end()), "the guard is sorted");
    const std::vector<std::string> lines = C::summary(c), pt = C::summary(c, "pt");
    CHECK(lines.size() >= 5 && lines.back().find("no position") != std::string::npos, "summary");
    CHECK(pt[1].find("Ch\xC3\xA3os:") == 0, "summary in pt-BR");
}

static void testGenerate(const Source &s, const C::Concept &c)
{
    const ct::GroundTable table = makeTable();
    const C::Area area = makeArea(36, 28);
    C::Options o;
    const std::vector<uint32_t> seeds = C::variationSeeds(47u, 0, C::kVariations);
    CHECK(seeds.size() == 4 && std::set<uint32_t>(seeds.begin(), seeds.end()).size() == 4, "four seeds");
    const std::vector<uint32_t> more = C::variationSeeds(47u, 4, 4);
    CHECK(std::set<uint32_t>(more.begin(), more.end()).size() == 4 && std::find(seeds.begin(), seeds.end(), more[0]) == seeds.end(),
          "+4 gives four new seeds");
    CHECK(C::variationSeeds(47u, 0, 4) == seeds, "seeds are deterministic");

    std::vector<C::Plan> plans;
    for (uint32_t seed : seeds) {
        o.seed = seed;
        plans.push_back(C::generate(c, area, &table, o));
    }
    int mask = 0;
    for (uint8_t m : area.mask) mask += m;
    const int moss = c.grounds[1].brush == "moss" ? 1 : 2, mud = 3 - moss;
    for (size_t v = 0; v < plans.size(); ++v) {
        const C::Plan &p = plans[v];
        const std::string tag = " (V" + std::to_string(v + 1) + ")";
        CHECK(p.ok, "generated" + tag + ": " + p.error);
        if (!p.ok) continue;
        CHECK(p.tiles == mask, "every mask tile" + tag);
        // nothing off the mask
        bool off = false;
        for (int y = 0; y < area.h; ++y)
            for (int x = 0; x < area.w; ++x) {
                const C::Cell &cell = p.at(x, y);
                const bool m = area.mask[static_cast<size_t>(y * area.w + x)] != 0;
                if (m != cell.in || (!m && (cell.ground || !cell.items.empty() || !cell.borders.empty()))) off = true;
            }
        for (const C::RingCell &r : p.ring)
            if (r.x >= 0 && r.y >= 0 && r.x < area.w && r.y < area.h && area.mask[static_cast<size_t>(r.y * area.w + r.x)]) off = true;
        CHECK(!off, "nothing off the mask" + tag);
        // shares within tolerance
        for (size_t g = 0; g < c.grounds.size(); ++g)
            CHECK(std::abs(p.share(static_cast<int>(g)) - c.grounds[g].share) <= 0.04,
                  "share of " + c.grounds[g].brush + tag + ": " + std::to_string(p.share(static_cast<int>(g))) + " vs "
                      + std::to_string(c.grounds[g].share));
        const double decor = static_cast<double>(p.decorTiles) / p.tiles, loose = static_cast<double>(p.looseTiles) / p.tiles;
        CHECK(std::abs(decor - c.kindDensity("decor")) <= 0.035, "decoration density" + tag + ": " + std::to_string(decor)
                                                                     + " vs " + std::to_string(c.kindDensity("decor")));
        CHECK(std::abs(loose - c.kindDensity("loose")) <= 0.035, "loose density" + tag + ": " + std::to_string(loose) + " vs "
                                                                   + std::to_string(c.kindDensity("loose")));
        const double wall = static_cast<double>(p.wallTiles) / p.tiles;
        CHECK(p.wallTiles > 0 && std::abs(wall - c.walls[0].share) <= 0.01, "wall share" + tag);
        // the right items on the right ground, blocking items apart, moss and mud apart, walls with their pieces
        bool wrong = false, touching = false, blockNear = false, mossMud = false;
        for (int y = 0; y < area.h; ++y)
            for (int x = 0; x < area.w; ++x) {
                const C::Cell &cell = p.at(x, y);
                if (!cell.in) continue;
                for (int id : cell.items) {
                    if (id == BUSH && cell.kind != moss) wrong = true;
                    if ((id == TREE || id == TREE2) && cell.kind != 0) wrong = true;
                    if (id == STONE && cell.kind != mud) wrong = true;
                    if (id == WALL_V && !(y > 0 && p.at(x, y - 1).wall) && !(y + 1 < area.h && p.at(x, y + 1).wall)) wrong = true;
                }
                const bool block = std::find(cell.items.begin(), cell.items.end(), TREE) != cell.items.end()
                                   || std::find(cell.items.begin(), cell.items.end(), TREE2) != cell.items.end();
                for (int dy = -1; dy <= 1; ++dy)
                    for (int dx = -1; dx <= 1; ++dx) {
                        if (!dx && !dy) continue;
                        const int nx = x + dx, ny = y + dy;
                        if (nx < 0 || ny < 0 || nx >= area.w || ny >= area.h || !p.at(nx, ny).in) continue;
                        const C::Cell &nc = p.at(nx, ny);
                        const bool nb = std::find(nc.items.begin(), nc.items.end(), TREE) != nc.items.end()
                                        || std::find(nc.items.begin(), nc.items.end(), TREE2) != nc.items.end();
                        if (block && (nb || nc.wall)) blockNear = true;
                        if (cell.wall && nc.wall && dx && dy && !p.at(x + dx, y).wall && !p.at(x, y + dy).wall) touching = true;
                        if ((dx == 0 || dy == 0) && ((cell.kind == moss && nc.kind == mud) || (cell.kind == mud && nc.kind == moss)))
                            mossMud = true;
                    }
            }
        CHECK(!wrong, "items stay on their ground" + tag);
        CHECK(!blockNear, "blocking items never side by side" + tag);
        CHECK(!touching, "wall runs never touch" + tag);
        CHECK(!mossMud, "moss and mud kept apart" + tag);
        // no 8 x 8 window of the source
        CHECK(!C::copiesSource(p, s.codes, s.w, s.h), "copy guard" + tag);
        // borders against the water round the area and between the new grounds
        int ringBordered = 0, checked = 0;
        bool badRing = false, badInner = false;
        for (const C::RingCell &r : p.ring) {
            if (!r.borders.empty()) ++ringBordered;
            // the water west of a mask tile gets that tile's ground's east piece (slot 2)
            const int ex = r.x + 1, ey = r.y;
            if (ex >= 0 && ey >= 0 && ex < area.w && ey < area.h && p.at(ex, ey).in) {
                const int k = p.at(ex, ey).kind;
                const int base = c.grounds[static_cast<size_t>(k)].brush == "grass" ? 200 : c.grounds[static_cast<size_t>(k)].brush == "moss" ? 220 : 240;
                bool any = false;
                for (int id : r.borders) any = any || inSet(id, base);
                if (!any) badRing = true;
                ++checked;
            }
        }
        for (int y = 1; y + 1 < area.h; ++y)
            for (int x = 1; x + 1 < area.w; ++x) {
                const C::Cell &cell = p.at(x, y);
                if (!cell.in || cell.kind != moss) continue;
                const C::Cell &e = p.at(x + 1, y), &n = p.at(x, y - 1), &so = p.at(x, y + 1);
                if (e.in && e.kind == 0 && !(n.in && n.kind == 0) && !(so.in && so.kind == 0)
                    && std::find(cell.borders.begin(), cell.borders.end(), 202) == cell.borders.end())
                    badInner = true;
            }
        CHECK(ringBordered > 0 && checked > 0 && !badRing, "the water next to the area is bordered" + tag);
        CHECK(!badInner, "grass borders on moss" + tag);
        CHECK(p.borderPieces > 0 && !p.log.empty(), "border count and log" + tag);
    }
    // four different plans
    for (size_t a = 0; a < plans.size(); ++a)
        for (size_t b = a + 1; b < plans.size(); ++b) {
            int diff = 0;
            for (size_t i = 0; i < plans[a].cells.size(); ++i)
                if (plans[a].cells[i].in && plans[a].cells[i].kind != plans[b].cells[i].kind) ++diff;
            CHECK(diff * 100 >= mask * 15, "V" + std::to_string(a + 1) + " and V" + std::to_string(b + 1) + " differ ("
                                                + std::to_string(diff) + " of " + std::to_string(mask) + ")");
        }
    // the same seed gives the same plan; the worker threads give the same plans
    o.seed = seeds[1];
    CHECK(planKey(C::generate(c, area, &table, o)) == planKey(plans[1]), "deterministic per seed");
    std::vector<C::Plan> threaded(4);
    std::vector<std::thread> workers;
    for (size_t k = 0; k < 4; ++k)
        workers.emplace_back([&, k]() {
            C::Options ok;
            ok.seed = seeds[k];
            threaded[k] = C::generate(c, area, &table, ok);
        });
    for (std::thread &t : workers) t.join();
    bool same = true;
    for (size_t k = 0; k < 4; ++k) same = same && planKey(threaded[k]) == planKey(plans[k]);
    CHECK(same, "four worker threads give the four plans");
    // no border table: no borders, the same layout
    const C::Plan bare = C::generate(c, area, nullptr, o);
    bool layoutSame = bare.ok && bare.ring.empty() && bare.borderPieces == 0;
    for (size_t i = 0; i < bare.cells.size() && layoutSame; ++i)
        layoutSame = bare.cells[i].ground == plans[1].cells[i].ground && bare.cells[i].items == plans[1].cells[i].items;
    CHECK(layoutSame, "without a border table only the borders are missing");
    // a whole box with no map round it, and the decoration density factor
    C::Area box;
    box.w = 30;
    box.h = 20;
    C::Options dense;
    dense.seed = 5;
    dense.density = 0.0;
    const C::Plan none = C::generate(c, box, &table, dense);
    CHECK(none.ok && none.tiles == 600 && none.decorTiles == 0 && none.looseTiles == 0, "density 0: no stacks");
    // the source box itself gets a new layout, never its own windows
    C::Area own;
    own.w = s.w;
    own.h = s.h;
    o.seed = 99;
    const C::Plan again = C::generate(c, own, &table, o);
    CHECK(again.ok && !C::copiesSource(again, s.codes, s.w, s.h), "the source's own box: no copy");
}

static void testGuard(const C::Concept &c)
{
    const C::Area area = makeArea(30, 24);
    C::Concept open = c;
    open.guard.clear();
    C::Options o;
    o.seed = 7;
    const C::Plan first = C::generate(open, area, nullptr, o);
    CHECK(first.ok && first.tries == 1, "no guard: one try");
    C::Concept guarded = open;
    guarded.guard = C::detail::windowHashes(C::detail::planCodes(first), area.w, area.h);
    CHECK(!guarded.guard.empty(), "the plan has windows to guard");
    const C::Plan second = C::generate(guarded, area, nullptr, o);
    CHECK(second.ok && second.tries > 1, "the guard made it again");
    CHECK(planKey(second) != planKey(first), "a new layout");
    CHECK(!C::copiesSource(second, C::detail::planCodes(first), area.w, area.h), "no window of the guarded plan");
    CHECK(second.log.back().find("copy guard") != std::string::npos, "the log says so");
    // windows of one tile repeated are no layout
    const std::vector<uint32_t> flat(100, 7u);
    CHECK(C::detail::windowHashes(flat, 10, 10).empty(), "a uniform window is not guarded");
}

static void testJson(const C::Concept &c)
{
    const std::string json = C::conceptJson(c);
    CHECK(json.find("\"schema\": \"cinders-concept/1\"") != std::string::npos, "schema");
    CHECK(json.find("\"x\"") == std::string::npos && json.find("1000") == std::string::npos, "no position in the file");
    const C::Concept back = C::parseConcept(json);
    CHECK(back.ok(), "read back: " + back.error);
    CHECK(C::conceptJson(back) == json, "round trip");
    CHECK(back.guard == c.guard && back.stacks.size() == c.stacks.size() && back.walls.size() == c.walls.size(), "every part");
    const ct::GroundTable table = makeTable();
    const C::Area area = makeArea(24, 20);
    C::Options o;
    o.seed = 3;
    CHECK(planKey(C::generate(back, area, &table, o)) == planKey(C::generate(c, area, &table, o)), "the same plans from the file");
    CHECK(C::parseConcept("{oops").error == "json", "bad JSON");
    CHECK(C::parseConcept("{}").error == "schema", "not a concept");
    CHECK(C::parseConcept("{\"schema\":\"cinders-concept/1\",\"name\":\"a\",\"grounds\":[]}").error == "concept", "no ground");
    CHECK(C::parseConcept("{\"schema\":\"cinders-concept/1\",\"name\":\"!!\",\"grounds\":[{\"brush\":\"g\",\"ids\":[[5,1]]}]}").error == "name",
          "no word");
    const C::Concept bad = C::parseConcept("{\"schema\":\"cinders-concept/1\",\"name\":\"b\",\"grounds\":[{\"brush\":\"g\",\"ids\":[[5,1],[0,3],[70000,1]]}],"
                                           "\"stacks\":[{\"ground\":4,\"ids\":[9]},{\"ground\":0,\"ids\":[]}],\"adjacency\":[[0,0,1]]}");
    CHECK(bad.ok() && bad.grounds[0].ids.size() == 1 && bad.stacks.empty() && bad.adjacency.empty(), "bad parts are dropped");
}

// a user concept file of O883's concept editor (cindersconceptstore.h) in the same <map>.concepts/ folder
static void testUserFile()
{
    const std::string user =
        "{\"format\": \"cinders-concept\", \"version\": 1, \"key\": \"abandoned\", \"kind\": \"patch\", "
        "\"names\": {\"en\": \"abandoned\", \"pt\": \"abandonadas\"}, \"words\": [\"abandoned\", \"abandonadas\"], "
        "\"grounds\": [[GROUND_A, 1], [GROUND_B, 3]], \"doodads\": [[2250, 2], [2251, 2]], \"walls\": [[1025, 1]], "
        "\"creatures\": [], \"density\": 0.1, \"share\": 0.3, \"width\": 3, \"colour\": \"#808080\", \"future\": 7}";
    std::string text = user;
    text.replace(text.find("GROUND_A"), 8, std::to_string(GRASS));
    text.replace(text.find("GROUND_B"), 8, std::to_string(MOSS));
    const C::Concept c = C::parseConcept(text);
    CHECK(c.ok(), "user file read: " + c.error);
    CHECK(c.word == "abandoned" && c.name == "abandoned", "user file name");
    CHECK(c.grounds.size() == 2 && c.grounds[0].ids[0].id == MOSS && c.grounds[1].ids[0].id == GRASS, "user grounds by weight");
    CHECK(c.grounds.size() == 2 && c.grounds[0].share > 0.74 && c.grounds[0].share < 0.76, "user ground share");
    CHECK(c.stacks.size() == 4 && c.stacks[0].density > 0.049 && c.stacks[0].density < 0.051, "user doodads on every ground");
    CHECK(c.extra.has("walls") && c.extra.has("kind") && c.extra.has("words") && c.extra.has("future"), "user keys kept");
    const std::string json = C::conceptJson(c);
    CHECK(json.find("\"format\": \"cinders-concept\"") != std::string::npos && json.find("\"future\": 7") != std::string::npos,
          "written with the shared format and the kept keys");
    const C::Concept back = C::parseConcept(json);
    CHECK(back.ok() && back.extra.has("future") && back.grounds.size() == 2, "the learned file keeps the kept keys");
    const ct::GroundTable table = makeTable();
    C::Options o;
    o.seed = 2;
    CHECK(C::generate(c, makeArea(20, 16), &table, o).ok, "a user concept makes variations");
    CHECK(C::parseConcept("{\"format\": \"cinders-concept\", \"version\": 2, \"key\": \"x\"}").error == "schema", "newer user file");
    CHECK(C::parseConcept("{\"format\": \"cinders-concept\", \"key\": \"deco\", \"kind\": \"decoration\", \"doodads\": [[2250, 1]]}").error
              == "concept",
          "a user file with no ground");
}

static void testErrors(const Source &s, const C::Concept &c)
{
    std::vector<csel::Tile> few(s.tiles.begin(), s.tiles.begin() + 10);
    CHECK(C::learn(few, "a").error == "few_tiles", "too few tiles");
    CHECK(C::learn(s.tiles, "!!!").error == "name", "a name without a letter");
    C::Area big;
    big.w = 600;
    big.h = 10;
    CHECK(C::generate(c, big, nullptr, C::Options()).error == "box", "too wide");
    C::Area many;
    many.w = 400;
    many.h = 400;
    CHECK(C::generate(c, many, nullptr, C::Options()).error == "box", "too many tiles");
    C::Area wrong;
    wrong.w = 10;
    wrong.h = 10;
    wrong.mask.assign(50, 1);
    CHECK(C::generate(c, wrong, nullptr, C::Options()).error == "mask", "mask size");
    wrong.mask.assign(100, 0);
    CHECK(C::generate(c, wrong, nullptr, C::Options()).error == "empty", "empty mask");
    wrong.mask.clear();
    wrong.outside.assign(3, 0);
    CHECK(C::generate(c, wrong, nullptr, C::Options()).error == "mask", "outside size");
    C::Concept none;
    none.error = "few_tiles";
    CHECK(C::generate(none, makeArea(10, 10), nullptr, C::Options()).error == "few_tiles", "a concept with an error");
}

int main()
{
    testTexts();
    testNames();
    const Source s = makeSource();
    C::Concept c;
    testLearn(s, c);
    if (c.ok()) {
        testGenerate(s, c);
        testGuard(c);
        testJson(c);
        testErrors(s, c);
    }
    testUserFile();
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("concept core: all checks passed\n");
    return 0;
}
