#!/usr/bin/env python3
"""Does the pair key of this server open the sprite pair of a client package (O1126)? No third-party module: runs on the VPS.

  python3 -I client/tools/pair_key_check.py THINGS_DIR KEY_DIR
      THINGS_DIR  data/things/1098 of the client tree (Tibia.dat, Tibia.spr or its shards)
      KEY_DIR     the keys of the login server (/etc/chaos/pair_keys: one file a pair number, 64 hex digits or 32 bytes)

Prints one line and nothing secret:
  pair=0 key=none               a plain pair (exit 0)
  pair=N key=ok                 encrypted, and KEY_DIR/N opens every file (exit 0)
  pair=N key=missing            encrypted, no KEY_DIR/N (exit 3)
  pair=N key=unreadable         KEY_DIR/N is not a pair key (exit 3)
  pair=N key=different          KEY_DIR/N is another key: no player could open the game (exit 3)
  pair=N key=mixed              plain and encrypted files, or two pair numbers, in one package (exit 3)

The header of a pair file (client/tools/encrypt_pair.py) carries a key check made from the key and the file id, so the
answer needs no decryption and no key in the package. publish_client_update.sh asks this before it publishes.
"""
import hashlib
import hmac
import os
import re
import struct
import sys

HEADER_LEN = 64


def read_key(path):
    """32 bytes from a key file (64 hex digits or 32 raw bytes), None when it is not one."""
    with open(path, 'rb') as f:
        raw = f.read(201)
    if len(raw) == 32 and not re.fullmatch(rb'[0-9a-fA-F]{32}', raw):
        return raw
    text = raw.strip()
    return bytes.fromhex(text.decode('ascii')) if re.fullmatch(rb'[0-9a-fA-F]{64}', text) else None


def header(path):
    """(pair, file id, key check) of a pair file, None for a plain one."""
    with open(path, 'rb') as f:
        h = f.read(HEADER_LEN)
    if len(h) < HEADER_LEN or h[:4] != b'CHPR':
        return None
    return struct.unpack('<I', h[8:12])[0], h[24:40], h[40:56]


def check(things, keys):
    names = sorted(n for n in os.listdir(things) if n.lower().endswith(('.dat', '.spr')))
    if not any(n.lower().endswith('.dat') for n in names):
        raise ValueError('no .dat in ' + things)
    heads = [header(os.path.join(things, n)) for n in names]
    pairs = {h[0] for h in heads if h}
    if not pairs:
        return 0, 'none'
    pair = max(pairs)
    if len(pairs) > 1 or None in heads:
        return pair, 'mixed'
    path = os.path.join(keys, str(pair))
    if not os.path.isfile(path):
        return pair, 'missing'
    key = read_key(path)
    if key is None:
        return pair, 'unreadable'
    for _, file_id, want in heads:
        have = hmac.new(key, b'chaos-pair-check/v1' + file_id, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(have, want):
            return pair, 'different'
    return pair, 'ok'


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        pair, key = check(*argv)
    except (OSError, ValueError) as e:
        print('pair_key_check: %s' % e, file=sys.stderr)
        return 2
    print('pair=%d key=%s' % (pair, key))
    return 0 if key in ('none', 'ok') else 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
