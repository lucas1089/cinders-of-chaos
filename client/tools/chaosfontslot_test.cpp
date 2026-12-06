// Test of chaos::fontSlotSpare (client base patch 0236, O898): the half-size squares of a font atlas slot a sheet
// leaves empty. ci.yml cuts src/framework/graphics/chaosfontslot.h out of the patch:
//   d=$(mktemp -d); awk (one line) '/^\+\+\+ b\/src\/framework\/graphics\/chaosfontslot\.h/{p=1; next} p&&/^(diff |--- )/{p=0}
//     p&&/^\+/{print substr($0, 2)}' client/base-patches/0236-font-atlas-spare-squares.patch > $d/chaosfontslot.h
//   g++ -std=c++17 -I $d client/tools/chaosfontslot_test.cpp -o $d/t && $d/t
// The cases are the same as SlotSpareTest in client/tools/make_fonts_test.py (make_fonts.py slot_spare).
#include "chaosfontslot.h"

#include <cstdio>
#include <set>
#include <utility>
#include <vector>

static int failures = 0;

using Squares = std::vector<std::pair<int, int>>;

static void expect(const char* what, const Squares& got, const Squares& want)
{
    if (got != want) {
        ++failures;
        std::printf("FAIL %s: got", what);
        for (const auto& p : got)
            std::printf(" (%d,%d)", p.first, p.second);
        std::printf(", want");
        for (const auto& p : want)
            std::printf(" (%d,%d)", p.first, p.second);
        std::printf("\n");
    }
}

// a tiny copy of the client's font atlas (Atlas::cacheFont and findSpace with the patch): free lists per slot size,
// split of a bigger square into four, the spare squares given back; true when every sheet found a place
static bool fill(const std::vector<std::pair<int, int>>& sheets, bool spare, int* freeArea)
{
    static const int sizes[7] = {32, 64, 128, 256, 512, 1024, 2048};
    std::vector<Squares> free(7);
    free[6].push_back({0, 0});
    std::set<std::pair<int, int>> seen;
    struct Split {
        static bool run(std::vector<Squares>& f, int index)
        {
            if (index >= 6)
                return false;
            if (f[index + 1].empty() && !run(f, index + 1))
                return false;
            auto pos = f[index + 1].front();
            f[index + 1].erase(f[index + 1].begin());
            const int s = sizes[index];
            f[index].push_back(pos);
            f[index].push_back({pos.first, pos.second + s});
            f[index].push_back({pos.first + s, pos.second});
            f[index].push_back({pos.first + s, pos.second + s});
            return true;
        }
    };
    bool ok = true;
    std::vector<std::pair<std::pair<int, int>, std::pair<int, int>>> placed;  // position, size
    for (const auto& wh : sheets) {
        const int m = wh.first > wh.second ? wh.first : wh.second;
        int index = 0;
        while (index < 7 && sizes[index] < m)
            ++index;
        if (index >= 7 || (free[index].empty() && !Split::run(free, index))) {
            ok = false;
            continue;
        }
        auto pos = free[index].front();
        free[index].erase(free[index].begin());
        if (spare && index > 0)
            for (const auto& p : chaos::fontSlotSpare(sizes[index], wh.first, wh.second, pos.first, pos.second))
                free[index - 1].push_back(p);
        // no two sheets overlap
        for (const auto& other : placed) {
            const auto& q = other.first;
            const auto& qs = other.second;
            if (pos.first < q.first + qs.first && q.first < pos.first + wh.first && pos.second < q.second + qs.second &&
                q.second < pos.second + wh.second) {
                ++failures;
                std::printf("FAIL overlap at (%d,%d)\n", pos.first, pos.second);
            }
        }
        if (pos.first + wh.first > 2048 || pos.second + wh.second > 2048) {
            ++failures;
            std::printf("FAIL outside the atlas at (%d,%d)\n", pos.first, pos.second);
        }
        placed.push_back({pos, wh});
    }
    *freeArea = 0;
    for (int i = 0; i < 7; ++i)
        *freeArea += sizes[i] * sizes[i] * static_cast<int>(free[i].size());
    return ok;
}

int main()
{
    // the stock bold 11 px sheet: a 512 slot, the lower half back as two 256 squares
    expect("352x210 in 512", chaos::fontSlotSpare(512, 352, 210, 0, 0), {{0, 256}, {256, 256}});
    // a tall narrow sheet: the right half back
    expect("200x300 in 512", chaos::fontSlotSpare(512, 200, 300, 512, 0), {{768, 0}, {768, 256}});
    // wider and taller than half: nothing
    expect("304x294 in 512", chaos::fontSlotSpare(512, 304, 294, 0, 0), {});
    expect("120x112 in 128", chaos::fontSlotSpare(128, 120, 112, 0, 0), {});
    // exactly half is not wider than half
    expect("256x64 in 256", chaos::fontSlotSpare(256, 256, 64, 1024, 512), {{1024, 640}, {1152, 640}});
    expect("128x256 in 256", chaos::fontSlotSpare(256, 128, 256, 0, 0), {{128, 0}, {128, 128}});
    // a 32 slot has no smaller slot
    expect("20x10 in 32", chaos::fontSlotSpare(32, 20, 10, 0, 0), {});
    expect("40x10 in 64", chaos::fontSlotSpare(64, 40, 10, 64, 64), {{64, 96}, {96, 96}});
    expect("empty sheet", chaos::fontSlotSpare(512, 0, 0, 0, 0), {});

    // sixteen 352 x 210 sheets fill the old atlas (a 512 square each); with the patch each square gives its lower half
    // back, two squares of 256, and 32 sheets of 256 fit there too
    std::vector<std::pair<int, int>> wide(16, {352, 210});
    int freeOld = 0, freeNew = 0;
    if (!fill(wide, false, &freeOld) || freeOld != 0) {
        ++failures;
        std::printf("FAIL old atlas: 16 wide sheets should fill it exactly (free %d)\n", freeOld);
    }
    if (!fill(wide, true, &freeNew) || freeNew != 16 * 2 * 256 * 256) {
        ++failures;
        std::printf("FAIL patched atlas: 16 wide sheets should leave 32 squares of 256 (free %d)\n", freeNew);
    }
    std::vector<std::pair<int, int>> more(wide);
    for (int i = 0; i < 32; ++i)
        more.push_back({240, 224});
    if (fill(more, false, &freeOld)) {
        ++failures;
        std::printf("FAIL old atlas should not hold 16 wide and 32 256 sheets\n");
    }
    if (!fill(more, true, &freeNew) || freeNew != 0) {
        ++failures;
        std::printf("FAIL patched atlas should hold 16 wide and 32 256 sheets exactly (free %d)\n", freeNew);
    }

    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("chaosfontslot: all checks passed\n");
    return 0;
}
