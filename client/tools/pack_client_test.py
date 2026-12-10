#!/usr/bin/env python3
"""Tests for the client pack (client/tools/pack_client.py, format version 2: zlib then AES-256-GCM): a synthetic tree
pack/unpack round trip, compression, determinism, wrong-key failure, tamper and truncation detection, the zlib length
checks, the Zip64 headers past 2 GiB (O900; --physfs-sample OUT writes the ZIP pack_physfs_test.cpp mounts), the
sprite pair volumes beside the pack (O901, build --split-things; --things-sample DIR writes the pack ZIP, its volumes
and the tree that client/tools/things_physfs_test.cpp mounts and reads back), the encrypted pair in the volumes (O904:
encrypt_pair.py pair files stored in the volumes, read range by range through the volume with only the chunks that hold
the range decrypted, --require-pair; --pair-sample DIR [MB] writes the sample client/tools/pair_volume_physfs_test.cpp
mounts and decrypts through PhysFS), plus the fixed cross-language vector that
client/tools/chaospack_test.cpp (the engine's chaospack.h) checks byte for byte. Run with python3 -I; CI
(.github/workflows/ci.yml)."""
import hashlib
import hmac
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import random
import zipfile
import zlib

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_client as P  # noqa: E402
import encrypt_pair as E  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites"))
import spr_shards as SS  # noqa: E402

FAIL = 0


def check(cond, msg):
    global FAIL
    if not cond:
        print("FAIL:", msg)
        FAIL += 1


def make_tree(root):
    os.makedirs(os.path.join(root, "modules", "game_x"))
    os.makedirs(os.path.join(root, "data", "images"))
    os.makedirs(os.path.join(root, "chaos_update", "files"))  # must be excluded
    with open(os.path.join(root, "init.lua"), "w") as f:
        f.write("APP_NAME = 'CindersOfChaos'\n")
    with open(os.path.join(root, "modules", "game_x", "x.lua"), "w") as f:
        f.write("return 1\n")
    with open(os.path.join(root, "data", "images", "a.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"pixels" * 100)
    with open(os.path.join(root, "config.otml"), "w") as f:  # must be excluded
        f.write("secret\n")
    with open(os.path.join(root, "modules", "game_x", "x.log"), "w") as f:  # excluded
        f.write("log\n")


def test_roundtrip_and_exclusions():
    root = tempfile.mkdtemp()
    try:
        make_tree(root)
        key = bytes(range(32))
        zip_bytes = P.build_zip(root)
        names = set(zipfile.ZipFile(io.BytesIO(zip_bytes)).namelist())
        check("init.lua" in names, "init.lua packed")
        check("modules/game_x/x.lua" in names, "module packed")
        check("data/images/a.png" in names, "data packed")
        check("config.otml" not in names, "config.otml excluded")
        check(not any(n.startswith("chaos_update") for n in names), "chaos_update excluded")
        check(not any(n.endswith(".log") for n in names), ".log excluded")

        pack = P.encrypt_pack(zip_bytes, key)
        check(pack[4] == 2, "format version 2")
        check(struct.unpack("<Q", pack[20:28])[0] == len(zip_bytes), "header length is the uncompressed ZIP length")
        check(len(pack) < len(zip_bytes), "compressed: the pack is smaller than the store-only ZIP")
        back = P.decrypt_pack(pack, key)
        check(back == zip_bytes, "decrypt round trip")

        dest = tempfile.mkdtemp()
        try:
            with zipfile.ZipFile(io.BytesIO(back)) as zf:
                zf.extractall(dest)
            with open(os.path.join(dest, "modules", "game_x", "x.lua")) as f:
                check(f.read() == "return 1\n", "unpacked file content")
        finally:
            shutil.rmtree(dest)
    finally:
        shutil.rmtree(root)


def test_determinism():
    root = tempfile.mkdtemp()
    try:
        make_tree(root)
        key = bytes(range(32))
        a = P.encrypt_pack(P.build_zip(root), key)
        b = P.encrypt_pack(P.build_zip(root), key)
        check(a == b, "same tree + key -> same bytes")
    finally:
        shutil.rmtree(root)


def test_wrong_key():
    data = b"hello cinders" * 50
    pack = P.encrypt_pack(data, bytes(range(32)))
    other = bytes(range(1, 33))
    try:
        P.decrypt_pack(pack, other)
        check(False, "wrong key should fail")
    except Exception:
        check(True, "wrong key fails")


def fails(pack, key, msg):
    try:
        P.decrypt_pack(bytes(pack), key)
        check(False, msg + " should fail")
    except Exception:
        pass


def test_tamper():
    data = b"hello cinders" * 50 + os.urandom(300)
    key = bytes(range(32))
    pack = P.encrypt_pack(data, key)
    # every header field (magic, version, flags, reserved, nonce, length), the body and the tag
    for at in (0, 4, 5, 6, 9, 20, 21, 27, P.HEADER_LEN, P.HEADER_LEN + 5, len(pack) - P.TAG_LEN - 1, len(pack) - 1):
        bad = bytearray(pack)
        bad[at] ^= 0x01
        fails(bad, key, "flipped byte %d" % at)
    for cut in (1, P.TAG_LEN, P.TAG_LEN + 1, len(pack) - P.HEADER_LEN):
        fails(pack[:-cut], key, "truncated by %d" % cut)
    fails(pack + b"\0", key, "a trailing byte")


def seal(header_len_value, body, key, version=P.VERSION):
    """an authentic pack around any body (so only the zlib / length checks can refuse it)"""
    enc_key, nonce_key = P.derive_keys(key)
    nonce = hmac.new(nonce_key, body, hashlib.sha256).digest()[:P.NONCE_LEN]
    header = P.MAGIC + bytes([version, 0]) + b"\x00\x00" + nonce + struct.pack("<Q", header_len_value)
    return header + AESGCM(enc_key).encrypt(nonce, body, header)


def test_length_checks():
    key = bytes(range(32))
    data = b"cinders " * 1000
    z = zlib.compress(data, 9)
    check(P.decrypt_pack(seal(len(data), z, key), key) == data, "sealed helper round trip")
    fails(seal(len(data) - 1, z, key), key, "longer than the header says")
    fails(seal(len(data) + 1, z, key), key, "shorter than the header says")
    fails(seal(len(data), z + b"x", key), key, "bytes after the zlib stream")
    fails(seal(len(data), z[:-1], key), key, "zlib stream cut short")
    fails(seal(len(data), data, key), key, "not a zlib stream")
    fails(seal(len(data), z, key, version=1), key, "version 1 (store-only) is refused")
    fails(seal(1 << 40, z, key), key, "a length beyond the deflate ratio")


# The cross-language vector: key = 00..1f, plaintext "cinders-of-chaos " * 8 (136 bytes, 56 compressed).
# chaospack_test.cpp asserts the same hex strings and builds the same pack with zlib's compress2 at level 9.
VECTOR_ENC_KEY = "8664f864be53d89bd9681ba75531422d12fb7458f0e1daca98980079154470ab"
VECTOR_NONCE = "a4f05f4f646c80674642f216"
VECTOR_PACK = ("4348504b02000000a4f05f4f646c80674642f2168800000000000000"
               "2adfd565c2ccbec47d45ae8bed629eb494db35d0f392e139d1ea224a73a1abe379728e73d0750f8aa8a6c21e")


def test_fixed_vector():
    key = bytes(range(32))
    plaintext = b"cinders-of-chaos " * 8
    pack = P.encrypt_pack(plaintext, key)
    enc_key, nonce_key = P.derive_keys(key)
    check(enc_key.hex() == VECTOR_ENC_KEY, "fixed vector: enc key")
    check(pack[8:20].hex() == VECTOR_NONCE, "fixed vector: nonce (HMAC of the zlib stream)")
    check(pack.hex() == VECTOR_PACK, "fixed vector: pack bytes (zlib %s)" % zlib.ZLIB_RUNTIME_VERSION)
    check(P.decrypt_pack(bytes.fromhex(VECTOR_PACK), key) == plaintext, "fixed vector decrypts")


def zip64_sample(root):
    """build_zip of the synthetic tree with zipfile's Zip64 limit lowered to 64 bytes, so every member after the first
    sits "past the limit" and carries a Zip64 offset, as the members past 2 GiB of a real pack do (O900)."""
    saved = zipfile.ZIP64_LIMIT
    zipfile.ZIP64_LIMIT = 64
    try:
        return P.build_zip(root)
    finally:
        zipfile.ZIP64_LIMIT = saved


def test_zip64_headers():
    """O900: a pack ZIP over 2 GiB failed in the Linux client (PhysFS 3.0.2) with "corrupted" for every member past
    2 GiB: zipfile wrote version needed 45 in the central directory and 20 in the local header."""
    root = tempfile.mkdtemp()
    try:
        make_tree(root)
        z = zip64_sample(root)
        infos = zipfile.ZipFile(io.BytesIO(z)).infolist()
        late = [i for i in infos if i.header_offset > 64]
        check(len(late) >= 2, "zip64 sample: members past the lowered limit")
        check(all(i.extract_version == zipfile.ZIP64_VERSION for i in late), "zip64 sample: central version 45")
        cd = z.find(b"PK\x01\x02")
        check(b"\xff\xff\xff\xff" in z[cd:], "zip64 sample: central directory holds Zip64 offsets")
        check(P.header_mismatches(z) == [], "zip64 sample: local and central headers agree (%s)" % P.header_mismatches(z))
        with zipfile.ZipFile(io.BytesIO(z)) as zf:
            check(zf.read("modules/game_x/x.lua") == b"return 1\n", "zip64 sample: member reads back")
        check(P.header_mismatches(P.build_zip(root)) == [], "small ZIP: headers agree")
        # the writer before O900, for the check itself: plain writestr past the limit gives the mismatch
        buf = io.BytesIO()
        saved = zipfile.ZIP64_LIMIT
        zipfile.ZIP64_LIMIT = 64
        try:
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
                for n in ("a", "b", "c"):
                    zf.writestr(zipfile.ZipInfo(n, date_time=(1980, 1, 1, 0, 0, 0)), b"x" * 50)
        finally:
            zipfile.ZIP64_LIMIT = saved
        bad = P.header_mismatches(buf.getvalue())
        check(len(bad) >= 1 and "version needed 20" in bad[0], "old writer: mismatch found (%s)" % bad)
    finally:
        shutil.rmtree(root)


KEY_HEX = "11" * 32
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pack_client.py")


def make_things(root, count=7, size=150):
    """data/things/1098 of the synthetic tree: a dat, a shard index and `count` shards of `size` bytes."""
    d = os.path.join(root, "data", "things", "1098")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "Tibia.dat"), "wb") as f:
        f.write(b"DAT!" + bytes(range(256)) * 2)
    with open(os.path.join(d, "Tibia.sprshards"), "w") as f:
        f.write("".join("Tibia.%03d.spr\n" % i for i in range(count)))
    for i in range(count):
        with open(os.path.join(d, "Tibia.%03d.spr" % i), "wb") as f:
            f.write(bytes([i]) * size)


def tool(*args):
    r = subprocess.run([sys.executable, "-I", TOOL] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def tree_files(root, prefix=""):
    out = {}
    for dirpath, _dirs, files in os.walk(root):
        for n in files:
            full = os.path.join(dirpath, n)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel.startswith(prefix):
                with open(full, "rb") as f:
                    out[rel] = f.read()
    return out


def test_things_list():
    """parse_things_list: the same cases as client/tools/chaosthings_test.cpp (the engine's parser)."""
    ok = [
        ("chaos-things 1\nchaos_things_01.pack 1056964608\nchaos_things_02.pack 870000000\n",
         [("chaos_things_01.pack", 1056964608), ("chaos_things_02.pack", 870000000)]),
        ("chaos-things 1\r\nchaos_things_01.pack 5\r\n", [("chaos_things_01.pack", 5)]),
        ("chaos-things 1\nchaos_things_01.pack 7", [("chaos_things_01.pack", 7)]),
        ("chaos-things 1\nchaos_things_01.pack 2147483647\n", [("chaos_things_01.pack", 2147483647)]),
    ]
    for text, want in ok:
        try:
            got = P.parse_things_list(text)
        except ValueError as e:
            got = str(e)
        check(got == want, "list %r -> %r" % (text, got))
    bad = ["", "chaos-things 1\n", "chaos-things 2\nchaos_things_01.pack 5\n",
           "chaos-things 1\nchaos_things_02.pack 5\n",
           "chaos-things 1\nchaos_things_01.pack 5\nchaos_things_03.pack 5\n",
           "chaos-things 1\nchaos_things_01.pack 5\nchaos_things_01.pack 5\n",
           "chaos-things 1\n../chaos_things_01.pack 5\n", "chaos-things 1\nchaos_things_1.pack 5\n",
           "chaos-things 1\nCHAOS_THINGS_01.PACK 5\n", "chaos-things 1\nchaos_things_01.pack\n",
           "chaos-things 1\nchaos_things_01.pack 0\n", "chaos-things 1\nchaos_things_01.pack 05\n",
           "chaos-things 1\nchaos_things_01.pack -5\n", "chaos-things 1\nchaos_things_01.pack 5x\n",
           "chaos-things 1\nchaos_things_01.pack  5\n", "chaos-things 1\nchaos_things_01.pack 5 6\n",
           "chaos-things 1\nchaos_things_01.pack 2147483648\n",
           "chaos-things 1\nchaos_things_01.pack 99999999999\n", "chaos-things 1\nchaos_things_01.pack 5\n\n",
           "chaos-things 1\n" + "".join("%s 1\n" % P.volume_name(i) for i in range(1, 101))]
    for text in bad:
        try:
            P.parse_things_list(text)
            check(False, "list refused: %r" % text[:60])
        except ValueError:
            pass
    many = "chaos-things 1\n" + "".join("%s 1\n" % P.volume_name(i) for i in range(1, 100))
    check(len(P.parse_things_list(many)) == 99, "99 volumes")
    sizes = [10, 20]
    check(P.parse_things_list(P.things_list_text(sizes)) == [(P.volume_name(1), 10), (P.volume_name(2), 20)],
          "the written list parses")
    # the C++ test holds the same lines (one text shared by both)
    cpp = open(os.path.join(os.path.dirname(TOOL), "chaosthings_test.cpp"), encoding="utf-8").read()
    check('"chaos-things 1\\nchaos_things_01.pack 1056964608\\nchaos_things_02.pack 870000000\\n"' in cpp,
          "chaosthings_test.cpp parses the same list")


def test_split_things():
    """O901: build --split-things leaves data/things/ out of the pack and writes it beside the pack as volumes."""
    root = tempfile.mkdtemp()
    out = tempfile.mkdtemp()
    try:
        make_tree(root)
        make_things(root)
        pack = os.path.join(out, "chaos.pack")
        with open(os.path.join(out, "chaos_things_09.pack"), "wb") as f:
            f.write(b"stale")  # a volume of an earlier build
        with open(os.path.join(out, "keep.pack"), "wb") as f:
            f.write(b"other")
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", "700", "--key", KEY_HEX)
        check(rc == 0, "build --split-things: %s" % text)
        vols = sorted(n for n in os.listdir(out) if n.startswith("chaos_things_"))
        plan = P.plan_volumes(P.collect_entries(root), 700)
        check(len(plan) >= 3 and vols == [P.volume_name(i) for i in range(1, len(plan) + 1)],
              "volumes of at most 700 bytes, the stale one removed: %r" % vols)
        check(os.path.exists(os.path.join(out, "keep.pack")), "other files beside the pack stay")
        check(all(os.path.getsize(os.path.join(out, n)) <= 700 for n in vols), "each volume within --volume-max")
        with open(pack, "rb") as f:
            z = P.decrypt_pack(f.read(), bytes.fromhex(KEY_HEX))
        with zipfile.ZipFile(io.BytesIO(z)) as zf:
            names = zf.namelist()
            listed = P.parse_things_list(zf.read(P.THINGS_LIST).decode("ascii"))
        check(not any(n.startswith("data/things/") for n in names), "no data/things/ in the pack")
        check("init.lua" in names and "data/images/a.png" in names, "the rest is in the pack")
        check(listed == [(n, os.path.getsize(os.path.join(out, n))) for n in vols], "the list names the volumes: %r" % listed)
        held = []
        for n in vols:
            with open(os.path.join(out, n), "rb") as fh:
                check(P.header_mismatches(fh) == [], "%s: headers agree" % n)
            with zipfile.ZipFile(os.path.join(out, n)) as vz:
                check(all(i.compress_type == zipfile.ZIP_STORED for i in vz.infolist()), "%s: stored" % n)
                held += vz.namelist()
        want = sorted(tree_files(root, "data/things/"))
        check(held == want, "the volumes hold data/things/ in order: %r" % held)
        first = {n: open(os.path.join(out, n), "rb").read() for n in vols + ["chaos.pack"]}
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", "700", "--key", KEY_HEX)
        check(rc == 0 and all(open(os.path.join(out, n), "rb").read() == b for n, b in first.items()),
              "deterministic: the same pack and volumes twice")

        rc, text = tool("verify", pack, root, "--key", KEY_HEX)
        check(rc == 0 and "%d sprite pair volumes" % len(plan) in text, "verify: %s" % text)
        dest = os.path.join(tempfile.mkdtemp(), "x")
        try:
            rc, text = tool("unpack", pack, dest, "--key", KEY_HEX)
            check(rc == 0, "unpack: %s" % text)
            back = tree_files(dest)
            check(P.THINGS_LIST not in back, "unpack leaves the list out of the tree")
            check(back == {k: v for k, v in tree_files(root).items() if k in back} and
                  set(back) == {a for a, _ in P.collect_entries(root)}, "unpack gives the packed tree back")
        finally:
            shutil.rmtree(os.path.dirname(dest))

        # a changed volume, a cut one and a missing one
        v2 = os.path.join(out, "chaos_things_02.pack")
        good = open(v2, "rb").read()
        bad = bytearray(good)
        bad[40] ^= 1
        open(v2, "wb").write(bytes(bad))
        rc, text = tool("verify", pack, root, "--key", KEY_HEX)
        check(rc != 0 and "does not match" in text, "verify refuses a changed volume: %s" % text)
        open(v2, "wb").write(good[:-1])
        rc, text = tool("unpack", pack, os.path.join(out, "u"), "--key", KEY_HEX)
        check(rc != 0 and "missing or not" in text, "unpack refuses a cut volume: %s" % text)
        os.remove(v2)
        rc, text = tool("verify", pack, root, "--key", KEY_HEX)
        check(rc != 0 and "missing or not" in text, "verify refuses a missing volume: %s" % text)

        # without --split-things the pair stays in the pack and no list is written (an older package)
        rc, text = tool("build", root, os.path.join(out, "whole.pack"), "--key", KEY_HEX)
        with open(os.path.join(out, "whole.pack"), "rb") as f:
            names = zipfile.ZipFile(io.BytesIO(P.decrypt_pack(f.read(), bytes.fromhex(KEY_HEX)))).namelist()
        check(rc == 0 and "data/things/1098/Tibia.dat" in names and P.THINGS_LIST not in names,
              "no --split-things: the pair in the pack, no list")

        # a member that does not fit a volume, and a volume limit of 2 GiB
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", "200", "--key", KEY_HEX)
        check(rc != 0 and "does not fit" in text, "a member bigger than a volume is refused: %s" % text)
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", str(1 << 31), "--key", KEY_HEX)
        check(rc != 0 and "volume size" in text, "a volume of 2 GiB is refused: %s" % text)
        empty = tempfile.mkdtemp()
        try:
            make_tree(empty)
            rc, text = tool("build", empty, os.path.join(out, "e.pack"), "--split-things", "--key", KEY_HEX)
            check(rc != 0 and "no file under" in text, "--split-things without a pair is refused: %s" % text)
        finally:
            shutil.rmtree(empty)
    finally:
        shutil.rmtree(root)
        shutil.rmtree(out)


def test_volume_zip64_headers():
    """A volume stays under 2 GiB, but with the Zip64 limit lowered its members get Zip64 offsets: both headers agree."""
    root = tempfile.mkdtemp()
    out = tempfile.mkdtemp()
    saved = zipfile.ZIP64_LIMIT
    zipfile.ZIP64_LIMIT = 64
    try:
        make_things(root, count=3, size=100)
        members = [e for e in P.collect_entries(root) if e[0].startswith("data/things/")]
        path = os.path.join(out, "v.pack")
        P.write_volume(path, members)
        with open(path, "rb") as fh:
            check(P.header_mismatches(fh) == [], "zip64 volume: headers agree (%s)" % P.header_mismatches(open(path, "rb")))
        with zipfile.ZipFile(path) as vz:
            check(vz.read("data/things/1098/Tibia.001.spr") == b"\x01" * 100, "zip64 volume reads back")
    finally:
        zipfile.ZIP64_LIMIT = saved
        shutil.rmtree(root)
        shutil.rmtree(out)


def member_span(volume, arc):
    """(offset of the member's data in the volume file, its size): where PhysFS seeks for a stored member"""
    with zipfile.ZipFile(volume) as vz:
        info = vz.getinfo(arc)
    check(info.compress_type == zipfile.ZIP_STORED, "%s stored" % arc)
    with open(volume, "rb") as fh:
        fh.seek(info.header_offset)
        head = fh.read(30)
    name_len, extra_len = struct.unpack("<HH", head[26:30])
    return info.header_offset + 30 + name_len + extra_len, info.file_size


class VolumeReader:
    """What the engine's Reader does over a PhysFS handle of a volume member (base patches 0223 / 0227 / 0240 / 0248):
    pread on the volume file at the member's offset, only the chunks holding a range decrypted (and inflated, format 2
    of O961), four kept. The chunk logic is encrypt_pair.Reader's."""

    def __init__(self, volume, arc, key):
        self.base, self.size = member_span(volume, arc)
        self.fh = open(volume, "rb")
        try:
            self.r = E.Reader(self.pread, self.size, key)
        except E.PairError:
            self.fh.close()
            raise
        self.h = self.r.h
        self.total = self.r.total

    @property
    def decrypted(self):
        return self.r.decrypted

    def pread(self, offset, n):
        if offset + n > self.size:
            raise E.PairError("read past the member")
        self.fh.seek(self.base + offset)
        return self.fh.read(n)

    def read(self, offset, n):
        return self.r.read(offset, n)

    def close(self):
        self.fh.close()


def write_real_shards(things, count=900, per_shard=200):
    """data/things/1098 with a dat and a real sprite shard set of spr_shards.py with its index; returns the joined
    .spr, written outside the tree (for the record comparisons)"""
    os.makedirs(things, exist_ok=True)
    table, body = [], bytearray()
    base = 8 + 4 * count
    for i in range(count):
        table.append(base + len(body))
        n = 40 + (i * 37) % 900
        rec = bytes((i * 7 + k) & 0xFF for k in range(n))
        body += b"\xff\x00\xff" + struct.pack("<H", len(rec)) + rec
    spr = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(things))), "joined.tmp")
    with open(spr, "wb") as f:
        f.write(struct.pack("<II", 0x57BBD603, count) + struct.pack("<%dI" % count, *table) + body)
    SS.split(spr, things, per_shard=per_shard, quiet=True)
    with open(os.path.join(things, "Tibia.dat"), "wb") as f:
        f.write(b"\x03\xd6\xbb\x57" + bytes(range(256)) * 40)
    return spr


def test_encrypted_pair_in_volumes():
    """O904: the pair files of encrypt_pair.py stored in the volumes, read range by range through the volume file"""
    root = tempfile.mkdtemp()
    out = tempfile.mkdtemp()
    try:
        make_tree(root)
        things = os.path.join(root, "data", "things", "1098")
        joined = os.path.join(out, "joined.spr")
        shutil.move(write_real_shards(things), joined)
        plain = tree_files(root, "data/things/")
        key = bytes(range(100, 132))
        pack = os.path.join(out, "chaos.pack")

        # a plain pair: packs as before, the build says it is readable; --require-pair refuses it
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", "300000", "--key", KEY_HEX)
        check(rc == 0 and "sprite pair: %d plain files" % (len(plain) - 1) in text, "plain pair packs: %s" % text)
        rc, text = tool("build", root, pack, "--split-things", "--require-pair", "106", "--key", KEY_HEX)
        check(rc != 0 and "is plain" in text, "--require-pair refuses a plain pair: %s" % text)

        # encrypted with 4 KB chunks (many chunks in a small sample), then packed into volumes
        E.encrypt_dir(things, key, 106, chunk=4096, test_key=True, quiet=True)
        enc = tree_files(root, "data/things/")
        shards = sorted(a for a in enc if a.endswith(".spr"))
        check(len(shards) == 5 and all(enc[a][:4] == b"CHPR" for a in shards + ["data/things/1098/Tibia.dat"]),
              "the dat and five shards are pair files")
        SS.check(things, quiet=True)  # the index names the encrypted sizes and hashes
        entries = P.collect_entries(root)
        check(P.pair_problems(entries, 106) == [], "pair_problems: none for pair 106")
        check(any("not 107" in x for x in P.pair_problems(entries, 107)), "pair_problems: another pair named")
        rc, text2 = tool("build", root, pack, "--split-things", "--require-pair", "107", "--key", KEY_HEX)
        check(rc != 0 and "not 107" in text2, "--require-pair 107 refuses pair 106 files: %s" % text2)
        # O961: format 2 files are small (deflated chunks), so the volume size follows the largest of them
        vmax = str(max(len(b) for a, b in enc.items() if a.endswith((".dat", ".spr"))) + 2000)
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", vmax, "--require-pair", "106",
                        "--key", KEY_HEX)
        check(rc == 0 and "sprite pair: 6 pair files of pair 106 (encrypted, CHPR)" in text,
              "build --require-pair 106: %s" % text)
        vols = sorted(n for n in os.listdir(out) if n.startswith("chaos_things_"))
        check(len(vols) >= 2, "more than one volume: %r" % vols)
        where = {}
        for v in vols:
            with zipfile.ZipFile(os.path.join(out, v)) as vz:
                for n in vz.namelist():
                    where[n] = os.path.join(out, v)
                    check(vz.read(n) == enc[n], "%s holds %s byte for byte" % (v, n))
        check(set(where) == set(enc), "every file of data/things/ in a volume")
        # the volumes are the encrypted files plus the ZIP headers only (no copy, no second layer)
        held = sum(os.path.getsize(os.path.join(out, v)) for v in vols)
        check(held - sum(len(b) for b in enc.values()) < 200 * len(enc) + 100 * len(vols), "volume overhead: headers only")
        for arc, data in plain.items():
            if arc.endswith((".dat", ".spr")):
                # format 2 (O961): the size its chunk table names, never above the format 1 size plus the table
                check(E.stored_file_size(io.BytesIO(enc[arc])) == len(enc[arc]) and
                      len(enc[arc]) <= E.max_encrypted_size(len(data), 4096) and enc[arc][4] == 2,
                      "%s: CHPR format 2, %d plain -> %d bytes" % (arc, len(data), len(enc[arc])))

        # read through the volume file: a sprite record decrypts one or two 4 KB chunks, never the whole shard
        spr = SS.Spr(joined)
        idx = SS.parse_index(open(os.path.join(things, "Tibia.sprshards"), encoding="ascii").read())
        for first, count, fname, _size, _sha in idx["shards"]:
            arc = "data/things/1098/" + fname
            r = VolumeReader(where[arc], arc, key)
            sig, n = struct.unpack("<II", r.read(0, 8))
            check(sig == spr.signature and n == count, "%s header through the volume" % arc)
            addresses = struct.unpack("<%dI" % count, r.read(8, 4 * count))
            for k in range(0, count, 7):
                before = r.decrypted
                rec_head = r.read(addresses[k], 5)
                size = struct.unpack("<H", rec_head[3:5])[0]
                got = rec_head + r.read(addresses[k] + 5, size)
                check(got == spr.record(first + k), "%s sprite %d through the volume" % (arc, first + k))
                check(r.decrypted - before <= 2, "%s sprite %d: at most two chunks decrypted" % (arc, first + k))
            check(r.decrypted < r.total * 2, "%s: chunks decrypted on demand (%d of %d)" % (arc, r.decrypted, r.total))
            r.close()
        spr.close()
        # random ranges of every pair file against the plain bytes; a wrong key opens none
        rnd = random.Random(904)
        for arc, data in plain.items():
            if not arc.endswith((".dat", ".spr")):
                continue
            r = VolumeReader(where[arc], arc, key)
            for _ in range(60):
                off = rnd.randrange(len(data))
                n = rnd.randrange(1, 9000)
                check(r.read(off, n) == data[off:off + n], "%s [%d, +%d)" % (arc, off, n))
            r.close()
            try:
                VolumeReader(where[arc], arc, bytes(32))
                check(False, "%s: a wrong key opens it" % arc)
            except E.PairError:
                pass

        # unpack gives the pair files back; they decrypt to the plain pair; verify holds
        dest = os.path.join(tempfile.mkdtemp(), "x")
        try:
            rc, text = tool("unpack", pack, dest, "--key", KEY_HEX)
            back = tree_files(dest, "data/things/")
            check(rc == 0 and back == enc, "unpack gives the encrypted pair back: %s" % text)
            check(all(E.decrypt_bytes(key, back[a]) == plain[a] for a in back if a.endswith((".dat", ".spr"))),
                  "the unpacked pair files decrypt to the plain pair")
        finally:
            shutil.rmtree(os.path.dirname(dest))
        rc, text = tool("verify", pack, root, "--key", KEY_HEX)
        check(rc == 0, "verify with the encrypted pair: %s" % text)

        # a mixed pair (one shard plain again) is refused by --require-pair and named without it
        with open(os.path.join(root, shards[2]), "wb") as f:
            f.write(plain[shards[2]])
        rc, text = tool("build", root, pack, "--split-things", "--require-pair", "106", "--key", KEY_HEX)
        check(rc != 0 and shards[2] + " is plain" in text, "a mixed pair is refused: %s" % text)
        rc, text = tool("build", root, pack, "--split-things", "--volume-max", "300000", "--key", KEY_HEX)
        check(rc == 0 and "MIXED" in text, "without the flag a mixed pair is named in the output: %s" % text)
    finally:
        shutil.rmtree(root)
        shutil.rmtree(out)


def sample_block(rnd, n):
    """O961: plain bytes for the pair sample, a 64 KB block at a time: random (stored raw in format 2) or sprite-like
    (mostly empty pixels with short coloured runs: deflated), so both kinds of chunk are read"""
    out = bytearray()
    while len(out) < n:
        size = min(n - len(out), 65536)
        if rnd.random() < 0.4:
            out += rnd.randbytes(size)
        else:
            block = bytearray(size)
            at = 0
            while at < size:
                at += rnd.randrange(8, 400)
                run = rnd.randrange(4, 48)
                block[at:at + run] = rnd.randbytes(1) * run
                at += run
            out += block[:size]
    return bytes(out)


def write_pair_sample(out, megabytes=6, version=None):
    """O904: DIR/pack.zip (the pack's ZIP: no data/things/, with chaos_things.txt), DIR/chaos_things_NN.pack (pair files
    of encrypt_pair.py with a throwaway key, 64 KB chunks), DIR/plain/<arc> (the same files plain), DIR/pair.key (the
    throwaway key, hex) and DIR/files.txt (the pair files): the input of client/tools/pair_volume_physfs_test.cpp.
    O961: format 2 by default (zlib chunks, mixed random and sprite-like plain bytes); version=1 writes O827 files."""
    version = E.VERSION if version is None else version
    tree = os.path.join(out, "tree")
    os.makedirs(tree)
    make_tree(tree)
    shutil.rmtree(os.path.join(tree, "chaos_update"))
    os.remove(os.path.join(tree, "config.otml"))
    things = os.path.join(tree, "data", "things", "1098")
    plain_dir = os.path.join(out, "plain", "data", "things", "1098")
    os.makedirs(things)
    os.makedirs(plain_dir)
    rnd = random.Random(904)
    key = bytes(rnd.randrange(256) for _ in range(32))
    total = max(1, megabytes) << 20
    sizes = [("Tibia.dat", max(4096, total // 40))]
    for i in range(4):
        sizes.append(("Tibia.%03d.spr" % i, (total - sizes[0][1]) // 4 + 777 * i))
    arcs = []
    for name, size in sizes:
        p = os.path.join(plain_dir, name)
        with open(p, "wb") as f:
            left = size
            while left:
                n = min(left, 1 << 20)
                f.write(sample_block(rnd, n))
                left -= n
        E.encrypt_file(p, os.path.join(things, name), key, 106, test_key=True, rel_id=E.release_id(904, 1),
                       version=version)
        arcs.append("data/things/1098/" + name)
    with open(os.path.join(things, "Tibia.sprshards"), "w") as f:
        f.write("chaos-spr-shards 1\n")  # a plain member beside the pair files (the real index stays plain too)
    entries = P.collect_entries(tree)
    check(P.pair_problems(entries, 106) == [], "pair sample: every pair file encrypted")
    # two of the largest pair files a volume (format 2 files are smaller than their plaintext: O961)
    largest = max(os.path.getsize(os.path.join(things, name)) for name, _ in sizes)
    plan = P.plan_volumes(entries, largest * 2 + 4096)
    vsizes = [P.write_volume(os.path.join(out, P.volume_name(i)), m) for i, m in enumerate(plan, 1)]
    with open(os.path.join(out, "pack.zip"), "wb") as fh:
        fh.write(P.build_zip(tree, split_things=True, things_list=P.things_list_text(vsizes)))
    with open(os.path.join(out, "pair.key"), "w") as f:
        f.write(key.hex() + "\n")
    with open(os.path.join(out, "files.txt"), "w") as f:
        f.write("".join(a + "\n" for a in arcs))
    with open(os.path.join(out, "format.txt"), "w") as f:
        f.write("%d\n" % version)
    shutil.rmtree(tree)
    print("pair sample written to %s (%d volumes, %d pair files, %d MB plain in %d MB, format %d, throwaway key)" % (
        out, len(vsizes), len(arcs), sum(s for _, s in sizes) >> 20, sum(vsizes) >> 20, version))


def write_things_sample(out):
    """DIR/tree (the client tree), DIR/pack.zip (the pack's ZIP as the engine mounts it from memory: no data/things/,
    with chaos_things.txt) and DIR/chaos_things_NN.pack: the input of client/tools/things_physfs_test.cpp."""
    tree = os.path.join(out, "tree")
    os.makedirs(tree)
    make_tree(tree)
    shutil.rmtree(os.path.join(tree, "chaos_update"))
    os.remove(os.path.join(tree, "config.otml"))
    os.remove(os.path.join(tree, "modules", "game_x", "x.log"))
    make_things(tree, count=9, size=4000)
    plan = P.plan_volumes(P.collect_entries(tree), 12000)
    sizes = [P.write_volume(os.path.join(out, P.volume_name(i)), m) for i, m in enumerate(plan, 1)]
    with open(os.path.join(out, "pack.zip"), "wb") as fh:
        fh.write(P.build_zip(tree, split_things=True, things_list=P.things_list_text(sizes)))
    print("things sample written to %s (%d volumes)" % (out, len(sizes)))


def write_physfs_sample(out):
    """Writes the Zip64 sample for client/tools/pack_physfs_test.cpp (ci.yml mounts it with the system PhysFS)."""
    root = tempfile.mkdtemp()
    try:
        make_tree(root)
        with open(out, "wb") as fh:
            fh.write(zip64_sample(root))
    finally:
        shutil.rmtree(root)
    print("zip64 sample written to %s" % out)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--physfs-sample":
        write_physfs_sample(sys.argv[2])
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--things-sample":
        write_things_sample(sys.argv[2])
        return
    if len(sys.argv) in (3, 4, 5) and sys.argv[1] == "--pair-sample":
        # --pair-sample DIR [MB] [FORMAT]: FORMAT 1 writes the O827 files, 2 (default) the zlib chunks of O961
        write_pair_sample(sys.argv[2], int(sys.argv[3]) if len(sys.argv) >= 4 else 6,
                          int(sys.argv[4]) if len(sys.argv) == 5 else None)
        sys.exit(1 if FAIL else 0)
    test_roundtrip_and_exclusions()
    test_determinism()
    test_wrong_key()
    test_tamper()
    test_length_checks()
    test_fixed_vector()
    test_zip64_headers()
    test_things_list()
    test_split_things()
    test_volume_zip64_headers()
    test_encrypted_pair_in_volumes()
    if FAIL:
        print("%d check(s) failed" % FAIL)
        sys.exit(1)
    print("pack_client_test: all checks passed")


if __name__ == "__main__":
    main()
