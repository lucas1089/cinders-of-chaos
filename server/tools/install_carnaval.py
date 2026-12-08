#!/usr/bin/env python3
"""Install the base server parts of the Ember Carnival (O923; server/data/scripts/chaos/carnaval*.lua; README "Ember Carnival (O923)").

usage: python3 -I install_carnaval.py DATA_DIR [--dry-run]

The NPC names come from server/data/scripts/chaos/carnaval_config.lua (`momo = {name = ...}`, `parade = {... npc = ...}`), the
file the Lua side uses.

1. data/npc: King Momo's XML and the Ember Reveler's (server/data/npc/<name>.xml) and the scripts they name
   (server/data/npc/scripts/); only new or different files are written. carnaval.lua places King Momo beside a temple and
   walks the revelers' parade only while the carnival is open (its window, or a gamemaster's /carnaval on).

The revscripts come with the files step. Idempotent: a second run changes nothing. The copy is install_realmwar.py's.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_realmwar as RW  # noqa: E402  (npc_files, copy_npc)

SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'carnaval_config.lua')


def npc_names(path=CONFIG):
    text = open(path, encoding='utf-8').read()
    momo = re.search(r'\bC\.momo\s*=\s*\{[^}]*?\bname\s*=\s*"([^"]+)"', text, re.S)
    rev = re.search(r'\bC\.parade\s*=\s*\{[^}]*?\bnpc\s*=\s*"([^"]+)"', text, re.S)
    if not momo or not rev:
        raise SystemExit('carnaval_config.lua: no momo name or parade npc')
    return [momo.group(1), rev.group(1)]


def main(argv):
    dry = '--dry-run' in argv
    bad = [a for a in argv if a.startswith('--') and a != '--dry-run']
    args = [a for a in argv if not a.startswith('--')]
    if bad or len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    if not os.path.isdir(os.path.join(data_dir, 'npc')):
        print('%s: no npc folder (is this a server data folder?)' % data_dir)
        return 1
    for name in npc_names():
        for note in RW.copy_npc(data_dir, name, dry):
            print(note)
    if dry:
        print('dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
