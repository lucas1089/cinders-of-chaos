#!/usr/bin/env python3
"""Tests of tools/audit_monster_loot.py on synthetic data (no base server needed):
python3 -I server/tools/audit_monster_loot_test.py"""
import os
import sys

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

rows, notable, stock = A.parse_rows("row\tclass\tGutworm\t2392\t1308\nrow\tjewelry\tgutworm\t2476\t50\n"
                                    "notable\tbase\t10\t1\nnotable\tbase\t50\t0.444\nstock\t70\t15\t14\t12\t10\t7\t1\n")
check(len(rows["gutworm"]) == 2 and rows["gutworm"][0] == ("class", 2392, 1308), "added rows by lower name")
check(notable["base"][1] == (50.0, 0.444) and stock[0] == 70, "notable and stock lines")

# a pool of five level 10 monsters: four alike, one with ten times their gear; the outlier stands out, the others are 1x
pool = [("M%d" % i, 10, 40, 65, 100, 0, 0) for i in range(4)] + [("Big", 10, 40, 65, 100, 0, 0)]
loot = {"M%d" % i: [(2392, 1, 3000)] for i in range(4)}
loot["Big"] = [(2392, 1, 30000)]
out = A.legendary_rows(pool, loot.get, {}, {2392}, {"base": [(10, 1), (50, 0.444)]}, share, [(20, 900)])
by = {r["name"]: r for r in out}
check(abs(by["Big"]["ratio"] - 10) < 1e-6 and abs(by["M0"]["ratio"] - 1) < 1e-6, "band ratio")
check(abs(by["M0"]["legHour"] - 0.03 * share * 900) < 1e-9, "per hour by the kills per hour")
# the added rows count as gear; the notable share thins a level 50 monster
out = A.legendary_rows([("Gutworm", 10, 40, 65, 1641, 0, 0), ("Elder", A.LB.estimate_level(3000, 3000), 3000, 3000, 50, 0, 0)],
                       lambda n: [(2392, 1, 4500)], rows, {2392, 2476}, notable, share, [(20, 900)])
by = {r["name"]: r for r in out}
check(abs(by["Gutworm"]["gear"] - (4500 + 1308 + 50) / 100000) < 1e-9, "stock and added gear")
check(not by["Elder"]["scaled"] and abs(by["Elder"]["keep"] - A.interpolate(notable["base"], by["Elder"]["level"])) < 1e-9
      and by["Elder"]["keep"] < 1, "notable share of a level %d monster" % by["Elder"]["level"])

# loot table defects
xml = '<loot><item id="1987" chance="5000"><inside><item id="2148" chance="100000"/></inside></item>' \
      '<item id="2392" chance="120000"/><item id="9" chance="10"/></loot>'
d = A.loot_defects("m.xml", xml, {1987, 2148, 2392})
check("a container with items inside (<inside>)" in d and "a bag as loot (1987)" in d, "xml bag with inside %s" % d)
check("chance 120000" in d and "unknown item 9" in d, "xml chance and unknown id %s" % d)
lua = 'monster.loot = {\n\t{id = 6068, chance = 1000, child = {{id = 2148, chance = 100}}},\n\t{id = 2148, chance = 0}\n}'
d = A.loot_defects("m.lua", lua, None)
check("a container with items inside (child =)" in d and "a bag as loot (6068)" in d and "chance 0" in d, "lua %s" % d)
check(A.loot_defects("m.xml", '<loot><item id="2148" chance="50000"/></loot>', {2148}) == [], "a clean table")

if fails:
    print("%d failed" % fails)
    sys.exit(1)
print("audit_monster_loot ok")
