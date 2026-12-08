// Test of chaosselfsync.h (base patch 0242, O920): the own character follows the server's map centre.
// Build: d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaosselfsync\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//   client/base-patches/0242-own-character-follows-server-centre.patch > $d/chaosselfsync.h &&
//   g++ -std=c++17 -Wall -Wextra -Werror -I $d client/tools/chaosselfsync_test.cpp -o $d/t && $d/t
// The replay is the owner's video of 2026-12-08: a 0x6D of the own character by a stack position that names an item on the
// client's tile is dropped, the rows move the map centre, three steps south-east. The stock check (Map::setCentralPosition
// before 0242) leaves the character 3 east and 3 south behind; the new one puts it on the server's tile after each step.
#include "chaosselfsync.h"

#include <algorithm>
#include <cstdio>
#include <map>
#include <string>
#include <tuple>
#include <vector>

using chaos::selfsync::Action;
using chaos::selfsync::decide;

static int g_fail = 0, g_checks = 0;
static void check(bool ok, const char* what)
{
    ++g_checks;
    if (!ok) {
        ++g_fail;
        std::printf("FAIL %s\n", what);
    }
}

// the rule of Map::setCentralPosition before this patch: it acted only when the character was off its tile
static Action stockDecide(bool hasPlayer, bool sameAsCentre, bool onItsTile)
{
    if (!hasPlayer || sameAsCentre || onItsTile)
        return Action::None;
    return Action::Place;
}

using Pos = std::tuple<int, int, int>;

struct ClientModel {
    std::map<Pos, std::vector<std::string>> tiles;
    Pos me;
    Pos centre;
    int dropped = 0;

    // ProtocolGame::parseCreatureMove with the position form: the thing at the stack position must be a creature
    void moveByStack(const Pos& from, int stackpos, const Pos& to)
    {
        auto& t = tiles[from];
        if (stackpos < 0 || stackpos >= (int)t.size() || t[stackpos].rfind("creature:", 0) != 0) {
            ++dropped; // "no creature found to move"
            return;
        }
        std::string thing = t[stackpos];
        t.erase(t.begin() + stackpos);
        tiles[to].push_back(thing);
        if (thing == "creature:me")
            me = to;
    }
    bool onItsTile() { auto& t = tiles[me]; return std::find(t.begin(), t.end(), "creature:me") != t.end(); }
    // the deferred check after the packet, with the given rule
    void afterPacket(Action (*rule)(bool, bool, bool))
    {
        Action a = rule(true, me == centre, onItsTile());
        if (a == Action::Move) {
            auto& t = tiles[me];
            t.erase(std::find(t.begin(), t.end(), "creature:me"));
            tiles[centre].push_back("creature:me");
            me = centre;
        } else if (a == Action::Place) {
            me = centre;
        }
    }
};

static ClientModel replay(Action (*rule)(bool, bool, bool))
{
    ClientModel c;
    Pos start{100, 100, 7};
    // the server's tile: ground, splash, the character at stack position 2; the client holds a loot item before it
    c.tiles[start] = {"ground", "splash", "item:loot", "creature:me"};
    c.me = start;
    c.centre = start;
    Pos server = start;
    for (int k = 1; k <= 3; ++k) {
        Pos next{100 + k, 100 + k, 7};
        if (!c.tiles.count(next))
            c.tiles[next] = {"ground"};
        int stackpos = (server == start) ? 2 : 1; // the server's index on the server's tile
        c.moveByStack(server, stackpos, next);
        c.centre = next; // the rows 0x67 and 0x66 of the same packet
        c.afterPacket(rule);
        server = next;
    }
    return c;
}

int main()
{
    // the decision
    check(decide(false, false, true) == Action::None, "no character: nothing");
    check(decide(true, true, true) == Action::None, "on the centre: nothing");
    check(decide(true, true, false) == Action::None, "on the centre, off its tile: nothing (the add of the packet follows)");
    check(decide(true, false, false) == Action::Place, "off its tile: the stock place");
    check(decide(true, false, true) == Action::Move, "on a tile other than the centre: moved to the centre");
    // the new rule never does less than the stock one
    for (int h = 0; h < 2; ++h)
        for (int s = 0; s < 2; ++s)
            for (int o = 0; o < 2; ++o)
                if (stockDecide(h, s, o) != Action::None)
                    check(decide(h, s, o) == stockDecide(h, s, o), "the stock cases unchanged");

    // the video's case with the stock check: the character stays on the start tile, the server goes 3 east 3 south
    ClientModel before = replay(stockDecide);
    check(before.dropped >= 1, "before: the client dropped the own move");
    check(before.me == Pos(100, 100, 7), "before: drawn on the start tile");
    check(before.centre == Pos(103, 103, 7), "before: the centre went on with the server");
    check(before.me != before.centre, "before: out of step (the bug)");

    // with 0242: on the server's tile after the packet, and only once on a tile
    ClientModel after = replay(decide);
    check(after.me == Pos(103, 103, 7), "after: on the server's tile");
    int copies = 0;
    for (auto& kv : after.tiles)
        copies += (int)std::count(kv.second.begin(), kv.second.end(), "creature:me");
    check(copies == 1, "after: the character stands on exactly one tile");

    std::printf("%s: %d checks, %d failed\n", g_fail ? "FAIL" : "chaosselfsync ok", g_checks, g_fail);
    return g_fail ? 1 : 0;
}
