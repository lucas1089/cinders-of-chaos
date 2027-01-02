#!/usr/bin/env python3
"""Install the base server parts of the mini-event arena (O1349; server/data/scripts/chaos/miniarena.lua; README "Scheduled mini-events
(O829)").

usage: python3 -I install_miniarena.py DATA_DIR [--dry-run]

data/npc: the chaser's XML (server/data/npc/<name>.xml, the name is `arena.chaser` of minievents_config.lua, the file the Lua side uses)
and the script it names; only new or different files are written. miniarena.lua creates the chasers only while a Soot Swarm runs.
Idempotent: a second run changes nothing. The copy is install_realmwar.py's.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_realmwar as RW  # noqa: E402  (npc_files, copy_npc)

CONFIG = os.path.join(os.path.dirname(HERE), 'data', 'scripts', 'chaos', 'minievents_config.lua')


def npc_name(path=CONFIG):
    m = re.search(r'\bchaser\s*=\s*"([^"]+)"', open(path, encoding='utf-8').read())
    if not m:
        raise SystemExit('minievents_config.lua: no arena chaser')
    return m.group(1)


def main(argv):
    dry = '--dry-run' in argv
    bad = [a for a in argv if a.startswith('--') and a != '--dry-run']
    args = [a for a in argv if not a.startswith('--')]
    if bad or len(args) != 1:
        print(__doc__)
        return 1
    if not os.path.isdir(os.path.join(args[0], 'npc')):
        print('%s: no npc folder (is this a server data folder?)' % args[0])
        return 1
    for note in RW.copy_npc(args[0], npc_name(), dry):
        print(note)
    if dry:
        print('dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
