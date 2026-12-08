// Test of the auto brush grid core of the map editor (O938, patch 0234): editor/core/cindersdoodadgrid.h, on the
// auto brushes core of patch 0054. Build: cut cindersjson.h and cinderstilecore.h (patch 0040), cindersautodoodad.h
// (patch 0054) and cindersdoodadgrid.h (patch 0234) into a folder D (the awk line of ci.yml), then
// g++ -std=c++17 -Wall -Wextra -Werror -I D mapeditor/tools/doodadgrid_core_test.cpp
#include "cindersdoodadgrid.h"

#include <cstdio>
#include <string>
#include <vector>

namespace G = cinders_doodadgrid;
namespace ca = cinders_autodoodad;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

static ca::Result sample()
{
    ca::Result r;
    ca::GroundProposal g;
    g.name = "ash soil";
    g.conf = 0.8;
    g.tiles = 400;
    g.items = {{100, 60}, {101, 30}, {102, 10}};
    g.slots[1] = {{200, 5}};
    g.slots[5] = {{205, 3}, {200, 2}}; // 200 twice: counted once
    r.grounds.push_back(g);
    ca::GroundProposal g2;
    g2.name = "Bone floor";
    g2.conf = 0.95;
    g2.tiles = 90;
    g2.items = {{300, 1}};
    g2.existing = true;
    r.grounds.push_back(g2);
    ca::WallProposal w;
    w.name = "crypt wall";
    w.conf = 0.6;
    w.tiles = 120;
    w.slots[6] = {{400, 4}};
    w.slots[9] = {{401, 4}, {402, 1}};
    r.walls.push_back(w);
    ca::DoodadProposal d;
    d.name = "Candle";
    d.conf = 0.95;
    d.count = 12;
    d.singles = {{500, 2}, {501, 1}};
    ca::Composite c;
    c.tiles = {{0, 0, {502, 503}}, {1, 0, {504}}};
    d.alternates = {{c}};
    r.doodads.push_back(d);
    return r;
}

int main()
{
    ca::Result r = sample();
    const std::vector<G::Row> rows = G::rows(r);
    CHECK(rows.size() == 4, "four proposals");
    CHECK(rows[0].key == "g:0" && rows[1].key == "g:1" && rows[2].key == "w:0" && rows[3].key == "d:0", "keys in scan order");
    CHECK(rows[0].items == 5, "ground items 100 101 102 200 205: " + std::to_string(rows[0].items));
    CHECK(rows[2].items == 3 && rows[3].items == 5, "wall 3, doodad singles and composite 5");
    CHECK(rows[0].count == 400 && rows[3].count == 12 && rows[1].existing, "count and existing");

    // keys
    G::Kind k;
    size_t i;
    CHECK(G::parseKey("d:12", k, i) && k == G::Kind::Doodad && i == 12, "parse d:12");
    CHECK(!G::parseKey("x:1", k, i) && !G::parseKey("g1", k, i) && !G::parseKey("g:1a", k, i) && !G::parseKey("g:", k, i), "bad keys");

    // sorting
    auto keys = [](const std::vector<G::Row> &v) {
        std::string s;
        for (const G::Row &x : v) s += x.key + " ";
        return s;
    };
    CHECK(keys(G::sorted(rows, G::Column::Confidence, false)) == "g:1 d:0 g:0 w:0 ", "confidence down, ties in scan order: " + keys(G::sorted(rows, G::Column::Confidence, false)));
    CHECK(keys(G::sorted(rows, G::Column::Confidence, true)) == "w:0 g:0 g:1 d:0 ", "confidence up, ties still in scan order");
    CHECK(keys(G::sorted(rows, G::Column::Name, true)) == "g:0 g:1 d:0 w:0 ", "names without case: " + keys(G::sorted(rows, G::Column::Name, true)));
    CHECK(keys(G::sorted(rows, G::Column::Count, false)) == "g:0 w:0 g:1 d:0 ", "count down");
    CHECK(keys(G::sorted(rows, G::Column::Items, true)) == "g:1 w:0 g:0 d:0 ", "items up");
    CHECK(keys(G::sorted(rows, G::Column::Kind, false)) == "d:0 w:0 g:0 g:1 ", "kind down");

    // weights: a flat list
    std::vector<G::Weight> w = G::weights(r, "g:0");
    CHECK(w.size() == 6, "three items, one N, two CNW: " + std::to_string(w.size()));
    CHECK(w[0].where == "item" && w[0].id == 100 && w[0].weight == 60 && w[3].where == "N" && w[4].where == "CNW" && w[5].id == 200,
          "places and ids");
    w = G::weights(r, "w:0");
    CHECK(w.size() == 3 && w[0].where == "wall 6" && w[2].where == "wall 9" && w[2].id == 402, "wall slots");
    w = G::weights(r, "d:0");
    CHECK(w.size() == 2 && w[1].where == "single", "doodad singles");
    CHECK(G::weights(r, "d:7").empty() && G::weights(r, "zz").empty(), "no row, no weights");

    CHECK(G::setWeight(r, "g:0", 4, 205, 40) && r.grounds[0].slots[5][0].weight == 40, "a slot weight set");
    CHECK(G::setWeight(r, "g:0", 1, 101, 0) && r.grounds[0].items[1].weight == 1, "clamped to 1");
    CHECK(G::setWeight(r, "w:0", 2, 402, 99999) && r.walls[0].slots[9][1].weight == 10000, "clamped to 10000");
    CHECK(!G::setWeight(r, "g:0", 4, 999, 5), "the id must match");
    CHECK(!G::setWeight(r, "g:0", 6, 200, 5) && !G::setWeight(r, "g:0", -1, 100, 5), "out of the list");
    CHECK(!G::setWeight(r, "q:0", 0, 100, 5) && !G::setWeight(r, "g:9", 0, 100, 5), "bad key");
    // the draft of the import carries the edited weight
    const std::string draft = cinders_json::dump(ca::groundDraft(r.grounds[0], "ash soil"));
    CHECK(draft.find("[101, 1]") != std::string::npos, "the draft holds the new weight: " + draft.substr(0, 120));
    CHECK(cinders_json::dump(ca::borderSet(r.grounds[0])).find("[205, 40]") != std::string::npos, "the border set holds the slot weight");

    // decisions
    G::Decisions d;
    CHECK(d.get("g:0") == G::State::Pending, "pending at first");
    d.set("w:0", G::State::Rejected);
    d.acceptSure(rows, 0.9);
    CHECK(d.get("g:1") == G::State::Accepted && d.get("d:0") == G::State::Accepted && d.get("g:0") == G::State::Pending, "sure rows");
    CHECK(d.get("w:0") == G::State::Rejected, "a rejection stays");
    d.set("g:0", G::State::Accepted);
    std::vector<std::string> acc = d.accepted(G::sorted(rows, G::Column::Name, true));
    CHECK(acc == std::vector<std::string>({"g:0", "g:1", "d:0"}), "accepted in the grid's order");
    d.set("g:0", G::State::Pending);
    CHECK(d.accepted(rows).size() == 2, "back to pending");
    CHECK(G::summary(rows, d, false) == "4 proposals: 2 accepted, 1 rejected, 1 pending.", G::summary(rows, d, false));
    CHECK(G::summary(rows, d, true) == "4 propostas: 2 aceitas, 1 rejeitadas, 1 pendentes.", G::summary(rows, d, true));
    d.clear();
    CHECK(d.accepted(rows).empty(), "cleared");

    // words
    CHECK(G::pick(G::columnLabel(G::Column::Confidence), true) == "Confiança" && G::pick(G::kindLabel(G::Kind::Wall), false) == "Wall", "labels");
    CHECK(G::word("import", true) == "Importar aceitos" && G::word("zzz", false) == "zzz", "words");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("doodad grid core: ok\n");
    return 0;
}
