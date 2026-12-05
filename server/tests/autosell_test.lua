-- Run from the server/ folder: luajit tests/autosell_test.lua (and lua5.3; CI runs both)
-- The Auto Seller sells the Loot Bag (owner, 2026-10-13: "vende tudo dentro da loot bag e pode ser usado a cada 30s"):
-- autosell_core.lua (the plan: NPC prices, coins to the bank, locked / unique / orbs kept, the rarity tiers the player
-- ticks (owner 2026-10-13: "Deixe o jogador configurar o autosell por raridade"), containers' contents, the 30 s
-- cooldown, the chat line) and autosell.lua on a mocked engine (unlock or Pact needed, the carried bag only, items
-- removed, gold to the bank, the cooldown, the window actions of opcode 226 and their validation, no chat command).
local count, failures = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

dofile("data/scripts/chaos/autosell_core.lua")
local K = ChaosAutoSellCore

-- ---------------------------------------------------------------- core
eq(K.COOLDOWN, 30, "every 30 s")
eq(K.cooldownLeft(nil, 1000), 0, "first sale: ready")
eq(K.cooldownLeft(1000, 1010), 20, "10 s later: 20 s to wait")
eq(K.cooldownLeft(1000, 1030), 0, "30 s later: ready")
local prices = {[2400] = 100, [2401] = 5, [2402] = 1000, [2403] = 70}
local plan = K.bagPlan({
	{ref = "a", id = 2400, count = 1},
	{ref = "b", id = 2401, count = 20},
	{ref = "c", id = 2402, count = 1, locked = true},
	{ref = "d", id = 2402, count = 1, unique = true},
	{ref = "e", id = 2402, count = 1, rarity = 3}, -- Magic: kept by default
	{ref = "e2", id = 2401, count = 1, rarity = 1}, -- Common: sold by default
	{ref = "e3", id = 2401, count = 1, rarity = 0, attributes = true}, -- a named item: kept
	{ref = "f", id = 29856, count = 5, neverSell = true},
	{ref = "g", id = 1988, count = 1, container = true},
	{ref = "h", id = 2403, count = 1}, -- inside the bag "g": sold too
	{ref = "i", id = 9999, count = 1},
	{ref = "j", id = 2152, count = 3},
	{ref = "k", id = 2148, count = 50}
}, prices)
eq(#plan.sell, 6, "sold: two items, a Common one, the nested one and two coin stacks")
eq(plan.gold, 100 + 100 + 5 + 70 + 300 + 50, "NPC gold and the coins' worth")
eq(plan.kept.custom, 1, "a named item is kept")
eq(plan.kept.locked, 1, "a locked item is kept") eq(plan.kept.unique, 1, "a unique is kept")
eq(plan.kept.rarity, 1, "a rarity item is kept by default") eq(plan.kept.protected, 1, "orbs are kept")
eq(plan.kept.noPrice, 1, "no NPC buys it: kept")
local opted = K.bagPlan({{ref = "e", id = 2402, count = 1, rarity = 3}, {ref = "c", id = 2402, locked = true, rarity = 3},
	{ref = "u", id = 2402, unique = true, rarity = 9}}, prices, {tiers = {magic = true}})
eq(opted.gold, 1000, "Magic sold once ticked; a locked one and a unique never")
local priced = K.bagPlan({{ref = "r", id = 2400, count = 1, rarity = 1, price = 900}, {ref = "p", id = 2401, count = 2}}, prices)
eq(priced.gold, 900 + 10, "a copy's own price (ChaosItemPrices) beats the plain table; no own price: the table")
local text = K.saleText(plan)
check(text:find("sold 23 items from your Loot Bag for 625 gold (to your bank)", 1, true) ~= nil, "chat line: " .. text)
check(text:find("Kept 6", 1, true) ~= nil and text:find("named 1", 1, true) ~= nil, "kept count: " .. text)

-- ---------------------------------------------------------------- rarity tiers
eq(#K.TIERS, 6, "six tiers (Unique is never sold)")
local d = K.unpackTiers(-1)
check(d.common and d.uncommon and not d.magic and not d.rare and not d.legendary and not d.divine, "default: Common and Uncommon on")
d = K.unpackTiers(0)
check(d.common and not d.magic, "the old 'rarity off' (0) reads as the defaults")
d = K.unpackTiers(1)
check(d.common and d.magic and d.rare and d.legendary and d.divine, "the old 'rarity on' (1) reads as every tier on")
local packed = K.packTiers({magic = true, legendary = true})
d = K.unpackTiers(packed)
check(not d.common and not d.uncommon and d.magic and not d.rare and d.legendary and not d.divine, "pack / unpack round trip")
eq(K.unpackTiers(K.packTiers({})).common, false, "every tier off is kept as off")
eq(K.unpackTiers(K.packTiers({divine = true})).divine, true, "Divine is its own choice") eq(K.unpackTiers(K.packTiers({legendary = true})).divine, false, "...not tied to Legendary")
-- a choice saved before the seven rarities (bits 1 2 4 8 16 + 64, no version bit): its Legendary+ covered Divine
eq(K.unpackTiers(64 + 16).divine, true, "an old Legendary+ choice sells Divine") eq(K.unpackTiers(64 + 4).divine, false, "an old choice without it does not")
eq(K.unpackTiers(64 + 4).magic, true, "the bit of the old Rare is Magic") eq(K.unpackTiers(64 + 8).rare, true, "the bit of the old Epic is Rare")
eq(K.tierOf(0), nil, "no rarity: no tier") eq(K.tierOf(2), "uncommon", "rarity 2 is Uncommon") eq(K.tierOf(3), "magic", "3 is Magic")
eq(K.tierOf(5), "legendary", "Legendary") eq(K.tierOf(7), "legendary", "an old Mythic is Legendary") eq(K.tierOf(10), "divine", "Divine")
eq(K.tierOf(15), "divine", "an old Transcendent is Divine")
eq(K.sells(K.DEFAULT_TIERS, 0), true, "a plain item") eq(K.sells(K.DEFAULT_TIERS, 1), true, "Common by default")
eq(K.sells(K.DEFAULT_TIERS, 3), false, "Magic kept by default") eq(K.sells(K.DEFAULT_TIERS, 9), false, "an old Eternal (Legendary) kept")
local t, why = K.rarityChange(K.DEFAULT_TIERS, {tier = "rare", on = true})
check(t and t.rare and t.common, "tick Rare, the rest kept")
t = K.rarityChange(K.DEFAULT_TIERS, {tier = "Legendary", on = true})
check(t and t.legendary, "the shown name works too")
t = K.rarityChange(K.DEFAULT_TIERS, {tiers = {common = false, magic = true}})
check(t and not t.common and t.magic and t.uncommon, "several at once")
t, why = K.rarityChange(K.DEFAULT_TIERS, {tier = "unique", on = true})
check(t == nil and why == "unknown rarity", "uniques cannot be ticked")
t, why = K.rarityChange(K.DEFAULT_TIERS, {tier = "rare", on = "yes"})
check(t == nil and why ~= nil, "on must be a boolean")
t, why = K.rarityChange(K.DEFAULT_TIERS, {tiers = {mythic = true}})
check(t == nil, "an unknown key in tiers (the retired names are gone)")
t, why = K.rarityChange(K.DEFAULT_TIERS, "rare")
check(t == nil, "not a table")
eq(#K.tierList(K.DEFAULT_TIERS), 6, "the window's list") eq(K.tierList(K.DEFAULT_TIERS)[6].name, "Divine", "its names")

-- ---------------------------------------------------------------- autosell.lua on a mocked engine
do
	MESSAGE_EVENT_ADVANCE, MESSAGE_INFO_DESCR, MESSAGE_LOOT, ITEM_ATTRIBUTE_NAME = 19, 22, 23, 1
	ITEM_ATTRIBUTE_DESCRIPTION, ITEM_ATTRIBUTE_TEXT = 2, 4
	dofile("data/scripts/chaos/chaos_constants.lua")
	EventCallback = {register = function() end}
	local registeredCommands = {}
	ChaosCommands = {register = function(name, fn) registeredCommands[name] = fn end}
	ItemType = function(x)
		local names = {[2400] = "dagger", [2401] = "rope", [29856] = "orb", [9999] = "letter"}
		local id = tonumber(x)
		if not id then
			for k, v in pairs(names) do
				if v == x then id = k end
			end
		end
		return {getId = function() return names[id or 0] and id or 0 end, getName = function() return names[id] or "?" end}
	end
	local item
	function item(id, opts)
		opts = opts or {}
		local it = {id = id, count = opts.count or 1, items = opts.items, attrs = opts.attrs or {}, removed = false}
		function it:getId() return self.id end
		function it:getCount() return self.count end
		function it:isContainer() return self.items ~= nil end
		function it:getItems() return self.items or {} end
		function it:getCustomAttribute(k) return self.attrs[k] end
		function it:hasAttribute(k)
			if k == 2147483648 then return next(self.attrs) ~= nil end -- ITEM_ATTRIBUTE_CUSTOM: any custom attribute
			return false
		end
		function it:removeCustomAttribute(k) self.attrs[k] = nil return true end
		function it:clone()
			local a = {}
			for k, v in pairs(self.attrs) do a[k] = v end
			return item(self.id, {count = self.count, attrs = a})
		end
		function it:remove() self.removed = true return true end
		return it
	end
	local inner = item(1988, {items = {item(2403)}})
	local locked = item(2402, {attrs = {chaos_locked = 1}})
	local bag = item(32081, {items = {item(2400), item(2401, {count = 20}), locked, inner, item(2152, {count = 2})}})
	local carry = {loot = bag}
	ChaosPouches = {carried = function() return carry end, neverSell = function(id) return id == 29856 end}
	local pl = {st = {}, bank = 0, msgs = {}, cancel = {}}
	function pl:getGuid() return 7 end
	function pl:getId() return 1 end
	function pl:getStorageValue(k) return self.st[k] or -1 end
	function pl:setStorageValue(k, v) self.st[k] = v end
	function pl:getBankBalance() return self.bank end
	function pl:setBankBalance(v) self.bank = v end
	function pl:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function pl:sendCancelMessage(t) self.cancel[#self.cancel + 1] = t end
	local globalEvents, creatureEvents = {}, {}
	function GlobalEvent(name)
		local e = {name = name, interval = function(self, ms) self.ms = ms end, register = function(self) globalEvents[name] = self end}
		return e
	end
	function CreatureEvent(name)
		local e = {name = name, register = function(self) creatureEvents[name] = self end}
		return e
	end
	local online = {}
	function Player(id) return online[id] end
	dofile("data/scripts/chaos/autosell.lua")
	local A = ChaosAutoSell
	local P = A.prices
	-- the loot layer's own custom attributes (item level, rarity) do not make a drop "named"; any other one does
	-- (live test 2026-10-14: plain gear with an item level was kept as named and never sold)
	eq(A.itemInfo(item(2400, {attrs = {chaos_ilvl = 5}})).attributes, false, "a plain drop with an item level is sold")
	eq(A.itemInfo(item(2400, {attrs = {chaos_ilvl = 5, rarity = 0}})).attributes, false, "item level and rarity 0: sold")
	eq(A.itemInfo(item(2400)).attributes, false, "no attributes: sold")
	eq(A.itemInfo(item(2400, {attrs = {chaos_ilvl = 5, combatPowerLevel = 3}})).attributes, true,
		"an upgraded item (base upgrade attribute) is kept")
	eq(A.itemInfo(item(2400, {attrs = {chaos_ilvl = 5, chaos_gem2 = 7}})).attributes, true, "a gem set in a socket: kept")
	eq(A.itemInfo(item(2400, {attrs = {chaos_tmog = 2463}})).attributes, true, "a transmog: kept")
	local plan2, why = A.sellBag(pl)
	eq(plan2, nil, "no Auto Seller: refused")
	check(why:find("Auto Seller from the store", 1, true) ~= nil, "the reason names the store and the Pact")
	pl.st[Chaos.storage.shopAutoSeller] = 2 -- lent by an active Chaos Pact (pact_perks.lua)
	local realTime = os.time
	local now = 1000000
	os.time = function() return now end
	plan2 = A.sellBag(pl)
	check(plan2 ~= nil, "sold with the Pact's Auto Seller")
	local want = (P[2400] or 0) + 20 * (P[2401] or 0) + (P[2403] or 0) + 200
	eq(pl.bank, want, "NPC gold and the coins to the bank")
	eq(bag.items[1].removed, (P[2400] or 0) > 0, "a priced item removed")
	eq(locked.removed, false, "the locked item stays")
	eq(inner.removed, false, "the container stays") eq(inner.items[1].removed, (P[2403] or 0) > 0, "its contents are sold")
	now = now + 10
	plan2, why = A.sellBag(pl)
	eq(plan2, nil, "10 s later: refused") eq(why, "Auto Seller: ready again in 20 s.", "the cooldown told")
	now = now + 20
	carry = {}
	plan2, why = A.sellBag(pl)
	eq(why, "Auto Seller: carry your Loot Bag to sell what is in it.", "no bag carried")
	carry = {loot = bag}
	pl.st[Chaos.storage.shopAutoSeller] = 1
	eq(registeredCommands.autosell, nil, "no autosell command any more (the top menu window)")
	local st = A.handleAction(pl, "sell", {})
	check(pl.msgs[#pl.msgs]:find("from your Loot Bag", 1, true) ~= nil, "sell: the chat line")
	check(st.notice:find("from your Loot Bag", 1, true) ~= nil, "sell: the window notice")
	eq(st.cooldown, 30, "sell: the cooldown sent") check(st.last and st.last.at == now, "sell: the last sale kept")
	st = A.handleAction(pl, "sell", {})
	check(st.notice:find("ready again in 30 s", 1, true) ~= nil, "sell again at once: the cooldown")
	-- the window's state and validation
	st = A.handleAction(pl, "as_open")
	eq(st.open, true, "as_open opens") eq(st.unlocked, true, "unlocked") eq(#st.tiers, 6, "six tiers sent")
	check(st.tiers[1].on and st.tiers[2].on and not st.tiers[3].on, "default tiers sent")
	eq(A.handleAction(pl, "nope"), nil, "not an Auto Seller action")
	st = A.handleAction(pl, "asrar", {tier = "magic", on = true})
	eq(st.tiers[3].on, true, "Magic ticked") eq(K.unpackTiers(pl.st[Chaos.storage.autosellRarity]).magic, true, "stored")
	local before = pl.st[Chaos.storage.autosellRarity]
	st = A.handleAction(pl, "asrar", {tier = "unique", on = true})
	check(st.notice and st.notice:find("unknown rarity", 1, true), "a bad tier refused") eq(pl.st[Chaos.storage.autosellRarity], before, "nothing stored")
	A.handleAction(pl, "asrar", {tier = "legendary", on = "1"})
	eq(pl.st[Chaos.storage.autosellRarity], before, "a bad value refused")
	st = A.handleAction(pl, "aslist", {op = "add", item = "dagger"})
	eq(#st.list, (P[2400] or 0) > 0 and 1 or 0, "an item an NPC buys is added")
	st = A.handleAction(pl, "aslist", {op = "add", item = "orb"})
	check(st.notice:find("never auto%-sold") ~= nil, "orbs refused")
	st = A.handleAction(pl, "aslist", {op = "add", item = "letter"})
	check(st.notice:find("No NPC buys", 1, true) ~= nil, "no NPC price refused")
	st = A.handleAction(pl, "aslist", {op = "add", item = "nothing at all"})
	check(st.notice:find("There is no item", 1, true) ~= nil, "unknown item refused")
	st = A.handleAction(pl, "aslist", {op = "drop"})
	eq(st.notice, "Unknown list change.", "unknown op refused")
	st = A.handleAction(pl, "aslist", {op = "clear"})
	eq(#st.list, 0, "list cleared")
	st = A.handleAction(pl, "aspause", {on = false})
	eq(st.paused, true, "corpse selling off") st = A.handleAction(pl, "aspause", {on = true}) eq(st.paused, false, "and on")
	st = A.handleAction(pl, "aspause", {on = 1})
	eq(st.notice, "Bad request.", "aspause wants a boolean")
	-- without the unlock: the state with the reason, nothing changes
	pl.st[Chaos.storage.shopAutoSeller] = -1
	before = pl.st[Chaos.storage.autosellRarity]
	st = A.handleAction(pl, "asrar", {tier = "rare", on = true})
	eq(st.unlocked, false, "locked state") check(st.notice:find("Chaos Pact", 1, true) ~= nil, "the reason")
	eq(pl.st[Chaos.storage.autosellRarity], before, "locked: nothing stored")
	eq(A.handleAction(pl, "as_sync").unlocked, false, "as_sync works without the unlock (greyed window)")
	-- a rolled Magic copy priced through ChaosItemPrices.sellPrice (the item price table: rarity and item level)
	pl.st[Chaos.storage.shopAutoSeller] = 1
	pl.st[Chaos.storage.autosellRarity] = K.packTiers({common = true, uncommon = true, magic = true})
	local asked = {}
	ChaosItemPrices = {sellPrice = function(it, count)
		asked[#asked + 1] = it
		local r = tonumber(it.attrs.rarity) or 0
		return (r > 0 and 4000 or 7) * (count or 1)
	end}
	local rolled = item(2400, {attrs = {rarity = 3}})
	local plainOne = item(2401, {count = 3})
	bag.items = {rolled, plainOne}
	now = now + 31
	local bank0 = pl.bank
	local plan3 = A.sellBag(pl)
	check(plan3 ~= nil, "sold with the API prices")
	eq(pl.bank - bank0, 4000 + 21, "the Magic copy at its own price, the plain stack at the API's price")
	eq(rolled.removed, true, "the rolled copy sold (Magic ticked)") check(#asked >= 2, "the API asked per copy")
	pl.st[Chaos.storage.autosellRarity] = K.packTiers({common = true})
	local rolled2 = item(2400, {attrs = {rarity = 3}})
	bag.items = {rolled2}
	now = now + 31
	A.sellBag(pl)
	eq(rolled2.removed, false, "Magic not ticked: kept, whatever its price")
	ChaosItemPrices = nil

	-- O869 (the lean loot chain): the kill sale is a loot filter action. autosell.lua registers no onDropLoot of its own any more;
	-- the filter's snapshot calls A.sellItems with the items it routes to "sell" (free for everyone, no unlock, no rarity tiers:
	-- the row decides), A.sellable says what may be sold at all, A.listSet is the list the filter reads (an id on it is sold)
	do
		check(EventCallback.onDropLoot == nil, "O869: no kill sale step of the Auto Seller (the loot filter sells)")
		check(type(A.sellItems) == "function" and type(A.sellable) == "function" and type(A.listSet) == "function",
			"the filter's sale helpers")
		pl.st[Chaos.storage.autosellBase + 1] = 2400
		check(A.listSet(pl)[2400] == true, "the list as a set")
		pl.st[Chaos.storage.shopAutoSeller] = nil -- no unlock: the filter's sale works for everyone
		local function typed(it, container)
			it.getType = function() return {isContainer = function() return container == true end, getName = function() return "dagger" end} end
			return it
		end
		local magic, plain, locked, bagItem = typed(item(2400, {attrs = {rarity = 3}})), typed(item(2400, {attrs = {rarity = 1}})),
			typed(item(2400, {attrs = {chaos_locked = 1}})), typed(item(1987), true)
		local uniq = typed(item(2400, {attrs = {chaos_unique = "x", rarity = 4}}))
		local savedSS = ChaosShopServices
		-- the store services' rule (shop_services.lua S.sellBlocked, covered by shop_services_test.lua): locked, unique, named
		ChaosShopServices = {sellBlocked = function(i) return (i.locked and "locked") or (i.unique and "unique") or nil end,
			sellPrice = function() return 0 end}
		ChaosItemPrices = {sellPrice = function(_, c) return 50 * (c or 1) end}
		check(A.sellable(magic), "a Magic copy may be sold (the row decided, no tier choice)")
		check(not A.sellable(locked), "a locked item never")
		check(not A.sellable(uniq), "a unique never")
		check(not A.sellable(bagItem), "a container never")
		local bank0 = pl.bank
		local gold, left = A.sellItems(pl, {magic, plain, locked, uniq})
		eq(gold, 100, "two copies sold")
		eq(pl.bank - bank0, 100, "the gold to the bank")
		eq(magic.removed, true, "the Magic copy is gone") eq(plain.removed, true, "the plain copy is gone")
		eq(locked.removed, false, "the locked item stays") eq(uniq.removed, false, "the unique stays")
		eq(#left, 2, "the two unsold items come back (the filter loots them)")
		ChaosItemPrices = {sellPrice = function() return 0 end}
		local junk = typed(item(2401, {}))
		check(not A.sellable(junk), "no NPC buys it: not sellable")
		ChaosItemPrices, ChaosShopServices = nil, savedSS
		pl.st[Chaos.storage.autosellBase + 1] = nil
	end

	-- sell every X minutes (owner 2026-10-17)
	eq(K.intervalOf(0), 0, "interval 0 = off") eq(K.intervalOf(15), 15, "15 is a choice") eq(K.intervalOf("30"), 30, "a numeric string")
	eq(K.intervalOf(7), nil, "7 is not a choice") eq(K.intervalOf(-5), nil, "negative") eq(K.intervalOf(nil), nil, "nil")
	eq(K.intervalOf(0/0), nil, "NaN") eq(K.storedInterval(-1), 0, "unset storage reads as off")
	eq(table.concat(K.INTERVALS, ","), "5,10,15,30,60", "the dropdown's choices")
	eq(globalEvents.ChaosAutoSellTick.ms, 30000, "one global timer, 30 s")
	pl.st[Chaos.storage.shopAutoSeller] = 1
	pl.st[Chaos.storage.autosellRarity] = nil
	st = A.handleAction(pl, "as_sync")
	eq(st.interval, 0, "off by default") eq(#st.intervals, 5, "the choices are sent") eq(st.nextIn, nil, "no countdown when off")
	st = A.handleAction(pl, "asevery", {minutes = 7})
	eq(st.notice, "Bad request.", "7 minutes refused") eq(pl.st[Chaos.storage.autosellInterval], nil, "nothing stored")
	st = A.handleAction(pl, "asevery", {minutes = "10"})
	eq(st.interval, 10, "10 minutes set") eq(pl.st[Chaos.storage.autosellInterval], 10, "stored") eq(st.nextIn, 600, "first sale in 10 min")
	check(st.notice:find("every 10 minutes", 1, true) ~= nil, "notice: " .. tostring(st.notice))
	-- the tick: nothing due, nothing happens (and no scan of the online list: Game is not even defined)
	online[1] = pl
	local bag2 = item(32081, {items = {item(2400), item(2401, {count = 2})}})
	carry = {loot = bag2}
	pl.msgs = {}
	bank0 = pl.bank
	eq(A.tick(), 0, "not due yet")
	now = now + 599
	eq(A.tick(), 0, "one second early")
	eq(bag2.items[1].removed, false, "nothing sold early")
	now = now + 1
	eq(A.tick(), 1, "due: one sale")
	check(pl.bank > bank0 and bag2.items[1].removed == ((P[2400] or 0) > 0), "the bag was sold like the button does")
	check(pl.msgs[#pl.msgs] and pl.msgs[#pl.msgs]:find("from your Loot Bag", 1, true) ~= nil, "chat line of the timed sale")
	eq(A.auto[1].nextAt, now + 600, "next sale in 10 minutes")
	eq(A.tick(), 0, "not due again")
	-- a manual sale within 30 s of the due time delays the timed one to the next tick (shared limit), nextAt kept
	A.auto[1].nextAt = now
	A.lastBagSale[7] = now - 5
	bag2.items = {item(2400)}
	eq(A.tick(), 0, "the 30 s limit holds") eq(bag2.items[1].removed, false, "kept for the next tick")
	A.lastBagSale[7] = now - 31
	eq(A.tick(), 1, "then it sells")
	-- empty bag / no bag: no spam, schedule moves on
	pl.msgs = {}
	A.auto[1].nextAt = now
	carry = {}
	now = now + 31
	eq(A.tick(), 1, "no bag carried: a quiet no-op") eq(#pl.msgs, 0, "no message") eq(A.auto[1].nextAt, now + 600, "rescheduled")
	-- Pact over: the registry drops it; a character that left too
	pl.st[Chaos.storage.shopAutoSeller] = -1
	A.auto[1].nextAt = now
	A.tick()
	eq(A.auto[1], nil, "the unlock is gone: removed from the timer")
	-- login registers from storage; logout (Player() nil) drops the entry
	pl.st[Chaos.storage.shopAutoSeller] = 1
	pl.st[Chaos.storage.autosellInterval] = 60
	creatureEvents.ChaosAutoSellLogin.onLogin(pl)
	eq(A.auto[1].minutes, 60, "login: registered from storage") eq(A.auto[1].nextAt, now + 3600, "first sale one interval after login")
	online[1] = nil
	A.auto[1].nextAt = now
	eq(A.tick(), 0, "offline: nothing sold") eq(A.auto[1], nil, "offline: entry dropped")
	-- off again
	online[1] = pl
	A.handleAction(pl, "asevery", {minutes = 5})
	st = A.handleAction(pl, "asevery", {minutes = 0})
	eq(st.interval, 0, "off") eq(A.auto[1], nil, "unregistered")
	pl.st[Chaos.storage.shopAutoSeller] = -1
	pl.st[Chaos.storage.autosellInterval] = 15
	A.auto = {}
	creatureEvents.ChaosAutoSellLogin.onLogin(pl)
	eq(A.auto[1], nil, "no unlock: not registered at login")
	st = A.handleAction(pl, "asevery", {minutes = 5})
	eq(st.unlocked, false, "locked window") eq(pl.st[Chaos.storage.autosellInterval], 15, "locked: nothing stored")

	-- ------------------------------------------------------------ packets per sale (the client stutter, 2026-10-22)
	-- A model of the engine's updates for the open Loot Bag: without engine patch 0054 each removed item is a container
	-- packet and a stats packet (Player::postRemoveNotification -> sendStats), and the client redraws the whole window
	-- per packet. With the patch, player:beginContainerBatch / endContainerBatch hold them: one container packet per
	-- changed window and one stats packet per sale.
	local function engineModel(p, patched)
		p.packets, p.depth, p.dirty, p.statsDirty = {container = 0, stats = 0}, 0, false, false
		if patched then
			function p:beginContainerBatch() self.depth = self.depth + 1 return true end
			function p:endContainerBatch()
				if self.depth == 0 then return true end
				self.depth = self.depth - 1
				if self.depth == 0 then
					if self.dirty then self.packets.container = self.packets.container + 1 end
					if self.statsDirty then self.packets.stats = self.packets.stats + 1 end
					self.dirty, self.statsDirty = false, false
				end
				return true
			end
		else
			p.beginContainerBatch, p.endContainerBatch = nil, nil
		end
	end
	local function openBagItem(p, id, opts)
		local it = item(id, opts)
		function it:remove()
			self.removed = true
			if p.depth > 0 then
				p.dirty, p.statsDirty = true, true
			else
				p.packets.container = p.packets.container + 1
				p.packets.stats = p.packets.stats + 1
			end
			return true
		end
		return it
	end
	local function fullBag(p, n)
		local items = {}
		for k = 1, n do
			items[k] = openBagItem(p, 2401, {count = 1})
		end
		return item(32081, {items = items})
	end
	pl.st[Chaos.storage.shopAutoSeller] = 1
	pl.st[Chaos.storage.autosellRarity] = nil
	-- unpatched engine: Chaos.containerBatch just runs the sale; 2 packets per item
	engineModel(pl, false)
	local big = fullBag(pl, 255)
	carry = {loot = big}
	now = now + 31
	local sold = A.sellBag(pl)
	check(sold ~= nil and sold.gold > 0, "a full bag sells on an unpatched engine")
	eq(pl.packets.container, 255, "unpatched: one container packet per sold item (the stutter)")
	eq(pl.packets.stats, 255, "unpatched: one stats packet per sold item")
	-- patched engine: one container packet and one stats packet for the whole sale
	engineModel(pl, true)
	local big2 = fullBag(pl, 255)
	carry = {loot = big2}
	now = now + 31
	pl.msgs = {}
	local bankBefore = pl.bank
	st = A.handleAction(pl, "sell", {})
	eq(pl.packets.container, 1, "patched: one container packet per sale of 255 items")
	eq(pl.packets.stats, 1, "patched: one stats packet per sale")
	eq(pl.depth, 0, "the batch is closed after the sale")
	eq(#pl.msgs, 1, "one chat line per sale")
	check(st.notice and st.notice:find("from your Loot Bag", 1, true) ~= nil, "one window state with the notice")
	local removedAll = true
	for _, it in ipairs(big2.items) do removedAll = removedAll and it.removed end
	check(removedAll, "every item of the bag sold")
	check((P[2401] or 0) > 0, "the rope has an NPC price") eq(pl.bank - bankBefore, 255 * P[2401], "gold identical to the per-item sum")
	-- the timed sale goes through the same path
	A.auto[1] = {minutes = 5, nextAt = now + 31}
	online[1] = pl
	carry = {loot = fullBag(pl, 40)}
	now = now + 31
	engineModel(pl, true)
	eq(A.tick(), 1, "timed sale made")
	eq(pl.packets.container, 1, "timed sale: one container packet") eq(pl.packets.stats, 1, "timed sale: one stats packet")
	A.auto = {}
	-- an item that fails to remove is not paid, the others are; the batch still ends
	engineModel(pl, true)
	local stuck = openBagItem(pl, 2401)
	function stuck:remove() error("engine refused") end
	local okOne = openBagItem(pl, 2401, {count = 4})
	carry = {loot = item(32081, {items = {stuck, okOne}})}
	now = now + 31
	bankBefore = pl.bank
	local partial = A.sellBag(pl)
	eq(partial.gold, 4 * P[2401], "only what was removed is paid")
	eq(pl.bank - bankBefore, partial.gold, "bank matches the paid gold") eq(pl.depth, 0, "batch closed after a failed item")
	-- Chaos.containerBatch: nested pairs, the end runs on an error and the error comes back
	engineModel(pl, true)
	local r1, r2 = Chaos.containerBatch(pl, function(a, b) return a + b, "x" end, 2, 3)
	eq(r1, 5, "returns what fn returns") eq(r2, "x", "every value") eq(pl.depth, 0, "closed")
	local okE, errE = pcall(Chaos.containerBatch, pl, function() error("boom", 0) end)
	eq(okE, false, "the error comes back") eq(errE, "boom", "the same message") eq(pl.depth, 0, "closed after the error")
	Chaos.containerBatch(pl, function() Chaos.containerBatch(pl, function() eq(pl.depth, 2, "nested") end) eq(pl.depth, 1, "outer still held") end)
	eq(pl.depth, 0, "nested pairs balance")
	eq(Chaos.containerBatch(nil, function() return 7 end), 7, "no player: fn just runs")

	-- ------------------------------------------------------------ protected items and containers
	engineModel(pl, false)
	local ration = item(2401, {attrs = {chaos_storebound = 1}})
	local storeItem = item(2401)
	function storeItem:isStoreItem() return true end
	local lockedBox = item(1988, {attrs = {chaos_locked = 1}, items = {item(2401), item(2401, {count = 3})}})
	local boundBox = item(1988, {attrs = {chaos_storebound = 1}, items = {item(2401)}})
	local orbPouch = item(32082, {items = {item(2401)}})
	local plainBox = item(1988, {items = {item(2401)}})
	-- the Rune Bag (O502): runes inside it are never sold, they are not walked like the contents of any store pouch
	local runeBag = item(32096, {items = {item(2401, {count = 5}), item(2401)}})
	ChaosPouches.kindOfId = function(id) return (id == 32082 and "orbs") or (id == 32096 and "runes") or nil end
	carry = {loot = item(32081, {items = {ration, storeItem, lockedBox, boundBox, orbPouch, plainBox, runeBag}})}
	now = now + 31
	local guarded = A.sellBag(pl)
	eq(ration.removed, false, "a store-bound item is never sold")
	eq(storeItem.removed, false, "a store item is never sold")
	eq(lockedBox.items[1].removed or lockedBox.items[2].removed, false, "the contents of a locked container stay")
	eq(boundBox.items[1].removed, false, "the contents of a store-bound container stay")
	eq(orbPouch.items[1].removed, false, "the contents of a store pouch are not walked")
	eq(runeBag.items[1].removed or runeBag.items[2].removed, false, "the runes in a Rune Bag are never sold")
	eq(plainBox.items[1].removed, true, "a plain container's contents are still sold")
	eq(guarded.kept.protected, 2, "store-bound items counted as protected")
	ChaosPouches.kindOfId = nil
	eq(K.opensContents({container = true}), true, "a plain container is walked")
	eq(K.opensContents({container = true, locked = true}), false, "a locked one is not")
	eq(K.opensContents({container = true, storeBound = true}), false, "a store-bound one is not")
	eq(K.opensContents({container = true, pouch = true}), false, "a store pouch is not")
	eq(K.opensContents({container = false}), false, "not a container")
	eq(K.bagPlan({{ref = "s", id = 2401, count = 1, storeBound = true}}, {[2401] = 50}).gold, 0, "core: store-bound kept")
	os.time = realTime
end

if failures > 0 then
	error(failures .. " of " .. count .. " checks failed")
end
print("autosell_test: " .. count .. " checks OK")
