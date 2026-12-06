// Test of the right-click menu registry of the map editor: cindersctxmenu.h.

#include "cindersctxmenu.h"

#include <algorithm>
#include <cstdio>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace C = cinders_ctxmenu;

static std::vector<std::string> ids(const std::vector<C::Entry> &v)
{
    std::vector<std::string> out;
    for (const C::Entry &e : v) out.push_back(e.id);
    return out;
}

int main()
{
    const C::Registry base = C::Registry::base();
    // every entry: an id once, both texts, an icon
    {
        std::set<std::string> seen;
        bool ok = true;
        for (const C::Entry &e : base.all()) {
            ok = ok && !e.id.empty() && !e.en.empty() && !e.pt.empty() && !e.icon.empty();
            CHECK(seen.insert(e.id).second, "id once: " + e.id);
        }
        CHECK(ok, "texts and icons");
    }
    // the context decides: a selection shows the Selection group, none the Tile group, by order
    {
        const auto sel = ids(base.shown(true, {}));
        CHECK((sel == std::vector<std::string>{"copy", "cut", "rotate90", "borderize", "delete"}), "selection entries");
        const auto tile = ids(base.shown(false, {}));
        CHECK(tile.front() == "selectTool" && tile.back() == "eraseTop", "tile entries in order");
        CHECK(tile.size() == 9, "nine tile entries (the wand comes with 0121): " + std::to_string(tile.size()));
    }
    // a later patch adds its entries; its order puts them in place; the same id replaces
    {
        C::Registry r = C::Registry::base();
        r.add({"artisanBeautiful", C::Group::Selection, "Beautiful artisanal borders", "Bordas artesanais bonitas", "~", "", "", 50});
        r.add({"magicWand", C::Group::Tile, "Magic wand here", "Varinha m\xC3\xA1gica aqui", "*", "cinders_magic_wand", "W", 20});
        r.add({"saveConcept", C::Group::Selection, "Save concept", "Salvar conceito", "+", "", "", 900, true});
        const auto sel = ids(r.shown(true, {}));
        CHECK((sel == std::vector<std::string>{"copy", "cut", "rotate90", "borderize", "artisanBeautiful", "saveConcept", "delete"}),
              "later entries slot in by order");
        const auto tile = ids(r.shown(false, {}));
        CHECK(tile[1] == "magicWand", "the wand second");
        r.add({"copy", C::Group::Selection, "Copy tiles", "Copiar pisos", "C", "copy", "Ctrl+C", 10});
        CHECK(r.find("copy")->en == "Copy tiles" && r.all().size() == base.all().size() + 3, "same id replaces");
        CHECK(C::text(*r.find("saveConcept"), "en") == "Save concept\xE2\x80\xA6", "a dialog entry ends with dots");
    }
    // hidden ids: settings text both ways, unknown ids dropped on save, a new entry shows by default
    {
        const auto hidden = C::parseIds(" cut ,, eraseTop,cut, nosuch ");
        CHECK((hidden == std::vector<std::string>{"cut", "eraseTop", "nosuch"}), "parse: trimmed, no repeats");
        CHECK(base.joinIds(hidden) == "cut,eraseTop", "save: known ids only, registry order");
        const auto sel = ids(base.shown(true, hidden));
        CHECK(std::find(sel.begin(), sel.end(), "cut") == sel.end(), "hidden entry not shown");
        C::Registry later = C::Registry::base();
        later.add({"newOne", C::Group::Selection, "New", "Novo", "!", "", "", 60});
        const auto withNew = ids(later.shown(true, hidden));
        CHECK(std::find(withNew.begin(), withNew.end(), "newOne") != withNew.end(), "an entry added later shows");
        auto h2 = base.setVisible(hidden, "cut", true);
        CHECK(base.joinIds(h2) == "eraseTop", "turned on again");
        h2 = base.setVisible(h2, "copy", false);
        CHECK(base.joinIds(h2) == "copy,eraseTop", "turned off");
        CHECK(base.joinIds(base.setVisible(h2, "nosuch", false)) == "copy,eraseTop", "unknown id not added");
        CHECK(C::parseIds("").empty(), "empty text: nothing hidden");
    }
    // the Visible items list: Selection, then Tile & tools
    {
        const auto g = base.grouped();
        CHECK(g.size() == 2 && g[0].first == C::Group::Selection && g[1].first == C::Group::Tile, "two groups in order");
        CHECK(C::groupName(C::Group::Tile, "en") == "Tile & tools" && C::groupName(C::Group::Selection, "pt") == "Sele\xC3\xA7\xC3\xA3o",
              "group names");
    }
    // texts in both languages
    {
        CHECK(C::header(1032, 998, 7, "en") == "Tile (1032, 998, 7)", "header");
        CHECK(C::header(1, 2, 3, "pt-BR") == "Piso (1, 2, 3)", "pt-BR header");
        CHECK(C::texts("en").visibleItems == "Visible items" && C::texts("en").done == "Done", "fixed words");
        CHECK(C::texts("pt").done == "Pronto" && C::texts("en").dragHint == "Left-drag to move", "fixed words pt / hint");
        CHECK(C::text(*base.find("copy"), "pt") == "Copiar", "entry text pt-BR");
        CHECK(C::text(*base.find("tileProperties"), "en") == "Tile properties\xE2\x80\xA6", "dialog dots");
    }
    // the shortcut hints of the request
    {
        CHECK(base.find("copy")->hint == "Ctrl+C" && base.find("cut")->hint == "Ctrl+X" && base.find("delete")->hint == "Del",
              "copy, cut, delete");
        CHECK(base.find("selectTool")->hint == "C" && base.find("floodFill")->hint == "Shift+F", "selection tool, flood fill");
    }

    if (fails) {
        std::printf("context menu core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("context menu core: all checks passed\n");
    return 0;
}
