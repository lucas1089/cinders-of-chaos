// Test of editor/core/cinderscoop.h (live co-op mapping, O940, patch 0250).
//
//   d=$(mktemp -d); awk '$0 == "+++ b/editor/core/cinderscoop.h" {p=1; next} p&&/^(diff |--- )/{p=0}
//     p&&/^\+/{print substr($0, 2)}' mapeditor/patches/0250-coop-core.patch > $d/cinderscoop.h   (one line)
//   g++ -std=c++17 -Wall -Wextra -Werror -I $d mapeditor/tools/coop_core_test.cpp -o $d/t && $d/t
//
// The hashes against their published vectors; frames and payloads round trip and every malformed one is refused;
// a host and clients in memory: the password challenge (never on the wire), the map in chunks, edits in the host's
// order, a conflict re-based and corrected, read-only users and locks refused, kick and ban, full, the tries limit,
// presence, chat bubbles, history; random frames do not crash either side; then the same over real TCP sockets on
// the loopback (POSIX), when the machine allows it.
#include "cinderscoop.h"

#include <cstdio>
#include <cstdlib>
#include <random>

#if defined(__unix__) || defined(__APPLE__)
#include <arpa/inet.h>
#include <cerrno>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#define COOP_TEST_SOCKETS 1
#endif

namespace cc = cinders_coop;

static int g_failed = 0, g_checks = 0;
#define CHECK(cond)                                                                                                    \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(cond)) {                                                                                                 \
            ++g_failed;                                                                                                \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                                               \
        }                                                                                                              \
    } while (0)

static cc::Random seeded(uint32_t seed)
{
    auto gen = std::make_shared<std::mt19937>(seed);
    return [gen](uint8_t *p, size_t n) {
        for (size_t i = 0; i < n; ++i) p[i] = static_cast<uint8_t>((*gen)() & 0xFF);
    };
}

// ---------------------------------------------------------------------------------------------------------------

static void testHashes()
{
    CHECK(cc::hex(cc::str(cc::sha256(""))) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    CHECK(cc::hex(cc::str(cc::sha256("abc"))) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    CHECK(cc::hex(cc::str(cc::sha256("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq")))
          == "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    cc::Sha256 s; // fed in odd pieces across the 64 byte blocks
    const std::string million(1000000, 'a');
    for (size_t i = 0; i < million.size(); i += 777) s.update(million.data() + i, std::min<size_t>(777, million.size() - i));
    CHECK(cc::hex(cc::str(s.finish())) == "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    // RFC 4231 cases 2 and 6 (a key longer than a block)
    CHECK(cc::hex(cc::str(cc::hmacSha256("Jefe", "what do ya want for nothing?")))
          == "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843");
    CHECK(cc::hex(cc::str(cc::hmacSha256(std::string(131, '\xaa'), "Test Using Larger Than Block-Size Key - Hash Key First")))
          == "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54");
    // RFC 7914 section 11 (first block) and the c = 2 vector
    CHECK(cc::hex(cc::str(cc::pbkdf2("passwd", "salt", 1))) == "55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc");
    CHECK(cc::hex(cc::str(cc::pbkdf2("password", "salt", 2))) == "ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43");
    CHECK(cc::sameBytes("abc", "abc") && !cc::sameBytes("abc", "abd") && !cc::sameBytes("abc", "ab"));
    CHECK(cc::tileHash("") == 1469598103934665603ull);
    CHECK(cc::tileHash("a") != cc::tileHash("b"));
}

static void testFrames()
{
    cc::Writer w;
    w.u8(1);
    w.u16(0xBEEF);
    w.u32(0xDEADBEEF);
    w.u64(0x0102030405060708ull);
    w.s16("név");
    w.b32(std::string("\0x\0", 3));
    cc::Reader r(w.bytes());
    CHECK(r.u8() == 1 && r.u16() == 0xBEEF && r.u32() == 0xDEADBEEF && r.u64() == 0x0102030405060708ull);
    CHECK(r.s16(10) == "név");
    CHECK(r.b32(10) == std::string("\0x\0", 3));
    CHECK(r.done());
    const std::string four = w.bytes().substr(0, 4);
    cc::Reader short_(four);
    short_.u8();
    short_.u32(); // one byte missing
    CHECK(!short_.ok());
    cc::Reader big(w.bytes());
    big.raw(15);
    CHECK(big.s16(2).empty() && !big.ok()); // a string over its limit

    // whole frames out of bytes fed one at a time
    const std::string a = cc::frame(cc::Type::Chat, "hello"), b = cc::frame(cc::Type::Ping, "");
    cc::FrameReader fr;
    const std::string both = a + b;
    int got = 0;
    cc::Frame f;
    for (char c : both) {
        fr.feed(&c, 1);
        while (fr.next(f)) {
            ++got;
            CHECK((got == 1 && f.type == cc::Type::Chat && f.payload == "hello") || (got == 2 && f.type == cc::Type::Ping && f.payload.empty()));
        }
    }
    CHECK(got == 2 && fr.error() == cc::StreamError::None && fr.buffered() == 0);

    auto refusedAs = [](std::string bytes, cc::StreamError want) {
        cc::FrameReader x;
        x.feed(bytes);
        cc::Frame y;
        const bool any = x.next(y);
        x.feed("more");
        return !any && !x.next(y) && x.error() == want;
    };
    std::string bad = a;
    bad[0] = 'X';
    CHECK(refusedAs(bad, cc::StreamError::Magic));
    bad = a;
    bad[2] = 9;
    CHECK(refusedAs(bad, cc::StreamError::Version));
    bad = a;
    bad[3] = 0;
    CHECK(refusedAs(bad, cc::StreamError::Type));
    bad[3] = static_cast<char>(static_cast<uint8_t>(cc::Type::Last) + 1);
    CHECK(refusedAs(bad, cc::StreamError::Type));
    bad = a;
    bad[4] = 0x01; // 16 MiB + 5
    CHECK(refusedAs(bad, cc::StreamError::Size));
    std::string max = cc::frame(cc::Type::Chat, "");
    max[4] = 0x01;
    max[5] = max[6] = max[7] = 0; // exactly the limit: waits for the bytes
    cc::FrameReader ok;
    ok.feed(max);
    CHECK(!ok.next(f) && ok.error() == cc::StreamError::None);
}

static void testBundleAndNames()
{
    std::vector<cc::BundleFile> files = {{"map.otbm", std::string("\x00\x01\x02", 3)}, {"map.spawn.xml", "<spawns/>"}, {"map.house.xml", ""}};
    std::vector<cc::BundleFile> back;
    CHECK(cc::decodeBundle(cc::encodeBundle(files), back) && back.size() == 3 && back[0].bytes == files[0].bytes && back[1].name == "map.spawn.xml");
    for (const char *name : {"../map.otbm", "a/b", "a\\b", ".hidden", "", "c:x"}) {
        std::vector<cc::BundleFile> one = {{name, "x"}};
        CHECK(!cc::decodeBundle(cc::encodeBundle(one), back));
    }
    std::vector<cc::BundleFile> twice = {{"a", "1"}, {"a", "2"}};
    CHECK(!cc::decodeBundle(cc::encodeBundle(twice), back));
    std::vector<cc::BundleFile> nine(9, {"x", ""});
    for (int i = 0; i < 9; ++i) nine[static_cast<size_t>(i)].name = "f" + std::to_string(i);
    CHECK(!cc::decodeBundle(cc::encodeBundle(nine), back));
    CHECK(!cc::decodeBundle(cc::encodeBundle(files) + "x", back) && back.empty());
    CHECK(!cc::decodeBundle(cc::encodeBundle(files).substr(0, 10), back));
    CHECK(!cc::decodeBundle("", back));

    std::string n = "  Ana  ";
    CHECK(cc::cleanName(n) && n == "Ana");
    n = "Jo\xC3\xA3o";
    CHECK(cc::cleanName(n));
    for (std::string bad : {std::string(""), std::string("   "), std::string("a\nb"), std::string(33, 'x'), std::string("\xC3"), std::string("\xff\xfe")})
        CHECK(!cc::cleanName(bad));
    CHECK(cc::cleanChat("hi\x01\n there") == "hi there");
    const std::string longChat = cc::cleanChat(std::string(499, 'a') + "\xC3\xA3\xC3\xA3");
    CHECK(longChat.size() <= cc::kMaxChat && longChat.size() == 499); // a letter is never cut in half

    cc::HostConfig hc;
    CHECK(cc::validHostConfig(hc));
    hc.port = 80;
    CHECK(!cc::validHostConfig(hc));
    hc = cc::HostConfig();
    hc.maxUsers = 33;
    CHECK(!cc::validHostConfig(hc));
    hc = cc::HostConfig();
    hc.password = std::string(129, 'p');
    CHECK(!cc::validHostConfig(hc));
}

// ---------------------------------------------------------------------------------------------------------------
// a host and clients in memory

using Map = std::map<uint64_t, std::string>;

static std::string readTile(const Map &m, int x, int y, int z)
{
    const auto it = m.find(cc::posKey(x, y, z));
    return it == m.end() ? std::string() : it->second;
}

static void writeTile(Map &m, const cc::TileState &t)
{
    if (t.blob.empty()) m.erase(cc::posKey(t.x, t.y, t.z));
    else m[cc::posKey(t.x, t.y, t.z)] = t.blob;
}

static std::string packMap(const Map &m)
{
    cc::Writer w;
    w.u32(static_cast<uint32_t>(m.size()));
    for (const auto &kv : m) {
        w.u64(kv.first);
        w.b32(kv.second);
    }
    return cc::encodeBundle({{"map.otbm", w.bytes()}});
}

static bool unpackMap(const std::string &bytes, Map &m)
{
    std::vector<cc::BundleFile> files;
    if (!cc::decodeBundle(bytes, files) || files.size() != 1) return false;
    cc::Reader r(files[0].bytes);
    const uint32_t n = r.u32();
    m.clear();
    for (uint32_t i = 0; i < n && r.ok(); ++i) {
        const uint64_t k = r.u64();
        m[k] = r.b32(static_cast<size_t>(cc::kMaxMapBytes));
    }
    return r.done();
}

struct Peer {
    std::unique_ptr<cc::Client> client;
    Map map;
    int conn = 0;
    std::string addr;
    bool open = false;
    std::vector<cc::Event> events;
    std::deque<std::string> inbox;  // host -> client bytes not yet delivered
    std::deque<std::string> outbox; // client -> host bytes not yet delivered
    bool closeAfterOut = false;
};

struct Net {
    Map hostMap;
    std::unique_ptr<cc::Host> host;
    std::vector<std::unique_ptr<Peer>> peers;
    std::vector<cc::Event> hostEvents;
    int64_t now = 1000;
    int nextConn = 10;
    bool autoLoad = true; // a client opens the map as soon as it arrives

    explicit Net(cc::HostConfig cfg = cc::HostConfig())
    {
        if (cfg.iterations == cc::kIterations) cfg.iterations = 200; // fast in the test
        host = std::make_unique<cc::Host>(cfg, seeded(7), [this](int x, int y, int z) { return readTile(hostMap, x, y, z); });
    }

    Peer *find(int conn)
    {
        for (auto &p : peers)
            if (p->conn == conn) return p.get();
        return nullptr;
    }

    void hostStep(cc::Step s)
    {
        for (cc::Out &o : s.out) {
            if (o.conn == cc::kAll) {
                for (auto &p : peers)
                    if (p->open && p->conn != o.except && host->inSession(p->conn)) p->inbox.push_back(o.bytes);
                continue;
            }
            Peer *p = find(o.conn);
            if (!p) continue;
            if (!o.bytes.empty()) p->inbox.push_back(o.bytes);
            if (o.close) p->inbox.push_back(std::string()); // the close after the bytes
        }
        // the events after the bytes of the step (the map goes after the welcome)
        for (cc::Event &e : s.events) {
            if (e.kind == cc::EventKind::WriteHost)
                for (const cc::TileState &t : e.tiles) writeTile(hostMap, t);
            if (e.kind == cc::EventKind::NeedMap) hostStep(host->sendMap(e.conn, packMap(hostMap)));
            hostEvents.push_back(e);
        }
    }

    void clientStep(Peer &p, cc::Step s)
    {
        for (cc::Event &e : s.events) {
            if (e.kind == cc::EventKind::ApplyTiles || e.kind == cc::EventKind::CorrectTiles)
                for (const cc::TileState &t : e.tiles) writeTile(p.map, t);
            if (e.kind == cc::EventKind::MapReady) {
                CHECK(unpackMap(e.bytes, p.map));
                if (autoLoad) {
                    p.events.push_back(e);
                    clientStep(p, p.client->mapLoaded());
                    continue;
                }
            }
            p.events.push_back(e);
        }
        for (cc::Out &o : s.out) {
            if (!o.bytes.empty()) p.outbox.push_back(o.bytes);
            if (o.close) p.closeAfterOut = true;
        }
    }

    Peer &join(const std::string &name, const std::string &password, bool readOnly = false, const std::string &addr = "10.0.0.2")
    {
        auto p = std::make_unique<Peer>();
        p->client = std::make_unique<cc::Client>(cc::ClientConfig{name, password, readOnly}, seeded(static_cast<uint32_t>(nextConn)));
        p->conn = nextConn++;
        p->addr = addr;
        p->open = true;
        Peer &ref = *p;
        peers.push_back(std::move(p));
        hostStep(host->connected(ref.conn, addr, now));
        if (ref.open) ref.outbox.push_back(ref.client->start());
        run();
        return ref;
    }

    // delivers until nothing moves
    void run()
    {
        for (int round = 0; round < 10000; ++round) {
            bool moved = false;
            for (size_t i = 0; i < peers.size(); ++i) {
                Peer &p = *peers[i];
                while (!p.outbox.empty() && p.open) {
                    const std::string b = p.outbox.front();
                    p.outbox.pop_front();
                    hostStep(host->received(p.conn, b.data(), b.size(), now));
                    moved = true;
                }
                if (p.closeAfterOut && p.open && p.outbox.empty()) {
                    p.open = false;
                    hostStep(host->disconnected(p.conn));
                    moved = true;
                }
                while (!p.inbox.empty() && p.open) {
                    const std::string b = p.inbox.front();
                    p.inbox.pop_front();
                    moved = true;
                    if (b.empty()) { // the host closed it
                        p.open = false;
                        clientStep(p, p.client->lost());
                        hostStep(host->disconnected(p.conn));
                        break;
                    }
                    clientStep(p, p.client->received(b.data(), b.size(), now));
                }
            }
            if (!moved) return;
        }
        CHECK(!"the network never settled");
    }

    // an undo step of a client: tiles set to new blobs, each with its state before
    cc::Refusal edit(Peer &p, std::vector<std::pair<std::array<int, 3>, std::string>> tiles, bool deliver = true)
    {
        std::vector<cc::TileEdit> edits;
        for (auto &t : tiles) {
            cc::TileEdit e;
            e.x = t.first[0];
            e.y = t.first[1];
            e.z = t.first[2];
            e.before = cc::tileHash(readTile(p.map, e.x, e.y, e.z));
            e.after = t.second;
            edits.push_back(e);
        }
        cc::Refusal why = cc::Refusal::None;
        cc::Step s = p.client->localEdit(edits, &why);
        if (why == cc::Refusal::None)
            for (const cc::TileEdit &e : edits) writeTile(p.map, {e.x, e.y, e.z, e.after}); // optimistic, like the editor
        clientStep(p, std::move(s));
        if (deliver) run();
        return why;
    }

    void hostEdit(std::vector<std::pair<std::array<int, 3>, std::string>> tiles)
    {
        std::vector<cc::TileState> st;
        for (auto &t : tiles) {
            st.push_back({t.first[0], t.first[1], t.first[2], t.second});
            writeTile(hostMap, st.back());
        }
        hostStep(host->localEdit(st));
        run();
    }

    // raw bytes from a client, as if it were another program
    void raw(Peer &p, cc::Type t, const std::string &payload)
    {
        p.outbox.push_back(cc::frame(t, payload));
        run();
    }

    bool sameEverywhere()
    {
        for (auto &p : peers)
            if (p->open && p->client->state() == cc::ClientState::Live && p->map != hostMap) return false;
        return true;
    }
};

static int countEvents(const std::vector<cc::Event> &ev, cc::EventKind k)
{
    int n = 0;
    for (const cc::Event &e : ev)
        if (e.kind == k) ++n;
    return n;
}

static const cc::Event *lastEvent(const std::vector<cc::Event> &ev, cc::EventKind k)
{
    for (auto it = ev.rbegin(); it != ev.rend(); ++it)
        if (it->kind == k) return &*it;
    return nullptr;
}

static void testJoinAndPassword()
{
    cc::HostConfig cfg;
    cfg.password = "s3cret";
    cfg.name = "Lucas";
    Net net(cfg);
    for (int i = 0; i < 300; ++i) net.hostMap[cc::posKey(100 + i % 20, 200 + i / 20, 7)] = "ground" + std::to_string(i);
    Peer &a = net.join("Ana", "s3cret");
    CHECK(a.client->state() == cc::ClientState::Live);
    CHECK(a.client->me() == 2 && a.client->users().size() == 2 && a.client->users().at(1).name == "Lucas" && a.client->users().at(1).host);
    CHECK(a.map == net.hostMap);
    CHECK(countEvents(a.events, cc::EventKind::MapReady) == 1);
    CHECK(net.host->users().size() == 2 && net.host->users().at(2).name == "Ana");

    // nothing of the password crosses the wire: watch every frame of a fresh join
    {
        Net spy(cfg);
        auto p = std::make_unique<Peer>();
        p->client = std::make_unique<cc::Client>(cc::ClientConfig{"Bia", "s3cret", false}, seeded(3));
        p->conn = 1;
        p->open = true;
        std::string wire = p->client->start();
        spy.peers.push_back(std::move(p));
        Peer &bia = *spy.peers.back();
        spy.hostStep(spy.host->connected(1, "10.0.0.9", 0));
        spy.hostStep(spy.host->received(1, wire.data(), wire.size(), 0));
        std::string all = wire;
        for (int i = 0; i < 4; ++i) {
            std::string in;
            for (auto &b : bia.inbox) in += b;
            bia.inbox.clear();
            all += in;
            spy.clientStep(bia, bia.client->received(in.data(), in.size(), 0));
            std::string out;
            for (auto &b : bia.outbox) out += b;
            bia.outbox.clear();
            all += out;
            spy.hostStep(spy.host->received(1, out.data(), out.size(), 0));
        }
        CHECK(bia.client->state() == cc::ClientState::Live);
        CHECK(all.find("s3cret") == std::string::npos);
        CHECK(all.find(cc::str(cc::sha256("s3cret"))) == std::string::npos);
    }

    // a wrong password: refused, the client knows why; the fifth wrong answer of an address closes it for a minute
    for (int i = 0; i < cc::kFailLimit; ++i) {
        Peer &bad = net.join("Eve", "guess" + std::to_string(i), false, "10.6.6.6");
        CHECK(bad.client->state() == cc::ClientState::Closed && bad.client->closedFor() == cc::Refusal::BadPassword);
    }
    Peer &blocked = net.join("Eve", "s3cret", false, "10.6.6.6");
    CHECK(blocked.client->closedFor() == cc::Refusal::TooManyTries);
    Peer &other = net.join("Rui", "s3cret", false, "10.0.0.7"); // another address is not held
    CHECK(other.client->state() == cc::ClientState::Live);
    net.now += cc::kFailWindowMs + 1;
    Peer &later = net.join("Eve", "s3cret", false, "10.6.6.6");
    CHECK(later.client->state() == cc::ClientState::Live);
    CHECK(net.host->users().size() == 4);

    // the same name twice gets a number
    Peer &ana2 = net.join("Ana", "s3cret", false, "10.0.0.8");
    CHECK(net.host->users().at(ana2.client->me()).name == "Ana (2)");
    CHECK(ana2.client->users().at(2).name == "Ana");

    // the host proves it knows the password: a Welcome with a wrong proof closes the client
    {
        cc::Client c({"Ana", "pw", false}, seeded(9));
        c.start();
        cc::Writer ch;
        ch.raw(std::string(16, 's'));
        ch.u32(10);
        ch.raw(std::string(16, 'n'));
        const std::string f1 = cc::frame(cc::Type::Challenge, ch.bytes());
        cc::Step s1 = c.received(f1.data(), f1.size(), 0);
        CHECK(s1.out.size() == 1 && c.state() == cc::ClientState::Challenged);
        cc::Writer we;
        we.raw(std::string(32, '\0'));
        we.u32(2);
        we.u64(0);
        we.u16(1);
        cc::User u;
        u.id = 2;
        u.name = "Ana";
        cc::putUser(we, u);
        cc::putLocks(we, {});
        const std::string f2 = cc::frame(cc::Type::Welcome, we.bytes());
        c.received(f2.data(), f2.size(), 0);
        CHECK(c.state() == cc::ClientState::Closed && c.closedFor() == cc::Refusal::BadPassword);
    }
    // a bad name and another version
    Peer &noName = net.join("   ", "s3cret");
    CHECK(noName.client->closedFor() == cc::Refusal::BadName);
}

static void testFullAndVersion()
{
    cc::HostConfig cfg;
    cfg.maxUsers = 2;
    Net net(cfg);
    Peer &a = net.join("A", "");
    Peer &b = net.join("B", "");
    CHECK(a.client->state() == cc::ClientState::Live);
    CHECK(b.client->closedFor() == cc::Refusal::Full);
    a.outbox.push_back(a.client->leave().out[0].bytes);
    a.closeAfterOut = true;
    net.run();
    CHECK(net.host->users().size() == 1);
    Peer &c = net.join("C", "");
    CHECK(c.client->state() == cc::ClientState::Live);

    // a frame of another protocol version
    Net v;
    auto p = std::make_unique<Peer>();
    p->client = std::make_unique<cc::Client>(cc::ClientConfig{"X", "", false}, seeded(1));
    p->conn = 5;
    p->open = true;
    std::string hello = p->client->start();
    hello[2] = 2;
    v.peers.push_back(std::move(p));
    v.hostStep(v.host->connected(5, "a", 0));
    v.hostStep(v.host->received(5, hello.data(), hello.size(), 0));
    CHECK(lastEvent(v.hostEvents, cc::EventKind::Error) && lastEvent(v.hostEvents, cc::EventKind::Error)->code == cc::Refusal::Version);
    CHECK(v.host->connectionCount() == 0);
}

static void testOrderingAndConflicts()
{
    Net net;
    net.hostMap[cc::posKey(5, 5, 7)] = "grass";
    Peer &a = net.join("Ana", "");
    Peer &b = net.join("Bia", "");
    CHECK(net.edit(a, {{{5, 5, 7}, "stone"}}) == cc::Refusal::None);
    CHECK(net.edit(b, {{{6, 5, 7}, "water"}, {{7, 5, 7}, "sand"}}) == cc::Refusal::None);
    CHECK(net.sameEverywhere());
    CHECK(readTile(net.hostMap, 5, 5, 7) == "stone" && readTile(b.map, 5, 5, 7) == "stone");
    CHECK(net.host->seq() == 2 && a.client->seq() == 2 && b.client->seq() == 2);
    CHECK(a.client->pending() == 0 && b.client->pending() == 0);
    // the last editor of each tile, both sides
    CHECK(net.host->history().lastEditor(5, 5, 7).first == a.client->me());
    CHECK(b.client->history().lastEditor(5, 5, 7) == std::make_pair(a.client->me(), uint64_t(1)));
    CHECK(a.client->history().lastEditor(7, 5, 7).first == b.client->me());
    CHECK(a.client->history().lastEditor(9, 9, 7).first == 0);

    // both change one tile before the host sees either: the host's order wins, the late one is corrected
    net.edit(a, {{{5, 5, 7}, "lava"}}, false);
    net.edit(b, {{{5, 5, 7}, "ice"}, {{8, 5, 7}, "mud"}}, false);
    CHECK(readTile(b.map, 5, 5, 7) == "ice"); // b sees its own edit until the host answers
    net.run();
    CHECK(net.sameEverywhere());
    CHECK(readTile(net.hostMap, 5, 5, 7) == "lava" && readTile(b.map, 5, 5, 7) == "lava");
    CHECK(readTile(b.map, 8, 5, 7) == "mud"); // the other tile of b's step is taken
    const cc::Event *fix = lastEvent(b.events, cc::EventKind::CorrectTiles);
    CHECK(fix && fix->count == 1 && fix->code == cc::Refusal::Conflict && fix->tiles[0].blob == "lava");
    CHECK(b.client->pending() == 0);

    // two own steps in a row on one tile, before the host answers the first: both taken (the second names the first)
    net.edit(a, {{{9, 9, 7}, "one"}}, false);
    net.edit(a, {{{9, 9, 7}, "two"}}, false);
    net.run();
    CHECK(readTile(net.hostMap, 9, 9, 7) == "two" && net.sameEverywhere());
    CHECK(countEvents(a.events, cc::EventKind::CorrectTiles) == 0);

    // a tile removed (no tile) travels as an empty state
    net.edit(b, {{{9, 9, 7}, ""}});
    CHECK(net.hostMap.count(cc::posKey(9, 9, 7)) == 0 && net.sameEverywhere());

    // the host edits too; a client's step on the same tile made before it arrives is corrected
    net.edit(a, {{{1, 1, 7}, "client"}}, false);
    net.hostEdit({{{1, 1, 7}, "host"}});
    CHECK(readTile(a.map, 1, 1, 7) == "host" && net.sameEverywhere());

    // the order of the stream: a gap closes the client
    cc::Writer w;
    w.u64(a.client->seq() + 2);
    w.u32(1);
    w.u32(0);
    cc::putTiles(w, {{1, 1, 7, "x"}});
    const std::string gap = cc::frame(cc::Type::Apply, w.bytes());
    a.client->received(gap.data(), gap.size(), 0);
    CHECK(a.client->state() == cc::ClientState::Closed && a.client->closedFor() == cc::Refusal::Protocol);

    // the recent edits of a user: 50 kept, newest first, with the place to jump to
    for (int i = 0; i < 60; ++i) net.hostEdit({{{20 + i, 30, 6}, "h" + std::to_string(i)}});
    const auto recent = b.client->history().recent(1);
    CHECK(recent.size() == cc::kRecent && recent.front().x == 79 && recent.front().y == 30 && recent.front().z == 6);
    CHECK(recent.front().seq > recent.back().seq && recent.front().tiles == 1);
}

static void testLoadingQueue()
{
    Net net;
    net.autoLoad = false;
    net.hostMap[cc::posKey(1, 1, 7)] = "a";
    Peer &a = net.join("Ana", "");
    CHECK(a.client->state() == cc::ClientState::Loading);
    CHECK(a.client->mapProgress() == 1.0);
    Peer &b = net.join("Bia", ""); // also loading
    // the host edits while the map is being opened: the edits wait, then apply in order
    net.hostEdit({{{1, 1, 7}, "b"}});
    net.hostEdit({{{2, 2, 7}, "c"}});
    CHECK(readTile(a.map, 1, 1, 7) == "a");
    // a client cannot edit before its map is open
    CHECK(net.edit(a, {{{3, 3, 7}, "x"}}) == cc::Refusal::Protocol);
    net.clientStep(a, a.client->mapLoaded());
    net.run();
    CHECK(a.client->state() == cc::ClientState::Live && a.map == net.hostMap);
    net.clientStep(b, b.client->mapLoaded());
    net.run();
    CHECK(b.map == net.hostMap && b.client->seq() == 2);
    // an Edit from a connection still loading is a fault
    Net n2;
    n2.autoLoad = false;
    Peer &c = n2.join("C", "");
    cc::Writer w;
    w.u32(1);
    w.u32(1);
    w.u16(1);
    w.u16(1);
    w.u8(7);
    w.u64(cc::tileHash(""));
    w.b32("x");
    n2.raw(c, cc::Type::Edit, w.bytes());
    CHECK(!c.open && n2.hostMap.empty());
}

static void testReadOnlyAndLocks()
{
    Net net;
    Peer &a = net.join("Ana", "");
    Peer &v = net.join("Viewer", "", true);
    CHECK(v.client->readOnly() && net.host->users().at(v.client->me()).readOnly);
    CHECK(a.client->users().at(v.client->me()).readOnly);
    CHECK(net.edit(v, {{{4, 4, 7}, "x"}}) == cc::Refusal::ReadOnly);
    CHECK(v.client->refuses(4, 4, 7) && !a.client->refuses(4, 4, 7));
    // a client that sends it anyway: refused by the host, the tile comes back
    cc::Writer w;
    w.u32(77);
    w.u32(1);
    w.u16(4);
    w.u16(4);
    w.u8(7);
    w.u64(cc::tileHash(""));
    w.b32("x");
    net.raw(v, cc::Type::Edit, w.bytes());
    CHECK(net.hostMap.empty());
    const cc::Event *back = lastEvent(v.events, cc::EventKind::CorrectTiles);
    CHECK(back && back->code == cc::Refusal::ReadOnly && back->tiles.size() == 1 && back->tiles[0].blob.empty());
    // the host lets the viewer edit, then takes it back
    net.hostStep(net.host->setReadOnly(v.client->me(), false));
    net.run();
    CHECK(!v.client->readOnly() && net.edit(v, {{{4, 4, 7}, "y"}}) == cc::Refusal::None && readTile(net.hostMap, 4, 4, 7) == "y");
    net.hostStep(net.host->setReadOnly(v.client->me(), true));
    net.run();
    CHECK(v.client->readOnly());
    net.hostStep(net.host->setReadOnly(1, true)); // never the host
    CHECK(!net.host->users().at(1).readOnly);

    // own locks: Ana locks a box; Bia is refused inside it (on her side and by the host), Ana is not
    Peer &b = net.join("Bia", "");
    cc::Box box{10, 10, 14, 14, 7};
    net.clientStep(a, a.client->lockMine(box));
    net.run();
    CHECK(net.host->locks().size() == 1 && b.client->locks().size() == 1 && b.client->locks()[0].owner == a.client->me());
    CHECK(b.client->refuses(12, 12, 7) && !b.client->refuses(12, 12, 6) && !a.client->refuses(12, 12, 7));
    CHECK(net.host->refusesLocal(12, 12, 7));
    CHECK(net.edit(b, {{{12, 12, 7}, "b"}}) == cc::Refusal::Locked);
    cc::Writer wb;
    wb.u32(5);
    wb.u32(2);
    wb.u16(12);
    wb.u16(12);
    wb.u8(7);
    wb.u64(cc::tileHash(""));
    wb.b32("b");
    wb.u16(30);
    wb.u16(30);
    wb.u8(7);
    wb.u64(cc::tileHash(""));
    wb.b32("free");
    net.raw(b, cc::Type::Edit, wb.bytes());
    CHECK(readTile(net.hostMap, 12, 12, 7).empty() && readTile(net.hostMap, 30, 30, 7) == "free");
    const cc::Event *lk = lastEvent(b.events, cc::EventKind::CorrectTiles);
    CHECK(lk && lk->code == cc::Refusal::Locked && lk->count == 1);
    CHECK(net.edit(a, {{{12, 12, 7}, "a"}}) == cc::Refusal::None && readTile(net.hostMap, 12, 12, 7) == "a");
    // Bia cannot take Ana's lock off; the host can
    const uint32_t id = net.host->locks()[0].id;
    net.clientStep(b, b.client->unlock(id));
    net.run();
    CHECK(net.host->locks().size() == 1);
    // at most kMaxLocksEach own locks, each side at most kMaxLockSide
    for (int i = 0; i < 12; ++i) net.clientStep(a, a.client->lockMine({100 + i * 3, 0, 101 + i * 3, 1, 7}));
    net.clientStep(a, a.client->lockMine({0, 0, cc::kMaxLockSide, 3, 6}));
    net.run();
    CHECK(net.host->locks().size() == cc::kMaxLocksEach);
    net.hostStep(net.host->unlock(id));
    net.run();
    CHECK(net.host->locks().size() == cc::kMaxLocksEach - 1 && !b.client->refuses(12, 12, 7));
    // a read-only user cannot lock
    net.clientStep(v, v.client->lockMine({0, 0, 1, 1, 7}));
    net.run();
    CHECK(net.host->locks().size() == cc::kMaxLocksEach - 1);

    // the host's region locks hold for everyone, Ana too
    net.hostStep(net.host->setMapLocks({{50, 50, 60, 60, 7}, {0, 0, 0, 0, 99}}));
    net.run();
    CHECK(a.client->refuses(55, 55, 7) && b.client->refuses(55, 55, 7));
    CHECK(!net.host->refusesLocal(55, 55, 7)); // the region lock guards the host's own editor already
    CHECK(net.edit(a, {{{55, 55, 7}, "a"}}) == cc::Refusal::Locked);
    // Ana leaves: her locks go, the region lock stays
    a.outbox.push_back(a.client->leave().out[0].bytes);
    a.closeAfterOut = true;
    net.run();
    CHECK(net.host->locks().size() == 1 && b.client->locks().size() == 1 && b.client->locks()[0].owner == 0);
    CHECK(countEvents(b.events, cc::EventKind::Left) == 1);
    for (const cc::Event &e : b.events)
        if (e.kind == cc::EventKind::Left) CHECK(e.text == "Ana"); // the name, though she is gone from the list
}

static void testKickPresenceChat()
{
    Net net;
    Peer &a = net.join("Ana", "", false, "10.0.0.2");
    Peer &b = net.join("Bia", "", false, "10.0.0.3");
    net.clientStep(a, a.client->cursor(40, 41, 6));
    net.run();
    CHECK(b.client->users().at(a.client->me()).x == 40 && b.client->users().at(a.client->me()).z == 6);
    CHECK(net.host->users().at(a.client->me()).y == 41);
    net.hostStep(net.host->localCursor(1, 2, 7));
    net.run();
    CHECK(a.client->users().at(1).x == 1 && b.client->users().at(1).y == 2);
    net.clientStep(a, a.client->cursor(-1, -1, 7)); // off the map
    net.run();
    CHECK(b.client->users().at(a.client->me()).x == -1);

    // chat: everyone gets it, a bubble for 6 s, control characters out
    net.clientStep(b, b.client->chat("oi\x07 pessoal"));
    net.run();
    const cc::Event *c = lastEvent(a.events, cc::EventKind::Chat);
    CHECK(c && c->text == "oi pessoal" && c->user == b.client->me());
    CHECK(a.client->bubbleShown(b.client->me(), net.now) && !a.client->bubbleShown(b.client->me(), net.now + cc::kBubbleMs));
    CHECK(net.host->bubbleShown(b.client->me(), net.now));
    net.hostStep(net.host->localChat(std::string(900, 'z'), net.now));
    net.run();
    const cc::Event *c2 = lastEvent(b.events, cc::EventKind::Chat);
    CHECK(c2 && c2->user == 1 && c2->text.size() == cc::kMaxChat);
    CHECK(net.hostEvents.size() > 0 && lastEvent(net.hostEvents, cc::EventKind::Chat)->user == 1);
    CHECK(b.client->chat("\x01\x02").out.empty());

    // kick: Bia is closed, told why, and her address may not come back this session
    net.hostStep(net.host->kick(b.client->me()));
    net.run();
    CHECK(b.client->state() == cc::ClientState::Closed && b.client->closedFor() == cc::Refusal::Kicked);
    CHECK(net.host->users().size() == 2 && a.client->users().size() == 2);
    Peer &again = net.join("Bia", "", false, "10.0.0.3");
    CHECK(again.client->closedFor() == cc::Refusal::Banned);

    // the host stops: everyone is told
    net.hostStep(net.host->stop());
    net.run();
    CHECK(a.client->state() == cc::ClientState::Closed && a.client->closedFor() == cc::Refusal::HostLeft);
    CHECK(net.host->users().size() == 1);
}

static void testMalformed()
{
    // each bad frame from a live client closes that connection only
    auto check = [](const std::function<void(Net &, Peer &)> &send, const char *what) {
        Net net;
        Peer &a = net.join("Ana", "");
        Peer &b = net.join("Bia", "");
        send(net, a);
        net.run();
        const bool closed = !a.open && net.host->users().size() == 2 && b.open;
        if (!closed) std::printf("  not refused: %s\n", what);
        CHECK(closed);
    };
    auto editFrame = [](int x, int y, int z, int extra) {
        cc::Writer w;
        w.u32(1);
        w.u32(1);
        w.u16(static_cast<uint16_t>(x));
        w.u16(static_cast<uint16_t>(y));
        w.u8(static_cast<uint8_t>(z));
        w.u64(0);
        w.b32("x");
        for (int i = 0; i < extra; ++i) w.u8(0);
        return w.bytes();
    };
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Edit, editFrame(1, 1, 7, 1)); }, "a byte left over");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Edit, editFrame(1, 1, 7, 0).substr(0, 12)); }, "bytes missing");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Edit, editFrame(1, 1, 16, 0)); }, "floor 16");
    check([&](Net &n, Peer &p) {
        cc::Writer w;
        w.u32(1);
        w.u32(2);
        for (int i = 0; i < 2; ++i) {
            w.u16(1);
            w.u16(1);
            w.u8(7);
            w.u64(0);
            w.b32("x");
        }
        n.raw(p, cc::Type::Edit, w.bytes());
    }, "one tile twice");
    check([&](Net &n, Peer &p) {
        cc::Writer w;
        w.u32(1);
        w.u32(static_cast<uint32_t>(cc::kMaxTiles + 1));
        n.raw(p, cc::Type::Edit, w.bytes());
    }, "too many tiles");
    check([&](Net &n, Peer &p) {
        cc::Writer w;
        w.u32(1);
        w.u32(1);
        w.u16(1);
        w.u16(1);
        w.u8(7);
        w.u64(0);
        w.u32(static_cast<uint32_t>(cc::kMaxBlob + 1));
        n.raw(p, cc::Type::Edit, w.bytes());
    }, "a tile state over its limit");
    check([&](Net &n, Peer &p) {
        cc::Writer w;
        w.u32(1);
        w.u32(0);
        n.raw(p, cc::Type::Edit, w.bytes());
    }, "an empty edit");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Hello, std::string(20, 'x')); }, "a second Hello");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Apply, std::string()); }, "a host frame from a client");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::MapLoaded, std::string()); }, "MapLoaded twice");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Cursor, std::string(5, '\x20')); }, "cursor on floor 32");
    check([&](Net &n, Peer &p) { n.raw(p, cc::Type::Chat, "\x10\x00"); }, "chat over its limit");
    check([&](Net &n, Peer &p) {
        cc::Writer w;
        cc::putBox(w, {5, 5, 1, 1, 7});
        n.raw(p, cc::Type::LockAsk, w.bytes());
    }, "a box upside down");
    check([&](Net &n, Peer &p) {
        p.outbox.push_back("GET / HTTP/1.1\r\n\r\n");
        n.run();
    }, "not our protocol");
    // before the welcome: anything but Hello, then anything but Auth
    {
        Net net;
        auto p = std::make_unique<Peer>();
        p->client = std::make_unique<cc::Client>(cc::ClientConfig{"X", "", false}, seeded(1));
        p->conn = 3;
        p->open = true;
        net.peers.push_back(std::move(p));
        net.hostStep(net.host->connected(3, "a", 0));
        net.raw(*net.peers.back(), cc::Type::Edit, editFrame(1, 1, 7, 0));
        CHECK(net.host->connectionCount() == 0 && net.hostMap.empty());
    }
    // a client refuses a host that breaks the rules: a chunk out of order, a map whose hash is wrong
    {
        cc::HostConfig cfg;
        cfg.iterations = 50;
        Net net(cfg);
        net.hostMap[1] = std::string(cc::kChunk + 10, 'm'); // two chunks
        Peer &a = net.join("Ana", "");
        CHECK(a.client->state() == cc::ClientState::Live && a.map == net.hostMap);
    }
    auto feedClient = [](std::vector<std::string> frames) {
        cc::Client c({"Ana", "", false}, seeded(2));
        c.start();
        // a real handshake first
        cc::HostConfig cfg;
        cfg.iterations = 10;
        Map m;
        cc::Host h(cfg, seeded(3), [&m](int x, int y, int z) { return readTile(m, x, y, z); });
        h.connected(1, "a", 0);
        cc::Client real({"Ana", "", false}, seeded(2));
        std::string hello = real.start();
        cc::Step s = h.received(1, hello.data(), hello.size(), 0);
        std::string b = s.out[0].bytes;
        cc::Step s2 = real.received(b.data(), b.size(), 0);
        cc::Step s3 = h.received(1, s2.out[0].bytes.data(), s2.out[0].bytes.size(), 0);
        std::string welcome = s3.out[0].bytes;
        real.received(welcome.data(), welcome.size(), 0);
        for (const std::string &f : frames) real.received(f.data(), f.size(), 0);
        return real.state() == cc::ClientState::Closed && real.closedFor() == cc::Refusal::Protocol;
    };
    auto begin = [](uint64_t total, uint32_t chunks, uint64_t hash) {
        cc::Writer w;
        w.u64(0);
        w.u64(total);
        w.u32(chunks);
        w.u64(hash);
        return cc::frame(cc::Type::MapBegin, w.bytes());
    };
    auto chunk = [](uint32_t i, const std::string &b) {
        cc::Writer w;
        w.u32(i);
        w.b32(b);
        return cc::frame(cc::Type::MapChunk, w.bytes());
    };
    CHECK(feedClient({begin(3, 1, cc::tileHash("abc")), chunk(1, "abc")}));
    CHECK(feedClient({begin(3, 1, cc::tileHash("abd")), chunk(0, "abc"), cc::frame(cc::Type::MapEnd, "")}));
    CHECK(feedClient({begin(3, 2, cc::tileHash("abc"))}));
    CHECK(feedClient({begin(cc::kMaxMapBytes + 1, static_cast<uint32_t>((cc::kMaxMapBytes + 1 + cc::kChunk - 1) / cc::kChunk), 0)}));
    CHECK(feedClient({begin(3, 1, cc::tileHash("abc")), chunk(0, "abcd")}));
    CHECK(feedClient({cc::frame(cc::Type::Edit, "")}));
    CHECK(feedClient({cc::frame(cc::Type::Hello, "")}));
    CHECK(!feedClient({begin(3, 1, cc::tileHash("abc")), chunk(0, "abc"), cc::frame(cc::Type::MapEnd, "")}));
}

static void testFuzz()
{
    std::mt19937 gen(1234);
    for (int round = 0; round < 3000; ++round) {
        Net net;
        net.hostMap[1] = "x";
        Peer &a = net.join("Ana", "");
        const int t = 1 + static_cast<int>(gen() % static_cast<uint32_t>(cc::Type::Last));
        std::string payload(gen() % 64, '\0');
        for (char &c : payload) c = static_cast<char>(gen() & 0xFF);
        if (gen() % 3 == 0 && !payload.empty()) payload[0] = 0; // small counts get further
        const std::string f = cc::frame(static_cast<cc::Type>(t), payload);
        a.outbox.push_back(f);
        net.run();
        // and the other way: random frames into a live client
        cc::Step s = a.client->received(f.data(), f.size(), 0);
        (void)s;
        std::string junk(gen() % 40, '\0');
        for (char &c : junk) c = static_cast<char>(gen() & 0xFF);
        net.host->received(a.conn, junk.data(), junk.size(), 0);
    }
    CHECK(true);
}

static void testTexts()
{
    const char *keys[] = {"menu", "host", "join", "panel", "lockMine", "leave", "stop", "port", "password", "maxUsers", "address",
                          "name", "readOnlyJoin", "start", "connect", "cancel", "users", "chat", "send", "kick", "readOnly", "recent",
                          "jump", "locks", "unlock", "regionLock", "youTag", "hostTag", "lastEdit", "tilesWord", "hosting", "joined",
                          "loading", "connecting", "noMap", "listenFailed", "badConfig", "lan", "userJoined", "userLeft",
                          "corrected", "refusedLock", "refusedReadOnly", "mapOpened"};
    for (const char *k : keys) {
        CHECK(cc::text(k, false) != k && cc::text(k, true) != k);
        CHECK(!cc::text(k, false).empty() && !cc::text(k, true).empty());
    }
    CHECK(cc::text("host", true) == "Hospedar sessão...");
    CHECK(cc::text("nope", true) == "nope");
    for (int r = 0; r <= static_cast<int>(cc::Refusal::Last); ++r) {
        const auto why = static_cast<cc::Refusal>(r);
        CHECK(!cc::refusalText(why, false).empty() && !cc::refusalText(why, true).empty());
        CHECK(cc::refusalText(why, false) != cc::refusalText(why, true));
    }
    CHECK(cc::fill(cc::text("hosting", false), "8171", "3") == "Hosting on port 8171, 3 users");
    CHECK(cc::fill(cc::text("userJoined", true), "Ana") == "Ana entrou");
    CHECK(cc::colourOf(1) == 0xff6b6b && cc::colourOf(2) != cc::colourOf(1) && cc::colourOf(13) == cc::colourOf(1));
}

// ---------------------------------------------------------------------------------------------------------------
// the same over real TCP sockets on the loopback

#ifdef COOP_TEST_SOCKETS
struct Sock {
    int fd = -1;
    std::string out;
    bool closeAfter = false;
};

static bool nonBlocking(int fd) { return fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK) == 0; }

static bool flush(Sock &s)
{
    while (!s.out.empty()) {
        const ssize_t n = ::send(s.fd, s.out.data(), s.out.size(), MSG_NOSIGNAL);
        if (n < 0) return errno == EAGAIN || errno == EWOULDBLOCK;
        s.out.erase(0, static_cast<size_t>(n));
    }
    return true;
}

static void testLoopback()
{
    const int listener = ::socket(AF_INET, SOCK_STREAM, 0);
    if (listener < 0) {
        std::printf("loopback: no socket here, skipped\n");
        return;
    }
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    socklen_t len = sizeof(addr);
    if (::bind(listener, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) != 0 || ::listen(listener, 8) != 0
        || ::getsockname(listener, reinterpret_cast<sockaddr *>(&addr), &len) != 0) {
        std::printf("loopback: cannot listen here, skipped\n");
        ::close(listener);
        return;
    }
    nonBlocking(listener);

    Map hostMap;
    for (int i = 0; i < 2000; ++i) hostMap[cc::posKey(i % 100, i / 100, 7)] = std::string(700, static_cast<char>('a' + i % 26)); // 1.4 MB: two chunks
    cc::HostConfig cfg;
    cfg.password = "pw";
    cfg.iterations = 500;
    cc::Host host(cfg, seeded(11), [&hostMap](int x, int y, int z) { return readTile(hostMap, x, y, z); });
    std::map<int, Sock> hostSocks; // conn = fd

    struct C {
        std::unique_ptr<cc::Client> client;
        Sock sock;
        Map map;
        bool loaded = false;
        int corrected = 0;
    };
    C cs[2];
    for (int i = 0; i < 2; ++i) {
        cs[i].client = std::make_unique<cc::Client>(cc::ClientConfig{i ? "Bia" : "Ana", "pw", false}, seeded(static_cast<uint32_t>(20 + i)));
        cs[i].sock.fd = ::socket(AF_INET, SOCK_STREAM, 0);
        CHECK(::connect(cs[i].sock.fd, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) == 0);
        nonBlocking(cs[i].sock.fd);
        cs[i].sock.out = cs[i].client->start();
    }

    auto hostApply = [&](cc::Step s, auto &self) -> void {
        for (cc::Out &o : s.out) {
            if (o.conn == cc::kAll) {
                for (auto &kv : hostSocks)
                    if (kv.first != o.except && host.inSession(kv.first)) kv.second.out += o.bytes;
                continue;
            }
            auto it = hostSocks.find(o.conn);
            if (it == hostSocks.end()) continue;
            it->second.out += o.bytes;
            if (o.close) it->second.closeAfter = true;
        }
        for (cc::Event &e : s.events) {
            if (e.kind == cc::EventKind::WriteHost)
                for (const cc::TileState &t : e.tiles) writeTile(hostMap, t);
            if (e.kind == cc::EventKind::NeedMap) self(host.sendMap(e.conn, packMap(hostMap)), self);
        }
    };
    auto clientApply = [&](C &c, cc::Step s) {
        for (cc::Event &e : s.events) {
            if (e.kind == cc::EventKind::ApplyTiles || e.kind == cc::EventKind::CorrectTiles)
                for (const cc::TileState &t : e.tiles) writeTile(c.map, t);
            if (e.kind == cc::EventKind::CorrectTiles) c.corrected += e.count;
            if (e.kind == cc::EventKind::MapReady) {
                CHECK(unpackMap(e.bytes, c.map));
                c.loaded = true;
                cc::Step l = c.client->mapLoaded();
                for (cc::Out &o : l.out) c.sock.out += o.bytes;
                for (cc::Event &x : l.events)
                    if (x.kind == cc::EventKind::ApplyTiles)
                        for (const cc::TileState &t : x.tiles) writeTile(c.map, t);
            }
        }
        for (cc::Out &o : s.out) c.sock.out += o.bytes;
    };

    auto pump = [&](int ms) {
        for (int spin = 0; spin < ms; ++spin) {
            std::vector<pollfd> fds;
            fds.push_back({listener, POLLIN, 0});
            for (auto &kv : hostSocks) fds.push_back({kv.first, static_cast<short>(POLLIN | (kv.second.out.empty() ? 0 : POLLOUT)), 0});
            for (C &c : cs)
                if (c.sock.fd >= 0) fds.push_back({c.sock.fd, static_cast<short>(POLLIN | (c.sock.out.empty() ? 0 : POLLOUT)), 0});
            if (::poll(fds.data(), fds.size(), 1) <= 0) continue;
            for (const pollfd &p : fds) {
                if (p.fd == listener) {
                    if (p.revents & POLLIN) {
                        const int fd = ::accept(listener, nullptr, nullptr);
                        if (fd >= 0) {
                            nonBlocking(fd);
                            hostSocks[fd] = Sock{fd, std::string(), false};
                            hostApply(host.connected(fd, "127.0.0.1", 0), hostApply);
                        }
                    }
                    continue;
                }
                char buf[65536];
                auto hs = hostSocks.find(p.fd);
                if (hs != hostSocks.end()) {
                    if (p.revents & POLLOUT) flush(hs->second);
                    if (p.revents & (POLLIN | POLLHUP)) {
                        const ssize_t n = ::recv(p.fd, buf, sizeof(buf), 0);
                        if (n > 0) hostApply(host.received(p.fd, buf, static_cast<size_t>(n), 0), hostApply);
                        else if (n == 0) {
                            hostApply(host.disconnected(p.fd), hostApply);
                            ::close(p.fd);
                            hostSocks.erase(p.fd);
                        }
                    }
                    continue;
                }
                for (C &c : cs) {
                    if (c.sock.fd != p.fd) continue;
                    if (p.revents & POLLOUT) flush(c.sock);
                    if (p.revents & POLLIN) {
                        const ssize_t n = ::recv(p.fd, buf, sizeof(buf), 0);
                        if (n > 0) clientApply(c, c.client->received(buf, static_cast<size_t>(n), 0));
                    }
                }
            }
            for (auto it = hostSocks.begin(); it != hostSocks.end();) {
                flush(it->second);
                if (it->second.closeAfter && it->second.out.empty()) {
                    ::close(it->first);
                    it = hostSocks.erase(it);
                } else {
                    ++it;
                }
            }
        }
    };

    pump(400);
    CHECK(cs[0].loaded && cs[1].loaded);
    CHECK(cs[0].client->state() == cc::ClientState::Live && cs[1].client->state() == cc::ClientState::Live);
    CHECK(cs[0].map == hostMap && cs[1].map == hostMap);

    // a conflict over the wire: both change one tile, Ana's frame is sent first
    auto localEdit = [&](C &c, int x, int y, const std::string &blob) {
        cc::TileEdit e{x, y, 7, cc::tileHash(readTile(c.map, x, y, 7)), blob};
        clientApply(c, c.client->localEdit({e}));
        writeTile(c.map, {x, y, 7, blob});
    };
    // (both steps are made before either reaches the host; Ana's bytes are in the kernel first)
    localEdit(cs[0], 3, 3, "ana");
    flush(cs[0].sock);
    localEdit(cs[1], 3, 3, "bia-late");
    localEdit(cs[1], 4, 4, "bia");
    // the host edits as well
    hostMap[cc::posKey(5, 5, 7)] = "host";
    hostApply(host.localEdit({{5, 5, 7, "host"}}), hostApply);
    pump(300);
    CHECK(readTile(hostMap, 3, 3, 7) == "ana" && readTile(hostMap, 4, 4, 7) == "bia");
    CHECK(cs[0].map == hostMap && cs[1].map == hostMap);
    CHECK(cs[1].corrected == 1 && cs[0].corrected == 0);
    CHECK(host.seq() == 3);

    // Bia leaves cleanly
    clientApply(cs[1], cs[1].client->leave());
    flush(cs[1].sock);
    pump(100);
    CHECK(host.users().size() == 2);
    for (C &c : cs)
        if (c.sock.fd >= 0) ::close(c.sock.fd);
    for (auto &kv : hostSocks) ::close(kv.first);
    ::close(listener);
    std::printf("loopback: ok over 127.0.0.1:%d\n", ntohs(addr.sin_port));
}
#endif

int main()
{
    testHashes();
    testFrames();
    testBundleAndNames();
    testJoinAndPassword();
    testFullAndVersion();
    testOrderingAndConflicts();
    testLoadingQueue();
    testReadOnlyAndLocks();
    testKickPresenceChat();
    testMalformed();
    testFuzz();
    testTexts();
#ifdef COOP_TEST_SOCKETS
    testLoopback();
#endif
    if (g_failed) {
        std::printf("coop core: %d of %d checks failed\n", g_failed, g_checks);
        return 1;
    }
    std::printf("coop core: all %d checks passed\n", g_checks);
    return 0;
}
