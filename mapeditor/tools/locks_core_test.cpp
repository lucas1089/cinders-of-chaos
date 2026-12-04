// Test of the region locks of the map editor: cinderslocks.h (patch 0091) with cindersbookmarks.h (0083) and
// cindersjson.h (0040). Rectangles sorted and checked, names kept unique, the on / off switch, the guard index by
// floor, the overlay rim and wash, the refused line in both languages, the file written and read back, bad entries
// skipped. Run from the repository root.

#include "cinderslocks.h"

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

namespace L = cinders_locks;

int main()
{
    std::vector<L::Lock> list;
    CHECK(L::add(list, "Temple", 1010, 1020, 1000, 1000, 7) == 0, "add");
    CHECK(list[0].x0 == 1000 && list[0].x1 == 1010 && list[0].y0 == 1000 && list[0].y1 == 1020, "corners sorted");
    CHECK(list[0].width() == 11 && list[0].height() == 21 && list[0].on, "size and on");
    CHECK(L::add(list, "temple", 1100, 1100, 1105, 1105, 7) == 1 && list[1].name == "temple (2)", "a taken name gets (2): " + list[1].name);
    CHECK(L::add(list, " ", 5, 6, 7, 8, 6) == 2 && list[2].name == "5,6-7,8 6", "an empty name is the rectangle: " + list[2].name);
    CHECK(L::add(list, "Bad", 0, 0, 5, 5, 16) == -1 && L::add(list, "Bad", -1, 0, 5, 5, 7) == -1
              && L::add(list, "Bad", 0, 0, 70000, 5, 7) == -1,
          "bad rectangles refused");
    CHECK(list.size() == 3, "three locks");

    // holds, index, switch
    CHECK(L::holds(list[0], 1000, 1000, 7) && L::holds(list[0], 1010, 1020, 7), "corners held");
    CHECK(!L::holds(list[0], 1011, 1000, 7) && !L::holds(list[0], 1005, 1005, 6), "outside and other floor");
    {
        const L::Index idx(list);
        CHECK(idx.any, "index has locks");
        CHECK(idx.locked(1005, 1005, 7) && idx.locked(6, 7, 6), "index locks");
        CHECK(!idx.locked(1005, 1005, 8) && !idx.locked(2000, 2000, 7) && !idx.locked(1, 1, 99), "index frees");
    }
    CHECK(L::setOn(list, 0, false) && !L::setOn(list, 0, false) && !L::setOn(list, 9, true), "switch");
    CHECK(!L::holds(list[0], 1005, 1005, 7) && !L::Index(list).locked(1005, 1005, 7), "an off lock frees its tiles");
    CHECK(L::countOn(list) == 2, "two on");
    CHECK(!L::Index().any && !L::Index().locked(0, 0, 7), "empty index");
    {
        std::vector<L::Lock> off = list;
        for (size_t i = 0; i < off.size(); ++i) L::setOn(off, static_cast<int>(i), false);
        CHECK(!L::Index(off).any, "all off: no guard");
    }

    // rename
    CHECK(L::rename(list, 1, "Hunt") && list[1].name == "Hunt", "rename");
    CHECK(!L::rename(list, 1, "Hunt") && !L::rename(list, 7, "x"), "same name, bad index");
    CHECK(L::rename(list, 2, "TEMPLE") && list[2].name == "TEMPLE (2)", "rename to a taken name: " + list[2].name);

    // overlay
    CHECK(L::markAt(list, 1100, 1102, 7) == L::kRim && L::markAt(list, 1102, 1102, 7) == L::kWash, "rim and wash");
    CHECK(L::markAt(list, 1005, 1005, 7) == 0 && L::markAt(list, 1102, 1102, 6) == 0, "off lock and other floor draw nothing");
    {
        std::vector<L::Lock> two;
        L::add(two, "a", 0, 0, 10, 10, 7);
        L::add(two, "b", 5, 5, 20, 20, 7);
        CHECK(L::markAt(two, 7, 5, 7) == L::kRim, "a rim of one lock inside another is a rim");
        CHECK(L::markAt(two, 7, 7, 7) == L::kWash, "inside both is a wash");
    }
    CHECK((L::kRim >> 24) > (L::kWash >> 24), "the rim is stronger than the wash");

    // texts
    CHECK(L::refusedText(1, false) == "1 tile refused: region locked.", L::refusedText(1, false));
    CHECK(L::refusedText(12, false) == "12 tiles refused: region locked.", L::refusedText(12, false));
    CHECK(L::refusedText(1, true) == "1 piso recusado: região travada." && L::refusedText(3, true) == "3 pisos recusados: região travada.",
          "pt-BR");
    CHECK(std::string(L::menuLabel().pt) == "Travas de região", "label");

    // the cap
    {
        std::vector<L::Lock> many;
        for (size_t i = 0; i < L::kListMax; ++i) L::add(many, "", static_cast<int>(i), 0, static_cast<int>(i), 0, 7);
        CHECK(many.size() == L::kListMax && L::add(many, "one more", 0, 0, 1, 1, 7) == -1, "at most kListMax");
    }

    // the file
    const std::string json = L::toJson(list);
    std::vector<L::Lock> back;
    const auto r = L::fromJson(json, back);
    CHECK(r.ok && r.skipped == 0 && back.size() == list.size(), "read back");
    for (size_t i = 0; i < back.size() && i < list.size(); ++i)
        CHECK(back[i].name == list[i].name && back[i].x0 == list[i].x0 && back[i].y1 == list[i].y1 && back[i].z == list[i].z
                  && back[i].on == list[i].on,
              "same lock " + std::to_string(i));
    CHECK(L::toJson(back) == json, "same text again");
    {
        std::vector<L::Lock> got;
        const auto bad = L::fromJson(R"({"version":1,"locks":[{"name":"a","x0":1,"y0":1,"x1":2,"y1":2,"z":7},
            {"name":"b","x0":1,"y0":1,"x1":2,"y1":2,"z":20},{"name":"c","x0":1.5,"y0":1,"x1":2,"y1":2,"z":7},"x",
            {"name":"a","x0":9,"y0":9,"x1":3,"y1":3,"z":7,"on":false}]})",
                                     got);
        CHECK(bad.ok && bad.skipped == 3 && got.size() == 2, "bad entries skipped: " + std::to_string(bad.skipped));
        CHECK(got.size() == 2 && got[0].on && !got[1].on && got[1].name == "a (2)" && got[1].x0 == 3 && got[1].x1 == 9,
              "missing on is on, repeats renamed, corners sorted");
        CHECK(!L::fromJson("[]", got).ok && !L::fromJson("{", got).ok, "not a locks file");
    }

    if (fails) {
        std::printf("locks core: %d check(s) failed\n", fails);
        return 1;
    }
    std::printf("locks core: all checks passed\n");
    return 0;
}
