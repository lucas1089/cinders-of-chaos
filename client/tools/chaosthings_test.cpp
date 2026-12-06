// Tests of src/framework/util/chaosthings.h (client base patch 0240, O901): the list of sprite pair volumes that
// chaos.pack names in chaos_things.txt, and the size check before a volume is mounted from disk. The list text is the
// one client/tools/pack_client.py writes (pack_client_test.py holds the same lines).
// CI cuts the header out of the patch:
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/framework\/util\/chaosthings\.h/{p=1; next} p&&/^(diff |--- )/{p=0}
//     p&&/^\+/{print substr($0, 2)}' client/base-patches/0240-things-volumes-from-disk.patch > $d/chaosthings.h
//   g++ -std=c++17 -Wall -Wextra -I $d client/tools/chaosthings_test.cpp -o $d/t && $d/t
#include "chaosthings.h"

#include <cstdio>
#include <string>
#include <vector>

static int failures = 0;

static void check(bool ok, const char* what)
{
    if (!ok) {
        std::printf("FAIL: %s\n", what);
        ++failures;
    }
}

static bool parses(const std::string& text, std::vector<chaosthings::Volume>* out = nullptr)
{
    std::vector<chaosthings::Volume> v;
    std::string error;
    const bool ok = chaosthings::parseList(text, v, error);
    if (ok != error.empty())
        check(false, "error set exactly when the parse fails");
    if (!ok && !v.empty())
        check(false, "a failed parse leaves no volume");
    if (out)
        *out = v;
    return ok;
}

int main()
{
    using chaosthings::Volume;
    check(chaosthings::volumeName(1) == "chaos_things_01.pack", "name 1");
    check(chaosthings::volumeName(12) == "chaos_things_12.pack", "name 12");
    check(chaosthings::volumeName(99) == "chaos_things_99.pack", "name 99");
    check(std::string(chaosthings::kListName) == "chaos_things.txt", "list name");

    std::vector<Volume> v;
    check(parses("chaos-things 1\nchaos_things_01.pack 1056964608\nchaos_things_02.pack 870000000\n", &v),
          "the list pack_client.py writes");
    check(v.size() == 2 && v[0].name == "chaos_things_01.pack" && v[0].size == 1056964608ull &&
              v[1].name == "chaos_things_02.pack" && v[1].size == 870000000ull,
          "names and sizes");
    check(parses("chaos-things 1\r\nchaos_things_01.pack 5\r\n", &v) && v.size() == 1 && v[0].size == 5,
          "CRLF lines");
    check(parses("chaos-things 1\nchaos_things_01.pack 7", &v) && v.size() == 1, "no final newline");
    check(parses("chaos-things 1\nchaos_things_01.pack 2147483647\n"), "just under 2 GiB");

    check(!parses(""), "empty");
    check(!parses("chaos-things 1\n"), "no volume");
    check(!parses("chaos-things 2\nchaos_things_01.pack 5\n"), "another version");
    check(!parses("chaos-things 1\nchaos_things_02.pack 5\n"), "does not start at 01");
    check(!parses("chaos-things 1\nchaos_things_01.pack 5\nchaos_things_03.pack 5\n"), "a gap");
    check(!parses("chaos-things 1\nchaos_things_01.pack 5\nchaos_things_01.pack 5\n"), "a repeat");
    check(!parses("chaos-things 1\n../chaos_things_01.pack 5\n"), "a path");
    check(!parses("chaos-things 1\nchaos_things_1.pack 5\n"), "one digit");
    check(!parses("chaos-things 1\nCHAOS_THINGS_01.PACK 5\n"), "case");
    check(!parses("chaos-things 1\nchaos_things_01.pack\n"), "no size");
    check(!parses("chaos-things 1\nchaos_things_01.pack 0\n"), "size 0");
    check(!parses("chaos-things 1\nchaos_things_01.pack 05\n"), "leading zero");
    check(!parses("chaos-things 1\nchaos_things_01.pack -5\n"), "negative");
    check(!parses("chaos-things 1\nchaos_things_01.pack 5x\n"), "not a number");
    check(!parses("chaos-things 1\nchaos_things_01.pack  5\n"), "two spaces");
    check(!parses("chaos-things 1\nchaos_things_01.pack 5 6\n"), "three fields");
    check(!parses("chaos-things 1\nchaos_things_01.pack 2147483648\n"), "2 GiB");
    check(!parses("chaos-things 1\nchaos_things_01.pack 99999999999\n"), "eleven digits");
    check(!parses("chaos-things 1\nchaos_things_01.pack 5\n\n"), "an empty line");

    std::string many = "chaos-things 1\n";
    for (size_t i = 1; i <= 99; ++i)
        many += chaosthings::volumeName(i) + " 1\n";
    check(parses(many, &v) && v.size() == 99, "99 volumes");
    std::string tooMany = many + "chaos_things_00.pack 1\n";
    check(!parses(tooMany), "100 volumes");

    Volume vol{"chaos_things_01.pack", 1000};
    check(chaosthings::sizeMatches(vol, true, 1000), "the listed size");
    check(!chaosthings::sizeMatches(vol, true, 999), "a cut volume");
    check(!chaosthings::sizeMatches(vol, true, 1001), "a longer volume");
    check(!chaosthings::sizeMatches(vol, false, 1000), "not a regular file");

    if (failures) {
        std::printf("%d failed\n", failures);
        return 1;
    }
    std::printf("chaosthings: ok\n");
    return 0;
}
