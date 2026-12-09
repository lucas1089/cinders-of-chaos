// Header test of src/framework/util/chaosthingsupdate.h (base patch 0245, O901 follow-up, client/BASE.md "0245"): the
// sprite pair files of an in-game update go to a plain store-only ZIP on disk instead of the update overlay's RAM buffer.
// Checks the name rule, the blob id, the list and the cache check, the CRC, and the ZIP writer: a ZIP written member by
// member to a file is exactly zipSize() bytes and reads back member by member (local headers, central directory, CRCs),
// misuse is refused. Built with -DCHAOS_WITH_PHYSFS and -lphysfs it also mounts the written ZIP from disk in the system
// PhysFS in front of another archive, as ResourceManager::mountUpdateThings does, and reads every member back through it.
// CI cuts the header out of the patch:
//   d=$(mktemp -d); awk '$0 == "+++ b/src/framework/util/chaosthingsupdate.h" {p=1; next} p&&/^(diff |--- )/{p=0}
//     p&&/^\+/{print substr($0, 2)}' client/base-patches/0245-update-things-on-disk.patch > $d/chaosthingsupdate.h
//   g++ -std=c++17 -Wall -Wextra -DCHAOS_WITH_PHYSFS -I $d client/tools/chaosthingsupdate_test.cpp -lphysfs -o $d/t && $d/t
#include "chaosthingsupdate.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <vector>

#ifdef CHAOS_WITH_PHYSFS
#include <physfs.h>
#endif

namespace fs = std::filesystem;
namespace u = chaosthingsupdate;

static int failures = 0;

static void check(bool ok, const std::string& what)
{
    if (!ok) {
        std::printf("FAIL: %s\n", what.c_str());
        ++failures;
    }
}

static uint32_t rd16(const std::string& b, size_t at)
{
    return static_cast<unsigned char>(b[at]) | static_cast<unsigned char>(b[at + 1]) << 8;
}

static uint32_t rd32(const std::string& b, size_t at)
{
    return rd16(b, at) | rd16(b, at + 2) << 16;
}

static std::string readDisk(const fs::path& p)
{
    std::ifstream in(p, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

// Reads a store-only ZIP the way PhysFS does: end record, central directory, then each local header. Returns false on
// anything that does not agree.
static bool readZip(const std::string& z, std::map<std::string, std::string>& out)
{
    out.clear();
    if (z.size() < 22 || rd32(z, z.size() - 22) != 0x06054b50)
        return false;
    const size_t eocd = z.size() - 22;
    const uint32_t count = rd16(z, eocd + 10), cdSize = rd32(z, eocd + 12), cdStart = rd32(z, eocd + 16);
    if (rd16(z, eocd + 8) != count || static_cast<uint64_t>(cdStart) + cdSize != eocd)
        return false;
    size_t at = cdStart;
    for (uint32_t i = 0; i < count; ++i) {
        if (at + 46 > eocd || rd32(z, at) != 0x02014b50 || rd16(z, at + 10) != 0)
            return false;
        const uint32_t crc = rd32(z, at + 16), csize = rd32(z, at + 20), usize = rd32(z, at + 24);
        const uint32_t nlen = rd16(z, at + 28), elen = rd16(z, at + 30), clen = rd16(z, at + 32);
        const uint32_t off = rd32(z, at + 42);
        const std::string name = z.substr(at + 46, nlen);
        at += 46 + nlen + elen + clen;
        if (csize != usize || off + 30 > cdStart || rd32(z, off) != 0x04034b50)
            return false;
        if (rd16(z, off + 8) != 0 || rd32(z, off + 14) != crc || rd32(z, off + 18) != csize || rd32(z, off + 22) != usize ||
            rd16(z, off + 26) != nlen || z.compare(off + 30, nlen, name) != 0)
            return false;
        const size_t data = off + 30 + nlen + rd16(z, off + 28);
        if (data + usize > cdStart)
            return false;
        std::string body = z.substr(data, usize);
        if (u::crc32(reinterpret_cast<const unsigned char*>(body.data()), body.size()) != crc || out.count(name))
            return false;
        out[name] = body;
    }
    return at == eocd;
}

static std::string pattern(size_t n, unsigned seed)
{
    std::string s(n, '\0');
    uint32_t x = seed * 2654435761u + 1;
    for (size_t i = 0; i < n; ++i) {
        x = x * 1103515245u + 12345u;
        s[i] = static_cast<char>(x >> 16);
    }
    return s;
}

static std::string fakeId(unsigned char v)
{
    unsigned char header[28], tag[16];
    std::memset(header, v, sizeof(header));
    std::memset(tag, v ^ 0x5a, sizeof(tag));
    return u::blobId(header, sizeof(header), tag, sizeof(tag));
}

static bool writeZip(const fs::path& path, const std::vector<std::pair<std::string, std::string>>& files, size_t piece)
{
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    u::ZipWriter zip(out);
    for (const auto& f : files) {
        if (!zip.beginEntry(f.first, f.second.size()))
            return false;
        for (size_t at = 0; at < f.second.size(); at += piece) {
            const size_t n = std::min(piece, f.second.size() - at);
            if (!zip.write(reinterpret_cast<const unsigned char*>(f.second.data() + at), n))
                return false;
        }
        if (!zip.endEntry())
            return false;
    }
    const bool ok = zip.finish();
    out.close();
    return ok && !out.fail();
}

int main(int argc, char** argv)
{
    (void)argc;
    (void)argv;
    // the name rule: data/things/ and a file under it, nothing else
    check(u::onDisk("data/things/1098/Tibia.spr"), "a shard goes to disk");
    check(u::onDisk("data/things/1098/Tibia.dat") && u::onDisk("data/things/1098/Tibia.sprshards"), "dat and index too");
    check(!u::onDisk("data/things/") && !u::onDisk("data/things/1098/"), "a folder name is not a file");
    check(!u::onDisk("data/images/x.png") && !u::onDisk("modules/a/b.lua") && !u::onDisk("data/thingsx/a"),
          "everything else stays in memory");
    check(!u::onDisk("/data/things/1098/Tibia.spr") && !u::onDisk("Data/things/a"), "exact prefix only");

    // ids and the list
    check(fakeId(1).size() == 88 && fakeId(1) != fakeId(2), "a blob id is 88 hex digits and names the blob");
    unsigned char h[28] = {}, t[16] = {};
    check(u::blobId(h, 27, t, 16).empty() && u::blobId(h, 28, t, 15).empty(), "wrong lengths give no id");
    check(u::hex(reinterpret_cast<const unsigned char*>("\x00\xff\x1a"), 3) == "00ff1a", "hex");
    const unsigned char nine[] = "123456789";
    check(u::crc32(nine, 9) == 0xCBF43926u, "CRC-32 check value");
    check(u::crc32(nine + 4, 5, u::crc32(nine, 4)) == 0xCBF43926u, "CRC-32 in pieces");

    std::vector<u::Entry> entries = { { "data/things/1098/Tibia.001.spr", 70000, fakeId(1) },
                                      { "data/things/1098/Tibia.dat", 1234, fakeId(2) } };
    const std::string list = u::formatList(entries);
    const uint64_t size = u::zipSize(entries);
    check(size == 22 + 2 * (30 + 46) + 2 * (30 + 26) + 70000 + 1234, "zip size");
    check(list == std::string("chaos-things-update 1\nzip ") + std::to_string(size) + "\n" + fakeId(1) +
                      " 70000 data/things/1098/Tibia.001.spr\n" + fakeId(2) + " 1234 data/things/1098/Tibia.dat\n",
          "list text: " + list);
    check(u::cacheValid(list, entries, true, size), "the same blobs and ZIP are used again");
    check(!u::cacheValid(list, entries, false, size), "a missing ZIP is written again");
    check(!u::cacheValid(list, entries, true, size - 1), "a cut ZIP is written again");
    check(!u::cacheValid(list + "x", entries, true, size), "a changed list is written again");
    check(!u::cacheValid("", entries, true, size), "no list is written again");
    auto other = entries;
    other[1].id = fakeId(3);
    check(!u::cacheValid(list, other, true, size), "another blob (a new update of a shard) is written again");
    other = entries;
    other[0].size = 70001;
    check(!u::cacheValid(list, other, true, u::zipSize(other)), "another size is written again");
    check(!u::cacheValid(u::formatList({}), {}, true, 22), "nothing to hold is never a cache");
    auto bad = entries;
    bad[0].name = "data/things/a\nb";
    check(u::formatList(bad).empty(), "a line break in a name gives no list");
    bad = entries;
    bad[0].id = "abc";
    check(u::formatList(bad).empty(), "a short id gives no list");
    check(u::fits(size, 2) && !u::fits(0xFFFFFFF0ull, 2) && !u::fits(100, 0xFFFF) && !u::fits(22, 0),
          "fits: under 4 GB and 65535 members, at least one");

    // the writer: a ZIP on disk read back member by member
    const fs::path dir = fs::temp_directory_path() / ("chaosthingsupdate_test_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(dir);
    std::vector<std::pair<std::string, std::string>> files = {
        { "data/things/1098/Tibia.001.spr", pattern(3 * 1024 * 1024 + 17, 1) },
        { "data/things/1098/Tibia.002.spr", pattern(1, 2) },
        { "data/things/1098/Tibia.dat", pattern(65536, 3) },
        { "data/things/1098/Tibia.empty", std::string() },
        { "data/things/1098/Tibia.sprshards", "chaos-sprshards 1\n" },
    };
    std::vector<u::Entry> written;
    for (const auto& f : files)
        written.push_back({ f.first, f.second.size(), fakeId(static_cast<unsigned char>(written.size())) });
    const fs::path zipPath = dir / "files_things.pack";
    for (size_t piece : { size_t(1) << 20, size_t(4093), size_t(7) }) {
        if (piece == 7)
            files[0].second.resize(70001); // byte-by-byte pieces on a smaller member
        written[0].size = files[0].second.size();
        check(writeZip(zipPath, files, piece), "write the ZIP in pieces of " + std::to_string(piece));
        const std::string z = readDisk(zipPath);
        check(z.size() == u::zipSize(written), "the ZIP is exactly zipSize() bytes (" + std::to_string(piece) + ")");
        std::map<std::string, std::string> back;
        check(readZip(z, back), "the ZIP reads back (" + std::to_string(piece) + ")");
        check(back.size() == files.size(), "every member is there");
        for (const auto& f : files)
            check(back.count(f.first) && back[f.first] == f.second, "member " + f.first + " reads back the same");
    }

    // misuse is refused
    {
        std::ofstream out(dir / "bad1.zip", std::ios::binary);
        u::ZipWriter zip(out);
        const unsigned char b[4] = { 1, 2, 3, 4 };
        check(zip.beginEntry("a", 3) && !zip.write(b, 4), "writing more than the member's size is refused");
        check(!zip.endEntry() && !zip.finish() && !zip.ok(), "the writer stays failed");
    }
    {
        std::ofstream out(dir / "bad2.zip", std::ios::binary);
        u::ZipWriter zip(out);
        const unsigned char b[2] = { 1, 2 };
        check(zip.beginEntry("a", 3) && zip.write(b, 2) && !zip.endEntry(), "ending a member before its size is refused");
    }
    {
        std::ofstream out(dir / "bad3.zip", std::ios::binary);
        u::ZipWriter zip(out);
        check(zip.beginEntry("a", 0) && !zip.beginEntry("b", 0), "a member inside a member is refused");
    }
    {
        std::ofstream out(dir / "bad4.zip", std::ios::binary);
        u::ZipWriter zip(out);
        check(zip.beginEntry("a", 0) && !zip.finish(), "finishing with a member open is refused");
    }
    {
        std::ofstream out(dir / "bad5.zip", std::ios::binary);
        u::ZipWriter zip(out);
        check(!zip.beginEntry("", 0), "an empty name is refused");
    }
    {
        std::ofstream out(dir / "bad6.zip", std::ios::binary);
        u::ZipWriter zip(out);
        check(!zip.beginEntry("big", 0x100000000ull), "a member of 4 GB is refused (no Zip64)");
    }
    {
        std::ofstream closed;
        u::ZipWriter zip(closed);
        check(!zip.beginEntry("a", 1), "a stream that cannot be written fails");
    }

#ifdef CHAOS_WITH_PHYSFS
    // mounted from disk in front of another archive, as mountUpdateThings mounts it in front of the pack
    {
        files[0].second = pattern(300000, 9);
        check(writeZip(zipPath, files, 1 << 20), "write the ZIP for PhysFS");
        const fs::path behind = dir / "behind.zip";
        check(writeZip(behind, { { "data/things/1098/Tibia.dat", "old dat" }, { "data/things/1098/Tibia.003.spr", "kept" } }, 64),
              "write the archive behind it");
        check(PHYSFS_init(argv[0]) != 0, "PHYSFS_init");
        check(PHYSFS_mount(behind.u8string().c_str(), "/", 1) != 0, "mount the archive behind (append)");
        check(PHYSFS_mount(zipPath.u8string().c_str(), "/", 0) != 0, "mount the update ZIP from disk in front");
        for (const auto& f : files) {
            PHYSFS_File* pf = PHYSFS_openRead(f.first.c_str());
            check(pf != nullptr, "PhysFS opens " + f.first);
            if (!pf)
                continue;
            std::string got(static_cast<size_t>(PHYSFS_fileLength(pf)), '\0');
            const PHYSFS_sint64 n = got.empty() ? 0 : PHYSFS_readBytes(pf, &got[0], got.size());
            PHYSFS_close(pf);
            check(n == static_cast<PHYSFS_sint64>(got.size()) && got == f.second, "PhysFS reads " + f.first + " back");
        }
        PHYSFS_File* kept = PHYSFS_openRead("data/things/1098/Tibia.003.spr");
        char kb[4] = {};
        check(kept && PHYSFS_readBytes(kept, kb, 4) == 4 && std::string(kb, 4) == "kept", "a file the update lacks comes from behind");
        if (kept)
            PHYSFS_close(kept);
        check(PHYSFS_unmount(zipPath.u8string().c_str()) != 0, "unmount by the path it was mounted with");
        PHYSFS_File* old = PHYSFS_openRead("data/things/1098/Tibia.dat");
        char ob[7] = {};
        check(old && PHYSFS_readBytes(old, ob, 7) == 7 && std::string(ob, 7) == "old dat", "after the unmount the file behind shows");
        if (old)
            PHYSFS_close(old);
        PHYSFS_deinit();
    }
#endif

    std::error_code ec;
    fs::remove_all(dir, ec);
    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("chaosthingsupdate_test: ok\n");
    return 0;
}
