// Rules of private creatures (src-patch 0122, chaosviewers.h, O1354): who sees one, which guids changed, and where a thing of
// its tile lies for a client that does not hold it. No engine. Build and run: see ci.yml "Private creatures".
#include "chaosviewers.h"

#include <iostream>
#include <string>

static int fails = 0;
static void check(bool ok, const std::string& what)
{
	if (!ok) {
		++fails;
		std::cout << "FAIL " << what << std::endl;
	}
}

using namespace ChaosViewers;

// A tile as the server holds it: `first` ground and top items, then the creatures, then the other items. What the client
// counts at `index`, found by walking the tile; -1 behind its end.
static int walk(int first, const std::vector<bool>& seen, int down, int index)
{
	std::vector<int> client;
	int at = 0;
	for (int i = 0; i < first; ++i) {
		client.push_back(at++);
	}
	for (bool s : seen) {
		if (s) {
			client.push_back(at);
		}
		++at;
	}
	for (int i = 0; i < down; ++i) {
		client.push_back(at++);
	}
	return index < static_cast<int>(client.size()) ? client[index] : -1;
}

int main()
{
	// who sees it
	List list;
	check(sees(nullptr, 7, false), "no list: everybody sees the creature");
	check(!sees(&list, 7, false) && sees(&list, 7, true), "an empty list: only staff");
	check(list.assign({9, 7, 9, 8}) && list.all() == std::vector<uint32_t>({7, 8, 9}), "sorted, each once");
	check(sees(&list, 7, false) && !sees(&list, 6, false) && sees(&list, 6, true), "viewers and staff");

	// what the list refuses, and then keeps
	check(!list.assign({0, 5}) && list.all().size() == 3, "guid 0 is no player");
	std::vector<uint32_t> many;
	for (uint32_t i = 1; i <= MAX_VIEWERS; ++i) {
		many.push_back(i);
	}
	List full;
	check(full.assign(many), "a full list");
	many.push_back(1);
	check(full.assign(many), "a guid twice does not count twice");
	many.push_back(1000);
	check(!full.assign(many) && full.all().size() == MAX_VIEWERS, "a list too long changes nothing");

	// who gets a packet
	List next;
	check(next.assign({8, 9, 10}), "assign");
	check(changed(list, next) == std::vector<uint32_t>({7, 10}), "only who left and who came");
	check(changed(next, next).empty(), "the same list again: nobody");

	// every tile of up to 3 ground and top items, 5 creatures seen or not and 3 items: an index of the client that is no
	// creature's is the same thing on the server
	for (int first = 0; first <= 3; ++first) {
		for (int count = 0; count <= 5; ++count) {
			for (int bits = 0; bits < 1 << count; ++bits) {
				std::vector<bool> seen;
				int hidden = 0;
				for (int i = 0; i < count; ++i) {
					seen.push_back(bits >> i & 1);
					hidden += !seen.back();
				}
				for (int index = 0; index < first + count - hidden + 3; ++index) {
					const int server = serverIndex(index, first, count, hidden);
					const bool creature = index >= first && index < first + count - hidden;
					if (creature) { // the index of a creature stays inside the creatures: no item is taken for it
						check(server >= first && server < first + count, "a creature's index");
					} else {
						check(server == walk(first, seen, 3, index), "an item's index");
					}
					if (hidden == 0) {
						check(server == index, "nothing hidden: the index as it came");
					}
				}
			}
		}
	}

	std::cout << (fails ? "chaosviewers_test: failed" : "chaosviewers_test: OK") << std::endl;
	return fails ? 1 : 0;
}
