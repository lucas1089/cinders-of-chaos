#!/usr/bin/env python3
"""Tests of encrypt_pair.py (O827): the format vectors shared with client/tools/chaospairkey_test.cpp and the server's
server/tools/chaospairkey_server_test.cpp, round trips, refusals, encrypt-dir on a synthetic pair with sprite shards
(spr_shards.py check still passes), keygen. Throwaway keys only; nothing outside a temporary folder is written.

python3 -I client/tools/encrypt_pair_test.py
"""
import hashlib
import os
import random
import stat
import struct
import subprocess
import sys
import tempfile
import zlib
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "sprites"))
import encrypt_pair as E  # noqa: E402
import spr_shards as SS  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402

FAILS = []


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


def raises(fn, what, needle=""):
    try:
        fn()
    except E.PairError as e:
        if needle and needle not in str(e):
            FAILS.append("%s: error %r does not mention %r" % (what, str(e), needle))
        return
    FAILS.append(what + ": no error")


KP = bytes(range(32))
FID = bytes(range(0x10, 0x20))
PLAIN = bytes((i * 7 + 3) & 0xFF for i in range(10000))
GUARD = bytes(range(0x40, 0x60))
XTEA = bytes(range(0x80, 0x90))


def test_vectors():
    """the same hex as chaospairkey_test.cpp (client) and chaospairkey_server_test.cpp (server)"""
    enc = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID, version=1)
    eq(len(enc), 10112, "size")
    eq(enc[:64].hex(), "43485052010000005d000000001000001027000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8f"
                       "eb44a1ca905c4d0000000000000000", "header")
    eq(hashlib.sha256(enc).hexdigest(), "2b0c794619cdbf57ef8aa50b9c0ffbbc0aeb72e52b72fa34b125c5164514b280", "file")
    eq(E.fingerprint(KP), "a758746919ebbced", "fingerprint")
    # O828: the release id in the header's last 8 bytes (build 30, run 7), the same hex as chaospairkey_test.cpp section 6
    marked = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID, rel_id=E.release_id(30, 7), version=1)
    eq(marked[:64].hex(), "43485052010000005d000000001000001027000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8f"
                          "eb44a1ca905c4d070000001e000000", "header with release id")
    eq(hashlib.sha256(marked).hexdigest(), "f10552921e409fb0fd9ab7eb52844af670eebf35286336946c6108bdc838dee7", "file with release id")
    eq(E.parse_header(marked)["release_id"], 0x0000001E00000007, "release id read")
    eq(E.parse_header(enc)["release_id"], 0, "no release id in an O827 file")
    eq(E.decrypt_bytes(KP, marked), PLAIN, "release id: round trip")
    changed = bytearray(marked)
    changed[56] ^= 1  # the release id is in every chunk's additional data: it cannot be edited without the key
    raises(lambda: E.decrypt_bytes(KP, bytes(changed)), "release id changed", "authenticate")
    raises(lambda: E.release_id(1 << 32, 0), "build too big", "build")
    eq(E.login_proof(GUARD, XTEA, "tester", 31, 93).hex(),
       "27cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2", "proof")
    eq(E.login_request(GUARD, XTEA, "tester", 31, 93).hex(),
       "040043504b315d0027cc0e978dc9462b331165e5c585da7056e294682fa9f90fe7a30e30074b94f2", "request")
    w = E.wrap(GUARD, XTEA, "tester", 93, bytes(range(0xA0, 0xAC)), KP)
    eq(w.hex(), "a0a1a2a3a4a5a6a7a8a9aaabb9b5786e537e8edf844a583dec46c8144815eee8fee2c5f91c34b30161551b29278120b43b9a1"
                "46f02142ad92eb07ac3", "wrapped")
    eq(E.unwrap(GUARD, XTEA, "tester", 93, w), KP, "unwrap")
    for args in (("tester", 94), ("Tester", 93)):
        try:
            E.unwrap(GUARD, XTEA, args[0], args[1], w)
            FAILS.append("unwrap %r: no error" % (args,))
        except Exception:
            pass


def test_round_trip_and_refusals():
    """format 1 (O827): still written with --format 1 and read"""
    eq(E.decrypt_bytes(KP, E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID, version=1)), PLAIN, "round trip")
    for n in (1, 4095, 4096, 4097, 3 * 4096):
        data = os.urandom(n)
        enc = E.encrypt_bytes(KP, 5, data, chunk=4096, version=1)
        eq(len(enc), E.encrypted_size(n, 4096), "size of %d" % n)
        eq(E.decrypt_bytes(KP, enc), data, "round trip of %d" % n)
        eq(E.read_chunk_range(enc, KP, max(0, n - 10), 30), data[max(0, n - 10):], "tail read of %d" % n)
    # two files of one key never share a file key: the random file ids differ
    a = E.encrypt_bytes(KP, 5, PLAIN, chunk=4096, version=1)
    b = E.encrypt_bytes(KP, 5, PLAIN, chunk=4096, version=1)
    eq(a[24:40] != b[24:40] and a[64:] != b[64:], True, "two files of one key differ")
    enc = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID, version=1)
    raises(lambda: E.decrypt_bytes(bytes(32), enc), "wrong key", "wrong pair key")
    flipped = bytearray(enc)
    flipped[64 + 4096 + 16 + 3] ^= 1
    raises(lambda: E.decrypt_bytes(KP, bytes(flipped)), "flipped chunk", "chunk 1")
    raises(lambda: E.decrypt_bytes(KP, enc[:-1]), "cut file", "size")
    raises(lambda: E.decrypt_bytes(KP, enc + b"\0"), "padded file", "size")
    swapped = enc[:64] + enc[64 + 4112:64 + 2 * 4112] + enc[64:64 + 4112] + enc[64 + 2 * 4112:]
    raises(lambda: E.decrypt_bytes(KP, swapped), "swapped chunks", "authenticate")
    hdr = bytearray(enc)
    hdr[5] = 1  # the test-key flag is in every chunk's additional data
    raises(lambda: E.decrypt_bytes(KP, bytes(hdr)), "header flag changed", "authenticate")
    raises(lambda: E.decrypt_bytes(KP, b"PLAIN" + enc[5:]), "no magic", "magic")
    raises(lambda: E.encrypt_bytes(KP, 0, PLAIN), "pair 0", "pair")
    raises(lambda: E.encrypt_bytes(KP, 5, PLAIN, chunk=5000), "chunk", "power of two")
    raises(lambda: E.encrypt_bytes(KP, 5, b""), "empty", "empty")
    raises(lambda: E.encrypt_bytes(b"short", 5, PLAIN), "short key", "32 bytes")


def v2_plain():
    """the plaintext of the format 2 vector (O961), the same bytes as chaospairkey_test.cpp section 9: a pattern chunk
    and a sparse sprite-like chunk (both deflated) and a 300-byte LCG tail (stored raw)"""
    a = bytes((i * 7 + 3) & 0xFF for i in range(4096))
    b = bytes(((i // 5) & 0xFF) if i % 5 == 0 else 0 for i in range(4096))
    x, c = 961, bytearray()
    for _ in range(300):
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        c.append(x >> 24)
    return a + b + bytes(c)


# encrypt_pair.py encrypt --format 2 of v2_plain() (KP, pair 93, chunk 4096, file id FID, release id build 30 run 7):
# the same hex as chaospairkey_test.cpp section 9, which decrypts it with the engine's Reader
V2_VECTOR = (
    "43485052020000005d000000001000002c21000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8feb44a1ca905c4d"
    "070000001e0000003b010080dd0100802c01000083a9d5e521fd176d5fd9b859f1ab9e757cdae8cbd8dc87892e1f96aa1ba19aa29b093ea4"
    "2f06cdd450e270de3463d2d0a9e0cf05945ebe937b87ee4b7c80621974137abe56007b9dad564a9d93be26b7963c8fdfb62b4fb6bba55241"
    "00ff2aa178f76587a2698bf3f24bdd1eb909753995c445989e113a3ef5a71f4f74fca6eb31c0e20d88bf24a682d6efe136cfccdc5c060f06"
    "ae16dca4e00b68be66271dd930f94e035f735551626eb8fc5d2f0defd4efd0f1d56839b6257ea71dfc6b3901da64c776cb08a423f3548282"
    "a0504bc83c41f3868a73a9a182fbfa6b1dfa7d80016a96be126ecf9033f66e380e168eda5af2f92dd08d9e98c13b2db4ae243a0df962c9de"
    "1c7a4210c255cead9053c5cc832b13c74c1a8c59d5e6099d30211d5bd7cfe487a4aa13a9b0d92ab8eeba4a1d22effc170092d32346ff8bb8"
    "7f84c05d4b93ab7a8e0cf9ff3a8a3f762ca585ea4ffe7a1ac4f31087ebdfa07288e811f4915303c8d4223f88698c6d6dbcc842306fe32b26"
    "4919aaf5838ad504b394d95279d1af383003ac689bf7376b790d52e1e4c290ad3ef14e86c8b63c80221dc2769b6dc87234c4fdb369052e7d"
    "8b0b69dc613c88375f26ec6297b2dc139f45f0ab112b2d930957c8af03a4a75a9356b5824af3157b2551d6948ff8ea6baf647678bd83cb15"
    "f60df8343f8b180186baddae6996fa833bf2ffc62ac2ec910b56b8b065b4e7c76ccf28b37aefee5bf23064e732b0538332d636b90ed1f354"
    "f8174c922cb2bfb62ead6e88fb1f0caa9bfea7e36ad68542c2a4b955379df574b00de5a53f166839fc1cc00619eb14156ea5e0512da4c3e0"
    "99cf953dc1bef5dfdd35c60574820352bb0f3d8ca33a9f46b031d363d6edbeb08bc21c9b56c240d874df67ab1b5d060d224917b14380c6cc"
    "2a4c3a391d519bc0e21befc22197b24937b21f7eb0531b07585a251b50be11dd61f9d2972223802fc03184fad8c40a2866b9202782b24577"
    "047740eefb1c897e874079efb7b82dafc26979407df0d68d501359677aa0b1460c0112c52fad5ce283933c664facdf13b71247f8c80989d5"
    "1c6773a3e85203b24d63cf81696013dcb02e489ffc5a6a6049dd775f4d41b9962e821bae3f2d74e50dfaad6fe896be91546119b1b15f9217"
    "30161cadb5ae436a1cf554c8fee5fe13ad22a525103175cf308a5bf52a55402fa45d0c2a10a7d9222ce97e7e35ecb3c5c0038b26b2051bf7"
    "a939479e19f413e84e0225f374f9e567a7b4a8a7c6adade0455d6acf3e84f1d7dec950702f9a4680f9dc7c6724d0ac4289a82dad6b560672"
    "1d3887dc1dc0592a0a081fa05f4c751e329b37b3d36acacc6be836e117914a124ea4413030b7b38b14dc51ea3fee361705028a511d180374"
    "057d6dc6efd1965897d593838f3efce59338e7321d53b7b8f8d8e6afa2f15b52d204557d4b1f41d6f3f8f78fe3e54f674fdcd3d3c61fb5da"
    "570fa49c1f0243e365ddc8258d78e01a770c7cb99efcfa7efb5c616bea4293d2aec9837aee46326da2413386cf6ec9d0210e050203ad1446"
    "6c749481c57ec3884d1aa11efe0f53024f73c5d48e1bd2f6eb12904aea26034ce20254c011e9bb46410bfec25958a4b0d8f48119eea34fc6")


def test_format2():
    """O961 (client base patch 0248): zlib chunks under the same AES-GCM, a chunk table authenticated by its own tag"""
    plain = v2_plain()
    vec = bytes.fromhex(V2_VECTOR)
    eq(len(vec), 1232, "v2 vector size")
    eq(hashlib.sha256(plain).hexdigest(), "7bfbc34b3312bfe621633607776ffdb79caeb66c74a023581e7aa14820aa3b4e", "v2 plain")
    eq(E.decrypt_bytes(KP, vec), plain, "the v2 vector decrypts")
    r = E.bytes_reader(vec, KP)
    eq(list(r.entries), [0x8000013B, 0x800001DD, 0x12C], "v2 table: two deflated chunks, a raw tail")
    eq(r.h["version"], 2, "v2 header version")
    eq(r.h["release_id"], E.release_id(30, 7), "v2 keeps the release id (O828)")
    import io
    eq(E.stored_file_size(io.BytesIO(vec)), len(vec), "v2 size from the table, no key")
    # the encrypt side: the same bytes when this zlib deflates the chunks as the one that made the vector
    made = E.encrypt_bytes(KP, 93, plain, chunk=4096, file_id=FID, rel_id=E.release_id(30, 7))
    lengths = [len(zlib.compress(plain[i:i + 4096], E.ZLIB_LEVEL)) for i in (0, 4096)]
    if lengths == [0x13B, 0x1DD]:
        eq(made, vec, "encrypt --format 2 writes the vector")
    else:
        testskip.skip("zlib", "the byte compare of the vector (zlib %s deflates its chunks to %r bytes)" % (
            zlib.ZLIB_RUNTIME_VERSION, lengths))
    eq(made[:64], vec[:64], "v2 header")
    eq(E.decrypt_bytes(KP, made), plain, "v2 round trip")
    # round trips over sizes and content, random reads; smaller than format 1 for sprite-like data
    rnd = random.Random(961)
    for n in (1, 100, 4095, 4096, 4097, 3 * 4096 + 5):
        for kind in ("random", "zeros", "mixed"):
            if kind == "random":
                data = rnd.randbytes(n)
            elif kind == "zeros":
                data = bytes(n)
            else:
                data = bytes(rnd.randrange(4) * 60 if rnd.random() < 0.2 else 0 for _ in range(n))
            enc = E.encrypt_bytes(KP, 5, data, chunk=4096)
            eq(E.decrypt_bytes(KP, enc), data, "v2 round trip %s %d" % (kind, n))
            eq(len(enc) <= E.max_encrypted_size(n, 4096), True, "v2 size bound %s %d" % (kind, n))
            if kind == "zeros" and n >= 4096:
                eq(len(enc) < E.encrypted_size(n, 4096) // 4, True, "v2 zeros shrink (%d)" % len(enc))
            for _ in range(20):
                off = rnd.randrange(n)
                k = rnd.randrange(1, 9000)
                eq(E.read_chunk_range(enc, KP, off, k), data[off:off + k], "v2 range %s %d [%d +%d)" % (kind, n, off, k))
    # refusals: a wrong key; a changed byte of a chunk, of the table, of its tag; a changed length (table and tag fixed
    # up would need the key); a deflated flag flipped; a cut or padded file; two chunks swapped
    raises(lambda: E.decrypt_bytes(bytes(32), vec), "v2 wrong key", "wrong pair key")
    body = 64 + 12 + 16

    def flip(at, bit=1):
        b = bytearray(vec)
        b[at] ^= bit
        return bytes(b)
    raises(lambda: E.decrypt_bytes(KP, flip(body + 5)), "v2 chunk byte", "chunk 0")
    raises(lambda: E.decrypt_bytes(KP, flip(body + 0x13B + 16 + 3)), "v2 chunk 1 byte", "chunk 1")
    raises(lambda: E.decrypt_bytes(KP, flip(64)), "v2 table length", "table")
    raises(lambda: E.decrypt_bytes(KP, flip(64 + 3, 0x80)), "v2 deflated flag", "table")
    raises(lambda: E.decrypt_bytes(KP, flip(64 + 12 + 2)), "v2 table tag", "table")
    raises(lambda: E.decrypt_bytes(KP, flip(60)), "v2 release id", "table")
    raises(lambda: E.decrypt_bytes(KP, vec[:-1]), "v2 cut", "size")
    raises(lambda: E.decrypt_bytes(KP, vec + b"\0"), "v2 padded", "size")
    raises(lambda: E.decrypt_bytes(KP, vec[:80]), "v2 cut in the table", "size")
    # a length moved from one entry to the next keeps the total size: the table tag still refuses it
    t = bytearray(vec)
    struct.pack_into("<II", t, 64, 0x8000013C, 0x800001DC)
    raises(lambda: E.decrypt_bytes(KP, bytes(t)), "v2 lengths moved", "table")
    # the bad entries the reader refuses even under a good tag (made here with the key, as a forger with it could)
    aes = AESGCM(E.hkdf_sha256(KP, FID, E.INFO_CHUNK, E.KEY_LEN))
    for entries, what in (([0x8000013B, 0x800001DD, 0x12D], "raw length off"),
                          ([0x80001000, 0x800001DD, 0x12C], "deflated as long as raw"),
                          ([0x80000000, 0x800001DD, 0x12C], "deflated of 0 bytes")):
        table = struct.pack("<3I", *entries)
        forged = vec[:64] + table + E.table_tag(aes, vec[:64], table) + vec[body:]
        raises(lambda: E.decrypt_bytes(KP, forged), "v2 " + what, "entry")
    # a chunk that claims deflate but does not inflate to its length, with a good tag (a forger with the key)
    bad = zlib.compress(bytes(100))
    entries = [len(bad) | E.ENTRY_DEFLATED]
    one = E.make_header(KP, 93, 4096, 200, FID, version=2)
    table = struct.pack("<I", entries[0])
    forged = one + table + E.table_tag(aes, one, table) + aes.encrypt(E.chunk_nonce(0), bad,
                                                                      E.chunk_aad(one, 0, True, entries[0]))
    raises(lambda: E.decrypt_bytes(KP, forged), "v2 inflates short", "inflate")
    # swapped chunks of one length: each chunk's nonce and additional data name its index
    same = bytes(4096) * 2
    enc = E.encrypt_bytes(KP, 5, same, chunk=4096)
    rr = E.bytes_reader(enc, KP)
    a0, a1 = rr.offsets
    ln = rr.entries[0] & E.ENTRY_LEN_MASK
    swapped = enc[:a0] + enc[a1:a1 + ln + 16] + enc[a0:a0 + ln + 16]
    raises(lambda: E.decrypt_bytes(KP, swapped), "v2 swapped chunks", "authenticate")
    # format 1 still read; a version 3 header refused
    v1 = E.encrypt_bytes(KP, 93, plain, chunk=4096, file_id=FID, version=1)
    eq(E.decrypt_bytes(KP, v1), plain, "v1 still read")
    raises(lambda: E.parse_header(vec[:4] + b"\x03" + vec[5:]), "version 3", "version")
    raises(lambda: E.encrypt_bytes(KP, 5, plain, version=3), "write version 3", "version")


def rec(seed, n):
    body = bytes((seed * 7 + i) & 0xFF for i in range(n))
    return b"\xff\x00\xff" + struct.pack("<H", len(body)) + body


def write_spr(path, count):
    table, body = [], bytearray()
    base = 8 + 4 * count
    for i in range(count):
        table.append(base + len(body))
        body += rec(i, 20 + i % 13)
    with open(path, "wb") as f:
        f.write(struct.pack("<II", 0x57BBD603, count) + struct.pack("<%dI" % count, *table) + body)


def run_cli(*args, env=None):
    return subprocess.run([sys.executable, "-I", os.path.join(HERE, "encrypt_pair.py")] + list(args),
                          capture_output=True, text=True, env=env)


def test_dir_and_cli():
    with tempfile.TemporaryDirectory() as tmp:
        key_file = os.path.join(tmp, "pair.key")
        r = run_cli("keygen", key_file)
        eq(r.returncode, 0, "keygen")
        eq(stat.S_IMODE(os.stat(key_file).st_mode), 0o600, "keygen mode")
        key_hex = open(key_file).read().strip()
        eq(len(key_hex), 64, "keygen length")
        eq(key_hex in r.stdout + r.stderr, False, "keygen never prints the key")
        eq(E.fingerprint(bytes.fromhex(key_hex)) in r.stdout, True, "keygen prints the fingerprint")
        eq(run_cli("keygen", key_file).returncode, 1, "keygen never overwrites")

        src = os.path.join(tmp, "src")
        things = os.path.join(tmp, "things")
        os.makedirs(src)
        write_spr(os.path.join(src, "Tibia.spr"), 70)
        SS.split(os.path.join(src, "Tibia.spr"), things, per_shard=16, quiet=True)
        dat = bytes((i * 13) & 0xFF for i in range(70000))
        open(os.path.join(things, "Tibia.dat"), "wb").write(dat)
        open(os.path.join(things, "Tibia.otfi"), "w").write("DatSpr\n  transparency: true\n")
        plain = {n: open(os.path.join(things, n), "rb").read() for n in os.listdir(things)}

        r = run_cli("encrypt-dir", things, "--pair", "93", "--key-file", key_file, "--chunk", "4096")
        eq(r.returncode, 0, "encrypt-dir: " + r.stderr)
        eq(key_hex in r.stdout + r.stderr, False, "encrypt-dir never prints the key")
        key = bytes.fromhex(key_hex)
        shards = [n for n in plain if n.endswith(".spr")]
        eq(len(shards), 5, "five shards")
        for n in shards + ["Tibia.dat"]:
            data = open(os.path.join(things, n), "rb").read()
            eq(data[:4], b"CHPR", n + " encrypted")
            eq(E.parse_header(data)["pair"], 93, n + " pair")
            eq(E.decrypt_bytes(key, data), plain[n], n + " decrypts to the plain file")
        eq(open(os.path.join(things, "Tibia.otfi"), "rb").read(), plain["Tibia.otfi"], "otfi stays plain")
        # the index now names the encrypted sizes and hashes: the updater's check passes, the signature line stays
        idx = SS.check(things, quiet=True)
        eq(idx["signature"], 0x57BBD603, "index signature")
        eq(idx["shards"][0][3], os.path.getsize(os.path.join(things, idx["shards"][0][2])), "index size")
        # a second run changes nothing (idempotent); another pair number is refused
        before = {n: open(os.path.join(things, n), "rb").read() for n in os.listdir(things)}
        r = run_cli("encrypt-dir", things, "--pair", "93", "--key-file", key_file)
        eq(r.returncode, 0, "second encrypt-dir")
        eq({n: open(os.path.join(things, n), "rb").read() for n in os.listdir(things)}, before, "idempotent")
        r = run_cli("encrypt-dir", things, "--pair", "94", "--key-file", key_file)
        eq(r.returncode, 1, "another pair refused")
        # verify, decrypt, info and the key from the environment
        env = dict(os.environ, PAIR_TEST_KEY=key_hex)
        shard0 = os.path.join(things, shards[0])
        out = os.path.join(tmp, "plain0")
        eq(run_cli("decrypt", shard0, out, "--key-env", "PAIR_TEST_KEY", env=env).returncode, 0, "decrypt")
        eq(open(out, "rb").read(), plain[shards[0]], "decrypt output")
        eq(run_cli("verify", shard0, out, "--key-file", key_file).returncode, 0, "verify")
        open(out, "ab").write(b"x")
        eq(run_cli("verify", shard0, out, "--key-file", key_file).returncode, 1, "verify a different file")
        r = run_cli("info", os.path.join(things, "Tibia.dat"))
        eq("pair 93" in r.stdout and "size ok" in r.stdout, True, "info: " + r.stdout)
        r = run_cli("fingerprint", "--key-file", key_file)
        eq(r.stdout.strip(), E.fingerprint(key), "fingerprint")
        eq(run_cli("decrypt", shard0, out, "--key-env", "NO_SUCH_VAR_O827").returncode, 1, "empty env refused")
        bad = os.path.join(tmp, "bad.key")
        open(bad, "w").write("zz" * 32)
        eq(run_cli("fingerprint", "--key-file", bad).returncode, 1, "bad key refused")
        # a folder with no dat is refused before anything is written
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        open(os.path.join(empty, "Tibia.spr"), "wb").write(b"x" * 100)
        eq(run_cli("encrypt-dir", empty, "--pair", "93", "--key-file", key_file).returncode, 1, "no dat")
        eq(open(os.path.join(empty, "Tibia.spr"), "rb").read(), b"x" * 100, "no dat: nothing written")
        # --release-id on the command line (O828), read back by info and by pair_watermark.py
        one = os.path.join(tmp, "one.bin")
        open(one, "wb").write(PLAIN)
        r = run_cli("encrypt", one, one + ".enc", "--pair", "93", "--key-file", key_file, "--release-id", "0x1e00000007")
        eq(r.returncode, 0, "encrypt --release-id: " + r.stderr)
        eq("release id 128849018887" in run_cli("info", one + ".enc").stdout, True, "info shows the release id")
        # O961: format 2 by default (info names it and the stored share), --format 1 still writes the O827 file
        r = run_cli("info", one + ".enc")
        eq("format 2" in r.stdout and "size ok" in r.stdout and "stored" in r.stdout, True, "info of format 2: " + r.stdout)
        r = run_cli("encrypt", one, one + ".v1", "--pair", "93", "--key-file", key_file, "--format", "1")
        eq(r.returncode == 0 and os.path.getsize(one + ".v1") == E.encrypted_size(len(PLAIN), E.DEFAULT_CHUNK), True,
           "encrypt --format 1: " + r.stderr)
        eq("format 1" in run_cli("info", one + ".v1").stdout, True, "info of format 1")
        eq(E.decrypt_bytes(key, open(one + ".v1", "rb").read()), PLAIN, "format 1 file decrypts")
        eq(os.path.getsize(one + ".enc") < os.path.getsize(one + ".v1") // 4, True, "format 2 is smaller on this plain")
        r = run_cli("encrypt", one, one + ".v3", "--pair", "93", "--key-file", key_file, "--format", "3")
        eq(r.returncode != 0, True, "--format 3 refused")
        wm = subprocess.run([sys.executable, "-I", os.path.join(HERE, "pair_watermark.py"), "read", "--file",
                             one + ".enc"], capture_output=True, text=True)
        eq("build 30, run 7" in wm.stdout and "WRONG" not in wm.stdout, True, "pair_watermark reads format 2: " + wm.stdout)
        eq(run_cli("selftest").returncode, 0, "selftest")


def main():
    test_vectors()
    test_round_trip_and_refusals()
    test_format2()
    test_dir_and_cli()
    if FAILS:
        print("\n".join(FAILS))
        print("encrypt_pair: %d failure(s)" % len(FAILS))
        return 1
    print("encrypt_pair: all tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
