// Test of File > New world of the map editor: cindersworldgen.h (patch 0096). The presets and sizes, the id from the
// name (accents folded), the form errors in English and pt-BR, the spec JSON (the same bytes for the same form, the
// realms on and off, hunts and houses), the folder rules (a new or empty folder only, never the open map's), the
// runtime search (the package first, then the repository and the PATH, what is missing named), the command line and its
// shell text, the progress lines, the written files and the texts. The spec of every case is checked against
// mapeditor/tools/world_form_vectors.json; with --write it writes that file instead (world_form_test.py validates each
// spec with the generator's own schema). Run from the repository root.

#include "cindersworldgen.h"

#include <cstdio>
#include <cstring>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace W = cinders_worldgen;

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

static bool has(const std::string &s, const std::string &part) { return s.find(part) != std::string::npos; }

static int count(const std::string &s, const std::string &part)
{
    int n = 0;
    for (size_t at = s.find(part); at != std::string::npos; at = s.find(part, at + 1)) ++n;
    return n;
}

int main(int argc, char **argv)
{
    const bool write = argc > 1 && std::strcmp(argv[1], "--write") == 0;

    // ---- presets and sizes
    W::Form three = W::presetForm(W::ThreeRealms);
    CHECK(three.realms[0] && three.realms[1] && three.realms[2] && three.size == W::Medium && three.seed == 855,
          "three realms: all on, medium, seed 855");
    W::Form earth = W::presetForm(W::EarthOnly);
    CHECK(earth.realms[0] && !earth.realms[1] && !earth.realms[2] && earth.name == "Terra", "Terra alone");
    W::Form eh = W::presetForm(W::EarthAndHell);
    CHECK(eh.realms[0] && !eh.realms[1] && eh.realms[2], "Terra and Inferno");
    CHECK(W::presetForm(9).preset == W::ThreeRealms, "an unknown preset falls back to the three realms");
    for (int s = 0; s < W::SizeCount; ++s) {
        const W::SizeNumbers n = W::sizeNumbers(s);
        CHECK(n.plazaW <= n.cityW - 12 && n.plazaH <= n.cityH - 22, "the plaza fits the city with its teleport room");
        CHECK(n.cityW >= 50 && n.cityW <= 200 && n.huntW >= 36 && n.huntH <= 200 && n.plazaW >= 20 && n.plazaW <= 40,
              "sizes inside the schema");
    }
    CHECK(W::sizeNumbers(W::Small).huntW < W::sizeNumbers(W::Medium).huntW
              && W::sizeNumbers(W::Medium).huntW < W::sizeNumbers(W::Large).huntW,
          "the sizes grow");
    CHECK(W::huntsOf(three, 0) == 10 && W::huntsOf(three, 1) == 9 && W::huntsOf(three, 2) == 12, "medium hunts of the example");
    W::Form small = three;
    small.size = W::Small;
    CHECK(W::huntsOf(small, 2) == 5 && W::housesOf(small, 0) == 6, "small: fewer hunts, the realm's houses");
    small.hunts = 3;
    small.houses = 2;
    CHECK(W::huntsOf(small, 1) == 3 && W::housesOf(small, 2) == 2, "the form's own counts for every realm");

    // ---- ids
    CHECK(W::idFromName("The Three Realms") == "the_three_realms", "id from the name");
    CHECK(W::idFromName("  Céu e Inferno!! ") == "ceu_e_inferno", "accents folded, runs of others one _");
    CHECK(W::idFromName("ÁGUA Fría straße") == "agua_fria_strasse", "upper case accents and the sharp s");
    CHECK(W::idFromName("42 Mundos") == "mundos", "a letter first");
    CHECK(W::idFromName("!!") == "world" && W::idFromName("ab") == "ab_world", "at least 3 characters");
    CHECK(W::idFromName(std::string(70, 'x')).size() == 40, "at most 40");
    CHECK(W::validId("three_realms") && !W::validId("3realms") && !W::validId("ab") && !W::validId("Three"), "id rule");

    // ---- errors
    CHECK(W::errors(three).empty() && W::errors(earth).empty() && W::errors(eh).empty(), "the presets have no error");
    W::Form bad = three;
    bad.realms[0] = bad.realms[1] = bad.realms[2] = false;
    bad.seed = 0;
    bad.hunts = 17;
    bad.houses = 9;
    bad.name = "ab";
    const std::vector<W::Message> errs = W::errors(bad);
    CHECK(errs.size() == 5, "five errors: " + std::to_string(errs.size()));
    bool both = true;
    for (const W::Message &m : errs) both = both && !m.en.empty() && !m.pt.empty() && m.en != m.pt;
    CHECK(both, "each error in English and pt-BR");
    CHECK(W::specJson(bad).empty(), "no spec while there is an error");
    W::Form ctrl = three;
    ctrl.name = "Bad\x01name";
    CHECK(W::errors(ctrl).size() == 1, "a control character");
    W::Form badId = three;
    badId.id = "Bad Id";
    CHECK(W::errors(badId).size() == 1, "a bad id");
    W::Form seedMax = three;
    seedMax.seed = W::kSeedMax;
    CHECK(W::errors(seedMax).empty(), "the largest seed");
    seedMax.seed = W::kSeedMax + 1;
    CHECK(!W::errors(seedMax).empty(), "a seed over the schema");

    // ---- the spec
    const std::string spec3 = W::specJson(three);
    CHECK(spec3 == W::specJson(W::presetForm(W::ThreeRealms)), "the same form, the same bytes");
    CHECK(has(spec3, "\"schema\": \"chaos-world/1\"") && has(spec3, "\"id\": \"the_three_realms\"") && has(spec3, "\"seed\": 855")
              && has(spec3, "\"sea\": 60"),
          "head of the spec");
    CHECK(count(spec3, "\"theme\": ") == 3 && has(spec3, "\"theme\": \"sky\"") && count(spec3, "\"art\": ") == 1,
          "three continents, the sky with its art gate");
    CHECK(has(spec3, "\"count\": 12, \"size\": [90, 76], \"level\": [600, 2500]"), "Inferno's hunts");
    const std::string specE = W::specJson(earth);
    CHECK(count(specE, "\"theme\": ") == 1 && !has(specE, "\"art\"") && has(specE, "\"id\": \"terra\""), "Terra alone");
    W::Form quoted = earth;
    quoted.name = "Say \"hi\" \\ there";
    const std::string specQ = W::specJson(quoted);
    CHECK(has(specQ, "\"name\": \"Say \\\"hi\\\" \\\\ there\""), "the name escaped");
    W::Form seeded = three;
    seeded.seed = 7;
    CHECK(W::specJson(seeded) != spec3 && has(W::specJson(seeded), "\"seed\": 7,"), "another seed");
    CHECK(W::summary(three, false) == "3 continents, 31 hunts, 16 houses, Medium (seed 855)", "summary: " + W::summary(three, false));
    CHECK(W::summary(earth, true) == "1 continente, 10 hunts, 6 casas, Médio (semente 855)", "summary pt: " + W::summary(earth, true));
    CHECK(W::specFileName("x_world") == "x_world-spec.json" && W::commandFileName("x_world") == "x_world-command.txt", "file names");

    // ---- folders
    W::Message why;
    CHECK(W::outFolder("C:/worlds", three) == "C:/worlds/the_three_realms" && W::outFolder("C:/w/", earth) == "C:/w/terra",
          "the world's folder is <parent>/<id>");
    CHECK(!W::outFolderError("C:/worlds/terra", false, false, 0, "", true, &why), "a new folder");
    CHECK(!W::outFolderError("C:/worlds/terra", true, true, 0, "C:/maps/world.otbm", true, &why), "an empty folder");
    CHECK(W::outFolderError("C:/worlds/terra", true, true, 1, "", true, &why) && has(why.en, "not empty") && has(why.pt, "vazia"),
          "a folder with anything in it is refused");
    CHECK(W::outFolderError("C:/Maps/Terra", false, false, 0, "c:\\maps\\terra\\world.otbm", true, &why) && has(why.en, "open map"),
          "the open map's folder is refused (case folded on Windows)");
    CHECK(!W::outFolderError("/maps/Terra", false, false, 0, "/maps/terra/world.otbm", false, &why), "case kept elsewhere");
    CHECK(W::outFolderError("C:/worlds/terra", true, false, 0, "", true, &why), "a file of that name");
    CHECK(W::outFolderError("", false, false, 0, "", true, &why) && W::outFolderError("terra", false, false, 0, "", true, &why),
          "no folder picked");

    // ---- the runtime
    std::set<std::string> files;
    std::vector<std::pair<std::string, std::string>> path;
    W::Probe probe;
    probe.exists = [&](const std::string &p) { return files.count(p) > 0; };
    probe.which = [&](const std::string &n) {
        for (const auto &e : path)
            if (e.first == n) return e.second;
        return std::string();
    };
    W::Runtime none = W::findRuntime("C:/Editor", "", "", true, probe);
    CHECK(!none.ready() && W::missing(none).size() == 3, "nothing found: three things missing");
    files = {"C:/Editor/worldgen/server/tools/world_gen.py", "C:/Editor/worldgen/python/python.exe",
             "C:/Editor/worldgen/luajit/luajit.exe", "C:/Editor/worldgen/server/tools/areaplan/world_profiles/default.json",
             "D:/repo/server/tools/world_gen.py"};
    path = {{"python", "C:/Python312/python.exe"}, {"luajit", "C:/bin/luajit.exe"}};
    W::Runtime pk = W::findRuntime("C:/Editor", "D:/repo", "", true, probe);
    CHECK(pk.ready() && pk.source == "package" && pk.python == "C:/Editor/worldgen/python/python.exe"
              && pk.luajit == "C:/Editor/worldgen/luajit/luajit.exe" && pk.script == "C:/Editor/worldgen/server/tools/world_gen.py"
              && pk.profile == "C:/Editor/worldgen/server/tools/areaplan/world_profiles/default.json" && W::missing(pk).empty(),
          "the package first");
    files = {"D:/repo/server/tools/world_gen.py", "E:/py/python.exe"};
    W::Runtime repo = W::findRuntime("C:/Editor", "D:/repo", "", true, probe);
    CHECK(repo.ready() && repo.source == "repository" && repo.python == "C:/Python312/python.exe" && repo.luajit == "C:/bin/luajit.exe"
              && repo.profile.empty(),
          "then the repository and the PATH");
    CHECK(W::findRuntime("C:/Editor", "D:/repo", "E:/py/python.exe", true, probe).python == "E:/py/python.exe", "a named Python first");
    CHECK(W::findRuntime("C:/Editor", "D:/repo", "E:/nope.exe", true, probe).python == "C:/Python312/python.exe",
          "a named Python that is not there is passed over");
    path = {{"py", "C:/Windows/py.exe"}};
    W::Runtime launcher = W::findRuntime("C:/Editor", "D:/repo", "", true, probe);
    CHECK(launcher.python == "C:/Windows/py.exe" && launcher.pythonArgs == std::vector<std::string>{"-3"} && !launcher.ready()
              && W::missing(launcher).size() == 1,
          "the py launcher with -3; luajit missing");
    CHECK(W::findRuntime("/opt/ed", "D:/repo", "", false, probe).python.empty(), "no py launcher off Windows");

    // ---- the command
    const std::vector<std::string> args = W::arguments(pk, "C:/My Worlds/terra/terra-spec.json", "C:/My Worlds/terra", "");
    CHECK(args.size() == 9 && args[0] == "-I" && args[1] == "-X" && args[2] == "utf8" && args[3] == "-u" && args[4] == pk.script
              && args[5] == "C:/My Worlds/terra/terra-spec.json" && args[6] == "--out" && args[8] == "--progress",
          "the arguments");
    const std::vector<std::string> args2 = W::arguments(launcher, "s.json", "out", "p.json");
    CHECK(args2.front() == "-3" && args2[args2.size() - 2] == "--profile" && args2.back() == "p.json", "py -3 and the profile");
    const std::string win = W::commandText(pk, args, true);
    CHECK(win == "set LUAJIT=C:/Editor/worldgen/luajit/luajit.exe\r\nC:/Editor/worldgen/python/python.exe -I -X utf8 -u "
                 "C:/Editor/worldgen/server/tools/world_gen.py \"C:/My Worlds/terra/terra-spec.json\" --out \"C:/My Worlds/terra\" "
                 "--progress\r\n",
          "the Windows command: " + win);
    const std::string posix = W::commandText(W::Runtime{}, W::arguments(W::Runtime{}, "/w/it's.json", "/w", ""), false);
    CHECK(posix == "LUAJIT=luajit python3 -I -X utf8 -u server/tools/world_gen.py '/w/it'\\''s.json' --out /w --progress\n",
          "the shell command without a runtime: " + posix);

    // ---- progress
    W::Progress p;
    CHECK(W::parseProgress("PROGRESS cont=0/3 stage=city k=1/1 id=terra_city", p) && p.conts == 3 && p.stage == "city"
              && p.id == "terra_city" && W::fraction(p) == 0.0,
          "the first line");
    CHECK(W::parseProgress("PROGRESS cont=1/3 stage=hunt k=4/10 id=ceu_hunt_04", p), "a hunt line");
    const double f1 = W::fraction(p);
    CHECK(f1 > 0.30 && f1 < 0.60, "a hunt in the middle continent: " + std::to_string(f1));
    CHECK(W::progressText(p, false) == "41% continent 2/3, hunt 4/10 (ceu_hunt_04)", "text: " + W::progressText(p, false));
    CHECK(W::progressText(p, true) == "41% continente 2/3, hunt 4/10 (ceu_hunt_04)", "pt text: " + W::progressText(p, true));
    const char *order[] = {"PROGRESS cont=0/2 stage=city k=1/1 id=a",      "PROGRESS cont=0/2 stage=sewer k=1/1 id=a",
                           "PROGRESS cont=0/2 stage=hunt k=1/2 id=a",      "PROGRESS cont=0/2 stage=hunt k=2/2 id=a",
                           "PROGRESS cont=0/2 stage=link k=1/1 id=a",      "PROGRESS cont=1/2 stage=city k=1/1 id=b",
                           "PROGRESS cont=1/2 stage=link k=3/3 id=b",      "PROGRESS cont=2/2 stage=merge k=1/1 id=w",
                           "PROGRESS cont=2/2 stage=write k=1/1 id=w",     "PROGRESS cont=2/2 stage=audit k=1/1 id=w"};
    double last = -1.0;
    bool rising = true;
    for (const char *line : order) {
        W::Progress q;
        rising = rising && W::parseProgress(line, q) && W::fraction(q) > last && W::fraction(q) <= 0.95;
        last = rising ? W::fraction(q) : last;
    }
    CHECK(rising, "the share rises line by line and stays under 96 %");
    CHECK(W::parseProgress("PROGRESS cont=2/2 stage=audit k=1/1 id=w", p) && W::progressText(p, true) == "95% auditoria do mapa e das casas (w)",
          "audit text: " + W::progressText(p, true));
    W::Progress keep = p;
    for (const char *badLine : {"PROGRESS cont=0/0 stage=city k=1/1", "PROGRESS cont=4/3 stage=city k=1/1", "PROGRESS cont=0/3 stage=fly k=1/1",
                                "PROGRESS cont=0/3 stage=hunt k=0/2", "PROGRESS cont=0/3 stage=hunt k=3/2", "PROGRESS cont=a/3 stage=hunt k=1/2",
                                "PROGRESS stage=hunt k=1/2", "progress cont=0/3 stage=hunt k=1/2", "terra (earth): city", ""})
        CHECK(!W::parseProgress(badLine, p), std::string("refused: ") + badLine);
    CHECK(p.id == keep.id && p.stage == keep.stage, "a refused line leaves the progress as it was");

    // ---- the files written
    W::Outputs o;
    CHECK(!o.complete(), "nothing yet");
    for (const char *line : {"wrote C:/w/terra/terra-house.xml", "wrote C:/w/terra/terra.json", "wrote C:/w/terra/terra-notes.txt",
                             "wrote C:/w/terra/terra.otbm\r", "wrote C:/w/terra/terra-spawn.xml"})
        CHECK(W::parseWrote(line, o), std::string("parsed: ") + line);
    CHECK(o.complete() && o.otbm == "C:/w/terra/terra.otbm" && o.spawn == "C:/w/terra/terra-spawn.xml" && o.house == "C:/w/terra/terra-house.xml"
              && o.manifest == "C:/w/terra/terra.json" && o.notes == "C:/w/terra/terra-notes.txt",
          "every file by its name");
    CHECK(!W::parseWrote("wrote ", o) && !W::parseWrote("wrote C:/w/x.png", o) && !W::parseWrote("rewrote x.otbm", o), "other lines");
    CHECK(W::isErrorLine("ERROR the world spec has errors:") && !W::isErrorLine("WARN x") && !W::isErrorLine("ERRORS"), "error lines");
    CHECK(W::doneText(true, 0, false, true) == "Mundo pronto." && W::doneText(false, 0, true, false) == "Cancelled: nothing was opened."
              && has(W::doneText(false, 1, false, false), "exit code 1"),
          "end texts");
    CHECK(std::string(W::menuLabel().en) == "New world" && std::string(W::menuLabel().pt) == "Novo mundo", "menu words");

    // ---- the committed vectors
    struct Case {
        const char *name;
        W::Form form;
    };
    std::vector<Case> cases = {{"three_realms_medium", three}, {"terra_alone", earth}, {"terra_inferno", eh}};
    W::Form s3 = three;
    s3.size = W::Small;
    s3.seed = 42;
    s3.hunts = 3;
    s3.houses = 2;
    s3.name = "Mundo Pequeno";
    cases.push_back({"small_three_hunts", s3});
    W::Form l1 = earth;
    l1.size = W::Large;
    l1.hunts = 16;
    l1.houses = 8;
    l1.id = "big_terra";
    cases.push_back({"large_terra", l1});
    W::Form sky = three;
    sky.realms[0] = sky.realms[2] = false;
    sky.name = "Céu sozinho";
    cases.push_back({"sky_alone", sky});
    std::string text = "{\n  \"note\": \"written by worldgen_core_test.cpp --write (O856); world_form_test.py validates each spec\",\n  \"cases\": [";
    for (size_t i = 0; i < cases.size(); ++i) {
        const std::string spec = W::specJson(cases[i].form);
        CHECK(!spec.empty(), std::string("a spec for ") + cases[i].name);
        text += std::string(i ? ",\n" : "\n") + "    {\"name\": " + W::jsonString(cases[i].name) + ", \"spec\": " + W::jsonString(spec) + "}";
    }
    text += "\n  ]\n}\n";
    const char *vectors = "mapeditor/tools/world_form_vectors.json";
    if (write) {
        std::ofstream(vectors, std::ios::binary) << text;
        std::printf("wrote %s\n", vectors);
    } else
        CHECK(readFile(vectors) == text, std::string(vectors) + " is current (worldgen_core_test --write)");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("worldgen core: all checks passed (%zu vector specs)\n", cases.size());
    return 0;
}
