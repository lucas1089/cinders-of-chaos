#!/usr/bin/env python3
"""Guard for engine src-patch 0118: a shop item is found by its look among the goods of the open shop.

The client names a shop item by its look. The engine took the first server id of that look, so an item that copies the look
of another one (the Scroll of Identify) could not be bought, and nothing told the player. Applies the patch on its own
context and compiles Player::getShopItemId and Player::hasShopItemForSale with stubs, out of the patch or, with SRC_TREE=DIR
(a base server folder with every src-patch applied), out of the real source; with SRC_TREE also Game::playerPurchaseItem,
playerSellItem and playerLookInShop as they are. The look mapped alone, as before, must fail the same cases.
Run: python3 -I server/tools/shop_item_look_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CODE = r'''
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <list>
#include <map>
#include <string>
struct ItemType {
	uint16_t id = 0, clientId = 0;
	bool isSplash() const { return false; }
	bool isFluidContainer() const { return false; }
};
struct Items {
	std::map<uint16_t, ItemType> items{{0, {}}};
	void add(uint16_t id, uint16_t clientId) { ItemType t; t.id = id; t.clientId = clientId; items[id] = t; }
	const ItemType& operator[](size_t id) const { auto it = items.find(id); return it == items.end() ? items.at(0) : it->second; }
	const ItemType& getItemIdByClientId(uint16_t look) const // the first server id of the look, like the engine
	{
		for (const auto& it : items) { if (it.first && it.second.clientId == look) { return it.second; } }
		return items.at(0);
	}
};
struct Item {
	static Items items;
	static std::string getDescription(const ItemType& it, int, const Item*, int) { return std::to_string(it.id); }
};
Items Item::items;
struct ShopInfo { uint16_t itemId = 0; int32_t subType = 1; int64_t buyPrice = 0, sellPrice = 0; };
struct Npc;
enum { MESSAGE_STATUS_SMALL };
struct Player {
	std::list<ShopInfo> shopItemList;
	Npc* npc = nullptr;
	uint16_t getShopItemId(uint16_t clientId, bool buying) const;
	bool hasShopItemForSale(uint32_t itemId, uint8_t subType) const;
	Npc* getShopOwner(int32_t& buy, int32_t& sell) { buy = 1; sell = 2; return npc; }
	uint32_t countRemovableItemsOfType(uint16_t, int32_t, bool, bool, const void*, uint32_t amount) const { return amount; }
	void sendTextMessage(int, const std::string&) {}
	void sendSaleItemList() {}
};
%s
static int bad = 0;
static void want(int got, int expected, const char* what)
{
	if (got != expected) { ++bad; std::cout << "FAIL " << what << ": " << got << ", not " << expected << "\n"; }
}
%s
int main()
{
	// 12466 is a stock scroll, 60421 the Scroll of Identify with its look; 7618 and 32261 share a potion's look
	Item::items.add(12466, 11510); Item::items.add(60421, 11510);
	Item::items.add(7618, 7876); Item::items.add(32261, 7876); Item::items.add(2120, 2120);
	Player p;
	p.shopItemList = {{2120, 1, 50, -1}, {7618, 1, 45, -1}, {60421, 1, 50, -1}, {32261, 1, 900, 5}};
	want(p.getShopItemId(11510, true), 60421, "the shop's own item of a shared look");
	want(p.getShopItemId(7876, true), 7618, "the mapped item when the shop sells it");
	want(p.getShopItemId(7876, false), 32261, "sold to the shop: the one it buys");
	want(p.getShopItemId(2120, true), 2120, "a look of one item, as before");
	want(p.getShopItemId(11510, false), 12466, "not traded this way (-1): the mapped id, which the caller refuses");
	want(p.getShopItemId(4000, true), 0, "an unknown look is no item");
	want(p.hasShopItemForSale(p.getShopItemId(11510, true), 1), 1, "and it is for sale");
	p.shopItemList.reverse();
	want(p.getShopItemId(7876, true), 7618, "in any order of the shop's list");
	trades(p);
	return bad ? 1 : 0;
}
'''
TRADES = r'''
struct Npc {
	int event = 0, item = 0;
	void onPlayerTrade(Player*, int32_t callback, uint16_t itemId, uint8_t, uint8_t, bool = false, bool = false) { event = callback; item = itemId; }
};
static uint8_t clientFluidToServer(uint8_t n) { return n; }
struct Events { std::string seen; void eventPlayerOnLookInShop(Player*, const ItemType*, uint8_t, const std::string& d) { seen = d; } };
static Events events, *g_events = &events;
struct Game {
	Player* player;
	Player* getPlayerByID(uint32_t) { return player; }
	void playerPurchaseItem(uint32_t playerId, uint16_t spriteId, uint8_t count, uint8_t amount, bool ignoreCap = false, bool inBackpacks = false);
	void playerSellItem(uint32_t playerId, uint16_t spriteId, uint8_t count, uint8_t amount, bool ignoreEquipped = false);
	void playerLookInShop(uint32_t playerId, uint16_t spriteId, uint8_t count);
};
%s
static void trades(Player& p)
{
	Npc npc;
	Game g{&p};
	p.npc = &npc;
	g.playerPurchaseItem(1, 11510, 1, 3);
	want(npc.event, 1, "the click on Buy reaches the NPC");
	want(npc.item, 60421, "with the item of the shop");
	g.playerLookInShop(1, 11510, 1);
	want(std::atoi(events.seen.c_str()), 60421, "the look in the shop is the same item");
	g.playerSellItem(1, 7876, 1, 1);
	want(npc.event, 2, "a sale reaches the NPC");
	want(npc.item, 32261, "with the item it buys");
}
'''
NONE = 'static void trades(Player&) {}'

t = epc.Test('0118-shop-item-by-look.patch', epc.testskip.given('SRC_TREE', 'the real shop calls with stubs'))
t.check(sorted(t.files) == ['src/game.cpp', 'src/player.cpp', 'src/player.h'], 'files: %s' % sorted(t.files))
CALLS = ['void Game::playerPurchaseItem(', 'void Game::playerSellItem(', 'void Game::playerLookInShop(']
t.check([l.split('spriteId, ')[1].split(')')[0] for l in t.added.splitlines() if 'getShopItemId(spriteId' in l]
        == ['true', 'false', 'true'], 'buy, sell and look ask the shop')
START = 'uint16_t Player::getShopItemId('
SALE = '''bool Player::hasShopItemForSale(uint32_t itemId, uint8_t) const
{
	return std::any_of(shopItemList.begin(), shopItemList.end(), [&](const ShopInfo& s) { return s.itemId == itemId && s.buyPrice != 0; });
}
'''
trades = NONE
if t.tree:
    player = t.source('src/player.cpp')
    find, SALE = epc.function(player, START), epc.function(player, 'bool Player::hasShopItemForSale(')
    game = t.source('src/game.cpp')
    calls = ''.join(epc.function(game, c) for c in CALLS)
    t.check('getItemIdByClientId' not in calls, 'no shop call maps the look by itself')
    trades = TRADES % calls.replace('/* = false*/', '')
else:
    new = '\n'.join(t.files['src/player.cpp'][0][1])
    find = new[new.index(START):new.index('\n}', new.index(START)) + 2] + '\n'
t.program('the shop item of a look', CODE % (find + SALE, trades))
t.program('the look mapped alone, as before', CODE % (t.undo(find, 'return sameLook != 0 ? sameLook : mapped;', 'return mapped;') + SALE, trades),
          good=False)
sys.exit(t.done())
