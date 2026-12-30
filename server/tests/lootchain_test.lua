-- Run from the server/ folder: luajit tests/lootchain_test.lua (and lua5.3; CI runs both)
-- O869 (owner 2026-12-05, the lean loot chain): the loot filter glue (lootfilter.lua) on a mocked engine. One decision per item
-- at the snapshot (2.5): "sell" sold at once, "hide" / "show" / "explode" held back from the auto steps, "loot" taken by the
-- autoloot pickup (3.5); what nobody takes stays in the loot bag (the fallback). The explosion asks F.flies. The filter is free
-- (no store unlock), the presets set the routes, the filter code is exported and imported through the opcode.

local checks = 0
local function ok(v, m)
	checks = checks + 1
	if not v then
		error("FAIL " .. (m or "?"), 2)
	end
end
local function eq(a, b, m)
	ok(a == b, (m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- engine mock
CONST_SLOT_BACKPACK = 3
MESSAGE_INFO_DESCR = 22
WEAPON_AMMO = 6
local queue, callbacks, creatureEvents = {}, {}, {}
function addEvent(fn, ms, ...) queue[#queue + 1] = {fn = fn, args = {...}} return #queue end
EventCallback = {register = function(self, prio)
	callbacks[#callbacks + 1] = {prio = prio, onDropLoot = self.onDropLoot, onItemMoved = self.onItemMoved}
	self.onDropLoot, self.onItemMoved = nil, nil
end}
function CreatureEvent(name)
	local e = {name = name}
	function e:type(t) self.kind = t end
	function e:register() creatureEvents[self.name] = self end
	return e
end
function Position(x, y, z) return {x = x, y = y, z = z} end

-- item types: id -> facts
local TYPES = {
	[1987] = {name = "bag", container = true, cap = 8},
	[1988] = {name = "backpack", container = true, cap = 40},
	[6068] = {name = "sack of loot", container = true, cap = 60, corpse = true},
	[2400] = {name = "sword", weapon = 1},
	[2401] = {name = "axe", weapon = 3},
	[2402] = {name = "club", weapon = 2},
	[7618] = {name = "health potion", fluid = true, stackable = true},
	[3976] = {name = "worm", stackable = true},
	[2148] = {name = "gold coin", stackable = true},
	[29856] = {name = "orb of chaos", stackable = true},
	[2229] = {name = "skull"},
	[2392] = {name = "fire sword", weapon = 1},
	[1770] = {name = "heavy stone", fixed = true},
}
function ItemType(id)
	local t = TYPES[id] or {name = "thing"}
	return {
		getId = function() return TYPES[id] and id or 0 end, getClientId = function() return id + 100000 end,
		getName = function() return t.name end, isContainer = function() return t.container == true end,
		isCorpse = function() return t.corpse == true end, isRune = function() return false end,
		getAmmoType = function() return 0 end, isFluidContainer = function() return t.fluid == true end,
		getWeaponType = function() return t.weapon or 0 end, getArmor = function() return 0 end,
		getSlotPosition = function() return 0 end, isStackable = function() return t.stackable == true end,
		isPickupable = function() return t.fixed ~= true end,
	}
end

local tiles = {}
local function key(p) return p.x .. "," .. p.y .. "," .. p.z end
function Tile(p)
	return tiles[key(p)]
end
local function newTile(x, y, z)
	local t = {pos = Position(x, y, z), items = {}}
	function t:getItems() local out = {} for i, v in ipairs(self.items) do out[i] = v end return out end
	tiles[key(t.pos)] = t
	return t
end

local Item = {}
Item.__index = Item
local function detach(item)
	local p = item.parent
	if p then
		for i, v in ipairs(p.items) do
			if v == item then
				table.remove(p.items, i)
				break
			end
		end
	end
	item.parent = nil
end
local function newItem(id, count, attrs, owner)
	return setmetatable({id = id, count = count or 1, attrs = attrs or {}, items = {}, owner = owner or 0}, Item)
end
function Item:getId() return self.id end
function Item:getType() return ItemType(self.id) end
function Item:getCount() return self.count end
function Item:getWeight() return 100 * self.count end
function Item:getActionId() return 0 end
function Item:getName() return ItemType(self.id):getName() end
function Item:getCustomAttribute(k) return self.attrs[k] end
function Item:setCustomAttribute(k, v) self.attrs[k] = v end
function Item:removeCustomAttribute(k) self.attrs[k] = nil end
function Item:isContainer() return (TYPES[self.id] or {}).container == true end
function Item:getItems() local out = {} for i, v in ipairs(self.items) do out[i] = v end return out end
function Item:getSize() return #self.items end
function Item:getCapacity() return (TYPES[self.id] or {}).cap or 0 end
function Item:getCorpseOwner() return self.owner end
function Item:getPosition()
	local p = self
	while p.parent do p = p.parent end
	return p.pos or Position(0, 0, 0)
end
function Item:remove() detach(self) self.removed = true return true end
function Item:moveTo(target)
	if target.full then
		return false
	end
	if target.isContainer and target:isContainer() and #target.items >= target:getCapacity() then
		return false
	end
	detach(self)
	target.items[#target.items + 1] = self
	self.parent = target
	return true
end
local function put(container, item)
	container.items[#container.items + 1] = item
	item.parent = container
	return item
end

local spectators = {}
Game = {getSpectators = function() return spectators end, createItem = function(id, count, pos)
	local t = Tile(pos)
	local it = newItem(id, count)
	put(t, it)
	return it
end}

local players = {}
function Player(id)
	if type(id) == "table" then return id end
	return players[id]
end
local PlayerMT = {}
PlayerMT.__index = PlayerMT
function PlayerMT:getId() return self.id end
function PlayerMT:getGuid() return self.id + 1000 end
function PlayerMT:getStorageValue(k) return self.st[k] or -1 end
function PlayerMT:setStorageValue(k, v) self.st[k] = v end
function PlayerMT:getFreeCapacity() return self.cap or 100000 end
function PlayerMT:isPremium() return false end
function PlayerMT:getParty() return nil end
function PlayerMT:getPosition() return self.pos end
function PlayerMT:getSlotItem(slot) return slot == CONST_SLOT_BACKPACK and self.bp or nil end
function PlayerMT:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
function PlayerMT:sendCancelMessage(text) self.msgs[#self.msgs + 1] = text end
function PlayerMT:registerEvent() end
local function newPlayer(id)
	local bp = newItem(1988)
	local p = setmetatable({id = id, st = {[7100508] = 1}, -- O1310: the hint of the first corpse said already; its own section takes the mark off
		 msgs = {}, bp = bp, pos = Position(100, 101, 7)}, PlayerMT)
	players[id] = p
	return p
end

-- ---------------------------------------------------------------- load the glue
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
local sent = {}
Chaos.send = function(p, op, action, data) sent[#sent + 1] = {to = p.id, op = op, action = action, data = data} end
Chaos.t = function(_, f, ...) if select("#", ...) > 0 then return string.format(f, ...) end return f end
Chaos.tx = function(_, t) return t end
Chaos.lang = function() return "en" end

-- the other steps of the chain this test stands in for
local world = {explodes = true}
ChaosLootExplosion = {
	mustExplodeItem = function(item)
		return world.explodes and (ChaosRarity.rank(item.attrs.rarity or 0) >= 5 or item.attrs.chaos_unique ~= nil)
	end,
	explodesFor = function() return world.explodes end,
}
local PRICE = {[3976] = 10, [2400] = 50, [2401] = 60, [2402] = 70, [2229] = 0}
local sales = {}
ChaosAutoSell = {
	listSet = function(p) return p.sellList or {} end,
	sellable = function(item) return (PRICE[item.id] or 0) > 0 end,
	sellItems = function(owner, items)
		local gold, left = 0, {}
		for _, it in ipairs(items) do
			if (PRICE[it.id] or 0) > 0 then
				gold = gold + PRICE[it.id] * it.count
				sales[#sales + 1] = it.id
				it:remove()
			else
				left[#left + 1] = it
			end
		end
		owner.bank = (owner.bank or 0) + gold
		return gold, left
	end,
}

dofile("data/scripts/chaos/lootfilter.lua")
local F = ChaosLootFilter
local cfg = ChaosLootFilterConfig
table.sort(callbacks, function(a, b) return a.prio < b.prio end)
local drops = {}
for _, c in ipairs(callbacks) do
	if c.onDropLoot then
		drops[#drops + 1] = c.prio
	end
end
eq(table.concat(drops, ","), "2.5,3.5,4.5,99", "the filter's three steps and the hint (O1310)")

local monster = {getName = function() return "Demon" end, getOutfit = function() return {lookType = 35} end,
	getType = function() return nil end}
local function chain(corpse)
	for _, c in ipairs(callbacks) do
		if c.onDropLoot then
			c.onDropLoot(monster, corpse)
		end
	end
end
local function where(item, corpse, p)
	if item.removed then return "sold" end
	if item.parent == corpse then return "bag" end
	if item.parent == p.bp then return "backpack" end
	return tostring(item.parent and item.parent.id)
end

local tile = newTile(100, 100, 7)
local function kill(p, contents)
	local corpse = put(tile, newItem(6068, 1, {}, p.id))
	local made = {}
	for i, c in ipairs(contents) do
		made[i] = put(corpse, newItem(c[1], c[2] or 1, c[3]))
	end
	chain(corpse)
	return corpse, made
end

-- 1. the defaults: orbs and materials go to the backpack; gear Rare and below, supplies and junk stay in the bag; Legendary flies
local p = newPlayer(1)
local corpse, it = kill(p, {{2400, 1, {rarity = 1}}, {7618, 3}, {29856, 2}, {2401, 1, {rarity = 4}}, {2402, 1, {rarity = 5}},
	{3976, 4}, {2392, 1, {rarity = 3}}})
eq(where(it[1], corpse, p), "bag", "Common gear: stays in bag by default")
eq(where(it[2], corpse, p), "bag", "potions: stay in bag by default")
eq(where(it[3], corpse, p), "backpack", "orbs: to the backpack by default, no pouch needed (O1195)")
eq(where(it[4], corpse, p), "bag", "Rare: stays in bag by default")
eq(where(it[5], corpse, p), "bag", "Legendary: back in the bag for the explosion")
eq(where(it[6], corpse, p), "bag", "junk: stays in the bag (the fallback)")
eq(where(it[7], corpse, p), "bag", "Magic gear: stays in bag by default")
eq(#tile.items, 1, "the hold bags are gone, only the corpse lies there")
ok(not F.flies(it[4], corpse), "default Rare stays in bag (does not fly)")
ok(F.flies(it[5], corpse), "the Legendary flies")
ok(not F.flies(it[6], corpse), "the junk does not")
ok(not F.allowsAutoLoot(p, it[1], corpse), "allowsAutoLoot refuses Common under coins-only defaults")
ok(not F.allowsAutoLoot(p, it[4], corpse), "allowsAutoLoot refuses Rare under coins-only defaults")
local killMsg
for _, s in ipairs(sent) do
	if s.action == "kill" then killMsg = s end
end
do -- O1195: the essences, socket runes, tree jewels, vault keys and gems are materials: to the backpack too
	local pm = newPlayer(77)
	local corpseM, mats = kill(pm, {{60001, 1}, {60031, 1}, {60401, 1}, {51923, 1}})
	for i, name in ipairs({"an essence", "a socket rune", "a tree jewel", "a vault key"}) do
		eq(where(mats[i], corpseM, pm), "backpack", name .. ": to the backpack by default")
	end
end
ok(killMsg and #killMsg.data.items == 7, "the loot row lists every item of the kill")
eq(p:getStorageValue(Chaos.storage.shopRarityAutoloot), -1, "no store unlock was needed")

-- 1b. explicit autoloot routes: basics and gear below Rare autolooted, Rare explodes
p.st[cfg.routeStorage] = F.packRoutes({supplies = "loot", materials = "loot", orbs = "loot", other = "show",
	common = "loot", uncommon = "loot", magic = "loot", rare = "explode"})
corpse, it = kill(p, {{2400, 1, {rarity = 1}}, {7618, 3}, {29856, 2}, {2401, 1, {rarity = 4}}, {2402, 1, {rarity = 5}},
	{3976, 4}, {2392, 1, {rarity = 3}}})
eq(where(it[1], corpse, p), "backpack", "Common gear: autolooted when configured")
eq(where(it[2], corpse, p), "backpack", "potions: autolooted when configured")
eq(where(it[3], corpse, p), "backpack", "orbs: autolooted when configured")
eq(where(it[4], corpse, p), "bag", "Rare: held back, back in the bag for the explosion")
eq(where(it[7], corpse, p), "backpack", "Magic gear: autolooted when configured")
ok(F.flies(it[4], corpse), "the explosion is told: the Rare flies")
ok(F.allowsAutoLoot(p, it[1], corpse), "allowsAutoLoot permits Common when configured to loot")
ok(not F.allowsAutoLoot(p, it[4], corpse), "allowsAutoLoot refuses Rare when configured to explode")
local named = false
for _, m in ipairs(p.msgs) do
	named = named or (m:find("^Autoloot: ") and m:find("[Common] sword", 1, true) ~= nil)
end
ok(named, "one autoloot line names the gear")

-- 2. a full backpack: the loot stays in the bag, nothing is lost
p.bp.full = true
p.msgs = {}
corpse, it = kill(p, {{2400, 1, {rarity = 2}}, {7618, 1}})
eq(where(it[1], corpse, p), "bag", "no room: the Uncommon stays in the bag")
eq(where(it[2], corpse, p), "bag", "no room: the potion stays in the bag")
ok(p.msgs[#p.msgs]:find("left in the loot bag", 1, true), "the player is told")
p.bp.full = nil

-- 3. inside an instance (nothing flies): Rare set to explode and Legendary are looted (O756), default Rare stays in bag
world.explodes = false
corpse, it = kill(p, {{2401, 1, {rarity = 4}}, {2402, 1, {rarity = 10}}})
eq(where(it[1], corpse, p), "backpack", "instance: Rare set to explode is looted")
eq(where(it[2], corpse, p), "backpack", "instance: the Divine is looted")
p.st[cfg.routeStorage] = -1
corpse, it = kill(p, {{2401, 1, {rarity = 4}}})
eq(where(it[1], corpse, p), "bag", "instance under coins-only defaults: Rare stays in bag")
world.explodes = true

-- 4. the endgame preset through the opcode: junk and gear up to Magic sold, the gold to the bank
local ext = creatureEvents.ChaosLootFilterExtended
ok(ext, "the opcode event")
-- the event decodes the buffer with Chaos.decode: hand it the decoded table
local realDecode = Chaos.decode
Chaos.decode = function(buf) return buf end
local function opcode(player, action, data)
	ext.onExtendedOpcode(player, ChaosOpcodes.lootfilter, {action = action, data = data or {}})
end
opcode(p, "preset", {name = "endgame"})
eq(F.settingsOf(p).routes.magic, "sell", "the preset is saved with its routes")
ok(p:getStorageValue(cfg.routeStorage) > 0, "the routes have their own storage")
local settingsMsg
for _, s in ipairs(sent) do
	if s.action == "settings" then settingsMsg = s end
end
eq(settingsMsg.data.unlocked, true, "the whole rule set is free (unlocked is always true)")
eq(settingsMsg.data.s.routes.magic, "sell", "the client gets the routes")
p.bank = 0
sales = {}
corpse, it = kill(p, {{3976, 3}, {2400, 1, {rarity = 3}}, {2229, 1}, {7618, 2}, {2401, 1, {rarity = 4}}})
eq(where(it[1], corpse, p), "sold", "endgame: junk sold")
eq(where(it[2], corpse, p), "sold", "endgame: Magic gear sold")
eq(where(it[3], corpse, p), "backpack", "no NPC buys the skull: looted instead of sold")
eq(where(it[4], corpse, p), "backpack", "potions still looted")
eq(where(it[5], corpse, p), "bag", "the Rare still flies")
eq(p.bank, 3 * 10 + 50, "the gold of the sale went to the bank")

-- 5. the lists: the autoloot list wins over sell, the Auto Seller list sells
p.st[Chaos.storage.autolootBase + 1] = 2400
p.sellList = {[7618] = true}
corpse, it = kill(p, {{2400, 1, {rarity = 1}}, {7618, 1}})
eq(where(it[1], corpse, p), "backpack", "on the autoloot list: looted, though the row sells")
eq(where(it[2], corpse, p), "backpack", "the Auto Seller list names the potion, but no NPC buys it here: looted at 3.5")
opcode(p, "set", {s = {highlight = 4, routes = {other = "show"}}}) -- junk stays in the bag by its row
corpse, it = kill(p, {{3976, 2}, {2229, 1}})
eq(where(it[1], corpse, p), "bag", "junk shown in the bag by its row")
p.sellList = {[3976] = true}
corpse, it = kill(p, {{3976, 2}, {2229, 1}})
eq(where(it[1], corpse, p), "sold", "an item on the Auto Seller list is sold")
eq(where(it[2], corpse, p), "bag", "the other junk keeps its row")
p.st[Chaos.storage.autolootBase + 1] = nil
p.sellList = nil

-- 6. strict: gear up to Magic hidden (stays in the bag, dimmed)
opcode(p, "preset", {name = "strict"})
corpse, it = kill(p, {{2400, 1, {rarity = 2}}, {29856, 1}})
eq(where(it[1], corpse, p), "bag", "strict: the Uncommon is hidden in the bag")
eq(where(it[2], corpse, p), "backpack", "strict: orbs still looted")
eq(F.classify(F.itemInfo(it[1]), F.settingsOf(p)), "dim", "the hidden item is dimmed")

-- 7. the filter code: export, import on another character
sent = {}
opcode(p, "export")
local code = sent[1] and sent[1].action == "code" and sent[1].data.code
ok(type(code) == "string" and code:sub(1, 4) == "LF1-", "export answers the code")
local q = newPlayer(2)
q.st[Chaos.storage.lootFilter] = F.pack(F.sanitize({icons = false}))
opcode(q, "import", {code = "look: " .. code})
eq(F.settingsOf(q).routes.uncommon, "hide", "the import takes the routes")
eq(F.settingsOf(q).highlight, 5, "and the display rules")
eq(F.settingsOf(q).icons, false, "but the importer keeps its own display options")
ok(q.msgs[#q.msgs] == "Loot filter code imported.", "the importer is told")
opcode(q, "import", {code = "LF1-broken"})
eq(q.msgs[#q.msgs], "That loot filter code is damaged.", "a damaged code is refused")
eq(F.settingsOf(q).routes.uncommon, "hide", "and changes nothing")
opcode(q, "import", {code = 12})
eq(q.msgs[#q.msgs], "That is not a loot filter code.", "not a code")
Chaos.decode = realDecode

-- 7b. Discord bug #3 ("Filtro do autoloot ignora raridade e coleta todos os itens"): only the rarity rows set to Autoloot are
-- taken, also when the rarity is still the loot layer's text ("3", ChaosCrafting.shield) and when the hold bag could not be made
-- (the items stay in the corpse for the pouches 2.7 and the pickup 3.5: both ask the same decision)
do
	local r = newPlayer(3)
	r.st[cfg.routeStorage] = F.packRoutes({supplies = "show", materials = "show", orbs = "show", other = "show",
		common = "show", uncommon = "hide", magic = "show", rare = "loot"})
	local contents = {{2400, 1, {rarity = 1}}, {2401, 1, {rarity = 2}}, {2402, 1, {rarity = "3"}}, {2392, 1, {rarity = "4"}},
		{7618, 2}}
	for _, noBag in ipairs({false, true}) do
		local realCreate = Game.createItem
		if noBag then
			Game.createItem = function() return nil end
		end
		local c, made = kill(r, contents)
		Game.createItem = realCreate
		local tag = noBag and " (no hold bag)" or ""
		eq(where(made[1], c, r), "bag", "bug 3: Common set to Show stays" .. tag)
		eq(where(made[2], c, r), "bag", "bug 3: Uncommon set to Hide stays" .. tag)
		eq(where(made[3], c, r), "bag", "bug 3: Magic (rarity as text) set to Show stays" .. tag)
		eq(where(made[4], c, r), "backpack", "bug 3: Rare (rarity as text) set to Autoloot is taken" .. tag)
		eq(where(made[5], c, r), "bag", "bug 3: potions set to Show stay" .. tag)
		for i = 1, 3 do
			ok(not F.allowsAutoLoot(r, made[i], c), "bug 3: the pouches may not take row " .. i .. tag)
		end
		ok(not F.allowsAutoLoot(r, made[5], c), "bug 3: the pouches may not take the potions" .. tag)
	end
end

-- 9. O1214 (owner 2026-12-28, "autoloot não está funcionando"): the Loot Bag's window said unique items and Legendary gear, and every
-- one still flew to the ground. Rules the player saved are kept, by the real pouches.lua in the same chain; rules never saved change nothing
do
	local step = #callbacks
	TYPES[32081] = {name = "loot bag", container = true, cap = 3}
	dofile("data/scripts/chaos/pouches.lua")
	ok(#callbacks > step, "pouches.lua is in the chain")
	table.sort(callbacks, function(a, b) return a.prio < b.prio end)
	local PO, PC, pcfg = ChaosPouches, ChaosPouchesCore, ChaosPouchesConfig
	local h = newPlayer(9)
	local bag = put(h.bp, newItem(32081, 1, {[pcfg.attr.owner] = h:getGuid()}))
	local function at(item, c)
		return item.parent == bag and "loot bag" or where(item, c, h)
	end
	local rulesKey = pcfg.storage.lootRules
	local drops = {{2402, 1, {rarity = 5}}, {2392, 1, {rarity = 4, chaos_unique = "x"}}, {2401, 1, {rarity = 4}}, {3976, 2}}
	-- never saved: O749 and the filter as before
	local c, made = kill(h, drops)
	eq(at(made[1], c), "bag", "rules never saved: the Legendary flies")
	eq(at(made[4], c), "bag", "rules never saved: the filter's Show holds")
	-- the owner's window
	h.st[rulesKey] = PC.packRules({list = true, uniques = true, gear = true, minRarity = 5, overflow = true})
	c, made = kill(h, drops)
	eq(at(made[1], c), "loot bag", "gear from Legendary ticked: the Legendary is in the Loot Bag")
	eq(at(made[2], c), "loot bag", "uniques ticked: the unique is in the Loot Bag")
	eq(at(made[3], c), "bag", "a Rare is under the chosen rarity: left alone")
	eq(at(made[4], c), "bag", "everything else is off: the junk stays")
	-- one slot left: the second one flies, nothing goes to the backpack in its place
	c, made = kill(h, {{2402, 1, {rarity = 5}}, {2402, 1, {rarity = 5}}})
	eq(at(made[1], c), "loot bag", "the last slot")
	eq(at(made[2], c), "bag", "a full Loot Bag: the next Legendary flies")
	ok(F.flies(made[2], c), "and the explosion is told")
	bag.items = {}
	-- ticked basics win over Show, not over a row the player set to Hide
	h.st[rulesKey] = PC.packRules({gear = true, minRarity = 1, other = true, overflow = true})
	h.st[cfg.routeStorage] = F.packRoutes({common = "hide"})
	c, made = kill(h, {{2400, 1, {rarity = 1}}, {2401, 1, {rarity = 4}}, {3976, 2}, {2392, 1, {rarity = 4, chaos_unique = "x"}}})
	eq(at(made[1], c), "bag", "Common set to Hide in the filter stays")
	eq(at(made[2], c), "loot bag", "Rare on Show, gear ticked: the Loot Bag takes it")
	eq(at(made[3], c), "loot bag", "junk on Show, everything else ticked: the Loot Bag takes it")
	eq(at(made[4], c), "bag", "uniques not ticked: the unique flies")
	h.st[cfg.routeStorage] = F.packRoutes({rare = "explode"})
	c, made = kill(h, {{2401, 1, {rarity = 4}}})
	eq(at(made[1], c), "bag", "Rare set to Explode in the filter: the Loot Bag leaves it")
	h.st[cfg.routeStorage] = nil
	-- the bag in the depot: nothing is claimed
	detach(bag)
	c, made = kill(h, drops)
	eq(at(made[1], c), "bag", "no Loot Bag carried: the Legendary flies")
	ok(not PC.claims({id = 1, card = true, category = "other"}, {saved = true, rules = PC.defaults(pcfg)}, PC.sets(pcfg), pcfg),
		"a card has no box in the window: it always flies")
end

-- O1310: the hint of the first corpse that keeps loot
do
	local HINT, KEY = F.HINT, cfg.hint.storage
	eq(KEY, 7100508, "the mark lies in the loot filter's block")
	local toasts = {}
	ChaosNotify = {send = function(to, title, text, kind) toasts[#toasts + 1] = {to = to.id, title = title, text = text, kind = kind} return true end}
	local nextId = 900
	local function fresh()
		nextId = nextId + 1
		local n = newPlayer(nextId)
		n.st[KEY] = nil
		return n
	end
	local function said(n)
		local c = 0
		for _, m in ipairs(n.msgs) do c = c + (m == HINT and 1 or 0) end
		local t = 0
		for _, x in ipairs(toasts) do t = t + (x.to == n.id and x.text == HINT and x.kind == "loothint" and x.title == nil and 1 or 0) end
		eq(c, t, "chat and toast go together")
		return c
	end
	local sword = {{2400, 1, {rarity = 1}}}
	local n = fresh()
	kill(n, sword)
	eq(said(n), 1, "loot stayed: said")
	eq(n.st[KEY], 1, "and marked")
	kill(n, sword)
	eq(said(n), 1, "never a second time")
	-- a relog, a death, a server restart: the same storages, a new player object and new script state
	local again = fresh()
	again.st = n.st
	kill(again, sword)
	eq(said(again), 0, "the mark is a storage of the character: not after a relog or a restart")
	-- once said, a kill reads the mark and nothing else
	local reads, get = {}, PlayerMT.getStorageValue
	local hintStep
	for _, c in ipairs(callbacks) do if c.onDropLoot and c.prio == 99 then hintStep = c.onDropLoot end end
	local corpse9 = put(tile, newItem(6068, 1, {}, n.id))
	corpse9.getItems = function() error("the corpse was read") end
	PlayerMT.getStorageValue = function(self, k) reads[#reads + 1] = k return get(self, k) end
	hintStep(monster, corpse9)
	PlayerMT.getStorageValue = get
	eq(table.concat(reads, ","), tostring(KEY), "once said, one storage read a kill")
	-- nothing it can take: an empty corpse, all of it looted, only what flies, a fixed item, too heavy
	for what, drops9 in pairs({empty = {}, looted = {{29856, 2}}, flying = {{2402, 1, {rarity = 5}}}, fixed = {{1770}}}) do
		local e = fresh()
		kill(e, drops9)
		eq(said(e) .. "," .. tostring(e.st[KEY]), "0,nil", "nothing to take (" .. what .. "): not yet")
		kill(e, sword)
		eq(said(e), 1, "the next corpse with loot (" .. what .. ")")
	end
	local weak = fresh()
	weak.cap = 50
	kill(weak, sword)
	eq(said(weak), 0, "too heavy for it: not yet")
	weak.cap = 100
	kill(weak, sword)
	eq(said(weak), 1, "it can carry it: said")
	-- a saved filter, even one saved as it was: never
	for _, k in ipairs({Chaos.storage.lootFilter, cfg.routeStorage}) do
		local f = fresh()
		f.st[k] = k == cfg.routeStorage and F.packRoutes({}) or 0
		kill(f, sword)
		eq(said(f) .. "," .. tostring(f.st[KEY]), "0,2", "a saved filter: never")
		f.st[k] = nil
		kill(f, sword)
		eq(said(f), 0, "and never later")
	end
	-- a boss's corpse, a boss near, an instance: at the next ordinary corpse
	local function boss(yes, reward) return {isMonster = function() return true end, getType = function()
		return {isBoss = function() return yes end, isRewardBoss = function() return reward end} end} end
	local b, oldType = fresh(), monster.getType
	monster.getType = boss(true).getType
	kill(b, sword)
	monster.getType = boss(false, true).getType
	kill(b, sword)
	monster.getType = oldType
	spectators = {{isMonster = function() return false end}, boss(false), boss(true)}
	kill(b, sword)
	spectators = {boss(false)}
	local inAny, at = Chaos.inAnyInstance, Chaos.instanceAt
	Chaos.inAnyInstance = function() return "dungeon" end
	kill(b, sword)
	Chaos.inAnyInstance, Chaos.instanceAt = function() return nil end, function() return "rift" end
	kill(b, sword)
	Chaos.inAnyInstance, Chaos.instanceAt = inAny, at
	eq(said(b) .. "," .. tostring(b.st[KEY]), "0,nil", "a boss or an instance: not now")
	kill(b, sword)
	eq(said(b), 1, "... at the next ordinary corpse")
	spectators = {}
	-- a party: only the one the loot belongs to
	local o, mate = fresh(), fresh()
	local party = {getLeader = function() return o end, getMembers = function() return {mate} end}
	o.getParty, mate.getParty = function() return party end, function() return party end
	kill(o, sword)
	eq(said(o) .. "," .. said(mate) .. "," .. tostring(mate.st[KEY]), "1,0,nil", "the mate has its own first corpse")
	-- switched off; an error in the toast does not bring it again; filter, loot and gold are as without it
	local x = fresh()
	cfg.hint.enabled = false
	kill(x, sword)
	cfg.hint.enabled = true
	eq(said(x) .. "," .. tostring(x.st[KEY]), "0,nil", "switched off: nothing")
	local send, oldPrint = ChaosNotify.send, print
	ChaosNotify.send, print = function() error("toast") end, function() end
	local cx, mx = kill(x, {{2400, 1, {rarity = 1}}, {29856, 2}})
	ChaosNotify.send, print = send, oldPrint
	eq(x.st[KEY], 1, "marked before the message")
	eq(where(mx[1], cx, x) .. "," .. where(mx[2], cx, x) .. "," .. tostring(x.st[Chaos.storage.lootFilter]) .. "," .. tostring(x.st[cfg.routeStorage]) .. "," .. tostring(x.bank),
		"bag,backpack,nil,nil,nil", "the loot, the filter and the gold are untouched")
	-- the words of the screen: the path of the top bar, both languages
	local function read(path) local f = assert(io.open(path, "rb")) local t = f:read("*a") f:close() return t end
	local tree, pt = read("../client/overlay/modules/client_chaos_topbar/topbar_tree.lua"), read("../client/overlay/modules/client_chaos_locale/pt_br.lua")
	local hub, tab = tree:match("id = 'hunt', name = '([^']+)'"), tree:match("id = 'loot', name = '([^']+)', cards = { [^}]*'Loot Filter'")
	ok(HINT:find("in " .. hub .. " > " .. tab .. " > Loot Filter.", 1, true), "the English path is the top bar's")
	local text = read("data/scripts/chaos/i18n_strings.lua"):match('%["' .. HINT:gsub("%p", "%%%0") .. '"%] =%s*"([^"]+)"')
	eq(text, "Sobrou saque no corpo. Abra-o para pegar, ou escolha o que recolher em " .. pt:match('%["hub.hunt"%] = "([^"]+)"') .. " > "
		.. pt:match('%["tab.hunt.loot"%] = "([^"]+)"') .. " > " .. pt:match('%["Loot Filter"%] = "([^"]+)"') .. ".", "the Portuguese text and path")
	ChaosNotify = nil
end

-- 8. a corpse nobody owns: no decision, nothing moves
local stray = put(tile, newItem(6068, 1, {}, 0))
local sword = put(stray, newItem(2400, 1, {rarity = 1}))
chain(stray)
eq(sword.parent, stray, "an unowned corpse is left alone")

print("lootchain_test: " .. checks .. " checks ok")
