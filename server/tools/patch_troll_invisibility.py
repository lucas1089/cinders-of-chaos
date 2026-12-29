#!/usr/bin/env python3
"""The Troll Legionnaire stays invisible 4 seconds instead of 20 (O1291, idempotent). install_all.py step `trollinvisibility`.

usage: python3 -I patch_troll_invisibility.py DATA_DIR [--check] [--dry-run]

Owner, 2026-12-29 (translated): "Troll Legionnaire: I approve reducing the invisibility from 20 to 4 seconds before the beta". The
monster is one of the base server, so its file is not in this repository. Under DATA_DIR/monster, the XML file of the monster
`Troll Legionnaire` holds

    <defense name="invisible" interval="2000" chance="18" duration="20000">

and this step changes only the duration to 4000. The interval, the chance and every other line stay; no other monster file changes.
A second run changes nothing. No file of the monster, a file without that tag, a tag twice, or another interval, chance or
duration stops the step (exit 1) and writes nothing.

--check    changes nothing, exit 1 when a run would change a file or the text is not the expected one
--dry-run  changes nothing, prints what a run would change
Test: patch_troll_invisibility_test.py.
"""
import os
import re
import sys

NAME = 'Troll Legionnaire'
INTERVAL, CHANCE = '2000', '18'
OLD, NEW = '20000', '4000'

_COMMENT = re.compile(r'<!--.*?-->', re.S)
_NAME = re.compile(r'<monster\s[^>]*?\bname\s*=\s*"([^"]*)"')
_DEFENSE = re.compile(r'<defense\s[^>]*?>')
_ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')


def blank_comments(text):
    """the text with its XML comments as spaces, every offset kept"""
    return _COMMENT.sub(lambda m: ' ' * len(m.group(0)), text)


def patch(text):
    """(new text, error): the text with the invisibility of 4 s, the same text when it has it already; error is None or why not"""
    clean = blank_comments(text)
    tags = [(m, dict(_ATTR.findall(m.group(0)))) for m in _DEFENSE.finditer(clean)]
    tags = [(m, a) for m, a in tags if a.get('name') == 'invisible']
    if len(tags) != 1:
        return text, 'expected one <defense name="invisible">, found %d' % len(tags)
    m, attrs = tags[0]
    if attrs.get('interval') != INTERVAL or attrs.get('chance') != CHANCE or attrs.get('duration') not in (OLD, NEW):
        return text, 'expected interval="%s" chance="%s" duration="%s" (or "%s" once patched), found %s' % (
            INTERVAL, CHANCE, OLD, NEW, m.group(0))
    if attrs['duration'] == NEW:
        return text, None
    d = re.compile(r'\sduration\s*=\s*"(\d+)"').search(clean, m.start(), m.end())
    return text[:d.start(1)] + NEW + text[d.end(1):], None


def find(data):
    """the XML files under DATA_DIR/monster that define the monster"""
    out = []
    for folder, dirs, names in os.walk(os.path.join(data, 'monster')):
        dirs.sort()
        for n in sorted(names):
            if n.endswith('.xml'):
                p = os.path.join(folder, n)
                m = _NAME.search(blank_comments(read(p)))
                if m and m.group(1) == NAME:
                    out.append(p)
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
    paths = find(args[0])
    if not paths:
        print('ERROR troll invisibility: no XML file of the monster "%s" under %s' % (NAME, os.path.join(args[0], 'monster')))
        return 1
    writes, bad = [], False
    for path in paths:
        rel = os.path.relpath(path, args[0]).replace(os.sep, '/')
        text = read(path)
        new, error = patch(text)
        if error:
            print('ERROR troll invisibility: %s: %s' % (rel, error))
            bad = True
        elif new != text:
            writes.append((path, rel, new))
    if bad:
        return 1
    for path, rel, new in writes:
        if check:
            print('not up to date (troll invisibility):', rel)
        elif dry:
            print('would change %s: invisible duration %s -> %s' % (rel, OLD, NEW))
        else:
            write(path, new)
            print('changed %s: invisible duration %s -> %s' % (rel, OLD, NEW))
    if not writes:
        print('troll invisibility: already %s ms' % NEW)
    return 1 if (check and writes) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
