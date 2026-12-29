#!/usr/bin/env python3
"""The Troll Legionnaire and the Chitterkin keep 2 tiles off instead of 4 (O1302, idempotent). install_all.py step
`act1targetdistance`.

usage: python3 -I patch_act1_targetdistance.py DATA_DIR [--check] [--dry-run]

Both are monsters of the base server (the Chitterkin under our name, after step `monsternames`), so their files are not in this
repository. Under DATA_DIR/monster, the XML file of each holds

    <flag targetdistance="4" />

and this step changes only that value to 2. Attacks, speed, health, loot and every other monster file stay. A second run changes
nothing. A monster with no file, a file without that flag, with the flag twice or with another value stops the step (exit 1) and
writes nothing in any file.

--check    changes nothing, exit 1 when a run would change a file or a text is not the expected one
--dry-run  changes nothing, prints what a run would change
Test: patch_act1_targetdistance_test.py.
"""
import os
import re
import sys

NAMES = ('Chitterkin', 'Troll Legionnaire')
OLD, NEW = '4', '2'

_COMMENT = re.compile(r'<!--.*?-->', re.S)
_NAME = re.compile(r'<monster\s[^>]*?\bname\s*=\s*"([^"]*)"')
_FLAG = re.compile(r'<flag\s+targetdistance\s*=\s*"([^"]*)"')


def blank_comments(text):
    """the text with its XML comments as spaces, every offset kept"""
    return _COMMENT.sub(lambda m: ' ' * len(m.group(0)), text)


def patch(text):
    """(new text, error): the text with targetdistance 2, the same text when it has it already; error is None or why not"""
    flags = list(_FLAG.finditer(blank_comments(text)))
    if len(flags) != 1:
        return text, 'expected one <flag targetdistance>, found %d' % len(flags)
    m = flags[0]
    if m.group(1) == NEW:
        return text, None
    if m.group(1) != OLD:
        return text, 'expected targetdistance="%s" (or "%s" once patched), found "%s"' % (OLD, NEW, m.group(1))
    return text[:m.start(1)] + NEW + text[m.end(1):], None


def find(data):
    """{monster name: [XML files under DATA_DIR/monster that define it]}"""
    out = {n: [] for n in NAMES}
    for folder, dirs, names in os.walk(os.path.join(data, 'monster')):
        dirs.sort()
        for n in sorted(names):
            if n.endswith('.xml'):
                p = os.path.join(folder, n)
                m = _NAME.search(blank_comments(read(p)))
                if m and m.group(1) in out:
                    out[m.group(1)].append(p)
    return out


def read(path):
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    check, dry = '--check' in argv, '--dry-run' in argv
    if len(args) != 1 or not os.path.isdir(os.path.join(args[0], 'monster')):
        print(__doc__)
        return 2
    writes, bad = [], False
    for name, paths in find(args[0]).items():
        if not paths:
            print('ERROR act1 targetdistance: no XML file of the monster "%s" under %s' % (name, os.path.join(args[0], 'monster')))
            bad = True
        for path in paths:
            rel = os.path.relpath(path, args[0]).replace(os.sep, '/')
            text = read(path)
            new, error = patch(text)
            if error:
                print('ERROR act1 targetdistance: %s: %s' % (rel, error))
                bad = True
            elif new != text:
                writes.append((path, rel, new))
    if bad:
        return 1
    for path, rel, new in writes:
        if check:
            print('not up to date (act1 targetdistance):', rel)
        elif dry:
            print('would change %s: targetdistance %s -> %s' % (rel, OLD, NEW))
        else:
            write(path, new)
            print('changed %s: targetdistance %s -> %s' % (rel, OLD, NEW))
    if not writes:
        print('act1 targetdistance: already %s' % NEW)
    return 1 if (check and writes) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
