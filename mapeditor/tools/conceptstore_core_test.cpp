// Test of the user concepts of the scenario panel (O883, patch 0140, editor/core/cindersconceptstore.h) on cindersscenario.h
// (0017) and cindersjson.h (0040): the "+ create" offers of unknown words (guessed kind, free key), the draft of a
// click, the "cinders-concept" file written and read back (unknown keys of a later writer kept), the checks, the
// concept editor's book (rows by tab and filter, copy of a table concept, put, add with weights, remove, erase) and
// apply() (a patch concept in the scene, a decoration concept on the base, a spawn concept handed back), the texts,
// and an area concept file of O881 (cindersconcept.h) read, kept read only and written back unchanged.
// The headers are cut out of the patches (see the CLAUDE.md line) and built with g++ -std=c++17 -I DIR.

#include "cindersconceptstore.h"

#include <cstdio>
#include <string>

namespace cc = cinders_concept_store;
namespace cs = cinders_scenario;

static int fails = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                                \
        }                                                                                                              \
    } while (0)

static cs::Table table()
{
    cs::Table t;
    t.joiners = {"with", "com", "and", "e", "of", "de"};
    t.stopwords = {"a", "an", "the", "um", "uma", "some", "algumas"};
    auto add = [&](const char *key, std::vector<std::string> words, const char *role, int ground) {
        cs::Concept c;
        c.key = key;
        c.words = std::move(words);
        c.role = role;
        c.grounds = {{ground, 1}};
        t.concepts.push_back(c);
    };
    add("grass", {"grass", "grama"}, "area", 4526);
    add("forest", {"forest", "floresta"}, "area", 4526);
    add("road", {"road", "estrada"}, "path", 919);
    add("ruins", {"ruins", "ruinas"}, "area", 3263);
    return t;
}

int main()
{
    const cs::Table t = table();

    // ---- texts
    CHECK(std::string(cc::createLabel().pt) == "Criar conceito" && std::string(cc::createLabel().en) == "Create concept");
    CHECK(std::string(cc::addConceptLabel().en) == "+ Concept" && std::string(cc::addConceptLabel().pt) == "+ Conceito");
    CHECK(std::string(cc::listLabel(cc::Grounds).pt) == "Chãos" && std::string(cc::listLabel(cc::Doodads).en) == "Doodads");
    CHECK(std::string(cc::listLabel(cc::Walls).pt) == "Paredes" && std::string(cc::listLabel(cc::Creatures).pt) == "Criaturas");
    for (int k = 0; k < cc::KindCount; ++k) CHECK(cc::kindOf(cc::kindKey(k)) == k);

    // ---- offers: unknown words of a prompt
    {
        const cs::Prompt p = cs::parsePrompt(t, "forest with abandoned houses and a mossy trail 12");
        CHECK(!p.unknown.empty());
        const std::vector<cc::Offer> of = cc::offers(p.unknown, t, {});
        bool sawAbandoned = false, sawTrail = false, sawNumber = false;
        for (const cc::Offer &o : of) {
            if (o.word == "abandoned") sawAbandoned = o.kind == cc::Decoration && o.key == "abandoned";
            if (o.word == "trail") sawTrail = o.kind == cc::Path;
            if (o.word == "12") sawNumber = true;
        }
        CHECK(sawAbandoned && sawTrail && !sawNumber);
        // a word with the key of a table concept, twice in one prompt: free keys
        const std::vector<cc::Offer> two = cc::offers({"Grass", "grass"}, t, {});
        CHECK(two.size() == 2 && two[0].key == "grass_2" && two[1].key == "grass_3");
        CHECK(cc::keyOf("Pântano Sombrio!") == "pantano_sombrio");
        CHECK(cc::folderOf("/maps/world.otbm") == "/maps/world.concepts" && cc::folderOf("/maps/.hidden") == "/maps/.hidden.concepts" && cc::fileName("mossy") == "mossy.json");
    }

    // ---- the draft and the file
    cc::UserConcept mossy = cc::draftFromOffer(cc::offerFor("mossy", t, {}), 4529);
    CHECK(mossy.key == "mossy" && mossy.kind == cc::Patch && mossy.lists[cc::Grounds].size() == 1 && mossy.lists[cc::Grounds][0].id == 4529);
    mossy.namePt = "musgoso";
    mossy.words.push_back("musgoso");
    mossy.lists[cc::Doodads].push_back({2767, "", 3});
    mossy.share = 0.4;
    {
        const std::string text = cc::toText(mossy);
        CHECK(text.find("\"format\": \"cinders-concept\"") != std::string::npos);
        cc::UserConcept back;
        std::string why;
        CHECK(cc::fromText(text, back, &why));
        CHECK(back.key == "mossy" && back.namePt == "musgoso" && back.words.size() == 2 && back.lists[cc::Doodads].size() == 1
              && back.lists[cc::Doodads][0].weight == 3 && back.share > 0.39 && back.share < 0.41);
        CHECK(cc::toText(back) == text); // round trip, byte for byte
        // a later writer's keys are kept
        const std::string later = "{\"format\": \"cinders-concept\", \"version\": 1, \"key\": \"bog\", \"kind\": \"patch\","
                                  " \"grounds\": [[4600, 2]], \"fromSelection\": {\"w\": 4, \"h\": 3}, \"note\": \"made from a selection\"}";
        cc::UserConcept bog;
        CHECK(cc::fromText(later, bog, &why));
        const std::string again = cc::toText(bog);
        CHECK(again.find("fromSelection") != std::string::npos && again.find("made from a selection") != std::string::npos);
        // refusals
        CHECK(!cc::fromText("{\"format\": \"other\", \"key\": \"x\"}", bog, &why));
        CHECK(!cc::fromText("not json", bog, &why));
        cc::UserConcept bad = mossy;
        bad.key = "";
        CHECK(!cc::validate(bad, &why));
        bad = mossy;
        bad.lists[cc::Grounds].clear();
        CHECK(!cc::validate(bad, &why)); // a patch with no ground
    }

    // ---- the book
    cc::Book book;
    book.setTable(t);
    std::string why;
    CHECK(book.put(mossy, &why));
    {
        cc::UserConcept clash = mossy;
        clash.key = "grass";
        CHECK(!book.put(clash, &why)); // the table's key: copy it first
    }
    std::string copyKey;
    CHECK(book.copyOf("grass", &copyKey, &why) && copyKey == "grass_2");
    CHECK(book.find("grass_2") && !book.find("grass_2")->readOnly && book.find("grass")->readOnly);
    CHECK(!book.add("grass", cc::Grounds, 4527, "", 1, &why)); // a table concept is read only
    CHECK(book.add("mossy", cc::Grounds, 4529, "", 2, &why));  // there already: weight 1 + 2
    CHECK(book.find("mossy")->lists[cc::Grounds].size() == 1 && book.find("mossy")->lists[cc::Grounds][0].weight == 3);
    CHECK(book.add("mossy", cc::Walls, 1050, "", 5, &why) && book.add("mossy", cc::Creatures, 0, "Wolf", 2, &why));
    CHECK(!book.add("mossy", cc::Creatures, 0, "", 2, &why) && !book.add("mossy", cc::Doodads, 0, "", 1, &why));
    {
        const std::vector<cc::Row> walls = book.rows(cc::Walls, "", true);
        CHECK(walls.size() == 1 && walls[0].key == "mossy" && walls[0].name == "musgoso" && walls[0].count == 1);
        const std::vector<cc::Row> grounds = book.rows(cc::Grounds, "", false);
        CHECK(grounds.size() >= 5 && grounds[0].key == "grass_2" && !grounds[0].readOnly); // user concepts first
        const std::vector<cc::Row> filtered = book.rows(cc::Grounds, "MUSG", false);
        CHECK(filtered.size() == 1 && filtered[0].key == "mossy" && filtered[0].name == "mossy");
        CHECK(book.rows(cc::Grounds, "flore", true).size() == 1);
    }
    CHECK(book.remove("mossy", cc::Walls, 1050, "") && !book.remove("mossy", cc::Walls, 1050, ""));
    CHECK(book.erase("grass_2") && !book.find("grass_2"));

    // ---- apply: a patch, a decoration on the base, a spawn handed back
    {
        cc::UserConcept abandoned = cc::draftFromOffer(cc::offerFor("abandoned", t, {}), 2250);
        cc::UserConcept wolves;
        wolves.key = "wolfpack";
        wolves.kind = cc::Spawn;
        wolves.words = {"wolfpack", "matilha"};
        wolves.lists[cc::Creatures] = {{0, "Wolf", 3}, {0, "War Wolf", 1}};
        CHECK(cc::validate(abandoned, &why) && cc::validate(wolves, &why));
        const std::vector<cc::UserConcept> user = {*book.find("mossy"), abandoned, wolves};
        const cc::Applied a = cc::apply(t, user, "ruinas abandoned com mossy e matilha");
        CHECK(a.prompt.error.empty());
        CHECK(a.spawns.size() == 1 && a.spawns[0]->key == "wolfpack");
        CHECK(a.decorations.size() == 1 && a.decorations[0] == "abandoned");
        CHECK(a.prompt.concepts.size() == 2);
        const cs::Concept &base = a.table.concepts[static_cast<size_t>(a.prompt.concepts[0])];
        CHECK(base.key == "ruins" && !base.decor.empty() && base.decor.back().items[0].id == 2250);
        CHECK(a.table.concepts[static_cast<size_t>(a.prompt.concepts[1])].key == "mossy");
        CHECK(t.concepts[3].decor.empty()); // the panel's table is not touched
        // the scene builds and is the same twice
        cs::Options o;
        o.width = 24;
        o.height = 20;
        o.seed = 5;
        const cs::Result r1 = cs::generate(a.table, a.prompt, o), r2 = cs::generate(a.table, a.prompt, o);
        CHECK(r1.ok && r1.floors.size() == r2.floors.size());
        bool same = true, sawMossy = false;
        for (size_t i = 0; i < r1.floors[0].cells.size(); ++i) {
            same = same && r1.floors[0].cells[i].ground == r2.floors[0].cells[i].ground && r1.floors[0].cells[i].items == r2.floors[0].cells[i].items;
            sawMossy = sawMossy || r1.floors[0].cells[i].ground == 4529;
        }
        CHECK(same && sawMossy);
        // only a spawn concept: the base is the path base
        const cc::Applied s = cc::apply(t, user, "matilha");
        CHECK(s.spawns.size() == 1 && s.prompt.concepts.size() == 1 && a.table.concepts[static_cast<size_t>(s.prompt.concepts[0])].key == "grass");
        // a user key that clashes with the table: left out, named
        cc::UserConcept clash = abandoned;
        clash.key = "forest";
        const cc::Applied c = cc::apply(t, {clash}, "forest");
        CHECK(c.notes.size() == 1 && c.prompt.concepts.size() == 1);
        CHECK(!cc::apply(t, {}, "xyzzy").prompt.error.empty());
    }

    // ---- an area concept of O881 ("Save concept from selection", cindersconcept.h) in the same folder
    {
        const std::string learnedText =
            "{\"schema\": \"cinders-concept/1\", \"format\": \"cinders-concept\", \"version\": 1, \"name\": \"Pantano\", "
            "\"word\": \"pantano\", \"tiles\": 400, \"groundTiles\": 380, \"edges\": 90, "
            "\"grounds\": [{\"brush\": \"grass\", \"tiles\": 266, \"share\": 0.7, \"clump\": 0.8, \"scale\": 6, "
            "\"ids\": [[4526, 200], [4527, 66]]}, {\"brush\": \"moss\", \"tiles\": 114, \"share\": 0.3, \"clump\": 0.6, "
            "\"scale\": 4, \"ids\": [[4529, 114]]}], \"adjacency\": [[0, 1, 1]], "
            "\"stacks\": [{\"ground\": 0, \"ids\": [2700], \"kind\": \"decor\", \"group\": \"doodad:Trees\", \"tiles\": 20, "
            "\"density\": 0.075, \"block\": true}], "
            "\"walls\": [{\"brush\": \"ruin\", \"tiles\": 6, \"share\": 0.015, \"run\": 3, \"pieces\": {\"horizontal\": "
            "[[1025, 4]], \"vertical\": [[1026, 2]]}}], \"guardWindow\": 8, \"guardCapped\": false, "
            "\"guard\": [\"00000000000000ff\"], \"future\": {\"x\": 1}}";
        cc::UserConcept l;
        std::string why;
        CHECK(cc::isLearned(cinders_json::Value::object()) == false);
        CHECK(cc::fromText(learnedText, l, &why));
        CHECK(l.readOnly && l.key == "pantano" && l.nameEn == "Pantano" && l.kind == cc::Patch);
        CHECK(!l.words.empty() && l.words[0] == "pantano");
        CHECK(l.lists[cc::Grounds].size() == 3 && l.lists[cc::Grounds][0].id == 4526 && l.lists[cc::Grounds][2].id == 4529);
        CHECK(l.lists[cc::Grounds][0].weight > l.lists[cc::Grounds][2].weight);
        CHECK(l.lists[cc::Doodads].size() == 1 && l.lists[cc::Doodads][0].id == 2700);
        CHECK(l.lists[cc::Walls].size() == 2 && l.lists[cc::Walls][0].id == 1025);
        CHECK(l.share > 0.29 && l.share < 0.31 && l.density > 0.07 && l.density < 0.08);
        // written back as O881 wrote it: same JSON, the unknown key too
        cinders_json::Value a, b;
        CHECK(cinders_json::parse(learnedText, a) && cinders_json::parse(cc::toText(l), b));
        CHECK(cinders_json::dump(a, 0) == cinders_json::dump(b, 0));
        // read only in the book: no add, no put over it; a copy is the user's, in this header's shape
        cc::Book book;
        book.setTable(t);
        book.setUser({l});
        CHECK(!book.add("pantano", cc::Doodads, 2250, "", 1, &why));
        cc::UserConcept over = l;
        over.readOnly = false;
        over.learned = cinders_json::Value();
        CHECK(!book.put(over, &why) && why.find("copy it first") != std::string::npos);
        std::string copyKey;
        CHECK(book.copyOf("pantano", &copyKey, &why) && copyKey == "pantano_2");
        const cc::UserConcept *copy = book.find(copyKey);
        CHECK(copy && !copy->readOnly && copy->learned.isNull());
        CHECK(copy && cc::toText(*copy).find("\"schema\"") == std::string::npos && cc::toText(*copy).find("\"format\"") != std::string::npos);
        CHECK(book.add(copyKey, cc::Doodads, 2250, "", 2, &why));
        // its word works in a prompt
        const cc::Applied ap = cc::apply(t, {l}, "pantano");
        CHECK(ap.prompt.error.empty() && ap.prompt.concepts.size() == 1);
        // a newer schema is refused, named
        CHECK(!cc::fromText("{\"schema\": \"cinders-concept/2\", \"grounds\": [{\"ids\": [[1, 1]]}]}", l, &why));
    }

    if (fails) {
        std::printf("concept store core: %d failures\n", fails);
        return 1;
    }
    std::printf("concept store core: all checks passed\n");
    return 0;
}
