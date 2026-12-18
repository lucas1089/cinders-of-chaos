#!/usr/bin/env python3
"""Tests of tools/audit_monster_loot.py on synthetic data (no base server needed):
python3 -I server/tools/audit_monster_loot_test.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit_monster_loot as A  # noqa: E402

fails = 0


def check(cond, what):
    global fails
    if not cond:
        fails += 1
        print("FAIL " + what)


# the stock roll of loot_config.lua: 70% roll, Legendary 7, Divine 1 -> 3.21% of the gear drops (LOOT.md: 2.84% + 0.38%)
share = A.legendary_share(70, [15, 14, 12, 10, 7, 1])
check(abs(share - 0.0321) < 0.0002, "legendary share %.4f" % share)
# the hunting level's roll: 4% raised, 30% of those Legendary, on the 96.8% the stock roll left below Legendary
up = A.legendary_share(70, [15, 14, 12, 10, 7, 1], 4, 30)
check(abs(up - (share + (1 - share) * 0.012)) < 1e-12, "levelRarity on top %.4f" % up)
check(A.level_rarity_chance([(450, 0), (500, 4), (1000, 6)], 449) == 0, "no level roll under the first point")
check(A.level_rarity_chance([(450, 0), (500, 4), (1000, 6)], 750) == 5, "level roll between the points")

rows, levels, stock, lr = A.parse_rows("row\tclass\tGutworm\t2392\t1308\nrow\tjewelry\tgutworm\t2476\t50\n"
                                       "pool\tGutworm\t10\t0\t1\npool\tWyrmling\t640\t1\t0.54\n"
                                       "stock\t70\t15\t14\t12\t10\t7\t1\nlevelrarity\t30\t450:0\t500:4\t1000:6\n")
check(len(rows["gutworm"]) == 2 and rows["gutworm"][0] == ("class", 2392, 1308), "added rows by lower name")
check(levels["gutworm"] == [(10, False, 1)] and levels["wyrmling"] == [(640, True, 0.54)], "pool lines: level, scaled, notable")
check(stock[0] == 70 and lr == (30, [(450, 0), (500, 4), (1000, 6)]), "stock and levelrarity lines")

KPH = [(20, 900)]
# five level 10 monsters: four alike, one with ten times their gear; the outlier stands out, the others are 1x
pool = [("M%d" % i, 10, 40, 65, 100, 0, 0) for i in range(4)] + [("Big", 10, 40, 65, 100, 0, 0)]
loot = {"M%d" % i: [(2392, 1, 3000)] for i in range(4)}
loot["Big"] = [(2392, 1, 30000)]
out = A.legendary_rows(pool, loot.get, {}, {2392}, {}, stock, lr, KPH)
by = {r["name"]: r for r in out}
check(abs(by["Big"]["ratio"] - 10) < 1e-6 and abs(by["M0"]["ratio"] - 1) < 1e-6, "band ratio")
check(abs(by["M0"]["legHour"] - 0.03 * share * 900) < 1e-9, "per hour by the kills per hour")
# the engine's level, scaled flag and notable share win over the pool estimate; added rows count as gear; the level roll
# from 450; rateLoot scales a chance, at most 100%
out = A.legendary_rows([("Gutworm", 10, 40, 65, 1641, 0, 0), ("Wyrmling", 640, 9, 9, 50, 0, 0)],
                       lambda n: [(2392, 1, 4500), (2392, 1, 80000)], rows, {2392, 2476}, levels, stock, lr, KPH, rate=2)
by = {r["name"]: r for r in out}
check(abs(by["Gutworm"]["gear"] - (0.09 + 1 + 2 * (1308 + 50) / 100000)) < 1e-9, "stock and added gear, rate, cap")
check(by["Gutworm"]["keep"] == 1 and abs(by["Gutworm"]["share"] - share) < 1e-12, "level 10: every drop kept, stock share")
check(by["Wyrmling"]["scaled"] and by["Wyrmling"]["keep"] == 0.54, "notable share of the engine")
check(by["Wyrmling"]["share"] > share, "the level roll lifts a level 640 monster")

# loot table defects
xml = '<loot><item id="1987" chance="5000"><inside><item id="2148" chance="100000"/></inside></item>' \
      '<item id="2392" chance="120000"/><item id="9" chance="10"/><item name="backpack" chance="100"/></loot>'
d = A.loot_defects("m.xml", xml, {1987, 2148, 2392})
check("a container with items inside (<inside>)" in d and "a bag as loot (1987)" in d, "xml bag with inside %s" % d)
check("chance 120000" in d and "unknown item 9" in d and "a bag as loot (backpack)" in d, "xml chance, id, name %s" % d)
check(A.loot_defects("m.xml", '<loot><item name="fur bag" chance="100"/></loot>', None) == [], "a named bag item is no loot bag")
lua = 'monster.loot = {\n\t{id = 6068, chance = 1000, child = {{id = 2148, chance = 100}}},\n\t{id = 2148, chance = 0},\n' \
      '\t{name = "bag", chance = 50}\n}\nmonster.attacks = {\n\t{name = "melee", chance = 100}\n}'
d = A.loot_defects("m.lua", lua, None)
check("a container with items inside (child =)" in d and "a bag as loot (6068)" in d and "chance 0" in d, "lua %s" % d)
check("a bag as loot (bag)" in d and len(d) == 4, "lua named bag, nothing past the loot table %s" % d)
check(A.loot_defects("m.lua", "monster.loot = {}\nmonster.attacks = {\n\t{id = 1987, chance = 0}\n}", None) == [],
      "an empty loot table stops at its own brace")
check(A.loot_defects("m.xml", '<loot><item id="2148" chance="50000"/></loot>', {2148}) == [], "a clean table")

# a name the pool lists twice takes its engine lines in turn
_, twice, _, _ = A.parse_rows("pool\tDemon\t8\t0\t1\npool\tDemon\t137\t0\t0.24\n")
out = A.legendary_rows([("Demon", 8, 25, 50, 34, 0, 0), ("Demon", 137, 6000, 8200, 396, 0, 0)], lambda n: [(2392, 1, 1000)], {},
                       {2392}, twice, stock, lr, KPH)
check([(r["level"], r["keep"]) for r in out] == [(8, 1), (137, 0.24)], "a name listed twice %s" % [(r["level"], r["keep"]) for r in out])

with tempfile.TemporaryDirectory() as tmp:
    os.mkdir(os.path.join(tmp, "data"))
    with open(os.path.join(tmp, "config.lua"), "w", encoding="utf-8-sig") as f:
        f.write("rateExp = 1\nrateLoot = 2.5\n")
    check(A.loot_rate(os.path.join(tmp, "data")) == 2.5, "rateLoot of the config.lua next to the data folder")
    check(A.loot_rate(os.path.join(tmp, "data", "x")) == 1, "rateLoot 1 without a config.lua")

if fails:
    print("%d failed" % fails)
    sys.exit(1)
print("audit_monster_loot ok")
