#!/usr/bin/env python3
"""Guard for client base patch 0248: the sprite pair in zlib chunks, format version 2 of the pair file (O961,
client/BASE.md "0248").

Checks on the patch text:
  * it is the only patch numbered 0248 and touches exactly src/client/chaospairkey.h (of 0223 and 0227),
  * every hunk has right line counts and the same context before and after (at least 2 lines),
  * the constants of the header and client/tools/encrypt_pair.py agree (version 2, the entry bits, the zlib level, the
    table tag's nonce index), version 1 is still parsed, zlib.h is included and a chunk is inflated by uncompress2
    into its exact length only after its tag checked,
then applies it with patch -p1 --fuzz=0 twice: on the header cut out of 0223 with 0227 applied (the chain ci.yml
builds chaospairkey_test.cpp from), and on a tree rebuilt from its own context. With BASE_TREE=<client source root
with 0001-0247 applied> it also dry-runs the patch there.
Run: python3 -I client/tools/pair_chunks_patch_test.py (standard library and encrypt_pair.py)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'ci'))
import testskip  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHES = os.path.join(HERE, '..', 'base-patches')
NAME = '0248-pair-chunk-compression.patch'
TARGET = 'src/client/chaospairkey.h'
sys.path.insert(0, HERE)
import encrypt_pair as E  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


files = sorted(f for f in os.listdir(PATCHES) if f.endswith('.patch'))
check([f for f in files if f.startswith('0248-')] == [NAME], 'one patch numbered 0248')
text = open(os.path.join(PATCHES, NAME), encoding='utf-8').read()
touched = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(touched == [TARGET], 'files: %r' % touched)

added = '\n'.join(l[1:] for l in text.splitlines() if l.startswith('+') and not l.startswith('+++'))
removed = '\n'.join(l[1:] for l in text.splitlines() if l.startswith('-') and not l.startswith('---'))
check('constexpr uint8_t VERSION_2 = %d;' % E.VERSION in added and E.VERSION == 2, 'version 2 (the default of the tool)')
check('constexpr uint8_t VERSION = 1;' not in removed, 'version 1 kept')
check('constexpr uint32_t ENTRY_DEFLATED = 0x%08Xu;' % E.ENTRY_DEFLATED in added, 'deflated bit')
check('constexpr uint32_t ENTRY_LEN_MASK = 0x%08Xu;' % E.ENTRY_LEN_MASK in added, 'length mask')
check('constexpr int ZLIB_LEVEL = %d;' % E.ZLIB_LEVEL in added, 'zlib level')
check('constexpr uint64_t TABLE_NONCE_INDEX = UINT64_MAX;' in added and E.TABLE_NONCE_INDEX == (1 << 64) - 1,
      'table tag nonce index')
check('#include <zlib.h>' in added, 'zlib.h included')
check('(h[4] != VERSION && h[4] != VERSION_2)' in added, 'parseHeader takes versions 1 and 2')
check('m_header.version == VERSION && encryptedSize(' in added, 'version 1 keeps its size rule')
i_tag = added.find('ok = gcm(false, key.data(), chunkNonce(index),')
i_inflate = added.find('uncompress2(victim->data.data(), &outLen, m_packed.data(), &inLen)')
check(0 <= i_tag < i_inflate, 'a chunk is inflated after its tag checked')
check('z != Z_OK || outLen != len || inLen != stored' in added, 'inflated to its exact length, the whole stream read')
check('openTable(' in added and 'the chunk table does not authenticate' in added, 'the table tag is checked at open')
check('wipePacked();' in added, 'the compressed plaintext is wiped')
check('putU32(aad, entry);' in added, 'a chunk names its entry in its additional data')

for hunk in re.split(r'(?m)^(?=@@ )', text)[1:]:
    head = re.match(r'@@ -\d+,(\d+) \+\d+,(\d+) @@', hunk)
    lines = [l for l in hunk.splitlines()[1:] if l[:1] in (' ', '+', '-')]
    kinds = [l[:1] for l in lines]
    lead = 0
    while lead < len(kinds) and kinds[lead] == ' ':
        lead += 1
    trail = 0
    while trail < len(kinds) and kinds[len(kinds) - 1 - trail] == ' ':
        trail += 1
    check(lead == trail and lead >= 2, 'hunk %r: %d leading and %d trailing context lines' %
          (hunk.splitlines()[0], lead, trail))
    old = sum(1 for k in kinds if k in (' ', '-'))
    new = sum(1 for k in kinds if k in (' ', '+'))
    check(head and (old, new) == (int(head.group(1)), int(head.group(2))), 'hunk %r line counts' % hunk.splitlines()[0])


def cut_new_file(patch_name, path):
    """the added lines of a new file in a patch (as ci.yml's awk line does)"""
    out, on = [], False
    for line in open(os.path.join(PATCHES, patch_name), encoding='utf-8').read().splitlines():
        if line == '+++ b/' + path:
            on = True
            continue
        if on and (line.startswith('diff ') or line.startswith('--- ')):
            on = False
        if on and line.startswith('+'):
            out.append(line[1:])
    return '\n'.join(out) + '\n'


patch = testskip.which('patch')
if patch:
    tmp = tempfile.mkdtemp()
    try:
        # 1. the chain ci.yml builds: 0223's header, 0227, then this patch
        chain = os.path.join(tmp, 'chain')
        os.makedirs(os.path.join(chain, 'src', 'client'))
        with open(os.path.join(chain, *TARGET.split('/')), 'w', encoding='utf-8') as fh:
            fh.write(cut_new_file('0223-server-held-pair-key.patch', TARGET))
        for name in ('0227-pair-key-masked.patch', NAME):
            r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, name)], cwd=chain,
                               capture_output=True, text=True)
            check(r.returncode == 0, '%s applies with --fuzz=0 on the chain: %s' % (name, r.stdout + r.stderr))
        body = open(os.path.join(chain, *TARGET.split('/')), encoding='utf-8').read()
        check('inline bool encryptV2(' in body and 'bool openTable(' in body, 'applied on the chain')
        # 2. a tree rebuilt from the patch's own context
        own = os.path.join(tmp, 'own')
        out = []
        for n, hunk in enumerate(re.split(r'(?m)^(?=@@ )', text)[1:], 1):
            out.append('// filler before hunk %d' % n)
            out += [l[1:] for l in hunk.splitlines()[1:] if l[:1] in (' ', '-')]
            out.append('// filler after hunk %d' % n)
        os.makedirs(os.path.join(own, 'src', 'client'))
        with open(os.path.join(own, *TARGET.split('/')), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(out) + '\n')
        r = subprocess.run([patch, '-p1', '--fuzz=0', '-i', os.path.join(PATCHES, NAME)], cwd=own,
                           capture_output=True, text=True)
        check(r.returncode == 0, 'patch -p1 --fuzz=0 applies to a tree of its own context: ' + r.stdout + r.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
base = testskip.given('BASE_TREE', 'the dry run on the real client tree')
if base:
    r = subprocess.run(['patch', '-p1', '--fuzz=0', '--dry-run', '-i', os.path.join(PATCHES, NAME)], cwd=base,
                       capture_output=True, text=True)
    check(r.returncode == 0, 'patch --dry-run on BASE_TREE: ' + r.stdout + r.stderr)

if fails:
    print('%d failed' % fails)
    sys.exit(1)
print('pair chunks patch tests: ok')
