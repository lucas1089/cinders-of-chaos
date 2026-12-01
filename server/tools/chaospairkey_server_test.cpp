// Vectors of the sprite pair key on the server (src-patch 0098, O827): src/chaospairkey.h (Crypto++) against the bytes of
// client/tools/encrypt_pair.py and the client's chaospairkey.h (client base patch 0223): the same proof, request and
// wrapped key. Throwaway keys only: none of them is a real key. The header is cut from the patch (ci.yml "Sprite pair
// key"), then:
//   g++ -std=c++17 -Wall -Wextra -I DIR server/tools/chaospairkey_server_test.cpp -lcryptopp -o DIR/t && DIR/t
#include "chaospairkey.h"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <unistd.h>

static int failures = 0;
#define CHECK(cond)                                                                                                   \
	do {                                                                                                              \
		if (!(cond)) {                                                                                                \
			std::printf("FAIL line %d: %s\n", __LINE__, #cond);                                                       \
			++failures;                                                                                               \
		}                                                                                                             \
	} while (0)

using namespace ChaosPairKey;

static std::string range(int from, int to)
{
	std::string s;
	for (int i = from; i < to; ++i) {
		s.push_back(static_cast<char>(i));
	}
	return s;
}

static std::string hex(const std::string& s)
{
	static const char* h = "0123456789abcdef";
	std::string out;
	for (unsigned char c : s) {
		out.push_back(h[c >> 4]);
		out.push_back(h[c & 15]);
	}
	return out;
}

static std::string unwrap(const std::string& guard, const std::string& xtea, const std::string& account, uint16_t pair,
                          const std::string& wrapped)
{
	if (wrapped.size() != WRAPPED_LEN) {
		return std::string();
	}
	const std::string k = wrapKey(guard, xtea, account, pair);
	std::string aad = "CPK1";
	putU16(aad, pair);
	std::string out;
	try {
		CryptoPP::GCM<CryptoPP::AES>::Decryption d;
		d.SetKeyWithIV(bytes(k), k.size(), bytes(wrapped), NONCE_LEN);
		CryptoPP::AuthenticatedDecryptionFilter f(d, new CryptoPP::StringSink(out),
		                                          CryptoPP::AuthenticatedDecryptionFilter::THROW_EXCEPTION, TAG_LEN);
		f.ChannelPut(CryptoPP::AAD_CHANNEL, bytes(aad), aad.size());
		f.ChannelMessageEnd(CryptoPP::AAD_CHANNEL);
		f.ChannelPut(CryptoPP::DEFAULT_CHANNEL, bytes(wrapped) + NONCE_LEN, KEY_LEN + TAG_LEN);
		f.ChannelMessageEnd(CryptoPP::DEFAULT_CHANNEL);
	} catch (const CryptoPP::Exception&) {
		return std::string();
	}
	return out;
}

int main()
{
	const std::string kp = range(0, 32);
	const std::string guard = range(0x40, 0x60);
	const std::string xtea = range(0x80, 0x90);

	// 1. the client's bytes: proof, request, wrapped key, fingerprint
	CHECK(hex(proof(guard, xtea, "tester", 31, 93)) == "27cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2");
	const std::string req = request(guard, xtea, "tester", 31, 93);
	CHECK(hex(req) == "040043504b315d0027cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2");
	const std::string wrapped = wrap(guard, xtea, "tester", 93, range(0xA0, 0xAC), kp);
	CHECK(hex(wrapped) == "a0a1a2a3a4a5a6a7a8a9aaabb9b5786e537e8edf844a583dec46c8144815eee8fee2c5f91c34b30161551b2927"
	                      "8120b43b9a146f02142ad92eb07ac3");
	CHECK(unwrap(guard, xtea, "tester", 93, wrapped) == kp);
	CHECK(unwrap(guard, xtea, "tester", 94, wrapped).empty());
	CHECK(fingerprint(kp) == "a758746919ebbced");
	// the XTEA key as the login reads it (four u32) gives the bytes the client sent
	CHECK(xteaBytes(0x83828180u, 0x87868584u, 0x8b8a8988u, 0x8f8e8d8cu) == xtea);

	// 2. the request in the rest of the RSA block: after the stay-logged byte, right after the token, absent
	{
		std::string block = std::string(1, '\1') + req + std::string(20, '\x5a');
		Request r = parseRequest(reinterpret_cast<const uint8_t*>(block.data()), block.size());
		CHECK(r.present && r.pair == 93 && r.proof == req.substr(8));
		r = parseRequest(reinterpret_cast<const uint8_t*>(req.data()), req.size());
		CHECK(r.present && r.pair == 93);
		const std::string padding(85, '\x33');
		CHECK(!parseRequest(reinterpret_cast<const uint8_t*>(padding.data()), padding.size()).present);
		CHECK(!parseRequest(reinterpret_cast<const uint8_t*>(req.data()), req.size() - 1).present);
	}

	// 3. the answer: a key file in a temporary folder; refused, no key, ok; the wrapped key opens with the client's maths
	char tmpl[] = "/tmp/chaospairkeyXXXXXX";
	const char* dir = mkdtemp(tmpl);
	CHECK(dir != nullptr);
	const std::string keyDir = dir ? dir : "";
	{
		std::ofstream(keyDir + "/93") << hex(kp) << "\n";
		const std::string raw = range(0x20, 0x40);
		std::ofstream(keyDir + "/7", std::ios::binary) << raw;
		std::ofstream(keyDir + "/8") << "not a key";
		CHECK(readKey(keyDir, 93) == kp);
		CHECK(readKey(keyDir, 7) == raw);
		CHECK(readKey(keyDir, 8).empty());
		CHECK(readKey(keyDir, 9).empty());
		CHECK(readKey("", 93).empty());

		const std::vector<std::string> keys = {range(1, 33), guard};
		Request r = parseRequest(reinterpret_cast<const uint8_t*>(req.data()), req.size());
		uint8_t status = 9;
		std::string a = answer(keys, keyDir, xtea, "tester", 31, r, true, status);
		CHECK(status == Ok && a.size() == 3 + WRAPPED_LEN);
		CHECK(static_cast<uint8_t>(a[0]) == 93 && a[1] == 0 && a[2] == 0);
		CHECK(unwrap(guard, xtea, "tester", 93, a.substr(3)) == kp);
		// a new nonce every login
		const std::string b = answer(keys, keyDir, xtea, "tester", 31, r, true, status);
		CHECK(b.substr(3, NONCE_LEN) != a.substr(3, NONCE_LEN));
		// the guard gate failed (another client from a staff IP, a stock client id): refused, no key
		a = answer(keys, keyDir, xtea, "tester", 31, r, false, status);
		CHECK(status == Refused && a.size() == 3 + WRAPPED_LEN && a.substr(3) == std::string(WRAPPED_LEN, '\0'));
		// a proof of another account, build or session, or with no configured key: refused
		CHECK((answer(keys, keyDir, xtea, "tester2", 31, r, true, status), status == Refused));
		CHECK((answer(keys, keyDir, xtea, "tester", 32, r, true, status), status == Refused));
		CHECK((answer(keys, keyDir, range(0x81, 0x91), "tester", 31, r, true, status), status == Refused));
		CHECK((answer({}, keyDir, xtea, "tester", 31, r, true, status), status == Refused));
		// a pair with no key on this server
		const std::string req94 = request(guard, xtea, "tester", 31, 94);
		r = parseRequest(reinterpret_cast<const uint8_t*>(req94.data()), req94.size());
		a = answer(keys, keyDir, xtea, "tester", 31, r, true, status);
		CHECK(status == NoKey && static_cast<uint8_t>(a[0]) == 94);
		std::filesystem::remove_all(keyDir);
	}

	if (failures) {
		std::printf("%d failure(s)\n", failures);
		return 1;
	}
	std::printf("chaospairkey (server): all checks passed\n");
	return 0;
}
