// Test of the New world follow-ups of the map editor: cindersworldrun.h (patch 0097, O861). The client pair read from
// the loaded items (the highest pair whose marker item is known; the markers held to the repository's id files), the
// dialog's number before it, the items.xml search (the user's file, then data/<version>/items.xml, then
// data/1098/items.xml), the arguments added for world_gen.py, the notes in English and pt-BR, the stop plan of the
// process tree (Windows job, else SIGTERM then SIGKILL to the group) and the area planner beside world_gen.py. Run from
// the repository root.

#include "cindersworldrun.h"

#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>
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

namespace R = cinders_worldrun;

static std::string readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

static bool has(const std::string &s, const std::string &part) { return s.find(part) != std::string::npos; }

int main()
{
    // the markers, highest pair first, against the repository's own files
    const std::vector<R::PairMark> &marks = R::pairMarks();
    CHECK(marks.size() == 3 && marks[0].pair == 97 && marks[1].pair == 93 && marks[2].pair == 83, "marks in order");
    for (size_t i = 1; i < marks.size(); ++i) CHECK(marks[i - 1].pair > marks[i].pair, "highest first");
    const std::string heaven = readFile("server/data/lib/chaos_ruined_heaven_ids.lua");
    CHECK(has(heaven, "M.PAIR = 97") && has(heaven, "M.first = 49264"), "ruined heaven marker (run from the repository root)");
    const std::string xmas = readFile("server/data/lib/chaos_xmas_decor_ids.lua");
    CHECK(has(xmas, "M.PAIR = 93") && has(xmas, "M.first = 48606"), "Christmas marker");
    const std::string cliff = readFile("client/tools/sprites/art_import/cliff_art.csv");
    CHECK(has(cliff, ",44564,48564,"), "cliff marker");
    const std::string pairs = readFile("server/tools/client_pair.py");
    CHECK(has(pairs, "PAIR_RUINED_HEAVEN = 97") && has(pairs, "PAIR_XMAS = 93") && has(pairs, "PAIR_CLIFF = 83"), "pair numbers");
    CHECK(R::kSkyPair == 97, "sky pair");

    // detection
    std::set<int> known;
    auto knows = [&known](int id) { return known.count(id) > 0; };
    CHECK(R::detectPair(knows) == 0, "nothing known");
    CHECK(R::detectPair({}) == 0, "no probe");
    known.insert(48564);
    CHECK(R::detectPair(knows) == 83, "cliff only");
    known.insert(48606);
    CHECK(R::detectPair(knows) == 93, "Christmas");
    known.insert(49264);
    CHECK(R::detectPair(knows) == 97, "ruined heaven");
    known = {49264};
    CHECK(R::detectPair(knows) == 97, "the highest marker alone");

    // the dialog's number first
    CHECK(R::chosenPair(0, 97) == 97 && R::chosenPair(0, 0) == 0, "auto");
    CHECK(R::chosenPair(96, 97) == 96 && R::chosenPair(97, 0) == 97, "set here");
    CHECK(R::chosenPair(-3, 83) == 83 && R::chosenPair(1000, 0) == 0, "out of range is auto");
    CHECK(R::pairText(0, 97, false) == "pair 97 (from the loaded items)", R::pairText(0, 97, false));
    CHECK(R::pairText(96, 97, true) == "par 96 (definido aqui)", R::pairText(96, 97, true));
    CHECK(R::pairText(0, 0, false) == "pair: the generator's default", "default");
    CHECK(R::pairText(0, 0, true) == "par: padrão do gerador", "default pt");

    // items.xml
    {
        const std::vector<std::string> c = R::itemsXmlCandidates("C:/ed/data", 1098);
        CHECK(c.size() == 1 && c[0] == "C:/ed/data/1098/items.xml", "1098 once");
        const std::vector<std::string> d = R::itemsXmlCandidates("/opt/ed/data/", 1077);
        CHECK(d.size() == 2 && d[0] == "/opt/ed/data/1077/items.xml" && d[1] == "/opt/ed/data/1098/items.xml", "version, then 1098");
        CHECK(R::itemsXmlCandidates("", 1098).empty(), "no data dir");
        CHECK(R::itemsXmlCandidates("D:\\ed\\data\\", 0).size() == 1 && R::itemsXmlCandidates("D:\\ed\\data\\", 0)[0] == "D:\\ed\\data\\1098/items.xml",
              "no version");
        std::set<std::string> files = {"/opt/ed/data/1098/items.xml", "/home/u/items.xml"};
        auto exists = [&files](const std::string &p) { return files.count(p) > 0; };
        CHECK(R::pickItemsXml("/home/u/items.xml", d, exists) == "/home/u/items.xml", "the user's file");
        CHECK(R::pickItemsXml("/gone/items.xml", d, exists) == "/opt/ed/data/1098/items.xml", "a missing user file falls back");
        CHECK(R::pickItemsXml("", d, exists) == "/opt/ed/data/1098/items.xml", "the editor's");
        files.clear();
        CHECK(R::pickItemsXml("", d, exists).empty(), "none");
        CHECK(R::pickItemsXml("/home/u/items.xml", d, {}).empty(), "no probe");
    }

    // the arguments
    {
        const std::vector<std::string> a = R::extraArguments("C:\\ed\\data\\1098\\items.xml", 97);
        CHECK(a.size() == 4 && a[0] == "--items-xml" && a[1] == "C:\\ed\\data\\1098\\items.xml" && a[2] == "--client-pair" && a[3] == "97",
              "both");
        CHECK(R::extraArguments("", 0).empty(), "neither");
        const std::vector<std::string> b = R::extraArguments("", 83);
        CHECK(b.size() == 2 && b[0] == "--client-pair" && b[1] == "83", "pair only");
        const std::vector<std::string> c = R::extraArguments("x.xml", 0);
        CHECK(c.size() == 2 && c[0] == "--items-xml", "items only");
        CHECK(pairs.size() > 0 && has(readFile("server/tools/world_gen.py"), "'--client-pair'") && has(readFile("server/tools/world_gen.py"), "'--items-xml'"),
              "world_gen.py takes both");
    }

    // the notes
    {
        CHECK(R::notes("x.xml", false, 97, true).empty(), "nothing to say");
        const std::vector<R::Message> n = R::notes("", false, 96, true);
        CHECK(n.size() == 2 && has(n[0].en, "no beds") && has(n[0].pt, "sem camas") && has(n[1].en, "older than 97")
                  && has(n[1].pt, "anterior ao 97"),
              "no items.xml, old pair");
        CHECK(R::notes("x.xml", false, 96, false).empty(), "old pair without the Sky continent");
        const std::vector<R::Message> m = R::notes("x.xml", true, 0, true);
        CHECK(m.size() == 2 && has(m[0].en, "not there") && has(m[1].en, "set 97") && has(m[1].pt, "indique 97"), "missing file, no pair");
    }

    // stopping
    {
        CHECK(R::stopMethod(true) == R::StopMethod::JobObject && R::stopMethod(false) == R::StopMethod::ProcessGroup, "methods");
        const std::vector<R::StopStep> w = R::stopPlan(true);
        CHECK(w.size() == 1 && w[0].afterMs == 0 && w[0].signal == 0, "Windows: the job at once");
        const std::vector<R::StopStep> p = R::stopPlan(false);
        CHECK(p.size() == 2 && p[0].afterMs == 0 && p[0].signal == 15 && p[1].afterMs == R::kGraceMs && p[1].signal == 9
                  && R::kGraceMs > 0 && R::kGraceMs <= 5000,
              "group: TERM then KILL");
        CHECK(has(R::stopText(true, false), "Windows job") && has(R::stopText(true, true), "job do Windows"), "Windows text");
        CHECK(has(R::stopText(false, false), "SIGTERM, then SIGKILL") && has(R::stopText(false, true), "SIGKILL"), "group text");
    }

    // the area planner beside world_gen.py
    CHECK(R::plannerScript("C:/pack/worldgen/server/tools/world_gen.py") == "C:/pack/worldgen/server/tools/area_planner.py", "planner");
    CHECK(R::plannerScript("").empty() && R::plannerScript("x.py").empty(), "no planner");
    CHECK(has(readFile("server/tools/area_planner.py"), "def main("), "the planner is there");
    CHECK(has(readFile("mapeditor/worldgen_files.txt"), "server/tools/area_planner.py"), "the package ships the planner");

    if (fails) {
        std::printf("worldrun core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("worldrun core: all checks passed\n");
    return 0;
}
