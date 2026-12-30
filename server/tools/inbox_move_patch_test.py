#!/usr/bin/env python3
"""Guard for engine src-patch 0119: an item leaves the inbox of a character that opened no depot locker.

The inbox has no parent until a depot locker is opened, so the engine took everything in it for removed and item:moveTo did
nothing: the Inbox button left an Everfull flask, a store item or a parcel there. Applies the patch on its own context and
runs LuaScriptInterface::luaItemMoveTo with stubs, out of the patch or, with SRC_TREE=DIR (a base server folder with every
src-patch applied), out of the real source. The function without the fix must fail the same cases.
Run: python3 -I server/tools/inbox_move_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CODE = r"""
#include <cstdint>
#include <iostream>
#include <vector>
enum { FLAG_NOLIMIT = 1, FLAG_IGNOREBLOCKITEM = 2, FLAG_IGNOREBLOCKCREATURE = 4, FLAG_IGNORENOTMOVEABLE = 64, FLAG_IGNOREAUTOSTACK = 128 };
enum { INDEX_WHEREEVER = -1 };
enum ReturnValue { RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE };
enum LuaDataType { LuaData_Container, LuaData_Player, LuaData_Tile, LuaData_Unknown };
static bool hasBitSet(uint32_t flag, uint32_t flags) { return (flags & flag) != 0; }
struct Cylinder {
	virtual ~Cylinder() = default;
	virtual bool isRemoved() const = 0;
	std::vector<struct Item*> held;
	bool refuses = false;
};
struct Item {
	virtual ~Item() = default;
	Cylinder* parent = nullptr;
	uint16_t count = 1;
	Cylinder* getParent() const { return parent; }
	uint16_t getItemCount() const { return count; }
	bool isRemoved() const { return !parent || parent->isRemoved(); } // item.h
};
struct Container : Item, Cylinder { bool isRemoved() const override { return Item::isRemoved(); } };
struct Inbox : Container {};
struct Tile : Cylinder { bool isRemoved() const override { return false; } };
struct Player : Cylinder { bool isRemoved() const override { return false; } };
struct VirtualCylinder : Tile { static VirtualCylinder* virtualCylinder; };
static VirtualCylinder virtualTile;
VirtualCylinder* VirtualCylinder::virtualCylinder = &virtualTile;
static void put(Cylinder& to, Item& item) { to.held.push_back(&item); item.parent = &to; }
static bool has(const Cylinder& c, const Item& item) { int n = 0; for (auto* i : c.held) { n += i == &item; } return n == 1; }
struct Game {
	struct { Tile* getTile(int) { return nullptr; } } map;
	uint32_t flags = 0;
	ReturnValue internalAddItem(Cylinder* to, Item* item, int, uint32_t) { put(*to, *item); return RETURNVALUE_NOERROR; }
	ReturnValue internalMoveItem(Cylinder* from, Cylinder* to, int, Item* item, uint32_t, Item** moved, uint32_t f)
	{
		flags = f;
		if (to->refuses) { return RETURNVALUE_NOTPOSSIBLE; } // the engine asks both sides before it moves anything
		for (size_t i = 0; i < from->held.size(); ++i) { if (from->held[i] == item) { from->held.erase(from->held.begin() + i); break; } }
		put(*to, *item);
		*moved = item;
		return RETURNVALUE_NOERROR;
	}
};
static Game g_game;
struct lua_State { Item* item; Cylinder* to; LuaDataType type; int64_t flags; int answer; }; // flags -1: not given; answer: -1 nil, 0, 1
static void lua_pushnil(lua_State* L) { L->answer = -1; }
struct LuaScriptInterface {
	template <typename T> static T** getRawUserdata(lua_State* L, int) { return &L->item; }
	template <typename T> static T* getUserdata(lua_State* L, int) { return dynamic_cast<T*>(L->to); }
	template <typename T> static T getNumber(lua_State* L, int, T other) { return L->flags < 0 ? other : static_cast<T>(L->flags); }
	static bool isUserdata(lua_State* L, int) { return L->to != nullptr; }
	static LuaDataType getUserdataType(lua_State* L, int) { return L->type; }
	static int getPosition(lua_State*, int) { return 0; }
	static void pushBoolean(lua_State* L, bool b) { L->answer = b; }
	static int luaItemMoveTo(lua_State* L);
};
%s
static int bad = 0;
static void want(bool ok, const char* what) { if (!ok) { ++bad; std::cout << "FAIL " << what << "\n"; } }
static const int64_t WHOLE = FLAG_NOLIMIT | FLAG_IGNOREBLOCKITEM | FLAG_IGNOREBLOCKCREATURE | FLAG_IGNORENOTMOVEABLE | FLAG_IGNOREAUTOSTACK; // stash.lua
static int move(Item* item, Cylinder& to, int64_t flags = WHOLE, LuaDataType type = LuaData_Container)
{
	lua_State L{item, &to, type, flags, -2};
	LuaScriptInterface::luaItemMoveTo(&L);
	return L.answer;
}
int main()
{
	Tile ground;
	Player player;
	Container backpack;
	put(player, backpack);
	{ // no locker opened: the inbox has no parent
		Inbox inbox;
		Item flask, piece;
		Container parcel;
		Item inside;
		put(inbox, flask); put(inbox, piece); put(inbox, parcel); put(parcel, inside);
		want(flask.isRemoved(), "the engine takes what lies in a closed inbox for removed");
		want(move(&flask, backpack) == 1 && has(backpack, flask) && !has(inbox, flask), "the item itself goes to the backpack");
		want((g_game.flags & FLAG_NOLIMIT) != 0, "the flags go on as they came");
		want(move(&flask, backpack) == 1 && has(backpack, flask), "a second press: still one");
		want(move(&parcel, backpack) == 1 && has(backpack, parcel) && has(parcel, inside), "a parcel goes with what it holds");
		backpack.refuses = true;
		want(move(&piece, backpack) == 0 && has(inbox, piece) && !has(backpack, piece), "a refused move leaves it in the inbox");
		backpack.refuses = false;
		// a player or a tile may take a part of a stack, and the engine would free the rest
		want(move(&piece, player, WHOLE, LuaData_Player) == -1 && has(inbox, piece) && !has(player, piece), "onto the player: nothing, as before");
		want(move(&piece, ground, WHOLE, LuaData_Tile) == -1 && has(inbox, piece), "onto a tile: nothing, as before");
		want(move(&piece, backpack, 0) == -1 && has(inbox, piece), "without FLAG_NOLIMIT (a part could move): nothing, as before");
		want(move(&piece, backpack, -1) == -1 && has(inbox, piece), "with the default flags (piles join, what is left over may be lost): nothing, as before");
		want(move(&piece, backpack, FLAG_NOLIMIT) == -1 && has(inbox, piece), "nor with FLAG_NOLIMIT alone");
		want(move(&piece, backpack, FLAG_NOLIMIT | FLAG_IGNOREAUTOSTACK) == 1 && has(backpack, piece), "the two flags alone do");
	}
	{ // only what lies in the inbox itself
		Player player; // its own: the items of the block before are gone
		Container backpack;
		put(player, backpack);
		Inbox inbox;
		Container bag;
		Item deep, gone;
		put(inbox, bag); put(bag, deep);
		want(move(&deep, backpack) == -1 && has(bag, deep), "an item in a bag of the inbox: as before");
		want(move(&gone, backpack) == -1 && !has(backpack, gone), "a removed item stays removed");
		want(move(nullptr, backpack) == -1, "no item");
	}
	{ // a locker was opened: as before
		Player player; // its own: the items of the block before are gone
		Container backpack;
		put(player, backpack);
		Inbox inbox;
		inbox.parent = &ground;
		Item a, b, c;
		put(inbox, a); put(inbox, b); put(inbox, c);
		want(move(&a, backpack) == 1 && has(backpack, a), "an open locker");
		want(move(&b, backpack, 0) == 1 && has(backpack, b), "an open locker, any flags");
		want(move(&c, player, WHOLE, LuaData_Player) == 1 && has(player, c), "an open locker, onto the player");
	}
	return bad ? 1 : 0;
}
"""

t = epc.Test('0119-inbox-without-a-locker.patch', epc.testskip.given('SRC_TREE', 'the real item:moveTo with stubs'))
t.check(sorted(t.files) == ['src/luascript.cpp'], 'files: %s' % sorted(t.files))
START = 'int LuaScriptInterface::luaItemMoveTo('
move = epc.function(t.source('src/luascript.cpp') if t.tree else '\n'.join(t.files['src/luascript.cpp'][0][1]) + '\n', START)
if t.tree:   # what the patch stands on: an inbox without a parent, and the one place that gives it one
    player = t.source('src/player.cpp')
    t.check('inbox->setParent(' in epc.function(player, 'DepotLocker* Player::getDepotLocker('), 'a locker gives the inbox its parent')
    t.check('return !parent || parent->isRemoved();' in t.source('src/item.h'), 'no parent is removed')
t.program('out of a closed inbox', CODE % move)
t.program('without the patch', CODE % t.undo(move, t.added, t.removed), good=False)   # the engine's own lines back in place
sys.exit(t.done())
