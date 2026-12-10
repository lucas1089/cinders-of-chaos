// Vectors of the sprite pair key (client base patch 0223, O827): src/client/chaospairkey.h against the bytes of
// client/tools/encrypt_pair.py (the same inputs give the same file, proof and wrapped key; encrypt_pair_test.py holds
// the Python side to the same hex). Throwaway keys only: none of them is a real key. The header is cut from patch 0223
// and then patched by 0227 (O828: the key split at rest, the masked file key, the chunk wipes, the release id) and 0248
// (O961: format 2, zlib chunks and a chunk table; the line in CLAUDE.md and ci.yml "Sprite pair key"), then:
//   g++ -std=c++17 -Wall -Wextra -I DIR client/tools/chaospairkey_test.cpp -lcrypto -lz -pthread -o DIR/t && DIR/t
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

// encrypt_pair.py encrypt --format 2 of the section 9 plaintext (key 00..1f, pair 93, chunk 4096, file id 10..1f,
// release id build 30 run 7): encrypt_pair_test.py V2_VECTOR, the same hex
static const char* V2_VECTOR =
    "43485052020000005d000000001000002c21000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8feb44a1ca905c4d"
    "070000001e0000003b010080dd0100802c01000083a9d5e521fd176d5fd9b859f1ab9e757cdae8cbd8dc87892e1f96aa1ba19aa29b093ea4"
    "2f06cdd450e270de3463d2d0a9e0cf05945ebe937b87ee4b7c80621974137abe56007b9dad564a9d93be26b7963c8fdfb62b4fb6bba55241"
    "00ff2aa178f76587a2698bf3f24bdd1eb909753995c445989e113a3ef5a71f4f74fca6eb31c0e20d88bf24a682d6efe136cfccdc5c060f06"
    "ae16dca4e00b68be66271dd930f94e035f735551626eb8fc5d2f0defd4efd0f1d56839b6257ea71dfc6b3901da64c776cb08a423f3548282"
    "a0504bc83c41f3868a73a9a182fbfa6b1dfa7d80016a96be126ecf9033f66e380e168eda5af2f92dd08d9e98c13b2db4ae243a0df962c9de"
    "1c7a4210c255cead9053c5cc832b13c74c1a8c59d5e6099d30211d5bd7cfe487a4aa13a9b0d92ab8eeba4a1d22effc170092d32346ff8bb8"
    "7f84c05d4b93ab7a8e0cf9ff3a8a3f762ca585ea4ffe7a1ac4f31087ebdfa07288e811f4915303c8d4223f88698c6d6dbcc842306fe32b26"
    "4919aaf5838ad504b394d95279d1af383003ac689bf7376b790d52e1e4c290ad3ef14e86c8b63c80221dc2769b6dc87234c4fdb369052e7d"
    "8b0b69dc613c88375f26ec6297b2dc139f45f0ab112b2d930957c8af03a4a75a9356b5824af3157b2551d6948ff8ea6baf647678bd83cb15"
    "f60df8343f8b180186baddae6996fa833bf2ffc62ac2ec910b56b8b065b4e7c76ccf28b37aefee5bf23064e732b0538332d636b90ed1f354"
    "f8174c922cb2bfb62ead6e88fb1f0caa9bfea7e36ad68542c2a4b955379df574b00de5a53f166839fc1cc00619eb14156ea5e0512da4c3e0"
    "99cf953dc1bef5dfdd35c60574820352bb0f3d8ca33a9f46b031d363d6edbeb08bc21c9b56c240d874df67ab1b5d060d224917b14380c6cc"
    "2a4c3a391d519bc0e21befc22197b24937b21f7eb0531b07585a251b50be11dd61f9d2972223802fc03184fad8c40a2866b9202782b24577"
    "047740eefb1c897e874079efb7b82dafc26979407df0d68d501359677aa0b1460c0112c52fad5ce283933c664facdf13b71247f8c80989d5"
    "1c6773a3e85203b24d63cf81696013dcb02e489ffc5a6a6049dd775f4d41b9962e821bae3f2d74e50dfaad6fe896be91546119b1b15f9217"
    "30161cadb5ae436a1cf554c8fee5fe13ad22a525103175cf308a5bf52a55402fa45d0c2a10a7d9222ce97e7e35ecb3c5c0038b26b2051bf7"
    "a939479e19f413e84e0225f374f9e567a7b4a8a7c6adade0455d6acf3e84f1d7dec950702f9a4680f9dc7c6724d0ac4289a82dad6b560672"
    "1d3887dc1dc0592a0a081fa05f4c751e329b37b3d36acacc6be836e117914a124ea4413030b7b38b14dc51ea3fee361705028a511d180374"
    "057d6dc6efd1965897d593838f3efce59338e7321d53b7b8f8d8e6afa2f15b52d204557d4b1f41d6f3f8f78fe3e54f674fdcd3d3c61fb5da"
    "570fa49c1f0243e365ddc8258d78e01a770c7cb99efcfa7efb5c616bea4293d2aec9837aee46326da2413386cf6ec9d0210e050203ad1446"
    "6c749481c57ec3884d1aa11efe0f53024f73c5d48e1bd2f6eb12904aea26034ce20254c011e9bb46410bfec25958a4b0d8f48119eea34fc6";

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

    // 9. format 2 (base patch 0248, O961): zlib chunks under the same AES-GCM, a chunk table with its own tag. The
    //    vector is encrypt_pair.py's file (encrypt_pair_test.py V2_VECTOR); the Reader opens it and every range reads
    {
        std::string v2plain;
        for (int i = 0; i < 4096; ++i)
            v2plain.push_back(static_cast<char>((i * 7 + 3) & 0xFF));
        for (int i = 0; i < 4096; ++i)
            v2plain.push_back(static_cast<char>(i % 5 == 0 ? (i / 5) & 0xFF : 0));
        uint32_t x = 961;
        for (int i = 0; i < 300; ++i) {
            x = x * 1103515245u + 12345u;
            v2plain.push_back(static_cast<char>(x >> 24));
        }
        CHECK(sha256Hex(v2plain) == "7bfbc34b3312bfe621633607776ffdb79caeb66c74a023581e7aa14820aa3b4e");
        std::string vec;
        CHECK(fromHex(V2_VECTOR, vec));
        CHECK(vec.size() == 1232);
        const size_t body = HEADER_LEN + 3 * 4 + TAG_LEN;
        {
            auto r = readerOf(vec);
            CHECK(r->open(kp));
            CHECK(r->header().version == VERSION_2 && r->header().pair == 93);
            CHECK(r->header().releaseId == 0x0000001E00000007ull); // the release id of 0227 stays
            CHECK(r->storedSize() == 0x13B + 0x1DD + 0x12C);       // two deflated chunks and a raw tail
            CHECK(r->plainSize() == v2plain.size());
            std::mt19937 rng(961);
            for (int k = 0; k < 2000; ++k) {
                const uint64_t off = rng() % (v2plain.size() + 50);
                const size_t n = rng() % 9000;
                std::string got(n, '\0');
                const int64_t m = r->read(off, n ? &got[0] : nullptr, n);
                const size_t want = off >= v2plain.size() ? 0 : std::min<size_t>(n, v2plain.size() - off);
                CHECK(m == static_cast<int64_t>(want));
                if (m > 0)
                    CHECK(got.compare(0, want, v2plain, off, want) == 0);
            }
            std::string all;
            CHECK(r->readAll(all) && all == v2plain);
            CHECK(r->cachedChunks() == 0);
        }
        // this zlib against the Python tool's: the same file when it deflates the two chunks to the same bytes
        {
            std::string made;
            CHECK(encryptV2(kp, 93, 4096, fileId, false, v2plain, made, 0x0000001E00000007ull));
            CHECK(made.substr(0, HEADER_LEN) == vec.substr(0, HEADER_LEN));
            std::printf("format 2 vector: this zlib (%s) writes %s file as encrypt_pair.py\n", zlibVersion(),
                        made == vec ? "the same" : "another (deflate differs; it still opens)");
            auto r = readerOf(made);
            std::string all;
            CHECK(r->open(kp) && r->readAll(all) && all == v2plain);
        }
        // refusals: a wrong key; a byte of a chunk; the table, a deflated flag, the table tag, the release id; a cut,
        // padded or table-cut file; two lengths moved between entries (same total size)
        {
            auto r = readerOf(vec);
            CHECK(!r->open(range(1, 33)));
            CHECK(r->error().find("wrong pair key") != std::string::npos);
        }
        {
            std::string bad = vec;
            bad[body + 0x13B + TAG_LEN + 3] ^= 1; // chunk 1
            auto r = readerOf(bad);
            CHECK(r->open(kp));
            char b[8];
            CHECK(r->read(0, b, 8) == 8);
            CHECK(r->read(4100, b, 8) == -1);
            CHECK(r->read(8200, b, 8) == 8); // chunk 2 (raw) is fine
        }
        for (const size_t at : { size_t(HEADER_LEN), size_t(HEADER_LEN + 3), size_t(HEADER_LEN + 12 + 2), size_t(60) }) {
            std::string bad = vec;
            bad[at] ^= at == HEADER_LEN + 3 ? 0x80 : 1;
            auto r = readerOf(bad);
            CHECK(!r->open(kp));
            CHECK(r->error().find("table") != std::string::npos);
        }
        CHECK(!readerOf(vec.substr(0, vec.size() - 1))->open(kp));
        CHECK(!readerOf(vec + std::string(1, '\0'))->open(kp));
        CHECK(!readerOf(vec.substr(0, 80))->open(kp));
        {
            std::string moved = vec;
            const uint32_t e0 = 0x8000013C, e1 = 0x800001DC;
            for (int k = 0; k < 4; ++k) {
                moved[HEADER_LEN + k] = static_cast<char>((e0 >> (8 * k)) & 0xFF);
                moved[HEADER_LEN + 4 + k] = static_cast<char>((e1 >> (8 * k)) & 0xFF);
            }
            CHECK(!readerOf(moved)->open(kp));
        }
        // entries the Reader refuses under a good tag, and a chunk that inflates short (made here with the key, as a
        // forger who holds it could)
        const std::string fileKey = hkdfSha256(kp, fileId, infoChunk(), KEY_LEN);
        auto withTable = [&](const std::string& header, const std::vector<uint32_t>& entries, const std::string& rest) {
            std::string table;
            for (uint32_t e : entries)
                putU32(table, e);
            unsigned char tag[TAG_LEN];
            CHECK(gcm(true, fileKey, chunkNonce(TABLE_NONCE_INDEX), header + table, nullptr, 0, nullptr, tag));
            return header + table + std::string(reinterpret_cast<const char*>(tag), TAG_LEN) + rest;
        };
        const std::string head = vec.substr(0, HEADER_LEN);
        for (const auto& entries : { std::vector<uint32_t>{ 0x8000013B, 0x800001DD, 0x12D },
                                     std::vector<uint32_t>{ 0x80001000, 0x800001DD, 0x12C },
                                     std::vector<uint32_t>{ 0x80000000, 0x800001DD, 0x12C } }) {
            auto r = readerOf(withTable(head, entries, vec.substr(body)));
            CHECK(!r->open(kp));
            CHECK(r->error().find("entry") != std::string::npos);
        }
        {
            std::string one = head;
            for (int k = 0; k < 8; ++k)
                one[16 + k] = static_cast<char>(k == 0 ? 200 : 0); // plaintext 200 bytes: one chunk
            uLongf packedLen = compressBound(100);
            std::string packed(packedLen, '\0');
            const std::string hundred(100, '\0');
            CHECK(compress2(reinterpret_cast<Bytef*>(&packed[0]), &packedLen,
                            reinterpret_cast<const Bytef*>(hundred.data()), 100, ZLIB_LEVEL) == Z_OK);
            packed.resize(packedLen);
            const uint32_t entry = static_cast<uint32_t>(packedLen) | ENTRY_DEFLATED;
            std::string ct(packed.size(), '\0');
            unsigned char tag[TAG_LEN];
            CHECK(gcm(true, fileKey, chunkNonce(0), chunkAad(one, 0, true, entry),
                      reinterpret_cast<const unsigned char*>(packed.data()), packed.size(),
                      reinterpret_cast<unsigned char*>(&ct[0]), tag));
            auto r = readerOf(withTable(one, { entry }, ct + std::string(reinterpret_cast<const char*>(tag), TAG_LEN)));
            CHECK(r->open(kp));
            char b[8];
            CHECK(r->read(0, b, 8) == -1);
            CHECK(r->error().find("inflate") != std::string::npos);
        }
        // two chunks of one length swapped: each one's nonce and additional data name its index
        {
            std::string same(8192, '\0'), enc2;
            CHECK(encryptV2(kp, 5, 4096, fileId, false, same, enc2));
            const size_t a0 = HEADER_LEN + 8 + TAG_LEN;
            const size_t ln = (enc2.size() - a0) / 2;
            std::string swapped = enc2.substr(0, a0) + enc2.substr(a0 + ln, ln) + enc2.substr(a0, ln);
            auto r = readerOf(swapped);
            CHECK(r->open(kp));
            char b[8];
            CHECK(r->read(0, b, 8) == -1);
        }
        // round trips of this side's encryptV2 over sizes and content, random reads, two threads, a size bound
        std::mt19937 rng(9610);
        for (const size_t n : { size_t(1), size_t(100), size_t(4095), size_t(4096), size_t(4097), size_t(3 * 4096 + 5) }) {
            for (int kind = 0; kind < 3; ++kind) {
                std::string data(n, '\0');
                for (size_t i = 0; i < n; ++i)
                    data[i] = kind == 0 ? static_cast<char>(rng()) : kind == 1 ? '\0'
                                                                   : static_cast<char>(rng() % 5 == 0 ? (rng() % 4) * 60 : 0);
                std::string e;
                CHECK(encryptV2(kp, 5, 4096, fileId, true, data, e));
                CHECK(e.size() <= encryptedSize(n, 4096) + 4 * chunkCount(n, 4096) + TAG_LEN);
                if (kind == 1 && n >= 4096)
                    CHECK(e.size() < encryptedSize(n, 4096) / 4);
                auto r = readerOf(e);
                CHECK(r->open(kp));
                for (int k = 0; k < 50; ++k) {
                    const uint64_t off = rng() % n;
                    const size_t m = 1 + rng() % 9000;
                    std::string got(m, '\0');
                    const int64_t g = r->read(off, &got[0], m);
                    const size_t want = std::min<size_t>(m, n - off);
                    CHECK(g == static_cast<int64_t>(want) && got.compare(0, want, data, off, want) == 0);
                }
                std::atomic<int> bad{ 0 };
                std::vector<std::thread> ts;
                for (int t = 0; t < 2; ++t)
                    ts.emplace_back([&, t] {
                        for (int k = 0; k < 200; ++k) {
                            const uint64_t off = (k * 997 + t * 131) % n;
                            char b[64];
                            const int64_t m = r->read(off, b, sizeof(b));
                            if (m < 0 || std::memcmp(b, data.data() + off, static_cast<size_t>(m)) != 0)
                                ++bad;
                        }
                    });
                for (auto& t : ts)
                    t.join();
                CHECK(bad == 0);
                CHECK(r->atRestForTest().find(fileKey) == std::string::npos); // still masked at rest
                r->dropCache();
                CHECK(r->cachedChunks() == 0);
            }
        }
        // version 1 still opens; a header of version 3 does not
        CHECK(readerOf(enc)->open(kp));
        std::string v3 = vec;
        v3[4] = 3;
        CHECK(!readerOf(v3)->open(kp));
        Header hv;
        CHECK(!parseHeader(reinterpret_cast<const unsigned char*>(v3.data()), hv));
    }

    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("chaospairkey: all checks passed\n");
    return 0;
}
