#!/usr/bin/env python3
"""Build the single encrypted client pack (chaos.pack) that the Cinders of Chaos client ships beside the exe.

  python3 -I client/tools/pack_client.py build  GAME_DIR  OUT.pack  [--split-things [--volume-max BYTES]] [--require-pair N]
                                             [--key-env CHAOS_CLIENT_KEY | --key HEX]
  python3 -I client/tools/pack_client.py unpack OUT.pack  DEST_DIR [--key-env ... | --key ...]
  python3 -I client/tools/pack_client.py verify OUT.pack  GAME_DIR [--key-env ... | --key ...]

The pack is a deterministic store-only ZIP of the assembled client tree (init.lua, data/, modules/, mods/, layouts/),
compressed as one zlib stream (level 9) and encrypted as one blob with AES-256-GCM (format version 2; compressing first
keeps the download near the size of a plain zip, encrypted bytes do not compress). The key is derived with HKDF-SHA256
from the client guard build secret CHAOS_CLIENT_KEY (client/BASE.md "Client guard"); without the secret the public
DEVELOPMENT key is used and the pack is marked dev. The engine streams it through AES-256-GCM and inflate with the same
key into one buffer of the ZIP's size (src/framework/util/chaospack.h, base patch 0102) and mounts it from memory, so
modules keep reading files through g_resources unchanged. This deters copying; it does not stop a determined reverse
engineer (the key is in the binary, obfuscated the way chaosguard_key.h is).

Format: header (28 bytes: magic "CHPK", version 2, flags with the development-key bit, 2 reserved, 12-byte nonce, the
UNCOMPRESSED ZIP length as u64 little endian; it is the GCM additional data) | AES-256-GCM(zlib stream) | 16-byte tag.

Determinism: the ZIP entries are sorted, stored (not deflated) with a fixed timestamp, the zlib level is fixed and the
GCM nonce is HMAC-SHA256 of the zlib stream (the bytes GCM encrypts, so two different ciphertexts never share a nonce
even if another zlib build compresses differently), so the same tree and key always give the same bytes with one zlib
build. The members stay stored so PhysFS reads them straight from the mounted buffer. Past 2 GiB the members carry
Zip64 offsets; their local and central headers name the same "version needed" (45), because PhysFS 3.0.2, the Linux
client's library, refuses a member whose two headers differ (O900; build checks it with header_mismatches). Writable per-user files
(config.otml, the updater tree, logs, screenshots) are never packed; they live in the user write directory.

The sprite pair beside the pack (O901, base patch 0240): with --split-things nothing under data/things/ goes into the
pack. The pair is written beside OUT.pack as plain, deterministic, store-only ZIP volumes chaos_things_01.pack,
chaos_things_02.pack, ... (members in sorted order, a new volume when the next member would pass --volume-max, 1 GiB by
default, always under 2 GiB: no Zip64), and the pack holds chaos_things.txt, the list of the volumes and their sizes,
under its GCM tag. The engine mounts the volumes from disk (PHYSFS_mount), so the sprite manager reads a shard's records
only when it draws them: the pair (1.93 GB at pair 106) is no longer part of the pack's RAM buffer. This tool does not
encrypt the volumes: an encrypt_pair build has already turned the dat and the shards into pair files (encrypt_pair.py,
O827); another build ships them readable. unpack and verify read the volumes beside the pack.

The encrypted pair in the volumes (O904): encrypt_pair.py encrypt-dir runs on data/things/<version> first, then build
--split-things stores the pair files (CHPR, 64 KB AES-256-GCM chunks) in the volumes as they are. A volume member is
stored, so PhysFS seeks straight into it, and the engine's Reader (base patches 0223 / 0227 / 0228) reads a sprite by
decrypting only the chunk that holds it: the volumes stay on disk, nothing is decrypted at start but the dat. Build
prints what it packed ("sprite pair: N pair files of pair P" or "sprite pair: N plain files"); --require-pair N
refuses the build unless every .dat and .spr under data/things/ (shards included) is a pair file of pair N, so a
release whose exe was built with CHAOS_REQUIRE_PAIR_KEY=ON never ships a plain or a mixed pair (windows-package.yml
input encrypt_pair passes it). Without the flag a plain pair packs as before.
"""
import argparse
import hashlib
import hmac
import io
import os
import shutil
import struct
import sys
import tempfile
import zipfile
import zlib

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"CHPK"
VERSION = 2  # 2: zlib stream of the ZIP, then AES-256-GCM. Version 1 (store-only, never released) is refused.
HEADER_LEN = 28  # magic(4) ver(1) flags(1) reserved(2) nonce(12) plaintext_len(8) (the uncompressed ZIP length)
TAG_LEN = 16
NONCE_LEN = 12
FLAG_DEV = 0x01
ZLIB_LEVEL = 9
MAX_RATIO = 1032  # deflate never expands more than this; the engine refuses a header that claims more

# The public development key, byte-for-byte the CMake default (src/client/CMakeLists.txt, base patch 0035): the bytes
# of "DEV-KEY-cinders-of-chaos-UNSAFE!". A build with no CHAOS_CLIENT_KEY uses it, and so does the pack; a production
# server refuses such a client, so a dev pack is clearly a test artefact.
DEV_KEY_HEX = "4445562d4b45592d63696e646572732d6f662d6368616f732d554e5341464521"

# HKDF context, byte-identical in the engine (src/framework/util/chaospack.h).
HKDF_SALT = b"CindersOfChaos/pack/v1"
INFO_ENC = b"chaos-pack-aes-256-gcm"
INFO_NONCE = b"chaos-pack-nonce"

# The logical top-level names packed, in the order init.lua loads them. Anything else in the tree is left out on
# purpose; pass --extra to add a name.
PACK_ROOTS = ("init.lua", "data", "layouts", "modules", "mods")

# Never packed: per-user writable state belongs in the write directory, not in the read-only pack.
EXCLUDE_NAMES = {"config.otml", "chaos_update"}
EXCLUDE_SUFFIX = (".log", ".dmp", ".part", ".rollback", ".tmp", ".bak")

# O901 (base patch 0240, src/framework/util/chaosthings.h): the sprite pair volumes beside the pack.
THINGS_PREFIX = "data/things/"
THINGS_LIST = "chaos_things.txt"
THINGS_HEADER = "chaos-things 1"
VOLUME_MAX = 1 << 30  # default size of a volume
VOLUME_HARD_MAX = (1 << 31) - 1  # the engine refuses a listed size of 2 GiB or more (no Zip64, the launcher's limit)
MAX_VOLUMES = 99

# O904: the pair files of encrypt_pair.py (O827) under data/things/: magic and version of their 64 byte header
# (version 2: the zlib chunks of O961, client base patch 0248)
PAIR_MAGIC = b"CHPR"
PAIR_VERSIONS = (1, 2)
PAIR_SUFFIXES = (".dat", ".spr")


def _hkdf_sha256(ikm, salt, info, length):
    """RFC 5869 HKDF-SHA256 (extract + expand); matches the engine's manual HKDF in chaospack.h."""
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    okm = b""
    t = b""
    counter = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([counter]), hashlib.sha256).digest()
        okm += t
        counter += 1
    return okm[:length]


def derive_keys(client_key):
    """client_key: 32 raw bytes. Returns (enc_key 32 bytes, nonce_key 32 bytes)."""
    if len(client_key) != 32:
        raise ValueError("client key must be 32 bytes")
    enc_key = _hkdf_sha256(client_key, HKDF_SALT, INFO_ENC, 32)
    nonce_key = _hkdf_sha256(client_key, HKDF_SALT, INFO_NONCE, 32)
    return enc_key, nonce_key


def _resolve_key(args):
    hexkey = None
    if args.key:
        hexkey = args.key.strip().lower()
    elif args.key_env:
        hexkey = (os.environ.get(args.key_env) or "").strip().lower()
    is_dev = False
    if not hexkey:
        hexkey = DEV_KEY_HEX
        is_dev = True
    if len(hexkey) != 64 or any(c not in "0123456789abcdef" for c in hexkey):
        sys.exit("client key must be 64 hex digits (openssl rand -hex 32)")
    return bytes.fromhex(hexkey), is_dev


def collect_entries(game_dir, extra=()):
    """The (archive name, file path) pairs of the packed roots, sorted by archive name."""
    entries = []
    roots = list(PACK_ROOTS) + list(extra)
    for root in roots:
        path = os.path.join(game_dir, root)
        if os.path.isfile(path):
            entries.append((root, path))
        elif os.path.isdir(path):
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames.sort()
                # prune excluded subtrees (the updater's chaos_update/ never gets packed)
                dirnames[:] = [d for d in dirnames if d not in EXCLUDE_NAMES]
                for name in sorted(filenames):
                    if name in EXCLUDE_NAMES or name.endswith(EXCLUDE_SUFFIX):
                        continue
                    full = os.path.join(dirpath, name)
                    arc = os.path.relpath(full, game_dir).replace(os.sep, "/")
                    entries.append((arc, full))
    entries.sort(key=lambda e: e[0])
    return entries


def _zipinfo(arc, size, offset):
    info = zipfile.ZipInfo(arc, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.external_attr = 0o644 << 16
    info.file_size = size
    if offset > zipfile.ZIP64_LIMIT or size > zipfile.ZIP64_LIMIT:
        # O900: past 2 GiB zipfile gives the member a Zip64 extra field and writes "version needed" 45 in the
        # central directory, but 20 in the local header it wrote first. PhysFS 3.0.2 (the Linux client's
        # libphysfs) refuses that mismatch as "corrupted"; asking for 45 up front makes both headers agree.
        info.extract_version = max(info.extract_version, zipfile.ZIP64_VERSION)
    return info


def build_zip(game_dir, extra=(), split_things=False, things_list=None):
    """Deterministic store-only ZIP of the packed roots. Returns the ZIP bytes. split_things (O901) leaves data/things/
    out; things_list (the text of chaos_things.txt) is then packed at the top."""
    entries = collect_entries(game_dir, extra)
    if split_things:
        entries = [e for e in entries if not e[0].startswith(THINGS_PREFIX)]
        if things_list is not None:
            entries.append((THINGS_LIST, things_list.encode("ascii")))
            entries.sort(key=lambda e: e[0])

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for arc, src in entries:
            if isinstance(src, bytes):
                data = src
            else:
                with open(src, "rb") as fh:
                    data = fh.read()
            zf.writestr(_zipinfo(arc, len(data), buf.tell()), data)
    return buf.getvalue()


def plan_volumes(entries, limit=VOLUME_MAX):
    """Splits the data/things/ entries (sorted) into volumes: a list of lists of (arc, path). A new volume starts when
    the next member (its data and both headers) would take the current one past `limit`. A member that does not fit
    a volume alone, or more than MAX_VOLUMES volumes, is an error (ValueError)."""
    if not 0 < limit <= VOLUME_HARD_MAX:
        raise ValueError("volume size must be 1 .. %d bytes" % VOLUME_HARD_MAX)
    volumes, cur, used = [], [], 22  # 22: the end of central directory record
    for arc, path in entries:
        if not arc.startswith(THINGS_PREFIX):
            continue
        need = os.path.getsize(path) + 30 + 46 + 2 * len(arc.encode("utf-8"))
        if need + 22 > limit:
            raise ValueError("%s does not fit a volume of %d bytes" % (arc, limit))
        if cur and used + need > limit:
            volumes.append(cur)
            cur, used = [], 22
        cur.append((arc, path))
        used += need
    if cur:
        volumes.append(cur)
    if len(volumes) > MAX_VOLUMES:
        raise ValueError("%d volumes, at most %d" % (len(volumes), MAX_VOLUMES))
    return volumes


def volume_name(index):
    """chaos_things_NN.pack, NN the 1-based place, two digits (chaosthings::volumeName)."""
    return "chaos_things_%02d.pack" % index


def write_volume(path, members):
    """One volume, streamed to disk (the pair is never held in memory): a store-only ZIP of members [(arc, path)].
    Returns its size."""
    tmp = path + ".tmp"
    with open(tmp, "wb") as out:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zf:
            for arc, src in members:
                size = os.path.getsize(src)
                with open(src, "rb") as fh, zf.open(_zipinfo(arc, size, out.tell()), "w") as dst:
                    shutil.copyfileobj(fh, dst, 1 << 20)
    os.replace(tmp, path)
    return os.path.getsize(path)


def things_list_text(sizes):
    """chaos_things.txt for volumes of the given sizes (in order)."""
    return THINGS_HEADER + "\n" + "".join("%s %d\n" % (volume_name(i), s) for i, s in enumerate(sizes, 1))


def parse_things_list(text):
    """chaos_things.txt -> [(name, size)]; ValueError unless every line is right. Same rules as the engine's
    chaosthings::parseList (base patch 0240): the header, then the volumes in order from 01, sizes 1 .. 2 GiB - 1."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    if not lines or lines[0] != THINGS_HEADER:
        raise ValueError("no '%s' header" % THINGS_HEADER)
    if len(lines) < 2:
        raise ValueError("no volume")
    if len(lines) - 1 > MAX_VOLUMES:
        raise ValueError("too many volumes")
    out = []
    for i, line in enumerate(lines[1:], 1):
        parts = line.split(" ")
        if len(parts) != 2 or parts[0] != volume_name(i):
            raise ValueError("line %d: expected '%s SIZE'" % (i + 1, volume_name(i)))
        num = parts[1]
        if not (num.isascii() and num.isdigit()) or num[0] == "0" or len(num) > 10 or int(num) > VOLUME_HARD_MAX:
            raise ValueError("line %d: bad size" % (i + 1))
        out.append((parts[0], int(num)))
    return out


def stale_volumes(out_dir, keep):
    """chaos_things_NN.pack files in out_dir that are not among the `keep` names."""
    found = []
    for name in sorted(os.listdir(out_dir)):
        if (len(name) == 20 and name.startswith("chaos_things_") and name.endswith(".pack")
                and name[13:15].isdigit() and name not in keep):
            found.append(name)
    return found


def header_mismatches(zip_bytes):
    """Members whose local header differs from the central directory in a field PhysFS 3.0.2 compares when it opens a
    file (signature, version needed, compression method). Returns a list of 'name: reason' strings, empty when the
    ZIP is safe for the oldest PhysFS a client links (O900). zip_bytes may also be a seekable binary file."""
    fh = io.BytesIO(zip_bytes) if isinstance(zip_bytes, (bytes, bytearray)) else zip_bytes
    fh.seek(0, os.SEEK_END)
    total = fh.tell()
    bad = []
    with zipfile.ZipFile(fh) as zf:
        for info in zf.infolist():
            ofs = info.header_offset
            if ofs + 30 > total:
                bad.append("%s: local header past the end" % info.filename)
                continue
            fh.seek(ofs)
            sig, version, _flags, method = struct.unpack("<IHHH", fh.read(10))
            if sig != 0x04034B50:
                bad.append("%s: no local header at offset %d" % (info.filename, ofs))
            elif version != info.extract_version:
                bad.append("%s: version needed %d in the local header, %d in the central directory" %
                           (info.filename, version, info.extract_version))
            elif method != info.compress_type:
                bad.append("%s: compression method differs" % info.filename)
    return bad


def pair_files(entries):
    """O904: the sprite pair files among (arc, path) entries: every .dat and .spr under data/things/ (the shards of
    0048 included). Returns (encrypted [(arc, pair number)], plain [arc]). A file is encrypted when its first bytes are
    a pair file header of version 1 or 2 (encrypt_pair.py); anything else is plain."""
    enc, plain = [], []
    for arc, src in entries:
        if not arc.startswith(THINGS_PREFIX) or not arc.lower().endswith(PAIR_SUFFIXES):
            continue
        if isinstance(src, bytes):
            head = src[:12]
        else:
            with open(src, "rb") as fh:
                head = fh.read(12)
        if len(head) == 12 and head[:4] == PAIR_MAGIC and head[4] in PAIR_VERSIONS:
            enc.append((arc, struct.unpack("<I", head[8:12])[0]))
        else:
            plain.append(arc)
    return enc, plain


def pair_problems(entries, pair):
    """O904 (--require-pair N): why the pair files are not all encrypted for pair N; [] when they are."""
    enc, plain = pair_files(entries)
    problems = []
    if not enc and not plain:
        problems.append("no .dat or .spr under %s" % THINGS_PREFIX)
    for arc in plain:
        problems.append("%s is plain (run encrypt_pair.py encrypt-dir first)" % arc)
    for arc, number in enc:
        if number != pair:
            problems.append("%s is encrypted for pair %d, not %d" % (arc, number, pair))
    return problems


def pair_summary(entries):
    """the one line build prints about the sprite pair it packed"""
    enc, plain = pair_files(entries)
    if not enc and not plain:
        return "sprite pair: none under %s" % THINGS_PREFIX
    if not plain:
        pairs = sorted({n for _, n in enc})
        return "sprite pair: %d pair files of pair %s (encrypted, CHPR)" % (len(enc), ", ".join(map(str, pairs)))
    if not enc:
        return "sprite pair: %d plain files (readable without a key)" % len(plain)
    return "sprite pair: MIXED, %d pair files and %d plain files" % (len(enc), len(plain))


def encrypt_pack(plaintext, client_key, is_dev=False):
    """plaintext (the ZIP) -> pack: zlib level 9, nonce = HMAC(nonce key, the zlib stream), AES-256-GCM."""
    enc_key, nonce_key = derive_keys(client_key)
    body = zlib.compress(plaintext, ZLIB_LEVEL)
    nonce = hmac.new(nonce_key, body, hashlib.sha256).digest()[:NONCE_LEN]
    flags = FLAG_DEV if is_dev else 0
    header = (MAGIC + bytes([VERSION, flags]) + b"\x00\x00" + nonce +
              struct.pack("<Q", len(plaintext)))
    assert len(header) == HEADER_LEN
    ct_and_tag = AESGCM(enc_key).encrypt(nonce, body, header)
    return header + ct_and_tag


def inflate_exact(body, length):
    """The zlib stream body -> exactly `length` bytes; ValueError when it is longer, shorter, has trailing bytes or is
    not one complete zlib stream (the engine's checks)."""
    d = zlib.decompressobj()
    try:
        out = d.decompress(body, length + 1)
    except zlib.error as e:
        raise ValueError("bad zlib stream: %s" % e) from None
    if not d.eof or d.unconsumed_tail or d.unused_data or len(out) != length:
        raise ValueError("zlib stream does not end at the declared length")
    return out


def decrypt_pack(pack, client_key):
    if len(pack) < HEADER_LEN + TAG_LEN:
        raise ValueError("pack too small")
    if pack[0:4] != MAGIC:
        raise ValueError("bad magic")
    if pack[4] != VERSION:
        raise ValueError("unsupported pack version %d" % pack[4])
    nonce = pack[8:20]
    plaintext_len = struct.unpack("<Q", pack[20:28])[0]
    header = pack[0:HEADER_LEN]
    ct_and_tag = pack[HEADER_LEN:]
    enc_key, _ = derive_keys(client_key)
    if plaintext_len > (len(ct_and_tag) - TAG_LEN) * MAX_RATIO + 1024:
        raise ValueError("length mismatch")
    body = AESGCM(enc_key).decrypt(nonce, ct_and_tag, header)  # authenticated before it is inflated
    return inflate_exact(body, plaintext_len)


def _cmd_build(args):
    key, is_dev = _resolve_key(args)
    things_list = None
    volumes = []
    entries = collect_entries(args.game_dir, args.extra or ())
    if args.require_pair is not None:
        bad = pair_problems(entries, args.require_pair)
        if bad:
            sys.exit("--require-pair %d (O904): %d problems, first: %s" % (args.require_pair, len(bad), bad[0]))
    if args.split_things:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        try:
            plan = plan_volumes(entries, args.volume_max)
        except ValueError as e:
            sys.exit("the sprite pair volumes (O901): %s" % e)
        if not plan:
            sys.exit("--split-things: no file under %s in %s" % (THINGS_PREFIX, args.game_dir))
        names = [volume_name(i) for i in range(1, len(plan) + 1)]
        for name in stale_volumes(out_dir, set(names)):
            os.remove(os.path.join(out_dir, name))  # a volume of an earlier build that no list names
        sizes = []
        for name, members in zip(names, plan):
            path = os.path.join(out_dir, name)
            sizes.append(write_volume(path, members))
            with open(path, "rb") as fh:
                bad = header_mismatches(fh)
            if bad:
                sys.exit("%s would not open in PhysFS 3.0.2: %s" % (name, bad[0]))
            volumes.append((name, sizes[-1], len(members)))
        things_list = things_list_text(sizes)
    zip_bytes = build_zip(args.game_dir, extra=args.extra or (), split_things=args.split_things,
                          things_list=things_list)
    bad = header_mismatches(zip_bytes)
    if bad:
        sys.exit("the ZIP would not open in PhysFS 3.0.2 (O900): %d members, first %s" % (len(bad), bad[0]))
    pack = encrypt_pack(zip_bytes, key, is_dev=is_dev)
    tmp = args.out + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(pack)
    os.replace(tmp, args.out)
    digest = hashlib.sha256(pack).hexdigest()
    print("%s: %d bytes (ZIP %d bytes), %s key, sha256 %s" %
          (args.out, len(pack), len(zip_bytes), "DEVELOPMENT" if is_dev else "build", digest))
    for name, size, count in volumes:
        print("%s: %d bytes, %d files of %s (store-only ZIP, read from disk)" % (name, size, count, THINGS_PREFIX))
    print(pair_summary(entries))


def _read_pack_zip(args):
    key, _ = _resolve_key(args)
    with open(args.pack, "rb") as fh:
        return decrypt_pack(fh.read(), key)


def volumes_of(zf, pack_path):
    """The volumes the pack's chaos_things.txt names, as (path beside the pack, size); [] without the list. Exits when
    the list is wrong or a volume is missing or not its listed size."""
    if THINGS_LIST not in zf.namelist():
        return []
    try:
        listed = parse_things_list(zf.read(THINGS_LIST).decode("ascii"))
    except (ValueError, UnicodeDecodeError) as e:
        sys.exit("%s: bad %s (%s)" % (pack_path, THINGS_LIST, e))
    out = []
    for name, size in listed:
        path = os.path.join(os.path.dirname(os.path.abspath(pack_path)), name)
        if not os.path.isfile(path) or os.path.getsize(path) != size:
            sys.exit("%s: missing or not %d bytes (the pack names it)" % (path, size))
        out.append((path, size))
    return out


def _cmd_unpack(args):
    plaintext = _read_pack_zip(args)
    with zipfile.ZipFile(io.BytesIO(plaintext)) as zf:
        volumes = volumes_of(zf, args.pack)
        zf.extractall(args.dest, [n for n in zf.namelist() if n != THINGS_LIST])
    for path, _size in volumes:
        with zipfile.ZipFile(path) as vz:
            for n in vz.namelist():
                if not n.startswith(THINGS_PREFIX) or ".." in n.split("/"):
                    sys.exit("%s: refused entry %r" % (path, n))
            vz.extractall(args.dest)
    print("unpacked to %s" % args.dest + (" (with %d sprite pair volumes)" % len(volumes) if volumes else ""))


def _same_file(a, b):
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def _cmd_verify(args):
    plaintext = _read_pack_zip(args)
    with zipfile.ZipFile(io.BytesIO(plaintext)) as zf:
        volumes = volumes_of(zf, args.pack)
        listed = zf.read(THINGS_LIST).decode("ascii") if volumes else None
    if volumes:
        want = [(a, p) for a, p in collect_entries(args.game_dir, args.extra or ()) if a.startswith(THINGS_PREFIX)]
        held = []
        tmpdir = tempfile.mkdtemp()
        try:
            for path, _size in volumes:
                with zipfile.ZipFile(path) as vz:
                    names = vz.namelist()
                members = want[len(held):len(held) + len(names)]
                if [a for a, _ in members] != names:
                    sys.exit("%s does not hold the tree's next %d files of %s" % (path, len(names), THINGS_PREFIX))
                held += members
                again = os.path.join(tmpdir, "volume.pack")
                write_volume(again, members)
                if not _same_file(again, path):
                    sys.exit("%s does not match the tree" % path)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        if len(held) != len(want):
            sys.exit("the volumes hold %d of the tree's %d files of %s" % (len(held), len(want), THINGS_PREFIX))
    expect = build_zip(args.game_dir, extra=args.extra or (), split_things=bool(volumes), things_list=listed)
    if plaintext != expect:
        sys.exit("pack does not match the tree (not deterministic, or tree changed)")
    print("ok: pack decrypts and matches %s" % args.game_dir +
          (" (and %d sprite pair volumes)" % len(volumes) if volumes else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_key(p):
        p.add_argument("--key", help="client key, 64 hex digits (avoid on a shared machine)")
        p.add_argument("--key-env", default="CHAOS_CLIENT_KEY", help="env var holding the key (default CHAOS_CLIENT_KEY)")
        p.add_argument("--extra", action="append", help="extra top-level name to include")

    b = sub.add_parser("build", help="pack GAME_DIR into OUT.pack")
    b.add_argument("game_dir")
    b.add_argument("out")
    b.add_argument("--split-things", action="store_true",
                   help="O901: leave %s out of the pack, write it beside OUT as chaos_things_NN.pack volumes" %
                   THINGS_PREFIX)
    b.add_argument("--volume-max", type=int, default=VOLUME_MAX, help="bytes per volume (default 1 GiB, under 2 GiB)")
    b.add_argument("--require-pair", type=int, metavar="N",
                   help="O904: refuse unless every .dat / .spr under %s is a pair file of pair N (encrypt_pair.py)" %
                   THINGS_PREFIX)
    add_key(b)
    b.set_defaults(func=_cmd_build)

    u = sub.add_parser("unpack", help="decrypt OUT.pack into DEST_DIR")
    u.add_argument("pack")
    u.add_argument("dest")
    add_key(u)
    u.set_defaults(func=_cmd_unpack)

    v = sub.add_parser("verify", help="check OUT.pack decrypts and equals GAME_DIR")
    v.add_argument("pack")
    v.add_argument("game_dir")
    add_key(v)
    v.set_defaults(func=_cmd_verify)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
