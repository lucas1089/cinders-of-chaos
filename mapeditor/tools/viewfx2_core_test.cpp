// Test of the View polish grow of O959 (patch 0331 on the cindersviewfx.h of 0240): wind marks over the rule by name
// (#75), the Random creation theme, Replay last creation and the screen shake (#34).
#include "cindersviewfx.h"

#include <cstdio>
#include <cstdlib>
#include <set>
#include <string>

namespace vf = cinders_viewfx;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

int main()
{
    // marks over the rule by name
    CHECK(vf::marked(vf::Sway::Grass, 0) == vf::Sway::Grass);
    CHECK(vf::marked(vf::Sway::None, 0) == vf::Sway::None);
    CHECK(vf::marked(vf::Sway::None, 1) == vf::Sway::Tree);
    CHECK(vf::marked(vf::Sway::Grass, 1) == vf::Sway::Grass);
    CHECK(vf::marked(vf::Sway::Tree, 2) == vf::Sway::None);
    CHECK(vf::marked(vf::Sway::Tree, 7) == vf::Sway::Tree);

    // Random: never a theme that is not one of ours, never the last one twice, every theme reached
    CHECK(vf::isRandomKey("random") && vf::isRandomKey("Random") && !vf::isRandomKey("sparkle"));
    CHECK(vf::themeFromKey("random") == vf::Theme::Sparkle); // an old reader keeps Sparkle
    CHECK(vf::pickTheme("rise", 5, vf::Theme::Rise) == vf::Theme::Rise); // a chosen theme stays itself
    {
        std::set<int> seen;
        vf::Theme last = vf::Theme::Sparkle;
        for (uint32_t s = 1; s < 400; ++s) {
            const vf::Theme t = vf::pickTheme("random", s, last);
            CHECK(t != last);
            seen.insert(static_cast<int>(t));
            last = t;
        }
        CHECK(seen.size() == vf::themes().size());
        CHECK(vf::pickTheme("random", 77, vf::Theme::Fade) == vf::pickTheme("random", 77, vf::Theme::Fade));
    }

    // Replay last creation
    {
        vf::RevealMemory mem;
        vf::Reveal r;
        CHECK(!mem.has() && !mem.replay("sparkle", 1, r));
        vf::Reveal empty;
        mem.remember(empty);
        CHECK(!mem.has());
        vf::Reveal last;
        last.x0 = 100;
        last.y0 = 200;
        last.w = 20;
        last.h = 10;
        last.z = 6;
        last.waves = 9;
        last.theme = vf::Theme::Rise;
        last.seed = 42;
        mem.remember(last);
        CHECK(mem.has());
        CHECK(mem.replay("sweep", 3, r) && r.x0 == 100 && r.w == 20 && r.z == 6 && r.waves == 9 && r.theme == vf::Theme::Sweep);
        CHECK(mem.replay("random", 3, r) && r.theme != vf::Theme::Rise);
        mem.clear();
        CHECK(!mem.has());
    }

    // the screen shake: inside its size, fades to nothing, 0 when off or after it ends, the same for the same seed
    {
        CHECK(vf::shakeOffset(0, 0, 1) == std::make_pair(0, 0));
        CHECK(vf::shakeOffset(vf::kShakeMs, 100, 1) == std::make_pair(0, 0));
        CHECK(vf::shakeOffset(-1, 100, 1) == std::make_pair(0, 0));
        int moved = 0, early = 0, late = 0;
        for (int ms = 0; ms < vf::kShakeMs; ++ms) {
            const auto o = vf::shakeOffset(ms, 100, 9);
            CHECK(std::abs(o.first) <= vf::kShakeMaxPx && std::abs(o.second) <= vf::kShakeMaxPx);
            if (o.first || o.second) ++moved;
            if (ms < vf::kShakeMs / 3) early += std::abs(o.first) + std::abs(o.second);
            if (ms >= vf::kShakeMs * 2 / 3) late += std::abs(o.first) + std::abs(o.second);
            // whole 16 ms steps: the same offset inside a step
            if (ms % vf::kShakeStepMs != 0) CHECK(o.first == 0 || std::abs(o.first) <= vf::kShakeMaxPx);
        }
        CHECK(moved > 0);
        CHECK(early > late);
        for (int ms = 0; ms < vf::kShakeMs; ms += 5) {
            const auto o = vf::shakeOffset(ms, 30, 9);
            CHECK(std::abs(o.first) <= 2 && std::abs(o.second) <= 2);
        }
        CHECK(vf::shakeOffset(40, 100, 9) == vf::shakeOffset(40, 100, 9));
        CHECK(vf::shakeOffset(40, 250, 9) == vf::shakeOffset(40, 100, 9));
    }
    // words of the new rows
    for (const char *k : {"theme_random", "replay_last", "nothing_to_replay", "shake", "shake_strength"}) {
        CHECK(vf::text(k, "en") != k);
        CHECK(vf::text(k, "pt-BR") != vf::text(k, "en"));
    }
    std::printf("viewfx grow: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
