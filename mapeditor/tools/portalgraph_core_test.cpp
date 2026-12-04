// Test of the teleport and stairs graph of the map editor: cindersportalgraph.h (with cindersjson.h and
// cinderstilecore.h of 0040). Synthetic worlds only: a town with a mine, a trap pit, an orphan isle, a touching
// market, broken links, a link onto itself, teleports in a circle, one-way circles, link ends outside every area,
// temples outside the areas, no temple, bad boxes and foot joins, the DOT and JSON texts, and 3000 areas under a
// time budget. Run from the repository root.

#include "cindersportalgraph.h"

#include <chrono>
#include <cstdio>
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

namespace P = cinders_portalgraph;

static P::Pos at(int x, int y, int z) { return P::Pos{x, y, z}; }
static P::Area area(const std::string &n, P::Pos a, P::Pos b) { return P::Area{n, a, b}; }
static P::Link link(P::Pos f, P::Pos t, P::LinkKind k, bool two = false, const std::string &name = "")
{
    P::Link l;
    l.from = f;
    l.to = t;
    l.kind = k;
    l.twoWay = two;
    l.name = name;
    return l;
}

static P::TileState tiles(int x, int y, int z)
{
    if (x == 700 && y == 700 && z == 7) return P::NoTile;
    if (x == 701 && y == 701 && z == 7) return P::Blocked;
    return P::Walkable;
}

static const P::Finding *find(const P::Graph &g, const std::string &code, int node = -2, int linkIdx = -2)
{
    for (const P::Finding &f : g.findings)
        if (f.code == code && (node == -2 || f.node == node) && (linkIdx == -2 || f.link == linkIdx)) return &f;
    return nullptr;
}

static P::Input world()
{
    P::Input in;
    in.areas = {area("Cinderhold", at(0, 0, 7), at(99, 99, 7)),      area("Old Mine", at(200, 0, 8), at(260, 60, 8)),
                area("Deep Mine", at(200, 0, 9), at(260, 60, 9)),    area("Pit", at(300, 0, 9), at(320, 20, 9)),
                area("Lost Isle", at(500, 500, 7), at(520, 520, 7)), area("Market", at(100, 0, 7), at(150, 50, 7))};
    in.temples = {{"Cinderhold", at(50, 50, 7)}};
    in.links = {
        link(at(60, 60, 7), at(210, 10, 8), P::LinkKind::Stairs, true),       // 0
        link(at(220, 20, 8), at(220, 20, 9), P::LinkKind::Ladder, true),      // 1
        link(at(230, 30, 9), at(305, 5, 9), P::LinkKind::Hole),               // 2 into the pit
        link(at(505, 505, 7), at(50, 51, 7), P::LinkKind::Teleport),          // 3 out of the isle only
        link(at(120, 10, 7), at(700, 700, 7), P::LinkKind::Teleport, false, "void"), // 4 no tile
        link(at(121, 10, 7), at(701, 701, 7), P::LinkKind::Teleport),         // 5 blocked
        link(at(130, 30, 7), at(130, 30, 7), P::LinkKind::Teleport),          // 6 onto itself
        link(at(140, 40, 7), at(141, 40, 7), P::LinkKind::Teleport),          // 7 a circle of two
        link(at(141, 40, 7), at(140, 40, 7), P::LinkKind::Teleport),          // 8
    };
    return in;
}

static void testEmpty()
{
    const P::Graph g = P::build(P::Input{});
    CHECK(g.nodes.empty() && g.edges.empty() && g.findings.empty() && g.notes.empty(), "empty input");
    CHECK(g.dot() == "digraph portals {\n}\n", "empty dot");
    CHECK(g.json() == "{\"nodes\":[],\"edges\":[],\"findings\":[]}", "empty json: " + g.json());
    CHECK(g.pathText(0).empty(), "no node");
}

static void testWorld()
{
    const P::Input in = world();
    const P::Graph g = P::build(in, tiles);
    const int town = g.nodeByName("Cinderhold"), mine = g.nodeByName("Old Mine"), deep = g.nodeByName("Deep Mine");
    const int pit = g.nodeByName("Pit"), isle = g.nodeByName("Lost Isle"), market = g.nodeByName("Market");
    CHECK(g.nodes.size() == 6, "six areas, no extra node: " + std::to_string(g.nodes.size()));
    CHECK(g.nodes[size_t(town)].towns.size() == 1 && g.nodes[size_t(town)].hops == 0, "the temple is in the town");
    CHECK(g.nodes[size_t(market)].hops == 0 && g.nodes[size_t(market)].reachable, "the market joins on foot");
    CHECK(g.nodes[size_t(mine)].hops == 1 && g.nodes[size_t(deep)].hops == 2 && g.nodes[size_t(pit)].hops == 3, "hops");
    CHECK(g.pathText(pit) == "Cinderhold -> Old Mine (stairs) -> Deep Mine (ladder) -> Pit (hole)", "path: " + g.pathText(pit));
    CHECK(g.pathText(pit, true) == "Cinderhold -> Old Mine (escada) -> Deep Mine (escada de mão) -> Pit (buraco)", "path pt");
    CHECK(g.pathText(market) == "Cinderhold -> Market (on foot)", "foot path");
    CHECK(g.pathText(isle) == "unreachable" && g.pathText(isle, true) == "inalcançável", "unreachable path");

    const P::Finding *trap = find(g, "ONE_WAY_TRAP", pit);
    CHECK(g.count("ONE_WAY_TRAP") == 1 && trap && trap->severity == P::Severity::Error, "the pit is a trap");
    CHECK(trap && trap->en == "\"Pit\" can be entered but no way leads back to a temple", "trap text");
    CHECK(trap && trap->pt == "\"Pit\" tem entrada mas nenhum caminho volta a um templo", "trap text pt");
    CHECK(g.count("ORPHAN") == 1 && find(g, "ORPHAN", isle), "the isle is an orphan");
    CHECK(g.nodes[size_t(isle)].canReturn && !g.nodes[size_t(isle)].reachable, "the isle can go home but not be reached");

    const P::Finding *nt = find(g, "LINK_NO_TILE", -1, 4);
    CHECK(nt && nt->en == "teleport \"void\" at 120,10,7 leads to 700,700,7: there is no tile", "no tile text: " + (nt ? nt->en : ""));
    CHECK(nt && nt->pt == "teleporte \"void\" em 120,10,7 leva para 700,700,7: não há piso", "no tile pt");
    CHECK(find(g, "LINK_BLOCKED", -1, 5), "blocked destination");
    CHECK(g.linkEdge[4] == -1 && g.linkEdge[5] == -1 && g.linkEdge[6] == -1, "broken links are no edges");
    CHECK(find(g, "LINK_SELF", -1, 6), "a link onto itself");
    const P::Finding *loop = find(g, "TELEPORT_LOOP");
    CHECK(g.count("TELEPORT_LOOP") == 1 && loop && loop->link == 7, "one teleport loop, by its lowest link");
    CHECK(loop && loop->en.find("circle of 2 teleports") != std::string::npos, "loop text");
    CHECK(g.count("TELEPORT_CHAIN") == 2, "each teleport of the circle lands on the other");
    CHECK(g.count("ONE_WAY_LOOP") == 0, "the circle stays in one area: no node loop");

    CHECK(g.findings.front().severity == P::Severity::Error && g.findings.back().severity == P::Severity::Info, "sorted");
    CHECK(g.errors == 5 && g.warnings == 1 && g.infos == 2, "counts: " + g.summary());
    CHECK(g.summary(true).find("5 erros, 1 avisos") != std::string::npos, "summary pt");

    const std::string dot = g.dot();
    CHECK(dot.find("  n0 [label=\"Cinderhold\" shape=box style=bold];\n") != std::string::npos, "dot temple node");
    CHECK(dot.find("  n0 -> n1 [label=\"stairs\" dir=both];\n") != std::string::npos, "dot two-way edge");
    CHECK(dot.find("  n2 -> n3 [label=\"hole\"];\n") != std::string::npos, "dot one-way edge");
    CHECK(dot.find("  n0 -> n5 [label=\"foot\" dir=both style=dotted];\n") != std::string::npos, "dot foot edge");
    CHECK(dot.find("n3 [label=\"Pit\" color=red]") != std::string::npos, "the trap is red");
    const std::string js = g.json();
    CHECK(js.find("{\"id\":3,\"name\":\"Pit\",\"kind\":\"area\",\"towns\":[],\"box\":[300,0,9,320,20,9],\"hops\":3,\"reachable\":true,\"canReturn\":false,\"path\":[0,1,2,3]}")
              != std::string::npos,
          "json node");
    CHECK(js.find("{\"from\":0,\"to\":1,\"kind\":\"stairs\",\"link\":0,\"twoWay\":true,\"foot\":false}") != std::string::npos, "json edge");
    CHECK(js.find("\"code\":\"ONE_WAY_TRAP\"") != std::string::npos, "json finding");
    CHECK(P::build(in, tiles).json() == js, "deterministic");
}

static void testNoCallback()
{
    const P::Graph g = P::build(world());
    CHECK(g.count("LINK_NO_TILE") == 0 && g.count("LINK_BLOCKED") == 0, "no callback: no destination check");
    CHECK(!g.notes.empty() && g.notes[0].find("no tile callback") == 0, "named in the notes");
    const int out = g.nodeByName("outside floor 7");
    CHECK(out >= 0 && find(g, "ONE_WAY_TRAP", out), "unchecked links into nowhere make an outside trap");
}

static void testOneWayLoopAndOutside()
{
    P::Input in;
    in.areas = {area("A", at(0, 0, 7), at(9, 9, 7)), area("B", at(20, 0, 7), at(29, 9, 7)), area("C", at(40, 0, 7), at(49, 9, 7))};
    in.temples = {{"Ashgate", at(5, 5, 7)}};
    in.links = {link(at(1, 1, 7), at(21, 1, 7), P::LinkKind::Teleport), link(at(22, 2, 7), at(41, 1, 7), P::LinkKind::Teleport),
                link(at(42, 2, 7), at(2, 2, 7), P::LinkKind::Teleport), link(at(3, 3, 7), at(900, 900, 6), P::LinkKind::Hole)};
    const P::Graph g = P::build(in, [](int, int, int) { return P::Walkable; });
    const P::Finding *l = find(g, "ONE_WAY_LOOP");
    CHECK(g.count("ONE_WAY_LOOP") == 1 && l && l->en == "one-way links make a circle: \"A\", \"B\", \"C\"", "a one-way circle");
    CHECK(l && l->pt == "ligações de mão única formam um círculo: \"A\", \"B\", \"C\"", "circle pt");
    CHECK(g.count("ONE_WAY_TRAP") == 1 && find(g, "ONE_WAY_TRAP", g.nodeByName("outside floor 6")), "the hole into nowhere");
    CHECK(g.nodes[size_t(g.nodeByName("C"))].canReturn, "the circle leads home");
}

static void testTemples()
{
    P::Input in;
    in.areas = {area("Hunt", at(0, 0, 8), at(10, 10, 8))};
    in.temples = {{"Ashgate", at(100, 100, 7)}, {"Emberfall", at(300, 300, 7)}};
    in.links = {link(at(100, 100, 7), at(5, 5, 8), P::LinkKind::Stairs, true)};
    const P::Graph g = P::build(in, [](int, int, int) { return P::Walkable; });
    CHECK(g.nodeByName("Ashgate temple") == 1 && g.nodeByName("Emberfall temple") == 2, "temple nodes outside areas");
    CHECK(g.nodes[0].hops == 1 && g.pathText(0) == "Ashgate temple -> Hunt (stairs)", "path from a temple node: " + g.pathText(0));
    CHECK(g.nodes[1].kind == P::NodeKind::Temple && g.count("ORPHAN") == 0, "a lone temple is no orphan");
    CHECK(g.nodes.size() == 3 && g.nodeByName("outside floor 7") < 0, "stairs on the temple tile start at the temple node");
    // stairs one tile beside the temple start outside every area: an outside node no temple reaches
    in.links[0].from = at(100, 101, 7);
    const P::Graph g2 = P::build(in, [](int, int, int) { return P::Walkable; });
    const int out = g2.nodeByName("outside floor 7");
    CHECK(out == 3 && find(g2, "ORPHAN", out) && find(g2, "ORPHAN", 0), "the outside node and the hunt are orphans");
}

static void testNoTempleAndBadInput()
{
    P::Input in;
    in.areas = {area("", at(5, 5, 7), at(0, 0, 7)), area("Dup", at(10, 0, 7), at(12, 2, 7)), area("Dup", at(30, 0, 7), at(31, 1, 7))};
    in.footJoins = {{"Dup", "Nowhere"}, {"Dup", "Dup"}};
    const P::Graph g = P::build(in);
    CHECK(g.notes.size() == 6, "swapped box, no name, two names alike, two bad joins, no temple: " + std::to_string(g.notes.size()));
    CHECK(g.nodes[0].name == "area 0" && g.nodes[0].min.x == 0 && g.nodes[0].max.x == 5, "box fixed");
    CHECK(g.count("ORPHAN") == 0 && g.count("ONE_WAY_TRAP") == 0, "no temple: no reach findings");
    // a foot join by name
    P::Input j;
    j.areas = {area("A", at(0, 0, 7), at(5, 5, 7)), area("B", at(50, 50, 7), at(55, 55, 7))};
    j.temples = {{"T", at(1, 1, 7)}};
    j.footJoins = {{"B", "A"}};
    const P::Graph gj = P::build(j);
    CHECK(gj.nodes[1].reachable && gj.nodes[1].hops == 0 && gj.edges.size() == 1 && gj.edges[0].foot, "joined by name");
    P::Options o;
    o.joinTouching = false;
    P::Input t;
    t.areas = {area("A", at(0, 0, 7), at(5, 5, 7)), area("B", at(6, 0, 7), at(9, 5, 7))};
    t.temples = {{"T", at(1, 1, 7)}};
    CHECK(P::build(t).nodes[1].reachable && !P::build(t, {}, o).nodes[1].reachable, "touching boxes join unless switched off");
}

static void testBig()
{
    P::Input in;
    const int N = 3000;
    for (int i = 0; i < N; ++i) in.areas.push_back(area("A" + std::to_string(i), at(i * 20, 0, 7), at(i * 20 + 10, 10, 7)));
    in.temples = {{"T", at(1, 1, 7)}};
    for (int i = 0; i + 1 < N; ++i) in.links.push_back(link(at(i * 20 + 5, 5, 7), at((i + 1) * 20 + 1, 1, 7), P::LinkKind::Teleport, i % 2 == 0));
    // a long teleport chain landing on teleports
    for (int i = 0; i < 200; ++i) in.links.push_back(link(at(i * 20 + 7, 7, 7), at((i + 1) * 20 + 7, 7, 7), P::LinkKind::Teleport));
    const auto t0 = std::chrono::steady_clock::now();
    const P::Graph g = P::build(in, [](int, int, int) { return P::Walkable; });
    const std::string js = g.json();
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("3000 areas, %zu links: %.3f s, %s\n", in.links.size(), s, g.summary().c_str());
    CHECK(s < kBudget, "under the time budget: " + std::to_string(s) + " s");
    CHECK(g.nodes[size_t(N - 1)].reachable && g.nodes[size_t(N - 1)].hops == N - 1, "the far end is reached");
    CHECK(g.count("TELEPORT_CHAIN") == 199 && g.count("TELEPORT_LOOP") == 0, "a chain of 200, no loop");
}

int main()
{
    testEmpty();
    testWorld();
    testNoCallback();
    testOneWayLoopAndOutside();
    testTemples();
    testNoTempleAndBadInput();
    testBig();
    CHECK(std::string(P::panelTitle().pt) == "Grafo de teleportes e escadas...", "panel title");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("portalgraph core: all checks passed\n");
    return 0;
}
