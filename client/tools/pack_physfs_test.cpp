// The client pack's ZIP opens in the system PhysFS the way the engine mounts it (ResourceManager::mountMemoryData,
// base patch 0102): from memory at "/". The ZIP is the Zip64 sample of pack_client_test.py --physfs-sample, where every
// member but the first carries a Zip64 offset like the members past 2 GiB of a real pack (O900: PhysFS 3.0.2, the
// Linux client's library, refused those as "corrupted" when the local header named another version than the central
// directory). Built in CI (.github/workflows/ci.yml):
//   python3 -I client/tools/pack_client_test.py --physfs-sample z.zip
//   g++ -std=c++17 client/tools/pack_physfs_test.cpp -lphysfs -o t && ./t z.zip
#include <physfs.h>

#include <cstdio>
#include <string>
#include <vector>

static int failures = 0;

static std::string readAll(const char* path)
{
    PHYSFS_File* f = PHYSFS_openRead(path);
    if (!f)
        return std::string("<") + PHYSFS_getErrorByCode(PHYSFS_getLastErrorCode()) + ">";
    std::string s(static_cast<size_t>(PHYSFS_fileLength(f)), '\0');
    const PHYSFS_sint64 n = PHYSFS_readBytes(f, &s[0], s.size());
    PHYSFS_close(f);
    if (n != static_cast<PHYSFS_sint64>(s.size()))
        return "<short read>";
    return s;
}

static void expect(const char* path, const std::string& want)
{
    const std::string got = readAll(path);
    if (got != want) {
        std::printf("FAIL: %s read %s\n", path, got.c_str());
        ++failures;
    }
}

int main(int argc, char** argv)
{
    if (argc != 2) {
        std::printf("usage: %s ZIP\n", argv[0]);
        return 2;
    }
    FILE* fh = std::fopen(argv[1], "rb");
    if (!fh) {
        std::printf("FAIL: cannot open %s\n", argv[1]);
        return 1;
    }
    std::vector<char> data;
    char buf[65536];
    size_t n;
    while ((n = std::fread(buf, 1, sizeof buf, fh)) > 0)
        data.insert(data.end(), buf, buf + n);
    std::fclose(fh);

    PHYSFS_Version v;
    PHYSFS_getLinkedVersion(&v);
    if (!PHYSFS_init(argv[0])) {
        std::printf("FAIL: PHYSFS_init\n");
        return 1;
    }
    if (!PHYSFS_mountMemory(data.data(), data.size(), nullptr, "chaos.zip", "/", 0)) {
        std::printf("FAIL: mount: %s\n", PHYSFS_getErrorByCode(PHYSFS_getLastErrorCode()));
        return 1;
    }
    expect("/init.lua", "APP_NAME = 'CindersOfChaos'\n");
    expect("/modules/game_x/x.lua", "return 1\n");
    const std::string png = readAll("/data/images/a.png");
    if (png.size() != 608 || png.compare(0, 4, "\x89PNG") != 0) {
        std::printf("FAIL: /data/images/a.png read %zu bytes\n", png.size());
        ++failures;
    }
    PHYSFS_deinit();
    if (failures) {
        std::printf("%d check(s) failed (PhysFS %d.%d.%d)\n", failures, v.major, v.minor, v.patch);
        return 1;
    }
    std::printf("pack_physfs_test: Zip64 members open in PhysFS %d.%d.%d\n", v.major, v.minor, v.patch);
    return 0;
}
