// Test of the audit fixes of the map editor's Map errors panel: cindersauditfix.h (patch 0205, O934). The five checks
// (a monster on a protection zone tile, an item with no client look, a walkable island no player reaches by the reach
// core of patch 0061, a corpse or decaying leftover, a teleport to nowhere), the fix plans (one undo step of steps in
// row order, item indices from the top down, a cleared tile wins over its item removals, select only, locked tiles
// refused and counted), and the texts in English and pt-BR. Run from the repository root.

#include "cindersauditfix.h"

#include <cstdio>
#include <map>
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

namespace F = cinders_auditfix;
namespace R = cinders_reach;

// items of the test: 100 grass (ground), 200 a fir tree, 300 a dead rat (corpse, decays, movable), 301 a burning
// torch on the floor (decays, movable), 302 a lit wall lamp (decays, not movable), 400 an item with no client look,
// 500 a teleport, 600 an ash pile named "remains of ash" (corpse words, not movable)
static F::ItemFacts facts(int id)
{
    F::ItemFacts f;
    switch (id) {
    case 100: f.ground = true; break;
    case 300: f.decays = true; f.movable = true; f.corpse = F::corpseName("Dead Rat"); break;
    case 301: f.decays = true; f.movable = true; break;
    case 302: f.decays = true; break;
    case 400: f.look = false; break;
    case 600: f.corpse = F::corpseName("remains of ash"); break;
    default: break;
    }
    return f;
}

static F::Item item(int id) { F::Item it; it.id = id; return it; }

static F::Item tele(int x, int y, int z)
{
    F::Item it;
    it.id = 500;
    it.hasDest = true;
    it.dx = x;
    it.dy = y;
    it.dz = z;
    return it;
}

static F::Tile tile(int x, int y, int z, std::vector<F::Item> items, uint32_t flags = 0)
{
    F::Tile t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.items = std::move(items);
    t.flags = flags;
    return t;
}

static int countKind(const std::vector<F::Finding> &list, F::Kind k)
{
    int n = 0;
    for (const F::Finding &f : list)
        if (f.kind == k) ++n;
    return n;
}

static std::vector<const F::Finding *> ofKind(const std::vector<F::Finding> &list, F::Kind k)
{
    std::vector<const F::Finding *> out;
    for (const F::Finding &f : list)
        if (f.kind == k) out.push_back(&f);
    return out;
}

int main()
{
    // ---- names, codes and labels
    {
        CHECK(F::corpseName("Dead Rat") && F::corpseName("slain troll") && F::corpseName("a Corpse")
                  && F::corpseName("remains of a ghoul") && F::corpseName("lifeless body") && F::corpseName("carcass"),
              "corpse words");
        CHECK(!F::corpseName("deadwood") && !F::corpseName("torch") && !F::corpseName("ladder")
                  && !F::corpseName("undead banner"),
              "not corpse words (deadwood, undead)");
        for (F::Kind k : F::kinds()) {
            F::Kind back = F::Kind::Island;
            CHECK(F::kindOf(F::code(k), back) && back == k, std::string("code round trip ") + F::code(k));
            CHECK(std::string(F::label(k).en).size() > 5 && std::string(F::label(k).pt).size() > 5, "label both languages");
            CHECK(std::string(F::fixLabel(k).en).size() > 3 && std::string(F::fixLabel(k).pt).size() > 3, "fix label both languages");
        }
        F::Kind none;
        CHECK(!F::kindOf("HOUSE_FLAGS", none), "a lint code is no audit code");
        CHECK(F::fixOf(F::Kind::PzCreature) == F::FixOp::RemoveCreature && F::fixOf(F::Kind::NoLook) == F::FixOp::RemoveItems
                  && F::fixOf(F::Kind::Island) == F::FixOp::ClearTiles && F::fixOf(F::Kind::Leftover) == F::FixOp::RemoveItems
                  && F::fixOf(F::Kind::BadTeleport) == F::FixOp::Select,
              "fix of each kind");
        CHECK(F::needsConfirm(F::Kind::NoLook) && F::needsConfirm(F::Kind::Island) && !F::needsConfirm(F::Kind::PzCreature)
                  && !F::needsConfirm(F::Kind::Leftover) && !F::needsConfirm(F::Kind::BadTeleport),
              "confirm: no look and island only");
        CHECK(std::string(F::label(F::Kind::PzCreature).pt) == "Monstro em zona de prote\xC3\xA7\xC3\xA3o", "pz label pt");
        CHECK(std::string(F::fixAllLabel().pt) == "Corrigir todos", "fix all pt");
    }

    // ---- the tile checks
    int factsAsked = 0;
    F::Auditor audit(
        [&factsAsked](int id) {
            ++factsAsked;
            return facts(id);
        },
        100, 100, [](int x, int y, int z) { return !(x == 50 && y == 50 && z == 7); });
    {
        F::Tile pz = tile(10, 10, 7, {item(100)}, F::kPzFlag | 4);
        pz.creature = "Rat";
        audit.visit(pz);
        F::Tile npc = tile(11, 10, 7, {item(100)}, F::kPzFlag);
        npc.creature = "Old Merchant";
        npc.npc = true;
        audit.visit(npc); // an NPC belongs in town
        F::Tile out = tile(12, 10, 7, {item(100)}, 4);
        out.creature = "Rat";
        audit.visit(out); // outside the protection zone: fine
        audit.visit(tile(13, 10, 7, {item(100), item(400), item(200), item(400)}));
        audit.visit(tile(14, 10, 7, {item(100), item(300), item(301), item(302), item(600)}));
        F::Item scripted = item(300);
        scripted.scripted = true;
        audit.visit(tile(15, 10, 7, {item(100), scripted})); // a quest body with an action id stays
        audit.visit(tile(16, 10, 7, {item(100), tele(0, 0, 0), tele(150, 10, 7), tele(10, 10, 16), tele(50, 50, 7), tele(20, 20, 7)}));
        audit.visit(tile(17, 10, 7, {item(100), tele(-1, 5, 7)}));
        F::Item noLookTele = tele(0, 0, 0);
        noLookTele.id = 400;
        audit.visit(tile(18, 10, 7, {item(100), noLookTele})); // a missing look is the item's only finding
    }
    const std::vector<F::Finding> &found = audit.findings();
    CHECK(countKind(found, F::Kind::PzCreature) == 1, "one monster in a protection zone");
    CHECK(found[0].kind == F::Kind::PzCreature && found[0].name == "Rat" && found[0].at.x == 10, "the rat on 10,10");
    CHECK(countKind(found, F::Kind::NoLook) == 3, "three items with no look: " + std::to_string(countKind(found, F::Kind::NoLook)));
    CHECK(countKind(found, F::Kind::Leftover) == 3, "dead rat, torch, remains (not the lamp, not the scripted body): "
                                                        + std::to_string(countKind(found, F::Kind::Leftover)));
    CHECK(countKind(found, F::Kind::BadTeleport) == 5, "five bad teleports: " + std::to_string(countKind(found, F::Kind::BadTeleport)));
    CHECK(audit.count(F::Kind::BadTeleport) == 5 && audit.count(F::Kind::Island) == 0, "counts");
    CHECK(factsAsked == 8, "facts asked once an id: " + std::to_string(factsAsked));
    {
        std::map<int, int> whyByX;
        int zero = 0, off = 0, none = 0;
        for (const F::Finding *f : ofKind(found, F::Kind::BadTeleport)) {
            if (f->why == 0) ++zero;
            if (f->why == 1) ++off;
            if (f->why == 2) ++none;
        }
        CHECK(zero == 1 && off == 3 && none == 1, "why: 0,0,0 once, off the map thrice, no tile once");
        const F::Finding *last = ofKind(found, F::Kind::BadTeleport).back();
        CHECK(F::detail(*last, false) == "item 500: leads off the map (-1, 5, 7)", "detail EN: " + F::detail(*last, false));
        CHECK(F::detail(*last, true) == "item 500: leva para fora do mapa (-1, 5, 7)", "detail pt");
        CHECK(F::detail(*ofKind(found, F::Kind::BadTeleport).front(), false) == "item 500: leads to 0, 0, 0", "detail 0,0,0");
        CHECK(F::detail(found[0], true) == "Rat num piso de zona de prote\xC3\xA7\xC3\xA3o", "pz detail pt");
    }

    // ---- fix: monsters out of the protection zone, one locked
    {
        F::Auditor a(facts, 0, 0);
        for (int x = 0; x < 4; ++x) {
            F::Tile t = tile(x, 0, 7, {item(100)}, F::kPzFlag);
            t.creature = "Rat";
            a.visit(t);
        }
        const auto chosen = ofKind(a.findings(), F::Kind::PzCreature);
        const F::Plan p = F::plan(chosen, [](int x, int, int) { return x == 2; });
        CHECK(p.findings == 4 && p.fixed == 3 && p.lockedTiles == 1 && p.lockedFindings == 1, "3 fixed, 1 locked");
        CHECK(p.steps.size() == 3 && p.steps[0].op == F::FixOp::RemoveCreature && p.steps[0].at.x == 0 && p.steps[2].at.x == 3,
              "creature steps in row order, the locked one left out");
        CHECK(p.tiles == 3 && p.select.empty(), "three tiles written");
        CHECK(F::summary(F::Kind::PzCreature, p, 4, 1, false)
                  == "Monster in a protection zone: fixed 3 of 4 (1 locked tile refused); before 4, after 1.",
              "summary EN: " + F::summary(F::Kind::PzCreature, p, 4, 1, false));
        CHECK(F::summary(F::Kind::PzCreature, p, 4, 1, true)
                  == "Monstro em zona de prote\xC3\xA7\xC3\xA3o: corrigidos 3 de 4 (1 piso travado recusado); antes 4, depois 1.",
              "summary pt");
        const F::Plan none = F::plan(chosen, {});
        CHECK(none.fixed == 4 && none.lockedTiles == 0, "no lock function: everything");
    }

    // ---- fix: items with no look, from the top down
    {
        const auto chosen = ofKind(found, F::Kind::NoLook);
        const F::Plan p = F::plan(chosen, {});
        CHECK(p.steps.size() == 2, "two tiles: " + std::to_string(p.steps.size()));
        const F::Step &s = p.steps[0];
        CHECK(s.op == F::FixOp::RemoveItems && s.at.x == 13 && s.indices == std::vector<int>({3, 1}) && s.ids == std::vector<int>({400, 400}),
              "indices from the top down with their ids");
        CHECK(p.items == 3 && p.tiles == 2, "three items on two tiles");
        CHECK(F::confirmText(F::Kind::NoLook, p, false) == "Remove 3 items with no client look from 2 tiles? Ctrl+Z undoes.",
              "confirm EN: " + F::confirmText(F::Kind::NoLook, p, false));
        CHECK(F::confirmText(F::Kind::NoLook, p, true) == "Remover 3 itens sem visual no cliente de 2 pisos? Ctrl+Z desfaz.",
              "confirm pt");
        // one row alone
        const F::Plan one = F::plan({chosen[1]}, {});
        CHECK(one.steps.size() == 1 && one.steps[0].indices == std::vector<int>({3}) && one.items == 1, "one row");
        CHECK(F::confirmText(F::Kind::NoLook, one, false) == "Remove 1 item with no client look from 1 tile? Ctrl+Z undoes.", "confirm singular");
    }

    // ---- fix: leftovers, two kinds on one tile merge into one step
    {
        std::vector<const F::Finding *> chosen = ofKind(found, F::Kind::Leftover);
        const F::Plan p = F::plan(chosen, {});
        CHECK(p.steps.size() == 1 && p.steps[0].indices == std::vector<int>({4, 2, 1}) && p.steps[0].ids == std::vector<int>({600, 301, 300}),
              "one tile, top down");
        CHECK(F::confirmText(F::Kind::Leftover, p, false).empty(), "no confirm for leftovers");
        // the same finding twice is one removal
        chosen.push_back(chosen[0]);
        const F::Plan twice = F::plan(chosen, {});
        CHECK(twice.items == 3 && twice.findings == 4, "a finding asked twice removes its item once");
    }

    // ---- fix: teleports are selected, never deleted
    {
        const F::Plan p = F::plan(ofKind(found, F::Kind::BadTeleport), [](int, int, int) { return true; });
        CHECK(p.steps.empty() && p.select.size() == 2 && p.fixed == 5 && p.lockedTiles == 0, "select their two tiles, locks or not");
        CHECK(F::summary(F::Kind::BadTeleport, p, 5, 5, false) == "Teleport to nowhere: 2 tiles selected; before 5, after 5.",
              "select summary EN: " + F::summary(F::Kind::BadTeleport, p, 5, 5, false));
        CHECK(F::summary(F::Kind::BadTeleport, p, 5, 5, true) == "Teleporte para lugar nenhum: 2 pisos selecionados; antes 5, depois 5.",
              "select summary pt");
    }

    // ---- islands by the reach core
    // '.' walkable, '#' blocked, 'T' a temple (start), 'S' stairs (a link)
    auto grid = [](const std::vector<std::string> &rows, std::vector<R::Pt> &temples) {
        R::Grid g(int(rows[0].size()), int(rows.size()));
        for (int y = 0; y < g.h; ++y)
            for (int x = 0; x < g.w; ++x) {
                const char c = rows[size_t(y)][size_t(x)];
                if (c == '.' || c == 'T') g.set(x, y, R::Walkable);
                if (c == 'S') g.set(x, y, R::Link);
                if (c == 'T') temples.push_back({x, y});
            }
        return g;
    };
    {
        std::vector<R::Pt> temples;
        const R::Grid g = grid({"T..#....", //
                                "...#.S..", //
                                "####.###", //
                                "..#.....", //
                                "..#.##..", //
                                "#####..."},
                               temples);
        F::IslandOptions o;
        o.starts = temples;
        const F::IslandReport r = F::islands(g, 100, 200, 7, o);
        // reached: the temple room (6) and the stairs room joined to the bottom right; island: the 2 x 2 at the left
        CHECK(r.count == 1 && r.islands.size() == 1, "one island: " + std::to_string(r.count));
        CHECK(r.islands[0].tiles.size() == 4 && r.islands[0].at.x == 100 && r.islands[0].at.y == 203 && r.islands[0].at.z == 7,
              "the 2 x 2 at 100,203");
        CHECK(r.walkable == r.reached + r.islandTiles, "walkable = reached + islands");
        CHECK(F::detail(r.islands[0], false) == "4 walkable tiles no player reaches", "island detail EN");
        CHECK(F::detail(r.islands[0], true) == "4 pisos and\xC3\xA1veis que ningu\xC3\xA9m alcan\xC3\xA7" "a", "island detail pt");

        // without the stairs as a way in, the stairs room is an island too, the larger one first
        F::IslandOptions noLinks = o;
        noLinks.links = false;
        const F::IslandReport r2 = F::islands(g, 100, 200, 7, noLinks);
        CHECK(r2.count == 2 && r2.islands[0].tiles.size() > r2.islands[1].tiles.size(), "two islands, largest first");
        // minSize leaves the small one out of the list, the count stays
        noLinks.minSize = 5;
        const F::IslandReport r3 = F::islands(g, 100, 200, 7, noLinks);
        CHECK(r3.count == 2 && r3.islands.size() == 1, "minSize: counted, not listed");

        // a start on a wall and one outside are named, not followed
        F::IslandOptions bad;
        bad.starts = {{3, 0}, {40, 40}};
        bad.links = false;
        const F::IslandReport r4 = F::islands(g, 100, 200, 7, bad);
        CHECK(r4.notes.size() >= 3 && r4.islands.empty(), "bad starts named, nothing to start from");
        CHECK(r4.notes[0] == "start 103,200 is not walkable" && r4.notes[1] == "start 140,240 is outside the floor read", "notes");

        // fix: clear the island; a locked tile of it is refused and counted
        const F::Plan p = F::plan({&r.islands[0]}, [](int x, int y, int) { return x == 101 && y == 204; });
        CHECK(p.steps.size() == 3 && p.lockedTiles == 1 && p.fixed == 1 && p.tiles == 3, "3 tiles cleared, 1 locked");
        CHECK(p.steps[0].op == F::FixOp::ClearTiles && p.steps[0].at.y == 203, "clear steps");
        CHECK(F::confirmText(F::Kind::Island, p, false)
                  == "Clear 3 tiles of 1 unreachable island (items and ground)? Ctrl+Z undoes.",
              "island confirm EN: " + F::confirmText(F::Kind::Island, p, false));
        CHECK(F::confirmText(F::Kind::Island, p, true)
                  == "Limpar 3 pisos de 1 ilha inalcan\xC3\xA7\xC3\xA1vel (itens e ch\xC3\xA3o)? Ctrl+Z desfaz.",
              "island confirm pt");
        // or just select it
        const F::Plan sel = F::plan({&r.islands[0]}, [](int, int, int) { return true; }, true);
        CHECK(sel.steps.empty() && sel.select.size() == 4, "select only, locks do not matter");

        // a whole island locked: nothing written, counted
        const F::Plan all = F::plan({&r.islands[0]}, [](int, int, int) { return true; });
        CHECK(all.steps.empty() && all.lockedTiles == 4 && all.lockedFindings == 1 && all.fixed == 0, "all locked");
    }
    {
        // no start, no link: no island list, a note
        std::vector<R::Pt> none;
        const R::Grid g = grid({"....", "...."}, none);
        const F::IslandReport r = F::islands(g, 0, 0, 7, F::IslandOptions{});
        CHECK(r.islands.empty() && r.walkable == 8 && !r.notes.empty(), "nothing to start from: a note, not 8 islands");
    }

    // ---- a cleared tile wins over item removals on it; mixed kinds in row order
    {
        F::Finding isl;
        isl.kind = F::Kind::Island;
        isl.tiles = {{5, 5, 7}, {6, 5, 7}};
        isl.at = isl.tiles[0];
        F::Finding left;
        left.kind = F::Kind::Leftover;
        left.at = {6, 5, 7};
        left.index = 2;
        left.id = 300;
        F::Finding pz;
        pz.kind = F::Kind::PzCreature;
        pz.at = {1, 1, 7};
        pz.name = "Rat";
        F::Finding up;
        up.kind = F::Kind::Leftover;
        up.at = {9, 9, 6};
        up.index = 1;
        up.id = 301;
        const F::Plan p = F::plan({&isl, &left, &pz, &up}, {});
        CHECK(p.steps.size() == 4, "4 steps: " + std::to_string(p.steps.size()));
        CHECK(p.steps[0].at.z == 6 && p.steps[0].op == F::FixOp::RemoveItems, "floor 6 first");
        CHECK(p.steps[1].op == F::FixOp::RemoveCreature && p.steps[2].op == F::FixOp::ClearTiles && p.steps[3].op == F::FixOp::ClearTiles,
              "then the creature, then the two clears; the leftover on a cleared tile has no step");
        CHECK(p.items == 1 && p.tiles == 4, "one item, four tiles");
    }

    // ---- the cap of a kind: counted whole, listed up to kMaxListed
    {
        F::Auditor a(facts, 0, 0);
        F::Tile t = tile(0, 0, 7, {});
        for (size_t i = 0; i < F::kMaxListed + 10; ++i) t.items.push_back(item(400));
        a.visit(t);
        CHECK(a.count(F::Kind::NoLook) == int(F::kMaxListed + 10) && a.findings().size() == F::kMaxListed, "cap");
        F::Auditor b(facts, 0, 0);
        CHECK(b.findings().empty() && b.count(F::Kind::Leftover) == 0, "an empty auditor");
        std::array<int, F::kKinds> c{};
        c[0] = 2;
        CHECK(F::countsLine(c) == "AUDIT_PZ_CREATURE 2, AUDIT_NO_LOOK 0, AUDIT_ISLAND 0, AUDIT_LEFTOVER 0, AUDIT_BAD_TELEPORT 0", "counts line");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("auditfix core: all checks passed\n");
    return 0;
}
