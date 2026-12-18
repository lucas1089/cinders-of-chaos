#!/usr/bin/env python3
"""Monster loot audit (server/README.md "Monster loot audit (O1046)"): the Legendary drops of every hunt monster, and the loot
table defects of every monster file.

    python3 -I server/tools/audit_monster_loot.py BASE_DATA [--top N] [--max-ratio R]

BASE_DATA is the data folder of an installed server (install_all.py: the base monsters with their Chaos names, items.xml and
our own monster files). The rows the startup scripts add with MonsterType:addLoot, the notable share of pace_config.lua and
the stock rarity roll come from tools/audit_monster_loot_rows.lua (luajit, from the repository).

Legendary per kill of a bounty pool monster = sum over its gear entries (loot table plus added rows) of min(1, chance x rateLoot
/ 100000) (config.lua next to BASE_DATA; getLootRandom divides by it) x the share of gear drops that end Legendary or Divine x
the share of a notable drop the engine keeps (pace_core.lua P.factors notable, max(loot, smooth notable curve), at its hunting
level P.entryLevel; a Rare or better drop is a notable drop, P.levelPlan). The Legendary share is the stock roll's (3.21%) plus,
from hunting level 450, the hunting level's roll (loot.lua L.upgradeRarity, gear.levelRarity: lc% of the drops at least Rare,
legendaryShare of those Legendary) on the drops the stock roll left below Legendary. Normal tier, no item find, no event, no
pity (one raise per 400 kills). Per hour: x the pack model's kills per hour (spawn_tuning.json model.paceKillsPerHour). A monster
is an outlier when its Legendary per kill is over R x the median of the pool monsters within 15% of its level (at least 3 levels).

Loot table defects (every monster file): a chance outside 1..100000, a container with items inside (<inside> or child =),
a loot bag or a plain bag as loot (corpse_config.lua bagId and lootBagIds, 1987, or the name "bag" / "backpack"), an item id
items.xml does not know.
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


def legendary_share(roll_chance, chances, level_chance=0.0, legendary_share_pct=0.0):
    """the share of gear drops that end Legendary or Divine: the stock roll (loot.lua L.stockRarity, ranks 5 and 6), then the
    hunting level's roll (level_chance percent of the drops raised to at least Rare, legendary_share_pct percent of those to
    Legendary) on the drops it left below Legendary"""
    miss, out = 1.0, 0.0
    for rank, c in enumerate(chances, 1):
        if rank >= 5:
            out += miss * c / 100.0
        miss *= 1 - c / 100.0
    stock = roll_chance / 100.0 * out
    return stock + (1 - stock) * level_chance / 100.0 * legendary_share_pct / 100.0


def parse_rows(text):
    """(added rows {lower name: [(source, id, chance)]}, pool {lower name: [(level, scaled, notable)] in pool order}, (roll chance, chances),
    (legendaryShare, [(level, percent)]))"""
    rows, pool, stock, lr = {}, {}, (70, [15, 14, 12, 10, 7, 1]), (0.0, [])
    for line in text.splitlines():
        p = line.split("\t")
        if p[0] == "row" and len(p) == 5:
            rows.setdefault(p[2].lower(), []).append((p[1], int(p[3]), int(float(p[4]))))
        elif p[0] == "pool" and len(p) == 5:
            pool.setdefault(p[1].lower(), []).append((float(p[2]), p[3] == "1", float(p[4])))
        elif p[0] == "stock":
            stock = (float(p[1]), [float(x) for x in p[2:]])
        elif p[0] == "levelrarity":
            lr = (float(p[1]), [tuple(float(v) for v in x.split(":")) for x in p[2:] if ":" in x])
    return rows, pool, stock, lr


def level_rarity_chance(points, level):
    """loot.lua L.levelRarityChance: 0 below the first point, linear between the points, flat beyond"""
    if not points or level < points[0][0]:
        return 0.0
    return interpolate(points, level)


def legendary_rows(pool, loot_of, added, gear, levels, stock, lr, kph, rate=1.0):
    """one row per pool monster with a loot table: name, level, scaled, spawns, gear per kill, kept share, Legendary share,
    legendary per kill and per hour, the band median and the ratio. levels: {lower name: [(level, scaled, notable)]} of the
    engine (audit_monster_loot_rows.lua), in pool order (a name the pool lists twice, as Demon, takes its lines in turn); a name
    without one uses the pool estimate and keeps every drop."""
    out, seen = [], {}
    for name, plevel, exp, health, spawns, mn, mx in pool:
        mine = levels.get(name.lower()) or []
        i = seen.get(name.lower(), 0)
        seen[name.lower()] = i + 1  # before the skip: a line without a loot table still takes its turn
        loot = loot_of(name)
        if loot is None:
            continue
        level, scaled, keep = mine[i] if i < len(mine) else (LB.hunt_level(plevel, exp, health, mn, mx) + (1.0,))
        chances = [c for iid, _, c in loot if iid in gear] + [c for _, iid, c in added.get(name.lower(), []) if iid in gear]
        g = sum(min(1.0, c * rate / 100000.0) for c in chances)
        share = legendary_share(stock[0], stock[1], level_rarity_chance(lr[1], level), lr[0])
        leg = g * share * keep
        out.append({"name": name, "level": level, "scaled": scaled, "spawns": spawns, "gear": g, "keep": keep, "share": share,
                    "leg": leg, "legHour": leg * interpolate(kph, level)})
    for r in out:
        band = [o["leg"] for o in out if abs(o["level"] - r["level"]) <= max(3, r["level"] * 0.15)]
        r["median"] = statistics.median(band)
        r["ratio"] = r["leg"] / r["median"] if r["median"] > 0 else 0.0
    return out


def lua_loot_block(text):
    """the body of `monster.loot = { ... }` with its braces balanced ("" when there is none)"""
    m = re.search(r"monster\.loot\s*=\s*\{", text)
    if not m:
        return ""
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1]


BAG_NAMES = {"bag", "backpack"}


def loot_defects(path, text, known):
    """the defects of one monster file's loot table, as text lines"""
    out = []
    if path.endswith(".xml"):
        block = re.search(r"<loot>(.*?)</loot>", text, re.S)
        body = block.group(1) if block else ""
        if "<inside" in body:
            out.append("a container with items inside (<inside>)")
        tags = re.findall(r"<item\s[^>]*>", body)
        entries = [(re.search(r'\bid="(\d+)"', t), re.search(r'chance="(-?\d+)"', t), re.search(r'\bname="([^"]*)"', t))
                   for t in tags]
    else:
        body = lua_loot_block(text)
        if re.search(r"\bchild\s*=", body):
            out.append("a container with items inside (child =)")
        # a child = { list opens a brace: its outer entry is the text before it
        parts = [e for e in re.findall(r"\{([^{}]*)", body) if re.search(r"\b(id|name)\s*=", e)]
        entries = [(re.search(r"\bid\s*=\s*(\d+)", e), re.search(r"\bchance\s*=\s*(-?\d+)", e),
                    re.search(r'\b(?:id|name)\s*=\s*"([^"]*)"', e)) for e in parts]
    for iid, chance, name in entries:
        if chance and not 0 < int(chance.group(1)) <= 100000:
            out.append("chance %s" % chance.group(1))
        if name and name.group(1).strip().lower() in BAG_NAMES:
            out.append("a bag as loot (%s)" % name.group(1))
        if iid:
            n = int(iid.group(1))
            if n in BAG_IDS:
                out.append("a bag as loot (%d)" % n)
            elif known and n not in known:
                out.append("unknown item %d" % n)
    return out


def read_sig(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def loot_rate(data):
    """rateLoot of the config.lua next to the data folder (1 when there is none)"""
    path = os.path.join(os.path.dirname(os.path.abspath(data)), "config.lua")
    m = os.path.exists(path) and re.search(r"^\s*rateLoot\s*=\s*([\d.]+)", read_sig(path), re.M)
    return float(m.group(1)) if m else 1.0

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--max-ratio", type=float, default=0)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    lua = subprocess.run(["luajit", os.path.join(HERE, "audit_monster_loot_rows.lua")], cwd=SERVER, capture_output=True,
                         text=True, check=True)
    added, levels, stock, lr = parse_rows(lua.stdout)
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

    skipped = []

    def loot_of(name):
        f = files.get(name.lower())
        if not f:
            skipped.append(name + " (no file)")
            return None
        try:
            return R.parse_monster(f, names)[2]
        except (AttributeError, ValueError) as e:
            skipped.append("%s (%s)" % (name, e))
            return None

    rate = loot_rate(a.data)
    rows = legendary_rows(pool, loot_of, added, gear, levels, stock, lr, kph, rate)
    rows.sort(key=lambda r: -r["ratio"])
    print("Legendary or Divine per gear drop: %.2f%% (stock roll), up to %.2f%% with the hunting level's roll; rateLoot %g; "
          "%d pool monsters, %d skipped" % (legendary_share(*stock) * 100, max(r["share"] for r in rows) * 100, rate, len(rows),
                                             len(skipped)))
    for s in skipped:
        print("skipped | " + s)
    print("monster | level | spawns | gear/kill | kept | legendary share | legendary/kill | /hour | band median | x band")
    for r in rows[:a.top]:
        print("%s | %d | %d | %.3f | %.2f | %.2f%% | %.4f | %.1f | %.4f | %.1f" % (
            r["name"], r["level"], r["spawns"], r["gear"], r["keep"], r["share"] * 100, r["leg"], r["legHour"], r["median"],
            r["ratio"]))
    defects = 0
    for name, path in sorted(files.items()):
        for d in loot_defects(path, read_sig(path), known):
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
