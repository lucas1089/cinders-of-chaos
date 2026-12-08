// Test of the Map search dock of the map editor: cinderssearch.h (patch 0199, O933). Parsing of each kind (ids, ranges,
// lists, positions, boxes, the off-the-map words, the errors), text matching without case and accents, items nested in
// containers at any depth, teleport destinations (0,0,0, a floor above 15, outside the map), creatures, the selection
// limit, the cancel flag and the progress, one order whatever the order of the tiles, the kept-first limit, the labels,
// the status line and the export file in English and pt-BR.

#include "cinderssearch.h"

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

namespace S = cinders_search;

static S::Item item(int id) { S::Item it; it.id = id; return it; }
static S::Item textItem(int id, const std::string &text) { S::Item it = item(id); it.text = text; return it; }
static S::Item aidItem(int id, uint32_t aid, uint32_t uid = 0) { S::Item it = item(id); it.aid = aid; it.uid = uid; return it; }
static S::Item tele(int id, int x, int y, int z)
{
    S::Item it = item(id);
    it.teleport = true;
    it.tx = x;
    it.ty = y;
    it.tz = z;
    return it;
}
static S::Tile tile(int x, int y, int z, std::vector<S::Item> items = {})
{
    S::Tile t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.items = std::move(items);
    return t;
}

static S::Query q(S::Kind k, const std::string &in, int w = 0, int h = 0)
{
    const S::Parsed p = S::parse(k, in, w, h);
    CHECK(p.ok(), "parses: " + in);
    return p.query;
}

int main()
{
    S::Names names(4000);
    names[1987] = "backpack";
    names[1988] = "bag";
    names[1775] = "chest";
    names[2598] = "sign";
    names[1387] = "magic forcefield";
    names[2160] = "crystal coin";
    names[2594] = "depot chest";
    names[3000] = "Pão de queijo";

    // ---- fold ----
    CHECK(S::fold("  São   PAULO\n\tÁgua ") == "sao paulo agua", "fold: case, accents, spaces");
    CHECK(S::fold("Ñandú ÇÉÜ ß") == "nandu ceu ss", "fold: more accents");
    CHECK(S::fold("") == "", "fold: empty");
    CHECK(S::snippet("abc") == "abc", "snippet short");
    CHECK(S::snippet(std::string(45, 'x')) == std::string(40, 'x') + "...", "snippet cut at 40");
    CHECK(S::snippet("line one\nline two") == "line one line two", "snippet one line");
    CHECK(S::snippet("ããããã", 3) == "ããã...", "snippet keeps UTF-8 whole");

    // ---- parse: ids ----
    {
        const S::Query a = q(S::Kind::ActionId, "1000-1999");
        CHECK(a.ids.size() == 1 && a.ids[0].lo == 1000 && a.ids[0].hi == 1999, "aid range");
        const S::Query b = q(S::Kind::ActionId, "100, 200-210; 7");
        CHECK(b.ids.size() == 3 && b.ids[1].lo == 200 && b.ids[1].hi == 210 && b.ids[2].lo == 7, "aid list");
        CHECK(q(S::Kind::UniqueId, "").ids.empty() && q(S::Kind::UniqueId, "*").ids.empty() && q(S::Kind::UniqueId, "qualquer").ids.empty(),
              "uid any");
        CHECK(q(S::Kind::UniqueId, "4294967295").ids[0].hi == 4294967295u, "uid up to 32 bits");
        CHECK(S::parse(S::Kind::UniqueId, "4294967296").error == S::Error::BadNumber, "uid above 32 bits");
        CHECK(S::parse(S::Kind::ActionId, "1999-1000").error == S::Error::BadRange, "range backwards");
        CHECK(S::parse(S::Kind::ActionId, "12a").error == S::Error::BadNumber, "not a number");
        CHECK(S::parse(S::Kind::ActionId, "1000 - 1999").ok(), "spaces round a dash");
        CHECK(S::parse(S::Kind::Depot, "70000").error == S::Error::BadNumber, "depot above 16 bits");
        CHECK(q(S::Kind::Depot, "3").ids[0].lo == 3, "depot id");
    }
    // ---- parse: item, text, creature ----
    {
        const S::Query a = q(S::Kind::ItemId, "1987-1990");
        CHECK(a.ids.size() == 1 && a.words.empty(), "item by id range");
        const S::Query b = q(S::Kind::ItemId, "Magic Forcefield");
        CHECK(b.ids.empty() && b.words == "magic forcefield", "item by name");
        CHECK(q(S::Kind::ItemId, "100 gold").words == "100 gold", "item name with a number");
        CHECK(S::parse(S::Kind::ItemId, "").error == S::Error::Empty, "item empty");
        CHECK(S::parse(S::Kind::Text, "   ").error == S::Error::Empty, "text empty");
        CHECK(q(S::Kind::Creature, "").words.empty() && q(S::Kind::Creature, "Rat").words == "rat", "creature");
    }
    // ---- parse: teleport ----
    {
        const S::Query a = q(S::Kind::Teleport, "1000, 1000, 7");
        CHECK(a.dest == S::Dest::Box && a.bx.lo == 1000 && a.bx.hi == 1000 && a.bz.lo == 7, "exact position");
        const S::Query b = q(S::Kind::Teleport, "1000-1100 900 - 950 7");
        CHECK(b.dest == S::Dest::Box && b.bx.hi == 1100 && b.by.lo == 900 && b.by.hi == 950 && b.bz.hi == 7, "ranges, spaces");
        const S::Query c = q(S::Kind::Teleport, "1100,950,8, 1000,900,6");
        CHECK(c.bx.lo == 1000 && c.bx.hi == 1100 && c.by.lo == 900 && c.bz.lo == 6 && c.bz.hi == 8, "two corners");
        CHECK(q(S::Kind::Teleport, "").dest == S::Dest::Any, "teleport any");
        CHECK(q(S::Kind::Teleport, "Fora").dest == S::Dest::Broken && q(S::Kind::Teleport, "inválido").dest == S::Dest::Broken &&
                  q(S::Kind::Teleport, "off").dest == S::Dest::Broken,
              "broken words");
        CHECK(S::parse(S::Kind::Teleport, "1000, 1000").error == S::Error::BadPosition, "two parts");
        CHECK(S::parse(S::Kind::Teleport, "1000, 1000, 16").error == S::Error::BadPosition, "floor 16");
        CHECK(S::parse(S::Kind::Teleport, "1000, 1000, 9-7").error == S::Error::BadRange, "floor range backwards");
        CHECK(S::parse(S::Kind::Teleport, "1000-1100,1,1, 2,2,2").error == S::Error::BadPosition, "corner with a range");
        CHECK(q(S::Kind::Teleport, "0,0,0").bx.hi == 0, "0,0,0 is a position");
    }

    // ---- the map ----
    // a backpack with a bag with a chest with a letter inside; a sign; a lever; teleports; a depot; a creature
    S::Item letter = textItem(2598, "Bem-vindo a SÃO Brasa,\nviajante");
    S::Item chest = aidItem(1775, 1500, 6001);
    chest.children = {item(2160), letter};
    S::Item bag = item(1988);
    bag.children = {item(2160), chest};
    S::Item backpack = item(1987);
    backpack.children = {bag, aidItem(2160, 2001)};
    S::Item depot = item(2594);
    depot.depot = 3;
    depot.children = {textItem(2598, "inside the depot")};

    std::vector<S::Tile> tiles;
    tiles.push_back(tile(105, 100, 7, {item(100), backpack}));
    tiles.push_back(tile(100, 100, 7, {item(100), textItem(2598, "Welcome to Cinderhold")}));
    tiles.push_back(tile(100, 101, 7, {item(100), aidItem(1945, 1000), aidItem(1945, 1999, 5000)}));
    tiles.push_back(tile(100, 100, 6, {item(100), tele(1387, 0, 0, 0)}));
    tiles.push_back(tile(101, 100, 6, {item(100), tele(1387, 1050, 920, 7)}));
    tiles.push_back(tile(102, 100, 6, {item(100), tele(1387, 5000, 100, 7)}));
    tiles.push_back(tile(103, 100, 6, {item(100), tele(1387, 100, 100, 20)}));
    tiles.push_back(tile(110, 110, 8, {item(100), depot}));
    S::Tile rat = tile(120, 120, 7, {item(100)});
    rat.creature = "Rat";
    rat.spawnRadius = 3;
    tiles.push_back(rat);
    S::Tile npc = tile(121, 120, 7, {item(100)});
    npc.creature = "Velho Sábio";
    npc.npc = true;
    tiles.push_back(npc);

    // text, case and accents folded, line breaks as spaces, in a container three deep
    {
        const S::Outcome o = S::search(tiles, q(S::Kind::Text, "são BRASA,   viajante"), names);
        CHECK(o.total == 1 && o.results.size() == 1, "text in a nested container");
        if (!o.results.empty()) {
            const S::Result &r = o.results[0];
            CHECK(r.x == 105 && r.y == 100 && r.z == 7, "its tile");
            CHECK((r.path == std::vector<int>{1, 0, 1, 1}), "its path");
            CHECK((r.chain == std::vector<int>{1987, 1988, 1775}), "its containers");
            CHECK(S::label(r, names, false) == "sign (2598) \"Bem-vindo a SÃO Brasa, viajante\" in backpack > bag > chest", "label EN");
            CHECK(S::label(r, names, true) == "sign (2598) \"Bem-vindo a SÃO Brasa, viajante\" em backpack > bag > chest", "label pt-BR");
        }
        const S::Outcome w = S::search(tiles, q(S::Kind::Text, "WELCOME"), names);
        CHECK(w.total == 1 && w.results[0].x == 100, "text, case");
        const S::Outcome all = S::search(tiles, q(S::Kind::Text, "e"), names);
        CHECK(all.total == 3, "every text with an e (the depot's letter too)");
    }
    // action ids: one, a range, any; inside containers
    {
        CHECK(S::search(tiles, q(S::Kind::ActionId, "1000-1999"), names).total == 3, "aid range: lever 1000, lever 1999, chest 1500");
        CHECK(S::search(tiles, q(S::Kind::ActionId, "2001"), names).total == 1, "aid in a backpack");
        CHECK(S::search(tiles, q(S::Kind::ActionId, ""), names).total == 4, "aid any");
        const S::Outcome u = S::search(tiles, q(S::Kind::UniqueId, "5000-6999"), names);
        CHECK(u.total == 2, "uid range");
        CHECK(S::label(u.results[1], names, false) == "item 1945 (1945), unique id 5000", "uid label of an unnamed item");
    }
    // item by id and by name, nested
    {
        const S::Outcome c = S::search(tiles, q(S::Kind::ItemId, "2160"), names);
        CHECK(c.total == 3, "crystal coins at every depth");
        CHECK(S::search(tiles, q(S::Kind::ItemId, "1987-1988"), names).total == 2, "item range");
        CHECK(S::search(tiles, q(S::Kind::ItemId, "COIN"), names).total == 3, "item by name");
        CHECK(S::search(tiles, q(S::Kind::ItemId, "forcefield"), names).total == 4, "teleports by name");
        S::Names more = names;
        std::vector<S::Tile> one{tile(1, 1, 7, {item(3000)})};
        CHECK(S::search(one, q(S::Kind::ItemId, "pao de QUEIJO"), more).total == 1, "item name, accents folded");
    }
    // teleports
    {
        CHECK(S::search(tiles, q(S::Kind::Teleport, ""), names).total == 4, "every teleport");
        const S::Outcome z = S::search(tiles, q(S::Kind::Teleport, "0,0,0"), names);
        CHECK(z.total == 1 && z.results[0].x == 100 && z.results[0].broken, "destination 0,0,0");
        CHECK(S::search(tiles, q(S::Kind::Teleport, "1000-1100, 900-950, 7"), names).total == 1, "destination box");
        const S::Outcome b = S::search(tiles, q(S::Kind::Teleport, "off", 2048, 2048), names);
        CHECK(b.total == 3, "off the map: 0,0,0, x 5000 and floor 20");
        const S::Outcome b0 = S::search(tiles, q(S::Kind::Teleport, "off"), names);
        CHECK(b0.total == 2, "map size not known: only 0,0,0 and floor 20");
        CHECK(S::label(z.results[0], names, false) == "magic forcefield (1387) -> 0, 0, 0 (off the map)", "teleport label EN");
        CHECK(S::label(z.results[0], names, true) == "magic forcefield (1387) -> 0, 0, 0 (fora do mapa)", "teleport label pt-BR");
    }
    // depot ids and creatures
    {
        const S::Outcome d = S::search(tiles, q(S::Kind::Depot, "3"), names);
        CHECK(d.total == 1 && S::label(d.results[0], names, false) == "depot chest (2594), depot id 3", "depot");
        CHECK(S::search(tiles, q(S::Kind::Depot, "4-9"), names).total == 0, "no depot 4-9");
        const S::Outcome c = S::search(tiles, q(S::Kind::Creature, ""), names);
        CHECK(c.total == 2, "every creature");
        CHECK(S::label(c.results[0], names, false) == "Creature Rat (spawn radius 3)", "creature label EN");
        CHECK(S::label(c.results[0], names, true) == "Criatura Rat (raio do spawn 3)", "creature label pt-BR");
        CHECK(S::label(c.results[1], names, true) == "NPC Velho Sábio", "npc label");
        CHECK(S::search(tiles, q(S::Kind::Creature, "sabio"), names).total == 1, "creature, accents folded");
    }
    // a deep chain of containers: no recursion limit
    {
        S::Item inner = textItem(2598, "deep");
        for (int i = 0; i < 2000; ++i) {
            S::Item box = item(1988);
            box.children.push_back(std::move(inner));
            inner = std::move(box);
        }
        std::vector<S::Tile> deep{tile(1, 1, 7, {std::move(inner)})};
        const S::Outcome o = S::search(deep, q(S::Kind::Text, "deep"), names);
        CHECK(o.total == 1 && o.results[0].path.size() == 2001 && o.results[0].chain.size() == 2000, "2000 containers deep");
    }
    // the selection
    {
        S::Scope sel;
        sel.add(105, 100, 7);
        sel.add(100, 101, 7);
        CHECK(S::search(tiles, q(S::Kind::ActionId, ""), names, sel).total == 4, "aid in the selection only");
        const S::Outcome o = S::search(tiles, q(S::Kind::Text, "welcome"), names, sel);
        CHECK(o.total == 0 && o.tiles == 2, "a text outside the selection is not found; 2 tiles looked at");
        S::Scope other;
        other.add(105, 100, 6);
        CHECK(S::search(tiles, q(S::Kind::ActionId, ""), names, other).total == 0, "other floor not in the selection");
    }
    // one order whatever the order of the tiles
    {
        std::vector<S::Tile> rev(tiles.rbegin(), tiles.rend());
        const S::Outcome a = S::search(tiles, q(S::Kind::ItemId, "100-3000"), names);
        const S::Outcome b = S::search(rev, q(S::Kind::ItemId, "100-3000"), names);
        bool same = a.results.size() == b.results.size() && a.total == b.total;
        for (size_t i = 0; same && i < a.results.size(); ++i)
            same = a.results[i].x == b.results[i].x && a.results[i].y == b.results[i].y && a.results[i].z == b.results[i].z &&
                   a.results[i].path == b.results[i].path;
        CHECK(same, "same results, same order");
        bool sorted = true;
        for (size_t i = 1; i < a.results.size(); ++i) sorted = sorted && !S::before(a.results[i], a.results[i - 1]);
        CHECK(sorted, "sorted by floor, y, x, path");
        CHECK(a.results.front().z == 6, "floor 6 first");
    }
    // the limit keeps the first ones by order, total counts all
    {
        std::vector<S::Tile> many;
        for (int i = 0; i < 1000; ++i) many.push_back(tile(999 - i, 50, 7, {aidItem(1945, 3000)}));
        const S::Outcome o = S::search(many, q(S::Kind::ActionId, "3000"), names, S::Scope(), nullptr, 10);
        CHECK(o.total == 1000 && o.results.size() == 10 && o.truncated(), "limit 10 of 1000");
        CHECK(o.results.front().x == 0 && o.results.back().x == 9, "the first 10 by x");
        CHECK(S::summary(o, false) == "1000 results, the first 10 listed (1000 tiles).", "summary truncated EN");
        CHECK(S::summary(o, true) == "1000 resultados, os primeiros 10 na lista (1000 pisos).", "summary truncated pt-BR");
    }
    // cancel and progress
    {
        std::vector<S::Tile> many;
        for (int i = 0; i < 5000; ++i) many.push_back(tile(i, 1, 7, {aidItem(1945, 1)}));
        S::Job job;
        job.cancel = true;
        const S::Outcome o = S::search(many, q(S::Kind::ActionId, "1"), names, S::Scope(), &job);
        CHECK(o.cancelled && o.total == 0 && o.tiles == 0, "cancelled before the first tile");
        CHECK(S::summary(o, false).rfind("Cancelled. ", 0) == 0, "cancelled summary");
        S::Job run;
        const S::Outcome p = S::search(many, q(S::Kind::ActionId, "1"), names, S::Scope(), &run);
        CHECK(!p.cancelled && p.total == 5000 && run.progress.load() == 100, "a whole run ends at 100%");
        CHECK(S::step(&run, 2048, 4096) == false && run.progress.load() == 50, "progress written each 1024 tiles");
        CHECK(S::progressText(42, true) == "Buscando... 42%" && S::progressText(150, false) == "Searching... 100%", "progress text");
    }
    // summary, words, errors, export
    {
        S::Outcome none;
        none.tiles = 12;
        CHECK(S::summary(none, false) == "Nothing found (12 tiles)." && S::summary(none, true) == "Nada encontrado (12 pisos).", "nothing found");
        const S::Outcome one = S::search(tiles, q(S::Kind::Text, "welcome"), names);
        CHECK(S::summary(one, false) == "1 result (10 tiles).", "one result");
        CHECK(S::word("menu", false) == "Map search..." && S::word("menu", true) == "Busca no mapa...", "menu words");
        CHECK(S::word("nokey", true) == "nokey", "unknown word");
        for (int k = 0; k < S::kKinds; ++k) {
            const S::Kind kind = static_cast<S::Kind>(k);
            CHECK(std::string(S::kindLabel(kind).en).size() > 0 && std::string(S::kindLabel(kind).pt).size() > 0, "kind words");
            CHECK(std::string(S::hintLabel(kind).en).size() > 0 && std::string(S::hintLabel(kind).pt).size() > 0, "hint words");
        }
        for (S::Error e : {S::Error::Empty, S::Error::BadNumber, S::Error::BadRange, S::Error::BadPosition})
            CHECK(std::string(S::errorLabel(e).en).size() > 0 && std::string(S::errorLabel(e).pt).size() > 0, "error words");
        const S::Outcome d = S::search(tiles, q(S::Kind::ActionId, "1000-1999"), names);
        const std::string ex = S::exportText(d, S::Kind::ActionId, "1000-1999", false, names, false);
        CHECK(ex == "# Map search: Action id \"1000-1999\", Whole map\n"
                    "# 3 results (10 tiles).\n"
                    "105, 100, 7\tchest (1775), action id 1500 in backpack > bag\n"
                    "100, 101, 7\titem 1945 (1945), action id 1000\n"
                    "100, 101, 7\titem 1945 (1945), action id 1999\n",
              "export EN");
        const std::string pt = S::exportText(d, S::Kind::ActionId, "1000-1999", true, names, true);
        CHECK(pt.rfind("# Busca no mapa: Action id \"1000-1999\", Seleção\n# 3 resultados (10 pisos).\n", 0) == 0, "export pt-BR header");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("search core: all checks passed\n");
    return 0;
}
