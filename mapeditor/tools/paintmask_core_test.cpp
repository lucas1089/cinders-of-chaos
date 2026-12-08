// Test of the paint mask of the map editor: cinderspaintmask.h (patch 0206, O934). The mask is a copy of the
// selection taken when it is turned on (later selection changes do not move it), strokes write only inside it (and on
// the floor above when asked), refusals are counted once a tile and a stroke, the overlay rim / inside / floor above,
// the limits, and the texts in English and pt-BR. Run from the repository root.

#include "cinderspaintmask.h"

#include <cstdio>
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

namespace M = cinders_paintmask;

static std::vector<M::Pos> box(int x0, int y0, int x1, int y1, int z)
{
    std::vector<M::Pos> out;
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) out.push_back({x, y, z});
    return out;
}

int main()
{
    // ---- off: everything is allowed, nothing drawn, no status
    {
        M::Mask m;
        CHECK(!m.on() && m.size() == 0, "off at first");
        CHECK(m.allows(5, 5, 7) && !m.refuse(5, 5, 7) && m.strokeRefused() == 0, "off allows all");
        CHECK(m.colourAt(5, 5, 7) == 0, "off draws nothing");
        CHECK(M::statusLine(m, false).empty() && M::statusLine(m, true).empty(), "no status while off");
    }

    // ---- turn on from a selection, the copy survives the selection changing
    {
        std::vector<M::Pos> selection = box(10, 10, 14, 13, 7); // 5 x 4 = 20
        M::Mask m;
        CHECK(m.turnOn(selection, false) == M::Error::None, "turn on");
        selection.clear();                       // the mapper selects something else
        selection.push_back({100, 100, 7});
        CHECK(m.on() && m.size() == 20, "20 tiles kept after the selection changed");
        CHECK(m.allows(10, 10, 7) && m.allows(14, 13, 7) && !m.allows(15, 13, 7) && !m.allows(100, 100, 7), "inside / outside");
        CHECK(!m.allows(12, 12, 6) && !m.allows(12, 12, 8), "other floors refused without the floor above");
        CHECK(M::statusLine(m, false) == "Mask on: 20 tiles" && M::statusLine(m, true) == "M\xC3\xA1scara ligada: 20 pisos", "status");

        // a stroke over the edge: each outside tile counted once
        m.beginStroke();
        CHECK(!m.refuse(12, 12, 7), "inside: written");
        CHECK(m.refuse(15, 12, 7) && m.refuse(15, 12, 7) && m.refuse(16, 12, 7) && m.refuse(12, 12, 6), "outside refused");
        CHECK(m.strokeRefused() == 3, "3 distinct tiles refused: " + std::to_string(m.strokeRefused()));
        CHECK(M::refusedLine(m.strokeRefused(), false) == "3 tiles outside the mask kept", "refused EN");
        CHECK(M::refusedLine(m.strokeRefused(), true) == "3 pisos fora da m\xC3\xA1scara mantidos", "refused pt");
        CHECK(M::refusedLine(1, false) == "1 tile outside the mask kept" && M::refusedLine(0, false).empty(), "refused singular, none");
        m.beginStroke();
        CHECK(m.strokeRefused() == 0, "a new stroke counts again");

        // the floor above (z - 1)
        m.setAbove(true);
        CHECK(m.allows(12, 12, 6) && !m.allows(12, 12, 5) && !m.allows(12, 12, 8) && !m.allows(15, 12, 6), "floor above only over the mask");
        CHECK(M::statusLine(m, false) == "Mask on: 20 tiles (+ floor above)" && M::statusLine(m, true) == "M\xC3\xA1scara ligada: 20 pisos (+ andar de cima)",
              "status with the floor above");
        const std::set<int> fl = m.floors();
        CHECK(fl.size() == 2 && fl.count(6) && fl.count(7), "floors 6 and 7");

        // the overlay
        CHECK(m.colourAt(10, 10, 7) == M::kRim && m.colourAt(14, 11, 7) == M::kRim, "rim on the edge");
        CHECK(m.colourAt(12, 11, 7) == M::kInside && m.colourAt(11, 12, 7) == M::kInside, "inside");
        CHECK(m.colourAt(9, 10, 7) == 0, "outside");
        CHECK(m.colourAt(12, 11, 6) == M::kAbove && m.colourAt(12, 11, 5) == 0, "floor above drawn, two up not");
        m.setAbove(false);
        CHECK(m.colourAt(12, 11, 6) == 0, "floor above off");

        // turning off forgets the copy
        m.turnOff();
        CHECK(!m.on() && m.size() == 0 && m.allows(15, 12, 7) && m.colourAt(10, 10, 7) == 0, "off");
        CHECK(M::offLine(false) == "Mask off" && M::offLine(true) == "M\xC3\xA1scara desligada", "off line");
    }

    // ---- several floors and a ragged mask
    {
        std::vector<M::Pos> sel = {{5, 5, 7}, {6, 5, 7}, {5, 6, 7}, {5, 5, 8}, {5, 5, 0}};
        M::Mask m;
        CHECK(m.turnOn(sel, true) == M::Error::None && m.size() == 5, "five tiles on three floors");
        CHECK(m.floors() == std::set<int>({0, 6, 7, 8}), "floors: 0, 7 and 8 with 6 and 7 above (0 has none above)");
        CHECK(m.allows(5, 5, 7) && m.allows(5, 5, 6), "8 lends 7, 7 lends 6");
        CHECK(!m.allows(6, 6, 7), "the corner between is outside");
        CHECK(m.colourAt(5, 5, 7) == M::kRim, "a ragged mask is rim everywhere");
        // a duplicate and bad positions are dropped
        std::vector<M::Pos> dup = {{1, 1, 7}, {1, 1, 7}, {-1, 1, 7}, {1, 1, 16}, {70000, 1, 7}};
        M::Mask d;
        CHECK(d.turnOn(dup, false) == M::Error::None && d.size() == 1, "duplicates and bad positions dropped");
        CHECK(!d.refuse(1, 1, 7) && d.refuse(-1, 1, 7) && d.strokeRefused() == 0, "a refused bad position is not counted");
    }

    // ---- refusals: empty, too big; a refused turn on leaves the mask as it was
    {
        M::Mask m;
        CHECK(m.turnOn({}, false) == M::Error::Empty && !m.on(), "empty selection refused");
        CHECK(m.turnOn({{-5, 0, 7}}, false) == M::Error::Empty, "only bad positions: empty");
        CHECK(m.turnOn(box(0, 0, 3, 3, 7), false) == M::Error::None && m.size() == 16, "16 tiles");
        const std::vector<M::Pos> huge = box(0, 0, 1000, 999, 7); // 1001 x 1000 = 1,001,000
        CHECK(m.turnOn(huge, false) == M::Error::TooBig, "over a million refused");
        CHECK(m.on() && m.size() == 16, "the old mask stays after a refusal");
        CHECK(M::errorText(M::Error::Empty, false) == "Select the tiles of the mask first", "empty EN");
        CHECK(M::errorText(M::Error::Empty, true) == "Selecione os pisos da m\xC3\xA1scara primeiro", "empty pt");
        CHECK(M::errorText(M::Error::TooBig, false) == "The mask holds at most 1,000,000 tiles", "too big EN");
        CHECK(M::errorText(M::Error::TooBig, true) == "A m\xC3\xA1scara guarda no m\xC3\xA1ximo 1,000,000 pisos", "too big pt");
        CHECK(M::errorText(M::Error::None, false).empty(), "no error");
    }

    // ---- keys, numbers, labels
    {
        CHECK(M::key(1, 0, 0) != M::key(0, 1, 0) && M::key(0, 1, 0) != M::key(0, 0, 1) && M::key(65535, 65535, 15) != M::key(0, 0, 0),
              "keys distinct");
        CHECK(M::thousands(1234567) == "1,234,567" && M::thousands(999) == "999" && M::thousands(1000) == "1,000", "thousands");
        M::Mask one;
        one.turnOn({{2, 2, 7}}, false);
        CHECK(M::statusLine(one, false) == "Mask on: 1 tile" && M::statusLine(one, true) == "M\xC3\xA1scara ligada: 1 piso", "singular");
        CHECK(std::string(M::menuLabel().en) == "Paint mask" && std::string(M::menuLabel().pt) == "M\xC3\xA1scara de pintura", "menu label");
        CHECK(std::string(M::aboveLabel().pt) == "M\xC3\xA1scara tamb\xC3\xA9m no andar de cima", "above label pt");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("paintmask core: all checks passed\n");
    return 0;
}
