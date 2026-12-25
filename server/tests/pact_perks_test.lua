-- Run from the server/ folder: luajit tests/pact_perks_test.lua (and lua5.3; CI runs both)
-- Chaos Pact (VIP) perks (pact_perks_core.lua with the real pact_config.lua, pact_perks.lua on a mocked engine): the
-- plan (chat colour while active, the monthly cosmetic kept, the lent unlocks set to 2 and taken back, a bought unlock
-- never touched, the retired Rarity Autoloot taken back), the loadout bonus, no experience since O868 (the callback still
-- tested with a +10% table: monsters, not season characters), stamina x1.5 (offline multiplier, trainer tile interval), the store's owned check, the purchase hook.
if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	dofile("data/scripts/chaos/timezone_core.lua")
end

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

dofile("data/scripts/chaos/pact_perks_core.lua")
local K = ChaosPactPerksCore
local cfg = dofile("data/scripts/chaos/pact_config.lua")
local pk = cfg.perks

-- ---------------------------------------------------------------- config (owner 2026-10-13: +10% XP, faster stamina,
-- no loot bag or Rarity Autoloot; the +1 loadout stays)
eq(cfg.pact.premiumDays, 0, "no premium days")
eq(pk.expBonus, 0, "O868: the Pact sells no experience (free to play; was +10%)")
check(pk.expIndex > 6 and pk.expIndex < 85, "after World Experience (5) and the blessing (6), before the cap (85)")
eq(pk.staminaRegen, 1.5, "stamina x1.5")
eq(#pk.unlocks, 1, "one lent unlock") eq(pk.unlocks[1], "autoSeller", "the Auto Seller stays a Pact perk")
eq(pk.retired[1], "rarityAutoloot", "Rarity Autoloot retired from the Pact")
for _, u in ipairs(pk.unlocks) do
	check(u ~= "rarityAutoloot" and u ~= "lootPouch" and u ~= "lootBag", "no autoloot or loot bag perk: " .. u)
end
eq(pk.loadoutSlots, 1, "+1 loadout slot")
eq(cfg.limits.stashSlots.pact, 1, "+1 stash expansion while active")
eq(pk.chatColor, "chat_pactbound", "the Pact chat colour")
local loadouts = dofile("data/scripts/chaos/loadouts_config.lua") or ChaosLoadoutsConfig
eq((loadouts or ChaosLoadoutsConfig).pactSlots, pk.loadoutSlots, "loadouts_config.lua pactSlots matches")
for k in pairs(pk) do
	check(k ~= "damage" and k ~= "lootBonus", "no combat or loot power perk: " .. k)
end
check(cfg.store.pact.offers[1].description:find("XP", 1, true) == nil, "O868: the store text promises no XP")
for _, cat in pairs(cfg.store) do
	for _, o in ipairs(cat.offers or {}) do
		check(not tostring(o.description or ""):find("XP", 1, true), "O868: no XP in the offer text of " .. tostring(o.name))
	end
end
local pk10 = {expBonus = 0.10} -- the callback's arithmetic, as it was before O868

-- ---------------------------------------------------------------- month and loadouts
eq(K.month(ChaosTimezone.time({year = 2026, month = 11, day = 20, hour = 12})), 202611, "month key")
eq(K.loadoutBonus(pk, true), 1, "bonus while active")
eq(K.loadoutBonus(pk, false), 0, "none without")
eq(K.expMult(pk, true), 1, "O868: x1 experience while active") eq(K.expMult(pk, false), 1, "x1 without")
eq(K.expMult(pk10, true), 1.10, "a +10% table: x1.10 while active") eq(K.expMult(pk10, false), 1, "x1 without")
eq(K.staminaMult(pk, true), 1.5, "stamina x1.5 while active") eq(K.staminaMult(pk, false), 1, "x1 without")
eq(K.restMs(pk, true, 120000), 80000, "trainer tile: a stamina minute every 80 s")
eq(K.restMs(pk, false, 120000), 120000, "every 120 s without")
eq(K.expMult(nil, true), 1, "no perks table: x1")
do -- boost: the experience after the bonus and the extra the bonus added (the monthly summary counts the extra)
	local new, extra = K.boost(pk, true, 1000)
	eq(new, 1000, "O868: the Pact adds nothing") eq(extra, 0, "O868: no extra")
	new, extra = K.boost(pk10, true, 1000)
	eq(new, 1100, "boost: 1100") eq(extra, 100, "boost: the +10% added 100")
	new, extra = K.boost(pk10, true, 7)
	eq(new, 7, "boost: a tiny gain rounds down, nothing added") eq(extra, 0, "boost: 0 extra")
	new, extra = K.boost(pk, false, 1000)
	eq(new, 1000, "no Pact: x1") eq(extra, 0, "no Pact: no extra")
	new, extra = K.boost(nil, true, 500)
	eq(new, 500, "no perks table: unchanged") eq(extra, 0, "no perks table: no extra")
end

-- ---------------------------------------------------------------- the plan
local function has(list, x)
	for _, v in ipairs(list) do
		if v == x or (type(v) == "table" and v[1] == x[1] and v[2] == x[2]) then
			return true
		end
	end
	return false
end
local p = K.plan(pk, {active = true, month = 202611, storages = {autoSeller = -1, rarityAutoloot = 1}})
check(has(p.grant, "chat_pactbound"), "active: the chat colour")
check(has(p.grant, "kill_pact_ember"), "active in November 2026: its cosmetic")
check(has(p.setStorage, {"autoSeller", 2}), "the Auto Seller lent (2)")
eq(#p.setStorage, 1, "a bought Rarity Autoloot (1) is not touched")
p = K.plan(pk, {active = true, month = 202611, storages = {autoSeller = 2, rarityAutoloot = 2}})
check(has(p.setStorage, {"rarityAutoloot", -1}), "active: the Rarity Autoloot the Pact lent before is taken back")
p = K.plan(pk, {active = true, month = 202611, storages = {autoSeller = 2, rarityAutoloot = -1}})
eq(#p.setStorage, 0, "active: Rarity Autoloot is never lent again")
p = K.plan(pk, {active = true, month = 202611, chatOwned = true, monthlyOwned = {kill_pact_ember = true},
	storages = {autoSeller = 2, rarityAutoloot = 1}})
eq(#p.grant + #p.revoke + #p.setStorage, 0, "nothing to do twice")
p = K.plan(pk, {active = false, month = 202612, chatOwned = true, monthlyOwned = {kill_pact_ember = true},
	storages = {autoSeller = 2, rarityAutoloot = 1}})
check(has(p.revoke, "chat_pactbound"), "ended: the chat colour taken back")
eq(#p.grant, 0, "ended: no monthly cosmetic")
check(has(p.setStorage, {"autoSeller", -1}), "ended: the lent Auto Seller taken back")
eq(#p.setStorage, 1, "the bought one stays")
eq(#p.revoke, 1, "the monthly cosmetic of an earlier month is kept")
p = K.plan(pk, {active = true, month = 203001, chatOwned = true, storages = {}})
eq(#p.grant, 0, "a month without a planned cosmetic: nothing")

-- ---------------------------------------------------------------- pact_perks.lua on a mocked engine
do
	MESSAGE_EVENT_ADVANCE = 19
	dofile("data/scripts/chaos/chaos_constants.lua")
	local registered = {}
	local function event()
		return function(name)
			local e = {name = name}
			function e:register() registered[name] = self end
			function e:type() end
			function e:interval() end
			return e
		end
	end
	CreatureEvent, GlobalEvent = event(), event()
	local xpCbs = {}
	EventCallback = setmetatable({}, {
		__newindex = function(t, k, v) rawset(t, "_pending", v) end,
		__index = function(t, k)
			if k == "register" then
				return function(self, index)
					xpCbs[#xpCbs + 1] = {fn = rawget(self, "_pending"), index = index}
				end
			end
		end
	})
	addEvent = function(fn, _, ...) fn(...) end
	local owned, granted = {}, {}
	ChaosCosmetics = {owns = function(acc, key) return owned[key] == true end,
		grant = function(acc, key, src) owned[key] = true granted[#granted + 1] = key .. ":" .. src end,
		revoke = function(acc, key) owned[key] = nil end}
	ChaosShopServices = {unlocks = {autoSeller = {storage = 7100101}, rarityAutoloot = {storage = 7100106}}}
	local activeUntil = 0
	local purchases = 0
	local counted = 0
	ChaosPact = {active = function(player) return activeUntil > os.time() end,
		addMonthExp = function(player, n) counted = counted + n end,
		grantDays = function(player, days) purchases = purchases + 1 activeUntil = os.time() + days * 86400 return true end}
	local pl = {st = {}, msgs = {}}
	function pl:getAccountId() return 5 end
	function pl:getId() return 1 end
	function pl:getStorageValue(k) return self.st[k] or -1 end
	function pl:setStorageValue(k, v) self.st[k] = v end
	function pl:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	Player = function() return pl end
	Game = {getPlayers = function() return {pl} end}
	local realm = 0
	ChaosSeason = {realmOf = function() return realm end}
	dofile("data/scripts/chaos/pact_perks.lua")
	local PP = ChaosPactPerks
	eq(#xpCbs, 1, "one experience callback") eq(xpCbs[1].index, pk.expIndex, "at perks.expIndex")
	local gain = xpCbs[1].fn
	local monster = {isMonster = function() return true end}
	local playerSrc = {isMonster = function() return false end}
	eq(PP.loadoutBonus(pl), 0, "no Pact: no bonus")
	eq(gain(pl, monster, 1000, 100), 1000, "no Pact: x1 experience")
	eq(PP.staminaMult(pl), 1, "no Pact: stamina x1") eq(PP.staminaRestMs(pl, 120000), 120000, "no Pact: 120 s")
	pl.st[7100106] = 2 -- a Rarity Autoloot the Pact lent before 2026-10-13
	eq(ChaosShopServices.unlocks.autoSeller.owned(pl), false, "store: not owned")
	-- a Pact purchase applies the perks at once (grantDays wrapped)
	eq(ChaosPact.grantDays(pl, 30, "store"), true, "the wrapped grantDays returns its value")
	eq(purchases, 1, "the original ran")
	do -- a /reload of pact.lua: a new function on the same table, hooked again by the minute timer
		local applied, real, base = 0, PP.apply, ChaosPact.grantDays
		ChaosPact.grantDays = function() return true, "two" end
		PP.apply = function(...) applied = applied + 1 return real(...) end
		PP.installHooks()
		PP.installHooks()
		local r1, r2 = ChaosPact.grantDays(pl, 30, "store")
		eq(tostring(r1) .. tostring(r2), "truetwo", "after a reload: every result")
		eq(applied, 1, "after a reload: the perks applied once")
		PP.apply, ChaosPact.grantDays = real, base
	end
	eq(PP.loadoutBonus(pl), 1, "Pact: +1 loadout")
	eq(pl.st[7100101], 2, "Auto Seller lent")
	eq(pl.st[7100106], -1, "the old lent Rarity Autoloot taken back, never lent again")
	eq(ChaosShopServices.unlocks.rarityAutoloot.owned(pl), false, "store: Rarity Autoloot to buy")
	eq(gain(pl, monster, 1000, 100), 1000, "O868: the Pact gives no monster experience")
	eq(counted, 0, "O868: nothing counted for the month")
	-- the callback itself, with a +10% table (the arithmetic of before O868)
	local p10 = {}
	for k, v in pairs(cfg) do p10[k] = v end
	p10.perks = {}
	for k, v in pairs(pk) do p10.perks[k] = v end
	p10.perks.expBonus = 0.10
	Chaos.pactConfig = p10
	eq(gain(pl, monster, 1000, 100), 1100, "a +10% table: +10% monster experience")
	eq(counted, 100, "Pact: the 100 experience the +10% added is counted for the month")
	eq(gain(pl, playerSrc, 1000, 100), 1000, "Pact: player kills unchanged")
	eq(counted, 100, "player kills are not counted")
	eq(gain(pl, nil, 1000, 100), 1000, "Pact: no source, unchanged")
	realm = 3
	eq(gain(pl, monster, 1000, 100), 1000, "Pact: a season character gets no bonus")
	eq(counted, 100, "a season character adds nothing to the month")
	realm = 0
	Chaos.pactConfig = nil
	eq(PP.staminaMult(pl), 1.5, "Pact: offline stamina x1.5") eq(PP.staminaRestMs(pl, 120000), 80000, "Pact: 80 s")
	eq(ChaosShopServices.unlocks.autoSeller.owned(pl), false, "a lent unlock can still be bought")
	check(owned.chat_pactbound, "the chat colour granted")
	-- buying the Auto Seller for good while the Pact runs (storage 1)
	pl.st[7100101] = 1
	eq(ChaosShopServices.unlocks.autoSeller.owned(pl), true, "a bought unlock is owned")
	-- the Pact runs out: the minute check takes the lent things back
	activeUntil = 0
	local refreshed = 0
	ChaosXpRateDisplay.refresh = function(p) if p == pl then refreshed = refreshed + 1 end end
	registered.ChaosPactPerksThink.onThink(60000)
	eq(refreshed, 1, "O774: the minute check refreshes the XP gain rate (the Pact's bonus leaves the Skills window)")
	eq(ChaosXpRateDisplay.providers.pact(pl), 1, "O774: the Pact provider reads 1 once it ended")
	ChaosXpRateDisplay.refresh = nil
	eq(pl.st[7100101], 1, "the bought Auto Seller stays")
	eq(pl.st[7100106], -1, "Rarity Autoloot stays unset")
	eq(PP.staminaMult(pl), 1, "ended: stamina x1")
	eq(owned.chat_pactbound, nil, "the chat colour is taken back")
	-- login with an active Pact again
	activeUntil = os.time() + 3600
	registered.ChaosPactPerksLogin.onLogin(pl)
	eq(pl.st[7100106], -1, "Rarity Autoloot not lent at login")
	pl.st[7100106] = 1
	registered.ChaosPactPerksThink.onThink(60000)
	eq(pl.st[7100106], 1, "a bought Rarity Autoloot stays")
	check(owned.chat_pactbound, "chat colour again")
end

if failures > 0 then
	error(failures .. " of " .. count .. " checks failed")
end
print("pact_perks_test: " .. count .. " checks OK")
