// Test of the notes board of the map editor (O936): cindersnoteboard.h (patch 0210) over cindersnotes.h (patch 0084,
// with the fields 0210 adds), cindersbookmarks.h (0083) and cindersjson.h (0040). Status changes and their history,
// drags between and inside the columns, area boxes, filters, authors, the boxes in view, times and history lines in
// English and pt-BR, the version 2 file written and read back, a version 1 file read as before, bad fields dropped.

#include "cindersnoteboard.h"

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

namespace N = cinders_notes;
namespace B = cinders_noteboard;

static std::vector<N::Note> sample()
{
    std::vector<N::Note> list;
    N::add(list, "fix the stairs", "#f85149", 100, 100, 7);   // 0 red
    N::add(list, "decorate the temple", "#3fb950", 200, 200, 7); // 1 green
    N::add(list, "spawns of the crypt", "#f85149", 300, 300, 8); // 2 red
    N::add(list, "roof of the house", "#58a6ff", 400, 400, 7);   // 3 blue
    B::stamp(list, 0, 1000, "Ana");
    B::stamp(list, 1, 1001, " bob ");
    B::stamp(list, 2, 1002, "ANA");
    B::stamp(list, 3, 1003, "");
    return list;
}

static std::string texts(const std::vector<N::Note> &list, const std::vector<int> &ix)
{
    std::string s;
    for (int i : ix) s += (s.empty() ? "" : "|") + list[static_cast<size_t>(i)].text;
    return s;
}

int main()
{
    // statuses
    CHECK(B::parseStatus("todo") == 0 && B::parseStatus("Doing") == 1 && B::parseStatus("in progress") == 1, "parse");
    CHECK(B::parseStatus("DONE") == 2 && B::parseStatus("later") == -1 && B::parseStatus("") == -1, "parse done / bad");
    CHECK(std::string(B::statusKey(0)) == "todo" && std::string(B::statusKey(1)) == "doing" && std::string(B::statusKey(2)) == "done", "keys");
    CHECK(std::string(B::statusKey(9)) == "todo", "an unknown status writes as to do");

    // stamp and authors
    std::vector<N::Note> list = sample();
    CHECK(list[1].author == "bob" && list[1].created == 1001 && list[1].updated == 1001 && list[1].status == 0, "stamp");
    CHECK(B::cleanAuthor("  Ana \t Maria\n") == "Ana Maria", "author cleaned");
    CHECK(B::cleanAuthor(std::string(60, 'x')).size() == B::kAuthorMax, "author cut");
    const std::vector<std::string> au = B::authors(list);
    CHECK(au.size() == 2 && au[0] == "Ana" && au[1] == "bob", "authors once each, no case, empty left out");

    // setStatus and its history
    CHECK(B::setStatus(list, 0, 1, 2000, "Ana"), "to do -> in progress");
    CHECK(!B::setStatus(list, 0, 1, 2001, "Ana"), "the same status is no change");
    CHECK(!B::setStatus(list, 0, 3, 2001, "Ana") && !B::setStatus(list, 9, 1, 2001, "Ana") && !B::setStatus(list, -1, 1, 1, ""), "bad status / index");
    CHECK(list[0].status == 1 && !list[0].done && list[0].updated == 2000 && list[0].history.size() == 1, "in progress");
    CHECK(B::setStatus(list, 0, 2, 2100, "Bob"), "-> done");
    CHECK(list[0].done && list[0].history.size() == 2 && list[0].history[1].from == 1 && list[0].history[1].to == 2
              && list[0].history[1].at == 2100 && list[0].history[1].by == "Bob",
          "done and its change");
    // cindersnotes' done keeps the status in step
    CHECK(N::setDone(list, 0, false) && list[0].status == 0, "setDone(false) -> to do");
    CHECK(N::setDone(list, 0, true) && list[0].status == 2, "setDone(true) -> done");
    // history capped, the oldest dropped
    std::vector<N::Note> h = sample();
    for (int i = 0; i < 120; ++i) B::setStatus(h, 1, i % 3 == 0 ? 1 : (i % 3 == 1 ? 2 : 0), 5000 + i, "x");
    CHECK(h[1].history.size() == B::kHistoryMax && h[1].history.back().at == 5119 && h[1].history.front().at == 5070, "history cap");

    // columns and drags
    list = sample();
    B::setStatus(list, 1, 1, 3000, "Ana");
    B::setStatus(list, 3, 1, 3001, "Ana");
    CHECK(texts(list, B::columnOf(list, 0)) == "fix the stairs|spawns of the crypt", "to do column");
    CHECK(texts(list, B::columnOf(list, 1)) == "decorate the temple|roof of the house", "in progress column");
    // drag the crypt to the top of in progress
    int at = B::moveCard(list, 2, 1, 0, 3100, "Bob");
    CHECK(at >= 0 && list[static_cast<size_t>(at)].text == "spawns of the crypt", "moved card index");
    CHECK(texts(list, B::columnOf(list, 1)) == "spawns of the crypt|decorate the temple|roof of the house", "dropped first");
    CHECK(list[static_cast<size_t>(at)].history.size() == 1 && list[static_cast<size_t>(at)].history[0].by == "Bob", "drag recorded");
    // inside the column: to the end (place past the end is clamped)
    at = B::moveCard(list, at, 1, 99, 3200, "Bob");
    CHECK(texts(list, B::columnOf(list, 1)) == "decorate the temple|roof of the house|spawns of the crypt", "reordered inside");
    CHECK(list[static_cast<size_t>(at)].history.size() == 1, "a move inside a column is no status change");
    // to the middle
    at = B::moveCard(list, at, 1, 1, 3300, "Bob");
    CHECK(texts(list, B::columnOf(list, 1)) == "decorate the temple|spawns of the crypt|roof of the house", "middle");
    // into an empty column
    at = B::moveCard(list, at, 2, 0, 3400, "Bob");
    CHECK(at >= 0 && texts(list, B::columnOf(list, 2)) == "spawns of the crypt" && list[static_cast<size_t>(at)].done, "into done");
    CHECK(list.size() == 4, "nothing lost or doubled");
    CHECK(B::moveCard(list, 7, 1, 0, 1, "") == -1 && B::moveCard(list, 0, 5, 0, 1, "") == -1, "bad drags");
    // a drag of the only card of a list
    std::vector<N::Note> one;
    N::add(one, "alone", "", 1, 1, 7);
    CHECK(B::moveCard(one, 0, 1, 0, 10, "a") == 0 && one[0].status == 1 && one.size() == 1, "one card");

    // boxes
    list = sample();
    CHECK(B::setBox(list, 0, 120, 130, 90, 95, 4000), "box from two corners");
    CHECK(list[0].hasBox && list[0].bx0 == 90 && list[0].by0 == 95 && list[0].bx1 == 120 && list[0].by1 == 130 && list[0].updated == 4000, "corners sorted");
    CHECK(!B::setBox(list, 0, 90, 95, 120, 130, 4001), "the same box is no change");
    CHECK(B::setBox(list, 1, -5, -5, 3, 70000, 4002) == false, "a box taller than the limit");
    CHECK(B::setBox(list, 1, -5, -5, 3, 4, 4002) && list[1].bx0 == 0 && list[1].by0 == 0, "clamped into the map");
    CHECK(B::setBox(list, 2, 0, 0, B::kBoxMax - 1, 10, 1) && !B::setBox(list, 3, 0, 0, B::kBoxMax, 10, 1), "size limit");
    CHECK(B::clearBox(list, 2, 4100) && !list[2].hasBox && !B::clearBox(list, 2, 4101), "box removed once");
    B::Filter any;
    CHECK(B::boxesInView(list, 100, 100, 200, 200, 7, any) == std::vector<int>({0}), "box touching the view");
    CHECK(B::boxesInView(list, 0, 0, 10, 10, 7, any) == std::vector<int>({1}), "the other box");
    CHECK(B::boxesInView(list, 121, 131, 200, 200, 7, any).empty(), "outside");
    CHECK(B::boxesInView(list, 0, 0, 500, 500, 8, any).empty(), "another floor");

    // filters
    list = sample();
    B::setStatus(list, 1, 2, 10, "x");
    B::Filter f;
    f.colour = "#F85149";
    CHECK(texts(list, B::column(list, 0, f)) == "fix the stairs|spawns of the crypt", "by colour tag (any case)");
    f.author = "ana";
    CHECK(texts(list, B::column(list, 0, f)) == "fix the stairs|spawns of the crypt", "by author without case");
    f.text = "CRYPT";
    CHECK(texts(list, B::column(list, 0, f)) == "spawns of the crypt", "by a word");
    B::Filter s;
    s.status = 2;
    CHECK(B::column(list, 0, s).empty() && texts(list, B::column(list, 2, s)) == "decorate the temple", "by status");
    CHECK(B::countsText(list, any, false) == "To do 3 \u00b7 In progress 0 \u00b7 Done 1", "counts");
    CHECK(B::countsText(list, any, true) == "A fazer 3 \u00b7 Em andamento 0 \u00b7 Feito 1", "counts pt");

    // texts
    CHECK(B::colourName("#3FB950", false) == "Green" && B::colourName("#3fb950", true) == "Verde", "colour names");
    CHECK(B::colourName("#123456", false) == "#123456", "another colour");
    CHECK(B::word("title", false) == "Notes board" && B::word("title", true) == "Quadro de notas", "title");
    CHECK(B::word("nothing", true) == "nothing", "unknown word");
    for (const char *k : {"board", "list", "filter", "any", "status", "colour", "author", "text", "boxes", "box", "setBox",
                          "clearBox", "selectBox", "history", "created", "updated", "noAuthor", "authorHint", "empty",
                          "jump", "dropHere", "noSelection", "tooBig"})
        CHECK(B::word(k, false) != k && B::word(k, true) != k && B::word(k, true) != B::word(k, false) + "x", std::string("word ") + k);
    CHECK(B::word("by", false) == "by" && B::word("by", true) == "por", "by");
    CHECK(B::timeText(0, 0).empty(), "no time");
    CHECK(B::timeText(1796731200, 0) == "2026-12-08 12:00", "a UTC time: " + B::timeText(1796731200, 0));
    CHECK(B::timeText(1796731200, -180) == "2026-12-08 09:00", "Brasilia");
    CHECK(B::timeText(951782400, 0) == "2000-02-29 00:00", "leap day");
    CHECK(B::timeText(86399, -60) == "1970-01-01 22:59", "the first day");
    N::StatusChange c;
    c.from = 0;
    c.to = 1;
    c.at = 1796731200;
    c.by = "Ana";
    CHECK(B::historyLine(c, 0, false) == "To do \u2192 In progress, 2026-12-08 12:00 by Ana", "history line: " + B::historyLine(c, 0, false));
    CHECK(B::historyLine(c, 0, true) == "A fazer \u2192 Em andamento, 2026-12-08 12:00 por Ana", "history line pt");
    c.at = 0;
    c.by = "";
    CHECK(B::historyLine(c, 0, false) == "To do \u2192 In progress", "history line without time and author");

    // the file, version 2, written and read back
    list = sample();
    B::setStatus(list, 0, 1, 1796731200, "Ana");
    B::setStatus(list, 0, 2, 1796731300, "Bob");
    B::setBox(list, 1, 190, 190, 210, 215, 1796731400);
    const std::string json = B::toJson(list);
    CHECK(json.find("\"version\": 2") != std::string::npos && json.find("\"status\": \"done\"") != std::string::npos, "v2 written");
    CHECK(json.find("\"done\": true") != std::string::npos, "done kept for old editors");
    std::vector<N::Note> back;
    cinders_bookmarks::ReadResult r = B::fromJson(json, back);
    CHECK(r.ok && r.skipped == 0 && back.size() == 4, "read back");
    CHECK(back[0].status == 2 && back[0].done && back[0].history.size() == 2 && back[0].history[0].by == "Ana"
              && back[0].history[1].at == 1796731300 && back[0].author == "Ana" && back[0].created == 1000,
          "statuses, history and author back");
    CHECK(back[1].hasBox && back[1].bx0 == 190 && back[1].by1 == 215 && back[1].updated == 1796731400, "box back");
    CHECK(back[3].author.empty() && !back[3].hasBox && back[3].history.empty(), "plain note back");
    CHECK(B::toJson(back) == json, "the same file twice");
    // an old reader still reads the notes of a version 2 file
    std::vector<N::Note> old;
    CHECK(N::fromJson(json, old).ok && old.size() == 4 && old[0].done && old[0].text == "fix the stairs", "v1 reader on v2");

    // a version 1 file
    const std::string v1 = "{\"version\": 1, \"notes\": [{\"text\": \"a\", \"colour\": \"#f0c040\", \"x\": 1, \"y\": 2, \"z\": 7, \"done\": true},"
                           " {\"text\": \"\", \"x\": 1, \"y\": 2, \"z\": 7}, {\"text\": \"b\", \"x\": 3, \"y\": 4, \"z\": 7}]}";
    r = B::fromJson(v1, back);
    CHECK(r.ok && r.skipped == 1 && back.size() == 2 && back[0].status == 2 && back[1].status == 0 && back[1].created == 0, "v1 read");
    // bad fields of version 2 left at their defaults; the note kept
    const std::string bad = "{\"version\": 2, \"notes\": [{\"text\": \"a\", \"x\": 1, \"y\": 2, \"z\": 7, \"status\": \"later\","
                            " \"created\": -5, \"updated\": 1.5, \"author\": \"\\u0001Zed\", \"box\": {\"x0\": 1, \"y0\": 2, \"x1\": 9000, \"y1\": 3},"
                            " \"history\": [{\"from\": \"todo\", \"to\": \"nope\"}, 4, {\"from\": \"doing\", \"to\": \"todo\", \"at\": \"x\"}]},"
                            " {\"text\": \"b\", \"x\": 3, \"y\": 4, \"z\": 7, \"status\": \"doing\", \"done\": true}]}";
    r = B::fromJson(bad, back);
    CHECK(r.ok && back.size() == 2, "bad fields read");
    CHECK(back[0].status == 0 && back[0].created == 0 && back[0].updated == 0 && back[0].author == "Zed" && !back[0].hasBox
              && back[0].history.size() == 1 && back[0].history[0].from == 1 && back[0].history[0].at == 0,
          "bad fields dropped");
    CHECK(back[1].status == 1 && !back[1].done, "the status wins over done");
    CHECK(!B::fromJson("{", back).ok && !B::fromJson("{\"notes\": 3}", back).ok, "not a notes file");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("notes board core: ok\n");
    return 0;
}
