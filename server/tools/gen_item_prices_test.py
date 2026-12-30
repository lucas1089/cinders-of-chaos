#!/usr/bin/env python3
"""Tests of the class loot sell factor of gen_item_prices.py (owner 2026-12-29; server/README.md "Item prices").

    python3 -I server/tools/gen_item_prices_test.py

Checks: every base of data/lib/chaos_class_loot.lua L.bases is paid CLASS_SELL_FACTOR of its full price and nothing
else moves; the fist csv sell prices follow the same factor; the Loot Buyer table, the Auto Seller's table and a
base NPC shop patched by install_item_prices.py pay the same; the generator's rules (no gold loop) hold.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import gen_item_prices as G  # noqa: E402
import install_item_prices as I  # noqa: E402

COUNT, FAILS = 0, []


def check(cond, label):
    global COUNT
    COUNT += 1
    if not cond:
        FAILS.append(label)


def build(factor):
    G.GEAR_SCALE = round(1.0 / G.expected_rarity_mult(), 2)
    G.CLASS_SELL_FACTOR = factor
    G.CRAFT_EV = G.craft_ev()
    return G.build()


def bases():
    """every id of L.bases, read independently of the generator's own reader"""
    text = G.read(os.path.join(G.DATA, 'lib', 'chaos_class_loot.lua'))
    block = text.partition('L.bases = {')[2].partition('L.KINDS')[0]
    return {int(a) for a, _ in re.findall(r'\{(\d+), (\d+)\}', block)}


def main():
    factor = G.CLASS_SELL_FACTOR
    check(factor == 0.1, 'the class loot sell factor is 10%%, not %s' % factor)
    full, _ = build(1.0)
    cut, uq = build(factor)
    ids = bases()
    fist = {int(r['server_id']): G.extra(r.get('extra')) for r in G.fist_rows()}
    check(len(ids) > 300, 'L.bases was read (%d ids)' % len(ids))

    for iid in sorted(ids):
        price = cut.get(iid, {}).get('price', 0)
        was = full.get(iid, {}).get('price', 0)
        check(was > 0 and price == G.class_price(was, factor), 'base %d: %d -> %d, not the factor' % (iid, was, price))
        if fist.get(iid, {}).get('sell'):
            ex = fist[iid]
            check(int(ex.get('sell_full', 0)) == was and int(ex['sell']) == price,
                  'fist %d: csv sell %s / sell_full %s, want %d / %d' % (iid, ex['sell'], ex.get('sell_full'), price, was))
    moved = [i for i in cut if i not in ids and cut[i]['price'] != full[i]['price']]
    check(not moved, 'only class loot bases move: %s' % moved[:10])
    check(cut[18451]['price'] == 1700, 'the Crystal Golem axe (18451) sells for 1700, not %d' % cut[18451]['price'])
    for bad in G.check(cut, uq, G.load_recipes()):
        check(False, 'rule: ' + bad)

    # one price everywhere: the committed tables, then a base shop as install_item_prices.py writes it
    prices, share = I.load_prices()
    flat = {int(k): int(v) for k, v in re.findall(r'\[(\d+)\]\s*=\s*(\d+)', G.read(G.OUT_SELL))}
    for iid in sorted(ids):
        want = cut[iid]['price']
        check(prices.get(iid) == want and flat.get(iid) == want,
              'base %d: table %s, Loot Buyer data %s, Auto Seller %s' % (iid, want, prices.get(iid), flat.get(iid)))
        stats = {'sell': 0, 'buy': 0}
        xml = '<parameter key="shop_sellable" value="x,%d,999999" />' % iid
        lua = 'shopModule:addSellableItem({"x"}, %d, 999999, "x")' % iid
        table = 'addMoney {id = %d, sell = 999999}' % iid
        check(',%d,%d"' % (iid, want) in I.patch_xml(xml, prices, share, stats), 'base %d: XML shop' % iid)
        check('%d, %d,' % (iid, want) in I.patch_lua(lua, prices, share, stats), 'base %d: Lua shop' % iid)
        check('sell = %d}' % want in I.patch_lua(table, prices, share, stats), 'base %d: table shop' % iid)

    for f in FAILS[:40]:
        print('FAIL ' + f)
    print('%d checks, %d failures' % (COUNT, len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
