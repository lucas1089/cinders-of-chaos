// Test of the room and area library of the map editor: cindersroomlib.h (patch 0086). The xz decoder on streams
// made by a standard xz encoder (CRC64, CRC32 and no check, stored and LZMA chunks, several LZMA2 chunks with a
// dictionary of 3 MiB of zeros, lc 0 lp 2 pb 0, two streams with padding), refusals of damaged streams, the planner
// OTBM reader on hand-built chunks, the overlay, the turns, the preview grid and the entry fields. Run from the
// repository root: it also decodes and reads every committed chunk of server/tools/areaplan/imports/ when it finds
// the folder.

#include "cindersroomlib.h"

#include <cstdio>
#include <dirent.h>
#include <fstream>
#include <iterator>
#include <string>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace R = cinders_roomlib;

// small_crc64: 715 bytes, crc32 5382aeb4
static const char *k_small_crc64 =
    "fd377a585a000004e6d6b4460200210116000000742fe5a3e002ca01075d00391becda20320c5b6a81e1a11033544cbba0ad8ee2b444ee2d61cea9b0"
    "3f3f3d2ff3bdc5a7be8c603a6de79a405547e8f38b1bab4c15e9664f24662efca8ad3c6f1a2e48cf80fa3198f3658ed273fa4b04ad4d9e8e7179cea3"
    "8520489ff6d4fa4cd508b5366fd92451d539f183959be7605664dfc8611d6562ed2cb7b3453f35df65f6bff63e3932e54a5641a50638aed5f84d23b5"
    "520d36ba82932993fbbbf18d77cbcb316080852696534a0b0ccec7975552804b4d3832dadaebf48e78c6bb8c80f637e9de3ba3f53a91a215c4f1d913"
    "a2d7d58de87e6820a630cb77f073bd608c87851dc45a73543977133e231304e1281527446f0a3d7418f7bc223da662849dc74d4200000000cb416808"
    "20404a8a0001a302cb050000114f9a81b1c467fb020000000004595a";
static const size_t k_small_crc64_size = 715;
static const uint32_t k_small_crc64_crc = 0x5382aeb4u;

// random_none: 300 bytes, crc32 e01aa2f9
static const char *k_random_none =
    "fd377a585a000000ff12d9410200210116000000742fe5a301012bcac7078ed6fd51be03c411b580bda14dd2b8d1601ae2dd8118fcd168750094c4c2"
    "36355d0fc8e2df2c6548e4157964164bfd7a23f1d07e5f6d6dc261b03334b6d80acb65415186bda55f5dc0ac639c696f97c7412a9bb4dfc77eab87e6"
    "b7cdfe736b0ef31abd03eb2d18c861ea7cd2dce93989b7d0c0a503f88b0dc4cd0954743d71ce0d834ec52f54bb607ab7eaac39859987a1b86bb686b3"
    "2ec65709b7eeb84d95d4175243c40341405dc638764a954e8c6f7555e16d0ae310302e12f3f76807d147be0d69c5a26a6afad940e992a839d29745af"
    "c5227d0d878d4865263633935ec229c0ca5d0b65cfec8e0b071a1470d7ffc7be4285a15c2842222b553f1bcf54aff613094696ebb4d491253a498498"
    "508db42085403d7fcf278fbdf71fd2fff93eaf8596b42065e39a72000001bc02ac0200006026a4d0a8000afc020000000000595a";
static const size_t k_random_none_size = 300;
static const uint32_t k_random_none_crc = 0xe01aa2f9u;

// zeros_crc32: 3145728 bytes, crc32 79724fc6
static const char *k_zeros_crc32 =
    "fd377a585a0000016922de360200210116000000742fe5a3ffff11016c5d00006ffdffffa3b7ff473e481572396151b89228e6a38607f9eee41e82d3"
    "2fc53a3c014bb17ec98a8a4d2fa30dd97fa6e38c231153e05918c5758ae277f8b6947f0c6ac0de744964e2e95c53b204d8f7440cab5f0d6d46e9e5c3"
    "7688b79657acb64de1691d6ffb4b88106c42cb883f5c008fd04eaf262894711f3d8f24e1709ea7235fec28cb85d195988a7e2a91f22775f719c00698"
    "4d98fdd8afd5900fc42553f8f591363105a5b0ee6fc1704d470cd19111aaad601dbaceb127185c5986e9665258bee976ac59e4e55b0508f9c7daadfc"
    "fb522b74cd1e5b2042f9dd533df82964093b80cb2a6cdfb53bf0c4bd2e5faa0f3e4b664290130eff1093f8717859f80bcdff9528460fa9fc7cdefb9a"
    "302e56c08f85f38381c065c42553f8f591363105a5b0ee6fc1704d470cd19111aaad601dbaceb127185c5986e9665258bee976ac59e4e55b0508f9c7"
    "daadfcfb522b74cd1e5b2042f9dd533df82964093b80cb2a6cdfb53bf0c4bc4827e6589000ed009900ec7353a7fdbeae7c311a9fb78d316e709ea723"
    "5fec28cb85d195988a7e2a91f22775f719c006984d98fdd8afd5900fc42553f8f591363105a5b0ee6fc1704d470cd19111aaad601dbaceb127185c59"
    "86e9665258bee976ac59e4e55b0508f9c7daadfcfb522b74cd1e5b2042f9dd533df82964093b80cb2a6cdfb53bf0c4bd2e5faa0f3e4b664290130eff"
    "1093f8717859f80bccb0e2d900000000c64f72790001a3048080c0013e5bcc193e300d8b020000000001595a";
static const size_t k_zeros_crc32_size = 3145728;
static const uint32_t k_zeros_crc32_crc = 0x79724fc6u;

// lc0lp2pb0: 30231 bytes, crc32 5899e02a
static const char *k_lc0lp2pb0 =
    "fd377a585a0000016922de360200210116000000742fe5a3e0761609a5120000edd2be4e4a9eaeb0b6c22d3303027258aba453138a68c83d3b04999d"
    "2512e089ad400fbdbe74825b8c79785c0f412e92183667e83a4a5c247a5d8438efaf7d869c0c557902be87da58a2b239dfee9e8db84101362a542852"
    "9cadac181704116c7e774ff586656c4d94079a2d5db6bba75f34a1cf4dad3cedb5a72d497004d858167729af16b8fe4a43d52361e0bb695971e768cf"
    "05206006b4a7675b59689dfeaa5a538fa8249048172701a4f2395be6e407805640df63cd1405b43e8961da6eb9575092150355c277348527d1e9a390"
    "6af40535a07e9c19175538f9e7d2cf3f6f4eac28319ad0be7b9e352a5b6392bfbd5b1308d6f31f9229e8df04a0f55834cad2246abd8320d7a5a0887c"
    "097b01292b71ffe0f817ab561f24477c4e1fd77583656f8162277c0c740b610861b75291fbb570bf90681cb6d46538b1f57397c036a0e4fd3223b0e5"
    "eaaf4f9884206d35a2ad7b542a3db6883502cb84b405e37d263c8afa90eb2738052f95dda2cbd5ecccb310ed458d97bfdc89da3d022f7b39610458ea"
    "e1ba160f47eed02ddc3ae4255378e599db378973747bbf8815a22fc32c8b8bbd32097484556ef3169c008352bd8704c5a7e32c56efa1a50c09af53cc"
    "71ff0bfc38b72cfb00676ae51bd4d7d697edd63bd6ceb59de540238ef9f73a8619585efb76c9b2d66f8c95d73c6d11058645d767d41d354ca8e55876"
    "11892c8b4388b32fedf341f50b43ef3ef77445003ccf71098d3f4c6add0c25f24e09de30565f962ac16784d78ac2bacde287d5f5561770885910844b"
    "1078bf794e222d6acd6feaa2378e7ec0d219feba65e2485463b0397a741c0775bfbc2bdc2740ddd306c7740a6cffa49a54b144f277ff10f69a87e726"
    "3c59bd292bce45106424d4e33ba4173b26b6275bfd8004d9c3551812952b434514ad013a5a542e9bc350051e946949478d4b1abad2b782a90d58da14"
    "cfd82309b502b5a6187e791ff2f56d60ebb05d5f4969c582e82a58a54db48be1a4b7c7b6cbb896dff9a3e7cc99e1246e80b4b852a873e03f9ca36328"
    "133c274eb475443a90fb12af3bd20a5d8937972ecac9ef9fa0f6a4d7d057fe547a5f5f177a0f8e4a50ffb1b45d6dcdf7e314535a7555a8138789e475"
    "f5ad73099c56847638a6a11b9b4bd0c98c3134e4c6c479149d5e45b638485bb6b0690afd790c57380b5752d3afe51848c2118bf315201c34cb3f9c9f"
    "3d2ae65fd22063d791d15307b73d0b0ce52199b97e8c99f8b463411f9124084a0e118b7a65d687ab1b088e7ae498eb877e9ac6fbedcc8d86bb78fa36"
    "edfd6a7f111b21bf6659d24af02e6811af38fb80b34d8cecbd9db7d29468531ab49aee15f156de961db46a6a5e9d5cec00a915e9d92df5f75c1a95f4"
    "6a47a1d0cefcf5c8a86db2acd97bdd4b428b3c41c153b1e6741618f0007ab89cf5f2f9690bbda0b18726083f132690b2c4718d2f13890060b31c50d2"
    "d909da53565a4e68c6287eb8afffd94807ac7ef9022865b4d803046b8a892332c72697b22f32c8fc0423fc7ce97b5b368ca549f4e84b85007122a661"
    "be21477e9c62557e032b671eb5535b370d3e1f2599666a4192b4ce16513ec2b90cfb62845e0b33fae3a0d52bb3fce53a2f3b8c87c1da38e9216e979a"
    "27aaf895f09e948b5217af9ddcff531e462cc943b05c5afa2d4e100608b20d07f913038cd9b3877a51fbfb5af95c16dae7f16065d27e788ef30feff9"
    "6b1e4f8c602052b358dc054e94f0c0b19cf1042a5987cab2aa606667df2fa8951dcca6729b22b6926c745951c64de299c138ffaf6bf355677f61579d"
    "69bac88fd910f0a325bc0cf91d72d288481a8f0bdf51108451020fe779d76538ec62b99945bf0cef1ea5318b00c4a4d68c5e860340f24d4c3888fcbe"
    "8884ffb53a94f2993890e5755c63075f87ba544476116558a217dd7809ee829f887f52bf17635ffa55ce4a467f253c939ab3f631effd383e02bf5ecd"
    "19c18c2ba9b11a3a714d397ca62c27adfe3c1172fe1096c9ffc474184b73823a363f435a4d6318a670d3931b21e1790d4e0beece05c91565e11c814e"
    "20e22b6bd43a9ae2385308e17298a83d46c6bc296c56ace9b60ff18d0075464d24447f78d435db0fcf097fac0b0e8b796f4f295d74f7acb529fc7307"
    "4e007cec2b5e39647e9c80f3d64554fcab93c6cc9fb49ad0549f2f0cfd8638ebc1da48c649ccf19c8f5c75197528e3c377ed0019862669e3f769ea1f"
    "64b4e7aff12370bb2fc758446b1e75be8f9ea4132438f4c87ebe49407eab4b6e5064fa7c81f6c473e90a60c2bef7b61d90b97dc0b6cfd9f25191e057"
    "c58b6c90935af85d8a0331de92cc488f1fad31979967b38902c328dd00a80e29e3f8d9e12305fd0095897954478df43a455dfe0f6c16214247fb2ecb"
    "8f5d916aba6ec226bcc178068d3b5dbe0741d0de8d98db42e2e117ac0b8e857b2ed4b9257bfbd8b84254202abf2ae94af41f0ff832e79c09e06c36d5"
    "db9ac9dde60485f99d3f2ae38f1c600d25c70a0c8df5fbd417cb0c916dac7054a6796299d9ecb02aa032c9c43fcab8002d156542cee34872f86b85c7"
    "c3f12a2b8e4340652e86fdcf39db6d635ccfa394eddcebd293d747a0a9b3ba8254163d9ad465b54546c3b385f83b7d40127c5c648b2df785baa9ae2e"
    "d19fdf1e290a42fad7c62fc86b391c163028b856bb6fe5d40d26b5662394deacf5f9055c70bd4ec939f03d05cbb08ff1662f0778e7e4ba489599eae1"
    "f3ed384f957768a371d358b0b4c71f0a918f94f825b9fcdb7cead31cbcbf8bf15fd22ebfdf74b2fee241d425408f941842ccd5320b2b0b1a6b667bbb"
    "f7d1ff08f10fd10bb8e2aec40dc03490420525949564c088576e830c9da4dcdcb069511cd50ad4546a2fd65240b2d5a9000f04952c20b0ec39c00727"
    "7e12db53020a22e38ed3c6d5e7aa9cd5f1081433b317b82f95eb30953ba3e6303601b662aac04cb9f516137b475b1b9d744bf7f572593f85ed0815b4"
    "c207c5bcb60e93a5c9a45a48e4313e6038ce3dd6d1ea028e287951b8f68ca4d28c7658a88e01e3425e36407b4c78f3fb42847507baa14c8e447419d7"
    "d23f371be57b128303ee188a4ed5e932ffc7691a4d0d5515f660523491f0c929b8962da02403c7d02cc3c330d68d81329c6861ddbb1b574c96911680"
    "b66b256f1dd493c6100519bf1018076790a348b2d0497482077bbd023e03ac42ab75c190a7e478311e002cc2b62ae982d62bea8bf9d9bc78c302e4cf"
    "f4b233005fbfb7fc91d5fd6aad25c2ceb8b6b716c98b1d4db61032963c43066f3ca651f4ec200c110303a5379bfa5d5adf3f0d2ae7ed1d25c0fa8573"
    "bbf3ca90b56a1b617c114db23c8233c5fcd328302d6a9ddd277f5f41304ce785c7a73107ff874265eaf1df16a574261befd47f4646574bd4722f02af"
    "fe556a7eca9bd987bc0d87eba8715c9c19c2b69acb5ac7fabc0f2df09da3c710886c4f258e64e2d2000000002ae099580001bd1397ec0100bcf835db"
    "3e300d8b020000000001595a";
static const size_t k_lc0lp2pb0_size = 30231;
static const uint32_t k_lc0lp2pb0_crc = 0x5899e02au;

// two_streams: 270 bytes, crc32 67343e7e
static const char *k_two_streams =
    "fd377a585a000004e6d6b4460200210116000000742fe5a3e0008100135d00331a4aac0c72c1ce317750599a6423658040000000049eba91ec9f27d3"
    "00012f8201000000a9e73546b1c467fb020000000004595a00000000fd377a585a000004e6d6b4460200210116000000742fe5a3e0008b00155d0039"
    "994891b1699607ee101c4f35103d3c9f9e65000000000000c6c9285475002ba50001318c01000000233ad9c0b1c467fb020000000004595a";
static const size_t k_two_streams_size = 270;
static const uint32_t k_two_streams_crc = 0x67343e7eu;

static std::vector<uint8_t> unhex(const char *s)
{
    std::vector<uint8_t> out;
    std::string t(s);
    for (size_t i = 0; i + 1 < t.size(); i += 2) out.push_back(static_cast<uint8_t>(std::stoi(t.substr(i, 2), nullptr, 16)));
    return out;
}

static void vector(const char *name, const char *hex, size_t size, uint32_t crc)
{
    std::vector<uint8_t> out;
    std::string error;
    const bool ok = R::xzDecode(unhex(hex), out, error);
    CHECK(ok, std::string(name) + ": " + error);
    CHECK(out.size() == size, std::string(name) + ": size " + std::to_string(out.size()));
    CHECK(R::crc32(out.data(), out.size()) == crc, std::string(name) + ": data");
}

static void refused(const std::vector<uint8_t> &in, const std::string &what)
{
    std::vector<uint8_t> out;
    std::string error;
    CHECK(!R::xzDecode(in, out, error) && !error.empty(), "refused: " + what);
}

// the planner's OTBM writer, by hand: props escaped
static void props(std::vector<uint8_t> &b, std::initializer_list<uint8_t> bytes)
{
    for (uint8_t c : bytes) {
        if (c == 0xFD || c == 0xFE || c == 0xFF) b.push_back(0xFD);
        b.push_back(c);
    }
}

static std::vector<uint8_t> chunk(bool withTele)
{
    std::vector<uint8_t> b = {0, 0, 0, 0, 0xFE, 0};
    props(b, {2, 0, 0, 0, 0, 1, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0});
    b.insert(b.end(), {0xFE, 2});
    props(b, {1, 3, 0, 'a', 'b', 'c'});
    b.insert(b.end(), {0xFE, 4});
    props(b, {0x00, 0x7D, 0x00, 0x7D, 7});  // area 32000, 32000, 7
    // tile (32000+3, 32000+1): flags 1 (protection zone), ground 0x01FE (escaped byte 0xFE)
    b.insert(b.end(), {0xFE, 5});
    props(b, {3, 1, 3, 1, 0, 0, 0, 9, 0xFE, 0x01});
    b.insert(b.end(), {0xFE, 6});
    props(b, {0x10, 0x27, 4, 0xE8, 0x03});  // item 10000, aid 1000
    b.push_back(0xFF);
    if (withTele) {
        b.insert(b.end(), {0xFE, 6});
        props(b, {0x11, 0x27, 8, 0x01, 0x7D, 0x02, 0x7D, 8});  // teleport to 32001, 32002, 8
        b.push_back(0xFF);
    }
    b.push_back(0xFF);
    // tile (32000, 32000) ground 400
    b.insert(b.end(), {0xFE, 5});
    props(b, {0, 0, 9, 0x90, 0x01});
    b.push_back(0xFF);
    b.push_back(0xFF);  // area
    b.insert(b.end(), {0xFE, 12, 0xFF, 0xFE, 15, 0xFF});
    b.push_back(0xFF);  // map data
    b.push_back(0xFF);  // root
    return b;
}

static std::vector<uint8_t> readFile(const std::string &path)
{
    std::ifstream f(path, std::ios::binary);
    return std::vector<uint8_t>((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
}

int main()
{
    // checksums: the standard check values of "123456789"
    const uint8_t nine[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    CHECK(R::crc32(nine, 9) == 0xCBF43926u, "crc32 check value");
    CHECK(R::crc64(nine, 9) == 0x995DC9BBDF1939FAull, "crc64 check value");

    // the encoder's streams
    vector("small_crc64", k_small_crc64, k_small_crc64_size, k_small_crc64_crc);
    vector("random_none", k_random_none, k_random_none_size, k_random_none_crc);
    vector("zeros_crc32", k_zeros_crc32, k_zeros_crc32_size, k_zeros_crc32_crc);
    vector("lc0lp2pb0", k_lc0lp2pb0, k_lc0lp2pb0_size, k_lc0lp2pb0_crc);
    vector("two_streams", k_two_streams, k_two_streams_size, k_two_streams_crc);

    // damaged streams
    const std::vector<uint8_t> good = unhex(k_small_crc64);
    refused({}, "empty");
    refused(std::vector<uint8_t>(good.begin(), good.begin() + 40), "cut in the block");
    refused(std::vector<uint8_t>(good.begin(), good.end() - 3), "cut footer");
    for (size_t at : {size_t(2), size_t(7), size_t(13), good.size() / 2, good.size() - 30, good.size() - 9}) {
        std::vector<uint8_t> bad = good;
        bad[at] ^= 0x41;
        refused(bad, "a byte changed at " + std::to_string(at));
    }
    {
        std::vector<uint8_t> extra = good;
        extra.push_back(1);
        refused(extra, "a stray byte after the stream");
        std::vector<uint8_t> pad = good;
        pad.insert(pad.end(), {0, 0, 0, 0});
        std::vector<uint8_t> out;
        std::string error;
        CHECK(R::xzDecode(pad, out, error) && out.size() == k_small_crc64_size, "stream padding at the end: " + error);
    }

    // the planner OTBM
    std::vector<R::Tile> tiles;
    std::string error;
    CHECK(R::readChunk(chunk(true), tiles, error), "read a chunk: " + error);
    CHECK(tiles.size() == 2, "two tiles");
    if (tiles.size() == 2) {
        CHECK(tiles[0].x == 32003 && tiles[0].y == 32001 && tiles[0].z == 7, "tile place");
        CHECK(tiles[0].flags == 1 && tiles[0].ground == 0x01FE, "flags and an escaped ground id");
        CHECK(tiles[0].items.size() == 2 && tiles[0].items[0].id == 10000 && tiles[0].items[0].aid == 1000, "item and its action id");
        CHECK(tiles[0].items.size() == 2 && tiles[0].items[1].tele && tiles[0].items[1].tx == 32001 && tiles[0].items[1].ty == 32002
                  && tiles[0].items[1].tz == 8,
              "teleport destination");
        CHECK(tiles[1].x == 32000 && tiles[1].ground == 400 && tiles[1].items.empty(), "a ground only tile");
    }
    {
        std::vector<uint8_t> b = chunk(false);
        b.pop_back();
        CHECK(!R::readChunk(b, tiles, error) && error.find("not closed") != std::string::npos, "an open root: " + error);
        b = chunk(false);
        b.push_back(0);
        CHECK(!R::readChunk(b, tiles, error), "bytes after the root");
        b = chunk(false);
        for (size_t i = 0; i + 1 < b.size(); ++i)
            if (b[i] == 0xFE && b[i + 1] == 6) {
                b[i + 1] = 7;
                break;
            }
        CHECK(!R::readChunk(b, tiles, error) && error.find("unknown node type 7") != std::string::npos, "an unknown node: " + error);
        b = chunk(false);
        for (size_t i = 0; i + 1 < b.size(); ++i)
            if (b[i] == 0xFE && b[i + 1] == 6) {
                b[i + 4] = 0x0E;  // attribute 14 on the item
                break;
            }
        CHECK(!R::readChunk(b, tiles, error) && error.find("unknown item attribute") != std::string::npos, "an unknown attribute: " + error);
        CHECK(!R::readChunk({1, 2, 3}, tiles, error), "not an OTBM file");
    }

    // overlay: replaces the same place, adds the others, sorted by floor, row, column
    std::vector<R::Tile> base(3), over(2);
    base[0].x = 10; base[0].y = 10; base[0].z = 7; base[0].ground = 1;
    base[1].x = 11; base[1].y = 10; base[1].z = 7; base[1].ground = 2;
    base[2].x = 10; base[2].y = 12; base[2].z = 7; base[2].ground = 3;
    over[0].x = 11; over[0].y = 10; over[0].z = 7; over[0].ground = 9;
    over[1].x = 12; over[1].y = 11; over[1].z = 6; over[1].ground = 8;
    const std::vector<R::Tile> merged = R::overlay(base, over);
    CHECK(merged.size() == 4, "overlay size");
    if (merged.size() == 4) {
        CHECK(merged[0].z == 6 && merged[0].ground == 8, "overlay: floor 6 first");
        CHECK(merged[2].x == 11 && merged[2].ground == 9, "overlay: the overlay tile wins");
    }

    // turns: a 3 x 2 box
    std::vector<R::Tile> box;
    for (int y = 0; y < 2; ++y)
        for (int x = 0; x < 3; ++x) {
            R::Tile t;
            t.x = 100 + x;
            t.y = 200 + y;
            t.z = 7;
            t.ground = static_cast<uint16_t>(1 + x + 3 * y);
            box.push_back(t);
        }
    int ox = 0, oy = 0;
    R::turn(0, 0, 3, 2, 1, ox, oy);
    CHECK(ox == 1 && oy == 0, "a quarter turn moves the top left to the top right");
    R::turn(2, 0, 3, 2, 1, ox, oy);
    CHECK(ox == 1 && oy == 2, "the top right goes to the bottom right");
    R::turn(2, 1, 3, 2, 2, ox, oy);
    CHECK(ox == 0 && oy == 0, "a half turn");
    R::turn(0, 0, 3, 2, 3, ox, oy);
    CHECK(ox == 0 && oy == 2, "three quarters");
    R::turn(1, 1, 3, 2, -1, ox, oy);
    int ax = 0, ay = 0;
    R::turn(1, 1, 3, 2, 3, ax, ay);
    CHECK(ox == ax && oy == ay, "a turn back is three turns on");
    const std::vector<R::Tile> t1 = R::turned(box, 1);
    const R::Bounds b1 = R::bounds(t1);
    CHECK(b1.x0 == 0 && b1.y0 == 0 && b1.width() == 2 && b1.height() == 3 && b1.z0 == 0, "a turned box is 2 x 3 from 0");
    const std::vector<R::Tile> t4 = R::turned(R::turned(R::turned(R::turned(box, 1), 1), 1), 1);
    bool same = t4.size() == box.size();
    for (size_t i = 0; same && i < box.size(); ++i) same = t4[i].x == box[i].x - 100 && t4[i].y == box[i].y - 200 && t4[i].ground == box[i].ground;
    CHECK(same, "four turns are no turn");
    R::placeOffsets(5, 4, ox, oy);
    CHECK(ox == -2 && oy == -2, "the middle under the cursor");

    // preview grid: top first, the ground last
    box[4].items.push_back({});
    box[4].items.back().id = 77;
    box[4].items.push_back({});
    box[4].items.back().id = 78;
    const R::Bounds bb = R::bounds(box);
    const auto grid = R::topIds(box, bb, 7);
    CHECK(grid.size() == 6 && grid[4].size() == 3 && grid[4][0] == 78 && grid[4][2] == 5, "preview cell top down");
    CHECK(R::topIds(box, bb, 6)[0].empty(), "another floor is empty");

    // entries
    R::Entry e;
    CHECK(R::entryFromJson(R"({"schema": "chaos-area-import/1", "kind": "room", "id": "molten_altar", "name": "Molten Altar",
        "size": [58, 37], "floors": 1, "origin": {"x": 33000, "y": 31000, "z": 8}, "level": [600, 900],
        "chunk": "molten_altar.otbm.xz", "overlay": {"chunk": "molten_altar_arena.otbm.xz"}})",
                             e, error),
          "a room: " + error);
    CHECK(e.kind == R::Kind::Room && e.w == 58 && e.h == 37 && e.oz == 8 && e.levelMin == 600 && e.placeable()
              && e.overlayChunk == "molten_altar_arena.otbm.xz",
          "room fields");
    CHECK(R::entryFromJson(R"({"schema": "chaos-area-plan/1", "id": "river_hunt", "size": [80, 60]})", e, error) && e.kind == R::Kind::Plan
              && !e.placeable(),
          "a plan has no tiles");
    CHECK(R::entryFromJson(R"({"schema": "chaos-area-import/1", "id": "h", "chunk": "h.otbm.xz"})", e, error) && e.kind == R::Kind::Hunt,
          "a hunt");
    CHECK(!R::entryFromJson(R"({"schema": "chaos-area-import/1", "id": "h", "chunk": "../h.otbm.xz"})", e, error), "a chunk outside imports");
    CHECK(!R::entryFromJson(R"({"schema": "chaos-area-import/1", "id": "h", "chunk": "h.otbm"})", e, error), "a chunk that is not xz");
    CHECK(!R::entryFromJson(R"({"schema": "other", "id": "h"})", e, error), "another schema");
    CHECK(!R::entryFromJson(R"([1, 2])", e, error), "not an object");
    CHECK(!R::entryFromJson(R"({"schema": "chaos-area-plan/1"})", e, error), "no id");

    // the committed chunks, when run from the repository root
    const std::string dir = "server/tools/areaplan/imports/";
    if (DIR *d = opendir(dir.c_str())) {
        int read = 0;
        while (dirent *ent = readdir(d)) {
            const std::string name = ent->d_name;
            if (!R::chunkName(name)) continue;
            std::vector<uint8_t> raw;
            std::string err;
            const bool ok = R::xzDecode(readFile(dir + name), raw, err);
            CHECK(ok, name + ": " + err);
            if (!ok) continue;
            std::vector<R::Tile> ts;
            CHECK(R::readChunk(raw, ts, err) && !ts.empty(), name + ": " + err);
            ++read;
        }
        closedir(d);
        std::printf("read %d committed chunks\n", read);
        CHECK(read > 0, "the imports folder holds chunks");
    }

    if (fails) {
        std::printf("%d failure(s)\n", fails);
        return 1;
    }
    std::printf("room library core: all checks pass\n");
    return 0;
}
