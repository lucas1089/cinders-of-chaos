// chaoslogintail.h (server src-patch 0109, client base patch 0270; O1112): size rules, marker, XTEA, round trips.
// g++ -std=c++17 -Wall -Wextra -I DIR server/tools/chaoslogintail_test.cpp -o t && ./t   (ci.yml cuts the header out of the patch)
#include "chaoslogintail.h"

#include <cstdio>
#include <vector>

namespace T = ChaosLoginTail;

static int fails = 0;
static void check(bool ok, const char* what)
{
	if (!ok) {
		++fails;
		std::printf("FAIL %s\n", what);
	}
}

static std::string session(size_t account, size_t password)
{
	return std::string(account, 'a') + "\n" + std::string(password, 'p') + "\n\n59000000";
}

int main()
{
	// what fits: account + password + character of at most 55 bytes with no authenticator token (seen on a real server)
	check(T::BLOCK_OVERHEAD == 62, "the fixed bytes of the block");
	check(T::fitsBlock(session(12, 23).size(), 20, 128), "55 bytes fit");
	check(!T::fitsBlock(session(12, 24).size(), 20, 128), "56 bytes do not");
	check(!T::fitsBlock(session(12, 75).size(), 3, 128), "the one-time token never fits");
	// the marker always fits, with the 4 bytes of the "W" block of src-patch 0094 and the longest character name
	check(T::fitsBlock(T::marker(T::MAX_PLAIN).size(), 29 + 4, 128), "the marker fits");

	for (size_t n = 1; n <= T::MAX_PLAIN; ++n) {
		check(T::announced(T::marker(n)) == n, "marker round trip");
	}
	check(T::announced(T::marker(0)) == 0 && T::announced(T::marker(257)) == 0, "sizes out of range");
	for (const char* bad : {"", "chaos-tail1:", "chaos-tail1:0", "chaos-tail1:01", "chaos-tail1:-1", "chaos-tail1: 9", "chaos-tail1:9 ",
	                        "chaos-tail1:9\n", "chaos-tail1:1000", "chaos-tail1:99999999999999999999", "chaos-tail2:9", "Chaos-tail1:9",
	                        " chaos-tail1:9", "account\npassword\n\n59000000", "chaos-tail1:9\np\n\n1"}) {
		check(T::announced(bad) == 0, bad);
	}
	check(T::announced(std::string("chaos-tail1:9\0", 14)) == 0, "a zero byte after the size");

	check(T::cipherSize(1) == 8 && T::cipherSize(8) == 8 && T::cipherSize(9) == 16 && T::cipherSize(256) == 256, "whole blocks");
	check(T::tailFits(140, 148, 8) && !T::tailFits(140, 147, 8) && !T::tailFits(140, 148, 9), "the tail inside the packet");
	check(!T::tailFits(149, 148, 1) && !T::tailFits(140, 1000, 0) && !T::tailFits(140, 1000, 257), "wrong offsets and sizes");

	// a known answer of XTEA (32 rounds) with little endian words, so both sides stay the cipher of the packets
	const uint32_t key[4] = {0x03020100, 0x07060504, 0x0b0a0908, 0x0f0e0d0c};
	const std::string known = T::seal("ABCDEFGH", key);
	const unsigned char want[8] = {0xca, 0xe7, 0x69, 0x7e, 0x00, 0x6e, 0xe9, 0x21};
	check(known.size() == 8 && std::memcmp(known.data(), want, 8) == 0, "XTEA known answer");

	for (size_t n = 1; n <= T::MAX_PLAIN; ++n) {
		std::string plain(n, ' ');
		for (size_t i = 0; i < n; ++i) {
			plain[i] = static_cast<char>((i * 37 + n) & 0xFF);
		}
		const std::string cipher = T::seal(plain, key);
		// an exact heap copy, so the sanitizer build sees a read past the end
		const std::vector<char> wire(cipher.begin(), cipher.end());
		check(wire.size() == T::cipherSize(n) && T::open(wire.data(), n, key) == plain, "round trip");
		check(n < 8 || cipher.find(plain.substr(0, 8)) == std::string::npos, "nothing in clear");
	}
	const std::string plain = session(12, 75);
	const std::string cipher = T::seal(plain, key);
	const uint32_t other[4] = {1, 2, 3, 4};
	check(T::open(cipher.data(), plain.size(), other) != plain, "another key opens nothing");
	check(T::open(T::seal("abcdefghijk", key).data(), 9, key).empty(), "bytes after the announced size are refused");
	check(T::seal("", key).empty() && T::seal(std::string(257, 'x'), key).empty(), "no tail of a wrong size");
	check(T::open(nullptr, 8, key).empty() && T::open(cipher.data(), 0, key).empty(), "nothing to open");

	if (fails == 0) {
		std::printf("chaoslogintail: all checks passed\n");
	}
	return fails == 0 ? 0 : 1;
}
