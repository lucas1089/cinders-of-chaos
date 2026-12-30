#!/usr/bin/env python3
"""The player and global storage keys of the Chaos scripts, 7100000 to 7127999, one owner a key (O1312; server/README.md "Storage keys").

storage_blocks.json is the list: [first, last, owner, [files that may use its keys]]. The check reads the code, not the tables: a key or a
"N - M" range written in a script (server/data, engine patches, server tools, SQL, website) must lie in one block that names that file. A new
system that takes a taken block fails here, and so does a script that uses another system's key without a word: name the file in the block when
it is meant. The rows of the README table must be the same blocks (one row may hold several whole blocks).
Not seen: a key a script works out (base + n) past the end of its block.

  storage_blocks.py [REPO]            check; one line a fault, exit 1
  storage_blocks.py --free N [REPO]   the first free blocks of N keys, on a round ten"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST, LAST = 7100000, 7127999
WIDE = {7100000, 7100999, 7127999}   # the ends of the whole span (and of its first thousand), named where all Chaos keys are meant
KEY = r'(?<![\d.])(71[0-2]\d{4})(?!\d)'
RANGE = re.compile(KEY + r'\s*(?:-|\.\.|to|through|AND)\s*' + KEY)
PLACES = ('server/data', 'server/src-patches', 'server/sql', 'server/tools', 'website')
SELF = ('server/tools/storage_blocks.py', 'server/tools/storage_blocks.json')
COMMENT = {'.lua': '--', '.sql': '--', '.py': '#', '.patch': '#', '.php': '//', '.xml': None, '.json': None}


def load(path=os.path.join(HERE, 'storage_blocks.json')):
    with open(path, encoding='utf-8') as f:
        return [tuple(b) for b in json.load(f)['blocks']]


def uses(name, text):
    """[(line, first, last)]: every key in the code and every range, in comments too"""
    out, mark = [], COMMENT[os.path.splitext(name)[1]]
    for n, line in enumerate(text.splitlines(), 1):
        if '71' not in line:
            continue
        spans = [(int(m[1]), int(m[2])) for m in RANGE.finditer(line)]
        code = line.split(mark)[0] if mark else line
        for a, b in spans + [(int(k), int(k)) for k in re.findall(KEY, code)]:
            if not {a, b} <= WIDE and FIRST <= a <= b <= LAST:
                out.append((n, a, b))
    return out


def readme_rows(text):
    part = text.split('\n### Storage keys\n', 1)[1].split('\n### ', 1)[0]
    rows = [re.match(r'\| *(\d{7})(?: *- *(\d{7}))? *\|', line) for line in part.splitlines()]
    return [(int(m[1]), int(m[2] or m[1])) for m in rows if m]


def faults(blocks, files, readme):
    """files: {path from the repository's root: text}"""
    out, blocks = [], sorted(blocks)
    for a, b in zip(blocks, blocks[1:]):
        if b[0] <= a[1]:
            out.append('blocks cross: %d - %d (%s) and %d - %d (%s)' % (a[:3] + b[:3]))
    out += ['not a block: %d - %d (%s)' % b[:3] for b in blocks if not FIRST <= b[0] <= b[1] <= LAST]
    used = set()
    for name in sorted(files):
        for n, a, b in uses(name, files[name]):
            what = '%s:%d: %s' % (name, n, a if a == b else '%d - %d' % (a, b))
            own = [k for k in blocks if k[0] <= a and b <= k[1]]
            hit = [k for k in blocks if a <= k[1] and k[0] <= b]
            if own and name in own[0][3]:
                used.add((own[0][0], name))
            elif own:
                out.append('%s belongs to %s (%d - %d)' % (what, own[0][2], own[0][0], own[0][1]))
            elif not hit:
                out.append('%s is in no block of storage_blocks.json' % what)
            elif not all(name in k[3] for k in hit) or a < hit[0][0] or b > hit[-1][1]:
                out.append('%s crosses %s' % (what, ', '.join('%s (%d - %d)' % (k[2], k[0], k[1]) for k in hit)))
    out += ['%s (%d - %d) names %s, which uses none of its keys' % (b[2], b[0], b[1], f) for b in blocks for f in b[3] if (b[0], f) not in used]
    rows = readme_rows(readme)
    for a, b in rows:
        inside = [k for k in blocks if a <= k[1] and k[0] <= b]
        if not inside:
            out.append('README row %d - %d: no such block' % (a, b))
        out += ['README row %d - %d cuts the block %d - %d (%s)' % ((a, b) + k[:3]) for k in inside if (k[0] < a or k[1] > b) and not any(
            r[0] <= k[0] and k[1] <= r[1] for r in rows)]
    out += ['no README row holds %d - %d (%s)' % k[:3] for k in blocks if not any(a <= k[0] and k[1] <= b for a, b in rows)]
    wide = [r for r in rows if r != (7100000, 7100999)]   # the row of chaos_constants.lua holds the smaller ones of its thousand
    out += ['README rows cross: %d - %d and %d - %d' % (a + b) for i, a in enumerate(wide) for b in wide[i + 1:] if a[0] <= b[1] and b[0] <= a[1]]
    return out


def free(blocks, size):
    taken, out, at = sorted((b[0], b[1]) for b in blocks), [], 7101000
    while at + size - 1 <= LAST and len(out) < 5:
        hit = [b for b in taken if at <= b[1] and b[0] <= at + size - 1]
        if not hit:
            out.append((at, at + size - 1))
        at = max([at + size] + [b[1] + 1 for b in hit])
        at += -at % 10
    return out


def tree(root):
    names = subprocess.run(['git', '-C', root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--'] + list(PLACES),
                           check=True, capture_output=True).stdout.decode().split('\0')
    out = {}
    for name in names:
        base = os.path.basename(name)
        if os.path.splitext(name)[1] in COMMENT and '_test.' not in base and '/tests/' not in name and name not in SELF and os.path.isfile(os.path.join(root, name)):
            with open(os.path.join(root, name), encoding='utf-8', errors='replace') as f:
                text = f.read()
            if re.search(KEY, text):
                out[name] = text
    return out


def main(argv):
    size = 0
    if argv[:1] == ['--free']:
        size, argv = int(argv[1]), argv[2:]
    root = argv[0] if argv else os.path.dirname(os.path.dirname(HERE))
    blocks = load(os.path.join(root, 'server/tools/storage_blocks.json'))
    if size:
        print('\n'.join('%d - %d' % r for r in free(blocks, size)))
        return 0
    with open(os.path.join(root, 'server/README.md'), encoding='utf-8') as f:
        bad = faults(blocks, tree(root), f.read())
    print('\n'.join(bad) if bad else 'storage_blocks: %d blocks, no crossing' % len(blocks))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
