// Test of src/client/chaosdispname.h (base patch 0258, O1045): the display name table of the boss names in pt-BR.
// CLAUDE.md has the command line: the header is cut out of the patch into a temporary folder, then this file is built
// with g++ -std=c++17 -Wall -Wextra -Werror against it and run.
#include "chaosdispname.h"

#include <cstdio>
#include <string>

static int fails = 0, checks = 0;
static void eq(const std::string& a, const std::string& b, const char* what)
{
    ++checks;
    if (a != b) {
        ++fails;
        std::printf("FAIL %s: '%s' != '%s'\n", what, a.c_str(), b.c_str());
    }
}
static void ok(bool v, const char* what)
{
    ++checks;
    if (!v) {
        ++fails;
        std::printf("FAIL %s\n", what);
    }
}

struct FakeCache {
    std::string text;
    int writes = 0;
    std::string getText() const { return text; }
    void setText(const std::string& t)
    {
        text = t;
        ++writes;
    }
};

int main()
{
    using namespace chaos::dispname;
    std::string base, suffix;
    splitLevel("The Well Ghoul [15]", base, suffix);
    eq(base, "The Well Ghoul", "split: base");
    eq(suffix, " [15]", "split: level");
    splitLevel("Grael", base, suffix);
    eq(base, "Grael", "split: no level");
    eq(suffix, "", "split: no suffix");
    splitLevel("Odd [x]", base, suffix);
    eq(base, "Odd [x]", "split: not a number");
    splitLevel("[7]", base, suffix);
    eq(base, "[7]", "split: nothing before");

    // nothing is touched while the table never held an entry
    FakeCache untouched{ "The Well Ghoul [15]" };
    apply("The Well Ghoul [15]", true, untouched);
    ok(untouched.writes == 0, "apply: an empty table writes nothing");

    Table& t = table();
    ok(t.set("the well ghoul", "O Carni\xe7" "al do Po\xe7o"), "set: an entry");
    ok(t.size() == 1, "size 1");
    eq(t.shownFor("The Well Ghoul [15]"), "O Carni\xe7" "al do Po\xe7o [15]", "shownFor: any case, the level kept");
    eq(t.shownFor("THE WELL GHOUL"), "O Carni\xe7" "al do Po\xe7o", "shownFor: no level");
    eq(t.shownFor("Rat [2]"), "Rat [2]", "shownFor: no entry, the name");
    eq(get("The Well Ghoul"), "O Carni\xe7" "al do Po\xe7o", "get");
    eq(get("Rat"), "", "get: none");

    FakeCache boss{ "The Well Ghoul [15]" };
    apply("The Well Ghoul [15]", true, boss);
    eq(boss.text, "O Carni\xe7" "al do Po\xe7o [15]", "apply: the shown text");
    apply("The Well Ghoul [15]", true, boss);
    ok(boss.writes == 1, "apply: written once, not every frame");
    FakeCache player{ "The Well Ghoul" };
    apply("The Well Ghoul", false, player);
    eq(player.text, "The Well Ghoul", "apply: a player is never renamed");
    FakeCache rat{ "Rat [2]" };
    apply("Rat [2]", true, rat);
    ok(rat.writes == 0, "apply: another monster untouched");

    // removing the entry gives the name back
    const uint32_t g = t.generation();
    ok(!t.set("The Well Ghoul", ""), "set: an empty text removes");
    ok(t.generation() != g, "the generation moves");
    apply("The Well Ghoul [15]", true, boss);
    eq(boss.text, "The Well Ghoul [15]", "apply: the English name again");
    ok(t.set("Grael", "Grael"), "set: a proper name kept");
    clear();
    ok(count() == 0, "clear");

    // limits
    ok(!t.set("", "x"), "no name refused");
    ok(!t.set(std::string(kMaxLength + 1, 'a'), "x"), "a long name refused");
    ok(!t.set("a", std::string(kMaxLength + 1, 'x')), "a long text refused");
    for (std::size_t i = 0; i < kMaxNames; ++i)
        t.set("boss " + std::to_string(i), "chefe");
    ok(t.size() == kMaxNames, "the table fills up");
    ok(!t.set("one more", "x"), "a full table refuses a new name");
    ok(t.set("boss 3", "outro"), "a full table still changes an entry");
    clear();

    if (fails) {
        std::printf("chaosdispname_test: %d of %d checks failed\n", fails, checks);
        return 1;
    }
    std::printf("chaosdispname_test: ok (%d checks)\n", checks);
    return 0;
}
