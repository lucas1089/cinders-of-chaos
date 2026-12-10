#!/usr/bin/env python3
"""Encrypt the sprite pair (Tibia.dat and every Tibia*.spr, shards included) with a pair key held by the server (O827).

  python3 -I client/tools/encrypt_pair.py keygen OUT_KEY_FILE
         32 random bytes as 64 hex digits (mode 600), one key per pair release; prints its fingerprint, never the key
  python3 -I client/tools/encrypt_pair.py fingerprint (--key-file F | --key-env NAME)
  python3 -I client/tools/encrypt_pair.py encrypt IN OUT --pair N (--key-file F | --key-env NAME) [--chunk 65536]
         [--release-id ID] [--format 2]
  python3 -I client/tools/encrypt_pair.py decrypt IN OUT (--key-file F | --key-env NAME)      (dev and checks only)
  python3 -I client/tools/encrypt_pair.py verify ENC PLAIN (--key-file F | --key-env NAME)
  python3 -I client/tools/encrypt_pair.py encrypt-dir DIR --pair N (--key-file F | --key-env NAME) [--name Tibia]
         in place: DIR/<name>.dat, DIR/<name>.spr and the shards of DIR/<name>.sprshards (base patch 0048); every
         file is checked by decrypting it again before it replaces the plain one, and the shard index gets the size
         and SHA-256 of the encrypted shards (what spr_shards.py check and the updater compare). Files already
         encrypted are left alone (idempotent); .otfi / .otml and the index's other lines stay plain. [--release-id ID]
         [--format 2]
  python3 -I client/tools/encrypt_pair.py info FILE      the header: format, pair, chunk size, plaintext length, the
         stored share of a format 2 file (no key needed)
  python3 -I client/tools/encrypt_pair.py selftest       a round trip with a throwaway key (writes nothing)

--release-id (O828, client base patch 0227): a number of up to 64 bits put in the header's last 8 bytes, which every
chunk authenticates, so it cannot be changed without the key. The workflows write (client build << 32) | run number
(release_id(build, run)); client/tools/pair_watermark.py read --file F reads it back from a leaked file. It names the
build only, never a player. Default 0 (none), the O827 files.

The key file holds 64 hex digits (or the 32 raw bytes). The tool reads the key from that file or from an environment
variable and writes nothing secret: no key, no plaintext copy beside the output, no key in a log line. The same key
file goes to the game server (admin app, or chaos-ctl.sh pair-key-install N < key file): /etc/chaos/pair_keys/N, mode
600. The client gets the key from the login server after the account and the client guard proof check out (server
src-patch 0098, client base patch 0223) and keeps it in RAM only.

Format (byte-identical to the engine's src/client/chaospairkey.h; vectors: encrypt_pair_test.py and
client/tools/chaospairkey_test.cpp):
  header (64 bytes, little endian) = magic "CHPR" | version 1 or 2 | flags (bit 0: test key) | 2 reserved | pair u32 |
         chunk size u32 | plaintext length u64 | file id (16 random bytes) | key check (16) | release id u64 (O828)
  key check = HMAC-SHA256(Kp, "chaos-pair-check/v1" || file id)[:16]
  file key  = HKDF-SHA256(ikm Kp, salt file id, info "chaos-pair-chunk/v1", 32)
Version 1 (O827):
  chunk i   = AES-256-GCM(file key, nonce u64le(i) || 4 zero bytes, additional data header || u64le(i) || u8 last)
              of plaintext [i * chunk, (i + 1) * chunk), then its 16-byte tag; chunk i starts at 64 + i * (chunk + 16)
Version 2 (O961, client base patch 0248; the default): each plaintext chunk is compressed with zlib (RFC 1950, level 6)
before it is encrypted, and kept raw when that does not make it shorter.
  table     = one u32 entry per chunk right after the header: the stored length (bits 0..30) | bit 31 set when the chunk
              is deflated (a raw entry holds exactly the chunk's plaintext length, a deflated one less)
  table tag = AES-256-GCM(file key, nonce u64le(2^64 - 1) || 4 zero bytes, additional data header || table) of no bytes:
              16 bytes after the table (no chunk index reaches 2^64 - 1, so no nonce is used twice)
  chunk i   = AES-256-GCM(file key, nonce u64le(i) || 4 zero bytes, additional data header || u64le(i) || u8 last ||
              u32le(entry i)) of the stored bytes, then its 16-byte tag; chunk i starts at 64 + 4 n + 16 + the stored
              lengths and tags of the chunks before it
  file size = 64 + 4 n + 16 + sum(stored lengths) + 16 n
A changed table fails its tag (and every chunk names its own entry); a changed length moves every later chunk off its
place. Each chunk still decrypts on its own, so the client reads a sprite without the rest of the file in memory; the
pair of 2026-12 falls from about 1.64 GB to about 0.34 GB (zlib 6 on sampled 64 KB chunks of pair 118: 0.209).
"""
import argparse
import hashlib
import hmac
import os
import re
import struct
import sys
import tempfile
import zlib

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"CHPR"
VERSION = 2  # what encrypt writes by default (O961); version 1 files are still read
VERSIONS = (1, 2)
ENTRY_DEFLATED = 0x80000000
ENTRY_LEN_MASK = 0x7FFFFFFF
TABLE_NONCE_INDEX = (1 << 64) - 1
ZLIB_LEVEL = 6
HEADER_LEN = 64
TAG_LEN = 16
KEY_LEN = 32
ID_LEN = 16
CHECK_LEN = 16
FLAG_TEST = 0x01
DEFAULT_CHUNK = 65536
MIN_CHUNK = 4096
MAX_CHUNK = 1 << 20

INFO_CHECK = b"chaos-pair-check/v1"
INFO_CHUNK = b"chaos-pair-chunk/v1"
INFO_PROOF = b"chaos-pair-proof/v1"
INFO_WRAP = b"chaos-pair-wrap/v1"
INFO_FINGERPRINT = b"chaos-pair-fingerprint/v1"
REQUEST_MARKER = b"CPK1"
LOGIN_OPCODE = 0xC7


class PairError(Exception):
    pass


def hkdf_sha256(ikm, salt, info, length):
    """RFC 5869 HKDF-SHA256 (extract + expand), as chaospairkey.h hkdfSha256."""
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    okm = b""
    t = b""
    counter = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        okm += t
        counter += 1
    return okm[:length]


def key_check(pair_key, file_id):
    return hmac.new(pair_key, INFO_CHECK + file_id, hashlib.sha256).digest()[:CHECK_LEN]


def fingerprint(pair_key):
    """A short public name of a key (16 hex digits), never the key: pair-key-status prints the same."""
    return hmac.new(pair_key, INFO_FINGERPRINT, hashlib.sha256).hexdigest()[:16]


def valid_chunk(chunk):
    return MIN_CHUNK <= chunk <= MAX_CHUNK and chunk & (chunk - 1) == 0


def chunk_count(plain_len, chunk):
    return (plain_len + chunk - 1) // chunk


def encrypted_size(plain_len, chunk):
    """the size of a version 1 file (a version 2 file's size depends on its chunk table: stored_file_size)"""
    return HEADER_LEN + plain_len + TAG_LEN * chunk_count(plain_len, chunk)


def max_encrypted_size(plain_len, chunk):
    """an upper bound of the size of a file of either version (a version 2 chunk is never stored longer than raw)"""
    return encrypted_size(plain_len, chunk) + 4 * chunk_count(plain_len, chunk) + TAG_LEN


def release_id(build, run):
    """the release id the workflows write: client build in the high 32 bits, the workflow run number in the low ones"""
    if not 0 <= build < 1 << 32 or not 0 <= run < 1 << 32:
        raise PairError("build and run number: 0..4294967295")
    return (build << 32) | run


def make_header(pair_key, pair, chunk, plain_len, file_id, test_key=False, rel_id=0, version=VERSION):
    if len(pair_key) != KEY_LEN:
        raise PairError("the pair key must be 32 bytes")
    if version not in VERSIONS:
        raise PairError("format version: 1 or 2")
    if not 1 <= pair <= 0xFFFF:
        raise PairError("pair number 1..65535")
    if not valid_chunk(chunk):
        raise PairError("chunk size: a power of two from %d to %d" % (MIN_CHUNK, MAX_CHUNK))
    if plain_len <= 0:
        raise PairError("empty file")
    if len(file_id) != ID_LEN:
        raise PairError("file id must be 16 bytes")
    if not 0 <= rel_id < 1 << 64:
        raise PairError("release id: 0..2^64-1")
    h = (MAGIC + bytes([version, FLAG_TEST if test_key else 0, 0, 0]) + struct.pack("<IIQ", pair, chunk, plain_len)
         + file_id + key_check(pair_key, file_id) + struct.pack("<Q", rel_id))
    assert len(h) == HEADER_LEN
    return h


def parse_header(h):
    if len(h) < HEADER_LEN or h[:4] != MAGIC:
        raise PairError("not a pair file (no CHPR magic)")
    if h[4] not in VERSIONS or h[6:8] != b"\0\0":
        raise PairError("unknown pair file version or bad reserved bytes")
    pair, chunk, plain_len = struct.unpack("<IIQ", h[8:24])
    if pair == 0 or not valid_chunk(chunk) or plain_len == 0 or plain_len >= 1 << 40:
        raise PairError("bad pair file header")
    return {"version": h[4], "flags": h[5], "pair": pair, "chunk": chunk, "plain_len": plain_len,
            "file_id": h[24:40], "check": h[40:56], "release_id": struct.unpack("<Q", h[56:64])[0],
            "raw": h[:HEADER_LEN]}


def chunk_nonce(i):
    return struct.pack("<QI", i, 0)


def chunk_aad(header, i, last, entry=None):
    """version 1: header || u64le(i) || u8 last; version 2 adds u32le(the chunk's table entry)"""
    aad = header + struct.pack("<QB", i, 1 if last else 0)
    return aad if entry is None else aad + struct.pack("<I", entry)


def table_tag(aes, header, table):
    """version 2: the tag that authenticates the chunk table (AES-GCM of no bytes, nonce index 2^64 - 1)"""
    return aes.encrypt(chunk_nonce(TABLE_NONCE_INDEX), b"", header + table)


def is_pair_file(path):
    with open(path, "rb") as f:
        return f.read(4) == MAGIC


def compress_chunk(block):
    """version 2: (stored bytes, table entry): the zlib stream when it is shorter, else the block itself"""
    packed = zlib.compress(block, ZLIB_LEVEL)
    if len(packed) < len(block):
        return packed, len(packed) | ENTRY_DEFLATED
    return block, len(block)


def entry_ok(entry, length):
    stored = entry & ENTRY_LEN_MASK
    if entry & ENTRY_DEFLATED:
        return 0 < stored < length
    return stored == length


def inflate_chunk(stored, length):
    d = zlib.decompressobj()
    try:
        out = d.decompress(stored, length + 1)
    except zlib.error:
        raise PairError("a deflated chunk does not inflate") from None
    if len(out) != length or not d.eof or d.unconsumed_tail or d.unused_data:
        raise PairError("a deflated chunk does not inflate to its length")
    return out


def encrypt_stream(src, dst, pair_key, pair, plain_len, chunk=DEFAULT_CHUNK, file_id=None, test_key=False, rel_id=0,
                   version=VERSION):
    """src: a binary file at the start of plain_len bytes; writes header (+ table) + chunks to dst. Returns the header.
    Version 2 writes the table last (dst must be seekable: a file or BytesIO)."""
    file_id = os.urandom(ID_LEN) if file_id is None else file_id
    header = make_header(pair_key, pair, chunk, plain_len, file_id, test_key, rel_id, version)
    aes = AESGCM(hkdf_sha256(pair_key, file_id, INFO_CHUNK, KEY_LEN))
    dst.write(header)
    n = chunk_count(plain_len, chunk)
    table_at = None
    if version == 2:
        table_at = dst.tell()
        dst.write(b"\0" * (4 * n + TAG_LEN))
    entries = []
    for i in range(n):
        want = min(chunk, plain_len - i * chunk)
        block = src.read(want)
        if len(block) != want:
            raise PairError("the input ended early")
        if version == 1:
            dst.write(aes.encrypt(chunk_nonce(i), block, chunk_aad(header, i, i + 1 == n)))
        else:
            stored, entry = compress_chunk(block)
            entries.append(entry)
            dst.write(aes.encrypt(chunk_nonce(i), stored, chunk_aad(header, i, i + 1 == n, entry)))
    if version == 2:
        table = struct.pack("<%dI" % n, *entries)
        end = dst.tell()
        dst.seek(table_at)
        dst.write(table + table_tag(aes, header, table))
        dst.seek(end)
    return header


def encrypt_bytes(pair_key, pair, plain, chunk=DEFAULT_CHUNK, file_id=None, test_key=False, rel_id=0, version=VERSION):
    import io
    out = io.BytesIO()
    encrypt_stream(io.BytesIO(plain), out, pair_key, pair, len(plain), chunk, file_id, test_key, rel_id, version)
    return out.getvalue()


def read_table(pread, file_size, h):
    """version 2, no key: (table bytes, its tag, entries, offset of every chunk, the size the table implies)"""
    n = chunk_count(h["plain_len"], h["chunk"])
    if HEADER_LEN + 4 * n + TAG_LEN + TAG_LEN * n > file_size:
        raise PairError("the file size does not match its header (cut or padded)")
    raw = pread(HEADER_LEN, 4 * n + TAG_LEN)
    if len(raw) != 4 * n + TAG_LEN:
        raise PairError("the file ended early")
    table, tag = raw[:4 * n], raw[4 * n:]
    entries = struct.unpack("<%dI" % n, table)
    offsets = []
    at = HEADER_LEN + 4 * n + TAG_LEN
    for e in entries:
        offsets.append(at)
        at += (e & ENTRY_LEN_MASK) + TAG_LEN
    return table, tag, entries, offsets, at


def stored_file_size(f, h=None):
    """the size a pair file of either version must have, read from its header (and its table); no key needed.
    None when the table cannot be read."""
    f.seek(0)
    h = h or parse_header(f.read(HEADER_LEN))
    if h["version"] == 1:
        return encrypted_size(h["plain_len"], h["chunk"])

    def pread(off, n):
        f.seek(off)
        return f.read(n)
    f.seek(0, os.SEEK_END)
    try:
        return read_table(pread, f.tell(), h)[4]
    except PairError:
        return None


class Reader:
    """What the engine's Reader does (src/client/chaospairkey.h, base patches 0223 / 0227 / 0248): the header, the key
    check, the chunk table of version 2; only the chunks holding a range are read, decrypted and inflated, four kept.
    pread(offset, n) returns n bytes of the file at offset."""

    def __init__(self, pread, file_size, pair_key, cache=4):
        self.pread = pread
        self.h = h = parse_header(pread(0, HEADER_LEN))
        self.total = chunk_count(h["plain_len"], h["chunk"])
        if h["version"] == 1 and encrypted_size(h["plain_len"], h["chunk"]) != file_size:
            raise PairError("the file size does not match its header (cut or padded)")
        if h["version"] == 2 and file_size < HEADER_LEN + 4 * self.total + TAG_LEN * (self.total + 1):
            raise PairError("the file size does not match its header (cut or padded)")
        if not hmac.compare_digest(key_check(pair_key, h["file_id"]), h["check"]):
            raise PairError("wrong pair key for this file (pair %d)" % h["pair"])
        self.aes = AESGCM(hkdf_sha256(pair_key, h["file_id"], INFO_CHUNK, KEY_LEN))
        self.entries = None
        if h["version"] == 2:
            table, tag, entries, offsets, size = read_table(pread, file_size, h)
            try:
                self.aes.decrypt(chunk_nonce(TABLE_NONCE_INDEX), tag, h["raw"] + table)
            except Exception:
                raise PairError("the chunk table does not authenticate (corrupt or changed file)") from None
            for i, e in enumerate(entries):
                if not entry_ok(e, self.length(i)):
                    raise PairError("chunk %d: bad table entry" % i)
            if size != file_size:
                raise PairError("the file size does not match its chunk table (cut or padded)")
            self.entries, self.offsets = entries, offsets
        self.cache_slots = cache
        self.cache = {}
        self.decrypted = 0

    def length(self, i):
        c = self.h["chunk"]
        return min(c, self.h["plain_len"] - i * c)

    def stored(self):
        """the bytes the chunks take on disk without their tags (version 1: the plaintext length)"""
        if self.entries is None:
            return self.h["plain_len"]
        return sum(e & ENTRY_LEN_MASK for e in self.entries)

    def chunk(self, i):
        if i in self.cache:
            return self.cache[i]
        if not 0 <= i < self.total:
            raise PairError("chunk %d out of range" % i)
        last = i + 1 == self.total
        length = self.length(i)
        if self.entries is None:
            at, size, aad = HEADER_LEN + i * (self.h["chunk"] + TAG_LEN), length, chunk_aad(self.h["raw"], i, last)
        else:
            e = self.entries[i]
            at, size, aad = self.offsets[i], e & ENTRY_LEN_MASK, chunk_aad(self.h["raw"], i, last, e)
        body = self.pread(at, size + TAG_LEN)
        if len(body) != size + TAG_LEN:
            raise PairError("the file ended early")
        try:
            plain = self.aes.decrypt(chunk_nonce(i), body, aad)
        except Exception:
            raise PairError("chunk %d does not authenticate (corrupt or changed file)" % i) from None
        if self.entries is not None and self.entries[i] & ENTRY_DEFLATED:
            plain = inflate_chunk(plain, length)
        if len(self.cache) >= self.cache_slots:
            self.cache.pop(next(iter(self.cache)))
        self.cache[i] = plain
        self.decrypted += 1
        return plain

    def read(self, offset, n):
        out = []
        c = self.h["chunk"]
        end = min(offset + n, self.h["plain_len"])
        while offset < end:
            i = offset // c
            block = self.chunk(i)
            take = min(end - offset, len(block) - (offset - i * c))
            out.append(block[offset - i * c:offset - i * c + take])
            offset += take
        return b"".join(out)


def bytes_reader(data, pair_key):
    return Reader(lambda off, n: data[off:off + n], len(data), pair_key)


def decrypt_stream(src, file_size, pair_key, sink):
    """src: a seekable binary file; every chunk is authenticated (and inflated) before sink(plaintext block) sees it.
    Returns the header."""
    def pread(off, n):
        src.seek(off)
        return src.read(n)
    r = Reader(pread, file_size, pair_key, cache=1)
    for i in range(r.total):
        sink(r.chunk(i))
        r.cache.clear()
    return r.h


def decrypt_bytes(pair_key, data):
    import io
    parts = []
    decrypt_stream(io.BytesIO(data), len(data), pair_key, parts.append)
    return b"".join(parts)


def read_chunk_range(data, pair_key, offset, n):
    """What the engine's Reader::read does: only the chunks holding [offset, offset + n) are decrypted."""
    return bytes_reader(data, pair_key).read(offset, n)


# ------------------------------------------------------------------------------------------ login (server, client)
def login_proof(guard_key, xtea16, account, build, pair):
    acc = account.encode("latin-1") if isinstance(account, str) else account
    data = INFO_PROOF + xtea16 + struct.pack("<H", len(acc)) + acc + struct.pack("<HH", build, pair)
    return hmac.new(guard_key, data, hashlib.sha256).digest()


def login_request(guard_key, xtea16, account, build, pair):
    return struct.pack("<H", len(REQUEST_MARKER)) + REQUEST_MARKER + struct.pack("<H", pair) + \
        login_proof(guard_key, xtea16, account, build, pair)


def wrap_key(guard_key, xtea16, account, pair):
    acc = account.encode("latin-1") if isinstance(account, str) else account
    return hkdf_sha256(guard_key, xtea16, INFO_WRAP + struct.pack("<H", len(acc)) + acc + struct.pack("<H", pair),
                       KEY_LEN)


def wrap(guard_key, xtea16, account, pair, nonce, pair_key):
    ct = AESGCM(wrap_key(guard_key, xtea16, account, pair)).encrypt(nonce, pair_key, REQUEST_MARKER +
                                                                    struct.pack("<H", pair))
    return nonce + ct


def unwrap(guard_key, xtea16, account, pair, wrapped):
    return AESGCM(wrap_key(guard_key, xtea16, account, pair)).decrypt(wrapped[:12], wrapped[12:],
                                                                      REQUEST_MARKER + struct.pack("<H", pair))


# ------------------------------------------------------------------------------------------------------- the CLI
def parse_key_text(raw):
    text = raw.strip()
    if re.fullmatch(rb"[0-9a-fA-F]{64}", text):
        return bytes.fromhex(text.decode("ascii"))
    if len(raw) == KEY_LEN:
        return raw
    raise PairError("the key must be 64 hex digits or 32 raw bytes")


def load_key(args):
    if getattr(args, "key_file", None):
        with open(args.key_file, "rb") as f:
            return parse_key_text(f.read())
    if getattr(args, "key_env", None):
        value = os.environ.get(args.key_env, "")
        if not value:
            raise PairError("the environment variable %s is empty" % args.key_env)
        return parse_key_text(value.encode("ascii", "replace"))
    raise PairError("give --key-file FILE or --key-env NAME")


def _replace_atomic(tmp, path):
    os.replace(tmp, path)


def encrypt_file(src_path, dst_path, pair_key, pair, chunk=DEFAULT_CHUNK, test_key=False, rel_id=0, version=VERSION):
    """src -> dst (atomic, via a temporary file beside dst), then decrypted again and compared by SHA-256."""
    size = os.path.getsize(src_path)
    want = hashlib.sha256()
    folder = os.path.dirname(os.path.abspath(dst_path))
    fd, tmp = tempfile.mkstemp(prefix=".pair-", dir=folder)
    try:
        with open(src_path, "rb") as src, os.fdopen(fd, "wb") as dst:
            class Hashing:
                def read(self, n):
                    b = src.read(n)
                    want.update(b)
                    return b
            encrypt_stream(Hashing(), dst, pair_key, pair, size, chunk, test_key=test_key, rel_id=rel_id,
                           version=version)
        got = hashlib.sha256()
        with open(tmp, "rb") as f:
            decrypt_stream(f, os.path.getsize(tmp), pair_key, got.update)
        if got.digest() != want.digest():
            raise PairError("%s: the encrypted copy does not decrypt to the same bytes" % src_path)
        os.chmod(tmp, 0o644)
        written = os.path.getsize(tmp)
        _replace_atomic(tmp, dst_path)
        tmp = None
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
    return written


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def encrypt_dir(folder, pair_key, pair, name="Tibia", chunk=DEFAULT_CHUNK, test_key=False, quiet=False, rel_id=0,
                version=VERSION):
    """the dat, a single spr and every shard of the index, in place; the index gets the encrypted sizes and hashes"""
    done = []
    targets = []
    before = after = 0
    for ext in (".dat", ".spr"):
        p = os.path.join(folder, name + ext)
        if os.path.isfile(p):
            targets.append(p)
    index = os.path.join(folder, name + ".sprshards")
    lines = None
    if os.path.isfile(index):
        lines = open(index, encoding="ascii").read().splitlines()
        for line in lines:
            words = line.split()
            if words and words[0] == "shard":
                if len(words) != 6 or "/" in words[3] or "\\" in words[3] or words[3].startswith("."):
                    raise PairError("bad shard line: " + line)
                p = os.path.join(folder, words[3])
                if not os.path.isfile(p):
                    raise PairError("missing shard " + words[3])
                targets.append(p)
    if not any(t.endswith(".dat") for t in targets):
        raise PairError("no %s.dat in %s" % (name, folder))
    if not any(t.endswith(".spr") for t in targets):
        raise PairError("no %s.spr and no shard set in %s" % (name, folder))
    for p in targets:
        if is_pair_file(p):
            h = parse_header(open(p, "rb").read(HEADER_LEN))
            if h["pair"] != pair:
                raise PairError("%s is already encrypted for pair %d, not %d" % (p, h["pair"], pair))
            continue
        before += os.path.getsize(p)
        after += encrypt_file(p, p, pair_key, pair, chunk, test_key, rel_id, version)
        done.append(os.path.basename(p))
    if lines is not None:
        out = []
        for line in lines:
            words = line.split()
            if words and words[0] == "shard":
                p = os.path.join(folder, words[3])
                words[4] = str(os.path.getsize(p))
                words[5] = sha256_file(p)
                line = " ".join(words)
            out.append(line)
        tmp = index + ".tmp"
        with open(tmp, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, index)
    if not quiet:
        print("%s: %d files encrypted for pair %d (key %s, format %d: %d -> %d bytes), %d already were" % (
            folder, len(done), pair, fingerprint(pair_key), version, before, after, len(targets) - len(done)))
    return done


def selftest():
    """a round trip with a throwaway key; nothing is written"""
    key = os.urandom(KEY_LEN)
    plain = os.urandom(MIN_CHUNK + 123) + bytes(2 * MIN_CHUNK)  # one raw chunk, then deflated ones
    for version in VERSIONS:
        enc = encrypt_bytes(key, 7, plain, chunk=MIN_CHUNK, test_key=True, version=version)
        if version == 1:
            assert len(enc) == encrypted_size(len(plain), MIN_CHUNK)
        else:
            assert len(enc) < encrypted_size(len(plain), MIN_CHUNK)
        assert decrypt_bytes(key, enc) == plain
        assert read_chunk_range(enc, key, MIN_CHUNK - 5, 10) == plain[MIN_CHUNK - 5:MIN_CHUNK + 5]
        try:
            decrypt_bytes(os.urandom(KEY_LEN), enc)
        except PairError:
            pass
        else:
            raise AssertionError("a wrong key decrypted")
    print("selftest ok (throwaway key, %d bytes, %d chunks, formats 1 and 2)" % (
        len(plain), chunk_count(len(plain), MIN_CHUNK)))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def keyargs(sp):
        g = sp.add_mutually_exclusive_group(required=True)
        g.add_argument("--key-file")
        g.add_argument("--key-env")

    s = sub.add_parser("keygen")
    s.add_argument("out")
    s = sub.add_parser("fingerprint")
    keyargs(s)
    s = sub.add_parser("encrypt")
    s.add_argument("src")
    s.add_argument("dst")
    s.add_argument("--pair", type=int, required=True)
    s.add_argument("--chunk", type=int, default=DEFAULT_CHUNK)
    s.add_argument("--test-key", action="store_true", help="mark the file as made with a throwaway test key")
    s.add_argument("--release-id", type=lambda v: int(v, 0), default=0, help="build id in the header (O828)")
    s.add_argument("--format", type=int, choices=VERSIONS, default=VERSION,
                   help="2 (default, O961): zlib chunks, read by base patch 0248; 1: the O827 file of an older exe")
    keyargs(s)
    s = sub.add_parser("decrypt")
    s.add_argument("src")
    s.add_argument("dst")
    keyargs(s)
    s = sub.add_parser("verify")
    s.add_argument("enc")
    s.add_argument("plain")
    keyargs(s)
    s = sub.add_parser("encrypt-dir")
    s.add_argument("folder")
    s.add_argument("--pair", type=int, required=True)
    s.add_argument("--name", default="Tibia")
    s.add_argument("--chunk", type=int, default=DEFAULT_CHUNK)
    s.add_argument("--test-key", action="store_true")
    s.add_argument("--release-id", type=lambda v: int(v, 0), default=0, help="build id in the header (O828)")
    s.add_argument("--format", type=int, choices=VERSIONS, default=VERSION,
                   help="2 (default, O961): zlib chunks, read by base patch 0248; 1: the O827 file of an older exe")
    keyargs(s)
    s = sub.add_parser("info")
    s.add_argument("file")
    sub.add_parser("selftest")
    a = p.parse_args(argv)
    try:
        if a.cmd == "keygen":
            if os.path.exists(a.out):
                raise PairError("%s exists; a pair key is never overwritten" % a.out)
            key = os.urandom(KEY_LEN)
            fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(key.hex() + "\n")
            print("new pair key in %s (mode 600), fingerprint %s" % (a.out, fingerprint(key)))
        elif a.cmd == "fingerprint":
            print(fingerprint(load_key(a)))
        elif a.cmd == "encrypt":
            n = encrypt_file(a.src, a.dst, load_key(a), a.pair, a.chunk, a.test_key, a.release_id, a.format)
            print("%s: %d bytes, pair %d, format %d" % (a.dst, n, a.pair, a.format))
        elif a.cmd == "decrypt":
            key = load_key(a)
            with open(a.src, "rb") as src, open(a.dst, "wb") as dst:
                decrypt_stream(src, os.path.getsize(a.src), key, dst.write)
            print("%s: decrypted" % a.dst)
        elif a.cmd == "verify":
            got = hashlib.sha256()
            with open(a.enc, "rb") as f:
                h = decrypt_stream(f, os.path.getsize(a.enc), load_key(a), got.update)
            if got.hexdigest() != sha256_file(a.plain):
                raise PairError("%s does not decrypt to %s" % (a.enc, a.plain))
            print("%s: pair %d, decrypts to %s" % (a.enc, h["pair"], a.plain))
        elif a.cmd == "encrypt-dir":
            encrypt_dir(a.folder, load_key(a), a.pair, a.name, a.chunk, a.test_key, rel_id=a.release_id,
                        version=a.format)
        elif a.cmd == "info":
            with open(a.file, "rb") as f:
                h = parse_header(f.read(HEADER_LEN))
                want = stored_file_size(f, h)
            size = os.path.getsize(a.file)
            share = ", stored %.3f of the plaintext" % (size / float(h["plain_len"])) if h["version"] == 2 else ""
            print("format %d, pair %d, chunk %d, plaintext %d bytes, %s key, release id %d, size %s%s" % (
                h["version"], h["pair"], h["chunk"], h["plain_len"], "test" if h["flags"] & FLAG_TEST else "release",
                h["release_id"], "ok" if size == want else "WRONG (%d)" % size, share))
        elif a.cmd == "selftest":
            selftest()
    except (PairError, OSError) as e:
        print("encrypt_pair: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
