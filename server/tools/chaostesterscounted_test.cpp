// Tests of src/chaostesterscounted.h (server src-patch 0097, O797): the timed switch "testers count as players" on top
// of src/chaostesters.h (patch 0059).
// Build (CI): both headers are cut out of their patches, then
//   g++ -std=c++17 -Wall -Wextra -I DIR server/tools/chaostesterscounted_test.cpp && ./a.out
#include "chaostesters.h"
#include "chaostesterscounted.h"

#include <cstdio>
#include <map>
#include <string>
#include <unordered_map>
#include <vector>

struct FakePlayer {
	std::string name;
	bool tester;
	bool isTester() const { return tester; }
};

static int failures = 0;

static void check(bool ok, const char* what)
{
	if (!ok) {
		++failures;
		std::printf("FAIL %s\n", what);
	}
}

using Players = std::unordered_map<uint32_t, FakePlayer*>;

// what the patched engine answers, given the switch
struct Answers {
	std::size_t statusOnline; // XML <players online> and 0x20 (getPlayersVisible)
	std::vector<std::string> list; // 0x21
	bool testerNamed; // 0x22 for a tester's name
	std::size_t recordCount; // checkPlayersRecord (getPlayersCounted, never the testers)
	std::size_t waitCount; // clientLogin against maxPlayers (getPlayersCounted)
	std::size_t inPlayersOnline; // rows written to players_online at login
};

static Answers answer(const Players& players, bool countedOn, const std::string& testerName)
{
	auto counted = [](const FakePlayer* p) { return p->isTester(); };
	auto hidden = [countedOn](const FakePlayer* p) { return chaosHiddenFromCounts(p->isTester(), countedOn); };
	Answers a{};
	a.statusOnline = countedOn ? players.size() : chaosCountedPlayers(players, counted);
	chaosForEachCounted(players, hidden, [&a](const FakePlayer* p) { a.list.push_back(p->name); });
	for (const auto& it : players) {
		if (!it.second) {
			continue;
		}
		if (it.second->name == testerName && !chaosHiddenFromCounts(it.second->isTester(), countedOn)) {
			a.testerNamed = true;
		}
		if (!chaosHiddenFromCounts(it.second->isTester(), countedOn)) {
			++a.inPlayersOnline;
		}
	}
	a.recordCount = chaosCountedPlayers(players, counted);
	a.waitCount = chaosCountedPlayers(players, counted);
	return a;
}

int main()
{
	// the file
	check(std::string(CHAOS_TESTERS_COUNTED_FILE) == "data/chaos_testers_counted", "the switch file");
	check(chaosParseCountedUntil("1795723200") == 1795723200, "a Unix time");
	check(chaosParseCountedUntil("1795723200\n") == 1795723200, "a Unix time and a newline (chaos-ctl.sh writes it)");
	check(chaosParseCountedUntil("  1795723200 \r\n") == 1795723200, "spaces and CRLF around it");
	check(chaosParseCountedUntil("") == 0, "empty: off");
	check(chaosParseCountedUntil("on") == 0, "a word: off (the closed switch's format is not this one)");
	check(chaosParseCountedUntil("17957x23200") == 0, "a letter inside: off");
	check(chaosParseCountedUntil("-5") == 0, "a sign: off");
	check(chaosParseCountedUntil("1795723200 1") == 0, "two numbers: off");
	check(chaosParseCountedUntil("1234567890123") == 0, "13 digits: off");

	// the window
	const int64_t now = 1795708800;
	check(!chaosCountedActive(0, now), "no end: off");
	check(chaosCountedActive(now + 4 * 3600, now), "4 hours ahead: on");
	check(chaosCountedActive(now + 12 * 3600 + 15 * 60, now), "12 h and the 15 minutes of a run: on");
	check(chaosCountedActive(now + CHAOS_TESTERS_COUNTED_MAX, now), "13 h ahead: on (the limit)");
	check(!chaosCountedActive(now + CHAOS_TESTERS_COUNTED_MAX + 1, now), "past 13 h ahead: off (a typo is never permanent)");
	check(!chaosCountedActive(now, now), "the end second itself: off");
	check(!chaosCountedActive(now - 1, now), "an end past: off (it expires by itself)");

	// who is left out
	check(chaosHiddenFromCounts(true, false), "a tester, switch off: left out");
	check(!chaosHiddenFromCounts(true, true), "a tester, switch on: counted");
	check(!chaosHiddenFromCounts(false, false), "a player, switch off: counted");
	check(!chaosHiddenFromCounts(false, true), "a player, switch on: counted");

	// the cache: read at most every 5 s, read again when the clock goes back
	int reads = 0;
	std::string text = std::to_string(now + 3600);
	auto reader = [&reads, &text]() {
		++reads;
		return text;
	};
	ChaosCountedSwitch sw;
	check(sw.on(now, reader) && reads == 1, "first ask reads the file: on");
	text = "";
	check(sw.on(now + 4, reader) && reads == 1, "within 5 s the cached end is used");
	check(!sw.on(now + 5, reader) && reads == 2, "after 5 s the file is read again: off (cleared)");
	text = std::to_string(now + 60);
	check(!sw.on(now + 6, reader) && reads == 2, "the cached off holds within 5 s");
	check(sw.on(now + 10, reader) && reads == 3, "turned on again without a restart");
	check(sw.on(now + 3, reader) && reads == 4, "a clock that goes back reads again");
	check(!sw.on(now + 60, reader) && reads == 5, "the end reached: off by itself");
	ChaosCountedSwitch never;
	check(!never.on(now, [] { return std::string(); }), "no file: off");

	// the engine counts, off and on
	FakePlayer ana{"Ana", false}, bia{"Bia", false}, t1{"Tester Abc", true}, t2{"Tester Bcd", true}, t3{"Tester Cde", true};
	Players players{{1, &ana}, {2, &bia}, {3, &t1}, {4, &t2}, {5, &t3}};

	Answers off = answer(players, false, "Tester Abc");
	check(off.statusOnline == 2, "off: the status protocol counts the 2 players");
	check(off.list.size() == 2, "off: the online list has the 2 players");
	check(!off.testerNamed, "off: a tester's name is offline");
	check(off.inPlayersOnline == 2, "off: only the players in players_online");
	check(off.recordCount == 2 && off.waitCount == 2, "off: record and waiting list count the 2 players");

	Answers on = answer(players, true, "Tester Abc");
	check(on.statusOnline == 5, "on: the status protocol counts all 5");
	check(on.list.size() == 5, "on: the online list has all 5");
	check(on.testerNamed, "on: a tester's name is online");
	check(on.inPlayersOnline == 5, "on: the testers too in players_online");
	check(on.recordCount == 2, "on: the players record still counts only the 2 players");
	check(on.waitCount == 2, "on: the waiting list still counts only the 2 players (a tester takes no place)");
	check(!chaosIsNewRecord(on.recordCount, 2), "on: 100 testers never beat a record of 2");
	check(chaosIsNewRecord(on.recordCount, 1), "on: the players alone still beat a record of 1");

	Players onlyTesters{{3, &t1}, {4, &t2}};
	check(answer(onlyTesters, true, "").statusOnline == 2, "on, only testers: 2 online");
	check(answer(onlyTesters, true, "").recordCount == 0, "on, only testers: the record sees 0");
	check(answer(onlyTesters, false, "").statusOnline == 0, "off, only testers: 0 online");

	// a null entry is skipped by both helpers
	Players withNull{{1, &ana}, {2, nullptr}, {3, &t1}};
	check(answer(withNull, true, "").list.size() == 2, "on: a null entry is skipped");

	if (failures != 0) {
		std::printf("%d failure(s)\n", failures);
		return 1;
	}
	std::printf("chaostesterscounted_test OK\n");
	return 0;
}
