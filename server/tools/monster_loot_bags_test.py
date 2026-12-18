#!/usr/bin/env python3
"""No monster of this repository drops a loot bag (owner 2026-12-18, pt-BR: "alguns monstros estão dropando bags de loot
vazias, e outros com loot. é pra eles não droparem bag nenhuma"; server/README.md "Monster loot audit (O1046)"): no loot
table of server/data/monster/** holds a container with items inside (<inside> / child =), a plain bag (1987, or an entry named "bag" / "backpack")
or a loot bag (corpse_config.lua bagId and lootBagIds) as an item, and every chance is 1..100000. The base monsters are checked on an
installed server by tools/audit_monster_loot.py.
python3 -I server/tools/monster_loot_bags_test.py"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import audit_monster_loot as A  # noqa: E402

cfg = open(os.path.join(SERVER, "data", "scripts", "chaos", "corpse_config.lua"), encoding="utf-8").read()
bags = {int(re.search(r"\bbagId\s*=\s*(\d+)", cfg).group(1))}
bags.update(int(x) for x in re.findall(r"\d+", re.search(r"lootBagIds\s*=\s*\{([^}]*)\}", cfg).group(1)))
missing = bags - A.BAG_IDS
fails = ["audit_monster_loot.py BAG_IDS lacks %s (corpse_config.lua)" % sorted(missing)] if missing else []
files = 0
for root, _, names in os.walk(os.path.join(SERVER, "data", "monster")):
    for n in names:
        if not n.endswith((".xml", ".lua")) or n.startswith("_") or n.startswith("#"):
            continue
        path = os.path.join(root, n)
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        files += 1
        for d in A.loot_defects(path, text, None):
            fails.append("%s: %s" % (os.path.relpath(path, SERVER), d))
for f in fails:
    print("FAIL " + f)
if fails or files < 100:
    print("%d failed (%d monster files)" % (len(fails), files))
    sys.exit(1)
print("monster loot bags ok (%d monster files)" % files)
