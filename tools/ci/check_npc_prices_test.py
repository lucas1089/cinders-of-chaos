#!/usr/bin/env python3
"""Tests of check_npc_prices.py (O821): a gold loop between two shops is found by item id (not by the list's name),
the price table counts as a payer, a clean folder and the repository pass, staff test NPCs are left out."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import check_npc_prices as C  # noqa: E402

failures = 0


def check(cond, msg):
    global failures
    if not cond:
        failures += 1
        print('FAIL ' + msg)


def folder(files):
    d = tempfile.mkdtemp(prefix='chaos_npcprices_')
    os.makedirs(os.path.join(d, 'npc', 'scripts'))
    for rel, text in files.items():
        with open(os.path.join(d, 'npc', rel), 'w') as f:
            f.write(text)
    return d


def xml(name, key, value):
    return '<npc name="%s"><parameter key="%s" value="%s" /></npc>\n' % (name, key, value)


def run(files, prices):
    d = folder(files)
    try:
        return C.loops(C.B.shops(d), prices)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# the tester report of 30 Nov: a base list names item 2684 "bow" and asks 4; the bow 2456 is paid 75: no loop by id
got = run({'Cuthwin.xml': xml('Cuthwin', 'shop_sellable', 'bow,2456,75'),
           'Hedtor.xml': xml('Hedtor', 'shop_buyable', 'bow,2684,4')}, {})
check(got == [], 'a list name that is another item is no loop: %r' % got)
# the same id asked for less than another NPC pays: a loop
got = run({'A.xml': xml('A', 'shop_sellable', 'bow,2456,75'), 'B.xml': xml('B', 'shop_buyable', 'bow,2456,4')}, {})
check([i for i, _ in got] == [2456], 'a loop between two XML shops: %r' % got)
check(got and 'B.xml asks 4' in got[0][1] and 'A.xml pays 75' in got[0][1], 'the line names both shops: %r' % got)
# a Lua shop asking less than the price table (the Loot Buyer pays it)
got = run({'scripts/s.lua': "shopModule:addBuyableItem({'x'}, 3000, 10, 'x')\n"}, {3000: 40})
check([i for i, _ in got] == [3000], 'under the price table: %r' % got)
# a gold table shop and the same shop in order
got = run({'scripts/t.lua': 'local shop = {{id = 3001, buy = 100, sell = 50}}\nplayer:removeMoney(1)\n'}, {3001: 50})
check(got == [], 'a table shop at or above every payer: %r' % got)
# a staff test NPC trades at token prices: left out
got = run({'A.xml': xml('A', 'shop_sellable', 'thing,3002,75'), 'Staff test.xml': xml('S', 'shop_buyable', 'thing,3002,1')}, {})
check(got == [], 'a staff test NPC is left out: %r' % got)
# a fluid entry (subtype) is no price of the item
got = run({'A.xml': xml('A', 'shop_sellable', 'vial,2006,75,7'), 'B.xml': xml('B', 'shop_buyable', 'vial,2006,5,7')}, {})
check(got == [], 'fluid entries are left out: %r' % got)
# the repository's own NPC files pass
check(C.main([]) == 0, 'the repository NPC files have no gold loop')
check(C.main(['/nonexistent-folder']) == 1, 'a missing folder fails')
check(C.table_prices().get(2456) == 8, 'the price table is read (bow 8: a class loot base, at 10%)')

print('check_npc_prices_test: %s' % ('OK' if not failures else '%d failure(s)' % failures))
sys.exit(1 if failures else 0)
