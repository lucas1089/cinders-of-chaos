// Test of the wind marking brush core (O959 #75, patch 0330): editor/core/cinderswindmark.h (with cindersjson.h of
// 0040), and the notes file of 0084 / 0210 it shares.
#include "cinderswindmark.h"

#include <cstdio>
#include <cstdlib>
#include <string>

namespace wm = cinders_windmark;
namespace J = cinders_json;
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
    // keys never collide across the fields
    CHECK(wm::key(1, 0, 0, 0) != wm::key(0, 1, 0, 0));
    CHECK(wm::key(0, 0, 1, 0) != wm::key(0, 0, 0, 1));
    CHECK(wm::key(65535, 65535, 15, 1) != wm::key(65535, 65535, 15, 2));

    wm::Marks m;
    CHECK(m.empty() && m.at(1, 2, 7, 100) == wm::None);
    CHECK(m.set(1, 2, 7, 100, wm::Sway));
    CHECK(!m.set(1, 2, 7, 100, wm::Sway)); // no change
    CHECK(m.set(1, 2, 7, 100, wm::Still));
    CHECK(m.at(1, 2, 7, 100) == wm::Still);
    CHECK(m.at(1, 2, 7, 101) == wm::None); // another item on the same tile
    CHECK(m.set(65535, 65535, 15, 65535, wm::Sway));
    CHECK(!m.set(-1, 0, 7, 1, wm::Sway) && !m.set(0, 0, 16, 1, wm::Sway) && !m.set(0, 0, 7, 0, wm::Sway));
    CHECK(!m.set(0, 0, 7, 1, 9));
    CHECK(m.size() == 2);
    CHECK(m.set(1, 2, 7, 100, wm::None) && !m.set(1, 2, 7, 100, wm::None));
    CHECK(m.size() == 1);
    {
        const auto e = m.entries();
        CHECK(e.size() == 1 && e[0].x == 65535 && e[0].y == 65535 && e[0].z == 15 && e[0].id == 65535 && e[0].mark == wm::Sway);
    }

    // the click: a mark sways; Ctrl erases a mark, else marks still what sways by its name
    CHECK(wm::clickResult(wm::None, false, false) == wm::Sway);
    CHECK(wm::clickResult(wm::Still, true, false) == wm::Sway);
    CHECK(wm::clickResult(wm::Sway, false, true) == wm::None);
    CHECK(wm::clickResult(wm::Still, true, true) == wm::None);
    CHECK(wm::clickResult(wm::None, true, true) == wm::Still);
    CHECK(wm::clickResult(wm::None, false, true) == wm::None);
    // the item picked: the top one that is no ground
    CHECK(wm::pickItem({4526, 2767, 2700}, {true, false, false}) == 2);
    CHECK(wm::pickItem({4526}, {true}) == -1);
    CHECK(wm::pickItem({}, {}) == -1);
    CHECK(wm::pickItem({4526, 2767}, {true}) == 1);

    // the notes file: write, read back, other keys kept
    const std::string notes = "{\n  \"version\": 2,\n  \"notes\": [{\"x\": 5, \"y\": 6, \"z\": 7, \"text\": \"hi\"}],\n"
                              "  \"board\": {\"open\": true}\n}\n";
    wm::Marks w;
    w.set(100, 200, 7, 2700, wm::Sway);
    w.set(101, 200, 7, 2767, wm::Still);
    const std::string written = wm::writeMarks(notes, w);
    {
        J::Value root;
        CHECK(J::parse(written, root));
        CHECK(root.get("notes")->size() == 1 && root.get("board")->boolOr("open", false));
        CHECK(root.get("wind")->size() == 2);
        long skipped = 9;
        const wm::Marks back = wm::readMarks(written, &skipped);
        CHECK(skipped == 0 && back.size() == 2);
        CHECK(back.at(100, 200, 7, 2700) == wm::Sway && back.at(101, 200, 7, 2767) == wm::Still);
    }
    // writing again replaces the list; an empty list takes the key away
    {
        wm::Marks one;
        one.set(1, 1, 7, 5, wm::Sway);
        const std::string again = wm::writeMarks(written, one);
        CHECK(wm::readMarks(again).size() == 1);
        const std::string none = wm::writeMarks(again, wm::Marks());
        J::Value root;
        CHECK(J::parse(none, root) && !root.has("wind") && root.has("notes") && root.has("board"));
    }
    // a new file
    {
        const std::string fresh = wm::writeMarks("", w);
        J::Value root;
        CHECK(J::parse(fresh, root) && root.intOr("version", 0) == 2 && root.get("notes")->isArray() && root.get("wind")->size() == 2);
    }
    // bad entries skipped and counted; text that is no JSON has no marks
    {
        long skipped = 0;
        const wm::Marks m2 = wm::readMarks("{\"wind\": [{\"x\": 1, \"y\": 1, \"z\": 7, \"id\": 5, \"sway\": true},"
                                           " {\"x\": -1, \"y\": 1, \"z\": 7, \"id\": 5, \"sway\": true},"
                                           " {\"x\": 1, \"y\": 1, \"z\": 7, \"id\": 0, \"sway\": true},"
                                           " {\"x\": 1, \"y\": 1, \"z\": 7, \"id\": 6, \"sway\": 1},"
                                           " {\"x\": 1.5, \"y\": 1, \"z\": 7, \"id\": 6, \"sway\": false},"
                                           " 4]}",
                                           &skipped);
        CHECK(m2.size() == 1 && skipped == 5);
        CHECK(wm::readMarks("nope").empty() && wm::readMarks("{\"wind\": 3}").empty());
    }
    // carry: the notes writer's fresh text (no "wind") gets the marks of the file before
    {
        const std::string fresh = "{\n  \"version\": 2,\n  \"notes\": []\n}\n";
        const std::string carried = wm::carry(written, fresh);
        CHECK(wm::readMarks(carried).size() == 2);
        J::Value root;
        CHECK(J::parse(carried, root) && root.get("notes")->size() == 0);
        CHECK(wm::carry(notes, fresh) == fresh); // nothing to carry
        CHECK(wm::carry(written, "not json") == "not json");
        // a fresh text with its own "wind" key takes the file's one
        const std::string carried2 = wm::carry(written, "{\"wind\": []}");
        CHECK(wm::readMarks(carried2).size() == 2);
    }
    for (const auto &kv : wm::texts()) CHECK(wm::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
    std::printf("windmark core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
