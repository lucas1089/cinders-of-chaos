// Test of src/client/chaosproclock.h (client base patch 0226, O828): which process lock steps run where.
// The header is only in the patch; ci.yml cuts it out:
//   d=$(mktemp -d); awk '/^\+\+\+ b\/src\/client\/chaosproclock\.h/{p=1; next} p&&/^(diff |--- )/{p=0} p&&/^\+/{print substr($0, 2)}'
//     < client/base-patches/0226-process-lock.patch > $d/chaosproclock.h && g++ -std=c++17 -I $d client/tools/chaosproclock_test.cpp -o $d/t && $d/t
#include <chaosproclock.h>

#include <cstdio>
#include <utility>

using namespace chaosproclock;

// the platform calls live in chaosproclock.cpp; the test only needs the symbol
void chaosproclock::apply() {}

static int g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        if (!(c)) {                                                                                                    \
            std::printf("FAIL line %d: %s\n", __LINE__, #c);                                                           \
            ++g_fail;                                                                                                  \
        }                                                                                                              \
    } while (0)

static std::string joined(const Plan& p)
{
    std::string s;
    for (const auto& x : steps(p))
        s += (s.empty() ? "" : ",") + x;
    return s;
}

int main()
{
    // 1. a development build changes nothing anywhere
    for (Platform p : { Platform::Windows, Platform::LinuxDesktop, Platform::Android, Platform::Other })
        CHECK(steps(plan(p, false)).empty());

    // 2. release builds
    CHECK(joined(plan(Platform::Windows, true)) == "dacl,nodebugpriv,imageload,extpoints");
    CHECK(joined(plan(Platform::LinuxDesktop, true)) == "nodump");
    CHECK(steps(plan(Platform::Android, true)).empty()); // the release APK is already not dumpable
    CHECK(steps(plan(Platform::Other, true)).empty());

    // 3. never: Microsoft-signed-only DLLs (the GPU driver) and no dynamic code (LuaJIT, shader compiler)
    for (Platform p : { Platform::Windows, Platform::LinuxDesktop, Platform::Android, Platform::Other }) {
        CHECK(!plan(p, true).signedonly);
        CHECK(!plan(p, true).nodyncode);
    }

    // 4. the DACL denies reading, writing and threads; the task manager can still see and end the game
    CHECK(deniedAccess() == 0x003A);
    CHECK((deniedAccess() & keptAccess()) == 0);
    CHECK((keptAccess() & 0x0001) != 0);   // PROCESS_TERMINATE
    CHECK((keptAccess() & 0x1000) != 0);   // PROCESS_QUERY_LIMITED_INFORMATION
    CHECK((deniedAccess() & 0x0010) != 0); // PROCESS_VM_READ

    // 5. the report words
    CHECK(describe({}) == "none");
    CHECK(describe({ { "dacl", true }, { "nodebugpriv", true }, { "imageload", false } }) == "dacl+,nodebugpriv+,imageload-");
    CHECK(describe({ { "nodump", true } }) == "nodump+");

    // 6. this build's platform is one of the four
    const Platform here = currentPlatform();
#if defined(__linux__) && !defined(__ANDROID__)
    CHECK(here == Platform::LinuxDesktop);
#endif
    (void)here;

    if (g_fail) {
        std::printf("%d checks failed\n", g_fail);
        return 1;
    }
    std::printf("chaosproclock: all checks passed\n");
    return 0;
}
