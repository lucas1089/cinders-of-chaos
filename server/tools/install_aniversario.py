#!/usr/bin/env python3
"""Install the base server parts of the Cinders Anniversary (O925; server/data/scripts/chaos/aniversario*.lua;
README "Cinders Anniversary (O925)").

usage: python3 -I install_aniversario.py DATA_DIR [--dry-run]

The Celebrant's name comes from server/data/scripts/chaos/aniversario_config.lua (`npc = {name = ...}`), the file the Lua
side uses.

1. data/npc: Celebrant Ilwen's XML (server/data/npc/<name>.xml) and the script it names (server/data/npc/scripts/); only
   new or different files are written. aniversario.lua places the Celebrant beside Cinderhold's temple only while the
   anniversary week is open; the script only asks the client to open the anniversary window.

The revscripts come with the files step. Idempotent: a second run changes nothing. The copy is install_realmwar.py's.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_realmwar as RW  # noqa: E402  (npc_files, copy_npc)

SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'aniversario_config.lua')


def npc_name(path=CONFIG):
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\bC\.npc\s*=\s*\{[^}]*?\bname\s*=\s*"([^"]+)"', text, re.S)
    if not m:
        raise SystemExit('aniversario_config.lua: no npc name')
    return m.group(1)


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
    for note in RW.copy_npc(data_dir, npc_name(), dry):
        print(note)
    if dry:
        print('dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
