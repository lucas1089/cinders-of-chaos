// Test of src/chaosfreestep.h (src-patch 0101, O1004 freestep). ci.yml cuts the header out of the patch (awk on the
// lines after "+++ b/src/chaosfreestep.h") and runs: g++ -std=c++17 -Wall -Wextra -Werror -I DIR chaosfreestep_test.cpp
#include "chaosfreestep.h"

#include <cstdio>
#include <vector>

using namespace ChaosFreestep;

static int failures = 0;
static int checks = 0;

static void check(bool cond, const char* label)
{
	++checks;
	if (!cond) {
		++failures;
		std::printf("FAIL %s\n", label);
	}
}

static TileFacts plainTile()
{
	TileFacts t;
	t.hasGround = true;
	t.walkStack = true;
	return t;
}

int main()
{
	const TileFacts tile = plainTile();
	Side a, b;
	PairFacts pair;

	// the plain case: two players in the open world pass each other both ways
	check(playerPasses(a, b, pair, tile), "open world: a walks through b");
	check(playerPasses(b, a, pair, tile), "open world: b walks through a");

	// the tile the two would share
	TileFacts t = tile;
	t.hasGround = false;
	check(!playerPasses(a, b, pair, t), "no ground");
	t = tile;
	t.walkStack = false;
	check(!playerPasses(a, b, pair, t), "a ground without walk stack (the engine's stock rule)");
	t = tile;
	t.depot = true;
	check(!playerPasses(a, b, pair, t), "a depot tile stays single");
	t = tile;
	t.houseDoor = true;
	check(!playerPasses(a, b, pair, t), "a house door tile stays single");
	t = tile;
	t.pvpZone = true;
	check(!playerPasses(a, b, pair, t), "a PvP-zone tile");
	check(tileAllows(tile) && !tileAllows(TileFacts{}), "tileAllows");

	// PvP places (flag solid), either side
	a.flags = FLAG_SOLID;
	check(!playerPasses(a, b, pair, tile), "the mover in a PvP place");
	check(!playerPasses(b, a, pair, tile), "the other in a PvP place");
	a.flags = 0;

	// standing on a PvP-zone tile
	a.pvpZoneTile = true;
	check(!playerPasses(a, b, pair, tile), "the mover on a PvP-zone tile");
	a.pvpZoneTile = false;
	b.pvpZoneTile = true;
	check(!playerPasses(a, b, pair, tile), "the other on a PvP-zone tile");
	b.pvpZoneTile = false;

	// the PvP switch (O986): solid only between two players who both have it on
	a.flags = FLAG_PVP_OPEN;
	check(playerPasses(a, b, pair, tile), "one switch on: still passes");
	b.flags = FLAG_PVP_OPEN;
	check(!playerPasses(a, b, pair, tile), "both switches on: they can fight, so they block");
	pair.sameGuild = true;
	check(playerPasses(a, b, pair, tile), "both on but one guild: they cannot fight");
	pair.sameGuild = false;
	a.flags = b.flags = 0;

	// a fight between the two (skulls) and the engine's guild war
	pair.fighting = true;
	check(!playerPasses(a, b, pair, tile), "one attacked the other");
	pair.fighting = false;
	pair.engineWar = true;
	check(!playerPasses(a, b, pair, tile), "the engine's guild war");
	pair.engineWar = false;

	// a guild war of ours: rival guild ids, either side's list
	std::vector<uint32_t> rivals = {7, 9};
	a.guildId = 3;
	b.guildId = 9;
	a.rivals = &rivals;
	check(!playerPasses(a, b, pair, tile), "the mover's rival guild");
	check(!playerPasses(b, a, pair, tile), "the other's rival list is not needed: the mover's list names b's guild");
	b.guildId = 4;
	check(playerPasses(a, b, pair, tile), "another guild passes");
	b.guildId = 0;
	check(playerPasses(a, b, pair, tile), "no guild is never a rival");
	a.rivals = nullptr;
	b.guildId = 9;
	b.rivals = &rivals;
	a.guildId = 7;
	check(!playerPasses(a, b, pair, tile), "the other's list names the mover's guild");
	b.rivals = nullptr;
	a.guildId = b.guildId = 0;

	// protection zone (temple, PZ): rivals, PvP switch, skull fight and solid flag still pass (unless depot/house door)
	TileFacts pz = tile;
	pz.protectionZone = true;
	a.flags = FLAG_SOLID;
	check(playerPasses(a, b, pair, pz), "PZ: solid flag still passes");
	a.flags = FLAG_PVP_OPEN;
	b.flags = FLAG_PVP_OPEN;
	check(playerPasses(a, b, pair, pz), "PZ: PvP switches still pass");
	a.flags = b.flags = 0;
	pair.fighting = true;
	check(playerPasses(a, b, pair, pz), "PZ: skull fight still passes");
	pair.fighting = false;
	a.guildId = 3;
	b.guildId = 9;
	a.rivals = &rivals;
	check(playerPasses(a, b, pair, pz), "PZ: rival guilds still pass");
	a.rivals = nullptr;
	a.guildId = b.guildId = 0;
	t = pz;
	t.depot = true;
	check(!playerPasses(a, b, pair, t), "PZ + depot stays single");
	t = pz;
	t.houseDoor = true;
	check(!playerPasses(a, b, pair, t), "PZ + house door stays single");

	// summons of the party
	Side mover, master;
	check(partySummonPasses(mover, master, true, false, tile), "a party member's summon passes");
	check(!partySummonPasses(mover, master, false, false, tile), "a stranger's summon blocks");
	check(!partySummonPasses(mover, master, true, true, tile), "a party summon on a PvP-zone tile blocks");
	t = tile;
	t.depot = true;
	check(!partySummonPasses(mover, master, true, false, t), "a party summon on a depot tile blocks");
	master.flags = FLAG_SOLID;
	check(!partySummonPasses(mover, master, true, false, tile), "the master in a PvP place");
	master.flags = 0;
	mover.flags = FLAG_SOLID;
	check(!partySummonPasses(mover, master, true, false, tile), "the mover in a PvP place");
	mover.flags = FLAG_PVP_OPEN;
	master.flags = FLAG_PVP_OPEN;
	check(partySummonPasses(mover, master, true, false, tile), "party mates with the switch on are allies");

	// flags from a script
	check(cleanFlags(-1) == 0, "a negative number is no flag");
	check(cleanFlags(3) == (FLAG_SOLID | FLAG_PVP_OPEN), "both flags");
	check(cleanFlags(255) == FLAG_MASK, "unknown bits dropped");

	// the diagonal step
	check(playerDiagonalStep(200, true, 7, 5) == 200, "same step: the straight time");
	check(playerDiagonalStep(200, false, 7, 5) == 280, "false: 7/5 (patch 0018)");
	check(playerDiagonalStep(110, false, 7, 5) == 154, "7/5 rounded down");
	check(playerDiagonalStep(200, false, 7, 0) == 200, "a zero denominator is the straight step");

	if (failures) {
		std::printf("chaosfreestep: %d of %d checks failed\n", failures, checks);
		return 1;
	}
	std::printf("chaosfreestep: all %d checks passed\n", checks);
	return 0;
}
