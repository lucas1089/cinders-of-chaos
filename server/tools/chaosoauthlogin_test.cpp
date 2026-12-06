// The game login with a website token (src-patch 0099, O903): src/chaosoauthlogin.h. The token's form, the SHA-256
// the website stores (the same vector as website/tests/chaos_oauth_test.php), the constant-time compare, which row may
// open the account login and the game entry, and the SQL. The header is cut from the patch (ci.yml "Social login
// token"), then:
//   g++ -std=c++17 -Wall -Wextra -I DIR server/tools/chaosoauthlogin_test.cpp -lcryptopp -o DIR/t && DIR/t
#include "chaosoauthlogin.h"

#include <cstdio>
#include <set>

static int failures = 0;
#define CHECK(cond)                                                                                                   \
	do {                                                                                                              \
		if (!(cond)) {                                                                                                \
			std::printf("FAIL line %d: %s\n", __LINE__, #cond);                                                       \
			++failures;                                                                                               \
		}                                                                                                             \
	} while (0)

using namespace ChaosOAuthLogin;

static std::string tokenBytes()
{
	static const char* hex = "0123456789abcdef";
	std::string t;
	for (int i = 0; i < 32; ++i) {
		t.push_back(hex[i >> 4]);
		t.push_back(hex[i & 15]);
	}
	return t; // 000102...1f
}

static Row row(uint64_t id, const std::string& hash, int64_t expires, int64_t used, int64_t until)
{
	Row r;
	r.id = id;
	r.hash = hash;
	r.expiresAt = expires;
	r.usedAt = used;
	r.gameUntil = until;
	return r;
}

int main()
{
	const std::string tok = tokenBytes();
	const std::string pass = std::string(MARKER) + tok;

	// the marker and the token's form
	CHECK(isMarked(pass));
	CHECK(!isMarked("hunter2"));
	CHECK(!isMarked("chaos-sso1"));
	CHECK(!isMarked(""));
	CHECK(tokenOf(pass) == tok);
	CHECK(tokenOf("hunter2").empty());
	CHECK(tokenOf(std::string(MARKER) + tok.substr(1)).empty());              // 63 digits
	CHECK(tokenOf(pass + "0").empty());                                       // 65 digits
	CHECK(tokenOf(std::string(MARKER) + "A" + tok.substr(1)).empty());        // upper case
	CHECK(tokenOf(std::string(MARKER) + "g" + tok.substr(1)).empty());        // not hex
	CHECK(tokenOf(std::string(MARKER) + " " + tok.substr(1)).empty());
	CHECK(tokenOf(std::string("CHAOS-SSO1:") + tok).empty());
	std::string withNul = pass;
	withNul[20] = '\0';
	CHECK(tokenOf(withNul).empty());

	// SHA-256 of the hex token, as PHP's hash('sha256', $token)
	CHECK(sha256Hex("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
	const std::string h = sha256Hex(tok);
	CHECK(h == "6c86c6aac5fb24bcf5d9939cb7d7d5645ce39418f449e03b262dd4fa14b4b92b");

	// constant-time compare
	CHECK(equalHex(h, h));
	std::string other = h;
	other[63] = other[63] == '0' ? '1' : '0';
	CHECK(!equalHex(h, other));
	other = h;
	other[0] = other[0] == '0' ? '1' : '0';
	CHECK(!equalHex(h, other));
	CHECK(!equalHex(h, h.substr(1)));
	CHECK(!equalHex("", ""));

	const int64_t now = 1800000000;
	// login stage: unused and not expired only
	CHECK(usable(Stage::Login, row(1, h, now + 30, 0, 0), now));
	CHECK(usable(Stage::Login, row(1, h, now, 0, 0), now));
	CHECK(!usable(Stage::Login, row(1, h, now - 1, 0, 0), now));          // expired
	CHECK(!usable(Stage::Login, row(1, h, now + 30, now - 5, now + 100), now)); // used once already
	// game stage: used, inside the window, whatever the first expiry said
	CHECK(usable(Stage::Game, row(1, h, now - 600, now - 500, now + 10), now));
	CHECK(!usable(Stage::Game, row(1, h, now + 30, 0, 0), now));          // never opened the account login
	CHECK(!usable(Stage::Game, row(1, h, now - 600, now - 500, now - 1), now)); // window passed

	// pick: the matching usable row; a wrong hash, an expired or a used row is no match
	std::vector<Row> rows = {row(9, other, now + 30, 0, 0), row(8, h, now - 5, 0, 0), row(7, h, now + 30, 0, 0)};
	CHECK(pick(Stage::Login, rows, h, now) == 2);
	CHECK(pick(Stage::Login, rows, other, now) == 0);
	CHECK(pick(Stage::Login, rows, sha256Hex("x"), now) == -1);
	CHECK(pick(Stage::Game, rows, h, now) == -1);
	rows[2].usedAt = now - 1;
	rows[2].gameUntil = now + GAME_WINDOW - 1;
	CHECK(pick(Stage::Login, rows, h, now) == -1); // single use
	CHECK(pick(Stage::Game, rows, h, now) == 2);
	CHECK(pick(Stage::Login, std::vector<Row>(), h, now) == -1);

	// the SQL: numbers only, the account's rows, the stage's filter, the claim only where used_at is still 0
	const std::string sl = selectSql(Stage::Login, 42, now);
	CHECK(sl.find("FROM `chaos_login_tokens` WHERE `account_id` = 42 AND `used_at` = 0 AND `expires_at` >= 1800000000") != std::string::npos);
	CHECK(sl.find("LIMIT 20") != std::string::npos);
	const std::string sg = selectSql(Stage::Game, 42, now);
	CHECK(sg.find("`used_at` > 0 AND `game_until` >= 1800000000") != std::string::npos);
	const std::string cl = claimSql(7, now, 123456789);
	CHECK(cl == "UPDATE `chaos_login_tokens` SET `used_at` = 1800000000, `game_until` = 1800001800, `claim` = 123456789 WHERE `id` = 7 AND `used_at` = 0");
	CHECK(claimCheckSql(7) == "SELECT `claim` FROM `chaos_login_tokens` WHERE `id` = 7");
	CHECK(refreshSql(7, now) == "UPDATE `chaos_login_tokens` SET `game_until` = 1800001800 WHERE `id` = 7 AND `used_at` > 0");
	CHECK(GAME_WINDOW == 1800);

	// claim numbers: never 0, fit a signed BIGINT, not repeated
	std::set<uint64_t> seen;
	for (int i = 0; i < 200; ++i) {
		const uint64_t c = newClaim();
		CHECK(c != 0);
		CHECK(c <= 0x7fffffffffffffffULL);
		seen.insert(c);
	}
	CHECK(seen.size() == 200);

	if (failures) {
		std::printf("chaosoauthlogin_test: %d failure(s)\n", failures);
		return 1;
	}
	std::printf("chaosoauthlogin_test: all checks passed\n");
	return 0;
}
