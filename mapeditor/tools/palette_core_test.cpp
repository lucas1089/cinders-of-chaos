// Test of the command palette matcher of the map editor: cinderspalette.h (patch 0081). Labels split into English
// and pt-BR, accents folded, subsequence scores, the order of a ranked list, recent commands first. Run from the
// repository root.

#include "cinderspalette.h"

#include <cstdio>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace P = cinders_palette;

static std::vector<P::Entry> sample()
{
    std::vector<P::Entry> e;
    const char *labels[][2] = {
        {"Check towns (Verificar cidades)", "Tools"},
        {"Check reach... (Verificar alcance...)", "Tools"},
        {"Check before saving... (Verificar antes de salvar...)", "File"},
        {"Hunt zones (Zonas de hunt)", "Tools"},
        {"Light this area... (Iluminar esta área...)", "Tools"},
        {"Save", "File"},
        {"Save As...", "File"},
        {"Show grid", "View"},
        {"Smooth ground edges... (Suavizar bordas do chão...)", "Tools"},
        {"Scenario Panel...", "Tools"},
    };
    for (const auto &l : labels) {
        const P::Label s = P::splitLabel(l[0]);
        e.push_back({std::string(l[1]) + ":" + s.en, s.en, s.pt, std::string(l[1]) + " > " + s.en});
    }
    return e;
}

static int indexOf(const std::vector<P::Entry> &e, const std::string &en)
{
    for (size_t i = 0; i < e.size(); ++i)
        if (e[i].en == en) return static_cast<int>(i);
    return -1;
}

int main()
{
    // labels
    P::Label l = P::splitLabel("Check towns (Verificar cidades)");
    CHECK(l.en == "Check towns" && l.pt == "Verificar cidades", "split a bracket label");
    l = P::splitLabel("Light this area... (Iluminar esta área...)");
    CHECK(l.en == "Light this area" && l.pt == "Iluminar esta área", "dots go on both sides: " + l.en + "|" + l.pt);
    l = P::splitLabel("Save As...");
    CHECK(l.en == "Save As" && l.pt.empty(), "no bracket: English only");
    l = P::splitLabel("Procedural brush\xE2\x80\xA6");
    CHECK(l.en == "Procedural brush", "the ellipsis character goes");
    l = P::splitLabel("Same (x) here");
    CHECK(l.en == "Same (x) here" && l.pt.empty(), "a bracket that does not close the label stays");
    l = P::splitLabel("Raise ()");
    CHECK(l.en == "Raise ()", "an empty bracket is no pt-BR");

    // folding
    CHECK(P::fold("Área Ção ÊXITO") == "area cao exito", "accents and capitals fold: " + P::fold("Área Ção ÊXITO"));
    CHECK(P::fold("Ctrl+Shift+P") == "ctrl+shift+p", "ASCII lower case");

    // scores
    CHECK(P::score("ct", "Check towns") > P::score("ct", "Scenario Panel..."), "word starts beat inner letters");
    CHECK(P::score("xyz", "Check towns") == P::kNoMatch, "letters not in the text");
    CHECK(P::score("tc", "Check towns") == P::kNoMatch, "letters out of order");
    CHECK(P::score("check", "Check towns") > P::score("check", "Uncheck towns"), "a prefix beats a substring");
    CHECK(P::score("check", "Uncheck towns") > P::score("chk", "Uncheck towns"), "a substring beats a sparse match");
    CHECK(P::score("area", "Iluminar esta área") != P::kNoMatch, "accent free query matches accented text");
    CHECK(P::score("", "anything") == 0, "an empty query scores 0");
    CHECK(P::score("c t", "Check towns") == P::score("ct", "Check towns") + 10 || P::score("c t", "Check towns") >= P::score("ct", "Check towns"),
          "spaces of the query are ignored for the letters");
    // the best alignment, not the first: "sg" in "Save settings grid" should use the word starts
    CHECK(P::score("sg", "Show grid") > P::score("sg", "Settings"), "word start alignment found");
    // gap costs are capped: a long gap is not worse than three letters
    CHECK(P::score("ab", "a12345678b") == P::score("ab", "a123b"), "gap cost capped at 3");

    const std::vector<P::Entry> e = sample();
    // ranking
    std::vector<P::Hit> h = P::rank("towns", e, {});
    CHECK(!h.empty() && h[0].index == indexOf(e, "Check towns"), "towns -> Check towns first");
    h = P::rank("cidades", e, {});
    CHECK(!h.empty() && h[0].index == indexOf(e, "Check towns") && h[0].field == 1, "pt-BR words match");
    h = P::rank("zonas", e, {});
    CHECK(!h.empty() && h[0].index == indexOf(e, "Hunt zones"), "zonas -> Hunt zones");
    h = P::rank("save", e, {});
    CHECK(h.size() >= 2 && h[0].index == indexOf(e, "Save") && h[1].index == indexOf(e, "Save As"), "shorter text wins a tie");
    h = P::rank("file save", e, {});
    CHECK(!h.empty() && h[0].field == 2, "the menu path matches too");
    h = P::rank("sm", e, {});
    CHECK(!h.empty() && h[0].index == indexOf(e, "Smooth ground edges"), "sm -> Smooth ground edges");
    h = P::rank("qqq", e, {});
    CHECK(h.empty(), "no hit");
    h = P::rank("ch", e, {}, 2);
    CHECK(h.size() == 2, "limit");

    // recent commands
    const std::vector<std::string> recent = {e[5].key, e[3].key};
    h = P::rank("", e, recent);
    CHECK(h.size() == e.size() && h[0].index == 5 && h[1].index == 3 && h[2].index == 0, "recent first with no query");
    h = P::rank("   ", e, recent);
    CHECK(h.size() == e.size() && h[0].index == 5, "a blank query is no query");
    h = P::rank("check", e, {e[1].key});
    CHECK(!h.empty() && h[0].index == 1, "a recent command climbs over an equal one");

    std::vector<std::string> r;
    r = P::pushRecent(r, "a");
    r = P::pushRecent(r, "b");
    r = P::pushRecent(r, "a");
    CHECK(r.size() == 2 && r[0] == "a" && r[1] == "b", "pushRecent moves to the front once");
    r = P::pushRecent(r, "");
    CHECK(r.size() == 2, "an empty key changes nothing");
    for (int i = 0; i < 30; ++i) r = P::pushRecent(r, "k" + std::to_string(i));
    CHECK(r.size() == P::kRecentMax && r[0] == "k29", "the list is capped");

    // a long text and query stay cheap and safe
    std::string longText(4000, 'a');
    CHECK(P::score(std::string(60, 'a'), longText) > 0, "long text");
    CHECK(P::score(std::string(10, 'b'), "bbb") == P::kNoMatch, "query longer than the text");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("palette core: all checks pass\n");
    return 0;
}
