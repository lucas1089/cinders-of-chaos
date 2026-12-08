// Test of the workspace presets and the pinned quick bar of the map editor (O936): cinderslayout.h (patch 0216) with
// cindersjson.h (0040). Pins added, moved, removed, capped and read back; presets built in, saved, replaced, applied
// to the docks and read back with every value cleaned.

#include "cinderslayout.h"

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

namespace L = cinders_layout;

static L::Dock dock(const char *key, bool shown, const char *side, int width)
{
    L::Dock d;
    d.key = key;
    d.shown = shown;
    d.side = side;
    d.width = width;
    return d;
}

int main()
{
    // pins
    std::vector<L::Pin> pins;
    CHECK(L::addPin(pins, {"item", 1548, "  stone\tfloor "}) && pins[0].name == "stone floor", "add and clean");
    CHECK(L::addPin(pins, {"ground", 4526, "grass"}) && L::addPin(pins, {"item", 2128, "torch"}), "two more");
    CHECK(!L::addPin(pins, {"spell", 3, ""}) && !L::addPin(pins, {"item", 0, ""}) && !L::addPin(pins, {"item", 70000, ""}), "bad pins");
    CHECK(L::addPin(pins, {"item", 1548, "stone floor"}) && pins.size() == 3 && pins[2].id == 1548, "a repeat moves to the end");
    CHECK(L::addPin(pins, {"item", 2128, "torch"}, 0) && pins[0].id == 2128 && pins.size() == 3, "a repeat moves to a place");
    CHECK(L::findPin(pins, "ground", 4526) == 1 && L::findPin(pins, "item", 4526) == -1, "kind and id");
    CHECK(L::movePin(pins, 0, 99) && pins[2].id == 2128 && !L::movePin(pins, 5, 0), "move clamped");
    CHECK(L::removePin(pins, 0) && pins.size() == 2 && !L::removePin(pins, 2), "remove");
    std::vector<L::Pin> many;
    for (int i = 1; i <= 30; ++i) L::addPin(many, {"item", i, ""});
    CHECK(many.size() == L::kPinsMax && !L::addPin(many, {"item", 99, ""}) && L::addPin(many, {"item", 3, ""}), "cap; a repeat still moves");
    const std::string pj = L::pinsToJson(pins);
    std::vector<L::Pin> back = L::pinsFromJson(pj);
    CHECK(back.size() == 2 && back[0].id == pins[0].id && back[1].kind == pins[1].kind && L::pinsToJson(back) == pj, "pins round trip");
    back = L::pinsFromJson(R"([{"kind":"item","id":5},{"kind":"item","id":5},{"kind":"item","id":5.5},{"kind":"x","id":6},7,{"kind":"ground","id":8,"name":"g"}])");
    CHECK(back.size() == 2 && back[1].name == "g", "bad pins left out");
    CHECK(L::pinsFromJson("nope").empty() && L::pinsFromJson("{}").empty(), "not a list");

    // built-ins
    const std::vector<std::string> known = {"cindersNotes", "cindersBookmarks", "cindersMapSearch", "cindersLocks"};
    const std::vector<L::Preset> bi = L::builtins(known);
    CHECK(bi.size() == 2 && bi[0].name == "Compact" && bi[0].docks.empty() && bi[1].docks.size() == 3, "built-ins");
    CHECK(L::presetLabel(bi[0], true) == "Compacto" && L::presetLabel(bi[1], true) == "Completo" && L::presetLabel(bi[1], false) == "Complete", "labels");

    // apply
    std::vector<L::Dock> now = {dock("cindersNotes", false, "left", 400), dock("cindersBookmarks", true, "float", 300),
                                dock("cindersMapSearch", true, "right", 340), dock("cindersLocks", true, "left", 320)};
    std::vector<L::Dock> got = L::apply(bi[0], now);
    CHECK(got.size() == 4 && !got[0].shown && !got[1].shown && !got[3].shown && got[0].side == "left" && got[0].width == 400, "Compact hides, places kept");
    got = L::apply(bi[1], now);
    CHECK(got[0].shown && got[0].side == "right" && got[0].width == 320 && got[1].shown && got[2].shown && !got[3].shown, "Complete");

    // capture and save
    std::string clean;
    CHECK(L::nameProblem("   ", clean, false) == "Give it a name." && L::nameProblem("completo", clean, true) != "", "bad names");
    CHECK(L::nameProblem("  My\tlayout ", clean, false).empty() && clean == "My layout", "clean name");
    std::vector<L::Preset> user;
    now[3].width = 99999;
    now[3].floatX = -5;
    now.push_back(dock("../evil", true, "right", 300));
    L::Preset mine = L::capture(" Mapping ", now, true, 380, true, "up");
    CHECK(mine.docks.size() == 3 && mine.docks[2].width == L::kWidthMax && mine.docks[2].floatX == 0 && mine.previewSide == "right", "capture cleans");
    CHECK(L::savePreset(user, mine) && user.size() == 1 && user[0].name == "Mapping" && !user[0].builtin, "saved");
    mine.name = "MAPPING";
    mine.paletteCollapsed = false;
    CHECK(L::savePreset(user, mine) && user.size() == 1 && user[0].name == "MAPPING" && !user[0].paletteCollapsed, "replaced without case");
    mine.name = "Compact";
    CHECK(!L::savePreset(user, mine), "a built-in name refused");
    for (int i = 0; i < 30; ++i) {
        mine.name = "P" + std::to_string(i);
        L::savePreset(user, mine);
    }
    CHECK(user.size() == L::kPresetsMax, "cap");
    CHECK(L::removePreset(user, "p0") && user.size() == L::kPresetsMax - 1 && !L::removePreset(user, "nope"), "remove");
    CHECK(L::findPreset(bi, user, "completo") == &bi[1] && L::findPreset(bi, user, "mapping") == &user[0] && !L::findPreset(bi, user, "x"), "find");
    got = L::apply(user[0], now);
    CHECK(got.size() == 5 && !got[0].shown && got[1].shown && got[1].side == "float" && got[3].width == L::kWidthMax && !got[4].shown, "apply a user preset");

    // JSON
    const std::string js = L::presetsToJson(user);
    std::vector<L::Preset> again = L::presetsFromJson(js);
    CHECK(again.size() == user.size() && L::presetsToJson(again) == js, "presets round trip");
    again = L::presetsFromJson(R"([{"name":"A","docks":[{"key":"cindersNotes","shown":true,"side":"top","width":5,"floatY":1e12},{"key":"cindersNotes","shown":true},{"key":"x y"}],"paletteWidth":3},
                                    {"name":"a"},{"name":"Complete"},{"name":""},4])");
    CHECK(again.size() == 1 && again[0].docks.size() == 1, "repeats and bad ones out: " + std::to_string(again.size()));
    CHECK(again[0].docks[0].side == "right" && again[0].docks[0].width == L::kWidthMin && again[0].docks[0].floatY == 120 && again[0].paletteWidth == L::kWidthMin, "values cleaned");
    CHECK(L::presetsFromJson("{}").empty(), "not a list");

    for (const char *k : {"menu", "save", "delete", "saveTitle", "name", "pin", "unpin", "pinned", "full", "clearPins", "ok", "cancel"})
        CHECK(L::word(k, false) != k && L::word(k, true) != k && L::word(k, false) != L::word(k, true), std::string("word ") + k);

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("layout core: ok\n");
    return 0;
}
