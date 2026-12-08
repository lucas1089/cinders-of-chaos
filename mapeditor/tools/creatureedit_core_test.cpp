// Test of the creature editor core of the map editor (O938, patch 0231): editor/core/cinderscreatureedit.h.
// Build: cut the header out of mapeditor/patches/0231-creature-edit-core.patch into a folder D (the awk line of
// ci.yml), then g++ -std=c++17 -Wall -Wextra -Werror -I D mapeditor/tools/creatureedit_core_test.cpp
#include "cinderscreatureedit.h"

#include <cstdio>
#include <set>
#include <string>
#include <vector>

namespace C = cinders_creatureedit;

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, std::string(what).c_str());                            \
        }                                                                                                              \
    } while (0)

static C::Entry entry(const std::string &name, int look = 128)
{
    C::Entry e;
    e.name = name;
    e.lookType = look;
    e.head = 78;
    e.body = 69;
    e.legs = 58;
    e.feet = 76;
    return e;
}

int main()
{
    // the rules
    std::vector<C::Entry> list = {entry("Ash Wraith"), entry("Bone Crier")};
    CHECK(C::check(entry("Ember Knight"), list) == C::Error::None, "a new entry");
    CHECK(C::check(entry("   "), list) == C::Error::EmptyName, "empty name");
    CHECK(C::check(entry(std::string(65, 'a')), list) == C::Error::LongName, "65 characters");
    CHECK(C::check(entry(std::string(64, 'a')), list) == C::Error::None, "64 characters");
    std::string accents;
    for (int i = 0; i < 64; ++i) accents += "é";
    CHECK(C::check(entry(accents), list) == C::Error::None, "64 characters of two bytes each");
    CHECK(C::check(entry("Bad\tName"), list) == C::Error::BadName, "a tab");
    CHECK(C::check(entry("ash wraith"), list) == C::Error::Duplicate, "duplicate without case");
    CHECK(C::check(entry("Ash Wraith"), list, "Ash Wraith") == C::Error::None, "an edit keeps its own name");
    CHECK(C::check(entry("Bone Crier"), list, "Ash Wraith") == C::Error::Duplicate, "a rename onto another");
    C::Entry e = entry("Ghost", 0);
    CHECK(C::check(e) == C::Error::NoLook, "no look");
    e.lookItem = 2148;
    CHECK(C::check(e) == C::Error::None, "an item look");
    e = entry("Ghost");
    e.head = 133;
    CHECK(C::check(e) == C::Error::Colour, "colour 133");
    e.head = -1;
    CHECK(C::check(e) == C::Error::Colour, "colour -1");
    e = entry("Ghost");
    e.addons = 4;
    CHECK(C::check(e) == C::Error::Addons, "addons 4");
    e.addons = 3;
    e.mount = 65536;
    CHECK(C::check(e) == C::Error::Range, "mount range");
    e.mount = 368;
    CHECK(C::check(e) == C::Error::None, "addons 3, mount 368");
    CHECK(C::pick(C::errorLabel(C::Error::Duplicate), true) == "Já existe uma criatura com esse nome.", "pt-BR error");
    CHECK(C::pick(C::errorLabel(C::Error::NoLook), false).find("look type") != std::string::npos, "English error");
    CHECK(C::word("save", true) == "Adicionar à paleta" && C::word("save", false) == "Add to palette", "words");
    CHECK(C::word("nope", true) == "nope", "unknown word");

    // normalised: trimmed; an item look drops the outfit parts
    e = entry("  Lantern  ", 0);
    e.lookItem = 2050;
    e.addons = 2;
    e.mount = 5;
    const C::Entry n = C::normalised(e);
    CHECK(n.name == "Lantern" && n.head == 0 && n.addons == 0 && n.mount == 0 && n.lookItem == 2050, "item look normalised");

    // upsert keeps the list sorted, an edit replaces itself
    size_t at = C::upsert(list, entry("Cinder Hound"));
    CHECK(list.size() == 3 && at == 2 && list[2].name == "Cinder Hound", "joined at the end by name");
    at = C::upsert(list, entry("  apex drake "));
    CHECK(list.size() == 4 && at == 0 && list[0].name == "apex drake", "sorted without case");
    C::Entry renamed = entry("Zeal Priest");
    renamed.npc = true;
    at = C::upsert(list, renamed, "Bone Crier");
    CHECK(list.size() == 4 && list.back().name == "Zeal Priest" && list.back().npc, "an edit replaces its old self");
    for (const C::Entry &x : list) CHECK(x.name != "Bone Crier", "old name gone");

    // XML: written, read back
    C::Entry full = entry("Ash \"Wraith\" & <Co>");
    full.addons = 3;
    full.mount = 368;
    list.push_back(full);
    const std::string xml = C::writeXml(list);
    CHECK(xml.find("lookaddons=\"3\" lookmount=\"368\"") != std::string::npos, "addons and mount written");
    CHECK(xml.find("&quot;Wraith&quot; &amp; &lt;Co&gt;") != std::string::npos, "escaped");
    CHECK(xml.find("type=\"npc\"") != std::string::npos, "npc type");
    CHECK(xml.rfind("<?xml", 0) == 0 && xml.find("</creatures>") != std::string::npos, "the document");
    // no addons and no mount: not written
    CHECK(C::writeXml({entry("Plain")}).find("lookaddons") == std::string::npos, "addons only when set");
    const std::vector<C::Entry> back = C::readXml(xml);
    CHECK(back.size() == list.size(), "all read back");
    bool found = false;
    for (const C::Entry &x : back)
        if (x.name == full.name) {
            found = true;
            CHECK(x.addons == 3 && x.mount == 368 && x.head == 78 && x.feet == 76 && x.lookType == 128 && !x.npc, "fields back");
        }
    CHECK(found, "the escaped name back");
    CHECK(C::writeXml(back) == xml, "write, read, write: the same text");

    // the other spellings
    const std::vector<C::Entry> other = C::readXml(
        "<?xml version='1.0'?>\n<!-- a <creature name=\"Comment\"/> -->\n<creatures>\n<monsters><monster name='Rat' looktype='21'/></monsters>\n"
        "<npcs><creature name=\"Cook\" looktype=\"128\" lookhead=\"2\"/></npcs>\n"
        "<npc name=\"Smith\" lookitem=\"3000\" />\n<creature name=\"\" looktype=\"9\"/>\n<creature type=\"npc\" name=\"Guard\" looktype=\"131\"/>\n</creatures>");
    CHECK(other.size() == 4, "four creatures, the nameless and the comment left out: " + std::to_string(other.size()));
    if (other.size() == 4) {
        CHECK(other[0].name == "Rat" && !other[0].npc && other[0].lookType == 21, "a monster tag");
        CHECK(other[1].name == "Cook" && other[1].npc && other[1].head == 2, "an npcs section");
        CHECK(other[2].name == "Smith" && other[2].npc && other[2].lookItem == 3000, "an npc tag");
        CHECK(other[3].name == "Guard" && other[3].npc, "type npc");
    }
    CHECK(C::readXml("<creatures><creature name=\"x\" looktype=\"99999999999\"/></creatures>")[0].lookType == 10000000, "huge numbers capped");

    // preview sprite layout: the base row of the upstream preview is the same index
    C::Dims d;
    d.width = 2;
    d.height = 2;
    d.layers = 2;
    d.patternX = 4;
    d.patternY = 3;
    d.patternZ = 2;
    d.frames = 3;
    for (int frame = 0; frame < 3; ++frame)
        for (int dir = 0; dir < 4; ++dir)
            for (int h = 0; h < 2; ++h)
                for (int w = 0; w < 2; ++w) {
                    const int stride = d.patternZ * d.patternY * d.patternX * d.layers * d.height * d.width;
                    const int upstream = frame * stride + ((dir * d.layers) * d.height + h) * d.width + w;
                    CHECK(C::spriteIndex(d, frame, 0, 0, dir, 0, h, w) == upstream, "the upstream base index");
                }
    std::set<int> all;
    for (int f = 0; f < d.frames; ++f)
        for (int z = 0; z < d.patternZ; ++z)
            for (int y = 0; y < d.patternY; ++y)
                for (int x = 0; x < d.patternX; ++x)
                    for (int l = 0; l < d.layers; ++l)
                        for (int h = 0; h < d.height; ++h)
                            for (int w = 0; w < d.width; ++w) all.insert(C::spriteIndex(d, f, z, y, x, l, h, w));
    CHECK(static_cast<int>(all.size()) == C::spriteCount(d) && *all.begin() == 0 && *all.rbegin() == C::spriteCount(d) - 1,
          "every index once, none outside");

    C::Entry look = entry("Knight");
    look.addons = 3;
    look.mount = 368;
    C::Parts p = C::previewParts(look, d, 9);
    CHECK(p.rows == std::vector<int>({0, 1, 2}) && p.pose == 1 && p.mount && p.direction == 3, "both addons, mounted, facing clamped");
    look.addons = 2;
    look.mount = 0;
    p = C::previewParts(look, d, 1);
    CHECK(p.rows == std::vector<int>({0, 2}) && p.pose == 0 && !p.mount && p.direction == 1, "the second addon only");
    C::Dims plain;
    plain.patternX = 4;
    look.addons = 3;
    look.mount = 1;
    p = C::previewParts(look, plain, 2);
    CHECK(p.rows == std::vector<int>({0}) && p.pose == 0 && p.mount, "an outfit with no addons or mounted pose");
    p = C::previewParts(entry("x"), d, 2);
    C::RowSprites r = C::rowSprites(d, p, 0);
    CHECK(r.ids.size() == 4 && r.masks.size() == 4 && r.masks[0] == r.ids[0] + d.height * d.width, "the mask layer next to the base");
    C::Dims one;
    r = C::rowSprites(one, C::previewParts(entry("x"), one, 2), 0);
    CHECK(r.ids == std::vector<int>({0}) && r.masks == std::vector<int>({-1}), "one layer: no mask");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("creature edit core: ok\n");
    return 0;
}
