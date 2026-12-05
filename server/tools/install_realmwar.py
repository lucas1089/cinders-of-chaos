#!/usr/bin/env python3
"""Install the base server parts of the Realm War (O864; server/data/scripts/chaos/realmwar*.lua; README "Realm War (O864)").

usage: python3 -I install_realmwar.py DATA_DIR [--dry-run]

The NPC's name comes from server/data/scripts/chaos/realmwar_config.lua (`npc = {name = ...}`), the file the Lua side uses.

1. data/npc: the Herald of the Frontier's XML (server/data/npc/<name>.xml) and the script it names
   (server/data/npc/scripts/); only new or different files are written. realmwar.lua places the Herald next to the temples
   at startup, and only while realmwar_config.lua says enabled = true; the script answers nothing while it is false.

The revscripts, the monster files and server/sql/chaos_realmwar.sql come with the files, monsters and sql steps. The
Frontier map is install_realm_frontier.py (step realmfrontier). Idempotent: a second run changes nothing.
"""
import filecmp
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
CONFIG = os.path.join(SERVER, 'data', 'scripts', 'chaos', 'realmwar_config.lua')
REPO_NPC = os.path.join(SERVER, 'data', 'npc')


def npc_name(path=CONFIG):
    text = open(path, encoding='utf-8').read()
    m = re.search(r'\bnpc\s*=\s*\{[^}]*?\bname\s*=\s*"([^"]+)"', text, re.S)
    if not m:
        raise SystemExit('realmwar_config.lua: no npc name')
    return m.group(1)


def npc_files(name, repo_npc=REPO_NPC):
    xml = os.path.join(repo_npc, name + '.xml')
    if not os.path.isfile(xml):
        raise SystemExit('server/data/npc/%s.xml is missing' % name)
    m = re.search(r'script="([^"]+)"', open(xml, encoding='utf-8').read())
    if not m:
        raise SystemExit('server/data/npc/%s.xml names no script' % name)
    script = os.path.join(repo_npc, 'scripts', m.group(1))
    if not os.path.isfile(script):
        raise SystemExit('server/data/npc/scripts/%s is missing' % m.group(1))
    return [(xml, name + '.xml'), (script, os.path.join('scripts', m.group(1)))]


def copy_npc(data_dir, name, dry, repo_npc=REPO_NPC):
    notes = []
    for src, rel in npc_files(name, repo_npc):
        dst = os.path.join(data_dir, 'npc', rel)
        if os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False):
            notes.append('npc/%s: up to date' % rel)
            continue
        if not dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        notes.append('npc/%s: copied%s' % (rel, ' (dry run)' if dry else ''))
    return notes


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
    for note in copy_npc(data_dir, npc_name(), dry):
        print(note)
    if dry:
        print('dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
