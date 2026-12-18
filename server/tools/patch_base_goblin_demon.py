#!/usr/bin/env python3
"""The base quest copy "Demon (Goblin)" becomes its own type, "Goblin Demon" (O1048, owner 2026-12-18; server/README.md
"Monster loot audit (O1046)").

usage: python3 -I patch_base_goblin_demon.py DATA_DIR [--dry-run]

The base registers data/monster/monsters/demon_(goblin).xml as "Demon (Goblin)", but the file calls the monster "Demon"
(50 health, 25 experience). MonsterType:name() is that shown name, so every system keyed on the type name (bounty, bestiary,
achievements, pace, loot by level) took its 34 spawns for the level 137 Demon. The step renames it in three places:

1. data/monster/monsters.xml: the registration "Demon (Goblin)" (found by its file) becomes "Goblin Demon";
2. the monster file it points to: name "Demon" -> "Goblin Demon", nameDescription "a demon" -> "a goblin demon";
3. the spawn files (data/world/**/*.xml) and raids (data/raids/**/*.xml): <monster name="Demon (Goblin)"> -> "Goblin Demon".
   A Lua file of the base that names "Demon (Goblin)" in a string is a WARNING (none in the audited base; ours are left out).

Nothing else in the file changes (stats, loot, look). The look follows the Demon's: patch_base_looks.py gives "Goblin Demon"
the picks.csv row of "Demon" (KEEPS_LOOK_OF). A file named neither "Demon" nor "Goblin Demon", or a "Goblin Demon" already
registered for another file, is reported (WARNING) and left alone. A base without the file changes nothing.

Run it right after `monsternames` and before every step that reads monster names (install_all.py step `goblindemon`).
Idempotent: a second run finds nothing to rename. --dry-run writes nothing.
"""
import os
import re
import sys

OLD_REGISTERED = 'Demon (Goblin)'
OLD_SHOWN = 'Demon'
NEW = 'Goblin Demon'
OLD_DESCRIPTION = 'a demon'
NEW_DESCRIPTION = 'a goblin demon'
KEEPS_LOOK_OF = {NEW: OLD_SHOWN}  # read by patch_base_looks.py: the renamed type keeps the look row of its old shown name
NAME_DIRS = ('world', 'raids')
OWN_LUA = (os.path.join('scripts', 'chaos'), os.path.join('monster', 'lua', 'chaos'))  # ours: the repository carries the new name


def read(path):
    with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)


def registration(name):
    return re.compile(r'(<monster\s+name\s*=\s*")(%s)("\s+file\s*=\s*"([^"]+)")' % re.escape(name), re.I)


def patch_registry(text):
    """-> (new text, monster file of the type or None, notes, warnings)"""
    old = list(registration(OLD_REGISTERED).finditer(text))
    new = list(registration(NEW).finditer(text))
    if not old and not new:
        return text, None, ['monsters.xml: no "%s" registered (nothing to rename)' % OLD_REGISTERED], []
    if len(old) + len(new) > 1:
        return text, None, [], ['monsters.xml: "%s" or "%s" registered %d times (%s); left alone'
                                % (OLD_REGISTERED, NEW, len(old) + len(new), ', '.join(m.group(4) for m in old + new))]
    if new:
        return text, new[0].group(4), ['monsters.xml: "%s" registered' % NEW], []
    m = old[0]
    return (text[:m.start(2)] + NEW + text[m.end(2):], m.group(4),
            ['monsters.xml: "%s" registered as "%s"' % (OLD_REGISTERED, NEW)], [])


ROOT = re.compile(r'<monster\b[^>]*>')
NAME_ATTR = re.compile(r'(\bname\s*=\s*")([^"]*)(")')
DESC_ATTR = re.compile(r'(\bnameDescription\s*=\s*")([^"]*)(")')


def patch_monster_file(text):
    """-> (new text, notes, warnings): the root tag's name and nameDescription"""
    root = ROOT.search(text)
    name = root and NAME_ATTR.search(root.group(0))
    if not name:
        return text, [], ['monster file: no <monster name="..."> root tag; left alone']
    shown = name.group(2)
    if shown.lower() not in (OLD_SHOWN.lower(), NEW.lower()):
        return text, [], ['monster file: named "%s", not "%s" or "%s"; left alone' % (shown, OLD_SHOWN, NEW)]
    tag = NAME_ATTR.sub(lambda m: m.group(1) + NEW + m.group(3), root.group(0), count=1)
    desc = DESC_ATTR.search(tag)
    if desc and desc.group(2).lower() == OLD_DESCRIPTION:
        tag = tag[:desc.start(2)] + NEW_DESCRIPTION + tag[desc.end(2):]
    if tag == root.group(0):
        return text, ['monster file: named "%s"' % NEW], []
    return text[:root.start()] + tag + text[root.end():], ['monster file: "%s" -> "%s"' % (shown, NEW)], []


SPAWN_NAME = re.compile(r'(<monster\s+name\s*=\s*")%s(")' % re.escape(OLD_REGISTERED), re.I)


def patch_names(text):
    """-> (new text, how many <monster name="Demon (Goblin)"> entries were renamed)"""
    return SPAWN_NAME.subn(lambda m: m.group(1) + NEW + m.group(2), text)


def name_files(data):
    for sub in NAME_DIRS:
        for dirpath, dirs, files in os.walk(os.path.join(data, sub)):
            dirs.sort()
            for f in sorted(files):
                if f.endswith('.xml') and not f.endswith('-house.xml'):
                    yield os.path.join(dirpath, f)


def run(data):
    """-> (notes, warnings, {path: new text})"""
    notes, warns, out = [], [], {}
    reg = os.path.join(data, 'monster', 'monsters.xml')
    if not os.path.isfile(reg):
        return ['not found: ' + reg], ['monsters.xml not found; nothing renamed'], out
    text = read(reg)
    new, rel, n, w = patch_registry(text)
    notes += n
    warns += w
    if rel is None:
        return notes, warns, out
    if new != text:
        out[reg] = new
    path = os.path.join(data, 'monster', *rel.replace('\\', '/').split('/'))
    if os.path.isfile(path):
        text = read(path)
        new, n, w = patch_monster_file(text)
        notes += [l.replace('monster file', rel, 1) for l in n]
        warns += [l.replace('monster file', rel, 1) for l in w]
        if new != text:
            out[path] = new
    else:
        warns.append('%s (registered as "%s") not found' % (rel, NEW))
    total = 0
    for p in name_files(data):
        text = read(p)
        if OLD_REGISTERED.lower() not in text.lower():
            continue
        new, k = patch_names(text)
        if k:
            out[p] = new
            total += k
            notes.append('%s: %d "%s" renamed' % (os.path.relpath(p, data).replace(os.sep, '/'), k, OLD_REGISTERED))
    if not total:
        notes.append('spawns and raids: no "%s" left' % OLD_REGISTERED)
    # a Lua script of the base naming the old registration (Game.createMonster("Demon (Goblin)"), a Lua raid) would get nil after the
    # rename: none in the audited base (2026-12-18); reported, not rewritten, so a person looks at it
    for dirpath, dirs, files in os.walk(data):
        rel = os.path.relpath(dirpath, data)
        if any(rel == o or rel.startswith(o + os.sep) for o in OWN_LUA):
            dirs[:] = []
            continue
        dirs.sort()
        for f in sorted(files):
            if f.endswith('.lua') and not (rel == 'lib' and f.startswith('chaos_')):
                q = os.path.join(dirpath, f)
                if re.search(r'["\']%s["\']' % re.escape(OLD_REGISTERED), read(q), re.I):
                    warns.append('%s names "%s": rename it by hand' % (os.path.relpath(q, data).replace(os.sep, '/'), OLD_REGISTERED))
    return notes, warns, out


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 2
    if not os.path.isdir(args[0]):
        print('not found:', args[0])
        return 1
    notes, warns, out = run(args[0])
    for line in notes:
        print(line)
    for line in warns:
        print('WARNING: ' + line)
    if dry:
        print('dry run: nothing written (%d file(s) would change)' % len(out))
        return 0
    for p, text in out.items():
        write(p, text)
    print('goblindemon: %d file(s) written' % len(out) if out else 'goblindemon: nothing to rename')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
