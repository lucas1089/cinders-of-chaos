// Vectors of the sprite pair key (client base patch 0223, O827): src/client/chaospairkey.h against the bytes of
// client/tools/encrypt_pair.py (the same inputs give the same file, proof and wrapped key; encrypt_pair_test.py holds
// the Python side to the same hex). Throwaway keys only: none of them is a real key. The header is cut from patch 0223
// and then patched by 0227 (O828: the key split at rest, the masked file key, the chunk wipes, the release id; the line
// in CLAUDE.md and ci.yml "Sprite pair key"), then:
//   g++ -std=c++17 -Wall -Wextra -I DIR client/tools/chaospairkey_test.cpp -lcrypto -pthread -o DIR/t && DIR/t
#include "chaospairkey.h"

#include <openssl/sha.h>

#include <atomic>
#include <cstdio>
#include <random>
#include <thread>

static int failures = 0;
#define CHECK(cond)                                                                                                   \
    do {                                                                                                              \
        if (!(cond)) {                                                                                                \
            std::printf("FAIL line %d: %s\n", __LINE__, #cond);                                                       \
            ++failures;                                                                                               \
        }                                                                                                             \
    } while (0)

using namespace chaospairkey;

static std::string range(int from, int to)
{
    std::string s;
    for (int i = from; i < to; ++i)
        s.push_back(static_cast<char>(i));
    return s;
}

static std::string sha256Hex(const std::string& data)
{
    unsigned char d[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(data.data()), data.size(), d);
    return toHex(std::string(reinterpret_cast<const char*>(d), sizeof(d)));
}

static std::shared_ptr<Reader> readerOf(const std::string& file)
{
    auto data = std::make_shared<std::string>(file);
    auto r = std::make_shared<Reader>(
        [data](uint64_t off, unsigned char* dst, size_t n) {
            if (off > data->size() || n > data->size() - off)
                return false;
            std::memcpy(dst, data->data() + off, n);
            return true;
        },
        file.size());
    return r;
}

int main()
{
    const std::string kp = range(0, 32);
    const std::string fileId = range(0x10, 0x20);
    std::string plain;
    for (int i = 0; i < 10000; ++i)
        plain.push_back(static_cast<char>((i * 7 + 3) & 0xFF));

    // 1. the file is the Python tool's, byte for byte
    std::string enc;
    CHECK(encrypt(kp, 93, 4096, fileId, false, plain, enc));
    CHECK(enc.size() == 10112);
    CHECK(enc.size() == encryptedSize(plain.size(), 4096));
    CHECK(toHex(enc.substr(0, HEADER_LEN)) ==
          "43485052010000005d000000001000001027000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8feb44a1ca90"
          "5c4d0000000000000000");
    CHECK(sha256Hex(enc) == "2b0c794619cdbf57ef8aa50b9c0ffbbc0aeb72e52b72fa34b125c5164514b280");
    CHECK(fingerprint(kp) == "a758746919ebbced");

    // 2. the reader: every range, across chunk borders, from a cache of four chunks
    {
        auto r = readerOf(enc);
        CHECK(r->open(kp));
        CHECK(r->plainSize() == plain.size());
        CHECK(r->header().pair == 93);
        std::mt19937 rng(827);
        for (int k = 0; k < 2000; ++k) {
            const uint64_t off = rng() % (plain.size() + 50);
            const size_t n = rng() % 9000;
            std::string got(n, '\0');
            const int64_t m = r->read(off, n ? &got[0] : nullptr, n);
            const size_t want = off >= plain.size() ? 0 : std::min<size_t>(n, plain.size() - off);
            CHECK(m == static_cast<int64_t>(want));
            if (m > 0)
                CHECK(got.compare(0, want, plain, off, want) == 0);
        }
        std::string all;
        CHECK(r->readAll(all) && all == plain);
        // several threads on one reader (the shard workers and the main thread)
        std::vector<std::thread> ts;
        std::atomic<int> bad{ 0 };
        for (int t = 0; t < 4; ++t)
            ts.emplace_back([&, t] {
                for (int k = 0; k < 500; ++k) {
                    const uint64_t off = (k * 997 + t * 131) % plain.size();
                    char b[64];
                    const int64_t m = r->read(off, b, sizeof(b));
                    if (m < 0 || std::memcmp(b, plain.data() + off, static_cast<size_t>(m)) != 0)
                        ++bad;
                }
            });
        for (auto& t : ts)
            t.join();
        CHECK(bad == 0);
        r->wipe();
        char b[4];
        CHECK(r->read(0, b, 4) == -1); // wiped: nothing more
    }

    // 3. refusals: wrong key, a flipped bit in a chunk, in the header, a cut file, swapped chunks
    {
        auto r = readerOf(enc);
        CHECK(!r->open(range(1, 33)));
        CHECK(r->error().find("wrong pair key") != std::string::npos);
    }
    {
        std::string bad = enc;
        bad[HEADER_LEN + 4096 + 16 + 10] ^= 1; // chunk 1
        auto r = readerOf(bad);
        CHECK(r->open(kp));
        char b[8];
        CHECK(r->read(0, b, 8) == 8);    // chunk 0 is fine
        CHECK(r->read(4100, b, 8) == -1); // chunk 1 is not
    }
    {
        std::string bad = enc;
        bad[60] = 1; // the release id of the header (base patch 0227): the header is in every chunk's additional data
        auto rid = readerOf(bad);
        CHECK(rid->open(kp));
        char b[8];
        CHECK(rid->read(0, b, 8) == -1); // so a changed release id does not decrypt
        bad = enc;
        bad[16] ^= 1; // the plaintext length
        CHECK(!readerOf(bad)->open(kp));
    }
    {
        CHECK(!readerOf(enc.substr(0, enc.size() - 1))->open(kp));
        std::string swapped = enc;
        const size_t a = HEADER_LEN, c = HEADER_LEN + 4096 + 16;
        swapped.replace(a, 4096 + 16, enc.substr(c, 4096 + 16));
        swapped.replace(c, 4096 + 16, enc.substr(a, 4096 + 16));
        auto r = readerOf(swapped);
        CHECK(r->open(kp));
        char b[8];
        CHECK(r->read(0, b, 8) == -1);
    }
    {
        // the last chunk flag: a file whose last chunk is dropped and the header length fixed up does not pass
        std::string other;
        CHECK(encrypt(kp, 93, 4096, fileId, false, plain.substr(0, 8192), other));
        std::string forged = enc.substr(0, HEADER_LEN + 2 * (4096 + 16));
        CHECK(forged.size() == other.size());
        auto r = readerOf(forged);
        CHECK(!r->open(kp)); // the header length is still 10000: size mismatch
    }
    CHECK(!encrypt(kp, 0, 4096, fileId, false, plain, enc));     // pair 0
    CHECK(!encrypt(kp, 93, 5000, fileId, false, plain, enc));    // not a power of two
    CHECK(!encrypt(kp, 93, 4096, fileId, false, "", enc));       // empty

    // 4. login: the proof, the request and the wrapped key are the Python tool's
    const std::string guard = range(0x40, 0x60);
    const std::string xtea = range(0x80, 0x90);
    CHECK(toHex(loginProof(guard, xtea, "tester", 31, 93)) ==
          "27cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2");
    CHECK(toHex(loginRequest(guard, xtea, "tester", 31, 93)) ==
          "040043504b315d0027cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2");
    const std::string wrapped = wrap(guard, xtea, "tester", 93, range(0xA0, 0xAC), kp);
    CHECK(toHex(wrapped) == "a0a1a2a3a4a5a6a7a8a9aaabb9b5786e537e8edf844a583dec46c8144815eee8fee2c5f91c34b30161551b2927"
                            "8120b43b9a146f02142ad92eb07ac3");
    CHECK(unwrap(guard, xtea, "tester", 93, wrapped) == kp);
    CHECK(unwrap(guard, xtea, "tester", 94, wrapped).empty());   // another pair
    CHECK(unwrap(guard, xtea, "tester2", 93, wrapped).empty());  // another account
    CHECK(unwrap(guard, range(0x81, 0x91), "tester", 93, wrapped).empty()); // another session (XTEA key)
    CHECK(unwrap(range(0x41, 0x61), xtea, "tester", 93, wrapped).empty()); // another build key
    std::string tampered = wrapped;
    tampered[20] ^= 1;
    CHECK(unwrap(guard, xtea, "tester", 93, tampered).empty());
    CHECK(unwrap(guard, xtea, "tester", 93, wrapped.substr(1)).empty());

    // 5. the key store: by pair, replaced, wiped
    {
        KeyStore& ks = KeyStore::instance();
        CHECK(!ks.has(93));
        CHECK(ks.set(93, kp));
        CHECK(ks.has(93) && ks.get(93) == kp);
        CHECK(!ks.set(0, kp) && !ks.set(94, "short"));
        for (uint32_t p = 100; p < 100 + KeyStore::SLOTS + 2; ++p)
            CHECK(ks.set(p, range(static_cast<int>(p % 100), static_cast<int>(p % 100) + 32)));
        CHECK(ks.get(100 + KeyStore::SLOTS + 1).size() == KEY_LEN);
        ks.wipeAll();
        CHECK(!ks.has(93) && ks.get(93).empty() && !ks.has(101));
        std::printf("key store page locked: %s (an unprivileged process may be refused; the key is still never on disk)\n",
                    ks.locked() ? "yes" : "no");
    }

    // 6. the release id (base patch 0227, O828): bytes 56..63 of the header, the same as encrypt_pair.py --release-id
    {
        std::string marked;
        CHECK(encrypt(kp, 93, 4096, fileId, false, plain, marked, 0x0000001E00000007ull));
        CHECK(toHex(marked.substr(0, HEADER_LEN)) ==
              "43485052010000005d000000001000001027000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8feb44a1ca90"
              "5c4d070000001e000000");
        CHECK(sha256Hex(marked) == "f10552921e409fb0fd9ab7eb52844af670eebf35286336946c6108bdc838dee7"); // encrypt_pair_test.py
        auto r = readerOf(marked);
        CHECK(r->open(kp));
        CHECK(r->header().releaseId == 0x0000001E00000007ull);
        std::string all;
        CHECK(r->readAll(all) && all == plain);
        CHECK(readerOf(enc)->open(kp)); // 0 = none: the files of before 0227 open as they did
    }

    // 7. nothing whole at rest (base patch 0227, O828): the store keeps two shares, a reader a mask and a masked key
    {
        KeyStore& ks = KeyStore::instance();
        CHECK(ks.set(93, kp));
        const std::string rest = ks.atRestForTest();
        CHECK(rest.size() >= 2 * KEY_LEN);
        CHECK(rest.find(kp) == std::string::npos);
        const std::string rest2 = (ks.set(93, kp), ks.atRestForTest());
        CHECK(rest2 != rest); // a new split at every set
        CHECK(rest2.find(kp) == std::string::npos);
        bool seen = false;
        CHECK(ks.withKey(93, [&](const unsigned char* k) { seen = std::memcmp(k, kp.data(), KEY_LEN) == 0; }));
        CHECK(seen);
        CHECK(!ks.withKey(4242, [&](const unsigned char*) {}));
        CHECK(ks.atRestForTest().find(kp) == std::string::npos); // the scratch slot is wiped after the call
        auto r = readerOf(enc);
        CHECK(r->open(kp));
        const std::string fileKey = hkdfSha256(kp, fileId, infoChunk(), KEY_LEN);
        char b[16];
        CHECK(r->read(5000, b, sizeof(b)) == sizeof(b));
        const std::string held = r->atRestForTest();
        CHECK(held.size() == 2 * KEY_LEN);
        CHECK(held.find(fileKey) == std::string::npos && held.find(kp) == std::string::npos);
        CHECK(ks.atRestForTest().find(fileKey) == std::string::npos); // the chunk's scratch slot is wiped too
        // the scratch slots: locked ones while they last, then a wiped buffer of its own
        {
            std::vector<std::unique_ptr<KeyScratch>> all;
            for (size_t i = 0; i < KeyStore::SCRATCH + 2; ++i)
                all.emplace_back(new KeyScratch());
            CHECK(all[0]->locked() == true);
            CHECK(all[KeyStore::SCRATCH + 1]->locked() == false);
        }
        ks.wipeAll();
    }

    // 8. decrypted chunks leave memory (base patch 0227, O828): at most four, a drop wipes them, reads go on after it
    {
        auto r = readerOf(enc);
        CHECK(r->open(kp));
        char b[32];
        for (uint64_t off = 0; off < plain.size(); off += 1000)
            CHECK(r->read(off, b, sizeof(b)) == sizeof(b));
        CHECK(r->cachedChunks() <= CACHE_SLOTS && r->cachedChunks() > 0);
        r->dropCache();
        CHECK(r->cachedChunks() == 0);
        CHECK(r->read(9000, b, 8) == 8 && std::memcmp(b, plain.data() + 9000, 8) == 0);
        CHECK(r->cachedChunks() == 1);
        CHECK(r->dropIdle(Reader::nowMillis()) == 0);                    // just read: kept
        CHECK(r->dropIdle(Reader::nowMillis() + Reader::IDLE_MS) == 1);  // idle: wiped
        CHECK(r->cachedChunks() == 0);
        std::string all;
        CHECK(r->readAll(all) && all == plain);
        CHECK(r->cachedChunks() == 0); // readAll (the dat) leaves no chunk behind
    }

    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("chaospairkey: all checks passed\n");
    return 0;
}
