#!/usr/bin/env python3
"""Tests for client/tools/check_client_leaks.py and client/tools/pair_key_check.py on made-up folders (O1126)."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_client_leaks as L  # noqa: E402
import pair_key_check as K  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    if not ok:
        fails += 1
        print('FAIL', what)


def put(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)


KEY = '3c' * 31 + 'a7'
with tempfile.TemporaryDirectory() as tmp:
    good = os.path.join(tmp, 'good')
    put(good, 'chaos-client', b'\x7fELF' + bytes(500))
    put(good, 'modules/a/a.lua', b'local password = tr("Password")\n')
    put(good, 'data/things/1098/Tibia.dat', b'CHPR' + bytes(100))
    put(good, 'data/things/1098/Tibia.sprshards', b'index\n')
    put(good, 'empty.txt', b'')
    put(good, 'modules/corelib/config.lua', b'Config = {}\n')
    sec = L.needles(['K', 'NONE'], {'K': KEY})
    check(len(sec) == 3 and {n for n, _ in sec} == {'K'}, 'needles: text, upper case, raw bytes; an empty variable gives none')
    check(L.scan(good, sec, True) == ([], 6), 'a clean client: %s' % (L.scan(good, sec, True),))
    for i, (rel, data, word) in enumerate((
            ('chaos-client2', b'x' * 70 + bytes.fromhex(KEY) + b'y', 'the secret K'),
            ('modules/b.lua', ('k = "%s"' % KEY.upper()).encode(), 'the secret K'),
            ('data/x.txt', b'-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA1234\n', 'a private key block'),
            ('data/y.txt', b'ghp_' + b'a1' * 18, 'a GitHub token'),
            ('data/z.lua', b'mysqlPass = "hunter"\n', 'a database password'),
            ('config.lua', b'x = 1\n', L.NOT_CLIENT),
            ('data/config.lua', b'x = 1\n', L.NOT_CLIENT),
            ('modules/corelib/config.lua', b'mysqlPass = "hunter"\n', 'a database password'),
            ('.env.local', b'A=1\n', L.NOT_CLIENT),
            ('.git/HEAD', b'ref\n', L.NOT_CLIENT),
            ('data/things/1098/Tibia.000.spr', b'\x03\xd6\xbb\x57' + bytes(60), L.PLAIN))):
        bad = os.path.join(tmp, 'bad%d' % i)
        put(bad, rel, data)
        got, _ = L.scan(bad, sec, True)
        check(got == [(rel, word)], '%s: %s' % (rel, got))
    put(good, 'bad.lua', KEY.encode())
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'check_client_leaks.py'), good, '--secret-env', 'K',
                        '--secret-env', 'EMPTY_ONE'],
                       env=dict(os.environ, K=KEY), capture_output=True, text=True)
    check(r.returncode == 1 and 'note: EMPTY_ONE is empty' in r.stdout and 'bad.lua holds the secret K' in r.stdout and KEY not in r.stdout + r.stderr,
          'the command fails and never prints the value: ' + r.stdout + r.stderr)
    # the pair key check needs no third-party module; its rule against the real writer runs in publish_client_update_test.py
    things, keys = os.path.join(tmp, 'things'), os.path.join(tmp, 'keys')
    os.makedirs(keys)
    put(things, 'Tibia.dat', bytes(200))
    check(K.check(things, keys) == (0, 'none'), 'a plain pair')
    put(things, 'Tibia.000.spr', b'CHPR\x02\0\0\0' + (7).to_bytes(4, 'little') + bytes(60))
    check(K.check(things, keys) == (7, 'mixed'), 'plain and encrypted files in one package')

print('check_client_leaks_test: %d failures' % fails)
sys.exit(1 if fails else 0)
