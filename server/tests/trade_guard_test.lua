-- Run from the server/ folder: luajit tests/trade_guard_test.lua (and lua5.3; CI runs both)
-- The trade window (data/scripts/chaos/trade_guard.lua, item_codec.lua IC.signature, README "The offered item stays as it
-- was offered"): an item that was changed in place after it was offered is not traded. The engine closes a trade when an
-- offered item is moved, not when a script changes it: the seller took the gems out after the buyer had accepted. Real
-- trade_guard.lua, item_codec.lua, chaos_crafting.lua and gems on a mocked engine; the engine's trade is modelled after
-- game.cpp playerRequestTrade / internalStartTrade / playerAcceptTrade.
local checks, failures = 0, 0
local function eq(a, b, label)
	checks = checks + 1
	if a ~= b then
		failures = failures + 1
		io.stderr:write("FAIL " .. label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")\n")
	end
end

ITEM_ATTRIBUTE_ACTIONID, ITEM_ATTRIBUTE_UNIQUEID, ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_TEXT = 1, 2, 4, 8
ITEM_ATTRIBUTE_NAME, ITEM_ATTRIBUTE_CHARGES, ITEM_ATTRIBUTE_DURATION, ITEM_ATTRIBUTE_ATTACK_SPEED = 128, 524288, 65536, 16777216
MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR = 19, 22
INDEX_WHEREEVER, FLAG_NOLIMIT, RETURNVALUE_NOERROR = -1, 1, 0
SLOTP_HEAD, SLOTP_NECKLACE, SLOTP_ARMOR, SLOTP_LEGS, SLOTP_FEET, SLOTP_RING, SLOTP_TWO_HAND = 1, 2, 8, 64, 128, 256, 2048
WEAPON_SHIELD, WEAPON_AMMO = 4, 7
local TYPES = {[2471] = {name = "golden helmet", armor = 12, slot = SLOTP_HEAD}, [1988] = {name = "backpack", container = true},
	[2160] = {name = "crystal coin", stackable = true}, [1968] = {name = "document"}, [2173] = {name = "amulet of loss"}}
function ItemType(id)
	local t = TYPES[id] or {}
	return {getId = function() return id end, getName = function() return t.name or "" end, getDescription = function() return "" end,
		isContainer = function() return t.container == true end,
		isStackable = function() return t.stackable == true or (id >= 32001 and id <= 32035) end,
		getWeaponType = function() return 0 end, getSlotPosition = function() return t.slot or 0 end, getArmor = function() return t.armor or 0 end,
		getAttack = function() return 0 end, getDefense = function() return 0 end, getHitChance = function() return 0 end,
		getElementDamage = function() return 0 end, getAttackSpeed = function() return 0 end, getAbilities = function() return {} end,
		getClientId = function() return id end}
end
local Item = {}
Item.__index = Item
local function newItem(id, count)
	return setmetatable({id = id, count = count or 1, attrs = {}, custom = {}, items = TYPES[id] and TYPES[id].container and {} or nil}, Item)
end
function Item:getId() return self.id end
function Item:getType() return ItemType(self.id) end
function Item:getCount() return self.count end
function Item:getSubType() return self.count end
function Item:isItem() return true end
function Item:isContainer() return self.items ~= nil end
function Item:getItems() return self.items end
function Item:getName() return self.attrs[ITEM_ATTRIBUTE_NAME] or ItemType(self.id):getName() end
function Item:getCustomAttribute(k) return self.custom[k:lower()] end
function Item:setCustomAttribute(k, v) self.custom[k:lower()] = v end
function Item:removeCustomAttribute(k) self.custom[k:lower()] = nil return true end
function Item:hasAttribute(k) return self.attrs[k] ~= nil end
function Item:getAttribute(k) return self.attrs[k] or (k == ITEM_ATTRIBUTE_DESCRIPTION and "" or nil) end
function Item:setAttribute(k, v) self.attrs[k] = v end
function Item:removeAttribute(k) self.attrs[k] = nil end
function Item:getActionId() return 0 end
function Item:sendUpdate() end -- luascript.cpp: tells the client, never closes a trade
local ENGINE_VERSION = false
-- item.cpp getChaosClientAttributes: a hash of every custom attribute but the per-item id, which it writes on first sight
function Item:getClientAttributes()
	if not ENGINE_VERSION or (self.custom.rarity or 0) <= 0 then return {} end
	self.custom.chaos_iid = self.custom.chaos_iid or 77
	local keys, h = {}, 7
	for k in pairs(self.custom) do if k ~= "chaos_iid" then keys[#keys + 1] = k end end
	table.sort(keys)
	for _, k in ipairs(keys) do
		for c in (k .. "=" .. tostring(self.custom[k])):gmatch(".") do h = (h * 31 + c:byte()) % 4294967291 end
	end
	return {[7] = h}
end
Game = {createItem = newItem}

local callbacks, logout = {onTradeRequest = {}, onTradeAccept = {}}, nil
EventCallback = setmetatable({}, {__index = function() return nil end,
	__newindex = function(t, k, v) rawset(t, "pending", {k, v}) end})
rawset(EventCallback, "register", function(self)
	table.insert(callbacks[self.pending[1]], self.pending[2])
	rawset(self, "pending", nil)
end)
function CreatureEvent() return {register = function(self) logout = self.onLogout end} end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/i18n_core.lua")
dofile("data/lib/chaos_crafting.lua")
local C, M, G = ChaosCrafting, ChaosItemMods, ChaosGems
dofile("data/scripts/chaos/item_codec.lua")
local loaded, why = pcall(dofile, "data/scripts/chaos/trade_guard.lua")
eq(loaded, true, "trade_guard.lua loads: " .. tostring(why))
eq(#callbacks.onTradeRequest, 1, "it hears the offer") eq(#callbacks.onTradeAccept, 1, "it hears the accept")

-- ---------------------------------------------------------------- the engine's trade
local function newPlayer(id)
	local p = {id = id, msgs = {}}
	function p:getId() return self.id end
	function p:sendTextMessage(_, m) self.msgs[#self.msgs + 1] = m end
	function p:sendCancelMessage() end
	return p
end
local function fire(kind, ...)
	for _, f in ipairs(callbacks[kind]) do
		if f(...) == false then return false end
	end
	return true
end
-- playerRequestTrade: the event runs before internalStartTrade refuses a second offer
local function offer(p, target, item)
	if p.offered == item or not fire("onTradeRequest", p, target, item) or p.offered then return false end
	p.offered = item
	return true
end
-- playerAcceptTrade of the second player: true = traded; either way the trade is over
local function accept(p, partner)
	local done = fire("onTradeAccept", p, partner, p.offered, partner.offered)
	p.offered, partner.offered = nil, nil
	return done
end

local S, B = newPlayer(1), newPlayer(2)
local coins = function() return newItem(2160, 50) end
local function helm()
	local it = newItem(2471)
	it:setCustomAttribute("rarity", 4)
	it:setCustomAttribute("combatPowerLevel", 300)
	it:setCustomAttribute(M.VERSION, M.config.modVersion)
	G.setCount(it, 2)
	eq(G.insert(it, 32005), 1, "a Perfect Ruby in the first socket")
	return it
end
local function bagOf(...)
	local bag = newItem(1988)
	bag.items = {...}
	return bag
end

for _, version in ipairs({false, true}) do
	ENGINE_VERSION = version
	local tag = version and "engine patch 0003: " or ""
	S.msgs, B.msgs = {}, {}
	-- nothing changed
	local h = helm()
	eq(offer(S, B, h) and offer(B, S, coins()), true, tag .. "an offer and its answer")
	eq(accept(B, S), true, tag .. "an unchanged item is traded")
	eq(#S.msgs + #B.msgs, 0, tag .. "without a word")

	-- the gem taken out after the buyer looked (gems.lua G.unsocket ends in G.take)
	h = helm()
	offer(S, B, h) offer(B, S, coins())
	eq(G.take(h, 1), 32005, tag .. "the seller takes the gem out")
	eq(accept(B, S), false, tag .. "the changed item is not traded")
	eq(S.msgs[1], "The offered item changed. Trade again.", tag .. "the seller is told") eq(B.msgs[1], S.msgs[1], tag .. "so is the buyer")
	S.msgs, B.msgs = {}, {}
	eq(offer(S, B, h) and offer(B, S, coins()) and accept(B, S), true, tag .. "offered again as it is now: traded")

	-- the seller accepts last: the changed item is the first argument then
	h = helm()
	offer(S, B, h) offer(B, S, coins())
	G.take(h, 1)
	eq(accept(S, B), false, tag .. "also when the seller accepts last")

	-- the other side's item
	h = helm()
	offer(S, B, coins()) offer(B, S, h)
	G.take(h, 1)
	eq(accept(S, B), false, tag .. "the item of the player who answered")

	-- any change in place: quality, corruption, item level, a modifier, the text, the charges, a stack's count
	for label, change in pairs({
		quality = function(it) it:setCustomAttribute(M.QUALITY, 20) end,
		corruption = function(it) it:setCustomAttribute(M.CORRUPTED, 1) end,
		["the item level"] = function(it) it:setCustomAttribute("combatPowerLevel", 10) end,
		rarity = function(it) it:setCustomAttribute("rarity", 1) end,
		["a new socket"] = function(it) G.setCount(it, 3) end,
		["the transmog look"] = function(it) it:setCustomAttribute("chaos_tmog", 2457) end,
		["the text"] = function(it) it:setAttribute(ITEM_ATTRIBUTE_TEXT, "other") end,
		["the charges"] = function(it) it:setAttribute(ITEM_ATTRIBUTE_CHARGES, 1) end,
		["the item itself"] = function(it) it.id = 2173 end,
		["the count"] = function(it) it.count = 2 end}) do
		h = helm()
		offer(S, B, h) offer(B, S, coins())
		change(h)
		eq(accept(B, S), false, tag .. label .. " changed: not traded")
	end

	-- gear in a bag, and in a bag in a bag
	h = helm()
	local deep = helm()
	local bag = bagOf(newItem(2160, 5), h, bagOf(newItem(2173), bagOf(deep)))
	eq(offer(S, B, bag) and offer(B, S, coins()) and accept(B, S), true, tag .. "an unchanged bag is traded")
	offer(S, B, bag) offer(B, S, coins())
	G.take(h, 1)
	eq(accept(B, S), false, tag .. "a changed item in the bag")
	offer(S, B, bag) offer(B, S, coins())
	G.take(deep, 1)
	eq(accept(B, S), false, tag .. "a changed item three bags deep")
	offer(S, B, bag) offer(B, S, coins())
	bag.items[3].items[2].items = {}
	eq(accept(B, S), false, tag .. "an item gone from a bag in the bag")

	-- what is no change: the time a worn or lit item has left, the per-item id the engine writes when it sends the item, the
	-- order in a bag (a sort), an old item whose modifiers the server writes anew when they are read
	h = helm()
	h:setAttribute(ITEM_ATTRIBUTE_DURATION, 60000)
	bag = bagOf(h, newItem(2160, 5))
	offer(S, B, bag) offer(B, S, coins())
	h:setAttribute(ITEM_ATTRIBUTE_DURATION, 58000)
	h:setCustomAttribute("chaos_iid", 123456)
	bag.items = {bag.items[2], bag.items[1]}
	eq(accept(B, S), true, tag .. "time, the per-item id and the order in a bag are no change")
	local old = newItem(2471)
	old:setCustomAttribute("rarity", 4)
	old:setCustomAttribute("combatPowerLevel", 300)
	offer(S, B, old) offer(B, S, coins())
	C.readMods(old)
	eq(accept(B, S), true, tag .. "an item of before the new modifier numbers, read in between")
end
S.msgs, B.msgs = {}, {}

-- ---------------------------------------------------------------- ways round it
-- a second request while the trade is open: the engine refuses it after the event ran. The offered item keeps its record
local h, twin = helm(), helm()
offer(S, B, h) offer(B, S, coins())
G.take(h, 1) G.take(twin, 1)
eq(offer(S, B, twin), false, "already trading")
eq(accept(B, S), false, "an offer of an item that looks like the changed one hides nothing")
h = helm()
offer(S, B, h) offer(B, S, coins())
G.take(h, 1)
for _ = 1, 500 do offer(S, B, newItem(2160, 1)) end
eq(accept(B, S), false, "nor do five hundred more offers")
eq(offer(S, B, h) and offer(B, S, coins()) and accept(B, S), true, "and the next trade works")

-- a house sale starts without a request (data/talkactions/scripts/sellhouse.lua): the document has no record
local paper = newItem(1968)
S.offered = paper
offer(B, S, coins())
eq(accept(B, S), true, "a house is sold")
S.offered = paper
h = helm()
offer(B, S, h)
G.take(h, 1)
eq(accept(B, S), false, "not for an item that was changed")

-- a logout forgets the player's offers; other players' trades go on
local X, Y = newPlayer(3), newPlayer(4)
h = helm()
offer(S, B, h) offer(B, S, coins())
local h2 = helm()
offer(X, Y, h2)
eq(logout(X), true, "a logout is never stopped")
G.take(h, 1)
eq(accept(B, S), false, "the offers of the others are still known")

-- signatures without the crafting library: still a text, never an error
ChaosCrafting = nil
eq(type(ChaosItemCodec.signature(newItem(2160, 3))), "string", "a signature without chaos_crafting.lua")
eq(ChaosItemCodec.signature(newItem(2160, 3)) ~= ChaosItemCodec.signature(newItem(2160, 4)), true, "reads the count")
eq(type(ChaosItemCodec.signature({getId = function() return 5 end})), "string", "an item with fewer methods")

print(string.format("trade_guard_test: %d checks, %d failures", checks, failures))
if failures > 0 then
	os.exit(1)
end
