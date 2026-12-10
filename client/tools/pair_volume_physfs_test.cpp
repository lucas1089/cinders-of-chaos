// The encrypted sprite pair inside the volumes beside the client pack (O904): the pair files of encrypt_pair.py (O827,
// CHPR, 64 KB AES-256-GCM chunks) stored in the chaos_things_NN.pack volumes of pack_client.py build --split-things
// (O901), mounted from disk in the system PhysFS the way base patch 0240 does, and read through the engine's Reader
// (src/client/chaospairkey.h of 0223 with 0227 and 0248 applied) over a PhysFS handle, with the same seek and read
// callback as chaospairglue::open. Checks: every pair file comes from a volume on disk and opens with the throwaway key
// of the sample, a whole read in odd-sized steps and random reads equal the plain bytes, a wrong key is refused, two
// threads share a Reader (the sprite shard workers of 0048), and the resident memory does not grow with the bytes read
// (the volumes stay on disk; a Reader keeps four 64 KB chunks). Prints the decrypt speed per 64 KB chunk.
// O961 (base patch 0248): the sample is format 2 by default (zlib chunks, mixed random and sprite-like bytes, so raw
// and deflated chunks are both read); --pair-sample DIR MB 1 writes the O827 format 1 files. DIR/format.txt names it.
// Built in CI (ci.yml "Encrypted sprite pair in the volumes"):
//   d=$(mktemp -d); python3 -I client/tools/pack_client_test.py --pair-sample "$d/s"
//   cut src/client/chaospairkey.h out of 0223 and apply 0227 and 0248 to it, cut chaosthings.h out of 0240 (into $d)
//   g++ -std=c++17 -O2 -I "$d" client/tools/pair_volume_physfs_test.cpp -lphysfs -lcrypto -lz -pthread -o "$d/t"
//   "$d/t" "$d/s"
// Under ASan the allocator's quarantine grows the process, so the sanitizer build passes --no-rss (and
// ASAN_OPTIONS=detect_leaks=0: PhysFS 3.0.2 itself leaks 128 bytes in PHYSFS_mountMemory).
#include "chaospairkey.h"
#include "chaosthings.h"

#include <physfs.h>
#include <sys/resource.h>

#include <atomic>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <random>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;

static int failures = 0;

static void check(bool ok, const std::string& what)
{
    if (!ok) {
        std::printf("FAIL: %s\n", what.c_str());
        ++failures;
    }
}

static std::string readDisk(const fs::path& p)
{
    std::ifstream in(p, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

static bool readAt(std::ifstream& in, uint64_t offset, std::string& out, size_t n)
{
    out.assign(n, '\0');
    in.clear();
    in.seekg(static_cast<std::streamoff>(offset));
    in.read(&out[0], static_cast<std::streamsize>(n));
    out.resize(static_cast<size_t>(in.gcount()));
    return true;
}

static long maxRssKb()
{
    struct rusage u {};
    getrusage(RUSAGE_SELF, &u);
    return u.ru_maxrss; // kilobytes on Linux
}

struct Handle
{
    PHYSFS_File* file = nullptr;
    ~Handle()
    {
        if (file)
            PHYSFS_close(file);
    }
};

// chaospairglue::open (base patch 0223): one PhysFS handle per Reader, a seek and a read per chunk
static std::shared_ptr<chaospairkey::Reader> openPair(const std::string& path, const std::string& key, std::string& error)
{
    auto handle = std::make_shared<Handle>();
    handle->file = PHYSFS_openRead(path.c_str());
    if (!handle->file) {
        error = "cannot open " + path;
        return nullptr;
    }
    const PHYSFS_sint64 size = PHYSFS_fileLength(handle->file);
    auto reader = std::make_shared<chaospairkey::Reader>(
        [handle](uint64_t offset, unsigned char* dst, size_t n) {
            return PHYSFS_seek(handle->file, offset) != 0 &&
                   PHYSFS_readBytes(handle->file, dst, n) == static_cast<PHYSFS_sint64>(n);
        },
        static_cast<uint64_t>(size));
    if (!reader->open(key)) {
        error = reader->error();
        return nullptr;
    }
    return reader;
}

int main(int argc, char** argv)
{
    const bool rssCheck = !(argc == 3 && std::string(argv[2]) == "--no-rss");
    if (argc != 2 && rssCheck) {
        std::printf("usage: %s SAMPLE_DIR [--no-rss]\n", argv[0]);
        return 2;
    }
    const fs::path dir = argv[1];
    if (!PHYSFS_init(argv[0])) {
        std::printf("FAIL: PHYSFS_init\n");
        return 1;
    }

    // the pack's ZIP from memory (0102), its list, the volumes from disk behind it (0240)
    std::string zip = readDisk(dir / "pack.zip");
    check(PHYSFS_mountMemory(zip.data(), zip.size(), nullptr, "memory_data.zip", "/", 0) != 0, "pack mounted");
    std::string list;
    if (PHYSFS_File* f = PHYSFS_openRead(chaosthings::kListName)) {
        list.assign(static_cast<size_t>(PHYSFS_fileLength(f)), '\0');
        check(PHYSFS_readBytes(f, &list[0], list.size()) == static_cast<PHYSFS_sint64>(list.size()), "list read");
        PHYSFS_close(f);
    }
    std::vector<chaosthings::Volume> volumes;
    std::string error;
    check(chaosthings::parseList(list, volumes, error), "the list parses: " + error);
    uint64_t volumeBytes = 0;
    for (const auto& v : volumes) {
        const fs::path p = dir / v.name;
        std::error_code ec;
        const bool regular = fs::is_regular_file(p, ec) && !ec;
        check(chaosthings::sizeMatches(v, regular, regular ? fs::file_size(p, ec) : 0), v.name + ": listed size");
        check(PHYSFS_mount(p.u8string().c_str(), "/", 1) != 0, v.name + ": mounted from disk");
        volumeBytes += v.size;
    }

    std::string keyHex = readDisk(dir / "pair.key");
    while (!keyHex.empty() && (keyHex.back() == '\n' || keyHex.back() == '\r'))
        keyHex.pop_back();
    std::string key;
    check(chaospairkey::fromHex(keyHex, key) && key.size() == chaospairkey::KEY_LEN, "the sample's throwaway key");

    std::vector<std::string> arcs;
    {
        std::ifstream in(dir / "files.txt");
        for (std::string line; std::getline(in, line);)
            if (!line.empty())
                arcs.push_back(line);
    }
    check(arcs.size() >= 3, "the sample has pair files");
    int format = 1; // a sample of before O961 has no format.txt
    {
        std::ifstream in(dir / "format.txt");
        if (in)
            in >> format;
    }

    const long rssStart = maxRssKb();
    uint64_t plainRead = 0, chunks = 0, stored = 0;
    double decryptSeconds = 0;
    std::mt19937_64 rnd(904);
    for (const auto& arc : arcs) {
        const char* real = PHYSFS_getRealDir(arc.c_str());
        check(real && std::string(real).find("chaos_things_") != std::string::npos, arc + ": comes from a volume on disk");
        auto r = openPair(arc, key, error);
        check(r != nullptr, arc + ": opens with the key: " + error);
        if (!r)
            continue;
        const fs::path plainPath = dir / "plain" / arc;
        const uint64_t plainSize = fs::file_size(plainPath);
        check(r->plainSize() == plainSize, arc + ": plain size from the header");
        check(r->header().pair == 106 && r->header().releaseId == ((uint64_t(904) << 32) | 1),
              arc + ": pair and release id");
        check(r->header().version == format, arc + ": format " + std::to_string(format) + " (format.txt)");
        stored += r->storedSize();
        std::ifstream plain(plainPath, std::ios::binary);

        // the whole file in odd steps (every chunk border crossed), timed
        std::string got, want;
        const size_t step = 61440 + 7;
        for (uint64_t off = 0; off < plainSize; off += step) {
            const size_t n = static_cast<size_t>(std::min<uint64_t>(step, plainSize - off));
            got.assign(n, '\0');
            const auto t0 = std::chrono::steady_clock::now();
            const int64_t m = r->read(off, &got[0], n);
            decryptSeconds += std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            readAt(plain, off, want, n);
            if (m != static_cast<int64_t>(n) || got != want) {
                check(false, arc + ": sequential read at " + std::to_string(off));
                break;
            }
        }
        plainRead += plainSize;
        chunks += chaospairkey::chunkCount(plainSize, r->header().chunk);

        // random reads, as the sprite manager seeks to a record
        for (int i = 0; i < 400; ++i) {
            const uint64_t off = rnd() % plainSize;
            const size_t n = 1 + static_cast<size_t>(rnd() % 6000);
            got.assign(n, '\0');
            const int64_t m = r->read(off, &got[0], n);
            readAt(plain, off, want, n);
            if (m != static_cast<int64_t>(want.size()) || got.substr(0, want.size()) != want) {
                check(false, arc + ": random read at " + std::to_string(off));
                break;
            }
        }

        // two threads on one Reader (the shard workers of 0048 and the main thread)
        std::atomic<int> bad{ 0 };
        auto worker = [&](uint64_t seed) {
            std::mt19937_64 g(seed);
            std::ifstream p(plainPath, std::ios::binary);
            std::string a, b;
            for (int i = 0; i < 200; ++i) {
                const uint64_t off = g() % plainSize;
                const size_t n = 1 + static_cast<size_t>(g() % 3000);
                a.assign(n, '\0');
                const int64_t m = r->read(off, &a[0], n);
                readAt(p, off, b, n);
                if (m != static_cast<int64_t>(b.size()) || a.substr(0, b.size()) != b)
                    ++bad;
            }
        };
        std::thread t1(worker, 1), t2(worker, 2);
        t1.join();
        t2.join();
        check(bad == 0, arc + ": two threads read the same Reader");
        r->dropCache();

        // a wrong key is told before any chunk
        std::string wrong = key;
        wrong[0] ^= 1;
        auto w = openPair(arc, wrong, error);
        check(!w && error.find("wrong pair key") != std::string::npos, arc + ": a wrong key is refused: " + error);
    }
    const long rssEnd = maxRssKb();
    const long growthKb = rssEnd - rssStart;
    // the volumes are read from disk: the process does not grow with the bytes read (a Reader holds 256 KB of chunks;
    // the margin is for the allocator and the two test threads)
    check(!rssCheck || growthKb < 24 * 1024, "peak RSS grew " + std::to_string(growthKb) + " KB while reading " +
                                    std::to_string(plainRead >> 20) + " MB of pair files");

    PHYSFS_Version v;
    PHYSFS_getLinkedVersion(&v);
    PHYSFS_deinit();
    if (failures) {
        std::printf("%d failed\n", failures);
        return 1;
    }
    const double perChunkUs = chunks ? decryptSeconds * 1e6 / static_cast<double>(chunks) : 0;
    std::printf("encrypted pair in volumes, PhysFS %d.%d.%d: ok (%zu volumes, %llu MB on disk, %zu pair files, "
                "format %d: chunks stored in %.3f of the plaintext, "
                "%llu MB decrypted in %.2f s = %.0f MB/s, %.1f us per 64 KB chunk with the read; peak RSS %ld MB, "
                "+%ld KB while reading)\n",
                int(v.major), int(v.minor), int(v.patch), volumes.size(),
                static_cast<unsigned long long>(volumeBytes >> 20), arcs.size(), format,
                plainRead ? static_cast<double>(stored) / static_cast<double>(plainRead) : 0.0,
                static_cast<unsigned long long>(plainRead >> 20), decryptSeconds,
                decryptSeconds > 0 ? static_cast<double>(plainRead >> 20) / decryptSeconds : 0.0, perChunkUs,
                rssEnd / 1024, growthKb);
    return 0;
}
