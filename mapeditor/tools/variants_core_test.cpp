// Test of the scenario panel's variations in the map editor: cindersvariants.h (patch 0188, O902). The seeds (V1 is
// the panel's seed, no repeat, the same list whatever the count), the picker keys (1-4 only on made versions, Enter
// on the shown one, Esc, PgUp / PgDn inside the shown floors, +4 up to 16), the texts in English and pt-BR, the
// dashed outline of a box and of an oval, the floor map's majority and proportions, and the prompt chips.

#include "cindersvariants.h"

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

namespace V = cinders_variants;

int main()
{
    // seeds
    const auto four = V::seeds(47, 0, 4);
    CHECK(four.size() == 4 && four[0] == 47, "V1 keeps the panel's seed");
    CHECK(std::set<uint32_t>(four.begin(), four.end()).size() == 4, "four different seeds");
    for (uint32_t s : four) CHECK(s >= 1 && s <= 999999999u, "seed in range");
    const auto more = V::seeds(47, 4, 4);
    const auto eight = V::seeds(47, 0, 8);
    CHECK(more.size() == 4 && more[0] == eight[4] && more[3] == eight[7], "+4 continues the same list");
    CHECK(V::seeds(47, 0, 2)[1] == four[1], "the list does not depend on the count");
    CHECK(V::seeds(0, 0, 1)[0] == 1, "seed 0 becomes 1");
    CHECK(V::seeds(5, 0, 40).size() == static_cast<size_t>(V::kMaxVersions), "at most 16 versions");
    CHECK(V::seeds(5, 16, 4).empty(), "nothing past 16");
    CHECK(V::seeds(48, 0, 4)[1] != four[1], "another base, other seeds");
    CHECK(V::clampCount(0) == 1 && V::clampCount(9) == 4, "count 1..4");

    // picker
    V::Picker p;
    p.ready = {true, false, true, true};
    p.busy = true;
    CHECK(V::onKey(p, V::Key::Digit, 1).act == V::Act::Show && V::onKey(p, V::Key::Digit, 1).version == 1, "key 1 shows V1");
    CHECK(V::onKey(p, V::Key::Digit, 2).act == V::Act::None, "a version still being made is not shown");
    CHECK(V::onKey(p, V::Key::Digit, 5).act == V::Act::None, "no V5");
    CHECK(V::onKey(p, V::Key::Enter).act == V::Act::None, "Enter with nothing shown does nothing");
    CHECK(V::onKey(p, V::Key::Plus).act == V::Act::None, "no +4 while busy");
    p.busy = false;
    p.shown = 3;
    p.zTop = 5;
    p.zBottom = 7;
    p.zView = 7;
    CHECK(V::onKey(p, V::Key::Enter).act == V::Act::Confirm && V::onKey(p, V::Key::Enter).version == 3, "Enter keeps the shown one");
    CHECK(V::onKey(p, V::Key::Escape).act == V::Act::Cancel, "Esc cancels");
    V::Action up = V::onKey(p, V::Key::PageUp);
    CHECK(up.act == V::Act::Floor && up.floor == 6, "PgUp goes one floor up");
    CHECK(V::onKey(p, V::Key::PageDown).act == V::Act::None, "no floor below the version");
    p.zView = 5;
    CHECK(V::onKey(p, V::Key::PageUp).act == V::Act::None, "no floor above the version");
    CHECK(V::onKey(p, V::Key::PageDown).floor == 6, "PgDn goes one floor down");
    p.zView = 9;
    CHECK(V::onKey(p, V::Key::PageUp).floor == 7, "from outside the range back to its edge");
    CHECK(V::onKey(p, V::Key::Plus).act == V::Act::More, "+4");
    p.ready.assign(16, true);
    CHECK(V::onKey(p, V::Key::Plus).act == V::Act::None, "+4 stops at 16");
    V::Picker none;
    CHECK(V::onKey(none, V::Key::Escape).act == V::Act::None, "Esc with no run does nothing");

    // texts
    CHECK(V::generateLabel(4, false) == "Generate 4x" && V::generateLabel(4, true) == "Gerar 4x", "Generate 4x");
    CHECK(V::generateLabel(1, false) == "Generate" && V::countLabel(3) == "3x", "1x and the count buttons");
    CHECK(V::progressText(4, 35, false) == "Generating 4 variations... 35%", "progress");
    CHECK(V::progressText(4, 135, true) == "Gerando 4 varia\xC3\xA7\xC3\xB5" "es... 100%", "progress pt-BR, clamped");
    CHECK(V::progressText(1, 0, false) == "Generating 1 variation... 0%", "progress of one");
    CHECK(V::versionLabel(2, 506952167u, false) == "V2 \xC2\xB7 Seed #506952167", "version and seed");
    CHECK(V::versionLabel(2, 506952167u, true) == "V2 \xC2\xB7 Semente #506952167", "version and seed pt-BR");
    CHECK(V::floorsBadge(2, false) == "2 floors" && V::floorsBadge(1, true) == "1 andar" && V::floorsBadge(3, true) == "3 andares", "floors badge");
    CHECK(V::floorTab(0, false) == "Ground" && V::floorTab(-1, false) == "Floor +1" && V::floorTab(2, true) == "Subsolo 2", "floor tabs");
    CHECK(V::floorTab(0, true) == "T\xC3\xA9rreo" && V::floorTab(-2, true) == "Andar +2", "floor tabs pt-BR");
    CHECK(V::confirmLabel(3, true) == "Confirmar V3" && V::discardLabel(false) == "Discard" && V::moreLabel() == "+4", "bar buttons");
    CHECK(!V::keysHint(false).empty() && V::keysHint(true) != V::keysHint(false), "keys hint in both languages");
    CHECK(V::bordersLabel(true) == "Bordas bonitas", "borders");

    // outline
    std::vector<uint8_t> box(10 * 6, 1);
    const auto line = V::outline(box, 10, 6);
    for (const auto &c : line) {
        const bool edge = c.first == 0 || c.second == 0 || c.first == 9 || c.second == 5;
        CHECK(edge, "outline cells on the box edge only");
    }
    const size_t perimeter = 2 * 10 + 2 * 6 - 4;
    CHECK(line.size() > perimeter / 3 && line.size() < perimeter, "dashed: some edge cells left out");
    std::vector<uint8_t> oval(21 * 15, 0);
    for (int y = 0; y < 15; ++y)
        for (int x = 0; x < 21; ++x) {
            const double dx = (x - 10) / 10.5, dy = (y - 7) / 7.5;
            if (dx * dx + dy * dy <= 1.0) oval[static_cast<size_t>(y) * 21 + x] = 1;
        }
    bool corner = false;
    for (const auto &c : V::outline(oval, 21, 15)) {
        corner = corner || (c.first == 0 && c.second == 0);
        CHECK(oval[static_cast<size_t>(c.second) * 21 + c.first] == 1, "the oval's outline stays on the oval");
    }
    CHECK(!corner, "no box corner on an oval");
    CHECK(V::outline(box, 10, 5).empty(), "wrong size: nothing");

    // floor map
    std::vector<int> kinds(40 * 20, 0);
    for (int y = 0; y < 20; ++y)
        for (int x = 20; x < 40; ++x) kinds[static_cast<size_t>(y) * 40 + x] = 2;
    const V::Mini m = V::minimap(kinds, 40, 20);
    CHECK(m.side == 20 && m.kinds.size() == 400, "20 x 20");
    CHECK(m.at(0, 0) == -1 && m.at(19, 19) == -1, "a wide box is centred: rows above and below empty");
    CHECK(m.at(2, 10) == 0 && m.at(17, 10) == 2, "majority per block");
    std::vector<int> small(5 * 5, 1);
    small[12] = 3;
    const V::Mini ms = V::minimap(small, 5, 5);
    CHECK(ms.at(0, 0) == 1 && ms.at(10, 10) == 3, "a small box is scaled up");
    std::vector<int> holes(10 * 10, -1);
    CHECK(V::minimap(holes, 10, 10).at(5, 5) == -1, "outside stays empty");
    CHECK(V::minimap(holes, 10, 9).side == 0, "wrong size: empty map");

    // chips
    const V::Chip *river = V::chipByKey("river");
    CHECK(river && V::chips().size() >= 6 && !V::chipByKey("island"), "chips by key");
    CHECK(V::toggleChip("cave", *river) == "cave with river", "add to an English prompt");
    CHECK(V::toggleChip("caverna", *river) == "caverna com rio", "add to a Portuguese prompt");
    CHECK(V::toggleChip("", *river) == "river", "an empty prompt takes the word");
    CHECK(V::toggleChip("cave with river", *river) == "cave", "a second click takes it out");
    CHECK(V::toggleChip("caverna com rio e floresta", *river) == "caverna e floresta", "out with its joiner");
    CHECK(V::toggleChip("Caverna com R\xC3\x8DO", *river) == "Caverna", "accents and case folded");
    CHECK(V::toggleChip("cave, river", *river) == "cave", "a comma joiner");
    CHECK(V::hasChip("cave with forest", *V::chipByKey("forest")) && !V::hasChip("cave", *V::chipByKey("forest")), "has chip");
    CHECK(V::prefersPt("deserto com cavernas") && !V::prefersPt("desert with caves"), "language of the prompt");
    CHECK(V::toggleChip("deserto", *V::chipByKey("ruins")) == "deserto com ruinas", "pt word of ruins");
    CHECK(V::fold("\xC3\x81gua P\xC3\xA2ntano") == "agua pantano", "fold");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("variants core: all checks passed\n");
    return 0;
}
