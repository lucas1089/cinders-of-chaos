// Test of the project bundles of the map editor (O936): cindersbundle.h (patch 0214) with cindersjson.h (0040). Names
// and paths cleaned and checked, the user's brushes against a stock snapshot, the manifest written and read back, bad
// entries left out with their reasons, the import plan (add, rename, skip, the same), its report in English and
// pt-BR, brushes merged into a brushes file, the file names of renamed entries.

#include "cindersbundle.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                   \
        }                                                                                                              \
    } while (0)

namespace B = cinders_bundle;
using cinders_json::Value;

static Value json(const std::string &text)
{
    Value v;
    cinders_json::parse(text, v, nullptr);
    return v;
}

int main()
{
    // names
    CHECK(B::cleanName("  My  cave\t walls ") == "My cave walls", "spaces");
    CHECK(B::cleanName("../etc/passwd") == "etc passwd", "no dots first, no slashes");
    CHECK(B::cleanName("a:b*c?d\"e<f>g|h\\i") == "a b c d e f g h i", "forbidden letters");
    CHECK(B::cleanName("name.") == "name" && B::cleanName("...").empty() && B::cleanName("").empty(), "dots at the end");
    CHECK(B::cleanName(std::string(100, 'x')).size() == B::kNameMax, "cut");
    CHECK(B::cleanName("Caverna úmida") == "Caverna úmida", "UTF-8 kept");

    // paths
    CHECK(B::safePath("concepts/Cave.json", "concept") && B::safePath("rooms/Hall (2).otbm", "room"), "good paths");
    CHECK(B::safePath("templates/sub/x.json", "template"), "a sub folder");
    CHECK(!B::safePath("concepts/../x.json", "concept") && !B::safePath("/concepts/x.json", "concept"), "no .. or leading slash");
    CHECK(!B::safePath("rooms/x.json", "concept") && !B::safePath("concepts/x.json", "brush"), "the folder of its kind");
    CHECK(!B::safePath("concepts/C:x.json", "concept") && !B::safePath("concepts\\x.json", "concept"), "no drive or backslash");
    CHECK(!B::safePath("concepts//x.json", "concept") && !B::safePath("concepts/./x", "concept") && !B::safePath("concepts/", "concept"), "empty segments");
    CHECK(!B::safePath("concepts/" + std::string(250, 'a'), "concept"), "too long");
    CHECK(B::bundlePath("room", "Hall:1.otbm") == "rooms/Hall 1.otbm", "bundle path");

    // the user's brushes against the stock snapshot
    const Value stock = json(R"({"grounds": {"grass": {"id": 1}, "sand": {"id": 2}}, "walls": {"stone": [1, 2]}, "version": 3})");
    const Value current = json(R"({"grounds": {"grass": {"id": 1}, "sand": {"id": 9}, "lava": {"id": 5}},
                                   "walls": {"stone": [1, 2]}, "doodads": {"tree": {"items": [7]}}, "version": 3, "names": {"a": "b"}})");
    const std::vector<B::BrushRef> mine = B::userBrushes(current, stock);
    CHECK(mine.size() == 3, "three user brushes: " + std::to_string(mine.size()));
    CHECK(mine[0].section == "grounds" && mine[0].name == "sand" && mine[1].name == "lava" && mine[2].section == "doodads", "changed, new, new section");
    CHECK(B::userBrushes(current, current).empty(), "nothing against itself");
    CHECK(B::userBrushes(current, Value()).size() == 5, "no snapshot: every brush");

    // the manifest
    std::vector<B::Entry> entries;
    B::Entry e;
    e.kind = "brush";
    e.section = "grounds";
    e.name = "lava";
    e.data = json(R"({"id": 5})");
    entries.push_back(e);
    e = B::Entry();
    e.kind = "palette";
    e.name = "Crypt";
    e.data = json("[1548, 2128]");
    entries.push_back(e);
    e = B::Entry();
    e.kind = "stamp";
    e.name = "Stamp 1";
    e.data = json(R"({"name": "Stamp 1", "variants": []})");
    entries.push_back(e);
    e = B::Entry();
    e.kind = "concept";
    e.name = "Cave";
    e.files = {"concepts/Cave.json"};
    entries.push_back(e);
    e = B::Entry();
    e.kind = "room";
    e.name = "Hall";
    e.files = {"rooms/Hall.otbm", "rooms/Hall.json"};
    entries.push_back(e);
    e = B::Entry();
    e.kind = "template";
    e.name = "Rift";
    e.files = {"templates/Rift.json"};
    entries.push_back(e);
    for (const B::Entry &x : entries) CHECK(B::entryProblem(x).empty(), "good entry " + x.name + ": " + B::entryProblem(x));
    const std::string manifest = B::toJson(entries, 1796731200);
    CHECK(manifest.find("\"format\": \"cinders-bundle\"") != std::string::npos && manifest.find("\"created\": 1796731200") != std::string::npos, "manifest head");
    std::vector<B::Entry> back;
    B::ReadResult r = B::fromJson(manifest, back);
    CHECK(r.ok && r.skipped.empty() && back.size() == 6 && r.created == 1796731200, "read back");
    CHECK(back[4].files.size() == 2 && back[0].section == "grounds" && cinders_json::dump(back[1].data) == cinders_json::dump(json("[1548, 2128]")), "fields back");
    CHECK(B::toJson(back, 1796731200) == manifest, "the same manifest twice");

    // bad entries
    const std::string bad = R"({"format": "cinders-bundle", "version": 1, "entries": [
        {"kind": "brush", "name": "x", "section": "grounds", "data": {"id": 1}},
        {"kind": "spell", "name": "x"},
        {"kind": "brush", "name": "y", "section": "a b", "data": {}},
        {"kind": "brush", "name": "z", "section": "walls", "data": 4},
        {"kind": "palette", "name": "p", "data": [1, 70000]},
        {"kind": "palette", "name": "q", "data": [1.5]},
        {"kind": "concept", "name": "c", "files": ["concepts/../../evil.json"]},
        {"kind": "concept", "name": "d", "files": []},
        {"kind": "room", "name": "../r", "files": ["rooms/r.otbm"]},
        {"kind": "stamp", "name": "s", "data": []},
        5]})";
    r = B::fromJson(bad, back);
    CHECK(r.ok && back.size() == 1 && r.skipped.size() == 10, "one good of eleven: " + std::to_string(back.size()) + " / " + std::to_string(r.skipped.size()));
    CHECK(r.skipped[0] == "#2: unknown kind \"spell\"" && r.skipped[3].find("bad id") != std::string::npos
              && r.skipped[5].find("unsafe path") != std::string::npos && r.skipped[6] == "#8: no files" && r.skipped[8] == "#10: no stamp data"
              && r.skipped[9] == "#11: not an object",
          "reasons: " + r.skipped[3] + " / " + r.skipped[5]);
    CHECK(r.skipped[7] == "#9: no good name", "a name with a path in it: " + r.skipped[7]);
    CHECK(!B::fromJson("{}", back).ok && B::fromJson("{}", back).error == "not a bundle", "not a bundle");
    CHECK(B::fromJson(R"({"format": "cinders-bundle", "version": 2, "entries": []})", back).error.find("newer") != std::string::npos, "a newer bundle");
    CHECK(!B::fromJson(R"({"format": "cinders-bundle", "version": 1})", back).ok, "no entries");
    CHECK(!B::fromJson("nope", back).ok, "not JSON");

    // the import plan
    std::vector<B::Have> have = {
        {"brush", "grounds", "LAVA", ""},                          // taken (no case), other data
        {"palette", "", "Crypt", cinders_json::dump(json("[1548,2128]"))},                   // the same
        {"stamp", "", "Stamp 1", "{}"},                            // taken
        {"concept", "", "Cave", ""}, {"concept", "", "Cave (2)", ""}, // taken twice
        {"brush", "walls", "lava", ""},                             // another section: no conflict for grounds
    };
    std::vector<B::Decision> d = B::plan(entries, have, B::Policy::Rename);
    CHECK(d.size() == 6, "a decision an entry");
    CHECK(d[0].action == B::Action::Rename && d[0].name == "lava (2)", "brush renamed: " + d[0].name);
    CHECK(d[1].action == B::Action::Same, "the same palette skipped");
    CHECK(d[2].action == B::Action::Rename && d[2].name == "Stamp 1 (2)", "stamp renamed");
    CHECK(d[3].action == B::Action::Rename && d[3].name == "Cave (3)", "the next free name");
    CHECK(d[4].action == B::Action::Add && d[5].action == B::Action::Add, "new ones added");
    d = B::plan(entries, have, B::Policy::Skip);
    CHECK(d[0].action == B::Action::Skip && d[1].action == B::Action::Same && d[3].action == B::Action::Skip && d[4].action == B::Action::Add, "skip policy");
    // two entries of the bundle with one name: the second is renamed against the first
    std::vector<B::Entry> twice = {entries[3], entries[3]};
    d = B::plan(twice, {}, B::Policy::Rename);
    CHECK(d[0].action == B::Action::Add && d[1].action == B::Action::Rename && d[1].name == "Cave (2)", "a repeat inside the bundle");
    // a long name keeps its suffix within the limit
    std::vector<B::Entry> longOne = {entries[3]};
    longOne[0].name = std::string(B::kNameMax, 'n');
    d = B::plan(longOne, {{"concept", "", longOne[0].name, ""}}, B::Policy::Rename);
    CHECK(d[0].name.size() == B::kNameMax && d[0].name.substr(d[0].name.size() - 4) == " (2)", "suffix inside the limit");

    // the report
    d = B::plan(entries, have, B::Policy::Rename);
    std::vector<std::string> rep = B::report(entries, d, false);
    CHECK(rep.size() == 7 && rep[0] == "Imported 2, renamed 3, skipped 1 (1 the same).", "summary: " + rep[0]);
    CHECK(rep[1] == "Brush (grounds) \"lava\": the name is taken, imported as \"lava (2)\"", "a rename line: " + rep[1]);
    CHECK(rep[2] == "Palette \"Crypt\": the same as the one there, skipped", "a same line");
    rep = B::report(entries, d, true);
    CHECK(rep[0] == "Importados 2, renomeados 3, ignorados 1 (1 iguais)." && rep[5] == "Sala \"Hall\": importado", "pt-BR: " + rep[0]);
    d = B::plan(entries, have, B::Policy::Skip);
    rep = B::report(entries, d, false);
    CHECK(rep[0] == "Imported 2, renamed 0, skipped 4 (1 the same)." && rep[1].find("skipped") != std::string::npos, "skip report: " + rep[0]);

    // brushes merged
    Value file = json(R"({"grounds": {"lava": {"id": 1}}, "version": 3})");
    d = B::plan({entries[0]}, {{"brush", "grounds", "lava", ""}}, B::Policy::Rename);
    CHECK(B::mergeBrushes(file, {entries[0]}, d) == 1, "one brush written");
    CHECK(cinders_json::dump(file) == cinders_json::dump(json(R"J({"grounds":{"lava":{"id":1},"lava (2)":{"id":5}},"version":3})J")), "merged: " + cinders_json::dump(file));
    B::Entry wall = entries[0];
    wall.section = "walls";
    wall.name = "w";
    std::vector<B::Decision> dw = B::plan({wall}, {}, B::Policy::Rename);
    CHECK(B::mergeBrushes(file, {wall}, dw) == 1 && file.get("walls") && file.get("walls")->get("w"), "a new section made");
    d = B::plan({entries[0]}, {{"brush", "grounds", "lava", ""}}, B::Policy::Skip);
    CHECK(B::mergeBrushes(file, {entries[0]}, d) == 0, "a skipped brush is not written");

    // file names of imported entries
    CHECK(B::importFileName("concepts/Cave.json", "Cave", "Cave (3)") == "Cave (3).json", "renamed file");
    CHECK(B::importFileName("rooms/Hall.otbm", "Hall", "Hall") == "Hall.otbm", "same name");
    CHECK(B::importFileName("rooms/other.json", "Hall", "Hall (2)") == "other.json", "a file not named after the entry");

    // words
    for (const char *k : {"export", "import", "exportTitle", "importTitle", "help", "conflict", "rename", "skip", "pick",
                          "nothing", "notBundle", "noMap", "written", "preview", "run", "cancel"})
        CHECK(B::word(k, false) != k && B::word(k, true) != k && B::word(k, false) != B::word(k, true), std::string("word ") + k);
    for (const std::string &k : B::kinds()) CHECK(B::kindLabel(k, false) != B::kindLabel(k, true), "kind label " + k);

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("bundle core: ok\n");
    return 0;
}
