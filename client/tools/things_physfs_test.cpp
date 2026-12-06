// The sprite pair volumes beside the client pack open in the system PhysFS the way base patch 0240 mounts them (O901):
// the pack's ZIP from memory at "/" (ResourceManager::mountMemoryData, 0102), its chaos_things.txt read and parsed by
// chaosthings.h, each listed volume checked against its size and mounted from disk behind the pack
// (ResourceManager::mountThingsVolumes). Every file of the tree must then read back through PhysFS, the pair from the
// volumes on disk, the rest from the memory buffer, and the memory buffer holds no data/things/. Built in CI:
//   d=$(mktemp -d); python3 -I client/tools/pack_client_test.py --things-sample "$d/s"
//   awk '...chaosthings.h...' client/base-patches/0240-things-volumes-from-disk.patch > "$d/chaosthings.h"
//   g++ -std=c++17 -I "$d" client/tools/things_physfs_test.cpp -lphysfs -o "$d/t" && "$d/t" "$d/s"
#include "chaosthings.h"

#include <physfs.h>

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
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

static bool readPhys(const std::string& path, std::string& out)
{
    PHYSFS_File* f = PHYSFS_openRead(path.c_str());
    if (!f)
        return false;
    out.assign(static_cast<size_t>(PHYSFS_fileLength(f)), '\0');
    const PHYSFS_sint64 n = out.empty() ? 0 : PHYSFS_readBytes(f, &out[0], out.size());
    PHYSFS_close(f);
    return n == static_cast<PHYSFS_sint64>(out.size());
}

int main(int argc, char** argv)
{
    if (argc != 2) {
        std::printf("usage: %s SAMPLE_DIR\n", argv[0]);
        return 2;
    }
    const fs::path dir = argv[1];
    if (!PHYSFS_init(argv[0])) {
        std::printf("FAIL: PHYSFS_init\n");
        return 1;
    }

    // the pack's ZIP, mounted from memory like the decrypted chaos.pack
    std::string zip = readDisk(dir / "pack.zip");
    check(zip.size() > 100, "pack.zip read");
    check(PHYSFS_mountMemory(zip.data(), zip.size(), nullptr, "memory_data.zip", "/", 0) != 0, "pack mounted");
    check(!PHYSFS_exists("data/things/1098/Tibia.dat"), "the memory pack holds no data/things/");

    std::string list;
    check(readPhys(chaosthings::kListName, list), "chaos_things.txt in the pack");
    std::vector<chaosthings::Volume> volumes;
    std::string error;
    check(chaosthings::parseList(list, volumes, error), "the list parses: " + error);
    check(volumes.size() >= 2, "more than one volume in the sample");

    for (const auto& v : volumes) {
        const fs::path p = dir / v.name;
        std::error_code ec;
        const bool regular = fs::is_regular_file(p, ec) && !ec;
        const uint64_t size = regular ? static_cast<uint64_t>(fs::file_size(p, ec)) : 0;
        check(chaosthings::sizeMatches(v, regular, size), v.name + ": the listed size");
        check(!chaosthings::sizeMatches(v, regular, size + 1), v.name + ": another size is refused");
        // the volume is a .pack file: PhysFS finds the ZIP archiver by its content
        check(PHYSFS_mount(p.u8string().c_str(), "/", 1) != 0,
              v.name + ": mounted from disk: " + PHYSFS_getErrorByCode(PHYSFS_getLastErrorCode()));
    }

    // every file of the tree reads back, the pair from the volumes on disk
    size_t pairFiles = 0, otherFiles = 0;
    const fs::path tree = dir / "tree";
    for (const auto& e : fs::recursive_directory_iterator(tree)) {
        if (!e.is_regular_file())
            continue;
        const std::string rel = fs::relative(e.path(), tree).generic_string();
        std::string got;
        check(readPhys(rel, got) && got == readDisk(e.path()), rel + ": reads back the same");
        const char* real = PHYSFS_getRealDir(rel.c_str());
        const std::string realDir = real ? real : "";
        if (rel.rfind("data/things/", 0) == 0) {
            ++pairFiles;
            check(realDir.find("chaos_things_") != std::string::npos, rel + ": comes from a volume on disk: " + realDir);
        } else {
            ++otherFiles;
            check(realDir == "memory_data.zip", rel + ": comes from the memory pack: " + realDir);
        }
    }
    check(pairFiles >= 5 && otherFiles >= 2, "the sample has pair files and other files");

    // a read from the middle of a shard (the sprite manager seeks to a record)
    PHYSFS_File* f = PHYSFS_openRead("data/things/1098/Tibia.004.spr");
    check(f != nullptr, "shard opens");
    if (f) {
        char b = 0;
        check(PHYSFS_seek(f, 1234) != 0 && PHYSFS_readBytes(f, &b, 1) == 1 && b == 4, "seek inside a shard");
        PHYSFS_close(f);
    }

    PHYSFS_Version v;
    PHYSFS_getLinkedVersion(&v);
    PHYSFS_deinit();
    if (failures) {
        std::printf("%d failed\n", failures);
        return 1;
    }
    std::printf("things volumes in PhysFS %d.%d.%d: ok (%zu volumes, %zu pair files from disk, %zu files from memory)\n",
                int(v.major), int(v.minor), int(v.patch), volumes.size(), pairFiles, otherFiles);
    return 0;
}
