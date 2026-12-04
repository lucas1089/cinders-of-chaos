// Test of the symmetry painting core of the map editor: cindersmirror.h (with cinderstilecore.h and cindersjson.h).
// Synthetic tables only: one border set, one wall brush with every slot and one with half slots only, rotate cycles.

#include "cindersmirror.h"

#include <algorithm>
#include <cstdio>
#include <map>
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
namespace M = cinders_mirror;

static int get(std::map<std::pair<int, int>, int> &m, int x, int y) { return m[{x, y}]; }

static std::pair<int, int> turnSide(M::Transform t, std::pair<int, int> s)
{
    const M::Point p = M::apply(t, M::Centre::tile(0, 0), s.first, s.second);
    return {p.x, p.y};
}

static M::Tables tables()
{
    M::Tables t;
    M::BorderSet b{};
    for (int i = 1; i < 13; ++i) b[static_cast<size_t>(i)] = 1000 + i;
    t.borders.push_back(b);
    M::BorderSet partial{};
    partial[2] = 2002; // only an east piece: no west to mirror into
    t.borders.push_back(partial);
    M::WallBrush full;
    for (int s = 0; s < 16; ++s) full[static_cast<size_t>(s)] = {3000 + s, 3100 + s};
    t.walls.push_back(full);
    M::WallBrush half; // pole, corner, horizontal, vertical only
    half[0] = {4000};
    half[3] = {4003};
    half[6] = {4006};
    half[9] = {4009};
    t.walls.push_back(half);
    t.rotate.push_back({{5000, 5001, 5002, 5003}, 0}); // a chair facing n, e, s, w
    t.rotate.push_back({{5100, 5101}, 0});             // a bench along y, then along x
    t.rotate.push_back({{5200, 5201, 5202}, 0});       // bad: three
    t.rotate.push_back({{5000, 5300}, 0});             // bad: 5000 twice
    return t;
}

int main()
{
    const M::Mirror mir(tables());
    CHECK(mir.errors().size() == 2, "two bad rotate cycles named");

    // every border slot against the sides the piece names, under every transform
    const M::Transform all[] = {M::Transform::MirrorX, M::Transform::MirrorY, M::Transform::Turn90, M::Transform::Turn180,
                                M::Transform::Turn270};
    for (M::Transform t : all) {
        const auto perm = M::borderPerm(t);
        std::set<int> seen;
        for (int i = 1; i < 13; ++i) {
            const int j = perm[static_cast<size_t>(i)];
            seen.insert(j);
            std::set<std::pair<int, int>> want, got;
            for (auto s : T::pieceSides(T::slotNames()[static_cast<size_t>(i)])) want.insert(turnSide(t, s));
            for (auto s : T::pieceSides(T::slotNames()[static_cast<size_t>(j)])) got.insert(s);
            CHECK(want == got, std::string("border slot ") + T::slotNames()[static_cast<size_t>(i)]);
            const M::ItemResult r = mir.item(1000 + i, t);
            CHECK(r.ok && r.id == 1000 + j && r.kind == M::Kind::Border, "border piece id by slot");
        }
        CHECK(seen.size() == 12, "a permutation");
    }
    // the pairs named in the task, by name
    auto slot = [](const char *n) { return T::borderSlot(n); };
    const auto px = M::borderPerm(M::Transform::MirrorX), py = M::borderPerm(M::Transform::MirrorY);
    const char *xs[][2] = {{"e", "w"}, {"cne", "cnw"}, {"cse", "csw"}, {"dne", "dnw"}, {"dse", "dsw"}};
    for (auto &p : xs) CHECK(px[static_cast<size_t>(slot(p[0]))] == slot(p[1]) && px[static_cast<size_t>(slot(p[1]))] == slot(p[0]), p[0]);
    CHECK(px[1] == 1 && px[3] == 3, "mirror X keeps n and s");
    const char *ys[][2] = {{"n", "s"}, {"cne", "cse"}, {"cnw", "csw"}, {"dne", "dse"}, {"dnw", "dsw"}};
    for (auto &p : ys) CHECK(py[static_cast<size_t>(slot(p[0]))] == slot(p[1]) && py[static_cast<size_t>(slot(p[1]))] == slot(p[0]), p[0]);
    const auto q = M::borderPerm(M::Transform::Turn90);
    const int editorTurn[13] = {0, 2, 3, 4, 1, 6, 8, 5, 7, 10, 11, 12, 9};
    for (int i = 0; i < 13; ++i) CHECK(q[static_cast<size_t>(i)] == editorTurn[i], "the editor's turn table");
    // a piece whose mirrored slot is empty
    const M::ItemResult miss = mir.item(2002, M::Transform::MirrorX);
    CHECK(!miss.ok && miss.id == 2002, "no west piece: kept, flagged");
    CHECK(mir.item(2002, M::Transform::MirrorY).ok && mir.item(2002, M::Transform::MirrorY).id == 2002, "e under mirror Y stays e");

    // wall bits
    CHECK(M::wallBits(M::Transform::MirrorX, 2) == 4 && M::wallBits(M::Transform::MirrorX, 1) == 1, "mirror X: w <-> e");
    CHECK(M::wallBits(M::Transform::MirrorY, 1) == 8, "mirror Y: n <-> s");
    CHECK(M::wallBits(M::Transform::Turn90, 1) == 4 && M::wallBits(M::Transform::Turn90, 4) == 8 &&
              M::wallBits(M::Transform::Turn90, 8) == 2 && M::wallBits(M::Transform::Turn90, 2) == 1,
          "quarter turn: n -> e -> s -> w -> n");
    for (int b = 0; b < 16; ++b) {
        CHECK(M::wallBits(M::Transform::Turn270, M::wallBits(M::Transform::Turn90, b)) == b, "turns undo");
        CHECK(M::wallBits(M::Transform::MirrorX, M::wallBits(M::Transform::MirrorX, b)) == b, "mirror twice");
        for (M::Transform t : all) {
            const M::ItemResult r = mir.item(3000 + b, t);
            CHECK(r.ok && r.id == 3000 + M::wallBits(t, b), "full wall brush: slot by bits");
            CHECK(mir.item(3100 + b, t).id == 3100 + M::wallBits(t, b), "the variation index kept");
        }
    }
    // half slot brush: corner n|w (3) mirrored X -> n|e (5) not in the brush -> half slot 9 (vertical)
    CHECK(mir.item(4003, M::Transform::MirrorX).id == 4009, "half fallback of a corner");
    CHECK(mir.item(4006, M::Transform::Turn90).id == 4009, "horizontal turned is vertical");
    CHECK(mir.item(4009, M::Transform::Turn90).id == 4006, "vertical turned is horizontal");
    CHECK(mir.item(4003, M::Transform::Turn180).id == 4000, "corner half turn: s|e -> half slot 0");
    M::Tables lone;
    M::WallBrush onlyCorner;
    onlyCorner[3] = {4500};
    lone.walls.push_back(onlyCorner);
    const M::Mirror ml(lone);
    CHECK(!ml.item(4500, M::Transform::MirrorX).ok, "no slot and no half slot: flagged");

    // rotate cycles
    CHECK(mir.item(5001, M::Transform::MirrorX).id == 5003, "chair facing east mirrored faces west");
    CHECK(mir.item(5000, M::Transform::MirrorX).id == 5000, "chair facing north mirrored X stays");
    CHECK(mir.item(5000, M::Transform::MirrorY).id == 5002, "chair facing north mirrored Y faces south");
    CHECK(mir.item(5000, M::Transform::Turn90).id == 5001 && mir.item(5003, M::Transform::Turn90).id == 5000, "quarter turn");
    CHECK(mir.item(5100, M::Transform::Turn90).id == 5101 && mir.item(5100, M::Transform::MirrorX).id == 5100 &&
              mir.item(5101, M::Transform::Turn180).id == 5101,
          "pair of axes");
    CHECK(mir.item(5200, M::Transform::Turn90).id == 5200 && mir.item(5200, M::Transform::Turn90).kind == M::Kind::Plain,
          "a bad cycle is left out");
    CHECK(mir.item(77, M::Transform::Turn90).ok && mir.item(77, M::Transform::Turn90).id == 77, "plain item unchanged");

    // positions
    {
        const auto p = M::images(M::Mode::MirrorX, M::Centre::tile(10, 10), 7, 3);
        CHECK(p.size() == 2 && p[0].x == 7 && p[0].y == 3 && p[1].x == 13 && p[1].y == 3, "mirror X round a tile");
        const auto on = M::images(M::Mode::MirrorX, M::Centre::tile(10, 10), 10, 4);
        CHECK(on.size() == 1, "on the axis: once");
        const auto e = M::images(M::Mode::MirrorX, M::Centre::edge(21, 20), 10, 4); // the edge between 10 and 11
        CHECK(e.size() == 2 && e[1].x == 11, "mirror round a tile edge: 10 <-> 11");
        const auto both = M::images(M::Mode::Both, M::Centre::edge(21, 21), 8, 9);
        std::set<std::pair<int, int>> s;
        for (auto &pt : both) s.insert({pt.x, pt.y});
        CHECK(both.size() == 4 && s.count({8, 9}) && s.count({13, 9}) && s.count({8, 12}) && s.count({13, 12}),
              "four ways round a tile corner");
        const auto t4 = M::images(M::Mode::Turn4, M::Centre::tile(5, 5), 5, 2);
        CHECK(t4.size() == 4 && t4[1].x == 8 && t4[1].y == 5 && t4[2].x == 5 && t4[2].y == 8 && t4[3].x == 2 && t4[3].y == 5,
              "quarter turns clockwise");
        const auto t4c = M::images(M::Mode::Turn4, M::Centre::edge(11, 11), 5, 3); // corner between 5 and 6
        CHECK(t4c.size() == 4 && t4c[1].x == 8 && t4c[1].y == 5, "quarter turn round a tile corner");
        CHECK(!M::checkCentre(M::Mode::Turn4, M::Centre::edge(11, 10)).empty(), "quarter turn on an edge middle refused");
        CHECK(M::checkCentre(M::Mode::Turn2, M::Centre::edge(11, 10)).empty(), "half turn on an edge middle is fine");
        const auto t2 = M::images(M::Mode::Turn2, M::Centre::edge(11, 10), 4, 2);
        CHECK(t2.size() == 2 && t2[1].x == 7 && t2[1].y == 8, "half turn round an edge");
        const auto centre = M::images(M::Mode::Turn4, M::Centre::tile(5, 5), 5, 5);
        CHECK(centre.size() == 1, "the centre tile once");
    }

    // a 4-way stamp of an L of wall pieces and a border piece
    {
        std::vector<M::Edit> L = {{2, 2, 3000 + 3}, {3, 2, 3000 + 6}, {2, 3, 3000 + 9}, {3, 3, 1000 + T::borderSlot("cnw")}};
        const M::StrokeResult r = M::stroke(L, M::Mode::Both, M::Centre::edge(11, 11), mir);
        CHECK(r.error.empty() && r.placed.size() == 16 && r.unmirrored == 0, "16 tiles of the L");
        std::map<std::pair<int, int>, int> at;
        for (auto &p : r.placed) at[{p.x, p.y}] = p.id;
        CHECK(get(at, 2, 2) == 3003 && get(at, 9, 2) == 3005 && get(at, 2, 9) == 3010 && get(at, 9, 9) == 3012, "the corner four ways");
        CHECK(get(at, 8, 2) == 3006 && get(at, 2, 8) == 3009, "straight pieces keep their slot when mirrored along them");
        CHECK(get(at, 8, 8) == 1000 + T::borderSlot("cse") && get(at, 8, 3) == 1000 + T::borderSlot("cne") &&
                  get(at, 3, 8) == 1000 + T::borderSlot("csw"),
              "the corner border four ways");
        CHECK(r.placed[0].x == 2 && r.placed[0].y == 2 && r.placed[0].t == M::Transform::Identity, "original first");
        const M::StrokeResult again = M::stroke(L, M::Mode::Both, M::Centre::edge(11, 11), mir);
        bool same = again.placed.size() == r.placed.size();
        for (size_t i = 0; same && i < r.placed.size(); ++i)
            same = again.placed[i].x == r.placed[i].x && again.placed[i].y == r.placed[i].y && again.placed[i].id == r.placed[i].id;
        CHECK(same, "deterministic");
        // a box cuts images, an original wins over another edit's image, an unmirrorable piece keeps its id
        M::Box box;
        box.on = true;
        box.x1 = 6;
        box.y1 = 20;
        const M::StrokeResult cut = M::stroke({{2, 2, 2002}, {9, 2, 77}}, M::Mode::MirrorX, M::Centre::edge(11, 0), mir, box);
        CHECK(cut.outside == 2 && cut.placed.size() == 1, "images outside the box dropped");
        const M::StrokeResult win = M::stroke({{2, 2, 2002}, {9, 2, 77}}, M::Mode::MirrorX, M::Centre::edge(11, 0), mir);
        std::map<std::pair<int, int>, int> w;
        for (auto &p : win.placed) w[{p.x, p.y}] = p.id;
        CHECK(win.placed.size() == 2 && get(w, 9, 2) == 77 && get(w, 2, 2) == 2002, "originals win");
        const M::StrokeResult keep = M::stroke({{2, 2, 2002}}, M::Mode::MirrorX, M::Centre::edge(11, 0), mir);
        CHECK(keep.unmirrored == 1 && keep.placed.size() == 2 && keep.placed[1].id == 2002 && !keep.placed[1].mirrored,
              "unmirrorable: the original laid, flagged");
        const M::StrokeResult bad = M::stroke(L, M::Mode::Turn4, M::Centre::edge(11, 10), mir);
        CHECK(!bad.error.empty() && bad.placed.size() == 4, "a bad centre: originals only, the reason named");
    }
    // a turned stamp of four
    {
        const M::StrokeResult r = M::stroke({{5, 2, 5000}, {5, 3, 1000 + T::borderSlot("n")}}, M::Mode::Turn4, M::Centre::tile(5, 5), mir);
        std::map<std::pair<int, int>, int> at;
        for (auto &p : r.placed) at[{p.x, p.y}] = p.id;
        CHECK(r.placed.size() == 8 && get(at, 8, 5) == 5001 && get(at, 5, 8) == 5002 && get(at, 2, 5) == 5003, "chairs face out");
        CHECK(get(at, 7, 5) == 1000 + T::borderSlot("e") && get(at, 5, 7) == 1000 + T::borderSlot("s") &&
                  get(at, 3, 5) == 1000 + T::borderSlot("w"),
              "borders turn with the stamp");
    }
    CHECK(std::string(M::modeLabel(M::Mode::Both).pt) == "Espelhar em quatro", "pt-BR label");

    if (fails) {
        std::printf("mirror core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("mirror core: all checks passed\n");
    return 0;
}
