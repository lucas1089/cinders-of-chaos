// Test of src/client/chaostextrow.h (client base patch 0241): the row of floating numbers on one tile, both ways round
// the creature. The header is cut out of the patch (see CLAUDE.md):
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaostextrow\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//     client/base-patches/0241-damage-numbers-both-sides.patch > $d/chaostextrow.h &&
//     g++ -std=c++17 -Wall -Wextra -Werror -I $d client/tools/chaostextrow_test.cpp -o $d/t && $d/t
#include "chaostextrow.h"

#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace chaos::textrow;

static int fails = 0;
static void check(bool ok, const char* what)
{
    if (!ok) {
        ++fails;
        std::printf("FAIL %s\n", what);
    }
}

// the base rule of Map::addThing before 0241: the newest at 0, every older one to its right
static std::vector<int> baseLayout(const std::vector<Item>& items, int padding)
{
    std::vector<int> out(items.size(), 0);
    int rightEdge = 0;
    for (size_t i = 0; i < items.size(); ++i) {
        const int leftHalf = items[i].width / 2;
        const int rightHalf = (items[i].width + 1) / 2;
        if (i == 0) {
            rightEdge = rightHalf;
            continue;
        }
        out[i] = rightEdge + leftHalf + padding;
        rightEdge = out[i] + rightHalf;
    }
    return out;
}

static std::vector<int> run(const std::vector<Item>& items)
{
    std::vector<int> out(items.size(), 0);
    layout(items.data(), static_cast<int>(items.size()), kPadding, out.data());
    return out;
}

struct Text {
    int width;
    int side;
    int born;
};

int main()
{
    // pickSide: the drift decides; no drift (or a straight one) takes the other side than the newest text
    check(pickSide(true, 9.0f, 1) == 1, "a drift to the right stands right");
    check(pickSide(true, -9.0f, -1) == -1, "a drift to the left stands left");
    check(pickSide(true, 0.0f, 1) == -1 && pickSide(true, 0.0f, -1) == 1, "a straight drift alternates");
    check(pickSide(false, 30.0f, 1) == -1, "no drift: the speed is not read");
    check(pickSide(false, 0.0f, 0) == 1, "the first text of a tile: right");
    check(pickSide(true, 0.4f, -1) == 1 && pickSide(true, -0.4f, 1) == -1, "a drift inside the dead zone has no side");

    // a lone text is centred on the creature
    {
        std::vector<Item> one = { { 24, 1 } };
        check(run(one)[0] == 0, "a single hit is centred");
        std::vector<Item> oneLeft = { { 24, -1 } };
        check(run(oneLeft)[0] == 0, "a single hit is centred whatever its side");
    }

    // two texts: the newest in the middle, the older one on its side, never overlapping
    {
        std::vector<Item> two = { { 20, 1 }, { 20, -1 } };
        const std::vector<int> o = run(two);
        check(o[0] == 0 && o[1] == -(10 + 10 + kPadding), "the older text stands left beside the newest");
        std::vector<Item> twoR = { { 20, -1 }, { 20, 1 } };
        check(run(twoR)[1] == 10 + 10 + kPadding, "the older text stands right beside the newest");
        check(baseLayout(two, kPadding)[1] > 0, "the base rule put it right whatever (the bug)");
    }

    // the same side stacks outwards, no overlap, the gap kept, odd widths too
    {
        std::vector<Item> row = { { 21, 1 }, { 17, 1 }, { 33, 1 }, { 9, -1 }, { 25, -1 } };
        const std::vector<int> o = run(row);
        check(o[1] - 8 - (o[0] + 11) == kPadding, "right neighbour of the middle: gap kept");
        check(o[2] - 16 - (o[1] + 9) == kPadding, "second on the right: gap kept");
        check((o[0] - 10) - (o[3] + 5) == kPadding, "left neighbour of the middle: gap kept");
        check((o[3] - 4) - (o[4] + 13) == kPadding, "second on the left: gap kept");
        check(o[1] > 0 && o[2] > o[1] && o[3] < 0 && o[4] < o[3], "outwards in age order on each side");
        layout(row.data(), 0, kPadding, nullptr); // no text: nothing written
    }

    // a burst over time: hits arrive every 120 ms, each lives 700 ms in the row (Map::addThing drops older ones from
    // the row at 0.7 of the stock 1000 ms); the side is picked as Map::addThing picks it, half the hits with an
    // alternating drift (game_damagescatter) and half without. Count where every text stands at every arrival.
    for (int mode = 0; mode < 3; ++mode) {
        std::vector<Text> alive;
        long left = 0, right = 0, middle = 0, sum = 0, baseRight = 0, baseLeft = 0;
        bool crossed = false;
        std::vector<int> lastSide;
        int luaSide = 1;
        for (int n = 0; n < 400; ++n) {
            const int now = n * 120;
            std::vector<Text> keep;
            for (const Text& t : alive)
                if (now - t.born < 700)
                    keep.push_back(t);
            alive = keep;
            const int previous = alive.empty() ? 0 : alive.back().side;
            const int width = 12 + (n * 7) % 19; // 12 .. 30 px: "49" .. "1.66k"
            luaSide = -luaSide;
            const bool hasDrift = mode == 0 || (mode == 2 && n % 2 == 0);
            const float drift = hasDrift ? 9.0f * luaSide : 0.0f;
            alive.push_back({ width, pickSide(hasDrift, drift, previous), now });
            std::vector<Item> items;
            for (auto it = alive.rbegin(); it != alive.rend(); ++it)
                items.push_back({ it->width, it->side });
            const std::vector<int> o = run(items);
            const std::vector<int> b = baseLayout(items, kPadding);
            for (size_t i = 0; i < o.size(); ++i) {
                sum += o[i];
                if (o[i] < 0) ++left; else if (o[i] > 0) ++right; else ++middle;
                if (b[i] > 0) ++baseRight; else if (b[i] < 0) ++baseLeft;
                // a text that left the middle stays on its own side for the rest of its life
                if (i > 0 && (o[i] > 0) != (items[i].side > 0))
                    crossed = true;
            }
        }
        const double share = static_cast<double>(left) / static_cast<double>(left + right);
        char what[160];
        std::snprintf(what, sizeof what, "mode %d: left share %.2f inside 0.40 .. 0.60 (left %ld, right %ld)", mode, share, left, right);
        check(share >= 0.40 && share <= 0.60, what);
        std::snprintf(what, sizeof what, "mode %d: the mean offset %ld / %ld stays near the creature", mode, sum, left + right + middle);
        check(std::labs(sum) <= 4 * (left + right + middle), what);
        check(middle >= 400, "every arrival has a text in the middle");
        check(!crossed, "no text crosses the middle");
        check(baseLeft == 0 && baseRight > 0, "the base rule: every stacked text right of the creature (the bug)");
    }

    // centred on the creature: 16 - displacement, as the name and the bars
    check(creatureCentreX(8, false) == -8, "a stock outfit (displacement 8): 8 px to the left of the tile centre");
    check(creatureCentreX(16, false) == -16, "displacement 16 (2x scale)");
    check(creatureCentreX(8, true) == 0, "a look with the negative displacement keeps the tile");
    check(creatureCentreX(0, false) == 0, "no displacement: the tile centre");

    if (fails) {
        std::printf("%d failed\n", fails);
        return 1;
    }
    std::printf("chaostextrow tests: ok\n");
    return 0;
}
