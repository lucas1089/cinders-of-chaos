#!/usr/bin/env python3
"""Guard for client base patch 0272: a compressed sprite shard loads (O1126; client/BASE.md "0272").

The premise on the real writers: a shard of mostly blank sprites, encrypted by encrypt_pair.py (format 2), is smaller than its
own address table, and its plaintext is not. Then the patch text: files, symmetric context, the index check asks whether the
file is a pair file, the check of the plaintext (0223) stays the one of an encrypted shard, the player reads one sentence with
its pt-BR text. Applies with --fuzz=0 on its own context. The whole way, a real client on a real server: pair-key-live.yml.
Run: python3 -I client/tools/compressed_shards_patch_test.py"""
import os
import re
import struct
import subprocess
import sys
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, 'tools', 'ci')]
import encrypt_pair as E  # noqa: E402
import testskip  # noqa: E402

PATCHES = os.path.join(ROOT, 'client', 'base-patches')
NAME = '0272-compressed-shards.patch'
fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print('FAIL ' + what)


count = 16384
plain = struct.pack('<II', 0x57BBD603, count) + bytes(4 * count) + b'\xff\x00\xff\x00\x00'
enc = E.encrypt_bytes(bytes(range(32)), 123, plain)
check(len(enc) < 8 + 4 * count < len(plain), 'an encrypted blank shard is smaller than its table: %d' % len(enc))

check([f for f in sorted(os.listdir(PATCHES)) if f.startswith('0272-')] == [NAME], 'one patch numbered 0272')
with open(os.path.join(PATCHES, NAME), encoding='utf-8') as fh:
    text = fh.read()
files = re.findall(r'^\+\+\+ b/(\S+)', text, re.M)
check(files == ['src/client/spritemanager.cpp', 'modules/gamelib/protocollogin.lua'], 'files: %r' % files)
hunks = [[l for l in h.split('\n') if l[:1] in (' ', '+', '-') and not l.startswith(('---', '+++'))]
         for h in re.split(r'^@@ .*@@.*$', text, flags=re.M)[1:]]
check(len(hunks) == 2, 'two hunks: %d' % len(hunks))
for h in hunks:
    lead = next(i for i, l in enumerate(h) if l[0] != ' ')
    trail = next(i for i, l in enumerate(reversed(h)) if l[0] != ' ')
    check(lead == trail == 3, 'symmetric context %d / %d' % (lead, trail))
new = '\n'.join(l[1:] for l in hunks[0] if l[0] != '-')
check('if (shard.size < 8 + 4 * shard.count && chaospairglue::pairOf(shard.path, true) <= 0)' in new, 'only a plain shard is measured by its file')
check(new.index('(0xFFFFFFFFu - 8) / 4') < new.index('resolvePath') < new.index('pairOf('), 'the count first, the path before the question')
with open(os.path.join(PATCHES, '0223-server-held-pair-key.patch'), encoding='utf-8') as fh:
    check('+        if (static_cast<uint64>(8) + 4ull * shard.count > plainSize)' in fh.read(), 'an encrypted shard is measured by its plaintext')
line = next(l for l in hunks[1] if l.startswith('+') and 'signalcall' in l)
check('getLoadError' not in line, 'no loader text for the player')
with open(os.path.join(ROOT, 'client', 'overlay', 'modules', 'client_chaos_locale', 'pt_br.lua'), encoding='utf-8') as fh:
    check('["%s"]' % re.search(r"tr\('([^']+)'", line).group(1) in fh.read(), 'the sentence has its pt-BR')
if testskip.which('patch', part='the apply'):
    with tempfile.TemporaryDirectory() as tmp:
        for name, h in zip(files, hunks):
            os.makedirs(os.path.join(tmp, os.path.dirname(name)))
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(l[1:] for l in h if l[0] != '+') + '\n')
        r = subprocess.run(['patch', '-p1', '--fuzz=0', '-d', tmp, '-i', os.path.join(PATCHES, NAME)], capture_output=True, text=True)
        check(r.returncode == 0, 'applies: ' + r.stdout + r.stderr)

print('compressed_shards_patch_test: %d failures' % fails)
sys.exit(1 if fails else 0)
