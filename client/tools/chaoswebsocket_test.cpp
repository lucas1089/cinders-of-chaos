// Test of the pure core of the game over a WebSocket (base patch 0221, O826): the address rules, the three read rules
// of Connection on the message bytes, the limits. ci.yml cuts src/framework/net/chaoswebsocket.h out of
// client/base-patches/0221-game-websocket.patch with awk (the line is in CLAUDE.md) and builds this file against it.
#include "chaoswebsocket.h"

#include <cstdio>
#include <string>
#include <vector>

static int failures = 0;

static void check(bool ok, const std::string& what)
{
    if (!ok) {
        std::printf("FAIL %s\n", what.c_str());
        ++failures;
    }
}

static bool parses(const std::string& text, ChaosWs::Url& url)
{
    std::string error;
    return ChaosWs::parseUrl(text, url, error);
}

static void testUrls()
{
    ChaosWs::Url u;
    check(parses("wss://play.example.org/login", u), "plain wss");
    check(u.tls && u.host == "play.example.org" && u.port == 443 && u.path == "/login", "wss fields");
    check(parses("WSS://Play.Example.ORG", u), "upper case scheme and host");
    check(u.host == "play.example.org" && u.path == "/", "host lowered, empty path is /");
    check(parses("wss://play.example.org:8443/a/game", u) && u.port == 8443 && u.path == "/a/game", "port and long path");
    check(ChaosWs::hostHeader(u) == "play.example.org:8443", "host header with a port");
    check(ChaosWs::withPath(u, "/game") == "wss://play.example.org:8443/game", "same server, other path");
    check(parses("wss://203.0.113.9/game", u) && u.host == "203.0.113.9", "IPv4 host over TLS");
    check(parses("ws://127.0.0.1:48099/login", u) && !u.tls && u.port == 48099, "ws to loopback");
    check(parses("ws://localhost/game", u) && u.port == 80, "ws to localhost");
    check(ChaosWs::hostHeader(u) == "localhost", "host header without the scheme's port");
    check(parses("wss://play.example.org", u) && ChaosWs::hostHeader(u) == "play.example.org", "host header wss 443");

    const char* bad[] = {
        "",
        "play.example.org:7171",
        "http://play.example.org/login",
        "ws://203.0.113.9/game",      // plain ws only to loopback
        "ws://play.example.org/game", // plain ws only to loopback
        "ws://127.0.0.256/game",      // not an IPv4 address, so not loopback
        "wss://user@play.example.org/login",
        "wss://[::1]/login",
        "wss://play.example.org/login?x=1",
        "wss://play.example.org/login#a",
        "wss://play.example.org:0/login",
        "wss://play.example.org:65536/login",
        "wss://play.example.org:/login",
        "wss://play.example.org:44a/login",
        "wss:///login",
        "wss://.example.org/login",
        "wss://example.org-/login",
        "wss://exa mple.org/login",
    };
    for (const char* b : bad) {
        std::string error;
        check(!ChaosWs::parseUrl(b, u, error) && !error.empty(), std::string("refused: ") + b);
    }
    check(!parses("wss://" + std::string(ChaosWs::URL_LIMIT, 'a'), u), "too long refused");

    check(ChaosWs::isUrl("wss://x") && ChaosWs::isUrl("WS://x") && !ChaosWs::isUrl("127.0.0.1:7171") &&
              !ChaosWs::isUrl("http://x"),
          "isUrl");
    check(ChaosWs::isIPv4("1.2.3.4") && !ChaosWs::isIPv4("1.2.3") && !ChaosWs::isIPv4("1.2.3.4.5") &&
              !ChaosWs::isIPv4("1..2.3") && !ChaosWs::isIPv4("1.2.3.4.") && !ChaosWs::isIPv4("1234.1.1.1"),
          "isIPv4");
    check(ChaosWs::isLoopbackHost("127.0.0.2") && !ChaosWs::isLoopbackHost("128.0.0.1") &&
              !ChaosWs::isLoopbackHost("127.example.org"),
          "loopback hosts");
}

static void put(ChaosWs::Input& in, const std::string& s)
{
    check(in.append(reinterpret_cast<const uint8_t*>(s.data()), s.size()), "append " + s);
}

static std::string take(ChaosWs::Input& in, size_t n)
{
    std::string s(reinterpret_cast<const char*>(in.data()), n);
    in.consume(n);
    return s;
}

static void testInput()
{
    using ChaosWs::ReadMode;
    ChaosWs::Input in;
    check(ChaosWs::ready(in, ReadMode::Exact, 2, "", 100) == 0, "nothing there");
    check(ChaosWs::ready(in, ReadMode::Some, 0, "", 100) == 0, "read_some waits for bytes");
    // a packet split over two messages, then two packets in one message: the stream is what counts
    put(in, "\x05");
    check(ChaosWs::ready(in, ReadMode::Exact, 2, "", 100) == 0, "half a header waits");
    put(in, std::string("\x00hel", 4));
    check(ChaosWs::ready(in, ReadMode::Exact, 2, "", 100) == 2, "header ready");
    check(take(in, 2) == std::string("\x05\x00", 2), "header bytes");
    check(ChaosWs::ready(in, ReadMode::Exact, 5, "", 100) == 0, "body waits for its last bytes");
    put(in, "loabc\nxyz");
    check(ChaosWs::ready(in, ReadMode::Exact, 5, "", 100) == 5 && take(in, 5) == "hello", "body over two messages");
    check(ChaosWs::ready(in, ReadMode::Until, 0, "\n", 100) == 4 && take(in, 4) == "abc\n", "read_until with its delim");
    check(ChaosWs::ready(in, ReadMode::Until, 0, "\n", 100) == 0, "no delim yet");
    check(ChaosWs::ready(in, ReadMode::Until, 0, "", 100) == 0, "empty delim never ready");
    check(ChaosWs::ready(in, ReadMode::Some, 0, "", 2) == 2 && take(in, 2) == "xy", "read_some up to its max");
    check(ChaosWs::ready(in, ReadMode::Some, 0, "", 100) == 1 && take(in, 1) == "z", "read_some the rest");
    check(in.size() == 0, "all consumed");
    check(ChaosWs::ready(in, ReadMode::None, 3, "", 100) == 0, "no pending read");
    put(in, "ab\r\n\r\nc");
    check(ChaosWs::ready(in, ReadMode::Until, 0, "\r\n\r\n", 100) == 6, "multi-byte delim");
    in.consume(100);
    check(in.size() == 0, "consume past the end is clamped");
    check(ChaosWs::ready(in, ReadMode::Exact, 0, "", 100) == 0, "read of 0 bytes never ready");

    // the limit of unread bytes; reading makes room again; compaction keeps the order
    ChaosWs::Input big;
    std::vector<uint8_t> chunk(ChaosWs::INPUT_LIMIT / 4);
    for (size_t i = 0; i < chunk.size(); ++i)
        chunk[i] = static_cast<uint8_t>(i * 13);
    for (int i = 0; i < 4; ++i)
        check(big.append(chunk.data(), chunk.size()), "fill to the limit");
    check(!big.append(chunk.data(), 1), "one byte over the limit refused");
    check(big.size() == ChaosWs::INPUT_LIMIT, "refused bytes not kept");
    big.consume(chunk.size() * 3);
    check(big.append(chunk.data(), chunk.size()), "room after reading");
    bool same = big.size() == chunk.size() * 2;
    for (size_t i = 0; same && i < chunk.size(); ++i)
        same = big.data()[i] == chunk[i] && big.data()[i + chunk.size()] == chunk[i];
    check(same, "order kept over compaction");
    big.clear();
    check(big.size() == 0, "clear");
    std::vector<uint8_t> huge(ChaosWs::INPUT_LIMIT + 1);
    check(!big.append(huge.data(), huge.size()), "one append over the limit refused");
}

static void testLimits()
{
    check(ChaosWs::SEND_CHUNK <= 64u * 1024u, "a sent message fits the bridge's 64 KiB");
    check(ChaosWs::MESSAGE_LIMIT <= ChaosWs::INPUT_LIMIT, "a message fits the unread limit");
    check(ChaosWs::IDLE_SECONDS < 100, "keep-alive under Cloudflare's 100 s idle cut");
    check(ChaosWs::HANDSHAKE_SECONDS > 0 && ChaosWs::HANDSHAKE_SECONDS <= 30, "handshake time");
    check(std::string(ChaosWs::closeText(1009)) == "message too large" &&
              std::string(ChaosWs::closeText(4999)) == "closed",
          "close texts");
}

int main()
{
    testUrls();
    testInput();
    testLimits();
    if (failures) {
        std::printf("%d failure(s)\n", failures);
        return 1;
    }
    std::printf("chaoswebsocket: all passed\n");
    return 0;
}
