// Test of the mapper's palette tags and the drag that reorders a group of My Palettes: cinderspaltags.h (patch 0280,
// O825 follow-up). Names, limits, add / remove / rename, the tags of an id, the filter in list order, the filter key,
// the move rule both ways, when a grid may be dragged, the texts.

#include "cinderspaltags.h"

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

namespace T = cinders_paltags;
using V = std::vector<int>;

int main()
{
    // names
    CHECK(T::normalize("  Crypt   Props ") == "crypt props", "trim, fold, lower");
    CHECK(T::normalize("a,b\"c\\d") == "abcd", "no comma or quote");
    CHECK(T::normalize("   ").empty(), "empty");
    CHECK(T::normalize("abcdefghijklmnopqrstuvwxyz").size() == 24, "24 bytes");
    {
        // 23 ASCII then a two-byte letter that would cross byte 24: cut before it
        const std::string n = T::normalize(std::string(23, 'a') + "\xC3\xA7" + "z");
        CHECK(n == std::string(23, 'a'), "cut on a whole character");
    }
    CHECK(T::normalize("Ponte de PEDRA") == "ponte de pedra", "ASCII lowered");

    // add / remove / rename
    T::Tags tags;
    CHECK(T::add(tags, "Bridge", {30, 10, 20, 10, 0, -4}), "add");
    CHECK((tags["bridge"] == V{10, 20, 30}), "sorted, no repeats, no bad ids");
    CHECK(!T::add(tags, "   ", {1}), "empty name refused");
    T::add(tags, "crypt", {20, 40});
    CHECK((T::tagsOf(tags, 20) == std::vector<std::string>{"bridge", "crypt"}), "tags of an id");
    CHECK(T::allIn(tags, "BRIDGE", {10, 30}) && !T::allIn(tags, "bridge", {10, 40}) && !T::allIn(tags, "bridge", {}), "all in");
    T::remove(tags, "crypt", {20, 40});
    CHECK(!tags.count("crypt"), "an empty tag goes");
    CHECK(T::rename(tags, "bridge", "Stone bridge") && tags.count("stone bridge") && !tags.count("bridge"), "rename");
    T::add(tags, "wood", {99});
    CHECK(T::rename(tags, "wood", "stone bridge") && (tags["stone bridge"] == V{10, 20, 30, 99}) && tags.size() == 1, "rename merges");
    CHECK(!T::rename(tags, "missing", "x") && !T::rename(tags, "stone bridge", " "), "rename refusals");
    {
        T::Tags many;
        for (size_t i = 0; i < T::kMaxTags; ++i) T::add(many, "t" + std::to_string(i), {1});
        CHECK(many.size() == T::kMaxTags && !T::add(many, "one more", {1}) && T::add(many, "t1", {2}), "64 tags at most");
        V big;
        for (int i = 1; i <= 6000; ++i) big.push_back(i);
        T::add(many, "t2", big);
        CHECK(many["t2"].size() == T::kMaxIds, "5,000 ids a tag");
    }

    // filter and key
    CHECK((T::filter({30, 5, 99, 10}, tags, "stone bridge") == V{30, 99, 10}), "filter keeps the list order");
    CHECK(T::filter({1, 2}, tags, "none").empty(), "unknown tag");
    CHECK(T::filterKey("Stone Bridge") == "user:stone bridge" && T::fromFilterKey("user:stone bridge") == "stone bridge", "key");
    CHECK(T::fromFilterKey("walkable").empty(), "a flag tag is no user key");

    // move: right, left, end, unknown
    CHECK((T::move({1, 2, 3, 4, 5}, 2, 4) == V{1, 3, 4, 2, 5}), "drag right takes the target's place");
    CHECK((T::move({1, 2, 3, 4, 5}, 4, 2) == V{1, 4, 2, 3, 5}), "drag left takes the target's place");
    CHECK((T::move({1, 2, 3}, 1, 0) == V{2, 3, 1}), "to the end");
    CHECK((T::move({1, 2, 3}, 9, 1) == V{1, 2, 3}) && (T::move({1, 2, 3}, 2, 2) == V{1, 2, 3}), "nothing to move");
    CHECK((T::move({1, 2}, 2, 1) == V{2, 1}) && (T::move({1, 2}, 1, 2) == V{2, 1}), "two cells");

    // reorder gate
    CHECK(T::canReorder(true, "palette", false, false, "all", "all"), "my palette in its order");
    CHECK(!T::canReorder(false, "palette", false, false, "all", "all"), "a tileset palette");
    CHECK(!T::canReorder(true, "id", false, false, "all", "all") && !T::canReorder(true, "palette", true, false, "all", "all")
              && !T::canReorder(true, "palette", false, true, "all", "all") && !T::canReorder(true, "palette", false, false, "wall", "all")
              && !T::canReorder(true, "palette", false, false, "all", "user:x"),
          "sorted, grouped, searched or filtered");

    CHECK(T::texts(false).tags == "My tags" && T::texts(true).tags == "Minhas etiquetas", "texts");
    CHECK(T::texts(true).newTag == "Nova etiqueta\xE2\x80\xA6", "pt new tag");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("paltags core: all checks passed\n");
    return 0;
}
