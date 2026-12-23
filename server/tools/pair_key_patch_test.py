#!/usr/bin/env python3
"""Guard for engine src-patch 0098 and client base patch 0223: the sprite pair key (O827).

The login server sends the pair key Kp of the client's sprite pair, wrapped for one login, to a client that asked with a
proof made with the client guard key (server/README.md "Sprite key on the server (O827)"). This test reads both patches
and checks that
  * 0098 is the only server patch of its number and touches the files it names; it removes only the two lines of the
    getCharacterList signature and the async call it widens (and the capture list of that call),
  * login opcode 0xC7 goes out before the session key (0x28) and the character list (0x64), and only after the client
    guard gate and the authenticator token,
  * the XTEA bytes for the proof are taken before setXTEAKey moves the key,
  * pairKeyDir defaults to /etc/chaos/pair_keys,
  * the client (0223) and the server (0098) name the same opcode, marker, labels and sizes,
  * no key and no key file is in either patch (no 64 hex digit run outside the test vectors' tools),
  * the server patch applies with patch -p1 --fuzz=0 to a tree rebuilt from its own context (SRC_TREE=DIR: a dry run
    on a real source tree with 0001-0097 applied).
The maths itself: server/tools/chaospairkey_server_test.cpp and client/tools/chaospairkey_test.cpp (cut from the patches
by ci.yml), client/tools/encrypt_pair_test.py.
Run: python3 -I server/tools/pair_key_patch_test.py (standard library; the apply step needs the patch tool)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PATCHES = os.path.join(ROOT, 'server', 'src-patches')
CLIENT = os.path.join(ROOT, 'client', 'base-patches', '0223-server-held-pair-key.patch')
NAME = '0098-sprite-pair-key.patch'
FILES = ['src/clientguard.h', 'src/clientguard.cpp', 'src/configmanager.h', 'src/configmanager.cpp',
         'src/protocollogin.h', 'src/protocollogin.cpp', 'src/chaospairkey.h']
SHARED = ['"CPK1"', 'chaos-pair-proof/v1', 'chaos-pair-wrap/v1', 'chaos-pair-fingerprint/v1']


def hunks(text):
    """{file: [(old lines, new lines)]} from a unified diff"""
    out, cur, old, new = {}, None, None, None
    for line in text.splitlines():
        if line.startswith('+++ b/'):
            cur = line[6:].split()[0]
            out[cur] = []
            old = new = None
        elif line.startswith('@@'):
            old, new = [], []
            out[cur].append((old, new))
        elif old is not None and cur and not line.startswith('--- ') and not line.startswith('diff ') \
                and not line.startswith('new file'):
            if line.startswith('-'):
                old.append(line[1:])
            elif line.startswith('+'):
                new.append(line[1:])
            elif line.startswith(' ') or line == '':
                old.append(line[1:])
                new.append(line[1:])
    return out


def new_text(h, name):
    return '\n'.join(l for _, new in h.get(name, []) for l in new)


def main():
    failures = []

    def check(cond, label):
        if not cond:
            failures.append(label)
            print('FAIL ' + label)

    mine = [n for n in sorted(os.listdir(PATCHES)) if n.startswith('0098-')]
    check(mine == [NAME], 'one patch 0098: %s' % mine)
    if mine != [NAME]:
        return 1
    text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
    files = [l[6:].split()[0] for l in text.splitlines() if l.startswith('+++ b/')]
    check(files == FILES, 'files: %s' % files)
    removed = [l[1:].strip() for l in text.splitlines() if l.startswith('-') and not l.startswith('---')]
    check(len(removed) == 4 and all('getCharacterList' in l or 'thisPtr' in l for l in removed),
          'only the signature and the async call change: %s' % removed)
    h = hunks(text)
    login = new_text(h, 'src/protocollogin.cpp')
    full = text
    i_c7 = full.find('output->addByte(ChaosPairKey::LOGIN_OPCODE)')
    # the MOTD (0x14) comes before the session key (0x28) and the character list in getCharacterList
    i_motd = full.find('g_config.getString(ConfigManager::MOTD)')
    i_tok = full.find('output->addByte(0x0C);')
    check(i_c7 > 0 and i_motd > i_c7, '0xC7 before the MOTD, the session key and the character list')
    check(i_tok < 0 or i_tok < i_c7, '0xC7 after the authenticator token')
    check('guardReason.empty() && ClientGuard::isOfficialClientId(clientId)' in login, 'the guard gate decides')
    check(login.find('ChaosPairKey::xteaBytes') < login.find('setXTEAKey(std::move(key))'),
          'the XTEA bytes are taken before the key is moved')
    check('getGlobalString(L, "pairKeyDir", "/etc/chaos/pair_keys")' in new_text(h, 'src/configmanager.cpp'),
          'pairKeyDir default')
    header = new_text(h, 'src/chaospairkey.h')
    check('LOGIN_OPCODE = 0xC7' in header and 'WRAPPED_LEN = NONCE_LEN + KEY_LEN + TAG_LEN' in header,
          'opcode and sizes in the server header')

    client = open(CLIENT, encoding='utf-8').read()
    for word in SHARED:
        check(word in header and word in client, 'client and server share %s' % word)
    check('LoginServerChaosPairKey = 0xC7' in client and 'LOGIN_OPCODE = 0xC7' in client, 'the client reads 0xC7')
    check('ChaosPairWrappedLen = 60' in client and 'WRAPPED_LEN = NONCE_LEN + KEY_LEN + TAG_LEN' in client,
          'the client reads 60 bytes')
    for name, body in (('0098', text), ('0223', client)):
        added = '\n'.join(l for l in body.splitlines() if l.startswith('+'))
        check(not re.search(r'(?i)\b[0-9a-f]{64}\b', added), '%s: no 64 hex digit key' % name)
        check('BEGIN' not in added or 'PRIVATE KEY' not in added, '%s: no private key' % name)

    # apply with --fuzz=0 to a tree rebuilt from the patch's own context
    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as tmp:
            src_tree = testskip.given('SRC_TREE', 'the run on the real server tree')
            if src_tree:
                r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-d', src_tree],
                                   input=text, capture_output=True, text=True)
                check(r.returncode == 0, 'dry run on SRC_TREE: ' + r.stdout + r.stderr)
            for name, hs in h.items():
                if name == 'src/chaospairkey.h':
                    continue
                path = os.path.join(tmp, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                parts = []
                for k, (old, _) in enumerate(hs):
                    parts.append('\n'.join(old))
                    parts.append('\n'.join('// filler %d.%d' % (k, j) for j in range(8)))
                with open(path, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(parts) + '\n')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp], input=text, capture_output=True, text=True)
            check(r.returncode == 0, 'applies to its own context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                got = open(os.path.join(tmp, 'src', 'chaospairkey.h'), encoding='utf-8').read()
                check(got.rstrip('\n') == header.rstrip('\n'), 'the new header is written whole')

    if failures:
        print('pair_key_patch: %d failure(s)' % len(failures))
        return 1
    print('pair_key_patch: all checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main())
