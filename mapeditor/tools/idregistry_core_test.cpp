// Test of the action id and unique id manager of the map editor: cindersidregistry.h (with cindersjson.h and
// cinderstilecore.h of 0040). Synthetic lists only: duplicate unique ids, ids with no script, script ids and ranges
// not on the map, ids outside the reserved ranges, action / unique clashes, overlapping ranges, ids above 65535,
// free id suggestions, text and csv, bad input and 100000 map uses under a time budget. Run from the repository root.

#include "cindersidregistry.h"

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

namespace I = cinders_idregistry;

static const I::Finding *find(const I::Report &r, const std::string &code, int id)
{
    for (const I::Finding &f : r.findings)
        if (f.code == code && f.id == id) return &f;
    return nullptr;
}

static void testEmpty()
{
    I::Registry reg;
    const I::Report r = reg.check();
    CHECK(r.findings.empty() && r.notes.empty(), "nothing in, nothing out");
    CHECK(r.summary() == "0 errors, 0 warnings, 0 notes for 0 action ids and 0 unique ids on the map", "summary: " + r.summary());
    CHECK(r.summary(true) == "0 erros, 0 avisos, 0 informações para 0 action ids e 0 unique ids no mapa", "summary pt");
    CHECK(r.csv() == "severity,code,kind,id,id_to,x,y,z,item,count,file,text_en,text_pt\n", "csv header only");
    std::vector<std::string> notes;
    CHECK(reg.suggestFree(I::Kind::Action, "doors", 3, &notes).empty() && notes.size() == 1, "no range to suggest from");
}

static I::Registry sample()
{
    I::Registry reg;
    reg.map = {
        {100, 200, 7, 1740, 0, 5001},  // chest, unique 5001
        {101, 200, 7, 1740, 0, 5001},  // the same unique again
        {102, 200, 7, 1740, 0, 5002},  // handled by the range
        {110, 210, 7, 5099, 2001, 0},  // a door, action 2001, handled
        {111, 210, 7, 5099, 2002, 0},  // a door with no script
        {120, 220, 6, 1945, 9000, 0},  // a lever, out of every action range
        {130, 230, 7, 1740, 3000, 3000} // a chest using 3000 as both kinds
    };
    reg.scripts = {
        {"actions/doors.lua", I::Kind::Action, 2001, 2001},
        {"actions/levers.lua", I::Kind::Action, 9000, 9000},
        {"actions/chests.lua", I::Kind::Unique, 5001, 5010},
        {"actions/old.lua", I::Kind::Action, 2500, 2500},  // not on the map
        {"actions/empty.lua", I::Kind::Unique, 6000, 6100}, // a range with nothing on the map
        {"actions/both.lua", I::Kind::Action, 3000, 3000},
        {"actions/both.lua", I::Kind::Unique, 3000, 3000},
    };
    reg.reserved = {
        {"doors", I::Kind::Action, 2000, 2999},
        {"chests", I::Kind::Unique, 5000, 5999},
        {"chests", I::Kind::Unique, 6000, 6199},
        {"special", I::Kind::Action, 3000, 3099},
        {"quests", I::Kind::Unique, 3000, 3099},
        {"levers", I::Kind::Action, 2900, 3005}, // overlaps doors and special
    };
    return reg;
}

static void testSample()
{
    const I::Registry reg = sample();
    const I::Report r = reg.check();
    CHECK(r.mapActionIds == 4 && r.mapUniqueIds == 3, "distinct ids on the map");

    const I::Finding *dup = find(r, "DUP_UNIQUE", 5001);
    CHECK(r.count("DUP_UNIQUE") == 1 && dup && dup->count == 2 && dup->x == 100 && dup->itemId == 1740, "unique 5001 twice");
    CHECK(dup && dup->en == "unique id 5001 is on 2 items (100,200,7, 101,200,7): give each its own id", "dup text: " + (dup ? dup->en : ""));
    CHECK(dup && dup->pt == "unique id 5001 está em 2 itens (100,200,7, 101,200,7): dê um id próprio a cada um", "dup text pt");

    const I::Finding *un = find(r, "UNHANDLED", 2002);
    CHECK(r.count("UNHANDLED") == 1 && un && un->kind == I::Kind::Action && un->x == 111, "action 2002 has no script");
    CHECK(un && un->en == "action id 2002 at 111,210,7 (item 5099) has no script: it does nothing", "unhandled text");
    CHECK(un && un->pt == "action id 2002 em 111,210,7 (item 5099) não tem script: não faz nada", "unhandled pt");
    CHECK(!find(r, "UNHANDLED", 5002), "5002 is in the handled range 5001-5010");

    const I::Finding *old = find(r, "SCRIPT_UNUSED", 2500);
    CHECK(old && old->severity == I::Severity::Info && old->file == "actions/old.lua", "script id 2500 not on the map");
    CHECK(old && old->en == "action id 2500 of actions/old.lua is not on the map", "unused text");
    const I::Finding *emp = find(r, "SCRIPT_UNUSED", 6000);
    CHECK(emp && emp->idTo == 6100 && emp->en == "no unique id of 6000-6100 (actions/empty.lua) is on the map", "unused range text");
    CHECK(!find(r, "SCRIPT_UNUSED", 5001), "the chest range has ids on the map");
    CHECK(r.count("SCRIPT_UNUSED") == 2, "two unused script entries");

    const I::Finding *out = find(r, "OUT_OF_RANGE", 9000);
    CHECK(out && out->x == 120 && out->kind == I::Kind::Action, "map action 9000 is out of range");
    int outs = 0;
    for (const I::Finding &f : r.findings) outs += f.code == "OUT_OF_RANGE";
    CHECK(outs == 2, "the map id and the script id 9000: " + std::to_string(outs));

    const I::Finding *cl = find(r, "KIND_CLASH", 3000);
    CHECK(r.count("KIND_CLASH") == 1 && cl && cl->idTo == 3000 && cl->x == 130, "3000 as both kinds");
    CHECK(cl && cl->pt.find("action id e como unique id") != std::string::npos, "clash text pt");

    CHECK(r.count("RANGE_OVERLAP") == 2, "levers overlap doors and special: " + std::to_string(r.count("RANGE_OVERLAP")));
    const I::Finding *ov = find(r, "RANGE_OVERLAP", 2900);
    CHECK(ov && ov->idTo == 2999, "doors and levers share 2900-2999");
    CHECK(r.count("RANGE_OVERLAP") == 2 && !find(r, "RANGE_OVERLAP", 6000), "the two chest ranges share a label: no overlap");

    CHECK(r.errors == 0 && r.findings.front().severity == I::Severity::Warning && r.findings.back().severity == I::Severity::Info,
          "sorted by severity");
    const std::string t = r.text();
    CHECK(t.find("warning UNHANDLED action 2002: action id 2002 at") != std::string::npos, "text line");
    CHECK(t.find("info SCRIPT_UNUSED unique 6000-6100: ") != std::string::npos, "text range");
    CHECK(r.text(true).find("aviso UNHANDLED action 2002: action id 2002 em") != std::string::npos, "text pt");
    const std::string c = r.csv();
    CHECK(c.find("warning,DUP_UNIQUE,unique,5001,0,100,200,7,1740,2,,\"unique id 5001 is on 2 items (100,200,7, 101,200,7): give each its own id\",")
              != std::string::npos,
          "csv row quoted");
    CHECK(I::Report::quote("say \"hi\", ok") == "\"say \"\"hi\"\", ok\"", "csv quote");

    // the same lists give the same report
    CHECK(reg.check().csv() == c, "deterministic");
}

static void testSuggest()
{
    I::Registry reg = sample();
    std::vector<std::string> notes;
    // doors 2000-2999: 2001 and 2002 on the map, 2500 in a script
    const std::vector<int> d = reg.suggestFree(I::Kind::Action, "doors", 3, &notes);
    CHECK((d == std::vector<int>{2000, 2003, 2004}), "lowest free door ids");
    // chests: 5000-5999 and 6000-6199, 5001-5010 and 6000-6100 busy
    const std::vector<int> ch = reg.suggestFree(I::Kind::Unique, "chests", 2, &notes);
    CHECK((ch == std::vector<int>{5000, 5011}), "lowest free chest ids");
    CHECK(notes.empty(), "no note when there is room");
    // quests 3000-3099 unique: 3000 busy (both kinds)
    const std::vector<int> q = reg.suggestFree(I::Kind::Unique, "quests", 1);
    CHECK((q == std::vector<int>{3001}), "3000 is busy");
    // a small range runs out
    reg.reserved.push_back({"tiny", I::Kind::Action, 2001, 2003});
    const std::vector<int> tiny = reg.suggestFree(I::Kind::Action, "tiny", 5, &notes);
    CHECK((tiny == std::vector<int>{2003}) && notes.size() == 1, "only one free id in tiny");
    CHECK(reg.suggestFree(I::Kind::Action, "doors", 0).empty(), "zero asked");
    CHECK(reg.suggestFree(I::Kind::Unique, "doors", 2).empty(), "doors is an action range");
    // a range that a script fills to the top
    reg.reserved.push_back({"top", I::Kind::Action, 65530, 70000});
    reg.scripts.push_back({"x.lua", I::Kind::Action, 65000, 2147483647});
    CHECK(reg.suggestFree(I::Kind::Action, "top", 3).empty(), "a busy range up to the int limit");
}

static void testBadInput()
{
    I::Registry reg;
    reg.map = {{1, 1, 7, 100, -5, 0}, {2, 2, 7, 100, 0, 70000}, {3, 3, 7, 100, 0, 0}};
    reg.scripts = {{"bad.lua", I::Kind::Action, 0, 3}, {"rev.lua", I::Kind::Unique, 9, 4}, {"big.lua", I::Kind::Unique, 65000, 66000}};
    reg.reserved = {{"broken", I::Kind::Action, 50, 10}};
    const I::Report r = reg.check();
    CHECK(r.notes.size() == 4, "negative map id, two bad script ranges, a bad reserved range: " + std::to_string(r.notes.size()));
    CHECK(r.errors == 2 && find(r, "ID_TOO_BIG", 70000) && find(r, "ID_TOO_BIG", 65000), "ids above 65535");
    CHECK(r.findings.front().severity == I::Severity::Error, "errors first");
    CHECK(r.mapUniqueIds == 1 && r.mapActionIds == 0, "an item with no id is skipped");
}

static void testClashRanges()
{
    I::Registry reg;
    reg.scripts = {{"a.lua", I::Kind::Action, 100, 200}, {"u.lua", I::Kind::Unique, 150, 300}, {"u2.lua", I::Kind::Unique, 190, 195}};
    const I::Report r = reg.check();
    const I::Finding *cl = find(r, "KIND_CLASH", 150);
    CHECK(r.count("KIND_CLASH") == 1 && cl && cl->idTo == 200 && cl->x == -1, "range clash 150-200, no map position");
}

static void testBig()
{
    I::Registry reg;
    for (int i = 0; i < 100000; ++i) {
        I::MapUse u;
        u.x = i % 2000;
        u.y = i / 2000;
        u.z = 7;
        u.itemId = 1740;
        u.actionId = 1000 + (i % 30000);
        u.uniqueId = (i % 3 == 0) ? 40000 + (i % 20000) : 0;
        reg.map.push_back(u);
    }
    for (int i = 0; i < 2000; ++i) reg.scripts.push_back({"s" + std::to_string(i) + ".lua", I::Kind::Action, 1000 + i * 10, 1000 + i * 10 + 5});
    reg.reserved = {{"all", I::Kind::Action, 1000, 30999}, {"u", I::Kind::Unique, 40000, 65535}};
    const auto t0 = std::chrono::steady_clock::now();
    const I::Report r = reg.check();
    const std::vector<int> f = reg.suggestFree(I::Kind::Unique, "u", 10);
    const std::string csv = r.csv();
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("100000 map uses, 2000 scripts: %.3f s, %s\n", s, r.summary().c_str());
    CHECK(s < kBudget, "under the time budget: " + std::to_string(s) + " s");
    CHECK(f.size() == 10 && f[0] == 60000, "free unique ids after the busy block");
    CHECK(r.count("DUP_UNIQUE") > 0 && r.count("UNHANDLED") > 0, "a big map has findings");
}

int main()
{
    testEmpty();
    testSample();
    testSuggest();
    testBadInput();
    testClashRanges();
    testBig();
    CHECK(std::string(I::codeLabel("KIND_CLASH").pt) == "Mesmo número como action e unique id", "code label");
    CHECK(std::string(I::panelTitle().en) == "Action and unique ids...", "panel title");
    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("idregistry core: all checks passed\n");
    return 0;
}
