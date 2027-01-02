// Private creatures (src-patch 0122, O1354) on the whole engine: the real Game, Map, Tile, Player, Npc, Monster, Combat,
// ProtocolGame and Lua functions, linked with this file in place of otserv.cpp's main. No data folder, no database, no
// network: the players have a ProtocolGame without a connection, whose output buffer is read here.
// Built with -fno-access-control and run by private_creatures_patch_test.py with SRC_TREE=DIR.
#include <algorithm>
#include <cassert>
#include <chrono>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <unordered_map>
#include <unordered_set>
#include "otpch.h"
#include "game.h"
#include "npc.h"
#include "monster.h"
#include "monsters.h"
#include "player.h"
#include "protocolgame.h"
#include "outputmessage.h"
#include "combat.h"
#include "condition.h"
#include "luascript.h"
#include "configmanager.h"
#include "actions.h"
#include "chat.h"
#include "events.h"
#include "globalevent.h"
#include "movement.h"
#include "script.h"
#include "spells.h"
#include "talkaction.h"
#include "vocation.h"
#include "weapons.h"

extern Game g_game;
extern Monsters g_monsters;
extern LuaEnvironment g_luaEnvironment;
extern Actions* g_actions;
extern CreatureEvents* g_creatureEvents;
extern Chat* g_chat;
extern Events* g_events;
extern GlobalEvents* g_globalEvents;
extern Spells* g_spells;
extern TalkActions* g_talkActions;
extern MoveEvents* g_moveEvents;
extern Weapons* g_weapons;
extern Scripts* g_scripts;

static int fails = 0;
static void check(bool ok, const std::string& what)
{
	if (!ok) {
		++fails;
		std::cout << "FAIL " << what << std::endl;
	}
}

static const Position HERE(1000, 1000, 7), NEXT(1001, 1000, 7), SIDE(1000, 1001, 7), AWAY(1060, 1000, 7);
enum { GROUND = 100, TOP = 101, CHEST = 102, COIN = 103 };

static Group everyone, staff;
static Vocation vocation(0);

struct Client {
	std::shared_ptr<ProtocolGame> protocol;
	Player* player;

	// what was written since the last call
	std::string take()
	{
		std::string out;
		if (OutputMessage_ptr& buffer = protocol->getCurrentBuffer()) {
			out.assign(reinterpret_cast<const char*>(buffer->getBuffer()) + NetworkMessage::INITIAL_BUFFER_POSITION, buffer->getLength());
			buffer.reset();
		}
		return out;
	}
};

static std::string idBytes(const Creature* c)
{
	const uint32_t id = c->getID();
	return std::string(reinterpret_cast<const char*>(&id), 4);
}

static bool tells(const std::string& packets, const Creature* c)
{
	return packets.find(idBytes(c)) != std::string::npos || packets.find(c->getName()) != std::string::npos;
}

static Client login(const std::string& name, uint32_t guid, Group& group, const Position& pos)
{
	Client c;
	c.protocol = std::make_shared<ProtocolGame>(nullptr);
	c.player = new Player(c.protocol);
	c.player->incrementReferenceCounter();
	c.player->name = name;
	c.player->guid = guid;
	c.player->group = &group;
	c.player->vocation = &vocation;
	c.player->health = c.player->healthMax = 100;
	c.protocol->player = c.player;
	c.player->setID();
	g_game.addPlayer(c.player);
	// Game::placeCreature without the login events, which ask the database
	check(g_game.map.placeCreature(pos, c.player, false, false), name + " is placed");
	check(c.player->getPosition() == pos, name + " stands where it logs in");
	SpectatorVec spectators;
	g_game.map.getSpectators(spectators, pos, true);
	for (Creature* spectator : spectators) {
		if (spectator != c.player) {
			if (Player* other = spectator->getPlayer()) {
				other->sendCreatureAppear(c.player, pos, true);
			}
			if (spectator->chaosMeets(c.player)) {
				spectator->onCreatureAppear(c.player, true);
			}
		}
	}
	return c;
}

// The things of the tile as this client holds them, by the engine's own tile description order
static std::vector<const Thing*> clientTile(const Player* player, const Tile* tile)
{
	std::vector<const Thing*> out;
	if (tile->getGround()) {
		out.push_back(tile->getGround());
	}
	const TileItemVector* items = tile->getItemList();
	if (items) {
		for (auto it = items->getBeginTopItem(); it != items->getEndTopItem(); ++it) {
			out.push_back(*it);
		}
	}
	if (const CreatureVector* creatures = tile->getCreatures()) {
		for (auto it = creatures->rbegin(); it != creatures->rend(); ++it) {
			if (player->canSeeCreature(*it)) {
				out.push_back(*it);
			}
		}
	}
	if (items) {
		for (auto it = items->getBeginDownItem(); it != items->getEndDownItem(); ++it) {
			out.push_back(*it);
		}
	}
	return out;
}

// Every index the server would send or read for this client is the one the client holds
static void indexes(const Client& c, const Position& pos, const std::string& what)
{
	Tile* tile = g_game.map.getTile(pos);
	const auto things = clientTile(c.player, tile);
	for (size_t i = 0; i < things.size(); ++i) {
		if (const Creature* creature = things[i]->getCreature()) {
			check(tile->getClientIndexOfCreature(c.player, creature) == static_cast<int32_t>(i), what + ": index of a creature");
		} else {
			const Item* item = things[i]->getItem();
			check(tile->getStackposOfItem(c.player, item) == static_cast<int32_t>(i), what + ": index of an item");
			if (item != tile->getGround()) {
				check(g_game.internalGetThing(c.player, pos, i, 0, STACKPOS_USEITEM) == item, what + ": the item the client uses");
			}
		}
	}
}

static std::string lua(const std::string& code)
{
	lua_State* L = g_luaEnvironment.getLuaState();
	if (luaL_dostring(L, code.c_str())) {
		std::string error = lua_tostring(L, -1);
		lua_settop(L, 0);
		return "error: " + error;
	}
	lua_getglobal(L, "tostring");
	lua_insert(L, 1);
	if (lua_gettop(L) == 1) {
		lua_pushnil(L);
	}
	lua_settop(L, 2);
	lua_call(L, 1, 1);
	std::string out = lua_tostring(L, -1);
	lua_settop(L, 0);
	return out;
}

static std::string idOf(const Creature* c) { return std::to_string(c->getID()); }

int main()
{
	everyone.id = 1;
	staff.id = 6;
	staff.access = true;
	Item::items.items.resize(65536);
	for (size_t id = 0; id < Item::items.items.size(); ++id) {
		Item::items.items[id].id = id;
	}
	Item::items.items[GROUND].group = ITEM_GROUP_GROUND;
	Item::items.items[GROUND].name = "floor";
	Item::items.items[TOP].alwaysOnTop = true;
	Item::items.items[TOP].alwaysOnTopOrder = 1;
	Item::items.items[TOP].moveable = false;
	Item::items.items[CHEST].moveable = true;
	Item::items.items[COIN].moveable = true;

	g_luaEnvironment.initState();
	// the script systems, each without a script
	g_scripts = new Scripts();
	g_chat = new Chat();
	g_weapons = new Weapons();
	g_spells = new Spells();
	g_actions = new Actions();
	g_talkActions = new TalkActions();
	g_moveEvents = new MoveEvents();
	g_creatureEvents = new CreatureEvents();
	g_globalEvents = new GlobalEvents();
	g_events = new Events();
	g_game.setGameState(GAME_STATE_NORMAL);
	for (int x = 990; x <= 1070; ++x) {
		for (int y = 990; y <= 1010; ++y) {
			Tile* tile = new DynamicTile(x, y, 7);
			g_game.map.setTile(x, y, 7, tile);
			tile->internalAddThing(Item::CreateItem(GROUND));
		}
	}
	Tile* here = g_game.map.getTile(HERE);
	Tile* next = g_game.map.getTile(NEXT);
	Item* chest = Item::CreateItem(CHEST);
	Item* coin = Item::CreateItem(COIN);
	here->internalAddThing(Item::CreateItem(TOP));
	here->internalAddThing(chest);
	here->internalAddThing(coin);
	next->internalAddThing(Item::CreateItem(CHEST));

	Client friendly = login("Viewer", 11, everyone, SIDE);
	Client stranger = login("Stranger", 12, everyone, Position(999, 1000, 7));
	Client admin = login("Staff", 13, staff, Position(999, 1001, 7));
	Client distant = login("Distant", 14, everyone, AWAY);
	std::vector<Client*> all{&friendly, &stranger, &admin, &distant};
	const auto clear = [&]() { for (Client* c : all) { c->take(); } };
	clear();

	// 1. birth: only the viewer and staff are told, with the index of their own client
	{
		std::ofstream npcFile("data/npc/Figurehead.xml");
		npcFile << "<npc name=\"Figurehead\" walkinterval=\"0\" attackable=\"1\"><health now=\"100\" max=\"100\"/><look type=\"130\"/></npc>";
	}
	check(lua("return Game.createPrivateNpc('Figurehead', Position(1000, 1000, 7), {'Viewer'})") == "nil", "a name is no viewer");
	check(lua("return Game.createPrivateNpc('Figurehead', Position(1000, 1000, 7))") == "nil", "a list must be there");
	check(lua("npc = Game.createPrivateNpc('Figurehead', Position(1000, 1000, 7), {11}) return npc:getViewers()[1]") == "11", "created by guid");
	check(here->getCreatureCount() == 1, "it stands on the tile");
	Npc* npc = here->getCreatures()->front()->getNpc();
	check(npc && npc->isChaosPrivate(), "a private npc");
	std::string packets = friendly.take();
	check(packets.size() > 7 && static_cast<uint8_t>(packets[0]) == 0x6A && packets[6] == 2 && tells(packets, npc), "the viewer gets it on index 2");
	check(tells(admin.take(), npc), "staff gets it");
	check(stranger.take().empty(), "a stranger gets nothing, no arrival effect either");
	check(npc->spectators.count(friendly.player) == 1 && npc->spectators.count(stranger.player) == 0, "the npc knows its viewer only");
	for (Client* c : all) {
		indexes(*c, HERE, "under an npc, " + c->player->getName());
	}
	check(clientTile(stranger.player, here).size() == 4 && clientTile(friendly.player, here).size() == 5, "the two clients hold another tile");

	// 2. what goes on round it
	g_game.internalCreatureTurn(npc, DIRECTION_WEST);
	g_game.internalCreatureChangeOutfit(npc, npc->getDefaultOutfit());
	g_game.changeSpeed(npc, 20);
	g_game.addCreatureHealth(npc);
	g_game.changeLight(npc);
	g_game.updateCreatureWalkthrough(npc);
	g_game.updateCreatureType(npc);
	g_game.internalCreatureSay(npc, TALKTYPE_SAY, "only for you", false);
	stranger.player->sendUpdateTileCreature(npc);
	packets = friendly.take();
	check(tells(packets, npc) && packets.find("only for you") != std::string::npos, "the viewer sees it turn and hears it");
	check(stranger.take().empty(), "a stranger sees and hears nothing of it");
	stranger.player->sendUpdateTile(here, HERE);
	check(!tells(stranger.take(), npc), "a tile sent again does not carry it");

	// 3. it is nobody's obstacle, target or tool but its viewer's
	check(here->queryAdd(0, *stranger.player, 1, 0) == RETURNVALUE_NOERROR, "a stranger walks onto its tile");
	check(here->queryAdd(0, *friendly.player, 1, 0) != RETURNVALUE_NOERROR, "its viewer does not");
	check(here->queryAdd(0, *coin, 1, 0) == RETURNVALUE_NOERROR, "an item drops there");
	check(!here->getTopCreature() && !here->getBottomCreature() && !here->getTopVisibleCreature(nullptr) && !here->getBottomVisibleCreature(nullptr), "no script or rune finds it on the tile");
	check(here->getTopVisibleCreature(friendly.player) == npc && !here->getTopVisibleCreature(stranger.player), "a look finds it for its viewer");
	check(g_game.internalGetThing(stranger.player, HERE, 1, 0, STACKPOS_LOOK) == chest || g_game.internalGetThing(stranger.player, HERE, 1, 0, STACKPOS_LOOK) == coin, "a stranger looks at the item");
	g_game.playerLookInBattleList(stranger.player->getID(), npc->getID());
	g_game.playerSetAttackedCreature(stranger.player->getID(), npc->getID());
	check(!stranger.player->getAttackedCreature(), "no attack by its id");
	g_game.playerFollowCreature(stranger.player->getID(), npc->getID());
	check(!stranger.player->getFollowCreature(), "no follow by its id");
	g_game.playerSetAttackedCreature(friendly.player->getID(), npc->getID());
	check(!friendly.player->getAttackedCreature(), "its viewer does not attack it either");
	g_game.playerMoveCreature(friendly.player, npc, HERE, next);
	check(npc->getPosition() == HERE, "nobody pushes it");
	check(!tells(stranger.take(), npc), "no packet about it came of that");
	check(!g_game.getCreatureByName("Figurehead") && !g_game.getNpcByName("Figurehead"), "no search by its name");
	check(lua("return #Game.getSpectators(Position(1000, 1000, 7), false, false, 1, 1, 1, 1)") == "3", "getSpectators has the three players");
	check(lua("return #Tile(Position(1000, 1000, 7)):getCreatures() .. ' ' .. Tile(Position(1000, 1000, 7)):getCreatureCount()") == "0 0", "the tile lists");
	check(lua("return Npc(" + idOf(npc) + "):getName()") == "Figurehead", "its id finds it");

	// 4. no fight
	CombatDamage hit;
	hit.primary.type = COMBAT_FIREDAMAGE;
	hit.primary.value = -50;
	clear();
	check(!g_game.combatChangeHealth(stranger.player, npc, hit) && !g_game.combatChangeHealth(nullptr, npc, hit), "no damage");
	CombatParams params;
	params.combatType = COMBAT_FIREDAMAGE;
	params.impactEffect = 7;
	Combat::doTargetCombat(nullptr, npc, hit, params);
	Combat().doCombat(stranger.player, npc);
	npc->changeHealth(-1000);
	check(npc->getHealth() == npc->getMaxHealth(), "its health stays");
	check(Combat::canDoCombat(stranger.player, npc) != RETURNVALUE_NOERROR && Combat::canTargetCreature(friendly.player, npc) != RETURNVALUE_NOERROR, "no combat rule lets it through");
	check(Combat::canDoCombat(nullptr, npc) != RETURNVALUE_NOERROR, "a field without a caster neither");
	check(!npc->addCondition(Condition::createCondition(CONDITIONID_COMBAT, CONDITION_PARALYZE, 1000, 0)) && npc->conditions.empty(), "no condition");
	check(!npc->isAttackable(), "not attackable");
	check(stranger.take().empty() && friendly.take().empty(), "and no effect or number on any screen");

	// 5. a walk across it: every client holds the tiles the server thinks it holds
	check(g_game.internalMoveCreature(stranger.player, DIRECTION_EAST, 0) == RETURNVALUE_NOERROR && stranger.player->getPosition() == HERE, "the stranger steps onto it");
	for (Client* c : all) {
		indexes(*c, HERE, "npc and stranger on one tile, " + c->player->getName());
	}
	check(here->getClientIndexOfCreature(stranger.player, stranger.player) == 2, "its own index has no gap");
	check(!tells(stranger.take(), npc), "the walk does not carry it");
	check(g_game.internalMoveCreature(*npc, *next, FLAG_NOLIMIT) == RETURNVALUE_NOERROR, "the npc walks");
	check(tells(friendly.take(), npc) && stranger.take().empty(), "only its viewer sees the step");
	for (Client* c : all) {
		indexes(*c, HERE, "after its step, " + c->player->getName());
		indexes(*c, NEXT, "on its new tile, " + c->player->getName());
	}
	check(npc->spectators.count(stranger.player) == 0, "a stranger's steps do not wake it");

	// 6. viewers come and go
	clear();
	check(lua("return Npc(" + idOf(npc) + "):addViewer(Player(" + idOf(stranger.player) + "))") == "true", "addViewer");
	packets = stranger.take();
	check(!packets.empty() && static_cast<uint8_t>(packets[0]) == 0x6A && packets[6] == 1 && tells(packets, npc), "it appears on index 1");
	check(packets.find(std::string("\x83", 1)) != 0 && friendly.take().empty() && admin.take().empty(), "nobody else gets a packet");
	check(npc->spectators.count(stranger.player) == 1, "the npc meets the new viewer");
	check(lua("return Npc(" + idOf(npc) + "):addViewer(12)") == "true" && stranger.take().empty(), "twice sends nothing");
	g_game.playerFollowCreature(stranger.player->getID(), npc->getID());
	check(stranger.player->getFollowCreature() == npc, "a viewer may follow it");
	stranger.player->setShopOwner(npc, -1, -1);
	npc->addShopPlayer(stranger.player);
	stranger.take();
	check(lua("return Npc(" + idOf(npc) + "):removeViewer(12)") == "true", "removeViewer");
	packets = stranger.take();
	check(packets.size() >= 7 && packets.substr(0, 3) == std::string("\x6C\xFF\xFF", 3) && packets.substr(3, 4) == idBytes(npc), "it leaves by its id");
	check(packets.find(idBytes(npc), 7) == std::string::npos, "and is not named again");
	int32_t buy, sell;
	check(!stranger.player->getFollowCreature() && !stranger.player->getShopOwner(buy, sell), "the follow and the shop end");
	check(npc->spectators.count(stranger.player) == 0 && friendly.take().empty() && admin.take().empty(), "the others notice nothing");
	check(lua("return Npc(" + idOf(npc) + "):removeViewer(13)") == "true" && admin.take().empty(), "staff keeps it, list or not");
	check(lua("return Npc(" + idOf(npc) + "):setViewers({11, 14})") == "true" && distant.take().empty(), "a viewer out of sight gets nothing yet");
	check(lua("return Npc(" + idOf(npc) + "):setViewers({11, 0})") == "false" && lua("return #Npc(" + idOf(npc) + "):getViewers()") == "2", "a wrong list changes nothing");
	check(g_game.internalTeleport(distant.player, Position(1002, 1001, 7)) == RETURNVALUE_NOERROR && tells(distant.take(), npc), "it is there when the viewer comes");
	check(npc->spectators.count(distant.player) == 1, "and the npc meets them");
	check(g_game.internalTeleport(distant.player, AWAY) == RETURNVALUE_NOERROR && npc->spectators.count(distant.player) == 0, "and lets them go");

	// 7. a public creature can never be hidden, a player neither
	Npc* publicNpc = new Npc("Towner");
	publicNpc->name = "Towner";
	check(g_game.placeCreature(publicNpc, Position(1003, 1000, 7)), "a public npc");
	check(tells(stranger.take(), publicNpc) && tells(friendly.take(), publicNpc), "everybody sees it");
	check(lua("return Npc(" + idOf(publicNpc) + "):setViewers({11})") == "false" && lua("return Npc(" + idOf(publicNpc) + "):getViewers()") == "nil", "no list on a public npc");
	check(lua("return Npc(" + idOf(publicNpc) + "):addViewer(11)") == "false" && !friendly.player->makeChaosPrivate(ChaosViewers::List()), "nor later, nor on a player");
	check(publicNpc->spectators.count(stranger.player) == 1 && publicNpc->spectators.count(friendly.player) == 1, "it meets everybody");

	// 8. monsters: a private one stands, a public one of a fight next to it does not care
	MonsterType& type = g_monsters.monsters["ashling"];
	type.name = "Ashling";
	type.nameDescription = "an ashling";
	type.info.health = type.info.healthMax = 100;
	type.info.isHostile = type.info.isAttackable = type.info.pushable = true;
	type.info.canPushCreatures = true;
	type.info.baseSpeed = 200;
	clear();
	check(lua("boss = Game.createPrivateMonster('Ashling', Position(1002, 1002, 7), {Player(" + idOf(friendly.player) + ")}) return #boss:getViewers()") == "1", "a private monster");
	Monster* boss = g_game.map.getTile(Position(1002, 1002, 7))->getCreatures()->front()->getMonster();
	check(tells(friendly.take(), boss) && stranger.take().empty(), "the viewer sees it");
	check(!boss->isAttackable() && boss->targetList.empty() && boss->friendList.empty() && boss->isIdle, "it has no targets and rests");
	check(!boss->selectTarget(friendly.player) && !boss->getAttackedCreature(), "a script cannot set one");
	Monster* wild = new Monster(&type);
	check(g_game.placeCreature(wild, Position(1003, 1002, 7)), "a public monster");
	check(!wild->isOpponent(boss) && !wild->isFriend(boss) && !boss->isOpponent(wild), "the two do not know each other");
	check(std::find(wild->friendList.begin(), wild->friendList.end(), boss) == wild->friendList.end(), "not in its lists");
	check(!wild->setMaster(boss) && !boss->setMaster(friendly.player) && boss->summons.empty() && friendly.player->summons.empty(), "no summon, no master");
	Monster::pushCreatures(boss->getTile());
	check(boss->getHealth() == 100 && boss->getPosition() == Position(1002, 1002, 7), "a monster that pushes leaves it");
	check(boss->getTile()->queryAdd(0, *wild, 1, 0) == RETURNVALUE_NOERROR, "a monster walks through it");
	check(g_game.combatBlockHit(hit, boss, friendly.player, false, false, false), "its hit is blocked");

	// 9. the end: gone for those who had it, no word for the others, nothing on the ground
	clear();
	const size_t things = boss->getTile()->getThingCount();
	Tile* bossTile = boss->getTile();
	const std::string bossId = idBytes(boss), npcId = idBytes(npc);
	check(g_game.removeCreature(boss) && g_game.removeCreature(npc), "removed");
	packets = friendly.take();
	check(packets.find(bossId) != std::string::npos && packets.find(npcId) != std::string::npos, "the viewer loses both");
	packets = stranger.take();
	check(packets.find(bossId) == std::string::npos && packets.find(npcId) == std::string::npos, "a stranger hears no id");
	check(bossTile->getThingCount() == things - 1, "no corpse");
	for (Client* c : all) {
		indexes(*c, HERE, "at the end, " + c->player->getName());
		indexes(*c, NEXT, "at the end, " + c->player->getName());
	}

	std::cout << (fails ? "private_creatures_world_test: failed" : "private_creatures_world_test: OK") << std::endl;
	std::cout.flush();
	std::_Exit(fails ? 1 : 0); // no teardown of a world without its services
}
