#!/usr/bin/env python3
"""Test of storage_blocks.py (O1312): crossings of every shape, a stranger's key, ranges in comments, the README table, free blocks, and the
repository itself with the crossing that made the check (the NPC sales at 7103440 inside the tales of slots 90-109).
Run: python3 -I server/tools/storage_blocks_test.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storage_blocks as S  # noqa: E402

failures = []


def check(ok, what):
    if not ok:
        failures.append(what)
        print('FAIL ' + what)


def readme(*rows):
    return '# x\n### Storage keys\n\n| Range | Use |\n|---|---|\n' + ''.join('| %s | x |\n' % r for r in rows) + '\n### Next\n| 7101000 | not here |\n'


A, B = 'server/data/a.lua', 'server/data/b.lua'
BLOCKS = [(7101000, 7101009, 'one', [A]), (7101010, 7101019, 'two', [B])]
ROWS = readme('7101000 - 7101009', '7101010 - 7101019')
FILES = {A: 'x = {base = 7101000}\n', B: 'y = 7101012 -- 7101010 - 7101019 reserved\n'}


def run(blocks=BLOCKS, files=FILES, rows=ROWS):
    return S.faults(blocks, files, rows)


def said(out, text):
    return any(text in line for line in out)


check(run() == [], 'a clean list: %s' % run())
for first, last, what in ((7101005, 7101015, 'partial'), (7101002, 7101003, 'nested'), (7101000, 7101009, 'the same'), (7100990, 7101000, 'one key')):
    check(said(run(BLOCKS + [(first, last, 'three', [])]), 'blocks cross'), 'crossing: ' + what)
check(said(run(files=dict(FILES, **{B: FILES[B] + 'z = 7101003\n'})), 'b.lua:2: 7101003 belongs to one'), "a stranger's key")
check(run(files=dict(FILES, **{B: FILES[B] + '-- see 7101003\n'})) == [], 'one key named in a comment is no use')
check(said(run(files=dict(FILES, **{B: FILES[B] + '-- 7101003 - 7101006 reserved\n'})), 'belongs to one'), 'a range in a comment is')
check(said(run(files=dict(FILES, **{B: FILES[B] + 'q = "BETWEEN 7101005 AND 7101014"\n'})), 'crosses'), 'a range over two blocks')
check(said(run(files=dict(FILES, **{B: FILES[B] + 'z = 7101500\n'})), 'in no block'), 'a key nobody owns')
check(said(run(files={A: FILES[A], B: 'y = 1\n'}), 'uses none of its keys'), 'a file named for nothing')
check(said(run(rows=readme('7101000 - 7101009')), 'no README row holds 7101010'), 'a block without a row')
check(said(run(rows=readme('7101000 - 7101009', '7101010 - 7101015')), 'cuts the block'), 'a row that ends early')
check(said(run(rows=readme('7101000 - 7101009', '7101010 - 7101019', '7101300')), 'no such block'), 'a row without a block')
check(said(run(rows=readme('7101000 - 7101019', '7101010 - 7101019')), 'README rows cross'), 'two rows for the same keys')
check(S.free(BLOCKS, 20)[0] == (7101020, 7101039), 'the first free block')

root = os.path.dirname(os.path.dirname(HERE))
blocks, files = S.load(), S.tree(root)
with open(os.path.join(root, 'server', 'README.md'), encoding='utf-8') as f:
    text = f.read()
bad = S.faults(blocks, files, text)
check(bad == [], 'the repository:\n  ' + '\n  '.join(bad[:20]))
check(len(files) > 100 and 'server/data/scripts/chaos/tales_config.lua' in files, 'the scripts were read')
GOLD = 'server/data/lib/chaos_npc_gold.lua'
old = dict(files, **{GOLD: files[GOLD].replace('7104300', '7103440').replace('7104319', '7103459')})
check(said(S.faults(blocks, old, text), 'chaos_npc_gold.lua') and said(S.faults(blocks, old, text), 'belongs to tales, slots 90-109'), 'the old place of the NPC sales, code only')
moved = [(7103440, 7103459) + tuple(b[2:]) if b[0] == 7104300 else b for b in blocks]
check(said(S.faults(moved, old, text), 'blocks cross: 7103430 - 7103469 (tales, slots 90-109) and 7103440 - 7103459'), 'the old place, listed too')
print('storage_blocks_test: %d failure(s), %d blocks, %d files' % (len(failures), len(blocks), len(files)))
sys.exit(1 if failures else 0)
