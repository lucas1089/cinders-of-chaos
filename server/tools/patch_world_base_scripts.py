#!/usr/bin/env python3
"""Base scripts that need the base map, off while a generated world runs (O988; server/README.md "Base scripts on a generated world (O988)").

usage: python3 -I patch_world_base_scripts.py DATA_DIR --off | --on [--dry-run]

The live campaign world walk (O985, run 48904183289) logged base global events that read or change base map positions:
worldchanges/yasir.lua:84 (a nil tile at a base town, on every start; it also removes the grounds of a base area) and the
Wrath of the Emperor spy holes (spyHoles.lua:18, a nil tile every 5 s). On a generated world no base position exists.
The base raids spawn at base map positions too: "[Error] Raids: Cant place monster Mad Mage" (edron/mad_mage.xml, O1059).

  --off  every <globalevent> of DATA_DIR/globalevents/globalevents.xml whose script names a base map position (a literal
         Position(3xxxx, ...) or x = 3xxxx, x 30000-34999, the base map's range) is commented out with the marker
         <!-- chaosworldoff: <globalevent .../> -->; the server save, the boosted creatures and the other events that name
         no position stay. Every <raid> of DATA_DIR/raids/raids.xml whose raid file names a base map position (x, fromx,
         tox or centerx="3xxxx", or a raid script of DATA_DIR/raids/scripts/ with a position as above) gets the same
         marker: <!-- chaosworldoff: <raid .../> -->; a raid that names no base position stays
         The base script SPAWN_CHANCE (a kill has a 3-15% chance to raise a much stronger monster beside the corpse, whatever
         the zone's level: the Grey Widow out of a Giant Spider, 5%) loses the line that registers its login event, so no
         player gets its kill events: `-- chaosworldoff: loginSpawnChance:register()` (O1128)
  --on   every marked line is put back as it was (the base map is installed again)

A second run changes nothing. Base data is never edited by hand: install_all.py step worldscripts runs --off while the map is
a generated world (install_world.py's marker) and --on otherwise. Prints one line per event or raid it turns off. Line
endings and the file's own comments are kept. Exit 0, 1 on a missing globalevents.xml (a missing raids.xml or
spawn chance script is skipped), 2
on a usage error. Standard library only.
"""
import os
import re
import sys

MARK_RE = re.compile(r'<!-- chaosworldoff: (<(?:globalevent|raid)\s[^>]*?/?>) -->')
EVENT_RE = re.compile(r'<globalevent\s[^>]*?/?>')
RAID_RE = re.compile(r'<raid\s[^>]*?/?>')
COMMENT_RE = re.compile(r'<!--.*?-->', re.S)
# a base map position in a script: the base map lies at x 30000-34999 (the generated worlds start at 40000)
BASE_POS_RE = re.compile(r'Position\s*\(\s*3[0-4]\d{3}\b|\bx\s*=\s*3[0-4]\d{3}\b')
# a base map position in a raid file: <singlespawn x=>, <areaspawn fromx= tox= | centerx=>
RAID_POS_RE = re.compile(r'\s(?:x|fromx|tox|centerx)\s*=\s*"\s*3[0-4]\d{3}\s*"', re.I)
RAID_SCRIPT_RE = re.compile(r'<script\s[^>]*?\sscript\s*=\s*"([^"]+)"', re.I)

# the base chance spawns on a kill (O1128): the one line that gives them to a player at the login
SPAWN_CHANCE = os.path.join('scripts', 'customs', 'spawn_monsters_chance', 'spawn_monsters_chance.lua')
LUA_MARK_RE = re.compile(r'^([ \t]*)-- chaosworldoff: (loginSpawnChance:register\(\))', re.M)
LUA_LOGIN_RE = re.compile(r'^([ \t]*)(loginSpawnChance:register\(\))', re.M)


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


def raid_names_base_map(raid_dir, tag):
    """True when the raid's file (or a raid script it runs) names a base map position, outside XML comments"""
    f = attr(tag, 'file')
    if not f:
        return False
    path = os.path.join(raid_dir, f)
    if not os.path.isfile(path):
        return False
    text = COMMENT_RE.sub('', read(path))
    if RAID_POS_RE.search(text):
        return True
    for s in RAID_SCRIPT_RE.findall(text):
        spath = os.path.join(raid_dir, 'scripts', s)
        if os.path.isfile(spath) and BASE_POS_RE.search(read(spath)):
            return True
    return False


def turn_off(text, script_dir, tag_re=EVENT_RE, test=names_base_map):
    """(text, [event names turned off]); comments of the file are left as they are"""
    spans = [m.span() for m in COMMENT_RE.finditer(text)]
    out, names, last = [], [], 0
    for m in tag_re.finditer(text):
        if any(a <= m.start() < b for a, b in spans):
            continue
        tag = m.group(0)
        if not test(script_dir, tag):
            continue
        out.append(text[last:m.start()])
        out.append('<!-- chaosworldoff: %s -->' % tag)
        last = m.end()
        names.append(attr(tag, 'name') or attr(tag, 'script') or attr(tag, 'file'))
    out.append(text[last:])
    return ''.join(out), names


def turn_off_login(text):
    """(text, [names]): the login event of SPAWN_CHANCE no longer registers"""
    new, n = LUA_LOGIN_RE.subn(r'\1-- chaosworldoff: \2', text)
    return new, ['stronger monsters on a kill'] * n


def patch(path, off, dry, what, label, turn, back=restore):
    """one file: restore the marks, turn off again with --off; prints the summary line"""
    text = read(path)
    base = back(text)
    new, names = turn(base) if off else (base, [])
    for n in names:
        print('  off on the generated world: %s' % n)
    state = 'unchanged' if new == text else ('would change' if dry else 'written')
    if new != text and not dry:
        write(path, new)
    print('%s: %d base map %s(s) off (%s)' % (label, len(names), what, state))


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    flags = {a for a in argv if a.startswith('--')}
    if len(args) != 1 or len(flags & {'--off', '--on'}) != 1 or flags - {'--off', '--on', '--dry-run'}:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    data = args[0]
    off, dry = '--off' in flags, '--dry-run' in flags
    path = os.path.join(data, 'globalevents', 'globalevents.xml')
    if not os.path.isfile(path):
        print('%s: not found' % path)
        return 1
    scripts = os.path.join(data, 'globalevents', 'scripts')
    patch(path, off, dry, 'event', 'globalevents.xml', lambda t: turn_off(t, scripts))
    raid_dir = os.path.join(data, 'raids')
    rpath = os.path.join(raid_dir, 'raids.xml')
    if os.path.isfile(rpath):
        patch(rpath, off, dry, 'raid', 'raids.xml', lambda t: turn_off(t, raid_dir, RAID_RE, raid_names_base_map))
    else:
        print('raids.xml: not found (skipped)')
    spath = os.path.join(data, SPAWN_CHANCE)
    if os.path.isfile(spath):
        patch(spath, off, dry, 'kill spawn script', 'spawn_monsters_chance.lua', turn_off_login, lambda t: LUA_MARK_RE.sub(r'\1\2', t))
    else:
        print('spawn_monsters_chance.lua: not found (skipped)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
