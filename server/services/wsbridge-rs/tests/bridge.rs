//! The bridge end to end on loopback: an in-process fake engine that checks the PROXY v2 header byte for byte and the
//! address the bridge connects from, then echoes (or greets and closes, as the login port does); a small masked
//! WebSocket client of our own.

use std::io::{Read, Write};
use std::net::{Ipv4Addr, Shutdown, SocketAddr, SocketAddrV4, TcpListener, TcpStream};
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};
use wsbridge::{proxy_v2, serve, Config, State};

#[derive(Clone, Copy)]
enum Mode {
    Echo,
    /// sends "challenge" at once, then closes (a login answer)
    GreetAndClose,
}

/// What the fake engine saw of one connection.
#[derive(Debug)]
struct Seen {
    peer: SocketAddr,
    header_ok: bool,
    eof: bool,
}

fn fake_engine(mode: Mode, expect_src: Ipv4Addr) -> (SocketAddrV4, Receiver<Seen>) {
    let l = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = match l.local_addr().unwrap() {
        SocketAddr::V4(a) => a,
        _ => unreachable!(),
    };
    let (tx, rx) = channel();
    thread::spawn(move || {
        for s in l.incoming() {
            let mut s = s.unwrap();
            let tx = tx.clone();
            thread::spawn(move || {
                let peer = s.peer_addr().unwrap();
                let mut h = [0u8; 28];
                let header_ok = s.read_exact(&mut h).is_ok() && h == proxy_v2(expect_src, addr);
                let mut eof = false;
                match mode {
                    Mode::Echo => {
                        let mut buf = [0u8; 4096];
                        loop {
                            match s.read(&mut buf) {
                                Ok(0) => {
                                    eof = true;
                                    break;
                                }
                                Ok(n) => {
                                    if s.write_all(&buf[..n]).is_err() {
                                        break;
                                    }
                                }
                                Err(_) => break,
                            }
                        }
                    }
                    Mode::GreetAndClose => {
                        let _ = s.write_all(b"challenge");
                        let _ = s.shutdown(Shutdown::Both);
                    }
                }
                let _ = tx.send(Seen { peer, header_ok, eof });
            });
        }
    });
    (addr, rx)
}

fn start(cfg: Config) -> SocketAddr {
    let l = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = l.local_addr().unwrap();
    thread::spawn(move || serve(l, Arc::new(cfg), Arc::new(State::default())));
    addr
}

fn cfg_for(login: SocketAddrV4, game: SocketAddrV4) -> Config {
    Config {
        routes: vec![("/login".into(), login), ("/game".into(), game)],
        ..Config::default()
    }
}

struct Client {
    s: TcpStream,
}

impl Client {
    /// Sends the upgrade request; returns the client and the whole answer head.
    fn open(bridge: SocketAddr, path: &str, extra: &str) -> (Client, String) {
        let mut s = TcpStream::connect(bridge).unwrap();
        s.set_read_timeout(Some(Duration::from_secs(15))).unwrap();
        let req = format!(
            "GET {path} HTTP/1.1\r\nHost: play.example.org\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\
             Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n{extra}\r\n"
        );
        s.write_all(req.as_bytes()).unwrap();
        let mut head = Vec::new();
        let mut b = [0u8; 1];
        while !head.ends_with(b"\r\n\r\n") {
            match s.read(&mut b) {
                Ok(1) => head.push(b[0]),
                _ => break,
            }
        }
        let mut text = String::from_utf8(head).unwrap();
        if !text.starts_with("HTTP/1.1 101") {
            let mut body = String::new();
            let _ = s.read_to_string(&mut body);
            text.push_str(&body);
        }
        (Client { s }, text)
    }

    fn send_raw(&mut self, first: u8, payload: &[u8], masked: bool) {
        self.try_send_raw(first, payload, masked).unwrap();
    }

    /// Like send_raw, but a write the bridge already refused (it closed the
    /// socket after its close frame) comes back as an error.
    fn try_send_raw(&mut self, first: u8, payload: &[u8], masked: bool) -> std::io::Result<()> {
        let mut f = vec![first];
        let m = if masked { 0x80 } else { 0 };
        if payload.len() < 126 {
            f.push(m | payload.len() as u8);
        } else {
            f.push(m | 126);
            f.extend_from_slice(&(payload.len() as u16).to_be_bytes());
        }
        let key = [0x37, 0xfa, 0x21, 0x3d];
        if masked {
            f.extend_from_slice(&key);
            f.extend(payload.iter().enumerate().map(|(i, b)| b ^ key[i & 3]));
        } else {
            f.extend_from_slice(payload);
        }
        self.s.write_all(&f)
    }

    fn send(&mut self, opcode: u8, payload: &[u8]) {
        self.send_raw(0x80 | opcode, payload, true);
    }

    /// One frame from the bridge: (opcode, payload); None when the socket ends.
    fn recv(&mut self) -> Option<(u8, Vec<u8>)> {
        let mut h = [0u8; 2];
        self.s.read_exact(&mut h).ok()?;
        assert_eq!(h[1] & 0x80, 0, "server frames are never masked");
        assert_eq!(h[0] & 0x80, 0x80, "the bridge sends whole frames");
        let len = match h[1] & 0x7f {
            126 => {
                let mut b = [0u8; 2];
                self.s.read_exact(&mut b).ok()?;
                u16::from_be_bytes(b) as usize
            }
            127 => {
                let mut b = [0u8; 8];
                self.s.read_exact(&mut b).ok()?;
                u64::from_be_bytes(b) as usize
            }
            n => n as usize,
        };
        let mut p = vec![0u8; len];
        self.s.read_exact(&mut p).ok()?;
        Some((h[0] & 0x0f, p))
    }

    /// Binary messages until `n` bytes came; the frames in between that are not binary fail the test.
    fn recv_bytes(&mut self, n: usize) -> Vec<u8> {
        let mut out = Vec::new();
        while out.len() < n {
            let (op, p) = self.recv().expect("a binary message");
            assert_eq!(op, 2, "binary messages only");
            out.extend(p);
        }
        out
    }

    fn expect_close(&mut self) -> u16 {
        loop {
            match self.recv() {
                Some((8, p)) => return u16::from_be_bytes([p[0], p[1]]),
                Some((2, _)) => continue,
                other => panic!("expected a close frame, got {other:?}"),
            }
        }
    }
}

const CF: &str = "CF-Connecting-IP: 203.0.113.7\r\n";

#[test]
fn echo_both_ways_with_the_players_address() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (login, _) = fake_engine(Mode::GreetAndClose, ip);
    let (game, seen) = fake_engine(Mode::Echo, ip);
    let bridge = start(cfg_for(login, game));
    let (mut c, head) = Client::open(bridge, "/game", CF);
    assert!(head.starts_with("HTTP/1.1 101"), "{head}");
    assert!(
        head.contains("Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=\r\n"),
        "{head}"
    );
    // one message each way, a big one (16 bit length), a fragmented one, a ping in the middle of it
    c.send(2, b"\x05\x00hello");
    assert_eq!(c.recv_bytes(7), b"\x05\x00hello");
    let big: Vec<u8> = (0..3000u32).map(|i| (i % 251) as u8).collect();
    c.send(2, &big);
    assert_eq!(c.recv_bytes(big.len()), big);
    c.send_raw(0x02, b"part1-", true);
    c.send(9, b"are you there");
    assert_eq!(
        c.recv(),
        Some((10, b"are you there".to_vec())),
        "a pong with the ping's payload"
    );
    c.send_raw(0x00, b"part2-", true);
    c.send_raw(0x80, b"end", true);
    assert_eq!(c.recv_bytes(15), b"part1-part2-end");
    // the client closes: the same code back, the engine sees its end of file
    c.send(8, &1000u16.to_be_bytes());
    assert_eq!(c.expect_close(), 1000);
    let s = seen.recv_timeout(Duration::from_secs(10)).unwrap();
    assert!(
        s.header_ok,
        "the PROXY v2 header carries CF-Connecting-IP and the engine's port"
    );
    assert_eq!(
        s.peer.ip().to_string(),
        "127.0.0.2",
        "the bridge connects from its own loopback address"
    );
    assert!(s.eof, "the engine's connection ends cleanly");
}

#[test]
fn engine_closes_first() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (login, seen) = fake_engine(Mode::GreetAndClose, ip);
    let (game, _) = fake_engine(Mode::Echo, ip);
    let bridge = start(cfg_for(login, game));
    let (mut c, head) = Client::open(bridge, "/login", CF);
    assert!(head.starts_with("HTTP/1.1 101"), "{head}");
    assert_eq!(c.recv_bytes(9), b"challenge");
    assert_eq!(c.expect_close(), 1000, "the engine's end becomes a normal close");
    c.send(8, &1000u16.to_be_bytes());
    assert!(c.recv().is_none(), "then the socket ends");
    assert!(seen.recv_timeout(Duration::from_secs(10)).unwrap().header_ok);
}

#[test]
fn refusals() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (login, _) = fake_engine(Mode::GreetAndClose, ip);
    let (game, _) = fake_engine(Mode::Echo, ip);
    let bridge = start(cfg_for(login, game));
    let (_, h) = Client::open(bridge, "/other", CF);
    assert!(h.starts_with("HTTP/1.1 404"), "{h}");
    let (_, h) = Client::open(bridge, "/game", "");
    assert!(h.starts_with("HTTP/1.1 403"), "no CF-Connecting-IP: {h}");
    // a plain request (what curl sees through the tunnel): 426 and the bridge's mark
    let mut s = TcpStream::connect(bridge).unwrap();
    s.write_all(b"GET /login HTTP/1.1\r\nHost: x\r\nCF-Connecting-IP: 1.2.3.4\r\n\r\n")
        .unwrap();
    let mut t = String::new();
    s.read_to_string(&mut t).unwrap();
    assert!(
        t.starts_with("HTTP/1.1 426") && t.contains("X-Chaos-Bridge: wsbridge"),
        "{t}"
    );
    // the local health check, never through the tunnel
    let mut s = TcpStream::connect(bridge).unwrap();
    s.write_all(b"GET /healthz HTTP/1.1\r\nHost: x\r\n\r\n").unwrap();
    let mut t = String::new();
    s.read_to_string(&mut t).unwrap();
    assert!(t.starts_with("HTTP/1.1 200") && t.contains("ok open="), "{t}");
    let mut s = TcpStream::connect(bridge).unwrap();
    s.write_all(b"GET /healthz HTTP/1.1\r\nHost: x\r\nCF-Connecting-IP: 1.2.3.4\r\n\r\n")
        .unwrap();
    let mut t = String::new();
    s.read_to_string(&mut t).unwrap();
    assert!(
        t.starts_with("HTTP/1.1 404"),
        "healthz is not served through the tunnel: {t}"
    );
}

#[test]
fn development_flag_takes_the_socket_address() {
    let (login, _) = fake_engine(Mode::GreetAndClose, Ipv4Addr::LOCALHOST);
    let (game, seen) = fake_engine(Mode::Echo, Ipv4Addr::LOCALHOST);
    let bridge = start(Config {
        allow_missing_cf_ip: true,
        source: None,
        ..cfg_for(login, game)
    });
    let (mut c, h) = Client::open(bridge, "/game", "");
    assert!(h.starts_with("HTTP/1.1 101"), "{h}");
    c.send(2, b"x");
    assert_eq!(c.recv_bytes(1), b"x");
    c.send(8, &1000u16.to_be_bytes());
    c.expect_close();
    let s = seen.recv_timeout(Duration::from_secs(10)).unwrap();
    assert!(s.header_ok && s.peer.ip().to_string() == "127.0.0.1");
}

#[test]
fn per_address_cap_and_engine_down() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (game, _) = fake_engine(Mode::Echo, ip);
    // a port nobody listens on for the login route
    let dead = TcpListener::bind("127.0.0.1:0").unwrap();
    let dead_addr = match dead.local_addr().unwrap() {
        SocketAddr::V4(a) => a,
        _ => unreachable!(),
    };
    drop(dead);
    let bridge = start(Config {
        max_per_ip: 2,
        ..cfg_for(dead_addr, game)
    });
    let (_c1, h1) = Client::open(bridge, "/game", CF);
    let (_c2, h2) = Client::open(bridge, "/game", CF);
    let (_, h3) = Client::open(bridge, "/game", CF);
    assert!(h1.starts_with("HTTP/1.1 101") && h2.starts_with("HTTP/1.1 101"));
    assert!(h3.starts_with("HTTP/1.1 429"), "a third from one address: {h3}");
    let (_, h4) = Client::open(bridge, "/game", "CF-Connecting-IP: 198.51.100.4\r\n");
    assert!(h4.starts_with("HTTP/1.1 101"), "another address: {h4}");
    let (_, h5) = Client::open(bridge, "/login", "CF-Connecting-IP: 198.51.100.5\r\n");
    assert!(h5.starts_with("HTTP/1.1 502"), "the engine is down: {h5}");
}

#[test]
fn message_rate_text_and_unmasked() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (game, _) = fake_engine(Mode::Echo, ip);
    let bridge = start(Config {
        msg_rate: 5,
        msg_burst: 5,
        ..cfg_for(game, game)
    });
    let (mut c, _) = Client::open(bridge, "/game", CF);
    // The bridge closes the socket once the rate is over, so a later write
    // may meet a broken pipe: stop sending then and read the close frame.
    for _ in 0..20 {
        if c.try_send_raw(0x82, b"z", true).is_err() {
            break;
        }
    }
    assert_eq!(c.expect_close(), 1008, "over the message rate");
    let (mut c, _) = Client::open(bridge, "/game", CF);
    c.send(1, b"text");
    assert_eq!(c.expect_close(), 1003, "binary only");
    let (mut c, _) = Client::open(bridge, "/game", CF);
    c.send_raw(0x82, b"plain", false);
    assert_eq!(c.expect_close(), 1002, "a client frame must be masked");
    let (mut c, _) = Client::open(bridge, "/game", CF);
    c.send(2, &vec![0u8; 70_000][..65_535]);
    let mut big = vec![0x82u8, 0x80 | 127];
    big.extend_from_slice(&(1u64 << 20).to_be_bytes());
    c.s.write_all(&big).unwrap();
    assert_eq!(c.expect_close(), 1009, "a message over --max-message");
}

#[test]
fn idle_connections_close() {
    let ip = Ipv4Addr::new(203, 0, 113, 7);
    let (game, seen) = fake_engine(Mode::Echo, ip);
    let bridge = start(Config {
        idle: Duration::from_secs(5),
        ..cfg_for(game, game)
    });
    let (mut c, _) = Client::open(bridge, "/game", CF);
    let t = Instant::now();
    assert_eq!(c.expect_close(), 1001);
    let waited = t.elapsed();
    assert!(
        waited >= Duration::from_secs(5) && waited < Duration::from_secs(9),
        "{waited:?}"
    );
    c.send(8, &1001u16.to_be_bytes());
    assert!(c.recv().is_none());
    assert!(seen.recv_timeout(Duration::from_secs(10)).unwrap().header_ok);
}

#[test]
fn fragment_and_pong_floods_are_rate_limited() {
    let ip = Ipv4Addr::new(203, 0, 113, 8);
    let (game, _) = fake_engine(Mode::Echo, ip);
    let bridge = start(Config {
        msg_rate: 5,
        msg_burst: 5,
        ..cfg_for(game, game)
    });

    // Fragment flood: 1 non-FIN OP_BINARY + non-FIN empty OP_CONT frames hit --msg-rate
    let (mut c, _) = Client::open(bridge, "/game", CF);
    if c.try_send_raw(0x02, b"a", true).is_ok() {
        for _ in 0..20 {
            if c.try_send_raw(0x00, b"", true).is_err() {
                break;
            }
        }
    }
    assert_eq!(c.expect_close(), 1008, "fragment flood hits rate limit");

    // Unsolicited OP_PONG flood hits --msg-rate
    let (mut c, _) = Client::open(bridge, "/game", CF);
    for _ in 0..20 {
        if c.try_send_raw(0x8a, b"", true).is_err() {
            break;
        }
    }
    assert_eq!(c.expect_close(), 1008, "unsolicited pong flood hits rate limit");

    // Fragmented OP_TEXT is rejected on the first frame with 1003
    let (mut c, _) = Client::open(bridge, "/game", CF);
    c.send_raw(0x01, b"hi", true);
    assert_eq!(c.expect_close(), 1003, "fragmented text rejected immediately");
}
