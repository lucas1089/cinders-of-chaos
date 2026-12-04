// Test of the notes on a map of the map editor: cindersnotes.h (patch 0084) with cindersbookmarks.h (patch 0083) and
// cindersjson.h (patch 0040). Texts and colours cleaned, add, edit, done and undone, the box of the view, counts, the
// file written and read back, bad entries skipped. Run from the repository root.

#include "cindersnotes.h"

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

namespace N = cinders_notes;

int main()
{
    // texts
    CHECK(N::cleanNoteText("  fix the stairs  \r\n\r\n\r\n  then the door \t ") == "fix the stairs\n\n  then the door",
          "lines kept, blank runs one, trailing spaces gone: [" + N::cleanNoteText("  fix the stairs  \r\n\r\n\r\n  then the door \t ") + "]");
    CHECK(N::cleanNoteText("a\tb\x01" "c") == "a b c", "control characters as spaces");
    CHECK(N::cleanNoteText(" \n \r\n ").empty(), "only blanks is empty");
    std::string longText;
    for (int i = 0; i < 300; ++i) longText += "\xC3\xA9"; // 600 bytes of two byte letters
    const std::string cut = N::cleanNoteText("x" + longText);
    CHECK(cut.size() <= N::kTextMax && (static_cast<unsigned char>(cut.back()) == 0xA9), "cut on a letter boundary");
    CHECK(N::firstLine("one\ntwo", 40) == "one ...", "first line with more after");
    CHECK(N::firstLine("abcdefghij", 6) == "abc...", "first line cut");
    CHECK(N::firstLine("short", 40) == "short", "first line whole");

    // colours
    CHECK(N::cleanColour("#A1b2C3") == "#a1b2c3", "colour lower case");
    CHECK(N::cleanColour("red") == N::kDefaultColour && N::cleanColour("#12345") == N::kDefaultColour && N::cleanColour("#12345g") == N::kDefaultColour,
          "bad colours become the default");
    CHECK(N::palette().size() == 7 && N::palette()[0] == N::kDefaultColour, "the palette starts with the default");
    for (const std::string &c : N::palette()) CHECK(N::cleanColour(c) == c, "palette colour is clean: " + c);

    // the list
    std::vector<N::Note> list;
    CHECK(N::add(list, "Missing border", "#f85149", 1000, 1000, 7) == 0, "add");
    CHECK(N::add(list, "Teleport goes nowhere", "", 1010, 1002, 7) == 1 && list[1].colour == N::kDefaultColour, "add with no colour");
    CHECK(N::add(list, "  ", "#f85149", 1000, 1000, 7) == -1, "an empty text is refused");
    CHECK(N::add(list, "x", "#f85149", 1000, 1000, 16) == -1, "a bad position is refused");
    CHECK(N::add(list, "Same tile", "#3fb950", 1000, 1000, 7) == 2, "two notes on one tile");
    CHECK(N::add(list, "Other floor", "#3fb950", 1000, 1000, 6) == 3, "another floor");

    CHECK(N::edit(list, 1, "Teleport to the hunt", "#58A6FF") && list[1].text == "Teleport to the hunt" && list[1].colour == "#58a6ff", "edit");
    CHECK(!N::edit(list, 1, "Teleport to the hunt ", "#58a6ff"), "the same text and colour changes nothing");
    CHECK(!N::edit(list, 1, "", "#58a6ff") && list[1].text == "Teleport to the hunt", "an empty edit is refused");
    CHECK(!N::edit(list, 7, "x", "#58a6ff"), "edit out of range");

    CHECK(N::setDone(list, 0, true) && list[0].done, "done");
    CHECK(!N::setDone(list, 0, true), "done twice changes nothing");
    N::Counts c = N::counts(list);
    CHECK(c.open == 3 && c.done == 1, "counts");
    CHECK(N::setDone(list, 0, false) && !list[0].done, "undone");
    N::setDone(list, 2, true);

    std::vector<int> box = N::inBox(list, 990, 990, 1005, 1005, 7, false);
    CHECK(box.size() == 1 && box[0] == 0, "the box without done notes");
    box = N::inBox(list, 990, 990, 1005, 1005, 7, true);
    CHECK(box.size() == 2 && box[1] == 2, "the box with done notes");
    box = N::inBox(list, 0, 0, 65535, 65535, 6, true);
    CHECK(box.size() == 1 && box[0] == 3, "one floor only");

    CHECK(cinders_bookmarks::moveRow(list, 3, 0) && list[0].text == "Other floor", "the bookmark move rule");
    CHECK(cinders_bookmarks::removeAt(list, 0) && list.size() == 3, "the bookmark delete rule");

    // the file
    list[0].text = "Line one\nline \"two\" \\ \xC3\xA7";
    const std::string text = N::toJson(list);
    std::vector<N::Note> back;
    cinders_bookmarks::ReadResult r = N::fromJson(text, back);
    CHECK(r.ok && r.skipped == 0 && back.size() == list.size(), "read back: " + r.error);
    bool same = back.size() == list.size();
    for (size_t i = 0; same && i < list.size(); ++i)
        same = back[i].text == list[i].text && back[i].colour == list[i].colour && back[i].x == list[i].x && back[i].y == list[i].y
               && back[i].z == list[i].z && back[i].done == list[i].done;
    CHECK(same, "the same notes in the same order");
    CHECK(N::toJson(back) == text, "written the same twice");

    r = N::fromJson("{\"notes\":[{\"text\":\"a\",\"x\":1,\"y\":2,\"z\":3,\"done\":true},{\"text\":\"\",\"x\":1,\"y\":2,\"z\":3},"
                    "{\"text\":\"b\",\"x\":1,\"y\":2},{\"text\":\"c\",\"x\":1,\"y\":2,\"z\":99},7,{\"text\":\"d\",\"colour\":\"blue\",\"x\":4,\"y\":4,\"z\":4}]}",
                    back);
    CHECK(r.ok && r.skipped == 4 && back.size() == 2, "bad entries skipped: " + std::to_string(r.skipped));
    CHECK(back.size() == 2 && back[0].done && back[1].colour == N::kDefaultColour, "done and colour read");
    r = N::fromJson("{\"bookmarks\":[]}", back);
    CHECK(!r.ok && back.empty(), "no notes list");
    r = N::fromJson("not json", back);
    CHECK(!r.ok && !r.error.empty(), "broken JSON");

    std::vector<N::Note> many;
    for (size_t i = 0; i < N::kListMax; ++i) N::add(many, "n", "", static_cast<int>(i), 0, 7);
    CHECK(many.size() == N::kListMax && N::add(many, "one more", "", 9, 9, 7) == -1, "the list is capped");

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("notes core: all checks pass\n");
    return 0;
}
