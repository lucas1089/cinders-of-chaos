//! The WebSocket bridge of the Cloudflare tunnel (O826, server/README.md "Cloudflare WebSocket tunnel (O826)").
//!
//! ```text
//! client --wss://play.DOMAIN/login|/game--> Cloudflare --> cloudflared (outbound tunnel on the VPS)
//!        --> this bridge on 127.0.0.1 --> PROXY v2 header (the player's address) --> the engine 127.0.0.1:7171 / 7172
//! ```
//!
//! One binary WebSocket message carries the exact bytes of one TCP read (server to client) or whatever the client sent
//! in one message (a whole game packet); the bridge never looks inside them. The player's address comes from the
//! `CF-Connecting-IP` header. That header is believed only because the bridge listens on a loopback address, where
//! only cloudflared (and root) can reach it; [`Config::validate`] refuses any other listen address. Without the header
//! a connection is refused (403) unless the development flag `--allow-missing-cf-ip` is given.
//!
//! The engine trusts the PROXY header only from the addresses of `proxyProtocolTrusted` (src-patch 0025). The bridge
//! therefore connects from its own loopback address, 127.0.0.2 by default (`--source`), and that address alone goes into
//! `proxyProtocolTrusted`; 127.0.0.1 stays a direct connection for the watchdog and the health check.
//!
//! Limits: open connections per player address and in all, new connections per address and minute, messages per
//! second per connection (a token bucket), the size of one message, an idle timeout. Std only, no other crate.
#![deny(unsafe_code)]

use std::collections::HashMap;
use std::io::{self, Read, Write};
use std::net::{IpAddr, Ipv4Addr, Shutdown, SocketAddr, SocketAddrV4, TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

/// The GUID of RFC 6455 section 1.3.
pub const WS_GUID: &str = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
/// The 12 signature bytes of a PROXY protocol v2 header.
pub const PROXY_V2_SIGNATURE: [u8; 12] = [0x0D, 0x0A, 0x0D, 0x0A, 0x00, 0x0D, 0x0A, 0x51, 0x55, 0x49, 0x54, 0x0A];
/// The HTTP head of the upgrade request: at most this many bytes, within [`HANDSHAKE_TIMEOUT`].
pub const MAX_HEAD: usize = 8192;
pub const HANDSHAKE_TIMEOUT: Duration = Duration::from_secs(10);
/// After the bridge sent its close frame it waits this long for the client's.
pub const CLOSE_WAIT: Duration = Duration::from_secs(5);
/// How often a blocked read wakes up to look at the idle clock and the other side.
const POLL: Duration = Duration::from_millis(500);
/// A write that makes no progress for this long ends the connection.
const WRITE_TIMEOUT: Duration = Duration::from_secs(15);
/// One read from the engine; one WebSocket message at most this large goes to the client.
const TCP_READ: usize = 16 * 1024;
/// Stack of each connection thread (two per connection): the threads only copy bytes.
const THREAD_STACK: usize = 128 * 1024;

// ---------------------------------------------------------------------------------------------------------------------
// SHA-1 and base64: only for Sec-WebSocket-Accept

/// SHA-1 of `data` (FIPS 180-4). Used for the handshake answer only, never for security.
pub fn sha1(data: &[u8]) -> [u8; 20] {
    let mut h: [u32; 5] = [0x6745_2301, 0xEFCD_AB89, 0x98BA_DCFE, 0x1032_5476, 0xC3D2_E1F0];
    let mut msg = data.to_vec();
    msg.push(0x80);
    while msg.len() % 64 != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&(data.len() as u64).wrapping_mul(8).to_be_bytes());
    for chunk in msg.chunks(64) {
        let mut w = [0u32; 80];
        for (i, word) in w.iter_mut().take(16).enumerate() {
            *word = u32::from_be_bytes([chunk[4 * i], chunk[4 * i + 1], chunk[4 * i + 2], chunk[4 * i + 3]]);
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let (mut a, mut b, mut c, mut d, mut e) = (h[0], h[1], h[2], h[3], h[4]);
        for (i, wi) in w.iter().enumerate() {
            let (f, k) = match i {
                0..=19 => ((b & c) | (!b & d), 0x5A82_7999),
                20..=39 => (b ^ c ^ d, 0x6ED9_EBA1),
                40..=59 => ((b & c) | (b & d) | (c & d), 0x8F1B_BCDC),
                _ => (b ^ c ^ d, 0xCA62_C1D6),
            };
            let t = a
                .rotate_left(5)
                .wrapping_add(f)
                .wrapping_add(e)
                .wrapping_add(k)
                .wrapping_add(*wi);
            e = d;
            d = c;
            c = b.rotate_left(30);
            b = a;
            a = t;
        }
        for (hv, v) in h.iter_mut().zip([a, b, c, d, e]) {
            *hv = hv.wrapping_add(v);
        }
    }
    let mut out = [0u8; 20];
    for (i, v) in h.iter().enumerate() {
        out[4 * i..4 * i + 4].copy_from_slice(&v.to_be_bytes());
    }
    out
}

const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/// Standard base64 with padding.
pub fn base64(data: &[u8]) -> String {
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for c in data.chunks(3) {
        let n =
            (u32::from(c[0]) << 16) | (u32::from(*c.get(1).unwrap_or(&0)) << 8) | u32::from(*c.get(2).unwrap_or(&0));
        out.push(B64[(n >> 18) as usize & 63] as char);
        out.push(B64[(n >> 12) as usize & 63] as char);
        out.push(if c.len() > 1 {
            B64[(n >> 6) as usize & 63] as char
        } else {
            '='
        });
        out.push(if c.len() > 2 { B64[n as usize & 63] as char } else { '=' });
    }
    out
}

/// Sec-WebSocket-Accept for a Sec-WebSocket-Key.
pub fn accept_key(key: &str) -> String {
    base64(&sha1(format!("{key}{WS_GUID}").as_bytes()))
}

/// A Sec-WebSocket-Key must be base64 of 16 bytes: 22 characters and "==".
pub fn valid_key(key: &str) -> bool {
    key.len() == 24 && key.ends_with("==") && key[..22].bytes().all(|b| B64.contains(&b))
}

// ---------------------------------------------------------------------------------------------------------------------
// HTTP: the upgrade request and the refusals

/// A refused request: the status line and a short reason (never the client's own text).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Refusal {
    BadRequest(&'static str),
    Forbidden(&'static str),
    NotFound,
    MethodNotAllowed,
    UpgradeRequired,
    TooMany(&'static str),
    BadGateway,
    Unavailable(&'static str),
}

impl Refusal {
    pub fn status(&self) -> (u16, &'static str) {
        match self {
            Refusal::BadRequest(_) => (400, "Bad Request"),
            Refusal::Forbidden(_) => (403, "Forbidden"),
            Refusal::NotFound => (404, "Not Found"),
            Refusal::MethodNotAllowed => (405, "Method Not Allowed"),
            Refusal::UpgradeRequired => (426, "Upgrade Required"),
            Refusal::TooMany(_) => (429, "Too Many Requests"),
            Refusal::BadGateway => (502, "Bad Gateway"),
            Refusal::Unavailable(_) => (503, "Service Unavailable"),
        }
    }

    pub fn reason(&self) -> &'static str {
        match self {
            Refusal::BadRequest(r) | Refusal::Forbidden(r) | Refusal::TooMany(r) | Refusal::Unavailable(r) => r,
            Refusal::NotFound => "unknown path",
            Refusal::MethodNotAllowed => "GET only",
            Refusal::UpgradeRequired => "a WebSocket upgrade is required",
            Refusal::BadGateway => "the game server did not answer",
        }
    }

    /// The whole HTTP answer. `X-Chaos-Bridge` lets `chaos-ctl.sh cf-tunnel-status` see that a plain HTTPS request to
    /// the public hostname reached this bridge through the tunnel.
    pub fn response(&self) -> Vec<u8> {
        let (code, text) = self.status();
        let body = format!("{}\n", self.reason());
        let extra = match self {
            Refusal::UpgradeRequired => "Upgrade: websocket\r\nSec-WebSocket-Version: 13\r\n",
            _ => "",
        };
        format!(
            "HTTP/1.1 {code} {text}\r\nX-Chaos-Bridge: wsbridge\r\nContent-Type: text/plain\r\nContent-Length: {}\r\n\
             Cache-Control: no-store\r\nConnection: close\r\n{extra}\r\n{body}",
            body.len()
        )
        .into_bytes()
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Request {
    pub method: String,
    /// without the query string
    pub path: String,
    /// names in lower case, in order
    pub headers: Vec<(String, String)>,
}

impl Request {
    /// The value of a header that appears once; `Err` when it appears more than once.
    pub fn header(&self, name: &str) -> Result<Option<&str>, Refusal> {
        let mut found = None;
        for (n, v) in &self.headers {
            if n == name {
                if found.is_some() {
                    return Err(Refusal::BadRequest("a header appears twice"));
                }
                found = Some(v.as_str());
            }
        }
        Ok(found)
    }

    fn has_token(&self, name: &str, token: &str) -> bool {
        self.headers
            .iter()
            .filter(|(n, _)| n == name)
            .any(|(_, v)| v.split(',').any(|t| t.trim().eq_ignore_ascii_case(token)))
    }
}

/// Index just past the "\r\n\r\n" that ends the head, if it is there.
pub fn head_end(buf: &[u8]) -> Option<usize> {
    buf.windows(4).position(|w| w == b"\r\n\r\n").map(|p| p + 4)
}

/// Parses an HTTP/1.1 request head (up to and with the blank line).
pub fn parse_request(head: &[u8]) -> Result<Request, Refusal> {
    let text = std::str::from_utf8(head).map_err(|_| Refusal::BadRequest("the request is not text"))?;
    let mut lines = text.split("\r\n");
    let first = lines.next().unwrap_or("");
    let mut parts = first.split(' ');
    let (method, target, version) = match (parts.next(), parts.next(), parts.next(), parts.next()) {
        (Some(m), Some(t), Some(v), None) if !m.is_empty() && !t.is_empty() => (m, t, v),
        _ => return Err(Refusal::BadRequest("bad request line")),
    };
    if version != "HTTP/1.1" {
        return Err(Refusal::BadRequest("HTTP/1.1 only"));
    }
    if !target.starts_with('/') || target.bytes().any(|b| b <= b' ' || b >= 0x7F) {
        return Err(Refusal::BadRequest("bad request target"));
    }
    let path = target.split(['?', '#']).next().unwrap_or("/").to_string();
    let mut headers = Vec::new();
    for line in lines {
        if line.is_empty() {
            break;
        }
        let (name, value) = line.split_once(':').ok_or(Refusal::BadRequest("bad header line"))?;
        if name.is_empty()
            || name
                .bytes()
                .any(|b| !(b.is_ascii_alphanumeric() || b == b'-' || b == b'_'))
        {
            return Err(Refusal::BadRequest("bad header name"));
        }
        if headers.len() >= 64 {
            return Err(Refusal::BadRequest("too many headers"));
        }
        headers.push((name.to_ascii_lowercase(), value.trim().to_string()));
    }
    Ok(Request {
        method: method.to_string(),
        path,
        headers,
    })
}

/// The checks of an upgrade request that need no configuration; returns the Sec-WebSocket-Key.
pub fn check_upgrade(req: &Request) -> Result<String, Refusal> {
    if req.method != "GET" {
        return Err(Refusal::MethodNotAllowed);
    }
    if !req.has_token("upgrade", "websocket") || !req.has_token("connection", "upgrade") {
        return Err(Refusal::UpgradeRequired);
    }
    if req.header("sec-websocket-version")? != Some("13") {
        return Err(Refusal::UpgradeRequired);
    }
    match req.header("sec-websocket-key")? {
        Some(k) if valid_key(k) => Ok(k.to_string()),
        _ => Err(Refusal::BadRequest("bad Sec-WebSocket-Key")),
    }
}

/// The 101 answer.
pub fn switching_response(key: &str) -> Vec<u8> {
    format!(
        "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {}\r\n\r\n",
        accept_key(key)
    )
    .into_bytes()
}

// ---------------------------------------------------------------------------------------------------------------------
// The player's address

/// A stable IPv4 stand-in for an IPv6 player, in 240.0.0.0/4 (reserved, never a real player): FNV-1a of the /64 prefix,
/// so one home network keeps one address for bans and the per-address limits. The engine stores IPv4 only.
pub fn pseudo_ipv4(v6: std::net::Ipv6Addr) -> Ipv4Addr {
    let mut h: u32 = 0x811C_9DC5;
    for b in &v6.octets()[..8] {
        h ^= u32::from(*b);
        h = h.wrapping_mul(0x0100_0193);
    }
    Ipv4Addr::from(0xF000_0000 | (h & 0x0FFF_FFFF))
}

/// The player's IPv4 address from CF-Connecting-IP. An IPv6 player gets Cloudflare's Cf-Pseudo-IPv4 (when that
/// setting adds it, and it is in 240.0.0.0/4) or [`pseudo_ipv4`]. Without the header: refused, unless `allow_missing`
/// (development), then the socket's own peer.
pub fn client_ip(req: &Request, peer: IpAddr, allow_missing: bool) -> Result<Ipv4Addr, Refusal> {
    let Some(value) = req.header("cf-connecting-ip")? else {
        if !allow_missing {
            return Err(Refusal::Forbidden("no CF-Connecting-IP: only the tunnel may connect"));
        }
        return Ok(match peer {
            IpAddr::V4(v4) => v4,
            IpAddr::V6(v6) => v6.to_ipv4_mapped().unwrap_or_else(|| pseudo_ipv4(v6)),
        });
    };
    match value.parse::<IpAddr>() {
        Ok(IpAddr::V4(v4)) => Ok(v4),
        Ok(IpAddr::V6(v6)) => {
            if let Some(v4) = v6.to_ipv4_mapped() {
                return Ok(v4);
            }
            if let Some(p) = req.header("cf-pseudo-ipv4")?.and_then(|v| v.parse::<Ipv4Addr>().ok()) {
                if p.octets()[0] >= 240 {
                    return Ok(p);
                }
            }
            Ok(pseudo_ipv4(v6))
        }
        Err(_) => Err(Refusal::BadRequest("bad CF-Connecting-IP")),
    }
}

/// The PROXY protocol v2 header for one TCP/IPv4 connection (28 bytes): PROXY command, the player as source (port 0:
/// the tunnel hides it), the engine's port as destination.
pub fn proxy_v2(src: Ipv4Addr, dst: SocketAddrV4) -> [u8; 28] {
    let mut h = [0u8; 28];
    h[..12].copy_from_slice(&PROXY_V2_SIGNATURE);
    h[12] = 0x21; // version 2, PROXY
    h[13] = 0x11; // AF_INET, STREAM
    h[14..16].copy_from_slice(&12u16.to_be_bytes());
    h[16..20].copy_from_slice(&src.octets());
    h[20..24].copy_from_slice(&dst.ip().octets());
    h[24..26].copy_from_slice(&0u16.to_be_bytes());
    h[26..28].copy_from_slice(&dst.port().to_be_bytes());
    h
}

// ---------------------------------------------------------------------------------------------------------------------
// WebSocket frames (RFC 6455 section 5)

pub const OP_CONT: u8 = 0x0;
pub const OP_TEXT: u8 = 0x1;
pub const OP_BINARY: u8 = 0x2;
pub const OP_CLOSE: u8 = 0x8;
pub const OP_PING: u8 = 0x9;
pub const OP_PONG: u8 = 0xA;

pub const CLOSE_NORMAL: u16 = 1000;
pub const CLOSE_GOING_AWAY: u16 = 1001;
pub const CLOSE_PROTOCOL: u16 = 1002;
pub const CLOSE_UNSUPPORTED: u16 = 1003;
pub const CLOSE_POLICY: u16 = 1008;
pub const CLOSE_TOO_BIG: u16 = 1009;
pub const CLOSE_ERROR: u16 = 1011;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Frame {
    pub fin: bool,
    pub opcode: u8,
    pub payload: Vec<u8>,
}

#[derive(Debug)]
pub enum FrameError {
    Io(io::Error),
    /// a broken frame: close 1002
    Protocol(&'static str),
    /// longer than the limit: close 1009
    TooBig,
}

impl From<io::Error> for FrameError {
    fn from(e: io::Error) -> Self {
        FrameError::Io(e)
    }
}

/// Reads one frame from the client: masked (a client must mask), no extension bits, a known opcode, control frames
/// short and whole. A payload over `max` is not read.
pub fn read_frame<R: Read>(r: &mut R, max: usize) -> Result<Frame, FrameError> {
    let mut h = [0u8; 2];
    r.read_exact(&mut h)?;
    let fin = h[0] & 0x80 != 0;
    if h[0] & 0x70 != 0 {
        return Err(FrameError::Protocol("extension bits set"));
    }
    let opcode = h[0] & 0x0F;
    if !matches!(opcode, OP_CONT | OP_TEXT | OP_BINARY | OP_CLOSE | OP_PING | OP_PONG) {
        return Err(FrameError::Protocol("unknown opcode"));
    }
    if h[1] & 0x80 == 0 {
        return Err(FrameError::Protocol("a client frame must be masked"));
    }
    let len = match h[1] & 0x7F {
        126 => {
            let mut b = [0u8; 2];
            r.read_exact(&mut b)?;
            u64::from(u16::from_be_bytes(b))
        }
        127 => {
            let mut b = [0u8; 8];
            r.read_exact(&mut b)?;
            let n = u64::from_be_bytes(b);
            if n >> 63 != 0 {
                return Err(FrameError::Protocol("bad length"));
            }
            n
        }
        n => u64::from(n),
    };
    if opcode >= OP_CLOSE && (!fin || len > 125) {
        return Err(FrameError::Protocol("bad control frame"));
    }
    if len > max as u64 {
        return Err(FrameError::TooBig);
    }
    let mut mask = [0u8; 4];
    r.read_exact(&mut mask)?;
    let mut payload = vec![0u8; len as usize];
    r.read_exact(&mut payload)?;
    for (i, b) in payload.iter_mut().enumerate() {
        *b ^= mask[i & 3];
    }
    Ok(Frame { fin, opcode, payload })
}

/// One unmasked frame from the server, FIN set.
pub fn encode_frame(opcode: u8, payload: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(payload.len() + 10);
    out.push(0x80 | opcode);
    match payload.len() {
        n if n < 126 => out.push(n as u8),
        n if n <= 0xFFFF => {
            out.push(126);
            out.extend_from_slice(&(n as u16).to_be_bytes());
        }
        n => {
            out.push(127);
            out.extend_from_slice(&(n as u64).to_be_bytes());
        }
    }
    out.extend_from_slice(payload);
    out
}

pub fn close_frame(code: u16) -> Vec<u8> {
    encode_frame(OP_CLOSE, &code.to_be_bytes())
}

/// Puts the frames of one message back together: text and binary messages, continuation frames, control frames in
/// between. `push` returns a whole message when its last frame arrives.
#[derive(Default)]
pub struct Assembler {
    open: Option<(u8, Vec<u8>)>,
}

impl Assembler {
    pub fn push(&mut self, f: Frame, max: usize) -> Result<Option<(u8, Vec<u8>)>, FrameError> {
        match f.opcode {
            OP_CONT => {
                let Some((_, buf)) = self.open.as_mut() else {
                    return Err(FrameError::Protocol("continuation without a message"));
                };
                if buf.len() + f.payload.len() > max {
                    return Err(FrameError::TooBig);
                }
                buf.extend_from_slice(&f.payload);
                if f.fin {
                    return Ok(self.open.take());
                }
                Ok(None)
            }
            OP_TEXT | OP_BINARY => {
                if self.open.is_some() {
                    return Err(FrameError::Protocol("a new message inside a fragmented one"));
                }
                if f.fin {
                    return Ok(Some((f.opcode, f.payload)));
                }
                self.open = Some((f.opcode, f.payload));
                Ok(None)
            }
            _ => Err(FrameError::Protocol("not a data frame")),
        }
    }
}

/// Messages a second per connection, with a burst.
pub struct TokenBucket {
    tokens: f64,
    last: Instant,
    rate: f64,
    burst: f64,
}

impl TokenBucket {
    pub fn new(rate: u32, burst: u32, now: Instant) -> Self {
        TokenBucket {
            tokens: f64::from(burst),
            last: now,
            rate: f64::from(rate),
            burst: f64::from(burst),
        }
    }

    pub fn take(&mut self, now: Instant) -> bool {
        let dt = now.saturating_duration_since(self.last).as_secs_f64();
        self.last = now;
        self.tokens = (self.tokens + dt * self.rate).min(self.burst);
        if self.tokens >= 1.0 {
            self.tokens -= 1.0;
            true
        } else {
            false
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Configuration

#[derive(Debug, Clone, PartialEq)]
pub struct Config {
    pub listen: SocketAddr,
    /// path -> the engine's port
    pub routes: Vec<(String, SocketAddrV4)>,
    /// the loopback address the bridge connects from (the one in proxyProtocolTrusted); None: the system's choice
    pub source: Option<Ipv4Addr>,
    pub max_per_ip: usize,
    pub max_total: usize,
    pub new_per_ip_per_min: u32,
    pub msg_rate: u32,
    pub msg_burst: u32,
    pub max_message: usize,
    pub idle: Duration,
    pub allow_missing_cf_ip: bool,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            listen: SocketAddr::from(([127, 0, 0, 1], 8099)),
            routes: vec![
                ("/login".to_string(), SocketAddrV4::new(Ipv4Addr::LOCALHOST, 7171)),
                ("/game".to_string(), SocketAddrV4::new(Ipv4Addr::LOCALHOST, 7172)),
            ],
            source: Some(Ipv4Addr::new(127, 0, 0, 2)),
            max_per_ip: 16,
            max_total: 4000,
            new_per_ip_per_min: 60,
            msg_rate: 120,
            msg_burst: 400,
            max_message: 65536,
            idle: Duration::from_secs(120),
            allow_missing_cf_ip: false,
        }
    }
}

pub const USAGE: &str = "usage: wsbridge-rs [--listen 127.0.0.1:8099] [--route /login=127.0.0.1:7171 \
--route /game=127.0.0.1:7172] [--source 127.0.0.2|none] [--max-per-ip 16] [--max-total 4000] \
[--new-per-ip-per-min 60] [--msg-rate 120] [--msg-burst 400] [--max-message 65536] [--idle 120] \
[--allow-missing-cf-ip]";

fn num<T>(v: &str, name: &str, lo: T, hi: T) -> Result<T, String>
where
    T: std::str::FromStr + PartialOrd + std::fmt::Display,
{
    match v.parse::<T>() {
        Ok(n) if n >= lo && n <= hi => Ok(n),
        _ => Err(format!("{name}: a number from {lo} to {hi}")),
    }
}

impl Config {
    pub fn parse(args: &[String]) -> Result<Config, String> {
        let mut c = Config::default();
        let mut routes: Vec<(String, SocketAddrV4)> = Vec::new();
        let mut it = args.iter();
        while let Some(a) = it.next() {
            if a == "--allow-missing-cf-ip" {
                c.allow_missing_cf_ip = true;
                continue;
            }
            let v = it.next().ok_or_else(|| format!("{a} needs a value\n{USAGE}"))?;
            match a.as_str() {
                "--listen" => c.listen = v.parse().map_err(|_| format!("--listen: ADDRESS:PORT, not {v}"))?,
                "--route" => {
                    let (p, t) = v.split_once('=').ok_or("--route: /PATH=127.0.0.1:PORT")?;
                    let t: SocketAddrV4 = t.parse().map_err(|_| "--route: /PATH=127.0.0.1:PORT".to_string())?;
                    routes.push((p.to_string(), t));
                }
                "--source" => {
                    c.source = if v == "none" {
                        None
                    } else {
                        Some(
                            v.parse()
                                .map_err(|_| "--source: a 127.x.y.z address or none".to_string())?,
                        )
                    }
                }
                "--max-per-ip" => c.max_per_ip = num(v, a, 1, 1000)?,
                "--max-total" => c.max_total = num(v, a, 1, 100_000)?,
                "--new-per-ip-per-min" => c.new_per_ip_per_min = num(v, a, 1, 100_000)?,
                "--msg-rate" => c.msg_rate = num(v, a, 1, 100_000)?,
                "--msg-burst" => c.msg_burst = num(v, a, 1, 1_000_000)?,
                "--max-message" => c.max_message = num(v, a, 1024, 1 << 24)?,
                "--idle" => c.idle = Duration::from_secs(num(v, a, 5, 86_400)?),
                _ => return Err(format!("unknown option {a}\n{USAGE}")),
            }
        }
        if !routes.is_empty() {
            c.routes = routes;
        }
        c.validate()?;
        Ok(c)
    }

    /// The rules that keep CF-Connecting-IP believable: a loopback listen address (only cloudflared reaches it),
    /// loopback targets and source.
    pub fn validate(&self) -> Result<(), String> {
        if !self.listen.ip().is_loopback() {
            return Err(format!(
                "--listen {}: the bridge must listen on a loopback address (it believes CF-Connecting-IP only there)",
                self.listen
            ));
        }
        if self.routes.is_empty() {
            return Err("no --route".into());
        }
        for (i, (p, t)) in self.routes.iter().enumerate() {
            if !p.starts_with('/')
                || p.len() > 64
                || p.bytes().any(|b| !(b.is_ascii_alphanumeric() || b"/-_.".contains(&b)))
            {
                return Err(format!("--route: bad path {p}"));
            }
            if p == "/healthz" {
                return Err("--route: /healthz is the bridge's own".into());
            }
            if !t.ip().is_loopback() || t.port() == 0 {
                return Err(format!(
                    "--route {p}: the game server must be on a loopback address, with a port"
                ));
            }
            if self.routes[..i].iter().any(|(q, _)| q == p) {
                return Err(format!("--route: {p} twice"));
            }
        }
        if let Some(s) = self.source {
            if !s.is_loopback() {
                return Err("--source: a 127.x.y.z address (the one in proxyProtocolTrusted)".into());
            }
        }
        if self.msg_burst < self.msg_rate.min(1_000_000) / 10 {
            return Err("--msg-burst: at least a tenth of --msg-rate".into());
        }
        Ok(())
    }

    pub fn route(&self, path: &str) -> Option<SocketAddrV4> {
        self.routes.iter().find(|(p, _)| p == path).map(|(_, t)| *t)
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Limits per player address and in all

struct IpEntry {
    active: usize,
    window: Instant,
    opened: u32,
}

#[derive(Default)]
pub struct Gate {
    ips: Mutex<HashMap<Ipv4Addr, IpEntry>>,
}

impl Gate {
    /// One more relay for `ip`, or why not.
    pub fn admit(&self, ip: Ipv4Addr, cfg: &Config, now: Instant) -> Result<(), Refusal> {
        let mut ips = self.ips.lock().unwrap_or_else(|e| e.into_inner());
        if ips.len() > 50_000 {
            ips.retain(|_, e| e.active > 0 || now.saturating_duration_since(e.window) < Duration::from_secs(60));
        }
        let e = ips.entry(ip).or_insert(IpEntry {
            active: 0,
            window: now,
            opened: 0,
        });
        if now.saturating_duration_since(e.window) >= Duration::from_secs(60) {
            e.window = now;
            e.opened = 0;
        }
        if e.active >= cfg.max_per_ip {
            return Err(Refusal::TooMany("too many connections from this address"));
        }
        if e.opened >= cfg.new_per_ip_per_min {
            return Err(Refusal::TooMany("too many new connections from this address"));
        }
        e.active += 1;
        e.opened += 1;
        Ok(())
    }

    pub fn release(&self, ip: Ipv4Addr) {
        let mut ips = self.ips.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(e) = ips.get_mut(&ip) {
            e.active = e.active.saturating_sub(1);
        }
    }

    pub fn active(&self, ip: Ipv4Addr) -> usize {
        self.ips
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .get(&ip)
            .map_or(0, |e| e.active)
    }
}

/// Counters for /healthz and the log.
#[derive(Default)]
pub struct State {
    pub gate: Gate,
    pub open: AtomicUsize,
    pub relays: AtomicUsize,
    pub relayed_total: AtomicU64,
    pub refused_total: AtomicU64,
    log_seen: Mutex<HashMap<&'static str, (Option<Instant>, u32)>>,
}

fn should_log(prev: Option<Instant>, now: Instant) -> bool {
    match prev {
        None => true,
        Some(t) => now.saturating_duration_since(t) >= Duration::from_secs(10),
    }
}

impl State {
    /// One line to stderr per kind at most every 10 s (a flood cannot fill the log); the count of the quiet ones.
    pub fn log(&self, kind: &'static str, detail: &str) {
        let now = Instant::now();
        let mut seen = self.log_seen.lock().unwrap_or_else(|e| e.into_inner());
        let entry = seen.entry(kind).or_insert((None, 0));
        if !should_log(entry.0, now) {
            entry.1 += 1;
            return;
        }
        let quiet = std::mem::replace(entry, (Some(now), 0)).1;
        let secs = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs());
        if quiet > 0 {
            eprintln!("{secs} wsbridge: {kind}: {detail} (+{quiet} more since the last line)");
        } else {
            eprintln!("{secs} wsbridge: {kind}: {detail}");
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The connection to the engine, from the source address

#[cfg(target_os = "linux")]
#[allow(unsafe_code)]
mod upstream {
    use std::io;
    use std::net::{Ipv4Addr, SocketAddrV4, TcpStream};
    use std::os::fd::FromRawFd;

    #[repr(C)]
    struct SockaddrIn {
        sin_family: u16,
        sin_port: u16,
        sin_addr: [u8; 4],
        sin_zero: [u8; 8],
    }

    extern "C" {
        fn socket(domain: i32, kind: i32, protocol: i32) -> i32;
        fn bind(fd: i32, addr: *const SockaddrIn, len: u32) -> i32;
        fn connect(fd: i32, addr: *const SockaddrIn, len: u32) -> i32;
        fn close(fd: i32) -> i32;
    }

    const AF_INET: i32 = 2;
    const SOCK_STREAM: i32 = 1;
    const SOCK_CLOEXEC: i32 = 0o2_000_000;

    fn sockaddr(ip: Ipv4Addr, port: u16) -> SockaddrIn {
        SockaddrIn {
            sin_family: AF_INET as u16,
            sin_port: port.to_be(),
            sin_addr: ip.octets(),
            sin_zero: [0; 8],
        }
    }

    /// socket, bind(source:0), connect(target): std has no bind-before-connect.
    pub fn connect_from(source: Ipv4Addr, target: SocketAddrV4) -> io::Result<TcpStream> {
        let len = std::mem::size_of::<SockaddrIn>() as u32;
        // SAFETY: plain libc calls on a descriptor this function owns; the address structs live on the stack for the
        // calls; on any failure the descriptor is closed before returning, on success TcpStream takes it over.
        unsafe {
            let fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
            if fd < 0 {
                return Err(io::Error::last_os_error());
            }
            let local = sockaddr(source, 0);
            if bind(fd, &local, len) != 0 {
                let e = io::Error::last_os_error();
                close(fd);
                return Err(e);
            }
            let remote = sockaddr(*target.ip(), target.port());
            loop {
                if connect(fd, &remote, len) == 0 {
                    break;
                }
                let e = io::Error::last_os_error();
                if e.kind() == io::ErrorKind::Interrupted {
                    continue;
                }
                close(fd);
                return Err(e);
            }
            Ok(TcpStream::from_raw_fd(fd))
        }
    }
}

/// Connects to the engine from `source` (Linux), else as the system chooses.
pub fn connect_upstream(source: Option<Ipv4Addr>, target: SocketAddrV4) -> io::Result<TcpStream> {
    #[cfg(target_os = "linux")]
    if let Some(s) = source {
        return upstream::connect_from(s, target);
    }
    #[cfg(not(target_os = "linux"))]
    let _ = source;
    TcpStream::connect_timeout(&SocketAddr::V4(target), Duration::from_secs(5))
}

// ---------------------------------------------------------------------------------------------------------------------
// One relay

fn is_timeout(e: &io::Error) -> bool {
    matches!(e.kind(), io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut)
}

/// What both directions of one relay share.
struct Link {
    start: Instant,
    last: AtomicU64,
    close_sent: AtomicBool,
    close_sent_at: AtomicU64,
    stop: AtomicBool,
    idle: Duration,
    ws: Mutex<TcpStream>,
}

impl Link {
    fn ms(&self) -> u64 {
        self.start.elapsed().as_millis() as u64
    }

    fn touch(&self) {
        self.last.store(self.ms(), Ordering::Relaxed);
    }

    fn send(&self, bytes: &[u8]) -> io::Result<()> {
        let mut ws = self.ws.lock().unwrap_or_else(|e| e.into_inner());
        ws.write_all(bytes)
    }

    /// The bridge's close frame, once.
    fn send_close(&self, code: u16) {
        if !self.close_sent.swap(true, Ordering::SeqCst) {
            self.close_sent_at.store(self.ms(), Ordering::SeqCst);
            let _ = self.send(&close_frame(code));
        }
    }

    /// Called when a read waited [`POLL`] without data: a reason to stop, or None to keep waiting.
    fn check(&self) -> Option<&'static str> {
        if self.stop.load(Ordering::SeqCst) {
            return Some("stopped");
        }
        let now = self.ms();
        if self.close_sent.load(Ordering::SeqCst) {
            if now.saturating_sub(self.close_sent_at.load(Ordering::SeqCst)) > CLOSE_WAIT.as_millis() as u64 {
                return Some("no close answer");
            }
            return None;
        }
        if now.saturating_sub(self.last.load(Ordering::Relaxed)) > self.idle.as_millis() as u64 {
            self.send_close(CLOSE_GOING_AWAY);
            return Some("idle");
        }
        None
    }
}

/// Reads the client's side, first the bytes that came after the HTTP head; wakes every [`POLL`] for [`Link::check`].
struct WsReader<'a> {
    pending: Vec<u8>,
    stream: &'a TcpStream,
    link: &'a Link,
}

impl Read for WsReader<'_> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if !self.pending.is_empty() {
            let n = buf.len().min(self.pending.len());
            buf[..n].copy_from_slice(&self.pending[..n]);
            self.pending.drain(..n);
            self.link.touch();
            return Ok(n);
        }
        loop {
            match (&mut &*self.stream).read(buf) {
                Ok(n) => {
                    if n > 0 {
                        self.link.touch();
                    }
                    return Ok(n);
                }
                Err(e) if is_timeout(&e) => {
                    if let Some(why) = self.link.check() {
                        return Err(io::Error::other(why));
                    }
                }
                Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
                Err(e) => return Err(e),
            }
        }
    }
}

/// The engine to the client: every read becomes one binary message.
fn pump_engine(tcp: TcpStream, link: Arc<Link>, state: Arc<State>) {
    let mut buf = vec![0u8; TCP_READ];
    loop {
        match (&tcp).read(&mut buf) {
            Ok(0) => {
                link.send_close(CLOSE_NORMAL);
                break;
            }
            Ok(n) => {
                link.touch();
                if link.close_sent.load(Ordering::SeqCst) || link.send(&encode_frame(OP_BINARY, &buf[..n])).is_err() {
                    break;
                }
                state.relayed_total.fetch_add(n as u64, Ordering::Relaxed);
            }
            Err(e) if is_timeout(&e) => {
                if link.check().is_some() {
                    break;
                }
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
            Err(_) => {
                if !link.stop.load(Ordering::SeqCst) {
                    link.send_close(CLOSE_ERROR);
                }
                break;
            }
        }
    }
}

/// The client to the engine, on this thread; returns when either side is done.
fn pump_client(reader: &mut WsReader, mut tcp: &TcpStream, link: &Link, cfg: &Config, state: &State) {
    let mut asm = Assembler::default();
    let mut bucket = TokenBucket::new(cfg.msg_rate, cfg.msg_burst, Instant::now());
    loop {
        let frame = match read_frame(reader, cfg.max_message) {
            Ok(f) => f,
            Err(FrameError::Io(_)) => return,
            Err(FrameError::Protocol(why)) => {
                state.log("protocol", why);
                link.send_close(CLOSE_PROTOCOL);
                return;
            }
            Err(FrameError::TooBig) => {
                state.log("too-big", "a message over --max-message");
                link.send_close(CLOSE_TOO_BIG);
                return;
            }
        };
        if frame.opcode == OP_CLOSE {
            // answer with the client's own code (RFC 6455 5.5.1), then end the engine side gracefully
            let code = if frame.payload.len() >= 2 {
                u16::from_be_bytes([frame.payload[0], frame.payload[1]])
            } else {
                CLOSE_NORMAL
            };
            link.send_close(if (1000..5000).contains(&code) {
                code
            } else {
                CLOSE_PROTOCOL
            });
            let _ = tcp.shutdown(Shutdown::Write);
            return;
        }
        if !bucket.take(Instant::now()) {
            state.log("rate", "frames over --msg-rate");
            link.send_close(CLOSE_POLICY);
            return;
        }
        match frame.opcode {
            OP_PONG => continue,
            OP_PING => {
                if !link.close_sent.load(Ordering::SeqCst) && link.send(&encode_frame(OP_PONG, &frame.payload)).is_err()
                {
                    return;
                }
                continue;
            }
            _ => {}
        }
        let frame_op = frame.opcode;
        let msg = match asm.push(frame, cfg.max_message) {
            Ok(Some(m)) => m,
            Ok(None) => {
                if frame_op == OP_TEXT {
                    state.log("text", "a text message (binary only)");
                    link.send_close(CLOSE_UNSUPPORTED);
                    return;
                }
                continue;
            }
            Err(FrameError::TooBig) => {
                link.send_close(CLOSE_TOO_BIG);
                return;
            }
            Err(_) => {
                link.send_close(CLOSE_PROTOCOL);
                return;
            }
        };
        if msg.0 != OP_BINARY {
            state.log("text", "a text message (binary only)");
            link.send_close(CLOSE_UNSUPPORTED);
            return;
        }
        if link.close_sent.load(Ordering::SeqCst) {
            continue; // closing: the engine side is done, drop late data until the client's close
        }
        if tcp.write_all(&msg.1).is_err() {
            link.send_close(CLOSE_ERROR);
            return;
        }
        state.relayed_total.fetch_add(msg.1.len() as u64, Ordering::Relaxed);
    }
}

/// Reads the HTTP head within [`HANDSHAKE_TIMEOUT`]; returns it and the bytes after it.
fn read_head(stream: &TcpStream) -> Result<(Vec<u8>, Vec<u8>), Refusal> {
    let deadline = Instant::now() + HANDSHAKE_TIMEOUT;
    let mut buf = Vec::with_capacity(1024);
    let mut chunk = [0u8; 2048];
    loop {
        if let Some(end) = head_end(&buf) {
            let rest = buf.split_off(end);
            return Ok((buf, rest));
        }
        if buf.len() > MAX_HEAD {
            return Err(Refusal::BadRequest("request head too long"));
        }
        let left = deadline.saturating_duration_since(Instant::now());
        if left.is_zero() {
            return Err(Refusal::BadRequest("request head too slow"));
        }
        let _ = stream.set_read_timeout(Some(left));
        match (&mut &*stream).read(&mut chunk) {
            Ok(0) => return Err(Refusal::BadRequest("closed before the head")),
            Ok(n) => buf.extend_from_slice(&chunk[..n]),
            Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
            Err(_) => return Err(Refusal::BadRequest("request head too slow")),
        }
    }
}

fn refuse(stream: &TcpStream, r: Refusal, state: &State) {
    state.refused_total.fetch_add(1, Ordering::Relaxed);
    let _ = stream.set_write_timeout(Some(Duration::from_secs(5)));
    let _ = (&mut &*stream).write_all(&r.response());
    let _ = stream.shutdown(Shutdown::Write);
    // let the client read the answer before the socket goes (a few bytes it may still send are dropped)
    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
    let mut sink = [0u8; 512];
    let _ = (&mut &*stream).read(&mut sink);
}

/// Everything about one accepted connection: the handshake, the limits, the relay.
struct RelayGuard<'a> {
    state: &'a State,
    ip: Ipv4Addr,
}

impl Drop for RelayGuard<'_> {
    fn drop(&mut self) {
        self.state.relays.fetch_sub(1, Ordering::SeqCst);
        self.state.gate.release(self.ip);
    }
}

struct OpenGuard(Arc<State>);

impl Drop for OpenGuard {
    fn drop(&mut self) {
        self.0.open.fetch_sub(1, Ordering::SeqCst);
    }
}

pub fn handle(stream: TcpStream, cfg: &Config, state: &Arc<State>) {
    let _ = stream.set_nodelay(true);
    let peer = match stream.peer_addr() {
        Ok(p) => p.ip(),
        Err(_) => return,
    };
    let (head, rest) = match read_head(&stream) {
        Ok(h) => h,
        Err(r) => return refuse(&stream, r, state),
    };
    let req = match parse_request(&head) {
        Ok(r) => r,
        Err(r) => return refuse(&stream, r, state),
    };
    // a local health check (no CF-Connecting-IP: never from the tunnel)
    if req.path == "/healthz" && matches!(req.header("cf-connecting-ip"), Ok(None)) {
        let body = format!(
            "ok open={} relays={} relayed_bytes={} refused={}\n",
            state.open.load(Ordering::Relaxed),
            state.relays.load(Ordering::Relaxed),
            state.relayed_total.load(Ordering::Relaxed),
            state.refused_total.load(Ordering::Relaxed)
        );
        let _ = (&stream).write_all(
            format!(
                "HTTP/1.1 200 OK\r\nX-Chaos-Bridge: wsbridge\r\nContent-Type: text/plain\r\nContent-Length: {}\r\n\
                 Connection: close\r\n\r\n{body}",
                body.len()
            )
            .as_bytes(),
        );
        let _ = stream.shutdown(Shutdown::Both);
        return;
    }
    let Some(target) = cfg.route(&req.path) else {
        return refuse(&stream, Refusal::NotFound, state);
    };
    let key = match check_upgrade(&req) {
        Ok(k) => k,
        Err(r) => return refuse(&stream, r, state),
    };
    let ip = match client_ip(&req, peer, cfg.allow_missing_cf_ip) {
        Ok(ip) => ip,
        Err(r) => {
            state.log("no-client-ip", r.reason());
            return refuse(&stream, r, state);
        }
    };
    if state.relays.load(Ordering::SeqCst) >= cfg.max_total {
        state.log("full", "--max-total relays open");
        return refuse(&stream, Refusal::Unavailable("the bridge is full"), state);
    }
    if let Err(r) = state.gate.admit(ip, cfg, Instant::now()) {
        state.log("per-ip", &format!("{ip}: {}", r.reason()));
        return refuse(&stream, r, state);
    }
    state.relays.fetch_add(1, Ordering::SeqCst);
    let _relay_guard = RelayGuard { state, ip };
    relay(stream, rest, &key, ip, target, cfg, state);
}

fn relay(
    stream: TcpStream,
    rest: Vec<u8>,
    key: &str,
    ip: Ipv4Addr,
    target: SocketAddrV4,
    cfg: &Config,
    state: &Arc<State>,
) {
    let tcp = match connect_upstream(cfg.source, target) {
        Ok(t) => t,
        Err(e) => {
            state.log("upstream", &format!("{target}: {e}"));
            return refuse(&stream, Refusal::BadGateway, state);
        }
    };
    let _ = tcp.set_nodelay(true);
    let _ = tcp.set_write_timeout(Some(WRITE_TIMEOUT));
    if (&tcp).write_all(&proxy_v2(ip, target)).is_err() {
        return refuse(&stream, Refusal::BadGateway, state);
    }
    let _ = stream.set_write_timeout(Some(WRITE_TIMEOUT));
    if (&mut &stream).write_all(&switching_response(key)).is_err() {
        let _ = tcp.shutdown(Shutdown::Both);
        return;
    }
    let _ = stream.set_read_timeout(Some(POLL));
    let _ = tcp.set_read_timeout(Some(POLL));
    let (Ok(ws_writer), Ok(tcp_reader)) = (stream.try_clone(), tcp.try_clone()) else {
        let _ = tcp.shutdown(Shutdown::Both);
        let _ = stream.shutdown(Shutdown::Both);
        return;
    };
    let link = Arc::new(Link {
        start: Instant::now(),
        last: AtomicU64::new(0),
        close_sent: AtomicBool::new(false),
        close_sent_at: AtomicU64::new(0),
        stop: AtomicBool::new(false),
        idle: cfg.idle,
        ws: Mutex::new(ws_writer),
    });
    let engine_side = {
        let (link, state) = (link.clone(), state.clone());
        thread::Builder::new()
            .stack_size(THREAD_STACK)
            .spawn(move || pump_engine(tcp_reader, link, state))
    };
    let mut reader = WsReader {
        pending: rest,
        stream: &stream,
        link: &link,
    };
    if engine_side.is_ok() {
        pump_client(&mut reader, &tcp, &link, cfg, state);
    } else {
        link.send_close(CLOSE_ERROR);
    }
    link.stop.store(true, Ordering::SeqCst);
    let _ = tcp.shutdown(Shutdown::Both);
    if let Ok(h) = engine_side {
        let _ = h.join();
    }
    let _ = stream.shutdown(Shutdown::Both);
}

/// The accept loop: one thread per connection (and one more per relay for the engine side).
pub fn serve(listener: TcpListener, cfg: Arc<Config>, state: Arc<State>) -> io::Result<()> {
    for conn in listener.incoming() {
        let stream = match conn {
            Ok(s) => s,
            Err(e) => {
                state.log("accept", &e.to_string());
                thread::sleep(Duration::from_millis(50));
                continue;
            }
        };
        // a hard stop for connections that are still in their handshake: the relays are capped in handle()
        if state.open.load(Ordering::SeqCst) >= cfg.max_total + 256 {
            state.log("full", "too many open connections");
            refuse(&stream, Refusal::Unavailable("the bridge is full"), &state);
            continue;
        }
        state.open.fetch_add(1, Ordering::SeqCst);
        let (cfg, state2) = (cfg.clone(), state.clone());
        let spawned = thread::Builder::new().stack_size(THREAD_STACK).spawn(move || {
            let _open_guard = OpenGuard(state2.clone());
            handle(stream, &cfg, &state2);
        });
        if spawned.is_err() {
            state.open.fetch_sub(1, Ordering::SeqCst);
            state.log("thread", "cannot start a connection thread");
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hex(b: &[u8]) -> String {
        b.iter().map(|x| format!("{x:02x}")).collect()
    }

    #[test]
    fn sha1_vectors() {
        assert_eq!(hex(&sha1(b"")), "da39a3ee5e6b4b0d3255bfef95601890afd80709");
        assert_eq!(hex(&sha1(b"abc")), "a9993e364706816aba3e25717850c26c9cd0d89d");
        let long = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
        assert_eq!(hex(&sha1(long)), "84983e441c3bd26ebaae4aa1f95129e5e54670f1");
        assert_eq!(hex(&sha1(&[b'a'; 1000])), "291e9a6c66994949b57ba5e650361e98fc36b1ba");
    }

    #[test]
    fn base64_and_accept() {
        assert_eq!(base64(b""), "");
        assert_eq!(base64(b"f"), "Zg==");
        assert_eq!(base64(b"fo"), "Zm8=");
        assert_eq!(base64(b"foo"), "Zm9v");
        assert_eq!(base64(b"foobar"), "Zm9vYmFy");
        // RFC 6455 section 1.3
        assert_eq!(accept_key("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=");
        assert!(valid_key("dGhlIHNhbXBsZSBub25jZQ=="));
        assert!(!valid_key("dGhlIHNhbXBsZSBub25jZQ="));
        assert!(!valid_key("dGhlIHNhbXBsZSBub25j*Q=="));
    }

    #[test]
    fn proxy_header_bytes() {
        let h = proxy_v2(
            Ipv4Addr::new(203, 0, 113, 7),
            SocketAddrV4::new(Ipv4Addr::LOCALHOST, 7172),
        );
        assert_eq!(hex(&h), "0d0a0d0a000d0a515549540a2111000ccb0071077f00000100001c04");
    }

    #[test]
    fn frames_roundtrip_and_rules() {
        let masked = |first: u8, payload: &[u8]| {
            let mut v = vec![first, 0x80 | payload.len() as u8, 1, 2, 3, 4];
            v.extend(payload.iter().enumerate().map(|(i, b)| b ^ [1, 2, 3, 4][i & 3]));
            v
        };
        let f = read_frame(&mut &masked(0x82, b"hello")[..], 100).unwrap();
        assert_eq!(
            f,
            Frame {
                fin: true,
                opcode: OP_BINARY,
                payload: b"hello".to_vec()
            }
        );
        // unmasked, extension bits, unknown opcode, a fragmented ping, too big
        assert!(matches!(
            read_frame(&mut &[0x82u8, 0x01, 0x00][..], 100),
            Err(FrameError::Protocol(_))
        ));
        assert!(matches!(
            read_frame(&mut &masked(0xC2, b"x")[..], 100),
            Err(FrameError::Protocol(_))
        ));
        assert!(matches!(
            read_frame(&mut &masked(0x83, b"x")[..], 100),
            Err(FrameError::Protocol(_))
        ));
        assert!(matches!(
            read_frame(&mut &masked(0x09, b"x")[..], 100),
            Err(FrameError::Protocol(_))
        ));
        assert!(matches!(
            read_frame(&mut &masked(0x82, b"hello")[..], 4),
            Err(FrameError::TooBig)
        ));
        // 16 and 64 bit lengths of the server's frames
        assert_eq!(&encode_frame(OP_BINARY, &[0; 125])[..2], &[0x82, 125]);
        assert_eq!(&encode_frame(OP_BINARY, &[0; 300])[..4], &[0x82, 126, 1, 44]);
        assert_eq!(
            &encode_frame(OP_BINARY, &[0; 70000])[..10],
            &[0x82, 127, 0, 0, 0, 0, 0, 1, 0x11, 0x70]
        );
        assert_eq!(close_frame(1000), vec![0x88, 2, 0x03, 0xE8]);
    }

    #[test]
    fn assembler() {
        let mut a = Assembler::default();
        let fr = |fin, opcode, p: &[u8]| Frame {
            fin,
            opcode,
            payload: p.to_vec(),
        };
        assert!(a.push(fr(false, OP_BINARY, b"ab"), 10).unwrap().is_none());
        assert!(a.push(fr(false, OP_CONT, b"cd"), 10).unwrap().is_none());
        assert_eq!(
            a.push(fr(true, OP_CONT, b"e"), 10).unwrap(),
            Some((OP_BINARY, b"abcde".to_vec()))
        );
        assert!(matches!(
            a.push(fr(true, OP_CONT, b"x"), 10),
            Err(FrameError::Protocol(_))
        ));
        assert!(a.push(fr(false, OP_BINARY, b"123456"), 10).unwrap().is_none());
        assert!(matches!(
            a.push(fr(false, OP_BINARY, b"x"), 10),
            Err(FrameError::Protocol(_))
        ));
        assert!(matches!(
            a.push(fr(true, OP_CONT, b"78901"), 10),
            Err(FrameError::TooBig)
        ));
    }

    fn req(extra: &str) -> Request {
        parse_request(
            format!(
                "GET /game?x=1 HTTP/1.1\r\nHost: play.example.org\r\nUpgrade: websocket\r\nConnection: keep-alive, Upgrade\r\n\
                 Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n{extra}\r\n"
            )
            .as_bytes(),
        )
        .unwrap()
    }

    #[test]
    fn request_rules() {
        let r = req("");
        assert_eq!(r.path, "/game");
        assert_eq!(check_upgrade(&r).unwrap(), "dGhlIHNhbXBsZSBub25jZQ==");
        assert!(parse_request(b"GET /game HTTP/1.0\r\n\r\n").is_err());
        assert!(parse_request(b"GET game HTTP/1.1\r\n\r\n").is_err());
        assert!(parse_request(b"GET /game HTTP/1.1\r\nbad line\r\n\r\n").is_err());
        let post = parse_request(b"POST /game HTTP/1.1\r\n\r\n").unwrap();
        assert_eq!(check_upgrade(&post), Err(Refusal::MethodNotAllowed));
        let plain = parse_request(b"GET /game HTTP/1.1\r\nHost: x\r\n\r\n").unwrap();
        assert_eq!(check_upgrade(&plain), Err(Refusal::UpgradeRequired));
        assert!(String::from_utf8(Refusal::UpgradeRequired.response())
            .unwrap()
            .contains("X-Chaos-Bridge: wsbridge"));
    }

    #[test]
    fn client_addresses() {
        let peer: IpAddr = "127.0.0.1".parse().unwrap();
        assert_eq!(
            client_ip(&req("CF-Connecting-IP: 203.0.113.9\r\n"), peer, false),
            Ok(Ipv4Addr::new(203, 0, 113, 9))
        );
        assert!(matches!(client_ip(&req(""), peer, false), Err(Refusal::Forbidden(_))));
        assert_eq!(client_ip(&req(""), peer, true), Ok(Ipv4Addr::LOCALHOST));
        assert!(client_ip(
            &req("CF-Connecting-IP: 1.2.3.4\r\nCF-Connecting-IP: 5.6.7.8\r\n"),
            peer,
            false
        )
        .is_err());
        assert!(client_ip(&req("CF-Connecting-IP: nonsense\r\n"), peer, false).is_err());
        let v6 = client_ip(&req("CF-Connecting-IP: 2001:db8:1:2::5\r\n"), peer, false).unwrap();
        let same64 = client_ip(&req("CF-Connecting-IP: 2001:db8:1:2:ffff::9\r\n"), peer, false).unwrap();
        let other = client_ip(&req("CF-Connecting-IP: 2001:db8:1:3::5\r\n"), peer, false).unwrap();
        assert!(v6.octets()[0] >= 240 && v6 == same64 && v6 != other);
        let cf = client_ip(
            &req("CF-Connecting-IP: 2001:db8::5\r\nCf-Pseudo-IPv4: 247.1.2.3\r\n"),
            peer,
            false,
        );
        assert_eq!(cf, Ok(Ipv4Addr::new(247, 1, 2, 3)));
        let bad = client_ip(
            &req("CF-Connecting-IP: 2001:db8::5\r\nCf-Pseudo-IPv4: 8.8.8.8\r\n"),
            peer,
            false,
        )
        .unwrap();
        assert!(bad.octets()[0] >= 240, "a pseudo address outside 240/4 is not believed");
        let mapped = client_ip(&req("CF-Connecting-IP: ::ffff:198.51.100.2\r\n"), peer, false);
        assert_eq!(mapped, Ok(Ipv4Addr::new(198, 51, 100, 2)));
    }

    #[test]
    fn config_rules() {
        let a = |s: &str| s.split_whitespace().map(String::from).collect::<Vec<_>>();
        let c = Config::parse(&[]).unwrap();
        assert_eq!(c.route("/login"), Some("127.0.0.1:7171".parse().unwrap()));
        assert_eq!(c.route("/game"), Some("127.0.0.1:7172".parse().unwrap()));
        assert_eq!(c.source, Some(Ipv4Addr::new(127, 0, 0, 2)));
        assert!(
            Config::parse(&a("--listen 0.0.0.0:8099")).is_err(),
            "never a public listen address"
        );
        assert!(Config::parse(&a("--route /game=10.0.0.5:7172")).is_err());
        assert!(Config::parse(&a("--route /healthz=127.0.0.1:7172")).is_err());
        assert!(Config::parse(&a("--route /a=127.0.0.1:1 --route /a=127.0.0.1:2")).is_err());
        assert!(Config::parse(&a("--source 10.0.0.1")).is_err());
        assert!(Config::parse(&a("--max-per-ip 0")).is_err());
        assert!(Config::parse(&a("--bogus 1")).is_err());
        let c = Config::parse(&a(
            "--route /play=127.0.0.1:9000 --source none --idle 30 --allow-missing-cf-ip",
        ))
        .unwrap();
        assert_eq!(c.routes.len(), 1);
        assert_eq!(c.source, None);
        assert_eq!(c.idle, Duration::from_secs(30));
        assert!(c.allow_missing_cf_ip);
    }

    #[test]
    fn gate_limits() {
        let cfg = Config {
            max_per_ip: 2,
            new_per_ip_per_min: 3,
            ..Config::default()
        };
        let g = Gate::default();
        let ip = Ipv4Addr::new(1, 2, 3, 4);
        let t = Instant::now();
        assert!(g.admit(ip, &cfg, t).is_ok());
        assert!(g.admit(ip, &cfg, t).is_ok());
        assert!(g.admit(ip, &cfg, t).is_err(), "at most 2 open");
        assert!(
            g.admit(Ipv4Addr::new(1, 2, 3, 5), &cfg, t).is_ok(),
            "another address has its own count"
        );
        g.release(ip);
        assert!(g.admit(ip, &cfg, t).is_ok());
        g.release(ip);
        assert!(g.admit(ip, &cfg, t).is_err(), "at most 3 new a minute");
        assert!(g.admit(ip, &cfg, t + Duration::from_secs(61)).is_ok(), "a new minute");
    }

    #[test]
    fn bucket() {
        let t = Instant::now();
        let mut b = TokenBucket::new(10, 3, t);
        assert!(b.take(t) && b.take(t) && b.take(t));
        assert!(!b.take(t));
        assert!(b.take(t + Duration::from_millis(150)));
    }

    #[test]
    fn log_rate_limit_no_underflow() {
        let now = Instant::now();
        assert!(should_log(None, now), "first event always logs without underflow");
        assert!(!should_log(Some(now), now), "immediate repeat is suppressed");
        assert!(
            !should_log(Some(now), now + Duration::from_secs(9)),
            "under 10s suppressed"
        );
        assert!(
            should_log(Some(now), now + Duration::from_secs(10)),
            "at 10s logs again"
        );
        let st = State::default();
        st.log("test", "first");
        st.log("test", "second");
    }

    #[test]
    fn guards_release_on_panic() {
        let state = Arc::new(State::default());
        let ip = Ipv4Addr::new(10, 0, 0, 1);
        let cfg = Config {
            max_per_ip: 1,
            new_per_ip_per_min: 10,
            ..Config::default()
        };
        assert!(state.gate.admit(ip, &cfg, Instant::now()).is_ok());
        state.relays.fetch_add(1, Ordering::SeqCst);
        state.open.fetch_add(1, Ordering::SeqCst);
        let s2 = state.clone();
        let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _open = OpenGuard(s2.clone());
            let _relay = RelayGuard { state: &s2, ip };
            panic!("boom");
        }));
        assert!(res.is_err());
        assert_eq!(state.open.load(Ordering::SeqCst), 0);
        assert_eq!(state.relays.load(Ordering::SeqCst), 0);
        assert!(
            state.gate.admit(ip, &cfg, Instant::now()).is_ok(),
            "gate slot released on panic"
        );
    }
}
