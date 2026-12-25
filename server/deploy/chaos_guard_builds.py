#!/usr/bin/env python3
"""The client builds the login server accepts: clientGuardBuilds of config.lua (server/README.md "Client guard").

  python3 -I server/deploy/chaos_guard_builds.py add CONFIG_LUA N [N ...]
  python3 -I server/deploy/chaos_guard_builds.py in-use CONFIG_LUA MANIFEST

add puts build N (or several) into the list and keeps the older ones. Prints one word:
  added     N is in the list now; a copy CONFIG_LUA.before-guard-DATE was kept (the engine reads it at its next start)
  present   N was there already
  any       the list is empty: every build is accepted, nothing to add
  missing   no file, or no such line in it
in-use prints the builds players may have, numbers with a space between: those CONFIG_LUA accepts and those of the
published client update (min_package, and the package of its exe files, of MANIFEST: updates/live/manifest.json). A
rollback reads them before it puts the old config.lua back and adds them to it after: the client update stays published,
so a server without its build would refuse every player.
Used by chaos-ctl.sh engine-build, chaos_kit_update.sh (before the server starts), chaos_update.sh (rollback) and
publish_client_update.sh (O1126).
"""
import json
import re
import shutil
import sys
import time


def read_builds(path):
    """(text, the match of the line, the builds as words); (None, None, None) without the file or the line"""
    try:
        with open(path, encoding='latin-1', newline='') as f:
            text = f.read()
    except OSError:
        return None, None, None
    m = re.search(r'^([ \t]*clientGuardBuilds[ \t]*=[ \t]*)"([^"\r\n]*)"', text, re.M)
    if not m:
        return None, None, None
    return text, m, [x for x in re.split(r'[\s,;]+', m.group(2)) if x]


def add(path, *numbers):
    text, m, builds = read_builds(path)
    if builds is None:
        return 'missing'
    if not builds:
        return 'any'
    new = [str(n) for n in dict.fromkeys(numbers) if str(n) not in builds]
    if not new:
        return 'present'
    shutil.copy2(path, path + '.before-guard-' + time.strftime('%Y%m%d-%H%M%S'))
    text = text[:m.start()] + m.group(1) + '"' + ', '.join(builds + new) + '"' + text[m.end():]
    with open(path, 'w', encoding='latin-1', newline='') as f:   # in place: the owner and the mode of the file stay
        f.write(text)
    return 'added'


def in_use(path, manifest):
    found = [int(x) for x in read_builds(path)[2] or [] if re.fullmatch(r'[0-9]{1,5}', x)]
    try:
        with open(manifest, encoding='utf-8') as f:
            p = json.loads(json.load(f)['payload'])
        found += [p.get('min_package'), (p.get('native') or {}).get('package')]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass    # no client update published here
    return [n for n in dict.fromkeys(found) if isinstance(n, int) and 1 <= n <= 65535]


def main(argv):
    if len(argv) == 3 and argv[0] == 'in-use':
        print(' '.join(str(n) for n in in_use(argv[1], argv[2])))
        return 0
    if len(argv) < 3 or argv[0] != 'add' \
            or not all(re.fullmatch(r'[0-9]{1,5}', n) and 1 <= int(n) <= 65535 for n in argv[2:]):
        print(__doc__, file=sys.stderr)
        return 2
    print(add(argv[1], *[int(n) for n in argv[2:]]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
