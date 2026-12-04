// Test of the decay line core of the map editor: cindersdecay.h, cut from
// mapeditor/patches/0059-decay-in-item-tooltip.patch. Synthetic items only. Run from the repository root.

#include "cindersdecay.h"

#include <cstdio>
#include <map>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace D = cinders_decay;

int main()
{
    std::map<int, D::Info> items;
    items[100] = {"Torch", 101, 600};
    items[101] = {"Burnt Torch", 0, 120};
    items[200] = {"Stone", 0, 0};
    items[300] = {"Pulse A", 301, 5};
    items[301] = {"Pulse B", 300, 5};
    items[400] = {"Ring", 0, 3600};
    items[500] = {"Mystery", 999, 0};
    for (int i = 0; i < 10; ++i) items[600 + i] = {"Step " + std::to_string(i), 601 + i, 10};
    const auto lookup = [&items](int id) {
        auto it = items.find(id);
        return it == items.end() ? D::Info{} : it->second;
    };
    const std::string arrow = " → ";

    // no decay
    CHECK(!D::decays(items[200]), "a stone does not decay");
    CHECK(D::text(200, lookup).empty(), "no line for a stone");
    CHECK(D::text(12345, lookup).empty(), "no line for an unknown id");

    // a chain that ends in nothing
    const D::Chain torch = D::chain(100, lookup);
    CHECK(torch.steps.size() == 2 && !torch.loops && !torch.more, "torch: two steps");
    CHECK(D::text(torch) == "Decays to: Burnt Torch (101) after 600 s" + arrow + "disappears after 120 s", "torch line");

    // duration alone: disappears
    CHECK(D::decays(items[400]), "a duration alone decays");
    CHECK(D::text(400, lookup) == "Decays to: disappears after 3600 s", "ring line");

    // a decayTo without a duration, to an id with no name
    CHECK(D::text(500, lookup) == "Decays to: Item 999 (999)", "no duration, no name");

    // a loop stops once and says so
    const D::Chain pulse = D::chain(300, lookup);
    CHECK(pulse.loops && pulse.steps.size() == 2, "the loop is two steps");
    CHECK(D::text(pulse) == "Decays to: Pulse B (301) after 5 s" + arrow + "Pulse A (300) after 5 s (loops)", "loop line");

    // at most six steps
    const D::Chain longChain = D::chain(600, lookup);
    CHECK(longChain.steps.size() == static_cast<size_t>(D::kMaxSteps) && longChain.more, "cut at six steps");
    const std::string longText = D::text(longChain);
    CHECK(longText.find("Step 6 (606)") != std::string::npos, "the sixth step is shown");
    CHECK(longText.find("Step 7 (607)") == std::string::npos, "the seventh is not");
    CHECK(longText.size() > 4 && longText.compare(longText.size() - 4, 4, " …") == 0, "the cut ends in an ellipsis");

    // a smaller cap
    CHECK(D::chain(100, lookup, 1).steps.size() == 1 && D::chain(100, lookup, 1).more, "cap of one");

    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("decay core: all checks passed\n");
    return 0;
}
