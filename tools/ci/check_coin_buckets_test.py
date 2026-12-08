#!/usr/bin/env python3
"""Tests of check_coin_buckets.py (O919): a credit without a bucket is refused, every bucket form passes, a hand-written add
to the balance outside DOORS is refused, a stale DOORS row is refused, comments do not count, the bazaar's give() names its
bucket, and the committed files pass."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_coin_buckets as C  # noqa: E402

failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print("FAIL " + msg)


DOORS = {"server/data/scripts/chaos/door.lua": "the door"}
DOOR = "return string.format('ON DUPLICATE KEY UPDATE `coins` = `coins` + %d', n)\n"
L = "server/data/scripts/chaos/x.lua"


def run(extra):
    files = {"server/data/scripts/chaos/door.lua": DOOR}
    files.update(extra)
    return C.check_files(files, DOORS)


check(run({}) == [], "the door alone passes")
for arg in ('"bought"', '"earned"', '"pass"', '"refund"', "split", "split or \"refund\"", "{bought = 1, earned = 2}",
            'gb >= 0 and {bought = math.min(gb, p), earned = 0} or "refund"'):
    check(run({L: "ChaosShop.addCoins(acc, 5, %s)\n" % arg}) == [], "bucket form passes: " + arg)
check(len(run({L: "ChaosShop.addCoins(acc, 5)\n"})) == 1, "a credit without a bucket is refused")
check(len(run({L: "Shop.addCoins(acc, f(1, 2))\n"})) == 1, "nested arguments do not count as a bucket")
check(len(run({L: 'Shop.addCoins(acc, 5, "free")\n'})) == 1, "an unknown bucket is refused")
check(run({L: "function Shop.addCoins(accountId, amount, bucket)\nend\n"}) == [], "the definition is not a call")
check(run({L: "-- ChaosShop.addCoins(acc, 5)\n"}) == [], "a call in a comment does not count")
check(run({L: "local function addCoins(corpse, value) end\naddCoins(c, 1)\n"}) == [], "another addCoins (gold in a corpse) is free")
# hand-written adds
check(len(run({L: "db.query('UPDATE t SET `coins` = `coins` + 5')\n"})) == 1, "a raw add in Lua is refused")
check(len(run({"server/sql/x.sql": "ON DUPLICATE KEY UPDATE `coins` = `chaos_shop_coins`.`coins` + VALUES(`coins`)\n"})) == 1,
      "a raw add in SQL is refused")
check(run({L: "db.query('UPDATE t SET `coins` = `coins` - 5')\n"}) == [], "a spend is free (the bought part clamps itself)")
check(run({L: "-- `coins` = `coins` + n in a comment\n"}) == [], "a raw add in a Lua comment does not count")
check(len(C.check_files({}, DOORS)) == 1, "a listed door that is gone is refused")
check(len(C.check_files({"server/data/scripts/chaos/door.lua": "local x = 1\n"}, DOORS)) == 1, "a stale door is refused")
# the bazaar
P = "website/overlay/plugins/chaos/bazaar_lib.php"
check(run({P: "$this->give($a, $n, 'earned');\n$this->give($a, (int)$b['escrow'], 'refund');\n"}) == [], "give() with a bucket passes")
check(len(run({P: "$this->give($a, $n);\n"})) == 1, "give() without a bucket is refused")
# the committed files
real = C.check_files(C.load())
check(real == [], "the committed files pass: %s" % real)

if failures:
    print("check_coin_buckets_test: %d failure(s)" % failures)
    sys.exit(1)
print("check_coin_buckets_test: OK")
