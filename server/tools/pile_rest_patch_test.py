#!/usr/bin/env python3
"""Guard for engine src-patch 0120: what is left over when a move fills a pile is never lost.

Game::internalMoveItem added the rest at the index of the pile it had filled, and Container::addThing drops an item whose index
lies past the container's nominal size. Applies the patch on its own context; with SRC_TREE=DIR (a base server folder with every
src-patch applied) it runs the real internalMoveItem on the real container functions and counts every unit in a source and a
destination before and after, so a lost unit and a doubled one both show. The function without the fix must fail.
Run: python3 -I server/tools/pile_rest_patch_test.py"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_patch_check as epc  # noqa: E402

CODE = r"""
#include <algorithm>
#include <cstdint>
#include <deque>
#include <iostream>
#include <map>
#include <memory>
#include <string>
#include <vector>
enum { FLAG_NOLIMIT = 1, FLAG_IGNOREBLOCKITEM = 2, FLAG_IGNOREBLOCKCREATURE = 4, FLAG_CHILDISOWNER = 8, FLAG_IGNORENOTMOVEABLE = 64, FLAG_IGNOREAUTOSTACK = 128 };
enum { INDEX_WHEREEVER = -1, MAP_MAX_LAYERS = 16 };
enum ReturnValue { RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE, RETURNVALUE_CONTAINERNOTENOUGHROOM, RETURNVALUE_NOTENOUGHROOM, RETURNVALUE_NEEDEXCHANGE };
static bool hasBitSet(uint32_t flag, uint32_t flags) { return (flags & flag) != 0; }
struct Item; struct Container; struct Player; struct Tile; struct Position {};
struct Creature { Player* getPlayer() { return nullptr; } };
struct Player : Creature {};
struct Thing { virtual ~Thing() = default; virtual Item* getItem() { return nullptr; } virtual const Item* getItem() const { return nullptr; } };
struct Cylinder : virtual Thing {
	virtual ReturnValue queryAdd(int32_t, const Thing&, uint32_t, uint32_t, Creature* = nullptr) const = 0;
	virtual ReturnValue queryMaxCount(int32_t, const Thing&, uint32_t, uint32_t&, uint32_t) const = 0;
	virtual ReturnValue queryRemove(const Thing&, uint32_t, uint32_t, Creature* = nullptr) const { return RETURNVALUE_NOERROR; }
	virtual Cylinder* queryDestination(int32_t&, const Thing&, Item**, uint32_t&) = 0;
	virtual void addThing(Thing* thing) { addThing(0, thing); }
	virtual void addThing(int32_t, Thing*) = 0;
	virtual void updateThing(Thing*, uint16_t, uint32_t) = 0;
	virtual void removeThing(Thing*, uint32_t) = 0;
	virtual int32_t getThingIndex(const Thing*) const = 0;
	virtual void postAddNotification(Thing*, const Cylinder*, int32_t) {}
	virtual void postRemoveNotification(Thing*, const Cylinder*, int32_t) {}
	virtual Cylinder* getParent() const { return nullptr; }
	virtual Tile* getTile() { return nullptr; }
};
struct Tile : Cylinder {};
static int alive = 0;
struct Item : virtual Thing {
	Item(uint16_t id, uint32_t n, bool pile = true) : id(id), n(n), pile(pile) { ++alive; }
	~Item() override { --alive; }
	uint16_t id; uint32_t n; bool pile; Cylinder* parent = nullptr;
	Item* getItem() override { return this; }
	const Item* getItem() const override { return this; }
	virtual Container* getContainer() { return nullptr; }
	Cylinder* getParent() const { return parent; }
	void setParent(Cylinder* p) { parent = p; }
	bool isRemoved() const { return !parent; }
	bool isStackable() const { return pile; }
	bool equals(const Item* o) const { return o && o->id == id; }
	uint16_t getID() const { return id; }
	void setID(uint16_t i) { id = i; }
	uint16_t getItemCount() const { return n; }
	void setItemCount(uint32_t c) { n = c; }
	void setSubType(uint32_t c) { n = c; }
	uint32_t getWeight() const { return n; }
	int32_t getDuration() const { return 0; }
	Item* clone() const { return new Item(id, n, pile); }
};
struct VirtualCylinder { static Cylinder* virtualCylinder; };
Cylinder* VirtualCylinder::virtualCylinder = nullptr;
struct Container : Item, Cylinder {
	explicit Container(uint32_t size, uint16_t id = 1988) : Item(id, 1, false), maxSize(size) {}
	~Container() override { for (Item* i : itemlist) { delete i; } }
	std::deque<Item*> itemlist;
	uint32_t maxSize; bool unlocked = true; int64_t weight = 0;
	Item* getItem() override { return this; }
	const Item* getItem() const override { return this; }
	Container* getContainer() override { return this; }
	uint32_t capacity() const { return maxSize; }
	size_t size() const { return itemlist.size(); }
	Cylinder* getParent() const override { return Item::parent; }
	void updateItemWeight(int32_t d) { weight += d; }
	void onAddContainerItem(Item*) {}
	void onUpdateContainerItem(uint32_t, Item*, Item*) {}
	void onRemoveContainerItem(uint32_t, Item*) {}
	Item* getItemByIndex(size_t i) const { return i < itemlist.size() ? itemlist[i] : nullptr; }
	int32_t getThingIndex(const Thing* t) const override { for (size_t i = 0; i < itemlist.size(); ++i) { if (itemlist[i] == t) { return i; } } return -1; }
	ReturnValue queryAdd(int32_t index, const Thing&, uint32_t, uint32_t flags, Creature* = nullptr) const override
	{ return !hasBitSet(FLAG_NOLIMIT, flags) && index == INDEX_WHEREEVER && size() >= capacity() ? RETURNVALUE_CONTAINERNOTENOUGHROOM : RETURNVALUE_NOERROR; }
	ReturnValue queryMaxCount(int32_t index, const Thing& thing, uint32_t count, uint32_t& maxQueryCount, uint32_t flags) const override;
	Cylinder* queryDestination(int32_t& index, const Thing& thing, Item** destItem, uint32_t& flags) override;
	void addThing(int32_t index, Thing* thing) override;
	void updateThing(Thing* thing, uint16_t itemId, uint32_t count) override;
	void removeThing(Thing* thing, uint32_t count) override;
};
struct Events {
	ReturnValue eventPlayerOnMoveItem(Player*, Item*, uint32_t, const Position&, const Position&, Cylinder*, Cylinder*) { return RETURNVALUE_NOERROR; }
	void eventPlayerOnItemMoved(Player*, Item*, uint32_t, const Position&, const Position&, Cylinder*, Cylinder*) {}
};
static Events events, *g_events = &events;
struct Game {
	std::map<Tile*, Container*> browseFields;
	void startDecay(Item*) {}
	void stopDecay(Item*) {}
	std::vector<Item*> released; // the engine frees them later, not inside the move
	~Game() { for (Item* i : released) { delete i; } }
	void ReleaseItem(Item* item) { released.push_back(item); }
	ReturnValue internalMoveItem(Cylinder* fromCylinder, Cylinder* toCylinder, int32_t index, Item* item, uint32_t count, Item** _moveItem, uint32_t flags = 0,
		Creature* actor = nullptr, Item* tradeItem = nullptr, const Position* fromPos = nullptr, const Position* toPos = nullptr);
};
%s
static int bad = 0;
static void want(bool ok, const std::string& what) { if (!ok && ++bad <= 12) { std::cout << "FAIL " << what << "\n"; } }
static const uint32_t DEFAULTS = FLAG_NOLIMIT | FLAG_IGNOREBLOCKITEM | FLAG_IGNOREBLOCKCREATURE | FLAG_IGNORENOTMOVEABLE; // item:moveTo without flags
static uint32_t units(const Container& c, uint16_t id) { uint32_t n = 0; for (auto* i : c.itemlist) { n += i->id == id ? i->n : 0; } return n; }
static std::string look(const Container& c) { std::string s; for (auto* i : c.itemlist) { if (i->id == 7) { s += (s.empty() ? "" : "+") + std::to_string(i->n); } } return s; }
struct Case {
	Container from{30}, to;
	Item* item;
	// a pile of `there` with `before` other things in front of it, in a container of `size`; `pile` comes from elsewhere
	Case(uint32_t size, uint32_t before, uint32_t there, uint32_t pile) : to(size)
	{
		if (there) { to.Container::addThing(-1, new Item(7, there)); }
		for (uint32_t i = 0; i < before; ++i) { to.Container::addThing(-1, new Item(9, 1, false)); }
		from.Container::addThing(-1, item = new Item(7, pile));
	}
	ReturnValue move(uint32_t count, uint32_t flags, int32_t index = INDEX_WHEREEVER) { Item* moved = nullptr; Game g; return g.internalMoveItem(&from, &to, index, item, count, &moved, flags); }
};
int main()
{
	{	// the loss: 60 past the last nominal place of 20, 70 come
		Case c(20, 20, 60, 70);
		want(c.move(70, DEFAULTS) == RETURNVALUE_NOERROR && units(c.to, 7) == 130 && units(c.from, 7) == 0, "60 + 70 past the nominal size: 130, not " + std::to_string(units(c.to, 7)));
		want(look(c.to) == "30+100" && c.to.weight == 150, "a full pile and the rest: " + look(c.to));
	}
	{	Case c(20, 45, 99, 100);
		want(c.move(100, FLAG_NOLIMIT) == RETURNVALUE_NOERROR && units(c.to, 7) == 199, "99 + 100 far past it: 199, not " + std::to_string(units(c.to, 7))); }
	{	Case c(30, 30, 60, 70); // the inbox (30 places), as a lost house and the mailbox fill it
		want(c.move(70, FLAG_NOLIMIT) == RETURNVALUE_NOERROR && units(c.to, 7) == 130, "the 31st thing of an inbox: 130, not " + std::to_string(units(c.to, 7))); }
	{	Case c(20, 20, 60, 70); // a part of the pile
		want(c.move(50, DEFAULTS) == RETURNVALUE_NOERROR && units(c.to, 7) == 110 && units(c.from, 7) == 20, "50 of the 70: 110 there and 20 left"); }
	// what was right stays as it was
	{	Case c(20, 20, 60, 40);
		want(c.move(40, DEFAULTS) == RETURNVALUE_NOERROR && look(c.to) == "100" && units(c.from, 7) == 0, "all of it fits: one full pile, no other"); }
	{	Case c(20, 5, 60, 70);
		want(c.move(70, DEFAULTS) == RETURNVALUE_NOERROR && look(c.to) == "30+100" && c.to.itemlist.front()->id == 7, "within the nominal size: the rest in front, as before"); }
	{	Case c(20, 20, 60, 70);
		want(c.move(70, DEFAULTS | FLAG_IGNOREAUTOSTACK) == RETURNVALUE_NOERROR && look(c.to) == "70+60", "no joining asked for: two piles"); }
	{	Case c(20, 20, 0, 70);
		want(c.move(70, DEFAULTS) == RETURNVALUE_NOERROR && look(c.to) == "70", "no pile to join: one whole pile"); }
	for (int32_t index : {0, 5, 20, 254, 255}) {	// a hand (flags 0) onto a place of an overfull bag: only what the pile still takes, the rest stays
		Case c(20, 20, 60, 70);
		c.move(70, 0, index);
		want(units(c.to, 7) + units(c.from, 7) == 130, "by hand onto place " + std::to_string(index) + ": 130 in both");
	}
	int moves = 0;
	for (uint32_t size : {1, 8, 20}) for (uint32_t before : {0, 1, 7, 8, 19, 20, 21, 40}) for (uint32_t there : {0, 1, 50, 99, 100}) for (uint32_t pile : {1, 50, 99, 100})
		for (uint32_t count : {1u, pile}) for (uint32_t flags : {0u, 1u, DEFAULTS, 129u}) {
			const int was = alive;
			{
				Case c(size, before, there, pile);
				const ReturnValue ret = c.move(count, flags);
				const uint32_t to = units(c.to, 7), from = units(c.from, 7);
				const std::string at = std::to_string(there) + " + " + std::to_string(count) + " of " + std::to_string(pile) + ", " + std::to_string(before) + " before it in " + std::to_string(size) + ", flags " + std::to_string(flags);
				want(to + from == there + pile, at + ": the sum is " + std::to_string(to + from));
				want(ret != RETURNVALUE_NOERROR || to == there + count, at + ": answered done, " + std::to_string(to) + " arrived");
				want(units(c.to, 9) == before && c.to.weight == before + to, at + ": the others and the weight");
				for (auto* i : c.to.itemlist) { want(i->n >= 1 && i->n <= 100 && i->parent == &c.to, at + ": a pile of 1 to 100 that knows its container"); }
				++moves;
			}
			want(alive == was, "no thing left behind");
		}
	std::cout << (bad ? "FAIL " : "") << moves << " moves counted, " << bad << " wrong checks in all\n";
	return bad ? 1 : 0;
}
"""

t = epc.Test('0120-rest-of-a-joined-pile.patch', epc.testskip.given('SRC_TREE', 'the real moves with stubs'))
t.check(sorted(t.files) == ['src/game.cpp'], 'files: %s' % sorted(t.files))
if t.tree:
    box = t.source('src/container.cpp')
    parts = [epc.function(box, s) for s in ('ReturnValue Container::queryMaxCount(', 'Cylinder* Container::queryDestination(', 'void Container::addThing(int32_t',
                                            'void Container::updateThing(', 'void Container::removeThing(')]
    move = epc.function(t.source('src/game.cpp'), 'ReturnValue Game::internalMoveItem(Cylinder* fromCylinder')
    t.program('the rest of a joined pile', CODE.replace('%s', '\n'.join(parts + [move])))
    t.program('without the patch', CODE.replace('%s', '\n'.join(parts + [t.undo(move, t.added, t.removed)])), good=False)   # the engine's own line back in place
sys.exit(t.done())
