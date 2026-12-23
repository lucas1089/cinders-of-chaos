#!/usr/bin/env python3
"""Tests of install_forge_npcs.py (O1082): the real list, a made up list copied, a dry run, idempotence, a missing file, the step order.

Run: python3 -I server/tools/install_forge_npcs_test.py (standard library only)."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import install_forge_npcs as I  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    if not ok:
        failed += 1
        print('FAIL: ' + what)


I.npc_files(I.read_npcs())  # every NPC of the real list has its files
root = tempfile.mkdtemp(prefix='install_forge_npcs_test_')
try:
    repo, data = os.path.join(root, 'repo'), os.path.join(root, 'data')
    os.makedirs(os.path.join(repo, 'scripts'))
    os.makedirs(os.path.join(data, 'npc'))
    cfg = os.path.join(root, 'cfg.lua')
    body = '\t\t{\n\t\t\tkey = "%s",\n\t\t\tname = "%s",\n\t\t\tplace = {town = 2},\n\t\t\tnodes = {}\n\t\t},\n'
    open(cfg, 'w').write('return {\n\tnpcs = {\n' + body % ('bo', 'Bo') + body % ('al_1', "Al D'Or") + '\t}\n}\n')
    npcs = I.read_npcs(cfg)
    check(npcs == [('bo', 'Bo'), ('al_1', "Al D'Or")], 'the rows: %s' % npcs)
    for rel in ('Bo.xml', "Al D'Or.xml", 'scripts/forge_bo.lua', 'scripts/forge_al_1.lua', 'scripts/forge_npc.lua'):
        open(os.path.join(repo, rel), 'w').write(rel)
    I.REPO_NPC = repo
    check(len(I.copy_npcs(data, npcs, True)) == 5 and not os.listdir(os.path.join(data, 'npc')), 'a dry run writes nothing')
    check(all('copied' in n for n in I.copy_npcs(data, npcs, False)), 'two XML, two scripts, the shared dialogue')
    check(all('up to date' in n for n in I.copy_npcs(data, npcs, False)), 'a second run changes nothing')
    check(I.copy_npcs(data, [], False) == [], 'an empty list copies nothing')
    os.remove(os.path.join(repo, 'Bo.xml'))
    try:
        I.npc_files(npcs)
        check(False, 'a missing XML is refused')
    except SystemExit:
        pass
    open(cfg, 'a').write('\t\t\tnodes = {}\n')
    try:
        I.read_npcs(cfg)
        check(False, 'a row that cannot be read is refused')
    except SystemExit:
        pass
finally:
    shutil.rmtree(root, ignore_errors=True)
import install_all  # noqa: E402
check(install_all.STEPS.index('servicenpcs') < install_all.STEPS.index('forgenpcs') < install_all.STEPS.index('itemprices'),
      'after the service NPCs, before the prices are read')
print('install_forge_npcs_test: %d failure(s)' % failed)
sys.exit(1 if failed else 0)
