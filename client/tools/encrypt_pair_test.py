#!/usr/bin/env python3
"""Tests of encrypt_pair.py (O827): the format vectors shared with client/tools/chaospairkey_test.cpp and the server's
server/tools/chaospairkey_server_test.cpp, round trips, refusals, encrypt-dir on a synthetic pair with sprite shards
(spr_shards.py check still passes), keygen. Throwaway keys only; nothing outside a temporary folder is written.

python3 -I client/tools/encrypt_pair_test.py
"""
import hashlib
import os
import stat
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "sprites"))
import encrypt_pair as E  # noqa: E402
import spr_shards as SS  # noqa: E402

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
    enc = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID)
    eq(len(enc), 10112, "size")
    eq(enc[:64].hex(), "43485052010000005d000000001000001027000000000000101112131415161718191a1b1c1d1e1f9845395b0700d9bc8f"
                       "eb44a1ca905c4d0000000000000000", "header")
    eq(hashlib.sha256(enc).hexdigest(), "2b0c794619cdbf57ef8aa50b9c0ffbbc0aeb72e52b72fa34b125c5164514b280", "file")
    eq(E.fingerprint(KP), "a758746919ebbced", "fingerprint")
    # O828: the release id in the header's last 8 bytes (build 30, run 7), the same hex as chaospairkey_test.cpp section 6
    marked = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID, rel_id=E.release_id(30, 7))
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
    eq(E.decrypt_bytes(KP, E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID)), PLAIN, "round trip")
    for n in (1, 4095, 4096, 4097, 3 * 4096):
        data = os.urandom(n)
        enc = E.encrypt_bytes(KP, 5, data, chunk=4096)
        eq(len(enc), E.encrypted_size(n, 4096), "size of %d" % n)
        eq(E.decrypt_bytes(KP, enc), data, "round trip of %d" % n)
        eq(E.read_chunk_range(enc, KP, max(0, n - 10), 30), data[max(0, n - 10):], "tail read of %d" % n)
    # two files of one key never share a file key: the random file ids differ
    a = E.encrypt_bytes(KP, 5, PLAIN, chunk=4096)
    b = E.encrypt_bytes(KP, 5, PLAIN, chunk=4096)
    eq(a[24:40] != b[24:40] and a[64:] != b[64:], True, "two files of one key differ")
    enc = E.encrypt_bytes(KP, 93, PLAIN, chunk=4096, file_id=FID)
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
        eq(run_cli("selftest").returncode, 0, "selftest")


def main():
    test_vectors()
    test_round_trip_and_refusals()
    test_dir_and_cli()
    if FAILS:
        print("\n".join(FAILS))
        print("encrypt_pair: %d failure(s)" % len(FAILS))
        return 1
    print("encrypt_pair: all tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
