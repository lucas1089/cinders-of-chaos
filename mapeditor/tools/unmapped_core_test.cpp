// Test of the unmapped item families core (O959 #36, patch 0330): editor/core/cindersunmapped.h (with cindersjson.h
// of patch 0040).
#include "cindersunmapped.h"

#include <cstdio>
#include <cstdlib>
#include <string>

namespace um = cinders_unmapped;
namespace J = cinders_json;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

static um::Look look(int id, const std::string &name, const std::string &key, uint64_t hi, uint64_t lo, int bin,
                     bool ground = false)
{
    um::Look l;
    l.serverId = id;
    l.clientId = id - 100;
    l.name = name;
    l.exactKey = key;
    l.hashHi = hi;
    l.hashLo = lo;
    l.hist[static_cast<size_t>(bin)] = 1.0f;
    l.ground = ground;
    return l;
}

int main()
{
    // the bit and histogram distances
    {
        um::Look a = look(1, "a", "k1", 0, 0, 3), b = look(2, "b", "k2", 0xFF, 0x1, 3), c = look(3, "c", "k3", 0, 0, 4);
        CHECK(um::bits(a, b) == 9);
        CHECK(um::histDistance(a, b) == 0.0);
        CHECK(um::histDistance(a, c) == 1.0);
        CHECK(um::popcount64(~0ULL) == 64);
    }
    std::vector<um::Look> all = {
        look(500, "dark moss stone", "m1", 0x0F, 0, 10),
        look(501, "dark moss stone", "m2", 0x1F, 0, 10), // 1 bit from 500: same family
        look(502, "mossy dark stone", "m1", 0x0F, 0, 10), // exact twin of 500
        look(503, "barrel", "b1", 0xFFFFFFFFFFFFFFFFULL, 0xFFFFFFFFFFFFFFFFULL, 40),
        look(504, "torch", "t1", 0xFFFFFFFF, 0xFFFFFFFF, 20),
        look(505, "used", "u1", 0, 0, 1),
        look(506, "empty", "", 0, 0, 1),
        look(507, "ash floor", "g1", 0xABC, 0, 5, true),
        look(508, "ash floor", "g2", 0xABD, 0, 5, true),
    };
    all.push_back(all[4]); // the same id twice is listed once
    um::Look skipped = look(509, "corpse", "c1", 0, 0, 1);
    skipped.skip = true;
    all.push_back(skipped);
    um::Look wide = look(510, "dark moss stone", "m3", 0x0F, 0, 10);
    wide.w = 2; // another footprint never joins
    all.push_back(wide);

    const std::vector<um::Look> un = um::unmapped(all, {505});
    CHECK(un.size() == 8); // 500-504, 507, 508, 510
    for (size_t i = 1; i < un.size(); ++i) CHECK(un[i - 1].serverId < un[i].serverId);

    const std::vector<um::Group> groups = um::group(un);
    // 500+501+502, 503, 504, 507+508, 510
    CHECK(groups.size() == 5);
    CHECK(groups[0].members.size() == 3 && un[static_cast<size_t>(groups[0].leader())].serverId == 500);
    CHECK(groups[3].members.size() == 2);
    CHECK(groups[4].members.size() == 1);
    for (size_t i = 0; i < groups.size(); ++i) CHECK(groups[i].id == static_cast<int>(i) + 1);
    // a tighter bit limit splits 500 and 501, the exact twin stays
    {
        const std::vector<um::Group> tight = um::group(un, 0, 0.0);
        CHECK(tight[0].members.size() == 2);
    }

    // family names: the words every member shares, in the leader's order
    CHECK(um::familyName(un, groups[0]) == "Dark Stone"); // "mossy" is not "moss"
    CHECK(um::familyName(un, groups[3]) == "Ash Floor");
    {
        std::vector<um::Look> odd = {look(1, "red banner", "a", 0, 0, 1), look(2, "blue flag", "b", 0, 0, 1)};
        um::Group g;
        g.id = 7;
        g.members = {0, 1};
        CHECK(um::familyName(odd, g) == "Red Banner"); // nothing shared: the leader's words
        odd[0].name = "";
        odd[1].name = "";
        CHECK(um::familyName(odd, g) == "Family 7");
    }

    // drafts: groups of 2 or more, biggest first
    const std::vector<um::Draft> ds = um::drafts(un, groups);
    CHECK(ds.size() == 2);
    CHECK(ds[0].name == "Unmapped: Dark Stone" && !ds[0].ground && ds[0].ids.size() == 3);
    CHECK(ds[1].ground && ds[1].ids == std::vector<int>({507, 508}));
    CHECK(ds[1].value.intOr("lookid", 0) == 507);
    CHECK(ds[1].value.get("items")->size() == 2);
    CHECK(ds[0].value.get("alternates")->arr[0].get("singles")->size() == 3);
    CHECK(um::drafts(un, groups, 1).size() == 5);

    // the brushes.json root; a repeated name gets " 2"
    {
        std::vector<um::Draft> two = {ds[0], ds[0], ds[1]};
        const J::Value root = um::brushesJson(two);
        CHECK(root.get("doodads")->size() == 2);
        CHECK(root.get("doodads")->has("Unmapped: Dark Stone 2"));
        CHECK(root.get("grounds")->size() == 1);
        J::Value back;
        CHECK(J::parse(J::dump(root, 2), back));
        CHECK(back.get("grounds")->has("Unmapped: Ash Floor"));
    }
    // a huge flat group is cut at kMaxGroupItems
    {
        std::vector<um::Look> many;
        um::Group g;
        g.id = 1;
        for (int i = 0; i < 100; ++i) {
            many.push_back(look(1000 + i, "pebble", "p" + std::to_string(i), 0, 0, 2));
            g.members.push_back(i);
        }
        CHECK(um::draft(many, g).ids.size() == um::kMaxGroupItems);
    }

    // the look groups CSV of the local look tool
    {
        const std::string csv = "group,leader,client_id,server_id,name,footprint\r\n"
                                "1,1,400,500,\"dark, moss\",1x1\r\n"
                                "1,0,401,501,\"moss \"\"stone\"\"\",1x1\n"
                                "2,1,402,502,ash floor,2x1\n"
                                "2,0,403,503,ash floor,2x1\n"
                                "x,0,404,504,bad,1x1\n"
                                "3,1,405\n"
                                "3,1,406,506,used,1x1\n";
        long skipped = 0;
        const std::vector<um::CsvRow> rows = um::readLookGroupsCsv(csv, &skipped);
        CHECK(rows.size() == 5);
        CHECK(skipped == 2);
        CHECK(rows[0].name == "dark, moss");
        CHECK(rows[1].name == "moss \"stone\"");
        std::vector<um::Look> looks;
        const std::vector<um::Group> gs = um::groupsFromCsv(rows, {506}, {502, 503}, looks);
        CHECK(gs.size() == 2);
        CHECK(looks.size() == 4);
        CHECK(looks[2].w == 2 && looks[2].h == 1 && looks[2].ground);
        const std::vector<um::Draft> d = um::drafts(looks, gs);
        CHECK(d.size() == 2);
        CHECK(d[1].ground);
        // no header line is fine too
        CHECK(um::readLookGroupsCsv("4,1,1,2,x,1x1").size() == 1);
    }
    // texts
    for (const auto &kv : um::texts()) {
        CHECK(std::string(kv.second.en).size() > 0 && std::string(kv.second.pt).size() > 0);
        CHECK(um::text(kv.first, true) == kv.second.pt);
    }
    std::printf("unmapped core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
