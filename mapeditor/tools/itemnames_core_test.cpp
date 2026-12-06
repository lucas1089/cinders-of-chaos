// Test of the pt-BR item names of the map editor: cindersitemnames.h (patch 0180, O884). Whole names, the last word
// guess, the status line in both languages, and every ground brush of ours has its pt-BR name.

#include "cindersitemnames.h"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace N = cinders_itemnames;

int main()
{
    CHECK(N::lookup("Grass").pt == "grama" && !N::lookup("Grass").guess, "whole name, case ignored");
    CHECK(N::lookup("  closed door ").pt == "porta fechada", "spaces trimmed");
    CHECK(N::lookup("dark grass").pt == "grama" && N::lookup("dark grass").guess, "last word guess");
    CHECK(N::lookup("old walls").pt == "parede", "plural last word");
    CHECK(N::lookup("golden goblet").pt.empty(), "unknown name has none");
    CHECK(N::lookup("").pt.empty(), "empty name");
    CHECK(N::statusText("Grass", 4526, true) == "Grass #4526 (grama)", N::statusText("Grass", 4526, true));
    CHECK(N::statusText("Dark grass", 106, true) == "Dark grass #106 (~grama)", "guess marked");
    CHECK(N::statusText("Grass", 4526, false) == "Grass #4526", "English only when pt is off");
    CHECK(N::statusText("", 9, true) == "Item #9", "no name");
    CHECK(N::statusText("golden goblet", 9, true) == "golden goblet #9", "no pt-BR name");

    // every brush name of ours (run from the repo root)
    std::ifstream f("mapeditor/data/1098/cinders/cinders_brushes.json");
    CHECK(f.good(), "brush file readable from the repo root");
    std::stringstream ss;
    ss << f.rdbuf();
    const std::string text = ss.str();
    int brushes = 0;
    for (size_t at = text.find("\n  \"cinders "); at != std::string::npos; at = text.find("\n  \"cinders ", at + 1)) {
        const size_t a = at + 4, b = text.find('"', a);
        const std::string name = text.substr(a, b - a);
        ++brushes;
        const N::Name n = N::lookup(name);
        CHECK(!n.pt.empty() && !n.guess, "pt-BR name of " + name);
    }
    CHECK(brushes >= 12, "12 brushes found (" + std::to_string(brushes) + ")");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("itemnames core: all checks passed\n");
    return 0;
}
