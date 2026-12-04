// Test of the bookmarks of the map editor: cindersbookmarks.h (patch 0083) with cindersjson.h (patch 0040). Names
// cleaned and kept unique, positions checked, rename, delete and reorder, the Ctrl+1 .. Ctrl+9 slots, the file
// written and read back, bad entries skipped. Run from the repository root.

#include "cindersbookmarks.h"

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

namespace B = cinders_bookmarks;

int main()
{
    // names
    CHECK(B::cleanName("  Temple \t of\n  Cinderhold  ") == "Temple of Cinderhold", "trim and one space: " + B::cleanName("  Temple \t of\n  Cinderhold  "));
    const std::string longName(80, 'a');
    CHECK(B::cleanName(longName).size() == B::kNameMax, "cut to the maximum");
    std::string accented;
    for (int i = 0; i < 40; ++i) accented += "\xC3\xA1"; // 80 bytes of two byte letters
    accented = "x" + accented;                              // the cut at 60 falls inside a letter
    const std::string cut = B::cleanName(accented);
    CHECK(cut.size() == 59 && (static_cast<unsigned char>(cut.back()) == 0xA1), "never half a UTF-8 letter");

    std::vector<B::Bookmark> list;
    CHECK(B::add(list, "Temple", 1000, 1000, 7) == 0, "add");
    CHECK(B::add(list, "temple", 1010, 1000, 7) == 1 && list[1].name == "temple (2)", "a taken name gets (2): " + list[1].name);
    CHECK(B::add(list, "Temple", 1020, 1000, 7) == 2 && list[2].name == "Temple (3)", "then (3)");
    CHECK(B::add(list, "   ", 1030, 1001, 6) == 3 && list[3].name == "1030, 1001, 6", "an empty name is the position");
    CHECK(B::add(list, "Bad", 1000, 1000, 16) == -1 && B::add(list, "Bad", -1, 5, 7) == -1 && B::add(list, "Bad", 70000, 5, 7) == -1,
          "bad positions refused");
    CHECK(list.size() == 4, "four bookmarks");
    std::string full(B::kNameMax, 'b');
    B::add(list, full, 1, 1, 7);
    B::add(list, full, 2, 2, 7);
    CHECK(list[5].name.size() <= B::kNameMax && list[5].name.find(" (2)") != std::string::npos, "the tail fits the maximum");
    B::removeAt(list, 5);
    B::removeAt(list, 4);

    // rename
    CHECK(B::rename(list, 1, "Depot"), "rename");
    CHECK(list[1].name == "Depot", "renamed");
    CHECK(!B::rename(list, 1, "Depot"), "the same name changes nothing");
    CHECK(B::rename(list, 2, "depot") && list[2].name == "depot (2)", "rename to a taken name");
    CHECK(B::rename(list, 0, "TEMPLE") && list[0].name == "TEMPLE", "its own name in other capitals is free");
    CHECK(!B::rename(list, 9, "x") && !B::rename(list, -1, "x"), "rename out of range");

    // move and slots
    CHECK(B::moveRow(list, 3, 0) && list[0].name == "1030, 1001, 6" && list[1].name == "TEMPLE", "move to the top");
    CHECK(!B::moveRow(list, 2, 2), "no move");
    CHECK(B::moveRow(list, 0, 99) && list.back().name == "1030, 1001, 6", "move clamped to the end");
    CHECK(!B::moveRow(list, 7, 0), "move out of range");
    CHECK(B::slotIndex(list, 1) == 0 && B::slotIndex(list, 4) == 3, "slots follow the order");
    CHECK(B::slotIndex(list, 5) == -1 && B::slotIndex(list, 0) == -1 && B::slotIndex(list, 10) == -1, "slots out of range");

    // delete
    CHECK(B::removeAt(list, 1) && list.size() == 3, "delete");
    CHECK(!B::removeAt(list, 3), "delete out of range");

    // the file
    list[0].name = "Quote \" and \\ and \xC3\xA7";
    const std::string text = B::toJson(list);
    std::vector<B::Bookmark> back;
    B::ReadResult r = B::fromJson(text, back);
    CHECK(r.ok && r.skipped == 0 && back.size() == list.size(), "read back: " + r.error);
    bool same = back.size() == list.size();
    for (size_t i = 0; same && i < list.size(); ++i)
        same = back[i].name == list[i].name && back[i].x == list[i].x && back[i].y == list[i].y && back[i].z == list[i].z;
    CHECK(same, "the same bookmarks in the same order");
    CHECK(B::toJson(back) == text, "written the same twice");

    r = B::fromJson("{\"version\":1,\"bookmarks\":[{\"name\":\"a\",\"x\":1,\"y\":2,\"z\":3},{\"name\":\"b\",\"x\":1.5,\"y\":2,\"z\":3},"
                    "{\"name\":\"c\",\"x\":1,\"y\":2},{\"name\":\"d\",\"x\":1,\"y\":2,\"z\":20},\"x\",{\"name\":\"A\",\"x\":4,\"y\":4,\"z\":4},"
                    "{\"x\":9,\"y\":9,\"z\":9}]}",
                    back);
    CHECK(r.ok && r.skipped == 4 && back.size() == 3, "bad entries skipped: " + std::to_string(r.skipped));
    CHECK(back.size() == 3 && back[1].name == "A (2)" && back[2].name == "9, 9, 9", "names cleaned on read");
    r = B::fromJson("{\"version\":1}", back);
    CHECK(!r.ok && back.empty(), "no list");
    r = B::fromJson("{\"bookmarks\":[", back);
    CHECK(!r.ok && !r.error.empty(), "broken JSON");
    r = B::fromJson("{\"bookmarks\":[]}", back);
    CHECK(r.ok && back.empty(), "an empty list");

    // the cap
    std::vector<B::Bookmark> many;
    for (size_t i = 0; i < B::kListMax; ++i) B::add(many, "", static_cast<int>(i), 0, 7);
    CHECK(many.size() == B::kListMax && B::add(many, "one more", 9, 9, 7) == -1, "the list is capped");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("bookmarks core: all checks pass\n");
    return 0;
}
