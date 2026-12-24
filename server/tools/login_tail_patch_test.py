#!/usr/bin/env python3
"""Guard for engine src-patch 0109 and client base patch 0270: a game login whose credentials do not fit the RSA block (O1111).

server/README.md "Login with Google or Discord (O903)". Checks:
  * one patch of each number, the files they touch, every hunk with as many context lines before as after,
  * both carry the same chaoslogintail.h, byte for byte, and it passes server/tools/chaoslogintail_test.cpp, also under
    the sanitizers,
  * the server reads the tail only behind the marker and only inside the packet, before the session string is split; the
    client sends it only on protocol 1098 when the block has no room, right behind the block,
  * the account login keeps its client marker only when it fits, so a 32 letter name and a token do,
  * the one-time token of the website (marker and 64 hex digits) with the longest names stays under the size limit,
  * both apply with patch -p1 --fuzz=0 to a tree rebuilt from their own context (SRC_TREE=DIR: the real server source with
    the patch applied holds the header and the marker check).
Run: python3 -I server/tools/login_tail_patch_test.py (standard library; the apply step needs patch, the header g++)."""
import os
import re
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SERVER = ('server/src-patches', '0109-long-game-login.patch', 'src/protocolgame.cpp', 'src/chaoslogintail.h', 3)
CLIENT = ('client/base-patches', '0270-long-game-login.patch', 'src/client/protocolgamesend.cpp',
          'src/client/chaoslogintail.h', 3)
LOGIN = 'modules/gamelib/protocollogin.lua'  # the account login of the client, one hunk
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


def parse(text):
    """{file: [[lines of a hunk]]}"""
    out, cur, hunk = {}, None, None
    for line in text.split('\n'):
        if line.startswith('+++ '):
            cur, hunk = out.setdefault(line[4:].split('\t')[0][2:], []), None
        elif line.startswith('--- '):
            hunk = None
        elif line.startswith('@@'):
            hunk = []
            cur.append(hunk)
        elif hunk is not None and line[:1] in (' ', '+', '-'):
            hunk.append(line)
    return out


headers, added = [], []
for folder, name, source, header, count in (SERVER, CLIENT):
    path = os.path.join(ROOT, folder)
    check([f for f in sorted(os.listdir(path)) if f.startswith(name[:5])] == [name], 'one patch ' + name[:4])
    with open(os.path.join(path, name), encoding='utf-8') as fh:
        text = fh.read()
    files = parse(text)
    check(list(files) == [source, header] + ([LOGIN] if folder == CLIENT[0] else []), '%s touches %s' % (name, list(files)))
    check(len(files[source]) == count, '%s: %d hunks' % (name, len(files[source])))
    for hunk in files[source] + files.get(LOGIN, []):
        kinds = [l[0] for l in hunk]
        lead = next(i for i, k in enumerate(kinds) if k != ' ')
        trail = next(i for i, k in enumerate(reversed(kinds)) if k != ' ')
        check(lead == trail, '%s: symmetric hunk context (%d / %d)' % (name, lead, trail))
    headers.append('\n'.join(l[1:] for l in files[header][0]) + '\n')
    added.append('\n'.join(l[1:] for h in files[source] for l in h if l[0] != '-'))

    if testskip.which('patch'):
        with tempfile.TemporaryDirectory() as tmp:
            for file in [source] + [LOGIN] * (LOGIN in files):
                target = os.path.join(tmp, file)
                os.makedirs(os.path.dirname(target))
                parts = []
                for k, hunk in enumerate(files[file]):
                    parts += [l[1:] for l in hunk if l[0] != '+'] + ['// filler %d.%d' % (k, j) for j in range(8)]
                with open(target, 'w', encoding='utf-8') as fh:
                    fh.write('\n'.join(parts) + '\n')
            r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp], input=text, capture_output=True, text=True)
            check(r.returncode == 0, name + ' applies to its own context: ' + r.stdout + r.stderr)
            if r.returncode == 0:
                with open(os.path.join(tmp, header), encoding='utf-8') as fh:
                    check(fh.read() == headers[-1], name + ' writes the whole header')

# the account login: 0, the key, two strings with their size; then the 11 marker bytes only when they fit
login = [l for h in files[LOGIN] for l in h]
check(17 + 2 + 32 + 2 + len('chaos-sso1:') + 64 == 128, 'a 32 letter name and a token fill the block of the account login')
check(len(files[LOGIN]) == 1 and [l[1:].strip() for l in login if l[0] == '-'] == [l[1:].strip() for l in login if l[:7] == '+    ms'],
      'the account login: the marker lines only move under the condition')
check(any('g_crypt.rsaGetSize() - (msg:getMessageSize() - offset) >= 11 then' in l for l in login), 'the condition: 11 bytes free')

check(headers[0] == headers[1], 'the server and the client carry the same chaoslogintail.h')
server, client = added
order = [server.find(s) for s in ('std::string sessionKey = msg.getString();', 'ChaosLoginTail::announced(sessionKey)',
                                  'ChaosLoginTail::tailFits(chaosRsaEnd, msg.getLength(), tailSize)', 'disconnect();',
                                  'sessionKey = ChaosLoginTail::open(', 'explodeString(sessionKey')]
check(-1 not in order and order == sorted(order), 'the server: marker, bounds, open, then the split: %s' % order)
check(server.find('chaosTailKey = key;') < server.find('std::move(key)'), 'the key is copied before it is moved')
order = [client.find(s) for s in ('ChaosLoginTail::fitsBlock(', 'ChaosLoginTail::marker(', 'encryptLoginBlock(offset)',
                                  'msg->addRawString(ChaosLoginTail::seal(', 'GameSendIdentifiers')]
check(-1 not in order and order == sorted(order), 'the client: decide, marker, the block, then the tail: %s' % order)
check('getProtocolVersion() == 1098' in client and '!ChaosLoginTail::fitsBlock(' in client, 'only when the block has no room')

with open(os.path.join(ROOT, 'website', 'overlay', 'plugins', 'chaos', 'oauth_lib.php'), encoding='utf-8') as fh:
    lib = fh.read()
check("'chaos-sso1:'" in lib and 'bin2hex(random_bytes(32))' in lib, 'the website token: marker and 32 random bytes')
limit = int(re.search(r'MAX_PLAIN = (\d+);', headers[0]).group(1))
check(32 + 1 + len('chaos-sso1:') + 64 + 1 + 32 + 1 + 10 <= limit, 'the longest social login is under the limit')

if testskip.which('g++'):
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, 'chaoslogintail.h'), 'w', encoding='utf-8') as fh:
            fh.write(headers[0])
        for flags in ([], ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']):
            exe = os.path.join(tmp, 't')
            r = subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', *flags, '-I', tmp,
                                os.path.join(HERE, 'chaoslogintail_test.cpp'), '-o', exe], capture_output=True, text=True)
            check(r.returncode == 0, 'the header compiles %s: %s' % (flags, r.stderr[-2000:]))
            if r.returncode == 0:
                r = subprocess.run([exe], capture_output=True, text=True)
                check(r.returncode == 0, 'the header test %s: %s' % (flags, r.stdout + r.stderr))

tree = testskip.given('SRC_TREE', 'the check of the real server tree')
if tree:
    with open(os.path.join(tree, 'src', 'chaoslogintail.h'), encoding='utf-8') as fh:
        check(fh.read() == headers[0], 'SRC_TREE holds the header')
    with open(os.path.join(tree, 'src', 'protocolgame.cpp'), encoding='utf-8') as fh:
        check('ChaosLoginTail::announced(sessionKey)' in fh.read(), 'SRC_TREE reads the marker')

if fails:
    print('login_tail_patch: %d failure(s)' % fails)
    sys.exit(1)
print('login_tail_patch: all checks passed')
