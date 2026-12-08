// Test of the special item highlight of the map editor (O936): cindershighlight.h (patch 0212). The list parsed
// (ids, ranges, colours, labels, comments, bad lines by number in English and pt-BR, limits), written back, the
// look-up table (first rule wins), the default list of the loaded items, the id labels and the minimap dots.

#include "cindershighlight.h"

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

namespace H = cinders_highlight;

int main()
{
    // colours
    CHECK(H::cleanColour("#FF40fF") == "#ff40ff" && H::cleanColour("ff40ff").empty() && H::cleanColour("#ff40fg").empty(), "colours");
    CHECK(H::argb("#102030", 255) == 0xff102030u && H::argb("#102030", 300) == 0xff102030u && H::argb("bad", 128) == 0x80ff40ffu, "argb");
    CHECK(H::idOf("1") == 1 && H::idOf("65535") == 65535 && H::idOf("0") == -1 && H::idOf("65536") == -1 && H::idOf("12a") == -1
              && H::idOf("") == -1 && H::idOf("123456") == -1,
          "ids");

    // the list
    H::Parsed p = H::parse("; technical items\n"
                           "1548 #FF40FF invisible wall\n"
                           "\n"
                           "  2128-2130   #40e0ff   magic wall  \r\n"
                           "460\n"
                           "abc #ffffff\n"
                           "10-5\n"
                           "1-5000\n"
                           "77 #12345z bad colour\n"
                           "99 lone label");
    CHECK(p.rules.size() == 4, "good rules kept: " + std::to_string(p.rules.size()));
    CHECK(p.rules[0].lo == 1548 && p.rules[0].hi == 1548 && p.rules[0].colour == "#ff40ff" && p.rules[0].label == "invisible wall", "rule 1");
    CHECK(p.rules[1].lo == 2128 && p.rules[1].hi == 2130 && p.rules[1].colour == "#40e0ff" && p.rules[1].label == "magic wall", "range");
    CHECK(p.rules[2].lo == 460 && p.rules[2].colour == H::kDefaultColour && p.rules[2].label.empty(), "id only");
    CHECK(p.rules[3].lo == 99 && p.rules[3].colour == H::kDefaultColour && p.rules[3].label == "lone label", "label with no colour");
    CHECK(p.errors.size() == 4, "bad lines: " + std::to_string(p.errors.size()));
    CHECK(p.errors[0].line == 6 && p.errors[0].en.find("line 6") == 0 && p.errors[0].pt.find("linha 6") == 0, "error by line");
    CHECK(p.errors[1].line == 7 && p.errors[1].en.find("goes down") != std::string::npos, "range down");
    CHECK(p.errors[2].line == 8 && p.errors[2].en.find("4096") != std::string::npos && p.errors[2].pt.find("no máximo") != std::string::npos, "range too big");
    CHECK(p.errors[3].line == 9 && p.errors[3].en.find("not a colour") != std::string::npos, "bad colour");
    CHECK(H::parse("").rules.empty() && H::parse("").errors.empty() && H::parse("\n\n;x\n").rules.empty(), "empty list");
    CHECK(H::parse("5 #000000 " + std::string(80, 'z')).rules[0].label.size() == H::kLabelMax, "label cut");
    CHECK(H::parse("5 #000000 a\tb").rules[0].label == "a b", "control characters in a label");
    std::string many;
    for (int i = 1; i <= 300; ++i) many += std::to_string(i) + "\n";
    p = H::parse(many);
    CHECK(p.rules.size() == H::kRulesMax && p.errors.size() == 300 - H::kRulesMax, "rule limit");

    // written back and read again
    p = H::parse("1548 #ff40ff invisible wall\n2128-2130 #40e0ff magic wall\n460\n");
    const std::string text = H::toText(p.rules);
    CHECK(text == "1548 #ff40ff invisible wall\n2128-2130 #40e0ff magic wall\n460 #ff40ff\n", "text: " + text);
    CHECK(H::toText(H::parse(text).rules) == text, "the same text twice");

    // the table
    H::Table t = H::table(H::parse("10-20 #111111 a\n15 #222222 b\n65535 #333333\n").rules);
    CHECK(t.colourOf(10) == "#111111" && t.colourOf(15) == "#111111" && t.colourOf(20) == "#111111", "first rule wins");
    CHECK(t.colourOf(9).empty() && t.colourOf(21).empty() && t.colourOf(0).empty() && t.colourOf(70000).empty(), "outside");
    CHECK(t.colourOf(65535) == "#333333" && t.ruleOf(65535) == 2 && t.ruleOf(15) == 0, "the last id");
    CHECK(H::table({}).empty() && H::table({}).colourOf(5).empty(), "an empty table");

    // the default list
    std::vector<H::ItemInfo> items = {
        {1, "Invisible Wall", 0}, {2, "invisible wall", 0}, {3, "grass", 102}, {4, "Magic Wall", 2128},
        {5, "magic forcefield", 1387}, {6, "parede invisível", 0}, {7, "", 0}, {8, "", 0}, {9, "stone", 100},
        {10, "path blocker", 200}, {12, "", 0}};
    const std::vector<H::Rule> d = H::defaults(items);
    CHECK(d.size() == 6, "default rules: " + std::to_string(d.size()) + "\n" + H::toText(d));
    CHECK(d[0].lo == 1 && d[0].hi == 2 && d[0].colour == H::kInvisible && d[0].label == "invisible", "invisible run");
    CHECK(d[1].lo == 4 && d[1].hi == 5 && d[1].colour == H::kMagicWall, "magic wall and forcefield");
    CHECK(d[2].lo == 6 && d[2].hi == 6 && d[2].colour == H::kInvisible, "pt-BR invisible, not joined over another kind");
    CHECK(d[3].lo == 7 && d[3].hi == 8 && d[3].colour == H::kNoLook && d[3].label == "no client look", "no client look");
    CHECK(d[4].lo == 10 && d[4].colour == H::kBlocker, "blocker");
    CHECK(d[5].lo == 12 && d[5].hi == 12, "a gap starts a new range");
    std::vector<H::ItemInfo> shuffled(items.rbegin(), items.rend());
    CHECK(H::toText(H::defaults(shuffled)) == H::toText(d), "the order of the items does not count");
    CHECK(H::parse(H::toText(d)).errors.empty(), "the default list parses");

    // id labels
    CHECK(H::idLabel(1000, 0) == "A:1000" && H::idLabel(0, 2001) == "U:2001" && H::idLabel(1000, 2001) == "A:1000 U:2001", "labels");
    CHECK(H::idLabel(0, 0).empty() && H::idLabel(-1, -1).empty(), "no label");

    // minimap dots
    std::vector<H::Dot> in = {{5, 2, 1}, {1, 2, 0}, {5, 2, 0}, {3, 1, 2}};
    std::vector<H::Dot> out = H::dots(in);
    CHECK(out.size() == 3 && out[0].x == 3 && out[0].y == 1 && out[1].x == 1 && out[2].x == 5 && out[2].rule == 1, "dots sorted, one a tile");
    std::vector<H::Dot> lots;
    for (int i = 0; i < 30000; ++i) lots.push_back({i % 300, i / 300, 0});
    CHECK(H::dots(lots).size() == H::kDotsMax, "dot cap");

    // words
    for (const char *k : {"menu", "list", "ids", "title", "help", "defaults", "save", "cancel", "rules", "noItems"})
        CHECK(H::word(k, false) != k && H::word(k, true) != k, std::string("word ") + k);
    CHECK(H::word("ids", true) == "Mostrar ids de ação e únicos", "pt word");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("highlight core: ok\n");
    return 0;
}
