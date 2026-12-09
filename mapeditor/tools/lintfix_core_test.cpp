// Test of the Fix buttons of the map editor's Map errors panel: cinderslintfix.h (patch 0280, O839 follow-up). Each
// tile code with a fix on a tile that needs it, the stack after the plan, the linter finds nothing more on the fixed
// tile, a tile already fixed gets no step, the codes left to the mapper name a reason, the removals come highest index
// first, and the texts in English and pt-BR.

#include "cinderslintfix.h"

#include <cstdio>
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

namespace L = cinders_lintfix;
namespace M = cinders_maplint;

// items: 100 grass and 101 sand (grounds), 200 a tree (solid), 300 a door (solid, door), 310 a teleport,
// 400 a border piece (dup), 500-503 a stone wall brush (horizontal, vertical, corner, pole; dup), 900 unknown
static M::MemoryItems itemsOf()
{
    M::MemoryItems it;
    auto put = [&](int id, bool ground, bool solid, bool door, bool tele, bool dup) {
        M::ItemFacts f;
        f.known = true;
        f.ground = ground;
        f.solid = solid;
        f.door = door;
        f.teleport = tele;
        f.dup = dup;
        it.facts_[id] = f;
    };
    put(100, true, false, false, false, false);
    put(101, true, false, false, false, false);
    put(200, false, true, false, false, false);
    put(300, false, true, true, false, true);
    put(310, false, false, false, true, true);
    put(400, false, false, false, false, true);
    for (int id = 500; id <= 503; ++id) put(id, false, true, false, false, true);
    return it;
}

static M::Tables tablesOf()
{
    M::Tables t;
    t.walls[500] = {"stone", "horizontal"};
    t.walls[501] = {"stone", "vertical"};
    t.walls[502] = {"stone", "corner"};
    t.walls[503] = {"stone", "pole"};
    t.walls[510] = {"stone", "horizontal"}; // a second horizontal piece: the lowest id wins
    M::Tables::Piece p;
    p.name = "n";
    p.overGrounds = {101};
    t.borders[400].push_back(p);
    return t;
}

static std::vector<M::Finding> findingsAt(const M::MemoryTiles &tiles, const M::MemoryItems &items, const M::Tables &tables,
                                          int x, int y, const std::string &code)
{
    std::vector<M::Finding> out;
    for (const M::Finding &f : M::Linter(tiles, items, tables).lintTiles())
        if (f.x == x && f.y == y && (code.empty() || f.code == code)) out.push_back(f);
    return out;
}

// the plan of the one finding of code at (x, y), applied to the tile in place
static L::Plan fixAt(M::MemoryTiles &tiles, const M::MemoryItems &items, const M::Tables &tables, int x, int y,
                     const std::string &code, const std::vector<int> &neighbours = {})
{
    const std::vector<M::Finding> f = findingsAt(tiles, items, tables, x, y, code);
    if (f.size() != 1) {
        CHECK(false, code + ": one finding");
        return L::Plan{};
    }
    M::LintTile &t = tiles.put(x, y, 7);
    const L::Plan p = L::plan(f[0], t, items, tables, neighbours);
    t.items = L::apply(p, t.items);
    return p;
}

int main()
{
    const M::MemoryItems items = itemsOf();
    const M::Tables tables = tablesOf();

    // codes
    CHECK(L::fixable("DUP_ITEM") && L::fixable("NO_GROUND") && !L::fixable("BLOCKED_DOOR") && !L::fixable("SIZE"), "fixable codes");
    CHECK(std::string(L::buttonLabel("DUP_ITEM").en) == "Remove the copy", "button en");
    CHECK(std::string(L::buttonLabel("ORPHAN_BORDER").pt) == "Remover e bordear", "button pt");
    CHECK(std::string(L::buttonLabel("SIZE").en).empty(), "no button for a house code");
    CHECK(std::string(L::manualReason("BLOCKED_TELEPORT").en) == "set the teleport's destination by hand", "manual reason");
    CHECK(std::string(L::manualReason("MULTI_FLOOR").en) == "fix it by hand", "manual fallback");
    CHECK(L::fixAllText(4, false) == "Fix all (4)" && L::fixAllText(4, true) == "Corrigir todos (4)", "fix all text");
    for (const std::string &code : M::tileCodes())
        CHECK(L::fixable(code) == (std::string(L::buttonLabel(code).en) != ""), code + ": a button exactly when fixable");

    // common ground: the most, ties to the lowest id, nothing
    CHECK(L::commonGround({101, 100, 101, 0, 100, 100, 0, 0}) == 100, "most neighbours");
    CHECK(L::commonGround({101, 100, 0, 0, 0, 0, 0, 0}) == 100, "tie to the lowest id");
    CHECK(L::commonGround({0, 0, 0}) == 0 && L::commonGround({}) == 0, "no neighbour ground");
    CHECK(L::wallPieceOf(tables, "stone", "horizontal") == 500 && L::wallPieceOf(tables, "stone", "x") == 0, "wall piece");

    // DUP_ITEM: both later copies go, highest index first
    {
        M::MemoryTiles tiles;
        tiles.put(10, 10, 7).items = {100, 400, 200, 400, 400};
        tiles.put(10, 9, 7).items = {101};
        const L::Plan p = fixAt(tiles, items, tables, 10, 10, "DUP_ITEM");
        CHECK(p.steps.size() == 2 && p.steps[0].index == 4 && p.steps[1].index == 3, "dup: highest index first");
        CHECK((tiles.at(10, 10, 7)->items == std::vector<int>{100, 400, 200}), "dup: one copy left");
        CHECK(findingsAt(tiles, items, tables, 10, 10, "DUP_ITEM").empty(), "dup: the linter is satisfied");
        const L::Plan again = L::plan(M::Finding{"DUP_ITEM", 10, 10, 7, 400, 0, ""}, *tiles.at(10, 10, 7), items, tables, {});
        CHECK(!again.ok() && again.whyEn == "already fixed" && again.whyPt == "j\xC3\xA1 corrigido", "dup: a stale finding");
    }
    // GROUND_NOT_FIRST: one ground moves down; two grounds stay for the mapper
    {
        M::MemoryTiles tiles;
        tiles.put(5, 5, 7).items = {200, 100};
        const L::Plan p = fixAt(tiles, items, tables, 5, 5, "GROUND_NOT_FIRST");
        CHECK(p.ok() && p.steps[0].op == L::Op::MoveToBottom, "ground: move");
        CHECK((tiles.at(5, 5, 7)->items == std::vector<int>{100, 200}), "ground: at the bottom");
        CHECK(findingsAt(tiles, items, tables, 5, 5, "").empty(), "ground: nothing left");
        M::MemoryTiles two;
        two.put(5, 5, 7).items = {100, 200, 101};
        const L::Plan q = fixAt(two, items, tables, 5, 5, "GROUND_NOT_FIRST");
        CHECK(!q.ok() && q.whyEn.find("two grounds") == 0, "ground: two grounds by hand");
        CHECK((two.at(5, 5, 7)->items == std::vector<int>{100, 200, 101}), "ground: two grounds untouched");
    }
    // UNKNOWN_ID: every unknown item
    {
        M::MemoryTiles tiles;
        tiles.put(1, 1, 7).items = {100, 900, 200, 901};
        fixAt(tiles, items, tables, 1, 1, "UNKNOWN_ID");
        CHECK((tiles.at(1, 1, 7)->items == std::vector<int>{100, 200}), "unknown: removed");
    }
    // ORPHAN_BORDER: removed, borders laid again after
    {
        M::MemoryTiles tiles;
        tiles.put(3, 3, 7).items = {100, 400};
        tiles.put(3, 2, 7).items = {100};
        const L::Plan p = fixAt(tiles, items, tables, 3, 3, "ORPHAN_BORDER");
        CHECK(p.reborder, "orphan: re-border");
        CHECK((tiles.at(3, 3, 7)->items == std::vector<int>{100}), "orphan: gone");
        // with the higher ground north of it the piece is no orphan
        tiles.put(3, 2, 7).items = {101};
        tiles.put(3, 3, 7).items = {100, 400};
        CHECK(findingsAt(tiles, items, tables, 3, 3, "ORPHAN_BORDER").empty(), "orphan: a real border is kept");
    }
    // WALL_MISMATCH: a horizontal piece between walls north and south becomes the vertical piece
    {
        M::MemoryTiles tiles;
        tiles.put(20, 19, 7).items = {100, 501};
        tiles.put(20, 20, 7).items = {100, 500};
        tiles.put(20, 21, 7).items = {100, 501};
        const L::Plan p = fixAt(tiles, items, tables, 20, 20, "WALL_MISMATCH");
        CHECK(p.ok() && p.steps[0].op == L::Op::Replace && p.steps[0].newId == 501, "wall: replace");
        CHECK(findingsAt(tiles, items, tables, 20, 20, "WALL_MISMATCH").empty(), "wall: fits now");
        const L::Plan none = L::plan(M::Finding{"WALL_MISMATCH", 0, 0, 7, 777, 1, ""}, M::LintTile{{100, 777}, 0, 0, {}}, items, tables, {});
        CHECK(!none.ok() && none.whyEn == "the wall piece is not one of a known brush", "wall: unknown brush");
    }
    // BLOCKED_ON_SPECIAL: the tree goes, the door and the ground stay
    {
        M::MemoryTiles tiles;
        tiles.put(7, 7, 7).items = {100, 300, 200};
        fixAt(tiles, items, tables, 7, 7, "BLOCKED_ON_SPECIAL");
        CHECK((tiles.at(7, 7, 7)->items == std::vector<int>{100, 300}), "special: blocker gone");
        CHECK(findingsAt(tiles, items, tables, 7, 7, "BLOCKED_ON_SPECIAL").empty(), "special: clear");
    }
    // NO_GROUND: the neighbours' ground under the stack; none beside it: by hand
    {
        M::MemoryTiles tiles;
        tiles.put(9, 9, 7).items = {200};
        const L::Plan p = fixAt(tiles, items, tables, 9, 9, "NO_GROUND", {101, 101, 100, 0, 0, 0, 0, 0});
        CHECK(p.reborder && p.steps.size() == 1 && p.steps[0].op == L::Op::AddGround, "no ground: add");
        CHECK((tiles.at(9, 9, 7)->items == std::vector<int>{101, 200}), "no ground: added under");
        CHECK(findingsAt(tiles, items, tables, 9, 9, "NO_GROUND").empty(), "no ground: fixed");
        const L::Plan q = L::plan(M::Finding{"NO_GROUND", 0, 0, 7, 200, 0, ""}, M::LintTile{{200}, 0, 0, {}}, items, tables, {0, 0});
        CHECK(!q.ok() && q.whyEn == "no ground beside the tile to copy", "no ground: none beside");
    }
    // a manual code
    {
        const L::Plan p = L::plan(M::Finding{"BLOCKED_DOOR", 0, 0, 7, 300, 0, ""}, M::LintTile{{100, 300}, 0, 0, {}}, items, tables, {});
        CHECK(!p.ok() && p.whyEn == "open a way beside the door by hand", "manual code");
    }
    // apply checks the id at each index: a changed stack is left alone
    {
        L::Plan p;
        p.steps.push_back(L::Step{L::Op::Remove, 1, 400, 0});
        CHECK((L::apply(p, {100, 200}) == std::vector<int>{100, 200}), "apply: id differs");
    }
    CHECK(L::summary(3, 4, 1, 0, false) == "Map errors: 3 of 4 fixed, 1 locked.", "summary en");
    CHECK(L::summary(2, 3, 0, 1, true) == "Erros do mapa: 2 de 3 corrigido(s), 1 sem corre\xC3\xA7\xC3\xA3o.", "summary pt");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("lintfix core: all checks passed\n");
    return 0;
}
