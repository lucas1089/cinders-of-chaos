// Test of the map editor's Quest and lore core: cindersquestgen.h (patch 0260, O941). The prompt words in English and
// pt-BR (tone, step kinds, step count, level), the key and plural rules, a quest built from a synthetic area (steps of
// the kinds the area gives, the area's monsters, items, NPCs and tiles only, 3-5 steps, the same quest for the same
// input in any order, another seed another quest), the sign and the book on walkable tiles of the area with their
// texts in English, pt-BR or both, the map notes in the notes' rule (cindersnotes.h), the areas that cannot hold a
// quest, a polygon hunt zone, and the Lua skeleton in the shape of the main quest's steps.
//
//   g++ -std=c++17 -Wall -Wextra -Werror -I DIR mapeditor/tools/questgen_core_test.cpp   (DIR: the headers cut from
//   patches 0040, 0073, 0083, 0084 with the 0210 part, and 0260; see .github/workflows/ci.yml)

#include "cindersquestgen.h"

#include <algorithm>
#include <cstdio>
#include <random>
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

namespace Q = cinders_questgen;
namespace chz = cinders_huntzone;

static chz::Zone boxZone(int x1, int y1, int x2, int y2, int z, const std::string &name = "")
{
    chz::Zone zn;
    zn.name = name;
    zn.floors = {z};
    zn.boxes.push_back({x1, y1, x2, y2, z});
    return zn;
}

// a 20 x 20 hunt on floor 7 at 100,200: trolls, orcs, a tusk to pick up, an altar, an NPC, every tile walkable; and
// things outside the box that must not count
static Q::Input sampleArea()
{
    Q::Input in;
    in.area = boxZone(100, 200, 119, 219, 7, "Hushbone Hollow");
    in.area.levelMin = 120;
    in.area.levelMax = 180;
    for (int i = 0; i < 6; ++i) in.monsters.push_back({"Troll", {102 + i * 2, 203, 7}});
    for (int i = 0; i < 3; ++i) in.monsters.push_back({"Orc Shaman", {110 + i, 214, 7}});
    in.monsters.push_back({"Dragon", {300, 300, 7}}); // outside
    in.monsters.push_back({"Wolf", {105, 205, 6}});   // another floor
    in.items.push_back({2000, "Troll Tusk", {104, 206, 7}, true});
    in.items.push_back({1500, "Altar", {116, 202, 7}, false});
    in.items.push_back({1501, "Statue", {400, 400, 7}, false}); // outside
    in.npcs.push_back({"Warden Ysolde", {101, 218, 7}});
    in.npcs.push_back({"Far Trader", {50, 50, 7}}); // outside
    for (int y = 200; y <= 219; ++y)
        for (int x = 100; x <= 119; ++x) in.spots.push_back({x, y, 7});
    in.spots.push_back({500, 500, 7}); // outside
    return in;
}

static bool inArea(const chz::Zone &zn, const Q::Pos &p) { return chz::contains(zn, p.x, p.y, p.z); }

static bool hasBraceLeft(const std::string &s) { return s.find('{') != std::string::npos || s.find('}') != std::string::npos; }

static void checkQuest(const Q::Quest &q, const Q::Input &in, const std::string &what)
{
    CHECK(q.ok, what + ": built " + q.errEn);
    if (!q.ok) return;
    CHECK(static_cast<int>(q.steps.size()) >= Q::kMinSteps && static_cast<int>(q.steps.size()) <= Q::kMaxSteps,
          what + ": 3-5 steps, got " + std::to_string(q.steps.size()));
    std::set<std::string> monsterNames, npcNames;
    for (const Q::Monster &m : in.monsters)
        if (inArea(in.area, m.at)) monsterNames.insert(m.name);
    for (const Q::Npc &n : in.npcs)
        if (inArea(in.area, n.at)) npcNames.insert(n.name);
    std::set<std::string> keys;
    for (const Q::Step &s : q.steps) {
        CHECK(keys.insert(s.key).second, what + ": step keys unique " + s.key);
        CHECK(inArea(in.area, s.at), what + ": step place in the area " + s.key);
        CHECK(!s.title.en.empty() && !s.title.pt.empty() && !s.hint.en.empty() && !s.hint.pt.empty() && !s.done.pt.empty(),
              what + ": texts in both languages " + s.key);
        for (const std::string &t : {s.title.en, s.title.pt, s.hint.en, s.hint.pt, s.done.en, s.done.pt})
            CHECK(!hasBraceLeft(t), what + ": no slot left in " + t);
        if (s.kind == Q::Kind::Kill || s.kind == Q::Kind::Collect)
            CHECK(monsterNames.count(s.monster), what + ": a monster of the area " + s.monster);
        if (s.kind == Q::Kind::Kill) CHECK(s.target >= 5 && s.target <= 50 && s.target % 5 == 0, what + ": kill count " + std::to_string(s.target));
        if (s.kind == Q::Kind::Collect) CHECK(s.target >= 3 && s.target <= 8 && !s.item.en.empty(), what + ": collect count");
        if (s.kind == Q::Kind::Talk) CHECK(npcNames.count(s.npc), what + ": an NPC of the area " + s.npc);
        if (s.kind == Q::Kind::Reach) CHECK(s.radius > 0 && !s.label.en.empty(), what + ": reach label");
        CHECK(s.mins >= 1, what + ": minutes");
    }
    CHECK(!q.lore.en.empty() && !q.lore.pt.empty() && !hasBraceLeft(q.lore.en) && !hasBraceLeft(q.lore.pt), what + ": lore");
    // sign and book on distinct walkable tiles of the area
    std::set<Q::Pos> spots(in.spots.begin(), in.spots.end());
    std::set<Q::Pos> placedAt;
    for (const Q::Placed &p : q.placed) {
        CHECK(inArea(in.area, p.at) && spots.count(p.at), what + ": sign / book on a walkable tile of the area");
        CHECK(placedAt.insert(p.at).second, what + ": sign and book apart");
        CHECK(!p.text.empty() && p.text.size() <= (p.book ? Q::kBookMax : Q::kSignMax), what + ": sign / book text size");
    }
    // notes: one per sign / book and per step, in the notes' rule
    CHECK(q.notes.size() == q.placed.size() + q.steps.size(), what + ": notes " + std::to_string(q.notes.size()));
    for (const Q::Note &n : q.notes) {
        CHECK(cinders_notes::cleanNoteText(n.text) == n.text && !n.text.empty() && n.text.size() <= cinders_notes::kTextMax,
              what + ": note text kept by the notes rule");
        CHECK(cinders_bookmarks::validPos(n.at.x, n.at.y, n.at.z), what + ": note position");
    }
}

static std::string questFingerprint(const Q::Quest &q)
{
    return Q::toLua(q, Q::Options(), "m.otbm") + q.title.en + q.lore.pt;
}

int main()
{
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    // ---------------------------------------------------------------- word tables
    std::set<std::string> toneKeys;
    for (const Q::Tone &t : Q::tones()) {
        CHECK(toneKeys.insert(t.key).second, std::string("tone key unique ") + t.key);
        CHECK(!t.words.empty() && !t.titles.empty() && !t.places.empty() && !t.loot.empty() && !t.open.empty() && !t.middle.empty()
                  && !t.close.empty() && !t.done.empty(),
              std::string("tone tables filled ") + t.key);
        for (const Q::Pair &p : t.open) CHECK(p.en.find("{place}") != std::string::npos && p.pt.find("{place}") != std::string::npos, "open has {place}");
        for (const Q::Pair &p : t.middle) CHECK(p.en.find("{monsters}") != std::string::npos && p.pt.find("{monsters}") != std::string::npos, "middle has {monsters}");
        for (const Q::Pair &p : t.close)
            CHECK((p.en.find("{item}") != std::string::npos) == (p.pt.find("{item}") != std::string::npos)
                      && (p.en.find("{place}") != std::string::npos) == (p.pt.find("{place}") != std::string::npos),
                  "close: the same slots in both languages: " + p.en);
        for (const Q::Pair &p : t.titles) CHECK(!p.en.empty() && !p.pt.empty() && p.en != p.pt, "titles in both languages");
        for (const char *w : t.words) CHECK(Q::lower(w) == w, std::string("prompt words lower case: ") + w);
    }
    CHECK(toneKeys.size() == 9 && Q::tones().front().key == std::string("ash"), "nine tones, ash first");

    // ---------------------------------------------------------------- the prompt
    Q::Words w = Q::readPrompt("A cursed crypt, 4 steps, level 300");
    CHECK(w.tone == "curse" && w.steps == 4 && w.level == 300, "English prompt: " + w.tone);
    CHECK(std::find(w.unknown.begin(), w.unknown.end(), "crypt") != w.unknown.end(), "unknown words named");
    w = Q::readPrompt("Maldição no pântano gelado, 5 etapas, nível 900, fale com o guarda e mate tudo");
    CHECK(w.tone == "curse" || w.tone == "frost", "pt-BR prompt tone: " + w.tone);
    CHECK(w.steps == 5 && w.level == 900, "pt-BR count and level");
    CHECK(w.asked.size() == 2 && w.asked[0] == Q::Kind::Talk && w.asked[1] == Q::Kind::Kill, "pt-BR asked kinds in order");
    w = Q::readPrompt("NEVE, GELO e frio");
    CHECK(w.tone == "frost", "capitals and pt words: " + w.tone);
    w = Q::readPrompt("ÁGUA do mar");
    CHECK(w.tone == "sea", "an accented capital: " + w.tone);
    w = Q::readPrompt("");
    CHECK(w.tone == "ash" && w.steps == 0 && w.level == 0 && w.asked.empty(), "empty prompt: ash");
    w = Q::readPrompt("9 steps and 2 etapas, level 99999999999");
    CHECK(w.steps == 0 && w.level == 0, "out of range numbers ignored");
    w = Q::readPrompt("plague plague war");
    CHECK(w.tone == "plague", "the most named tone");
    w = Q::readPrompt("collect, gather and explore the ruins");
    CHECK(w.tone == "relic" && w.asked.size() == 2 && w.asked[0] == Q::Kind::Collect && w.asked[1] == Q::Kind::Reach, "kinds once each");

    // ---------------------------------------------------------------- small rules
    CHECK(Q::slug("The Ashen Oath of Hushbone Hollow") == "the_ashen_oath_of_hushbone_hollow", "slug: " + Q::slug("The Ashen Oath of Hushbone Hollow"));
    CHECK(Q::slug("Maldição do Pântano!") == "maldicao_do_pantano", "slug pt-BR: " + Q::slug("Maldição do Pântano!"));
    CHECK(Q::slug("  ***  ") == "quest" && Q::slug(std::string(200, 'a')).size() == Q::kKeyMax, "slug empty and long");
    CHECK(Q::plural("Troll") == "Trolls" && Q::plural("Witch") == "Witches" && Q::plural("Harpy") == "Harpies" && Q::plural("Swampman") == "Swampmen"
              && Q::plural("Cyclops") == "Cyclops" && Q::plural("Lynx") == "Lynxes" && Q::plural("Monkey") == "Monkeys",
          "plurals");
    const std::vector<std::pair<int, std::string>> readable = {
        {1820, "street sign"}, {1815, "Sign"}, {1960, "notebook"}, {1955, "book"}, {1950, "Book"}, {0, "sign"}, {2000, "signet"}};
    CHECK(Q::pickReadable(readable, "sign") == 1815 && Q::pickReadable(readable, "book") == 1950, "readable picks: the lowest id, whole words");
    CHECK(Q::pickReadable(readable, "scroll") == 0 && Q::pickReadable({}, "sign") == 0, "no readable pick");
    CHECK(Q::luaString("a\"b\\c\nd\te") == "\"a\\\"b\\\\c\\nde\"", "Lua string: " + Q::luaString("a\"b\\c\nd\te"));
    CHECK(Q::lower("ÁÉÍÓÚÇÃ Ab") == "áéíóúçã ab", "lower keeps pt-BR letters");
    CHECK(Q::contract("vieram a o bosque, em a cripta, de os poços e por a trilha") == "vieram ao bosque, na cripta, dos poços e pela trilha",
          "pt-BR contractions: " + Q::contract("vieram a o bosque, em a cripta, de os poços e por a trilha"));
    // no place word left uncontracted in any tone's lore, over every tone and many seeds (an area with no name)
    for (const Q::Tone &t : Q::tones())
        for (uint32_t s = 1; s <= 6; ++s) {
            Q::Input a;
            a.area = boxZone(0, 0, 9, 9, 7);
            for (int i = 0; i < 4; ++i) a.monsters.push_back({"Bonebeast", {i, i, 7}});
            for (int y = 0; y <= 9; ++y)
                for (int x = 0; x <= 9; ++x) a.spots.push_back({x, y, 7});
            Q::Options o;
            o.prompt = t.words.front();
            o.seed = s;
            const Q::Quest qq = Q::build(a, o);
            CHECK(qq.ok && qq.tone == t.key, std::string("tone by its first word ") + t.key);
            for (const char *bad : {" a o ", " a a ", " em o ", " em a ", " de o ", " de a ", " por o ", " por a "})
                CHECK(qq.lore.pt.find(bad) == std::string::npos, "contracted lore: " + qq.lore.pt);
        }

    // ---------------------------------------------------------------- a quest from an area
    const Q::Input in = sampleArea();
    Q::Options opt;
    opt.prompt = "A plague hunt, kill and collect";
    opt.seed = 7;
    opt.signId = 1815;
    opt.bookId = 1955;
    const Q::Quest q = Q::build(in, opt);
    checkQuest(q, in, "sample");
    if (!q.ok || q.placed.size() < 2) {
        std::printf("the sample quest was not built: %s\n", q.errEn.c_str());
        return 1;
    }
    CHECK(q.monsters == 9 && q.items == 2 && q.npcs == 1 && q.spots == 400, "only what lies in the area counts");
    CHECK(q.tone == "plague", "tone from the prompt");
    CHECK(q.steps.front().kind == Q::Kind::Reach, "the first step arrives");
    CHECK(q.steps.back().kind == Q::Kind::Talk && q.steps.back().npc == "Warden Ysolde", "the last step goes back to the NPC");
    bool kill = false, collect = false;
    for (const Q::Step &s : q.steps) {
        kill = kill || s.kind == Q::Kind::Kill;
        collect = collect || s.kind == Q::Kind::Collect;
        CHECK(s.level == 120, "level from the zone's band");
    }
    CHECK(kill && collect, "the asked kinds are in");
    for (const Q::Step &s : q.steps)
        if (s.kind == Q::Kind::Collect) CHECK(s.itemId == 2000 && s.item.en == "Troll Tusk", "collect takes the area's pickupable item");
    CHECK(q.placed.size() == 2 && !q.placed[0].book && q.placed[1].book && q.placed[0].id == 1815 && q.placed[1].id == 1955, "a sign and a book");
    CHECK(q.placed[0].at.y >= 215, "the sign near the south edge of the area");
    CHECK(q.title.en.find("of Hushbone Hollow") != std::string::npos && q.title.pt.find("de Hushbone Hollow") != std::string::npos, "the zone's name in the title");
    CHECK(q.key == Q::slug(q.title.en), "key from the title");
    CHECK(q.lore.en.find("Trolls") != std::string::npos && q.lore.en.find("altar") != std::string::npos, "lore names the monsters and the altar: " + q.lore.en);
    CHECK(q.placed[1].text.find(q.lore.en) != std::string::npos && q.placed[1].text.find(q.lore.pt) != std::string::npos, "book: both languages by default");

    // the same input in another order, and again: the same quest; another seed: another quest (over a few seeds)
    Q::Input shuffled = in;
    std::mt19937 g(3);
    std::shuffle(shuffled.monsters.begin(), shuffled.monsters.end(), g);
    std::shuffle(shuffled.items.begin(), shuffled.items.end(), g);
    std::shuffle(shuffled.spots.begin(), shuffled.spots.end(), g);
    std::shuffle(shuffled.npcs.begin(), shuffled.npcs.end(), g);
    CHECK(questFingerprint(Q::build(shuffled, opt)) == questFingerprint(q), "input order does not matter");
    CHECK(questFingerprint(Q::build(in, opt)) == questFingerprint(q), "deterministic");
    std::set<std::string> seen;
    for (uint32_t s = 1; s <= 12; ++s) {
        Q::Options o = opt;
        o.seed = s;
        const Q::Quest qs = Q::build(in, o);
        checkQuest(qs, in, "seed " + std::to_string(s));
        seen.insert(questFingerprint(qs));
    }
    CHECK(seen.size() >= 8, "seeds give other quests: " + std::to_string(seen.size()));

    // the step count: asked, from the prompt, or 3-5
    for (int n = 3; n <= 5; ++n) {
        Q::Options o = opt;
        o.steps = n;
        CHECK(static_cast<int>(Q::build(in, o).steps.size()) == n, "steps asked " + std::to_string(n));
        o.steps = 0;
        o.prompt = std::to_string(n) + " etapas";
        CHECK(static_cast<int>(Q::build(in, o).steps.size()) == n, "steps from the prompt " + std::to_string(n));
    }
    std::set<size_t> counts;
    for (uint32_t s = 1; s <= 40; ++s) {
        Q::Options o;
        o.seed = s;
        counts.insert(Q::build(in, o).steps.size());
    }
    CHECK(counts == std::set<size_t>({3, 4, 5}), "3-5 steps by the seed");

    // no kind twice in a row in the middle, when the area gives others
    for (uint32_t s = 1; s <= 40; ++s) {
        Q::Options o;
        o.seed = s;
        o.steps = 5;
        const Q::Quest qs = Q::build(in, o);
        for (size_t i = 2; i + 1 < qs.steps.size(); ++i)
            CHECK(qs.steps[i].kind != qs.steps[i - 1].kind, "no kind twice in a row, seed " + std::to_string(s));
    }

    // a level and a name of the user's, the sign and book language
    Q::Options o2 = opt;
    o2.level = 450;
    o2.name = "Maldição do Vale";
    o2.lang = "pt";
    const Q::Quest named = Q::build(in, o2);
    CHECK(named.ok && named.key == "maldicao_do_vale" && named.title.en == "Maldição do Vale" && named.title.pt == "Maldição do Vale", "own name: " + named.key);
    for (const Q::Step &s : named.steps) CHECK(s.level == 450 && s.key.rfind("maldicao_do_vale_", 0) == 0, "own level and keys");
    CHECK(named.placed.size() == 2 && named.placed[1].text.find(named.lore.pt) != std::string::npos
              && named.placed[1].text.find(named.lore.en) == std::string::npos,
          "book in pt-BR only");
    o2.lang = "en";
    const Q::Quest en = Q::build(in, o2);
    CHECK(en.placed[0].text.find("Walk to") != std::string::npos || en.placed[0].text.find("Slay") != std::string::npos
              || en.placed[0].text.find("Speak") != std::string::npos,
          "sign in English names the first step: " + en.placed[0].text);
    o2.prompt = "level 77";
    o2.level = 0;
    CHECK(Q::build(in, o2).steps.front().level == 77, "level from the prompt before the zone's band");

    // ---------------------------------------------------------------- areas that give less
    // no monster and no NPC: only walks, one tile each, the start keeps the sign
    Q::Input walks;
    walks.area = boxZone(10, 10, 14, 14, 8);
    for (int y = 10; y <= 14; ++y)
        for (int x = 10; x <= 14; ++x) walks.spots.push_back({x, y, 8});
    Q::Options o3;
    o3.steps = 5;
    const Q::Quest qw = Q::build(walks, o3);
    checkQuest(qw, walks, "walks only");
    std::set<Q::Pos> walkAt;
    for (const Q::Step &s : qw.steps) {
        CHECK(s.kind == Q::Kind::Reach, "walks only: reach");
        CHECK(walkAt.insert(s.at).second && !(s.at == qw.placed[0].at), "walks only: a tile each, not the sign's");
    }
    CHECK(qw.steps.front().level == 8, "level 8 by default");
    // four tiles: three walks at most
    Q::Input four;
    four.area = boxZone(10, 10, 11, 11, 8);
    for (int y = 10; y <= 11; ++y)
        for (int x = 10; x <= 11; ++x) four.spots.push_back({x, y, 8});
    const Q::Quest q4 = Q::build(four, o3);
    CHECK(q4.ok && q4.steps.size() == 3, "four tiles: three walks");
    // three tiles only: refused
    Q::Input three = four;
    three.spots.pop_back();
    const Q::Quest q3 = Q::build(three, o3);
    CHECK(!q3.ok && !q3.errEn.empty() && !q3.errPt.empty(), "too small: refused");
    // monsters only, no walkable tile: kills and collects, no sign
    Q::Input mons;
    mons.area = boxZone(0, 0, 9, 9, 7);
    for (int i = 0; i < 4; ++i) mons.monsters.push_back({"Bonebeast", {i, i, 7}});
    const Q::Quest qm = Q::build(mons, Q::Options());
    checkQuest(qm, mons, "monsters only");
    CHECK(qm.placed.empty(), "no walkable tile: no sign or book");
    for (const Q::Step &s : qm.steps) {
        CHECK(s.kind == Q::Kind::Kill || s.kind == Q::Kind::Collect, "monsters only: kill or collect");
        if (s.kind == Q::Kind::Collect) CHECK(s.itemId == 0 && !s.item.pt.empty(), "no pickupable item: a tone item, id 0");
    }
    // nothing at all, and a zone with no floor
    Q::Input empty;
    empty.area = boxZone(0, 0, 9, 9, 7);
    CHECK(!Q::build(empty, Q::Options()).ok, "empty area refused");
    Q::Input bad = in;
    bad.area.floors.clear();
    const Q::Quest qb = Q::build(bad, Q::Options());
    CHECK(!qb.ok && qb.errEn.find("not usable") != std::string::npos, "faulty zone refused: " + qb.errEn);

    // a polygon hunt zone: a triangle; what lies outside the triangle does not count
    Q::Input tri = sampleArea();
    tri.area.boxes.clear();
    tri.area.polygon = {{100, 200}, {120, 200}, {100, 220}};
    const Q::Quest qt = Q::build(tri, opt);
    checkQuest(qt, tri, "polygon");
    CHECK(qt.npcs == 0 && qt.spots == 190 && qt.monsters < 9,"polygon: only the triangle's tiles " + std::to_string(qt.spots));

    // ---------------------------------------------------------------- the Lua skeleton
    const std::string lua = Q::toLua(q, opt, "hollow.otbm");
    CHECK(lua.find("local function T(en, pt)") != std::string::npos && lua.find("return {") != std::string::npos, "Lua: T and the table");
    CHECK(lua.find("steps = {") != std::string::npos && lua.find("ch = 1, level = 120") != std::string::npos, "Lua: steps with ch and level");
    CHECK(lua.find("{c = \"visit\", pos = {x = ") != std::string::npos && lua.find("{c = \"talk\"}") != std::string::npos
              && lua.find("{k = \"npc\", name = \"Warden Ysolde\"}") != std::string::npos,
          "Lua: visit, talk and the NPC");
    CHECK(lua.find("{c = \"count\", mons = {\"") != std::string::npos && lua.find("itemId = 2000") != std::string::npos, "Lua: count and the item");
    int depth = 0, low = 0;
    bool inStr = false;
    for (size_t i = 0; i < lua.size(); ++i) {
        const char c = lua[i];
        if (inStr) {
            if (c == '\\') ++i;
            else if (c == '"') inStr = false;
            continue;
        }
        if (c == '"') inStr = true;
        else if (c == '{') ++depth;
        else if (c == '}') low = std::min(low, --depth);
    }
    CHECK(depth == 0 && low == 0 && !inStr, "Lua: braces and strings closed");
    int stepLines = 0;
    for (size_t at = lua.find("\t\t{key = "); at != std::string::npos; at = lua.find("\t\t{key = ", at + 1)) ++stepLines;
    CHECK(stepLines == static_cast<int>(q.steps.size()), "Lua: one entry a step");
    CHECK(Q::toLua(qm, Q::Options(), "m").find("itemId = 0") != std::string::npos, "Lua: the tone item has id 0");
    CHECK(Q::summary(q, false).find("steps") != std::string::npos && Q::summary(q, true).find("etapas") != std::string::npos, "summary");
    CHECK(Q::summary(q3, true) == q3.errPt, "summary of a refusal");
    CHECK(std::string(Q::menuLabel().en) == "Quest and lore..." && std::string(Q::menuLabel().pt) == "Missão e lore...", "menu label");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("quest and lore core: ok (\"%s\", %zu steps, tone %s)\n", q.title.en.c_str(), q.steps.size(), q.tone.c_str());
    return 0;
}
