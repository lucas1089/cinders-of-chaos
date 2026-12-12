#!/usr/bin/env python3
"""The generated world of a server folder for tools/ci/unity_live_check.sh (UL_WORLD, O985; server/README.md "Whole-world walk of the
campaign map (O985)").

  python3 -I tools/ci/live_world.py facts SERVER_DIR

prints key=value lines of the world install_world.py put in SERVER_DIR (world, map, temple of the first city, counts of temples, zones,
acts, gates, cities). Exit 0 with the lines; 1 when no generated world is installed there (no data/world/chaos_world.json, or config.lua
runs another map: the install did not take the world); 2 on a wrong call. Standard library only.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'server', 'tools'))
import tester_worldwalk as TWW  # noqa: E402


def main(argv):
    if len(argv) != 2 or argv[0] != 'facts':
        print(__doc__.strip(), file=sys.stderr)
        return 2
    world = TWW.load_world(argv[1])
    if world is None:
        print('no generated world installed in %s (data/world/chaos_world.json naming the mapName of config.lua)' % argv[1], file=sys.stderr)
        return 1
    lines = TWW.facts(world)
    if not any(l.startswith('temple=') for l in lines):
        print('the world %s has no temple' % world['id'], file=sys.stderr)
        return 1
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
