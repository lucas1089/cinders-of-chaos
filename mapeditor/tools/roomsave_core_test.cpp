// Test of "Save selection to room library" of the map editor (O853): cindersroomsave.h (patch 0090) on top of the
// chunk reader of cindersroomlib.h (patch 0086) and cindersjson.h (patch 0040). Names, ids and tags, the repository
// guard, the selection built into chunk tiles with what is left out counted, the OTBM chunk and the xz stream read
// back by the library's own decoder and reader (bytes that need escaping, several stored chunks), the entry file read
// by the library's entry reader, and the tags of an entry.

#include "cindersroomsave.h"

#include <cstdio>
#include <set>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace S = cinders_roomsave;
namespace R = cinders_roomlib;

static bool has(const std::string &s, const char *w) { return s.find(w) != std::string::npos; }

static void testNames()
{
    CHECK(S::cleanName("  The   Molten\tAltar  ") == "The Molten Altar", "names are trimmed");
    CHECK(S::cleanName(std::string(100, 'a')).size() == S::kNameMax, "names are cut");
    const std::string accents = std::string(59, 'a') + "\xc3\xa9";  // 61 bytes, the last letter two bytes
    CHECK(S::cleanName(accents).size() == 59, "a name is cut on a letter boundary");

    std::set<std::string> taken;
    CHECK(S::slugId("The Molten Altar!", taken) == "the_molten_altar", "an id from the name");
    CHECK(S::slugId("Sala dos Cr\xc3\xa2nios", taken) == "sala_dos_cr_nios", "other letters become _");
    CHECK(S::slugId("  ***  ", taken) == "room", "nothing left: room");
    taken = {"crypt", "crypt_2"};
    CHECK(S::slugId("Crypt", taken) == "crypt_3", "a taken id gets a number");
    const std::string longId = S::slugId(std::string(80, 'x'), {std::string(S::kIdMax, 'x')});
    CHECK(longId.size() <= S::kIdMax && longId.substr(longId.size() - 2) == "_2", "a long taken id stays inside the cap");

    const std::vector<std::string> tags = S::cleanTags(" Crypt, boss ,crypt;;  Lava  Room ,");
    CHECK(tags.size() == 3 && tags[0] == "crypt" && tags[1] == "boss" && tags[2] == "lava room", "tags split, lower case, once");
    std::string many;
    for (int i = 0; i < 20; ++i) many += "t" + std::to_string(i) + ",";
    CHECK(S::cleanTags(many).size() == S::kTagsMax, "at most 12 tags");
    CHECK(S::cleanTags(std::string(40, 'q'))[0].size() == S::kTagMax, "a tag is cut");
}

static void testGuard()
{
    CHECK(S::pathInside("/home/a/repo/maps/x.rooms", "/home/a/repo", false), "inside the repository");
    CHECK(S::pathInside("/home/a/repo", "/home/a/repo/", false), "the repository itself");
    CHECK(!S::pathInside("/home/a/repo2/x.rooms", "/home/a/repo", false), "a sibling folder with a longer name is outside");
    CHECK(!S::pathInside("/home/a/maps/x.rooms", "/home/a/repo", false), "elsewhere");
    CHECK(S::pathInside("C:\\Work\\Repo\\maps\\m.rooms", "c:/work/repo", true), "Windows paths, case folded");
    CHECK(!S::pathInside("/x", "", false), "no repository folder: never inside");
}

static S::SrcTile tile(int x, int y, int z, std::vector<S::SrcItem> items, bool ground = true)
{
    S::SrcTile t;
    t.x = x;
    t.y = y;
    t.z = z;
    t.items = std::move(items);
    t.firstIsGround = ground;
    return t;
}

static S::SrcItem item(uint16_t id)
{
    S::SrcItem i;
    i.id = id;
    return i;
}

static bool sameTiles(const std::vector<R::Tile> &a, const std::vector<R::Tile> &b)
{
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) {
        const R::Tile &p = a[i], &q = b[i];
        if (p.x != q.x || p.y != q.y || p.z != q.z || p.flags != q.flags || p.ground != q.ground || p.items.size() != q.items.size()) return false;
        for (size_t k = 0; k < p.items.size(); ++k) {
            const R::Item &u = p.items[k], &v = q.items[k];
            if (u.id != v.id || u.aid != v.aid || u.uid != v.uid || u.tele != v.tele || u.tx != v.tx || u.ty != v.ty || u.tz != v.tz) return false;
        }
    }
    return true;
}

static bool roundTrip(const S::Built &b, std::vector<R::Tile> &back, std::string &why)
{
    const std::vector<uint8_t> raw = S::writeChunk(b.tiles, "test \xfe\xff\xfd room");
    const std::vector<uint8_t> xz = S::xzEncode(raw);
    std::vector<uint8_t> decoded;
    if (!R::xzDecode(xz, decoded, why)) return false;
    if (decoded != raw) {
        why = "the xz stream does not give the bytes back";
        return false;
    }
    return R::readChunk(decoded, back, why);
}

static void testBuildAndChunk()
{
    std::vector<S::SrcTile> src;
    // a ground with a wall, a teleport and an item with an action id; ids and positions whose bytes need escaping
    S::SrcItem tele = item(1387);
    tele.tele = true;
    tele.tx = 0xFEFF;
    tele.ty = 1000;
    tele.tz = 7;
    S::SrcItem door = item(0xFDFE);
    door.aid = 0xFFFD;
    door.uid = 0x1FE;
    src.push_back(tile(0x10FE, 0x20FF, 7, {item(4526), item(1050), tele, door}));
    // a house tile with a creature, a spawn and an item with text: all counted, left out
    S::SrcTile house = tile(0x10FD, 0x20FF, 7, {item(406)});
    house.house = true;
    house.creature = true;
    house.spawn = true;
    house.flags = 1;
    S::SrcItem letter = item(2597);
    letter.otherAttributes = 2;
    house.items.push_back(letter);
    src.push_back(house);
    // a tile on another floor, another tile area, no ground; an empty tile; a tile repeated
    src.push_back(tile(0x1100, 0x2100, 6, {item(1640)}, false));
    src.push_back(tile(0x10FE, 0x2100, 7, {}));
    src.push_back(tile(0x10FE, 0x20FF, 7, {item(1)}));
    src.push_back(tile(-1, 5, 7, {item(1)}));

    const S::Built b = S::build(src);
    CHECK(b.ok(), "the selection builds: " + b.error);
    CHECK(b.tiles.size() == 3, "three tiles with items, the repeat and the empty one left out");
    CHECK(b.dropped.creatures == 1 && b.dropped.spawns == 1 && b.dropped.houseTiles == 1 && b.dropped.attributes == 2 && b.dropped.emptyTiles == 1,
          "creatures, spawns, house ids and attributes counted");
    CHECK(b.mainZ == 7 && b.box.z0 == 6 && b.box.z1 == 7 && b.box.width() == 4 && b.box.height() == 2, "the box and the main floor");
    CHECK(b.tiles[0].z == 6 && b.tiles[0].ground == 0 && b.tiles[0].items.size() == 1, "the tile without a ground keeps its item as an item");

    std::vector<R::Tile> back;
    std::string why;
    CHECK(roundTrip(b, back, why), "the chunk reads back: " + why);
    CHECK(sameTiles(back, b.tiles), "the same tiles come back");
    if (back.size() == 3) {
        const R::Tile &t = back[2];
        CHECK(t.x == 0x10FE && t.y == 0x20FF && t.ground == 4526 && t.items.size() == 3, "the escaped tile");
        if (t.items.size() == 3) {
            CHECK(t.items[1].tele && t.items[1].tx == 0xFEFF && t.items[1].tz == 7, "the teleport destination");
            CHECK(t.items[2].id == 0xFDFE && t.items[2].aid == 0xFFFD && t.items[2].uid == 0x1FE, "action and unique id");
        }
        CHECK(back[1].flags == 1 && back[1].ground == 406, "the flags are kept");
    }

    // nothing to save
    CHECK(!S::build({tile(5, 5, 7, {})}).ok(), "an empty selection is refused");
    std::vector<S::SrcTile> wide{tile(100, 100, 7, {item(1)}), tile(100 + R::kMaxSide, 100, 7, {item(1)})};
    const S::Built tooWide = S::build(wide);
    CHECK(!tooWide.ok() && has(tooWide.error, "a side"), "a box over 1024 a side is refused");
}

static void testLarge()
{
    // 60 x 60 tiles of 6 items: more than one stored chunk of 64 KiB
    std::vector<S::SrcTile> src;
    for (int y = 0; y < 60; ++y)
        for (int x = 0; x < 60; ++x) {
            std::vector<S::SrcItem> items{item(static_cast<uint16_t>(100 + (x * 7 + y) % 900))};
            for (int k = 0; k < 5; ++k) {
                S::SrcItem it = item(static_cast<uint16_t>(1000 + k * 13 + x));
                it.aid = static_cast<uint16_t>(k == 2 ? 0xFEFE : 0);
                items.push_back(it);
            }
            src.push_back(tile(32000 + x, 32000 + y, 7, items));
        }
    const S::Built b = S::build(src);
    const std::vector<uint8_t> raw = S::writeChunk(b.tiles, "large");
    CHECK(raw.size() > 2 * S::kStoredChunk, "the chunk spans several stored LZMA2 chunks");
    std::vector<R::Tile> back;
    std::string why;
    CHECK(roundTrip(b, back, why) && sameTiles(back, b.tiles), "a large chunk reads back: " + why);

    // a damaged stream is refused by the library's decoder
    std::vector<uint8_t> xz = S::xzEncode(raw);
    xz[xz.size() / 2] ^= 0x10;
    std::vector<uint8_t> out;
    CHECK(!R::xzDecode(xz, out, why), "a changed byte is caught by the check");

    // an empty input is still a valid stream
    std::vector<uint8_t> none;
    CHECK(R::xzDecode(S::xzEncode({}), none, why) && none.empty(), "an empty stream");
}

static void testFixedStream()
{
    // the stream of "123456789": the same bytes every time, and a standard xz tool reads them (checked when written)
    const std::vector<uint8_t> nine{'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    const std::vector<uint8_t> xz = S::xzEncode(nine);
    static const char *want =
        "fd377a585a000004e6d6b4460200210108000000d80f231301000831323334353637383900000000fa3919dfbbc95d99"
        "000121096c18c5d51fb6f37d010000000004595a";
    std::string hex;
    char buf[3];
    for (uint8_t c : xz) {
        std::snprintf(buf, sizeof buf, "%02x", c);
        hex += buf;
    }
    CHECK(hex == want, "the fixed stream: " + hex);
}

static void testEntry()
{
    std::vector<S::SrcTile> src{tile(500, 600, 7, {item(4526)}), tile(503, 601, 7, {item(4526)}), tile(503, 601, 6, {item(4526)})};
    const S::Built b = S::build(src);
    S::EntryFields f;
    f.id = "bone_shrine";
    f.name = "Bone \"Shrine\"";
    f.tags = {"crypt", "boss"};
    f.mapName = "world.otbm";
    const std::string json = S::entryJson(f, b);
    R::Entry e;
    std::string why;
    CHECK(R::entryFromJson(json, e, why), "the library reads the entry: " + why);
    CHECK(e.id == "bone_shrine" && e.name == "Bone \"Shrine\"" && e.kind == R::Kind::Room && e.placeable(), "id, name, kind, placeable");
    CHECK(e.chunk == "bone_shrine.otbm.xz" && R::chunkName(e.chunk), "the chunk name");
    CHECK(e.w == 4 && e.h == 2 && e.floors == 2 && e.ox == 500 && e.oy == 600 && e.oz == 7, "size, floors and origin");
    const std::vector<std::string> tags = S::tagsOf(json);
    CHECK(tags.size() == 2 && tags[0] == "crypt" && tags[1] == "boss", "the tags read back");
    CHECK(S::tagsOf("{\"tags\": 3}").empty() && S::tagsOf("not json").empty(), "no tags in a bad file");
    CHECK(has(S::summary(b, false), "3 tiles saved") && has(S::summary(b, true), "3 tiles salvos"), "the summary");
    S::Built dropped = b;
    dropped.dropped.creatures = 2;
    CHECK(has(S::summary(dropped, false), "left out: 2 creatures") && has(S::summary(dropped, true), "deixados de fora: 2 criaturas"),
          "the summary names what was left out");
    CHECK(S::menuLabel().pt[0] != 0, "the menu label in pt-BR");
}

int main()
{
    testNames();
    testGuard();
    testBuildAndChunk();
    testLarge();
    testFixedStream();
    testEntry();
    if (fails) {
        std::printf("%d failures\n", fails);
        return 1;
    }
    std::printf("roomsave core: all checks passed\n");
    return 0;
}
