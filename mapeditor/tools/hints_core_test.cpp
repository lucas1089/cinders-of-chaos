// Test of the hint chips of the map editor: cindershints.h (patch 0175, O884). The chips of each mode, the state
// chips first, at most four, English and pt-BR texts, no empty text, the tool names.

#include "cindershints.h"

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

namespace H = cinders_hints;

int main()
{
    auto none = H::chips(H::Mode::Select, 0, false);
    CHECK(none.size() >= 2 && H::text(none[0], false) == "Space Pan" && H::text(none[1], false) == "Shift+Drag Select", "no selection: pan, then select");
    auto sel = H::chips(H::Mode::Select, 920, true);
    CHECK(sel.size() == 4, "at most four");
    CHECK(H::text(sel[0], false) == "Drag Move selection", "a selection: move first");
    CHECK(H::text(sel[1], true) == "Clique duplo Propriedades", "pt-BR");
    CHECK(H::text(sel[2], false) == "Ctrl+V Paste", "a clipboard: paste");
    bool pan = false;
    for (const auto &c : sel) pan = pan || std::string(c.en) == "Pan";
    CHECK(!pan, "pan only with no selection");
    for (H::Mode m : {H::Mode::Select, H::Mode::Brush, H::Mode::Eraser, H::Mode::ZoneDraw, H::Mode::Measure, H::Mode::Spawn, H::Mode::InGame}) {
        const auto cs = H::chips(m, 1, true);
        CHECK(!cs.empty() && cs.size() <= 4, "every mode has chips");
        for (const auto &c : cs) CHECK(*c.en && *c.pt && *c.keys && *c.keysPt, "no empty text");
    }
    CHECK(H::text(H::chips(H::Mode::Brush, 0, false)[1], false) == "Ctrl+Click Pick floor above", "brush chips");
    CHECK(H::modeOf("doodad") == H::Mode::Brush && H::modeOf("zone") == H::Mode::ZoneDraw && H::modeOf("?") == H::Mode::Select, "tools");
    CHECK(std::string(H::kSetting) == "cinders/hintChips", "setting key");
    CHECK(std::string(H::menuLabel().pt) == "Mostrar dicas do mouse", "label pt-BR");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("hints core: all checks passed\n");
    return 0;
}
