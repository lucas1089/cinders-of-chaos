-- Run from the server/ folder: luajit tests/potions_test.lua (and lua5.3; CI runs both)
-- Potions (server/README.md "Potions"): potions_core.lua and potions_config.lua; potions.lua and
-- data/lib/chaos_potions.lua on a mocked engine (an Everfull potion heals, is never used up, never runs out, leaves no
-- flask and keeps the potion exhaust; the kit / login grant; Veyra's lost-flask restore; no seller); the stock potions.lua as
-- tools/install_potions.py patches it (no flask, a higher tier still used up, the exhaust unchanged).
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

dofile("data/scripts/chaos/potions_core.lua")
local cfg = dofile("data/scripts/chaos/potions_config.lua")
local K = ChaosPotionsCore

-- ---------------------------------------------------------------- config
local HEALTH, MANA = cfg.everfull[1], cfg.everfull[2]
eq(HEALTH.sourceId, 7618, "the first health potion (level 1) is the Everfull one")
eq(MANA.sourceId, 7620, "the first mana potion (level 1) is the Everfull one")
eq(#cfg.everfull, 12, "two starting potions and ten upgrades (O245: seven tiers; O247: the spirit potion of tier 1, the supreme mana and spirit potions)")
eq(K.poolsOf(cfg, HEALTH)[1], "health", "a tier spends its key's pool")
check(HEALTH.id > 32084 and HEALTH.id <= 32090 and MANA.id > 32084 and MANA.id <= 32090,
	"server ids in the free range after the Everfull Ration, before the faction tokens")
check(HEALTH.id ~= MANA.id, "two ids")
check(HEALTH.description:find("^A flask that never empties%.") ~= nil and MANA.description:find("^A flask that never empties%.") ~= nil,
	"the descriptions say they never empty")
check(HEALTH.price > 0 and HEALTH.price <= 200 and MANA.price > 0 and MANA.price <= 200, "a cheap lost-flask restore")
-- O273: no charges anywhere in the config or in the descriptions
eq(cfg.flask, nil, "no flask charge table any more")
for _, e in ipairs(cfg.everfull) do
	check(not e.description:lower():find("charge", 1, true) and not e.description:lower():find("refill", 1, true),
		e.name .. ": the description says nothing of charges or refills")
	check(e.description:find("Cannot be traded or sold.", 1, true) ~= nil, e.name .. ": still bound")
end
for _, k in ipairs({"healthCharges", "manaCharges", "treeMaxCharges", "treeGainPct"}) do
	eq(cfg.storage[k], nil, "the retired storage key " .. k .. " is gone from the config")
end
for k, v in pairs(cfg.storage) do
	if k == "upgradeBase" then
		check(v == 7102510 and v + #K.upgradeTargets(cfg) - 1 <= 7102519, "the upgrade flags in their own block 7102510 - 7102519")
	else
		check(v >= 7102480 and v <= 7102489, "storage " .. k .. " in its block")
	end
end
eq(cfg.attr.storebound, "chaos_storebound", "store-bound like the Everfull Ration")
eq(cfg.attr.lock, "chaos_locked", "locked: no NPC buys it (engine patch 0009)")
eq(#cfg.flasks, 3, "the three flasks")

-- ---------------------------------------------------------------- core
local r = K.drink(cfg, {id = HEALTH.id, target = "self"})
eq(r.ok, true, "drinks")
eq(r.consume, false, "never used up")
eq(r.flask, nil, "no flask")
eq(r.health, HEALTH.health, "the health roll")
eq(r.mana, nil, "no mana from the health potion")
r = K.drink(cfg, {id = MANA.id, target = "player"})
eq(r.ok and r.mana == MANA.mana, true, "mana potion on another player")
r = K.drink(cfg, {id = HEALTH.id, target = "self", exhausted = true})
eq(r.why, "exhausted", "the exhaust still applies")
eq(K.drink(cfg, {id = HEALTH.id, target = "creature"}).why, "target", "not on a monster")
eq(K.drink(cfg, {id = 7591, target = "self"}).why, "unknown", "a stock potion is not Everfull")
eq(K.everfull(cfg, 7618), nil, "the stock health potion stays a consumable")
check(K.isFlask(cfg, 7636) and K.isFlask(cfg, 7634) and not K.isFlask(cfg, 7618), "flask ids")

-- O273: nobody sells them, the core has no seller rule and no charge rule left
eq(K.npcBuy, nil, "no seller rule")
for _, name in ipairs({"canDrink", "spend", "read", "maxCharges", "killGain", "add", "whole", "label", "eligibleKill", "safeRefill",
	"treeValues", "noticeDue", "clampStored"}) do
	eq(K[name], nil, "no charge rule: " .. name)
end
eq(K.baseFor(cfg, "health").id, HEALTH.id, "the tier 1 potion of the health slot") eq(K.baseFor(cfg, "mana").id, MANA.id, "and of the mana slot")
eq(K.baseFor(cfg, "spirit"), nil, "no such slot")

eq(K.grantDue(cfg, {granted = false, lastLogin = 0}), false, "brand new: the starter kit gives them")
eq(K.grantDue(cfg, {granted = false, lastLogin = 1700000000}), true, "an older character: once at login")
eq(K.grantDue(cfg, {granted = true, lastLogin = 1700000000}), false, "only once")

-- ---------------------------------------------------------------- potions.lua and the lib on a mocked engine
MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_SMALL, MESSAGE_INFO_DESCR, TALKTYPE_MONSTER_SAY = 19, 21, 22, 36
RETURNVALUE_NOERROR, RETURNVALUE_NOTENOUGHROOM, RETURNVALUE_YOUAREEXHAUSTED = 0, 4, 66
CONST_SLOT_FIRST, CONST_SLOT_LAST, CONST_SLOT_BACKPACK = 1, 10, 3
CONDITION_EXHAUST_HEAL, CONDITION_PARAM_TICKS, COMBAT_HEALING, COMBAT_MANADRAIN = 0x8000, 1, 128, 64
dofile("data/scripts/chaos/chaos_constants.lua")
local registered, actions = {}, {}
local installed = true
ItemType = function(id) return {getId = function() return installed and id or 0 end} end
local function event(name)
	local e = {name = name}
	function e:register() registered[name or "action"] = self end
	function e:type() end
	function e:id(id) actions[id] = self end
	return e
end
CreatureEvent, GlobalEvent = event, event
Action = function() return event(nil) end
local exhaustTicks
Condition = function(kind)
	local c = {kind = kind}
	function c:setParameter(k, v) if k == CONDITION_PARAM_TICKS then exhaustTicks = v end end
	return c
end
configKeys = {EX_ACTIONS_DELAY_INTERVAL = 1}
configManager = {getNumber = function() return 1000 end}

local function mkItem(id, count, kids)
	local it = {id = id, count = count or 1, attrs = {}, kids = kids, removed = 0}
	function it:getId() return self.id end
	function it:isContainer() return self.kids ~= nil end
	function it:getItems() return self.kids or {} end
	function it:getCustomAttribute(k) return self.attrs[k] end
	function it:setCustomAttribute(k, v) self.attrs[k] = v end
	function it:remove(n)
		self.removed = self.removed + (n or self.count)
		if (n == nil or n >= self.count) and self.parent then -- a whole item leaves its container
			for i, k in ipairs(self.parent.kids) do
				if k == self then table.remove(self.parent.kids, i) break end
			end
			self.parent = nil
		end
		return true
	end
	function it:addItemEx(item)
		if not self.kids or #self.kids >= (self.cap or 20) then return RETURNVALUE_NOTENOUGHROOM end
		self.kids[#self.kids + 1] = item
		item.parent = self
		return RETURNVALUE_NOERROR
	end
	return it
end
local created = {}
Game = {
	createItem = function(id, n) local it = mkItem(id, n) created[#created + 1] = it return it end,
	getTowns = function() return {} end,
	getReturnMessage = function() return "You are exhausted." end
}
local heals = {}
function doTargetCombat(source, target, kind, a, b)
	heals[#heals + 1] = {source = source, target = target, kind = kind, a = a, b = b}
	return true
end

local players = {}
local function mkPlayer(id, lastLogin)
	local p = {id = id, st = {}, msgs = {}, said = {}, conds = {}, money = 0, bank = 0, last = lastLogin or 1700000000}
	p.bp = mkItem(1988, 1, {})
	p.inbox = mkItem(14404, 1, {})
	function p:getId() return self.id end
	function p:getGuid() return self.id end
	function p:isCreature() return true end
	function p:isPlayer() return true end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:getLevel() return self.level or 1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:getLastLoginSaved() return self.last end
	function p:registerEvent() end
	function p:getMaxHealth() return 1000 end
	function p:getMaxMana() return 2000 end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:say(text) self.said[#self.said + 1] = text end
	function p:getCondition(kind) return self.conds[kind] end
	function p:addCondition(c) self.conds[c.kind] = c end
	function p:getSlotItem(slot) return slot == CONST_SLOT_BACKPACK and self.bp or nil end
	function p:getInbox() return self.inbox end
	function p:getDepotChest() return nil end
	function p:addItemEx(item) return self.bp:addItemEx(item) end
	function p:getMoney() return self.money end
	function p:getBankBalance() return self.bank end
	function p:removeMoney(n)
		if n > self.money then return false end
		self.money = self.money - n
		return true
	end
	function p:setBankBalance(n) self.bank = n return true end
	function p:removeTotalMoney(n)
		local fromHand = math.min(n, self.money)
		self.money, self.bank = self.money - fromHand, self.bank - (n - fromHand)
		return true
	end
	players[id] = p
	return p
end
Player = function(cid) return players[cid] end

dofile("data/scripts/chaos/potions.lua")
local PT = ChaosPotions
local drink = actions[HEALTH.id]
check(drink ~= nil and actions[MANA.id] == drink, "one action for both Everfull ids")
eq(actions[7618], nil, "the stock potions keep the base script")
eq(exhaustTicks, nil, "no CONDITION_EXHAUST_HEAL is built any more")
check(registered.ChaosPotionsLogin ~= nil, "login grant registered")

-- drinking: healed, not used up, no flask, exhaust set; a second drink while exhausted is refused. No charge anywhere.
local ann = mkPlayer(1)
local pot = mkItem(HEALTH.id)
heals, created = {}, {}
eq(drink.onUse(ann, pot, {}, ann, {}, true), true, "drinks")
eq(#heals, 1, "one heal")
eq(heals[1].kind, COMBAT_HEALING, "healing")
check(heals[1].a == heals[1].b and heals[1].a >= 185 and heals[1].a <= 235,
	"the health potion's roll 125-175 + 6% of 1,000 health (Everfull tier 1)")
eq(heals[1].target, ann, "on the drinker")
eq(pot.removed, 0, "the Everfull potion is not consumed")
eq(#created, 0, "no flask")
eq(#ann.bp.kids, 0, "nothing new in the backpack")
check(ann.conds[CONDITION_EXHAUST_HEAL] == nil, "no shared exhaust condition")
eq(ann.said[#ann.said], "Aaaah...", "the stock sound")
eq(drink.onUse(ann, pot, {}, ann, {}, true), true, "exhausted: handled")
eq(#heals, 1, "no second heal while exhausted")
eq(ann.msgs[#ann.msgs], "You are exhausted.", "the exhaust message")
-- the mana potion has its own wait: right after the health potion it works
local manaPot = mkItem(MANA.id)
local bob = mkPlayer(2)
drink.onUse(ann, manaPot, {}, bob, {}, false)
eq(heals[2].kind, COMBAT_MANADRAIN, "mana")
eq(heals[2].target, bob, "on another player")
eq(manaPot.removed, 0, "the mana one is not consumed either")
ann.conds = {}
local monster = {isCreature = function() return true end, isPlayer = function() return false end}
eq(drink.onUse(ann, pot, {}, monster, {}, false), false, "not on a monster")
eq(#heals, 2, "no heal on a monster")

-- the starter kit and the login grant: one of each, store-bound and locked, once
local cara = mkPlayer(3)
local kitBag = mkItem(1988, 1, {})
eq(PT.giveAll(cara, kitBag), 2, "the kit: both Everfull potions")
eq(#kitBag.kids, 2, "into the kit backpack")
eq(kitBag.kids[1].attrs.chaos_storebound, 1, "store-bound")
eq(kitBag.kids[1].attrs.chaos_locked, cfg.bindLock, "locked with the bind value")
check(cfg.bindLock ~= 0 and cfg.bindLock ~= 1, "bound for every lock check (not 0), not the client's grey player lock (1)")
-- a potion given before 2026-10-16 (lock 1: drawn as a dark flask) gets the bind value at the next login
local gus = mkPlayer(7)
local oldPot = mkItem(HEALTH.id, 1)
oldPot.attrs.chaos_locked, oldPot.attrs.chaos_storebound = 1, 1
local sent = 0
function oldPot:sendUpdate() sent = sent + 1 end
gus.bp.kids[1] = oldPot
gus.bp.kids[2] = mkItem(7618, 5)
eq(PT.rebind(gus), 1, "one old Everfull potion rebound")
eq(oldPot.attrs.chaos_locked, cfg.bindLock, "its lock value") eq(sent, 1, "sent again to the client")
eq(gus.bp.kids[2].attrs.chaos_locked, nil, "stock potions untouched")
eq(PT.rebind(gus), 0, "idempotent")
check(K.needsRebind(cfg, 1) and not K.needsRebind(cfg, cfg.bindLock), "needsRebind")
eq(cara.st[cfg.storage.granted], 1, "flag set")
cara.bp.kids[1] = kitBag
eq(PT.giveAll(cara), 0, "never a second one while it has them")
eq(registered.ChaosPotionsLogin.onLogin(cara), true, "login")
eq(#cara.bp.kids, 1, "the login grant gives nothing to a kit character")
local dan = mkPlayer(4)
registered.ChaosPotionsLogin.onLogin(dan)
eq(#dan.bp.kids, 2, "an older character gets both at login")
eq(dan.st[cfg.storage.granted], 1, "once")
-- O1314: the message says where each flask is: room for both, for one, for none; no backpack at all
eq(dan.msgs[#dan.msgs], "You received an Everfull Health Potion and an Everfull Mana Potion. They never run out.", "room for both: the message as it was")
for i, room in ipairs({0, 1}) do
	local ivo = mkPlayer(10 + i)
	ivo.bp.cap = room
	registered.ChaosPotionsLogin.onLogin(ivo)
	eq(#ivo.bp.kids, room, "in the backpack: " .. room) eq(#ivo.inbox.kids, 2 - room, "in the inbox: " .. (2 - room))
	eq(ivo.msgs[#ivo.msgs], "You received an Everfull Health Potion and an Everfull Mana Potion. They never run out."
		.. (room == 0 and " Your Everfull potions did not fit in your backpack: both are in your inbox. Make room in your backpack and move them there."
			or " Your Everfull Mana Potion did not fit in your backpack: it is in your inbox. Make room in your backpack and move it there. Your Everfull Health Potion is in your backpack."),
		"the message with room for " .. room)
end
eq(K.inboxNote({health = "backpack", mana = "backpack"}), nil, "both in the backpack: nothing to add")
eq(K.inboxNote(nil), nil, "nothing given: nothing to add")
eq(K.inboxNote({health = "inbox", mana = "backpack"}), " Your Everfull Health Potion did not fit in your backpack: it is in your inbox. Make room in your backpack and move it there. Your Everfull Mana Potion is in your backpack.", "only the health flask")
eq(K.inboxNote({health = "inbox"}), " Your Everfull Health Potion did not fit in your backpack: it is in your inbox. Make room in your backpack and move it there.", "a flask that was not given is not spoken of")
do -- every one of them has its Portuguese
	local ptText = io.open("data/scripts/chaos/i18n_strings.lua"):read("*a")
	for _, w in ipairs({{health = "inbox", mana = "inbox"}, {health = "inbox", mana = "backpack"}, {health = "backpack", mana = "inbox"}, {health = "inbox"}, {mana = "inbox"}}) do
		check(ptText:find('["' .. K.inboxNote(w) .. '"] =', 1, true) ~= nil, "pt-BR: " .. K.inboxNote(w))
	end
end
dan.bp.kids = {}
registered.ChaosPotionsLogin.onLogin(dan)
eq(#dan.bp.kids, 0, "not again (a lost one is bought from a potion seller)")
local eve = mkPlayer(5, 0)
registered.ChaosPotionsLogin.onLogin(eve)
eq(#eve.bp.kids, 0, "a brand-new character waits for its kit")
installed = false
local fay = mkPlayer(6)
eq(PT.giveAll(fay), 0, "not installed: nothing")
installed = true

-- O273: no potion seller: the library has no npcBuy (the ShopModule hook is gone) and says nothing of a seller
eq(PT.npcBuy, nil, "no seller function in the library") eq(PT.charges, nil, "no charges in the library") eq(PT.findStock, nil, "no stock fallback")
dan.money, dan.bank = 50, 100
eq(PT.ownedSlot(dan, "health"), false, "dan lost his flask") eq(PT.restorable(dan)[1].slot, "health", "he can ask Veyra for it (the grant flag is set)")

-- ---------------------------------------------------------------- the stock potions.lua, patched by install_potions.py
-- condensed from the stock script: the exhaust, a potion of each tier with its flask, the stock onUse
local STOCK = table.concat({
	"local exhaust = Condition(CONDITION_EXHAUST_HEAL)",
	"exhaust:setParameter(CONDITION_PARAM_TICKS, (configManager.getNumber(configKeys.EX_ACTIONS_DELAY_INTERVAL) - 100))",
	"local potions = {",
	"\t[7591] = {health = {425, 575}, level = 80, flask = 7635, description = \"Only of level 80 or above.\"},",
	"\t[7618] = {health = {125, 175}, flask = 7636},",
	"\t[7620] = {mana = {75, 125}, flask = 7636},",
	"\t[28076] = {health = {600, 800}, level = 100, flask = 7635, description = \"Only of level 100 or above.\"}",
	"}",
	"function onUse(player, item, fromPosition, target, toPosition, isHotkey)",
	"\tif type(target) == \"table\" and not target:isPlayer() then",
	"\t\treturn false",
	"\tend",
	"\tif player:getCondition(CONDITION_EXHAUST_HEAL) then",
	"\t\tplayer:sendTextMessage(MESSAGE_STATUS_SMALL, Game.getReturnMessage(RETURNVALUE_YOUAREEXHAUSTED))",
	"\t\treturn true",
	"\tend",
	"\tlocal potion = potions[item:getId()]",
	"\tif potion.level and player:getLevel() < potion.level then",
	"\t\tplayer:say(potion.description, TALKTYPE_MONSTER_SAY)",
	"\t\treturn true",
	"\tend",
	"\tif potion.health then",
	"\t\tdoTargetCombat(player, target, COMBAT_HEALING, potion.health[1], potion.health[2])",
	"\tend",
	"\tif potion.mana then",
	"\t\tdoTargetCombat(player, target, COMBAT_MANADRAIN, potion.mana[1], potion.mana[2])",
	"\tend",
	"\ttarget:say(\"Aaaah...\", TALKTYPE_MONSTER_SAY)",
	"\tplayer:addItem(potion.flask, 1)",
	"\tif potion.flask then player:addItem(potion.flask, 1) end",
	"\tlocal extra = player:addItem(potion.flask, 1) and 1 or 0 -- a flask inside an expression",
	"\tplayer:sendTextMessage(MESSAGE_STATUS_SMALL, \"You have an empty flask. Return it to a potion store for your deposit.\")",
	"\tplayer:addCondition(exhaust)",
	"\titem:remove(1)",
	"\treturn true",
	"end",
	""
}, "\r\n")

local SKIP = dofile("../tools/ci/testskip.lua")
if SKIP.python("potions_test.lua", "the stock script part") then
	local function runPatch(text, fn)
		local path = os.tmpname()
		local f = assert(io.open(path, "wb"))
		f:write(text)
		f:close()
		local cmd = "python3 -I -c \"import sys; sys.path.insert(0, 'tools'); import install_potions as a; "
			.. "c = a.read_config(); t = a.read(sys.argv[1]); n, k = a." .. fn .. "(t, c); a.write(sys.argv[1], n); "
			.. "print(k)\" " .. path
		local h = assert(io.popen(cmd))
		local k = tonumber((h:read("*a") or ""):match("%d+"))
		h:close()
		f = assert(io.open(path, "rb"))
		local out = f:read("*a")
		f:close()
		os.remove(path)
		return out, k
	end
	local patched, n = runPatch(STOCK, "patch_no_flasks")
	eq(n, 3, "three flask calls switched off")
	local again, n2 = runPatch(patched, "patch_no_flasks")
	eq(n2, 0, "second run: nothing to do")
	eq(again, patched, "second run changes nothing")
	patched = runPatch(patched, "patch_lua_deposits")
	check(not patched:find("deposit", 1, true), "the deposit text is gone")
	check(patched:find("Potions no longer leave an empty flask.", 1, true) ~= nil, "replaced by the config's text")
	check(not patched:gsub("\r\n", ""):find("\n", 1, true), "CRLF line ends kept")

	local env = setmetatable({}, {__index = _G})
	local chunk = assert((loadstring or load)(patched, "potions.lua", "t", env))
	if setfenv then
		setfenv(chunk, env)
	end
	chunk()
	local function stockDrink(p, id, level)
		local it = mkItem(id, 10)
		p.getLevel = function() return level or 300 end
		p.addItem = function(_, fid, c) created[#created + 1] = mkItem(fid, c) return created[#created] end
		local before = #heals
		env.onUse(p, it, {}, p, {}, true)
		return it, #heals - before
	end
	local gil = mkPlayer(7)
	created = {}
	local great, healed = stockDrink(gil, 7591)
	eq(healed, 1, "a higher tier heals")
	eq(great.removed, 1, "a higher tier is consumed")
	eq(#created, 0, "drinking leaves no flask")
	check(gil.conds[CONDITION_EXHAUST_HEAL] ~= nil, "the stock exhaust still applies")
	great, healed = stockDrink(gil, 7591)
	eq(healed, 0, "exhausted: no second potion")
	eq(great.removed, 0, "exhausted: not consumed")
	gil.conds = {}
	local first = stockDrink(gil, 7618)
	eq(first.removed, 1, "a stock Health Potion stays a consumable")
	gil.conds = {}
	local herbal = stockDrink(gil, 28076)
	eq(herbal.removed, 1, "a herbalist potion of the fork: consumed")
	eq(#created, 0, "and no flask from any of them")
end

-- the amount: fixed roll + percent of the maximum (owner 2026-10-22), tree Healing on top
do
	local lo = function(a) return a end
	eq(K.percent(cfg, 0), 3, "a level 0 potion: 3% of the maximum")
	eq(K.percent(cfg, 200), 5, "level 200: 5%")
	eq(K.percent(cfg, 5000), 10, "capped at 10%")
	eq(K.amount(cfg, {150, 250}, 80, 0, 0, lo), 150, "no pool: the roll alone")
	eq(K.amount(cfg, {150, 250}, 80, 10000, 0, lo), 530, "great mana potion on 10,000 mana: 150 + 3.8%")
	eq(K.amount(cfg, {150, 250}, 80, 10000, 20, lo), 636, "and +20% tree Healing")
	check(K.amount(cfg, {150, 250}, 80, 50000, 0, lo) > K.amount(cfg, {150, 250}, 80, 10000, 0, lo),
		"a larger pool gets more from the same potion")
	eq(K.amount(cfg, {75, 75}, 0, 1000, 0), 105, "a fixed roll without rand range")
	-- an Everfull drink: the percent of its tier, at any level (owner 2026-10-25)
	eq(K.percent(cfg, 0, 1), 6, "Everfull tier 1: 6%")
	eq(K.percent(cfg, 200, 4), 12, "Everfull tier 4: 12%, not the level curve")
	eq(K.percent(cfg, 80, nil), 3.8, "no tier: the stock curve")
	eq(K.amount(cfg, {125, 125}, 0, 10000, 0, lo, 1), 725, "everfull health potion on 10,000 health: 125 + 6%")
	eq(K.amount(cfg, {150, 150}, 80, 10000, 20, lo, 2), 1140, "everfull great mana, +20% tree Healing: (150 + 8%) x 1.2")
end

-- ---------------------------------------------------------------- unlimited flasks (O273)
do
	local keys = {}
	for _, v in pairs(cfg.storage) do
		check(not keys[v], "storage keys are distinct (" .. v .. ")") keys[v] = true
	end
	-- the old charge storage a live character may still hold is inert: set to 0 (an empty flask of before), the drink works
	local gwen = mkPlayer(30)
	local OLD = {7102482, 7102483, 7102484, 7102485}
	for _, k in ipairs(OLD) do gwen.st[k] = 0 end
	local flaskItem = mkItem(HEALTH.id)
	heals = {}
	local writes = 0
	local realSet = gwen.setStorageValue
	gwen.setStorageValue = function(self, k, v) writes = writes + 1 return realSet(self, k, v) end
	for i = 1, 40 do -- far past the old 5 charges, the wait passing between drinks
		os.mtime = function() return 100000 * i end
		eq(drink.onUse(gwen, flaskItem, {}, gwen, {}, true), true, "drink " .. i)
	end
	eq(#heals, 40, "forty drinks, forty heals: the flask never empties")
	eq(writes, 0, "a drink writes no storage")
	for _, k in ipairs(OLD) do eq(gwen.st[k], 0, "the leftover value " .. k .. " is untouched and harmless") end
	eq(flaskItem.removed, 0, "the flask item is never removed")
	check(not gwen.msgs[#gwen.msgs] or not gwen.msgs[#gwen.msgs]:find("flask", 1, true), "no flask status line")
	local manaItem = mkItem(MANA.id)
	os.mtime = function() return 9000000 end
	drink.onUse(gwen, manaItem, {}, gwen, {}, true)
	eq(heals[#heals].kind, COMBAT_MANADRAIN, "the mana flask drinks too (its own wait)")
	-- the wait still applies: two drinks inside the wait heal once
	local hal = mkPlayer(31)
	heals = {}
	os.mtime = function() return 20000000 end
	drink.onUse(hal, flaskItem, {}, hal, {}, false)
	os.mtime = function() return 20000000 + 100 end
	drink.onUse(hal, flaskItem, {}, hal, {}, false)
	eq(#heals, 1, "the exhaust still holds a second drink back") eq(hal.msgs[#hal.msgs], "You are exhausted.", "and says so")
	os.mtime = function() return 20000000 + 2000 end
	drink.onUse(hal, flaskItem, {}, hal, {}, false)
	eq(#heals, 2, "after the wait it drinks again")
	-- a drink on another player costs the drinker nothing
	local hanna = mkPlayer(32)
	os.mtime = function() return 30000000 end
	drink.onUse(hal, flaskItem, {}, hanna, {}, false)
	eq(heals[#heals].target, hanna, "heals the other player")
	-- another item of the same id works the same (no per-item state)
	local copy = mkItem(HEALTH.id, 3)
	os.mtime = function() return 31000000 end
	eq(drink.onUse(hal, copy, {}, hal, {}, false), true, "a copy drinks") eq(copy.removed, 0, "and is not consumed")
	os.mtime = nil
	-- the retired file registers nothing
	local before = 0
	for _ in pairs(registered) do before = before + 1 end
	dofile("data/scripts/chaos/potion_flasks.lua")
	local after = 0
	for _ in pairs(registered) do after = after + 1 end
	eq(after, before, "potion_flasks.lua is a stub: it registers nothing") eq(ChaosPotionFlasks, nil, "and defines nothing")
	eq(registered.ChaosFlaskDeath, nil, "no kill refill event") eq(registered.ChaosFlaskSafeThink, nil, "no temple refill think")
end

-- ---------------------------------------------------------------- higher tiers (O245)
do
	local apo = dofile("data/scripts/chaos/apothecary_config.lua")
	local askOf, levelOf = {}, {}
	for _, x in ipairs(apo.potions) do askOf[x.id], levelOf[x.id] = x.price, x.level end
	local up = K.upgradeTargets(cfg)
	eq(#up, 10, "ten upgrades") eq(#K.upgradeTargets({everfull = {}}), 0, "none without entries")
	local seenId, seenSrc = {}, {}
	for _, e in ipairs(up) do
		check(e.id >= 32261 and e.id <= 32280, e.name .. ": server id in the reserved range 32261..32280")
		check(not seenId[e.id] and (e.materialId or not seenSrc[e.sourceId]), e.name .. ": own id and own source")
		seenId[e.id], seenSrc[e.sourceId] = true, true
		local mat = K.materialOf(cfg, e)
		check(askOf[mat.id] ~= nil, e.name .. ": Veyra sells the potion her task takes (" .. mat.id .. ")")
		if not e.materialId then
			eq(e.level, levelOf[e.sourceId], e.name .. ": the stock potion's level (apothecary_config.lua)")
			eq(mat.count, cfg.upgrade.materials, e.name .. ": the standard number of potions")
		end
		eq(e.price, mat.count * askOf[mat.id], e.name .. ": a lost flask costs the materials' worth")
		check(e.description:find("^A flask") ~= nil and (e.level == 0 or e.description:find("level " .. e.level, 1, true) ~= nil), e.name .. ": description")
		check(e.name:find("^everfull ") ~= nil and e.plural == e.name .. "s", e.name .. ": name and plural")
		check(K.upgradeStorage(cfg, e.id) >= 7102510 and K.upgradeStorage(cfg, e.id) <= 7102519, e.name .. ": its flag in the block")
		check(cfg.upgrade.coins[e.tier] ~= nil and K.upgradeCoins(cfg, e.id) == cfg.upgrade.coins[e.tier], e.name .. ": a store price")
		local pools = K.poolsOf(cfg, e)
		eq(#pools, e.line == "spirit" and 2 or 1, e.name .. ": pools")
		local from = e.from and K.everfull(cfg, e.from[1])
		check(from ~= nil and (from.tier == e.tier - 1 or (e.line == "spirit" and e.tier == 1 and from.line == "health" and from.tier == 1)),
			e.name .. ": made from the previous tier (the spirit potion of tier 1 from the health potion of tier 1)")
		check(from ~= nil and (from.line == e.line or e.line == "spirit" and e.tier == 1), e.name .. ": made from its own line")
	end
	-- O247: every line has all four tiers, once each; the flags fit their block; the looks are twelve own client items
	do
		local seenTier, looks, nLooks = {}, {}, 0
		for _, e in ipairs(cfg.everfull) do
			local k = e.line .. e.tier
			seenTier[k] = (seenTier[k] or 0) + 1
			check(e.clientId and e.clientId >= 38645 and e.clientId <= 38656 and not looks[e.clientId], e.name .. ": its own client item of pair 44")
			looks[e.clientId], nLooks = true, nLooks + 1
		end
		for _, line in ipairs({"health", "mana", "spirit"}) do
			for tier = 1, 4 do eq(seenTier[line .. tier], 1, line .. " tier " .. tier .. " exists once") end
		end
		eq(nLooks, 12, "twelve looks")
		check(#K.upgradeTargets(cfg) <= 10, "the upgrade flags fit the block 7102510-7102519")
		-- the nine entries of O245 keep their place: a flag set before must still mean the same tier
		local order = {32261, 32262, 32263, 32264, 32265, 32266, 32267, 32268, 32269, 32270}
		for i, id in ipairs(order) do eq(K.upgradeStorage(cfg, id), cfg.storage.upgradeBase + i - 1, "the flag of " .. id .. " is place " .. i) end
		-- rolls in proportion to the existing lines
		local function avg(r) return (r[1] + r[2]) / 2 end
		local by = {}
		for _, e in ipairs(cfg.everfull) do by[e.line .. e.tier] = e end
		for tier = 1, 4 do
			local s, h, m = by["spirit" .. tier], by["health" .. tier], by["mana" .. tier]
			check(avg(s.health) / avg(h.health) > 0.5 and avg(s.health) / avg(h.health) < 0.75, "spirit tier " .. tier .. ": the health roll is about 60% of the health potion's")
			check(avg(s.mana) / avg(m.mana) > 0.45 and avg(s.mana) / avg(m.mana) < 0.85, "spirit tier " .. tier .. ": the mana roll is a part of the mana potion's")
		end
		local up3, up4 = avg(by.mana3.mana), avg(by.mana4.mana)
		local hp3, hp4 = avg(by.health3.health), avg(by.health4.health)
		check(math.abs(up4 / up3 - hp4 / hp3) < 0.06, "supreme mana sits above ultimate mana as supreme health sits above ultimate health")
		eq(by.spirit1.level, 0, "spirit tier 1 needs no level") eq(by.mana4.level, 200, "supreme mana: level 200") eq(by.spirit4.level, 200, "supreme spirit: level 200")
	end
	local byId = {}
	for _, e in ipairs(cfg.everfull) do byId[e.id] = e end
	eq(byId[32261].health[1], 425, "great health roll") eq(byId[32264].health[2], 850, "ultimate health roll")
	eq(byId[32267].level, 200, "supreme health level") eq(byId[32265].mana[1], 425, "ultimate mana roll")
	eq(byId[32263].mana[2], 200, "great spirit mana roll") eq(byId[32266].health[1], 420, "ultimate spirit health roll")
	eq(K.upgradeStorage(cfg, 32085), nil, "a starting potion has no flag") eq(K.upgradeCoins(cfg, 32086), nil, "and no price")
	check(cfg.upgrade.coins[1] < cfg.upgrade.coins[2] and cfg.upgrade.coins[2] < cfg.upgrade.coins[3] and cfg.upgrade.coins[3] < cfg.upgrade.coins[4], "the price grows by tier")
	eq(cfg.upgrade.coins[1], 20, "the swap to the spirit potion of tier 1: 20 coins") eq(cfg.upgrade.coins[4], 70, "tier 4: 70 coins")
	eq(K.materialOf(cfg, byId[32261]).id, 7591, "Veyra's task takes the stock potion by default") eq(K.materialOf(cfg, byId[32261]).count, 40, "40 of them")
	eq(K.materialOf(cfg, byId[32268]).id, 7618, "the spirit potion of tier 1: health potions") eq(K.materialOf(cfg, byId[32268]).name, "health potions", "named")
	eq(K.materialOf(cfg, byId[32269]).count, 60, "the supreme mana potion: 60") eq(K.materialOf(cfg, byId[32269]).id, 26029, "ultimate mana potions")
	eq(K.materialOf(cfg, byId[32270]).name, "ultimate spirit potions", "supreme spirit takes ultimate spirit potions")

	-- the drink core
	r = K.drink(cfg, {id = 32261, target = "self", level = 79})
	eq(r.why, "level", "below the stock potion's level: refused") eq(r.args[1], 80, "with its level")
	eq(K.drink(cfg, {id = 32261, target = "self", level = 80}).ok, true, "at the level")
	eq(K.drink(cfg, {id = 32261, target = "self"}).ok, true, "no level given: not checked (the old callers)")
	r = K.drink(cfg, {id = 32263, target = "self", level = 100})
	check(r.ok and #r.pools == 2 and r.health ~= nil and r.mana ~= nil, "a spirit potion heals and restores mana, two waits")
	eq(r.consume, false, "never used up") eq(K.drink(cfg, {id = 32263, target = "self", level = 100, exhausted = true}).why, "exhausted", "the wait holds")
	eq(K.drink(cfg, {id = 32263, target = "self", level = 100, charges = 0}).ok, true, "a leftover charge value in the input is ignored")

	-- the check
	local function chk(over)
		local s = {id = 32261, installed = true, level = 100, held = {32085}, mode = "quest", materials = 40, materialName = "great health potions"}
		for k, v in pairs(over or {}) do s[k] = v end
		return K.upgradeCheck(cfg, s)
	end
	eq(chk().ok, true, "the happy path") eq(chk().from, 32085, "from the starting potion") eq(chk().materials, 40, "40 stock potions")
	eq(chk({mode = "store", materials = 0}).ok, true, "the store needs no materials") eq(chk({mode = "store"}).materials, 0, "and takes none")
	eq(chk({id = 32085}).why, "unknown", "a starting potion is not an upgrade") eq(chk({id = 7591}).why, "unknown", "nor a stock one")
	eq(chk({installed = false}).why, "installed", "not installed") eq(chk({level = 79}).why, "level", "the level")
	eq(chk({done = true}).why, "done", "once per tier") eq(chk({held = {}}).why, "missing", "no flask")
	eq(chk({held = {32086}}).why, "missing", "the other slot's flask does not count")
	eq(chk({held = {32085, 32085}}).why, "duplicate", "two flasks of the slot")
	eq(chk({held = {32085, 32261}}).why, "duplicate", "two tiers of the slot")
	eq(chk({id = 32264, level = 200, held = {32085}}).why, "tier", "a tier cannot be skipped")
	eq(chk({id = 32264, level = 200, held = {32263}}).why, "tier", "the spirit line does not turn into the health line")
	eq(chk({id = 32266, level = 200, held = {32261}}).why, "tier", "nor the health line into the spirit line")
	eq(chk({id = 32268, level = 1, held = {32085}, materials = 40}).ok, true, "the spirit line starts from the health flask of tier 1 (spirit tier 1)")
	eq(chk({id = 32268, level = 1, held = {32085}, materials = 40}).materials, 40, "for 40 stock potions")
	eq(chk({id = 32268, level = 1, held = {32261}}).why, "tier", "the spirit potion of tier 1 is made from the health potion of tier 1 only")
	eq(chk({id = 32263, held = {32085}}).why, "tier", "great spirit now needs the spirit potion of tier 1, not the health flask")
	eq(chk({id = 32263, held = {32268}}).ok, true, "great spirit is made from the spirit potion of tier 1")
	eq(chk({id = 32269, level = 200, held = {32265}, materials = 60}).ok, true, "supreme mana from ultimate mana") eq(chk({id = 32269, level = 200, held = {32265}, materials = 60}).materials, 60, "for 60 potions")
	eq(chk({id = 32269, level = 200, held = {32265}, materials = 59}).why, "materials", "one short of 60")
	eq(chk({id = 32269, level = 199, held = {32265}, mode = "store"}).why, "level", "supreme mana: level 200")
	eq(chk({id = 32269, level = 200, held = {32262}, mode = "store"}).why, "tier", "supreme mana: not from great mana")
	eq(chk({id = 32270, level = 200, held = {32266}, mode = "store"}).ok, true, "supreme spirit from ultimate spirit")
	eq(chk({id = 32270, level = 200, held = {32264}, mode = "store"}).why, "tier", "supreme spirit: not from ultimate health")
	eq(chk({materials = 39}).why, "materials", "one short") eq(chk({materials = 39}).args[1], 40, "says how many")
	eq(chk({materials = false}).why, "materials", "unknown count: refused")
	eq(chk({level = "x"}).why, "level", "a bad level is not trusted") eq(chk({held = {99999}}).why, "missing", "unknown ids are not flasks")

	-- the restore rule
	local earned = {byId[32261], byId[32264], byId[32262]}
	eq(K.restoreFor(cfg, "health", {}, earned).id, 32264, "the highest earned tier of the slot comes back")
	eq(K.restoreFor(cfg, "mana", {}, earned).id, 32262, "per slot")
	eq(K.restoreFor(cfg, "health", {32261}, earned), nil, "nothing while the slot holds a flask")
	eq(K.restoreFor(cfg, "mana", {}, {}), nil, "nothing earned: nothing back")
	-- without an earned tier the granted character gets the tier 1 potion of the slot back; an ungranted one gets nothing
	eq(K.restoreFor(cfg, "health", {}, {}, true).id, HEALTH.id, "granted, nothing earned: the tier 1 health potion")
	eq(K.restoreFor(cfg, "mana", {}, {}, true).id, MANA.id, "and the tier 1 mana potion")
	eq(K.restoreFor(cfg, "health", {}, {}, false), nil, "not granted: nothing (a new character waits for its kit)")
	eq(K.restoreFor(cfg, "health", {}, {}), nil, "no flag given: nothing")
	eq(K.restoreFor(cfg, "health", {32085}, {}, true), nil, "a flask held (any tier): nothing, granted or not")
	eq(K.restoreFor(cfg, "health", {32264}, {}, true), nil, "a higher tier held: nothing")
	eq(K.restoreFor(cfg, "health", {32086}, {}, true).id, HEALTH.id, "the other slot's flask does not count")
	eq(K.restoreFor(cfg, "health", {}, {byId[32261]}, true).id, 32261, "an earned tier beats the tier 1 potion")

	-- the engine side
	local function bound(id, lock) local it = mkItem(id) it.attrs.chaos_storebound, it.attrs.chaos_locked = 1, lock or cfg.bindLock return it end
	local function stockStack(player, n) local st = mkItem(7591, n) player.bp.kids[#player.bp.kids + 1] = st st.parent = player.bp return st end
	local function ext(pl)
		function pl:getName() return "P" .. self.id end
		function pl:getItemCount(id) local n = 0 for _, k in ipairs(self.bp.kids) do if k.id == id then n = n + k.count end end return n end
		function pl:removeItem(id, n)
			if self:getItemCount(id) < n then return false end
			local snapshot = {}
			for i, k in ipairs(self.bp.kids) do snapshot[i] = k end
			for _, k in ipairs(snapshot) do
				if k.id == id and n > 0 then
					local take = math.min(n, k.count)
					k.count = k.count - take n = n - take
					if k.count == 0 then k:remove() end
				end
			end
			return true
		end
		function pl:addItem(id, n) local it = mkItem(id, n) self.bp:addItemEx(it) return it end
		return pl
	end
	local function holder(id, level, lockv, ...)
		local pl = ext(mkPlayer(id)) pl.level = level or 100
		local fl = bound(HEALTH.id, lockv) pl.bp.kids[1] = fl fl.parent = pl.bp
		return pl, fl
	end
	local flagH = K.upgradeStorage(cfg, 32261)

	-- Veyra's task: the swap, atomic, the attributes kept. A leftover charge value of before O273 is neither read nor written.
	local pl, fl = holder(60, 100, 5)
	pl.st[7102482] = 230 pl.st[7102483] = 40
	local st = stockStack(pl, 45)
	eq(PT.upgradeCheck(pl, 32261, "quest").ok, true, "check: ready")
	local ok, why, args = PT.upgrade(pl, 32261, "quest")
	eq(ok, true, "the quest swap")
	local ids = {}
	for _, k in ipairs(pl.bp.kids) do ids[#ids + 1] = k.id end
	check(#ids == 2 and ids[1] == 7591 and ids[2] == 32261, "the old flask is gone, the new one is there (and the leftover stock)")
	eq(fl.removed, 1, "the old item was removed") eq(st.count, 5, "40 of the 45 stock potions were taken")
	local new = pl.bp.kids[2]
	eq(new.attrs.chaos_storebound, 1, "bound kept") eq(new.attrs.chaos_locked, 5, "the lock value kept")
	eq(pl.st[flagH], 1, "the tier is marked done")
	eq(pl.st[7102482], 230, "a leftover charge value is untouched") eq(pl.st[7102483], 40, "and the other one")
	ok, why = PT.upgrade(pl, 32261, "quest")
	eq(ok, false, "a second time: refused") eq(why, "You already have this upgrade.", "because it is done")
	ok, why = PT.upgrade(pl, 32261, "store")
	eq(ok, false, "not by the store either")
	eq(PT.ownedSlot(pl, "health"), true, "the slot holds the new tier") eq(PT.owned(pl, 32085), false, "and not the old")
	-- the next tier needs its level and its materials
	pl.level = 100
	ok, why = PT.upgrade(pl, 32264, "quest")
	eq(ok, false, "ultimate at level 100: refused") eq(why, "This flask is for level %d and up, and you are not there yet.", "the level")
	pl.level = 130
	ok, why, args = PT.upgrade(pl, 32264, "quest")
	eq(ok, false, "ultimate without materials: refused") eq(args[1], 40, "needs 40") eq(args[2], "ultimate health potions", "of its own tier")
	eq(#pl.bp.kids, 2, "nothing changed")
	-- the store does the same swap without the materials
	ok = PT.upgrade(pl, 32264, "store")
	eq(ok, true, "the store swap") eq(pl.bp.kids[2].id, 32264, "the new tier") eq(pl.bp.kids[2].attrs.chaos_locked, 5, "attributes kept again")
	eq(pl.st[K.upgradeStorage(cfg, 32264)], 1, "marked") eq(st.count, 5, "no materials taken by the store")

	-- refusals change nothing
	local function untouched(pl2, label, id, mode)
		local before = #pl2.bp.kids
		local ok2 = PT.upgrade(pl2, id or 32261, mode or "quest")
		eq(ok2, false, label) eq(#pl2.bp.kids, before, label .. ": nothing moved")
		eq(pl2.st[K.upgradeStorage(cfg, id or 32261)], nil, label .. ": no flag")
	end
	local lo = holder(61, 79) stockStack(lo, 40) untouched(lo, "level 79")
	local poor = holder(62, 100) stockStack(poor, 39) untouched(poor, "39 materials")
	eq(poor.bp.kids[2].count, 39, "the 39 are still there")
	local none = ext(mkPlayer(63)) none.level = 100 stockStack(none, 40) untouched(none, "no flask at all")
	local twin = holder(64, 100) twin.bp.kids[2] = bound(HEALTH.id) twin.bp.kids[2].parent = twin.bp stockStack(twin, 40) untouched(twin, "two flasks")
	local wrongTier = holder(65, 200) stockStack(wrongTier, 40) untouched(wrongTier, "skipping a tier", 32264)

	-- no room: the new flask finds no place, nothing is taken
	local full = holder(66, 100) stockStack(full, 40)
	full.bp.cap, full.inbox.cap = #full.bp.kids, 0
	local nOk, nWhy = PT.upgrade(full, 32261, "quest")
	eq(nOk, false, "no room: refused") eq(nWhy, "You have no room for it.", "says so")
	eq(full.bp.kids[1].id, HEALTH.id, "the old flask is still there") eq(full.bp.kids[2].count, 40, "the materials are still there")
	eq(full.st[flagH], nil, "no flag")

	-- the flask in the inbox is found and swapped in place of the search (it must not be lost)
	local inb = ext(mkPlayer(67)) inb.level = 100
	local boxed = bound(HEALTH.id) inb.inbox.kids[1] = boxed boxed.parent = inb.inbox
	eq(PT.upgrade(inb, 32261, "store"), true, "a flask in the inbox is found")
	eq(#inb.inbox.kids, 0, "the old one left the inbox") eq(inb.bp.kids[1].id, 32261, "the new one is in the backpack")

	-- an error in the middle undoes everything (the old flask stays, no flag, materials back)
	local boom = holder(68, 100) stockStack(boom, 40)
	local realSet = boom.setStorageValue
	boom.setStorageValue = function(self, k, v) if k == flagH and v == 1 then error("boom") end return realSet(self, k, v) end
	local silent = print print = function() end
	local bOk = PT.upgrade(boom, 32261, "quest")
	print = silent
	eq(bOk, false, "an error: refused") eq(boom.bp.kids[1].id, HEALTH.id, "the old flask is kept")
	eq(boom:getItemCount(7591), 40, "the materials are given back") eq(boom:getItemCount(32261), 0, "no new flask is left")
	boom.setStorageValue = realSet
	eq(boom.st[flagH], nil, "no flag")
	-- the old flask cannot be removed: undone as well
	local stuck = holder(69, 100) stockStack(stuck, 40)
	stuck.bp.kids[1].remove = function() return false end
	eq(PT.upgrade(stuck, 32261, "quest"), false, "a flask that will not go: refused")
	eq(stuck:getItemCount(7591), 40, "materials back") eq(stuck.st[flagH], 0, "flag back") eq(#stuck.bp.kids, 2, "no new flask left")

	-- two clicks: the second finds the swap done
	local dbl = holder(70, 100)
	eq(PT.upgrade(dbl, 32261, "store"), true, "first click") eq(PT.upgrade(dbl, 32261, "store"), false, "second click")
	eq(PT.owned(dbl, 32261), true, "one new flask") eq(#dbl.bp.kids, 1, "and only one item")

	-- the spirit line: from the health flask, spends both pools
	local sp = holder(71, 100)
	eq(PT.upgrade(sp, 32263, "store"), false, "health flask -> great spirit: not directly (O247)")
	eq(PT.upgrade(sp, 32268, "store"), true, "health flask -> spirit potion of tier 1")
	eq(PT.upgrade(sp, 32263, "store"), true, "spirit tier 1 -> great spirit")
	eq(PT.upgrade(sp, 32261, "store"), false, "then the health line is closed to it (no health flask)")
	sp.level = 130
	eq(PT.upgrade(sp, 32266, "store"), true, "great spirit -> ultimate spirit")
	eq(sp.bp.kids[1].id, 32266, "one item in the slot")
	local heal = {}
	local action = actions[32266]
	check(action ~= nil, "the new ids have the drink action")
	heals = {}
	os.mtime = function() return 1000000 end
	eq(action.onUse(sp, sp.bp.kids[1], {}, sp, {}, false), true, "a spirit drink")
	eq(#heals, 2, "health and mana") eq(sp.bp.kids[1].removed, 0, "never used up")
	eq(action.onUse(sp, sp.bp.kids[1], {}, sp, {}, false), true, "a second drink inside the wait: handled")
	eq(#heals, 2, "held back by the wait (both kinds)")
	os.mtime = function() return 2000000 end
	action.onUse(sp, sp.bp.kids[1], {}, sp, {}, false)
	eq(#heals, 4, "after the wait it drinks again, any number of times")
	-- a spirit drink sets both waits: the health flask cannot be drunk right after it (it is the same slot) and the wait
	-- of the mana kind is set too
	eq(sp.st[7102482], nil, "no charge storage written") eq(sp.st[7102483], nil, "none at all")
	os.mtime = nil
	-- a drink below the potion's level
	local young = holder(72, 100)
	PT.upgrade(young, 32261, "store")
	young.level = 79
	heals = {}
	action.onUse(young, young.bp.kids[1], {}, young, {}, false)
	eq(#heals, 0, "below the stock potion's level: no drink") eq(young.msgs[#young.msgs], "Only characters of level 80 or above may drink this fluid.", "told")

	-- the starter kit and the login grant never make a second flask of a slot
	local up2 = holder(74, 100)
	PT.upgrade(up2, 32261, "store")
	eq(PT.giveAll(up2), 1, "giveAll only fills the mana slot") eq(PT.ownedSlot(up2, "mana"), true, "the mana flask came")
	eq(PT.owned(up2, HEALTH.id), false, "and no starting health flask beside the great one")
	eq(PT.giveAll(up2), 0, "a second grant gives nothing at all")

	-- a lost flask: the highest earned tier comes back for its price, once
	local lost = holder(75, 130)
	PT.upgrade(lost, 32261, "store") PT.upgrade(lost, 32264, "store")
	for i = #lost.bp.kids, 1, -1 do lost.bp.kids[i]:remove() end
	eq(PT.ownedSlot(lost, "health"), false, "the flask is gone")
	lost.money, lost.bank = 100, 0
	local rOk, rWhy = PT.restore(lost.id, "health")
	eq(rOk, false, "too poor") eq(rWhy, "You do not have enough money.", "says so")
	lost.money, lost.bank = 10000, 5000
	rOk, rWhy = PT.restore(lost.id, "health")
	eq(rOk, true, "restored") eq(rWhy.id, 32264, "the ultimate flask") eq(lost.money + lost.bank, 15000 - byId[32264].price, "for its price")
	eq(lost.bp.kids[1].attrs.chaos_storebound, 1, "bound")
	eq(PT.restore(lost.id, "health"), false, "not again while it holds one")
	eq(select(2, PT.restore(lost.id, "mana")), "I have nothing to give back.", "nothing earned for the mana slot, and no grant flag")

	-- a lost tier 1 potion (Veyra's {lost}, O273: nobody sells it any more): only a character that was granted it, only
	-- with no Everfull item of the slot anywhere, for its price, once
	local gone = ext(mkPlayer(76)) gone.level = 10
	eq(#PT.restorable(gone), 0, "a character never granted (a brand-new one, still on its kit) has nothing to restore")
	eq(PT.restore(gone.id, "health"), false, "and cannot ask for one")
	gone.st[cfg.storage.granted] = 1
	eq(#PT.restorable(gone), 2, "granted and holding nothing: both slots")
	gone.money, gone.bank = 60, 40
	eq((PT.restore(gone.id, "mana")), true, "restore needs the price: exactly 100 gold is enough")
	eq(gone.money + gone.bank, 0, "paid the plain price")
	eq(gone.bp.kids[1].id, MANA.id, "the tier 1 mana potion") eq(gone.bp.kids[1].attrs.chaos_storebound, 1, "bound") eq(gone.bp.kids[1].attrs.chaos_locked, cfg.bindLock, "locked")
	eq(PT.restore(gone.id, "mana"), false, "not a second one") eq(#PT.restorable(gone), 1, "only the health slot is left")
	local rich = ext(mkPlayer(77)) rich.level = 10 rich.st[cfg.storage.granted] = 1 rich.money = 1000
	local poorOk, poorWhy = PT.restore(ext(mkPlayer(78)).id, "health")
	eq(poorOk, false, "a player with no grant flag: refused") eq(poorWhy, "I have nothing to give back.", "says so")
	-- a flask held in the inbox, the store purse or a depot counts as held: no second one
	rich.inbox.kids[1] = bound(HEALTH.id) rich.inbox.kids[1].parent = rich.inbox
	eq(PT.restore(rich.id, "health"), false, "a flask in the inbox: nothing to restore") eq(rich.money, 1000, "nothing was paid")
	-- a pile of items hides nothing: a flask behind thousands of items of a container is still found
	for i = 1, 3000 do rich.bp.kids[#rich.bp.kids + 1] = mkItem(2148) end
	rich.bp.kids[#rich.bp.kids + 1] = bound(MANA.id)
	eq(PT.ownedSlot(rich, "mana"), true, "a flask past the 3000th item is found")
	eq(PT.restore(rich.id, "mana"), false, "so no second mana flask")

	-- the store service
	ChaosShopServices = {services = {}}
	PT.registerService()
	local svc = ChaosShopServices.services.everfullUpgrade
	check(svc ~= nil, "registered into the store's services")
	local offer = {kind = "service", service = "everfullUpgrade", upgrade = 32262, cost = cfg.upgrade.coins[2]}
	local buyer = ext(mkPlayer(80)) buyer.level = 100
	local mana = bound(MANA.id) buyer.bp.kids[1] = mana mana.parent = buyer.bp
	eq(svc.check(buyer, offer), nil, "check: can buy")
	eq(svc.check(buyer, {upgrade = 32262, cost = 1}), "This offer cannot be bought.", "a price that is not the config's: refused")
	eq(svc.check(buyer, {upgrade = 32085, cost = 30}), "This offer cannot be bought.", "not a tier")
	eq(svc.check(buyer, {upgrade = "32262; drop", cost = 30}), "This offer cannot be bought.", "garbage")
	eq(svc.check(buyer, {cost = 30}), "This offer cannot be bought.", "no tier")
	eq(svc.check(buyer, {upgrade = 32264, cost = 50}) ~= nil, true, "ultimate: not yet (wrong tier)")
	eq(svc.apply(buyer, offer), true, "apply") eq(buyer.bp.kids[1].id, 32262, "swapped")
	check(svc.check(buyer, offer) ~= nil, "check: already done")
	local refused = svc.apply(buyer, offer)
	check(type(refused) == "string" and refused:find("Your coins were refunded.", 1, true) ~= nil, "a failed apply says the coins come back")
	eq(#buyer.bp.kids, 1, "still one flask")
	-- the upgrade reaches the shop's offer key and every offer has its price
	local shopCfg = dofile("data/scripts/chaos/shop_config.lua")
	local n = 0
	for _, cat in ipairs(shopCfg.categories) do
		for _, o in ipairs(cat.offers or {}) do
			if o.service == "everfullUpgrade" then
				n = n + 1
				eq(o.cost, K.upgradeCoins(cfg, o.upgrade), "store price of " .. o.name .. " is the config's")
				eq(o.icon, o.upgrade, "its icon is the item")
			end
		end
	end
	eq(n, 10, "one store offer per upgrade")
end
-- the drink effect (O1034): the stock CONST_ME_MAGIC_BLUE only from client pair 122 (pair 121 draws effect 13 pink)
do
	eq(cfg.drinkFx.effect, 13, "the stock potion's effect, CONST_ME_MAGIC_BLUE")
	eq(PT.drinkEffect("chaosClientPair = 121 -- pair"), nil, "pair 121: no drink effect")
	eq(PT.drinkEffect("x = 1\nchaosClientPair = 122"), 13, "pair 122: the stock effect")
	eq(PT.drinkEffect("ip = 1"), nil, "no pair recorded: none")
	local sent = {}
	local cara = mkPlayer(31)
	function cara:getPosition()
		return {sendMagicEffect = function(_, id) sent[#sent + 1] = id end}
	end
	local keep = PT._pair
	PT._pair = false
	drink.onUse(cara, mkItem(HEALTH.id), {}, cara, {}, true)
	eq(#sent, 0, "no config.lua pair: a drink sends nothing")
	PT._pair = 122
	drink.onUse(cara, mkItem(MANA.id), {}, cara, {}, true)
	eq(#sent, 1, "pair 122: one effect a drink")
	eq(sent[1], 13, "on the drinker, the stock effect")
	PT._pair = keep
end
print(string.format("potions_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
