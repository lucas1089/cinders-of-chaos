#!/usr/bin/env python3
"""No gold loop between NPC shops (O821): no NPC asks less for an item than any NPC pays for it.

usage: python3 -I tools/ci/check_npc_prices.py [DATA_DIR]

Without DATA_DIR it reads the NPC files of this repository (server/data/npc: XML shop_sellable / shop_buyable, Lua
addSellableItem / addBuyableItem and the {id, buy, sell} tables of a gold shop, as server/tools/item_prices_base.py
reads them); with DATA_DIR the NPC files of an installed server (its data folder). Items are matched by server id,
never by the name an NPC list gives (a base list names item 2684 "bow"). The rule, per item id:
  - the lowest price an NPC asks (a buy price above 0) is at least the highest price any NPC pays for it
  - an item of the price table (server/data/lib/chaos_item_prices_data.lua: the Loot Buyer pays that) is asked for at
    least its table price
The staff test NPCs (a file name with "test", token prices) are left out, as item_prices_base.py does. The install
step `itemprices` (server/tools/install_item_prices.py) makes the rule hold on a base server; this holds it in CI.
Exit 1 and one line per item on a break.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, 'server', 'tools')
sys.path.insert(0, TOOLS)
import item_prices_base as B  # noqa: E402

PRICES = os.path.join(ROOT, 'server', 'data', 'lib', 'chaos_item_prices_data.lua')


def table_prices(path=PRICES):
    """{item id: what the Loot Buyer pays} of the price table, {} when the file is missing"""
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except OSError:
        return {}
    block = re.search(r'\n\tprices = \{(.*?)\n\t\}', text, re.S)
    return {int(k): int(v) for k, v in re.findall(r'\[(\d+)\]\s*=\s*(\d+)', block.group(1))} if block else {}


def loops(shops, prices):
    """[(item id, text)] of every item some NPC asks less for than an NPC (or the Loot Buyer's table) pays"""
    out = []
    for iid in sorted(shops):
        s = shops[iid]
        if not s['buy']:
            continue
        who, low = min(s['buy'], key=lambda e: (e[1], e[0]))
        pays = [(p, w) for w, p in s['sell']]
        if iid in prices:
            pays.append((prices[iid], 'the price table (Loot Buyer)'))
        if not pays:
            continue
        high, payer = max(pays)
        if high > low:
            out.append((iid, 'item %d: %s asks %d, %s pays %d' % (iid, who, low, payer, high)))
    return out


def main(argv):
    data = argv[0] if argv else os.path.join(ROOT, 'server', 'data')
    if not os.path.isdir(os.path.join(data, 'npc')):
        print('%s: no npc folder' % data)
        return 1
    bad = loops(B.shops(data), table_prices())
    for _, line in bad:
        print('gold loop: ' + line)
    print('check_npc_prices: %s' % ('OK' if not bad else '%d item(s) with a gold loop' % len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
