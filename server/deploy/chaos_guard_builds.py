#!/usr/bin/env python3
"""The client builds the login server accepts: clientGuardBuilds of config.lua (server/README.md "Client guard").

  python3 -I server/deploy/chaos_guard_builds.py add CONFIG_LUA N

Puts build N into the list and keeps the older ones. Prints one word:
  added     N is in the list now; a copy CONFIG_LUA.before-guard-DATE was kept (the engine reads it at its next start)
  present   N was there already
  any       the list is empty: every build is accepted, nothing to add
  missing   no file, or no such line in it
Used by chaos-ctl.sh engine-build, chaos_kit_update.sh (before the server starts) and publish_client_update.sh (O1126).
"""
import re
import shutil
import sys
import time


def add(path, build):
    try:
        with open(path, encoding='latin-1', newline='') as f:
            text = f.read()
    except OSError:
        return 'missing'
    m = re.search(r'^([ \t]*clientGuardBuilds[ \t]*=[ \t]*)"([^"\r\n]*)"', text, re.M)
    if not m:
        return 'missing'
    builds = [x for x in re.split(r'[\s,;]+', m.group(2)) if x]
    if not builds:
        return 'any'
    if str(build) in builds:
        return 'present'
    shutil.copy2(path, path + '.before-guard-' + time.strftime('%Y%m%d-%H%M%S'))
    text = text[:m.start()] + m.group(1) + '"' + ', '.join(builds + [str(build)]) + '"' + text[m.end():]
    with open(path, 'w', encoding='latin-1', newline='') as f:   # in place: the owner and the mode of the file stay
        f.write(text)
    return 'added'


def main(argv):
    if len(argv) != 3 or argv[0] != 'add' or not re.fullmatch(r'[0-9]{1,5}', argv[2]) or not 1 <= int(argv[2]) <= 65535:
        print(__doc__, file=sys.stderr)
        return 2
    print(add(argv[1], int(argv[2])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
