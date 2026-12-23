#!/usr/bin/env python3
"""Install the NPCs made in the Forge (O1082; server/data/scripts/chaos/forge_npcs*.lua; README "Forge NPCs (O1082)").

usage: python3 -I install_forge_npcs.py DATA_DIR [--dry-run]

The NPCs come from server/data/scripts/chaos/forge_npcs_config.lua (key and name of each row), the same file the server reads.
data/npc gets each NPC's XML (server/data/npc/<name>.xml), its script npc/scripts/forge_<key>.lua and the shared dialogue
npc/scripts/forge_npc.lua; only new or different files are written. forge_npcs.lua places them at startup. An empty list
copies nothing. Idempotent: a second run changes nothing.
"""
import filecmp
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'forge_npcs_config.lua')
REPO_NPC = os.path.join(SERVER, 'data', 'npc')
SHARED = 'forge_npc.lua'


def read_npcs(path=CONFIG):
    """[(key, name)] of the rows of `npcs`, in file order"""
    with open(path, encoding='utf-8') as f:
        text = ''.join(line for line in f if not line.lstrip().startswith('--'))
    rows = re.findall(r'^\t\t\tkey = "([a-z0-9_]+)",\n\t\t\tname = "([^"]+)"', text, re.M)
    if len(rows) != len(re.findall(r'^\t\t\tnodes = ', text, re.M)):
        raise SystemExit('forge_npcs_config.lua: a row without its key and name first')
    return rows


def npc_files(npcs):
    """(source, path below npc/) of every NPC: its XML, its script, and the shared dialogue"""
    out = []
    for key, name in npcs:
        for rel in (name + '.xml', os.path.join('scripts', 'forge_%s.lua' % key)):
            src = os.path.join(REPO_NPC, rel)
            if not os.path.isfile(src):
                raise SystemExit('server/data/npc/%s is missing' % rel)
            out.append((src, rel))
    if out:
        out.append((os.path.join(REPO_NPC, 'scripts', SHARED), os.path.join('scripts', SHARED)))
    return out


def copy_npcs(data_dir, npcs, dry):
    notes = []
    for src, rel in npc_files(npcs):
        dst = os.path.join(data_dir, 'npc', rel)
        if os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False):
            notes.append('npc/%s: up to date' % rel)
            continue
        if not dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        notes.append('npc/%s: copied%s' % (rel, ' (dry run)' if dry else ''))
    return notes


def main():
    args = sys.argv[1:]
    dry = '--dry-run' in args
    args = [a for a in args if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    data_dir = args[0]
    if not os.path.isdir(os.path.join(data_dir, 'npc')):
        print('%s: no npc folder (is this a server data folder?)' % data_dir)
        return 1
    notes = copy_npcs(data_dir, read_npcs(), dry)
    print('\n'.join(notes) or 'no NPC of the Forge: nothing to copy')
    if dry:
        print('dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
