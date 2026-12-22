// Test of the pure rules of a missile whose art stands off its line (engine src-patch 0107, chaosmissileart.h). ci.yml cuts the
// header out of the patch and runs this. The packets of the real engine functions: missile_art_patch_test.py with SRC_TREE.
// g++ -std=c++17 -Wall -Wextra -I DIR server/tools/chaosmissileart_test.cpp -o t && ./t
#include "chaosmissileart.h"

#include <cstdio>
#include <initializer_list>

using namespace ChaosMissileArt;

static int checks = 0;
static int fails = 0;

static void check(bool ok, const char* what)
{
	++checks;
	if (!ok) {
		++fails;
		std::printf("FAIL: %s\n", what);
	}
}

static bool same(const Line& a, const Line& b)
{
	return a.fromX == b.fromX && a.fromY == b.fromY && a.toX == b.toX && a.toY == b.toY;
}

int main()
{
	const Art one = make(1, 1, 36);
	check(one.dx == 1 && one.dy == 1 && one.fallback == 36, "a row of the table");
	check(make(0, 0, 0).fallback == 0 && make(1, 1, -1).fallback == 0 && make(1, 1, 256).fallback == 0, "a fallback is 1..255");
	check(make(9, 1, 4).dx == 0 && make(9, 1, 4).dy == 0 && make(1, -9, 4).dx == 0, "an offset past 8 tiles is none");
	check(make(-8, 8, 4).dx == -8 && make(-8, 8, 4).dy == 8, "8 tiles is the last one");
	check(make(INT64_MAX, INT64_MIN, INT64_MAX).dx == 0, "no overflow of a script number");

	// every heading, next to the caster and far: the drawing client gets both ends moved, the other one none
	for (int x = -1; x <= 1; ++x) {
		for (int y = -1; y <= 1; ++y) {
			for (int far : {1, 7}) {
				const Line line = {1000, 1000, static_cast<uint16_t>(1000 + x * far), static_cast<uint16_t>(1000 + y * far)};
				const Line moved = place(line, one, true);
				check(moved.fromX == line.fromX + 1 && moved.fromY == line.fromY + 1 && moved.toX == line.toX + 1 && moved.toY == line.toY + 1,
				      "both ends move");
				check(moved.toX - moved.fromX == line.toX - line.fromX && moved.toY - moved.fromY == line.toY - line.fromY, "the heading stays");
				check(same(place(line, one, false), line), "the fallback keeps the plain line");
				check(same(place(line, Art(), true), line), "no offset, no move");
			}
		}
	}

	// the edges of the map: both ends or none
	check(same(place({65533, 65533, 65530, 65530}, one, true), {65534, 65534, 65531, 65531}), "65534 is the last position");
	check(same(place({65534, 10, 65530, 10}, one, true), {65534, 10, 65530, 10}), "from past the edge: neither moves");
	check(same(place({65530, 10, 65534, 10}, one, true), {65530, 10, 65534, 10}), "to past the edge, x");
	check(same(place({10, 65530, 10, 65534}, one, true), {10, 65530, 10, 65534}), "to past the edge, y");
	check(same(place({65535, 65535, 65535, 65535}, one, true), {65535, 65535, 65535, 65535}), "never wraps round to 0");
	const Art back = make(-1, -1, 0);
	check(same(place({0, 5, 5, 5}, back, true), {0, 5, 5, 5}) && same(place({5, 5, 5, 0}, back, true), {5, 5, 5, 0}), "nor below 0");
	check(same(place({1, 1, 5, 5}, back, true), {0, 0, 4, 4}), "0 is on the map");

	std::printf("chaosmissileart_test: %d checks, %d failed\n", checks, fails);
	return fails ? 1 : 0;
}
