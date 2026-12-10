// Test of the co-op watch link and moderation (O959 #81): editor/core/cinderscoopwatch.h (patch 0330) and the Host of
// editor/core/cinderscoop.h with the grow of patch 0331 (the watch token, watchers, mute, ban by name, chat off, slow
// mode), in memory: a host, an editor and watchers.
#include "cinderscoop.h"

#include <cstdio>
#include <cstdlib>
#include <deque>
#include <memory>
#include <random>
#include <set>
#include <string>

namespace cc = cinders_coop;
namespace cw = cinders_coopwatch;
static int g_checks = 0, g_fail = 0;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        ++g_checks;                                                                                                    \
        if (!(c)) {                                                                                                    \
            ++g_fail;                                                                                                  \
            std::printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c);                                                    \
        }                                                                                                              \
    } while (0)

static cc::Random seeded(uint32_t seed)
{
    auto gen = std::make_shared<std::mt19937>(seed);
    return [gen](uint8_t *p, size_t n) {
        for (size_t i = 0; i < n; ++i) p[i] = static_cast<uint8_t>((*gen)() & 0xFF);
    };
}

// ------------------------------------------------------------------------------------------- a session in memory

using Map = std::map<uint64_t, std::string>;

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

struct Peer {
    std::unique_ptr<cc::Client> client;
    int conn = 0;
    bool open = false;
    std::vector<cc::Event> events;
    std::deque<std::string> inbox, outbox;
};

struct Net {
    Map hostMap;
    std::unique_ptr<cc::Host> host;
    std::vector<std::unique_ptr<Peer>> peers;
    std::vector<cc::Event> hostEvents;
    int64_t now = 1000;
    int nextConn = 10;

    explicit Net(cc::HostConfig cfg)
    {
        cfg.iterations = 200;
        host = std::make_unique<cc::Host>(cfg, seeded(7), [this](int x, int y, int z) {
            const auto it = hostMap.find(cc::posKey(x, y, z));
            return it == hostMap.end() ? std::string() : it->second;
        });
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
            if (o.close) p->inbox.push_back(std::string());
        }
        for (cc::Event &e : s.events) {
            if (e.kind == cc::EventKind::NeedMap) hostStep(host->sendMap(e.conn, packMap(hostMap)));
            hostEvents.push_back(e);
        }
    }
    void clientStep(Peer &p, cc::Step s)
    {
        for (cc::Event &e : s.events) {
            p.events.push_back(e);
            if (e.kind == cc::EventKind::MapReady) clientStep(p, p.client->mapLoaded());
        }
        for (cc::Out &o : s.out)
            if (!o.bytes.empty()) p.outbox.push_back(o.bytes);
    }
    Peer &join(const std::string &name, const std::string &password, const std::string &addr)
    {
        auto p = std::make_unique<Peer>();
        p->client = std::make_unique<cc::Client>(cc::ClientConfig{name, password, false}, seeded(static_cast<uint32_t>(nextConn)));
        p->conn = nextConn++;
        p->open = true;
        Peer &ref = *p;
        peers.push_back(std::move(p));
        hostStep(host->connected(ref.conn, addr, now));
        if (ref.open) ref.outbox.push_back(ref.client->start());
        run();
        return ref;
    }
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
                while (!p.inbox.empty() && p.open) {
                    const std::string b = p.inbox.front();
                    p.inbox.pop_front();
                    moved = true;
                    if (b.empty()) {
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
    void say(Peer &p, const std::string &text)
    {
        clientStep(p, p.client->chat(text));
        run();
    }
};

static int chats(const std::vector<cc::Event> &ev, const std::string &text)
{
    int n = 0;
    for (const cc::Event &e : ev)
        if (e.kind == cc::EventKind::Chat && e.text == text) ++n;
    return n;
}

// ------------------------------------------------------------------------------------------- the pure parts

static void testTokensAndLinks()
{
    std::string bytes;
    for (int i = 0; i < 64; ++i) bytes += static_cast<char>(i * 7 + 3);
    const std::string t = cw::makeToken(bytes);
    CHECK(t.size() == cw::kTokenLength);
    CHECK(cw::validToken(t));
    CHECK(t.find_first_of("01OIL") == std::string::npos);
    CHECK(cw::makeToken(std::string(16, '\xFF')).empty()); // bytes 248.. are skipped (no bias)
    CHECK(!cw::validToken("ABC") && !cw::validToken(std::string(16, 'O')));
    CHECK(cw::cleanToken(" abcd-efgh ") == "ABCDEFGH");

    const std::string l = cw::link("192.168.0.4", 7171, t);
    CHECK(l == "cinders-coop://192.168.0.4:7171/watch/" + t);
    cw::Link p = cw::parseLink("  " + l + "\n");
    CHECK(p.ok && p.host == "192.168.0.4" && p.port == 7171 && p.token == t);
    p = cw::parseLink(cw::link("fe80::1", 9000, t));
    CHECK(p.ok && p.host == "fe80::1" && p.port == 9000);
    // a token typed in small letters with dashes still reads
    std::string low = t;
    for (char &c : low) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    CHECK(cw::parseLink("cinders-coop://my-vps.example:7171/watch/" + low.substr(0, 8) + "-" + low.substr(8)).ok);
    CHECK(!cw::parseLink("http://x:7171/watch/" + t).ok);
    CHECK(!cw::parseLink("cinders-coop://x:80/watch/" + t).ok);
    CHECK(!cw::parseLink("cinders-coop://x:99999/watch/" + t).ok);
    CHECK(!cw::parseLink("cinders-coop://x/watch/" + t).ok);
    CHECK(!cw::parseLink("cinders-coop://x:7171/watch/SHORT").ok);
    CHECK(!cw::parseLink("cinders-coop://bad host:7171/watch/" + t).ok);
    CHECK(!cw::parseLink("cinders-coop://[::1:7171/watch/" + t).ok);
}

static void testModeration()
{
    cw::Moderation m;
    m.addWatcher(5);
    CHECK(m.watcher(5) && !m.watcher(2) && m.watchers() == 1);
    CHECK(!m.mute(1, 0)); // never the host
    CHECK(m.mute(2, 1000));
    cw::ChatCheck c = m.chatVerdict(2, 1000 + 60000);
    CHECK(c.verdict == cw::Verdict::Muted && c.waitMs == cw::kMuteMs - 60000);
    CHECK(cw::verdictText(c, false) == "Muted: 540 s left");
    CHECK(m.chatVerdict(2, 1000 + cw::kMuteMs).verdict == cw::Verdict::Allow);
    CHECK(m.mute(2, 0) && m.unmute(2) && !m.unmute(2));
    m.setChatOff(true);
    CHECK(m.chatVerdict(5, 0).verdict == cw::Verdict::ChatOff);
    CHECK(m.chatVerdict(2, 0).verdict == cw::Verdict::Allow); // editors still talk
    CHECK(cw::verdictText(m.chatVerdict(5, 0), true) == "O chat está desligado para quem assiste");
    m.setChatOff(false);
    m.setSlowSeconds(10);
    CHECK(m.slowSeconds() == 10);
    CHECK(m.chatVerdict(3, 100000).verdict == cw::Verdict::Allow);
    c = m.chatVerdict(3, 104000);
    CHECK(c.verdict == cw::Verdict::Slow && c.waitMs == 6000);
    CHECK(cw::verdictText(c, true) == "Modo lento: espere 6 s");
    CHECK(m.chatVerdict(3, 110000).verdict == cw::Verdict::Allow);
    CHECK(m.chatVerdict(1, 110001).verdict == cw::Verdict::Allow && m.chatVerdict(1, 110002).verdict == cw::Verdict::Allow);
    m.setSlowSeconds(9999);
    CHECK(m.slowSeconds() == cw::kMaxSlowSeconds);
    m.setSlowSeconds(-3);
    CHECK(m.slowSeconds() == 0);
    CHECK(m.banName("Eve") && !m.banName("EVE") && m.bannedName("eve") && !m.banName(""));
    CHECK(m.unbanName("eVe") && !m.bannedName("Eve"));
    m.forget(5);
    CHECK(!m.watcher(5));
    for (const auto &kv : cw::texts()) CHECK(cw::text(kv.first, true) == kv.second.pt && std::string(kv.second.en).size() > 0);
}

// ------------------------------------------------------------------------------------------- the host

static void testHostConfig()
{
    cc::HostConfig cfg;
    cfg.password = "pw";
    CHECK(cc::validHostConfig(cfg));
    cfg.watchToken = "pw"; // the token must differ from the password
    CHECK(!cc::validHostConfig(cfg));
    cfg.watchToken = "WATCHTOKEN234567";
    CHECK(cc::validHostConfig(cfg));
    cfg.maxWatchers = cw::kMaxWatchers + 1;
    CHECK(!cc::validHostConfig(cfg));
    cfg.maxWatchers = -1;
    CHECK(!cc::validHostConfig(cfg));
}

static void testWatchSession()
{
    cc::HostConfig cfg;
    cfg.name = "Host";
    cfg.password = "editpw";
    cfg.watchToken = "WATCHTOKEN234567";
    cfg.maxUsers = 2;    // the host and one editor
    cfg.maxWatchers = 2;
    Net net(cfg);
    net.hostMap[cc::posKey(100, 100, 7)] = "ground";
    CHECK(net.host->watchOn());

    Peer &ed = net.join("Ana", "editpw", "10.0.0.2");
    CHECK(ed.client->state() == cc::ClientState::Live && !ed.client->readOnly());
    CHECK(!net.host->watcher(ed.client->me()));
    // a second editor is over the limit, a watcher is not
    Peer &ed2 = net.join("Rui", "editpw", "10.0.0.3");
    CHECK(ed2.client->closedFor() == cc::Refusal::Full);
    Peer &w1 = net.join("Viewer", "WATCHTOKEN234567", "10.0.0.4");
    CHECK(w1.client->state() == cc::ClientState::Live);
    CHECK(w1.client->readOnly());
    CHECK(net.host->watcher(w1.client->me()));
    Peer &w2 = net.join("Viewer2", "WATCHTOKEN234567", "10.0.0.5");
    CHECK(w2.client->state() == cc::ClientState::Live);
    Peer &w3 = net.join("Viewer3", "WATCHTOKEN234567", "10.0.0.6");
    CHECK(w3.client->closedFor() == cc::Refusal::Full);
    // a wrong token is a wrong password
    Peer &bad = net.join("Guess", "WATCHTOKEN234568", "10.0.0.7");
    CHECK(bad.client->closedFor() == cc::Refusal::BadPassword);

    // a watcher cannot edit; the host cannot lift read-only for a watcher
    cc::Refusal why = cc::Refusal::None;
    w1.client->localEdit({{100, 100, 7, cc::tileHash("ground"), "lava"}}, &why);
    CHECK(why == cc::Refusal::ReadOnly);
    net.hostStep(net.host->setReadOnly(w1.client->me(), false));
    net.run();
    CHECK(w1.client->readOnly());
    CHECK(net.host->users().at(w1.client->me()).readOnly);
    // the editor can still be set read-only and back
    net.hostStep(net.host->setReadOnly(ed.client->me(), true));
    net.run();
    CHECK(ed.client->readOnly());
    net.hostStep(net.host->setReadOnly(ed.client->me(), false));
    net.run();
    CHECK(!ed.client->readOnly());

    // chat: everyone hears a watcher; chat off holds the watchers' lines, not the editor's
    net.say(w1, "hello");
    CHECK(chats(ed.events, "hello") == 1);
    net.host->moderation().setChatOff(true);
    net.say(w1, "spam");
    CHECK(chats(ed.events, "spam") == 0);
    net.say(ed, "edit talk");
    CHECK(chats(w1.events, "edit talk") == 1);
    net.host->moderation().setChatOff(false);
    // mute for ten minutes
    CHECK(net.host->moderation().mute(w2.client->me(), net.now));
    net.say(w2, "muted line");
    CHECK(chats(ed.events, "muted line") == 0);
    net.now += cw::kMuteMs;
    net.say(w2, "back again");
    CHECK(chats(ed.events, "back again") == 1);
    // slow mode for everyone but the host
    net.host->moderation().setSlowSeconds(30);
    net.say(ed, "one");
    net.say(ed, "two");
    CHECK(chats(w1.events, "one") == 1 && chats(w1.events, "two") == 0);
    net.now += 30000;
    net.say(ed, "three");
    CHECK(chats(w1.events, "three") == 1);
    net.hostStep(net.host->localChat("host a", net.now));
    net.hostStep(net.host->localChat("host b", net.now));
    net.run();
    CHECK(chats(w1.events, "host a") == 1 && chats(w1.events, "host b") == 1);

    // ban by name: a new address does not help, the name in other letters neither
    const uint32_t v2 = w2.client->me();
    net.hostStep(net.host->ban(v2));
    net.run();
    CHECK(!net.host->users().count(v2));
    CHECK(!net.host->watcher(v2));
    Peer &again = net.join("VIEWER2", "WATCHTOKEN234567", "10.9.9.9");
    CHECK(again.client->closedFor() == cc::Refusal::Banned);
    // the freed watcher place is open to another name
    Peer &w4 = net.join("Viewer4", "WATCHTOKEN234567", "10.0.0.8");
    CHECK(w4.client->state() == cc::ClientState::Live && w4.client->readOnly());
    // the host and an unknown user cannot be banned
    CHECK(net.host->ban(1).out.empty() && net.host->ban(999).out.empty());
}

static void testNoWatchToken()
{
    cc::HostConfig cfg;
    cfg.password = "";
    Net net(cfg);
    CHECK(!net.host->watchOn());
    // with no token and no password, anyone joins as an editor, as before
    Peer &a = net.join("Ana", "", "10.0.0.2");
    CHECK(a.client->state() == cc::ClientState::Live && !a.client->readOnly());
    CHECK(!net.host->watcher(a.client->me()));
}

int main()
{
    testTokensAndLinks();
    testModeration();
    testHostConfig();
    testWatchSession();
    testNoWatchToken();
    std::printf("coopwatch core: %d checks, %d failed\n", g_checks, g_fail);
    return g_fail ? EXIT_FAILURE : EXIT_SUCCESS;
}
