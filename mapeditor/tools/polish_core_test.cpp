// Test of the scenario panel polish: cinderspolish.h (patch 0177, O884). Icons are 12 x 12 and all different; the
// preset store adds, replaces, removes, keeps kinds apart, cuts long names on a whole UTF-8 letter, reads its own
// JSON back and skips bad entries; the Original / Reformulated toggle; the chime is a valid WAV that starts and ends
// silent and never clips.

#include "cinderspolish.h"

#include <cstdio>
#include <cstring>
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

namespace P = cinders_polish;
namespace J = cinders_json;

static uint32_t le32(const std::vector<uint8_t> &b, size_t at)
{
    return b[at] | (b[at + 1] << 8) | (b[at + 2] << 16) | (static_cast<uint32_t>(b[at + 3]) << 24);
}

int main()
{
    std::set<std::string> pics;
    for (const P::Icon &i : P::icons()) {
        std::string all;
        for (const char *row : i.rows) {
            CHECK(std::strlen(row) == 12, std::string(i.key) + ": 12 wide");
            for (const char *c = row; *c; ++c) CHECK(*c == '#' || *c == '.', "ink or blank");
            all += row;
        }
        CHECK(all.find('#') != std::string::npos, "some ink");
        CHECK(pics.insert(all).second, std::string(i.key) + ": its own picture");
        CHECK(*i.label.pt, "pt-BR name");
    }
    CHECK(P::icons().size() >= 8 && P::iconOf("cave") && !P::iconOf("nope"), "icons by key");

    std::vector<P::Preset> list;
    P::Preset a;
    a.name = "  Desert town ";
    a.icon = "desert";
    a.values.set("prompt", J::Value::string("desert with houses"));
    CHECK(P::upsert(list, a) && list.size() == 1 && list[0].name == "Desert town", "added, name trimmed");
    a.name = "Desert town";
    a.icon = "nope";
    CHECK(P::upsert(list, a) && list.size() == 1 && list[0].icon == "star", "replaced; an unknown icon becomes the star");
    P::Preset cave;
    cave.kind = "cave";
    cave.name = "Desert town";
    cave.icon = "cave";
    P::upsert(list, cave);
    CHECK(list.size() == 2 && P::ofKind(list, "cave").size() == 1, "kinds apart");
    P::Preset blank;
    blank.name = "   ";
    CHECK(!P::upsert(list, blank), "no name refused");
    P::Preset longName;
    longName.name = std::string(39, 'a') + "ção";
    P::upsert(list, longName);
    CHECK(list.back().name.size() <= P::kNameMax && list.back().name == std::string(39, 'a'), "cut on a whole letter");

    const std::string text = P::toJson(list);
    const auto back = P::fromJson(text);
    CHECK(back.size() == list.size() && back[0].values.stringOr("prompt", "") == "desert with houses" && back[1].kind == "cave",
          "the JSON reads back");
    CHECK(P::fromJson("{\"format\":\"other\"}").empty() && P::fromJson("not json").empty(), "other text: empty");
    CHECK(P::fromJson(R"({"format":"cinders-presets/1","presets":[1,{"name":""},{"name":"ok","icon":"lava"}]})").size() == 1,
          "bad entries skipped");
    CHECK(P::remove(list, "cave", "Desert town") && P::ofKind(list, "cave").empty() && !P::remove(list, "cave", "x"), "remove");

    P::PromptToggle t;
    t.typed("deserto com casas abandonadas");
    t.reformulated = "desert with houses + abandoned";
    CHECK(t.text() == "deserto com casas abandonadas", "the original while shown");
    t.showOriginal = false;
    CHECK(t.text() == "desert with houses + abandoned", "reformulated");
    t.typed("forest");
    CHECK(t.text() == "forest" && t.reformulated.empty(), "typing makes it the original");

    const auto wav = P::chimeWav(22050, 0.25);
    CHECK(wav.size() > 44 && std::memcmp(wav.data(), "RIFF", 4) == 0 && std::memcmp(wav.data() + 8, "WAVEfmt ", 8) == 0, "WAV header");
    CHECK(le32(wav, 4) == wav.size() - 8 && le32(wav, 40) == wav.size() - 44, "sizes");
    CHECK(le32(wav, 24) == 22050, "rate");
    const size_t samples = (wav.size() - 44) / 2;
    CHECK(samples == static_cast<size_t>(0.090 * 22050) + static_cast<size_t>(0.160 * 22050), "250 ms");
    int peak = 0;
    for (size_t i = 0; i < samples; ++i) {
        const int16_t s = static_cast<int16_t>(wav[44 + 2 * i] | (wav[45 + 2 * i] << 8));
        peak = std::max(peak, std::abs(static_cast<int>(s)));
    }
    const int16_t first = static_cast<int16_t>(wav[44] | (wav[45] << 8));
    const int16_t last = static_cast<int16_t>(wav[wav.size() - 2] | (wav[wav.size() - 1] << 8));
    CHECK(peak > 2000 && peak <= 0.25 * 32767 + 1, "loud enough, never over the volume");
    CHECK(std::abs(static_cast<int>(first)) < 50 && std::abs(static_cast<int>(last)) < 200, "starts and ends silent");
    CHECK(P::chimeWav() == wav, "the same bytes every time");
    CHECK(std::string(P::reformulatedLabel().pt) == "Reformulado" && std::string(P::soundLabel().pt) == "Som ao terminar", "labels");
    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("polish core: all checks passed\n");
    return 0;
}
