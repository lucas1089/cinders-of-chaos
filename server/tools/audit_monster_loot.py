#!/usr/bin/env python3
"""Monster loot audit (server/README.md "Monster loot audit (O1046)"): the Legendary drops of every hunt monster, and the loot
table defects of every monster file.

    python3 -I server/tools/audit_monster_loot.py BASE_DATA [--top N] [--max-ratio R]

BASE_DATA is the data folder of an installed server (install_all.py: the base monsters with their Chaos names, items.xml and
our own monster files). The rows the startup scripts add with MonsterType:addLoot, the notable share of pace_config.lua and
the stock rarity roll come from tools/audit_monster_loot_rows.lua (luajit, from the repository).

Legendary per kill of a bounty pool monster = its gear chances (loot table plus added rows, per 100000) x the share of the
stock roll that is Legendary or Divine x the pace `notable` share at its hunting level (a Rare or better drop is a notable
drop, pace_core.lua P.levelPlan, so it keeps that share whatever its chance). Normal tier, no item find, no event. Per hour:
x the pack model's kills per hour (spawn_tuning.json model.paceKillsPerHour). A monster is an outlier when its Legendary per
kill is over R x the median of the pool monsters within 15% of its level (at least 3 levels).

Loot table defects (every monster file): a chance outside 1..100000, a container with items inside (<inside> or child =),
a loot bag or a plain bag as loot (corpse_config.lua bagId and lootBagIds, 1987), an item id items.xml does not know.

Exit 1 with --max-ratio when a monster is over it. Not run in CI (it needs an installed server).
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import loot_bands as LB  # noqa: E402  (gear ids, pool entries, hunting level)
import respec_income as R  # noqa: E402  (monster files and loot tables)

BAG_IDS = {1987, 6068, 26691}


def interpolate(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        if x <= b:
            return va + (vb - va) * (x - a) / (b - a)
    return pts[-1][1]


def legendary_share(roll_chance, chances):
    """the share of gear drops the stock roll (loot.lua L.stockRarity) makes Legendary or Divine"""
    miss, out = 1.0, 0.0
    for rank, c in enumerate(chances, 1):
        if rank >= 5:
            out += miss * c / 100.0
        miss *= 1 - c / 100.0
    return roll_chance / 100.0 * out


def parse_rows(text):
    """(added rows {lower name: [(source, id, chance)]}, notable {set: [(level, share)]}, (roll chance, chances))"""
    rows, notable, stock = {}, {}, (70, [15, 14, 12, 10, 7, 1])
    for line in text.splitlines():
        p = line.split("\t")
        if p[0] == "row" and len(p) == 5:
            rows.setdefault(p[2].lower(), []).append((p[1], int(p[3]), int(float(p[4]))))
        elif p[0] == "notable" and len(p) == 4:
            notable.setdefault(p[1], []).append((float(p[2]), float(p[3])))
        elif p[0] == "stock":
            stock = (float(p[1]), [float(x) for x in p[2:]])
    return rows, notable, stock


def legendary_rows(pool, loot_of, added, gear, notable, share, kph):
    """one row per pool monster with a loot table: name, level, scaled, spawns, gear per kill, kept share, legendary per kill
    and per hour, the band median and the ratio"""
    out = []
    for name, plevel, exp, health, spawns, mn, mx in pool:
        loot = loot_of(name)
        if loot is None:
            continue
        level, scaled = LB.hunt_level(plevel, exp, health, mn, mx)
        g = sum(c for iid, _, c in loot if iid in gear) / 100000.0
        g += sum(c for _, iid, c in added.get(name.lower(), []) if iid in gear) / 100000.0
        pts = notable.get("scaled" if scaled else "base")
        keep = interpolate(pts, level) if pts and not (scaled and level < pts[0][0]) else 1.0
        leg = g * share * keep
        out.append({"name": name, "level": level, "scaled": scaled, "spawns": spawns, "gear": g, "keep": keep,
                    "leg": leg, "legHour": leg * interpolate(kph, level)})
    for r in out:
        band = [o["leg"] for o in out if abs(o["level"] - r["level"]) <= max(3, r["level"] * 0.15)]
        r["median"] = statistics.median(band)
        r["ratio"] = r["leg"] / r["median"] if r["median"] > 0 else 0.0
    return out


def loot_defects(path, text, known):
    """the defects of one monster file's loot table, as text lines"""
    out = []
    if path.endswith(".xml"):
        block = re.search(r"<loot>(.*?)</loot>", text, re.S)
        body = block.group(1) if block else ""
        if "<inside" in body:
            out.append("a container with items inside (<inside>)")
        entries = [(re.search(r'\bid="(\d+)"', t), re.search(r'chance="(-?\d+)"', t)) for t in re.findall(r"<item\s[^>]*>", body)]
    else:
        block = re.search(r"monster\.loot\s*=\s*\{(.*?)\n\}", text, re.S)
        body = block.group(1) if block else ""
        if re.search(r"\bchild\s*=", body):
            out.append("a container with items inside (child =)")
        entries = [(re.search(r"\bid\s*=\s*(\d+)", e), re.search(r"\bchance\s*=\s*(-?\d+)", e))
                   for e in re.findall(r"\{([^{}]*)", body) if re.search(r"\bid\s*=", e)]  # a child = { list opens a brace: its outer entry is the text before it
    for iid, chance in entries:
        if chance and not 0 < int(chance.group(1)) <= 100000:
            out.append("chance %s" % chance.group(1))
        if iid:
            n = int(iid.group(1))
            if n in BAG_IDS:
                out.append("a bag as loot (%d)" % n)
            elif known and n not in known:
                out.append("unknown item %d" % n)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--max-ratio", type=float, default=0)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    lua = subprocess.run(["luajit", os.path.join(HERE, "audit_monster_loot_rows.lua")], cwd=SERVER, capture_output=True,
                         text=True, check=True)
    added, notable, stock = parse_rows(lua.stdout)
    items_xml = LB.read(os.path.join(a.data, "items", "items.xml"))
    gear = LB.gear_ids(items_xml)
    known = set(int(x) for x in re.findall(r'<item\s+id="(\d+)"', items_xml))
    for lo, hi in re.findall(r'fromid="(\d+)"\s+toid="(\d+)"', items_xml):
        known.update(range(int(lo), int(hi) + 1))
    names = R.item_names(a.data)
    files = R.monster_files(a.data)
    pool = LB.pool_entries(LB.read(os.path.join(SERVER, "data", "scripts", "chaos", "bounty_pool.lua")))
    tuning = json.loads(LB.read(os.path.join(HERE, "spawn_tuning.json")))
    kph = tuning["model"]["paceKillsPerHour"]["base"]

    def loot_of(name):
        f = files.get(name.lower())
        try:
            return R.parse_monster(f, names)[2] if f else None
        except (AttributeError, ValueError):
            return None

    share = legendary_share(*stock)
    rows = legendary_rows(pool, loot_of, added, gear, notable, share, kph)
    rows.sort(key=lambda r: -r["ratio"])
    print("Legendary or Divine per gear drop (stock roll): %.2f%%; %d pool monsters" % (share * 100, len(rows)))
    print("monster | level | spawns | gear/kill | kept | legendary/kill | /hour | band median | x band")
    for r in rows[:a.top]:
        print("%s | %d | %d | %.3f | %.2f | %.4f | %.1f | %.4f | %.1f" % (r["name"], r["level"], r["spawns"], r["gear"], r["keep"],
                                                                    r["leg"], r["legHour"], r["median"], r["ratio"]))
    defects = 0
    for name, path in sorted(files.items()):
        for d in loot_defects(path, LB.read(path), known):
            defects += 1
            print("defect | %s | %s | %s" % (name, os.path.relpath(path, a.data), d))
    print("%d loot table defects in %d monster files" % (defects, len(files)))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)
    over = [r for r in rows if a.max_ratio and r["ratio"] > a.max_ratio]
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
