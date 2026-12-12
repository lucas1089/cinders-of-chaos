#!/usr/bin/env python3
"""Base scripts that need the base map, off while a generated world runs (O988; server/README.md "Base scripts on a generated world (O988)").

usage: python3 -I patch_world_base_scripts.py DATA_DIR --off | --on [--dry-run]

The live campaign world walk (O985, run 48904183289) logged base global events that read or change base map positions:
worldchanges/yasir.lua:84 (a nil tile at a base town, on every start; it also removes the grounds of a base area) and the
Wrath of the Emperor spy holes (spyHoles.lua:18, a nil tile every 5 s). On a generated world no base position exists.

  --off  every <globalevent> of DATA_DIR/globalevents/globalevents.xml whose script names a base map position (a literal
         Position(3xxxx, ...) or x = 3xxxx, x 30000-34999, the base map's range) is commented out with the marker
         <!-- chaosworldoff: <globalevent .../> -->; the server save, the raids, the boosted creatures and the other events
         that name no position stay
  --on   every marked line is put back as it was (the base map is installed again)

A second run changes nothing. Base data is never edited by hand: install_all.py step worldscripts runs --off while the map is
a generated world (install_world.py's marker) and --on otherwise. Prints one line per event it turns off. Exit 0, 1 on a
missing file, 2 on a usage error. Standard library only.
"""
import os
import re
import sys

MARK_RE = re.compile(r'<!-- chaosworldoff: (<globalevent\s[^>]*?/?>) -->')
EVENT_RE = re.compile(r'<globalevent\s[^>]*?/?>')
COMMENT_RE = re.compile(r'<!--.*?-->', re.S)
# a base map position in a script: the base map lies at x 30000-34999 (the generated worlds start at 40000)
BASE_POS_RE = re.compile(r'Position\s*\(\s*3[0-4]\d{3}\b|\bx\s*=\s*3[0-4]\d{3}\b')


def read(path):
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.read()


def write(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)
    os.replace(tmp, path)


def attr(tag, name):
    m = re.search(r'\s%s="([^"]*)"' % name, tag)
    return m.group(1) if m else None


def restore(text):
    return MARK_RE.sub(lambda m: m.group(1), text)


def names_base_map(script_dir, tag):
    """True when the event's script file names a base map position"""
    s = attr(tag, 'script')
    if not s:
        return False
    path = os.path.join(script_dir, s)
    if not os.path.isfile(path):
        return False
    return bool(BASE_POS_RE.search(read(path)))


def turn_off(text, script_dir):
    """(text, [event names turned off]); comments of the file are left as they are"""
    spans = [m.span() for m in COMMENT_RE.finditer(text)]
    out, names, last = [], [], 0
    for m in EVENT_RE.finditer(text):
        if any(a <= m.start() < b for a, b in spans):
            continue
        tag = m.group(0)
        if not names_base_map(script_dir, tag):
            continue
        out.append(text[last:m.start()])
        out.append('<!-- chaosworldoff: %s -->' % tag)
        last = m.end()
        names.append(attr(tag, 'name') or attr(tag, 'script'))
    out.append(text[last:])
    return ''.join(out), names


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    flags = {a for a in argv if a.startswith('--')}
    if len(args) != 1 or len(flags & {'--off', '--on'}) != 1 or flags - {'--off', '--on', '--dry-run'}:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    data = args[0]
    path = os.path.join(data, 'globalevents', 'globalevents.xml')
    if not os.path.isfile(path):
        print('%s: not found' % path)
        return 1
    text = read(path)
    base = restore(text)
    if '--off' in flags:
        new, names = turn_off(base, os.path.join(data, 'globalevents', 'scripts'))
    else:
        new, names = base, []
    for n in names:
        print('  off on the generated world: %s' % n)
    state = 'unchanged' if new == text else ('would change' if '--dry-run' in flags else 'written')
    if new != text and '--dry-run' not in flags:
        write(path, new)
    print('globalevents.xml: %d base map event(s) off (%s)' % (len(names), state))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
