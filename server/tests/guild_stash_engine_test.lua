-- Run from the server/ folder: luajit tests/guild_stash_engine_test.lua (and lua5.3; CI runs both). Mock engine API.
-- The Guild Stash window's engine glue (O1006, guild_hall.lua and guild.lua; the rules are guild_stash_core.lua, tested by
-- tests/guild_stash_test.lua): the opcode actions reach the stash and answer with the stash, the window opens only in the own
-- hall, the store service for a tab (check and apply, a second buyer of the same tab refunded), the state payload with the
-- tabs and the daily withdrawals, a take refused at the daily limit and one that reserves the day's count, a drop put
-- into the tab the window shows.
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
local checks = 0
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end
local function ok(v, m) eq(not not v, true, m) end

local events = {}
local function object(name)
	local o = setmetatable({}, {__index = function(_, k)
		return function() return true end
	end})
	if name then events[name] = o end
	return o
end
CreatureEvent, GlobalEvent, TalkAction, Action, MoveEvent = object, object, object, object, object
EventCallback = object()
function addEvent() return 1 end
function stopEvent() end
function Position(x, y, z) return {x = x, y = y, z = z} end
Game = {getPlayers = function() return {} end, getStorageValue = function() return nil end,
	createItem = function(id, count) return {id = id, count = count, remove = function() return true end,
		setAttribute = function() end, setCustomAttribute = function() end} end}
local writes = {}
local DB = {depot = {}, tabs = {}, rules = {}, daily = {}, members = {}}
local tabRowsWritten = true -- false: the database takes the row but reads nothing back (a failed write)
db = {query = function(q)
		writes[#writes + 1] = q
		local gid, tab, by = q:match("INSERT INTO `chaos_guild_stash_tabs`.-VALUES %((%d+), (%d+), '', %d+, (%d+)%)")
		if gid and tabRowsWritten then
			local found
			for _, r in ipairs(DB.tabs) do if r.tab == tonumber(tab) then found = r end end
			if not found then DB.tabs[#DB.tabs + 1] = {tab = tonumber(tab), name = "", bought_by = tonumber(by)} end
		end
		return true
	end, asyncQuery = function() end, storeQuery = function() return nil end,
	escapeString = function(s) return "'" .. tostring(s) .. "'" end}
result = {getNumber = function() return 0 end, getString = function() return "" end, free = function() end}
Chaos = nil
dofile("data/scripts/chaos/chaos_constants.lua")
Chaos.decode = function(b) return b end
local sent = {}
Chaos.send = function(_, op, action, data) sent[#sent + 1] = {op = op, action = action, data = data} return true end
Chaos.dayKey = function() return 20261213 end
Chaos.t = function(_, s, ...) if select("#", ...) > 0 then return string.format(s, ...) end return s end
Chaos.tx = function(_, s) return s end

-- the database: the tables of DB, answered by the routes below
Chaos.select = function(q)
	if q:find("chaos_guild_stash_tabs", 1, true) then
		if q:find("`bought_by`", 1, true) and not q:find("INSERT", 1, true) then
			local tab = tonumber(q:match("`tab` = (%d+)"))
			for _, r in ipairs(DB.tabs) do if r.tab == tab then return {{bought_by = r.bought_by}} end end
			return {}
		end
		return DB.tabs
	end
	if q:find("chaos_guild_stash_rules", 1, true) then return DB.rules end
	if q:find("chaos_guild_stash_settings", 1, true) then return {} end
	if q:find("chaos_guild_stash_daily", 1, true) then return DB.daily end
	if q:find("chaos_guild_stash_members", 1, true) then return {{guild_id = 5, joined_at = 0}} end
	if q:find("guild_membership", 1, true) then return DB.members end
	if q:find("COUNT(*)", 1, true) and q:find("chaos_guild_depot", 1, true) then return {{n = #DB.depot}} end
	if q:find("chaos_guild_depot", 1, true) and q:find("WHERE `id` =", 1, true) then
		local id = tonumber(q:match("WHERE `id` = (%d+)"))
		for _, r in ipairs(DB.depot) do if r.id == id then return {r} end end
		return {}
	end
	if q:find("chaos_guild_depot", 1, true) then return DB.depot end
	return {}
end
Chaos.totalMoney = function(p) return p.gold or 0 end
local saves = 0
Chaos.saveCharacter = function() saves = saves + 1 return true end
ItemType = function(id) return {getId = function() return id end, getName = function() return "item" .. id end,
	getClientId = function() return id + 1000 end, isStackable = function() return true end, isPickupable = function() return true end} end
dofile("data/scripts/chaos/guild.lua")
dofile("data/scripts/chaos/guild_hall.lua")
local G = ChaosGuild
local cfg = Chaos.guildConfig

G.seasonBlocked = function() return nil end
G.tellGuild = function() end
G.logRow = function() end
G.levelOf = function() return 5 end
G.row = function() return {bank = 0, xp = 0, level = 5} end
local execResult = 1
G.exec = function(q) writes[#writes + 1] = q return execResult end
G.hallsLoaded = true
G.halls = {[5] = {slot = 1, upgrades = {depot = 1}, paidUntil = os.time() + 86400}}
local inHall = true
G.inHall = function() if inHall then return 1, 5 end return nil end
G.nameOf = function() return "Ashen Wolves" end

local function member(id, rank)
	local p = {id = id, msgs = {}, storage = {}, added = {}}
	function p:getId() return self.id end
	function p:getGuid() return self.id end
	function p:getName() return "P" .. self.id end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:getGuild() return {getId = function() return 5 end, getName = function() return "Ashen Wolves" end} end
	function p:getGuildLevel() return rank end
	function p:getPosition() return {x = 100, y = 100, z = 7} end
	function p:getGroup() return {getAccess = function() return false end} end
	function p:sendTextMessage(_, t) self.msgs[#self.msgs + 1] = t end
	function p:sendCancelMessage(t) self.msgs[#self.msgs + 1] = t end
	function p:addItemEx(item) self.added[#self.added + 1] = item return RETURNVALUE_NOERROR end
	function p:getInbox() return nil end
	return p
end
local leader, vice, plain = member(10, 3), member(55, 2), member(77, 1)
DB.members = {{guid = 10, name = "P10", rank = 3}, {guid = 55, name = "P55", rank = 2}, {guid = 77, name = "P77", rank = 1}}

local function lastSent(action)
	for i = #sent, 1, -1 do if sent[i].action == action then return sent[i].data end end
	return nil
end
local function opcode(player, action, data)
	events.ChaosGuildOpcode.onExtendedOpcode(player, 252, {action = action, data = data or {}})
end

-- the store offer is wired to the service
ok(ChaosShopServices == nil or ChaosShopServices.services == nil or ChaosShopServices.services[cfg.depot.storeService] ~= nil,
	"the service is registered when the store is loaded")
local svc = G.stashTabService
eq(svc.check(plain), "Only the guild leader (or a vice-leader the leader allows) buys Guild Stash tabs.", "a member cannot buy a tab")
eq(svc.check(vice), "Only the guild leader (or a vice-leader the leader allows) buys Guild Stash tabs.", "a vice-leader without the right cannot")
eq(svc.check(leader), nil, "the leader can")
-- the buy writes tab 2 for the buyer
tabRowsWritten = false
eq(svc.apply(leader), "Something went wrong. Your coins were refunded.", "no row read back: refunded")
tabRowsWritten = true
eq(svc.apply(leader), true, "tab 2 bought")
eq(DB.tabs[1].tab, 2, "the row of tab 2")
eq(DB.tabs[1].bought_by, 10, "by the leader")
-- another buyer wrote tab 3 first (the same moment): this one is refunded
DB.tabs[#DB.tabs + 1] = {tab = 3, name = "", bought_by = 99}
local saved = G.stashTabs
G.stashTabs = function(gid) local n2, names = saved(gid) return n2 - 1, names end -- read before the other buyer's row
eq(svc.apply(leader), "Something went wrong. Your coins were refunded.", "another buyer holds the tab row: refunded")
G.stashTabs = saved
local full = {}
for t = 2, cfg.depot.tabs.max do full[#full + 1] = {tab = t, name = "", bought_by = 10} end
DB.tabs = full
eq(svc.check(leader), string.format("Your Guild Stash has all %d tabs.", cfg.depot.tabs.max), "the cap")
DB.tabs = {{tab = 2, name = "Gear", bought_by = 10}}

-- the window payload
DB.depot = {
	{id = 1, item_id = 2160, count = 100, name = "crystal coin", tab = 1, pinned = 1, attrs = ""},
	{id = 2, item_id = 7618, count = 20, name = "health potion", tab = 2, pinned = 0, attrs = ""},
}
local view = G.stashState(leader)
ok(view, "the leader's view")
eq(view.guild, "Ashen Wolves", "guild name")
eq(view.ownedTabs, 2, "two tabs")
eq(#view.tabs, 2, "both open to the leader")
eq(view.tabs[2].name, "Gear", "tab name")
eq(#view.items, 2, "items")
eq(view.items[1].c, 3160, "client id")
eq(view.items[1].i, 2160, "server id")
eq(view.remaining, -1, "the leader takes without a limit")
eq(view.store, cfg.depot.storeCategory, "the store category for Buy Tab")
eq(#view.members, 3, "members for the rule editor")
local pview = G.stashState(plain)
eq(pview.remaining, cfg.depot.defaults[1].limit, "a member's daily limit")
eq(#pview.rules, 0, "a member sees no rules")
eq(pview.role.edit, false, "a member edits nothing")

-- the window opens only in the own hall
inHall = false
sent = {}
eq(G.sendStash(plain, true), false, "out of the hall: no window")
eq(lastSent("stashClose").text, "Use the Guild Stash at the large trunk in your guild hall.", "the reason")
inHall = true
sent = {}
opcode(plain, "stash")
local st = lastSent("stash")
ok(st and st.open == false, "a refresh answers with the stash, not opened again")

-- a take at the daily limit, then one that reserves the count
DB.rules = {{id = 1, who = "rank", who_id = 1, scope = "all", scope_id = "", tab = 0, can_view = 1, can_deposit = 1, can_withdraw = 1, daily_limit = 2}}
DB.daily = {{rule_key = "1", count = 2}}
local key = ChaosGuildStashCore.itemPerm(G.stashRules(5), {rank = 1, guid = 77}, {tab = 1, itemId = 2160, category = "other"}, cfg).key
DB.daily = {{rule_key = key, count = 2}}
sent = {}
plain.storage = {}
opcode(plain, "stashTake", {id = 1})
eq(lastSent("message").text, "You took 2 items today, the most your stash rule allows.", "at the limit")
eq(lastSent("message").source, "stashTake", "the client can distinguish a withdrawal from a save")
ok(lastSent("stash"), "the stash answers")
DB.daily = {{rule_key = key, count = 1}}
writes = {}
ChaosRateLimit = nil
saves = 0
local okT, text = G.depotTake(plain, 1)
ok(okT, "a take under the limit (" .. tostring(text) .. ")")
local reserved, deleted
for _, q in ipairs(writes) do
	if q:find("chaos_guild_stash_daily", 1, true) and q:find("IF(`count` < 2", 1, true) then reserved = true end
	if q:find("DELETE FROM `chaos_guild_depot`", 1, true) then deleted = true end
end
ok(reserved, "the day's count is reserved under the limit")
ok(deleted, "the row is removed")
eq(#plain.added, 1, "the item reaches the character")
eq(saves, 1, "the character is saved once the row is gone (a crash before the next save would lose the item)")
execResult = 0
okT, text = G.depotTake(plain, 1)
eq(okT, false, "the limit reached between the read and the write")
eq(saves, 1, "a refused take saves nothing")
eq(text, "You took 2 items today, the most your stash rule allows.", "the reason")
execResult = 1

-- a drop from the backpack goes into the tab the window shows
opcode(leader, "stashTab", {tab = 2})
eq(G.stashTabOf[10], 2, "the tab on show is kept")
local item = {getId = function() return 2160 end, getCount = function() return 5 end, isContainer = function() return false end,
	isStoreItem = function() return false end, hasAttribute = function() return false end, getCustomAttribute = function() return nil end,
	getName = function() return "crystal coin" end, remove = function() return true end, getAttribute = function() return 0 end,
	isItem = function() return true end, getTopParent = function() return leader end}
ChaosStash = {resolveItem = function() return item end}
writes = {}
okT, text = G.stashPutFrom(leader, {pos = {x = 65535, y = 64, z = 0}, itemId = 3160, tab = 2})
ok(okT, "put (" .. tostring(text) .. ")")
local put
for _, q in ipairs(writes) do if q:find("INSERT INTO `chaos_guild_depot`", 1, true) then put = q end end
ok(put and put:sub(-4) == ", 2)", "into tab 2 (" .. tostring(put) .. ")")
okT, text = G.stashPutFrom(leader, {pos = {x = 65535, y = 64, z = 0}, itemId = 9999, tab = 2})
eq(text, "That item moved. Drag it again.", "another item in that slot")
item.getTopParent = function() return {} end
okT, text = G.stashPutFrom(leader, {pos = {x = 100, y = 100, z = 7}, itemId = 3160, tab = 2})
eq(text, "Drag the item from your backpack onto the Guild Stash.", "an item on the floor")

-- a member cannot save rules; the leader can, and the rules are written again
okT, text = G.stashSavePerms(plain, {rules = {}})
eq(text, "Only the guild leader can change the stash permissions.", "a member saves nothing")
writes = {}
okT, text = G.stashSavePerms(leader, {rules = {{who = "player", whoId = 77, scope = "item", scopeId = 2160, tab = 0, view = true,
	withdraw = true, limit = 3}}, settings = {viceEdit = true, newDays = 2}})
ok(okT, "the leader saves (" .. tostring(text) .. ")")
local del, ins, set
for _, q in ipairs(writes) do
	if q:find("DELETE FROM `chaos_guild_stash_rules`", 1, true) then del = true end
	if q:find("INSERT INTO `chaos_guild_stash_rules`", 1, true) then ins = q end
	if q:find("chaos_guild_stash_settings", 1, true) then set = q end
end
ok(del and ins, "the rules are written again")
ok(set and set:find("(5, 1, 2)", 1, true), "the settings (" .. tostring(set) .. ")")
-- updating an existing rule with the same key keeps its row id (daily withdrawal key) and issues no DELETE
writes = {}
okT, text = G.stashSavePerms(leader, {rules = {{who = "rank", whoId = 1, scope = "all", tab = 0, view = true, deposit = true,
	withdraw = true, limit = 5}}})
ok(okT, "updating existing rule (" .. tostring(text) .. ")")
local upd, del2, ins2 = nil, false, false
for _, q in ipairs(writes) do
	if q:find("UPDATE `chaos_guild_stash_rules`", 1, true) and q:find("WHERE `id` = 1 AND `guild_id` = 5", 1, true) then upd = q end
	if q:find("DELETE FROM `chaos_guild_stash_rules`", 1, true) then del2 = true end
	if q:find("INSERT INTO `chaos_guild_stash_rules`", 1, true) then ins2 = true end
end
ok(upd and not del2 and not ins2, "existing rule updated in place without DELETE/INSERT")
-- G.stashMembers(gid, true) fetches all members without LIMIT
local lastSelect
local origSelect = Chaos.select
Chaos.select = function(q, spec)
	lastSelect = q
	return origSelect(q, spec)
end
G.stashMembers(5, true)
ok(lastSelect and not lastSelect:find("LIMIT", 1, true), "stashMembers(gid, true) omits LIMIT")
Chaos.select = origSelect

-- Saving the current rule must leave the daily counter and its database id alone.
local unchanged = {id = 999, who = "rank", whoId = 1, scope = "all", tab = 0, view = true, deposit = true, withdraw = true, limit = 2}
writes = {}
ok(G.stashSavePerms(leader, {rules = {unchanged}}), "save after reaching the limit")
eq(table.concat(writes, "|"), "START TRANSACTION|COMMIT", "unchanged permissions cause no writes to the rules")
DB.daily = {{rule_key = key, count = 2}}
eq(G.stashState(plain).remaining, 0, "saving does not refresh today's quota")
ok(not G.stashSavePerms(leader, {}), "a missing list cannot erase rules")
ok(not G.stashSavePerms(leader, {rules = {invalid = true}}), "a malformed list cannot erase rules")

-- A failure after another successful statement must roll back everything, including settings.
local save = {rules = {unchanged, {who = "player", whoId = 77, view = true}}, settings = {viceEdit = true}}
unchanged.limit = 4
local query, log, logs = db.query, G.stashLog, 0
G.stashLog = function() logs = logs + 1 end
for _, fail in ipairs({"START TRANSACTION", "UPDATE", "INSERT INTO `chaos_guild_stash_rules`", "INSERT INTO `chaos_guild_stash_settings`",
	"COMMIT", "DELETE", "exception"}) do
	writes = {}
	db.query = function(q)
		if fail == "exception" and q:find("^INSERT") then error("database exception") end
		if q:sub(1, #fail) == fail then return false end
		return query(q)
	end
	ok(not G.stashSavePerms(leader, fail == "DELETE" and {rules = {}} or save), "refuse a failed " .. fail)
	if fail == "START TRANSACTION" then
		eq(#writes, 0, "no changes if transaction did not start")
	else
		eq(writes[#writes], "ROLLBACK", "roll back a failed " .. fail)
	end
end
eq(logs, 0, "no success log on a failed save")
db.query, G.stashLog = query, log

-- Model a guild larger than the window, including a member absent from the first page.
for i = 1, 61 do DB.members[#DB.members + 1] = {guid = 1000 + i, name = "Z" .. i, rank = 1} end
Chaos.select = function(q, spec)
	if q:find("guild_membership", 1, true) and q:find("LIMIT", 1, true) then
		local rows = {}
		for i = 1, cfg.window.members do rows[i] = DB.members[i] end
		return rows
	end
	if q:find("chaos_guild_stash_settings", 1, true) then return {{vice_edit = 1, new_days = 0}} end
	return origSelect(q, spec)
end
local _, page = G.stashMembers(5)
eq(#page, 60, "window stays bounded")
local lateRule = {who = "player", whoId = 1061, view = true}
ok(G.stashSavePerms(vice, {rules = {lateRule}}), "a delegated vice may edit a member beyond the first page")
DB.members[#DB.members] = nil
DB.rules = {{id = 9, who = "player", who_id = 1061, scope = "all", scope_id = "", tab = 0,
	can_view = 1, can_deposit = 0, can_withdraw = 0, daily_limit = -1}}
ok(G.stashSavePerms(vice, {rules = {lateRule, unchanged}}), "keep a departed member's unchanged rule")
lateRule.withdraw = true
ok(not G.stashSavePerms(leader, {rules = {lateRule}}), "cannot grant rights to a former member")
ok(not G.stashSavePerms(vice, {rules = {}}), "vice cannot delete a rule outside current member ranks")
ok(G.stashSavePerms(leader, {rules = {}}), "the leader can remove the stale rule")
Chaos.select = origSelect

-- Regression: Guild Stash must preserve weapon growth mark (chaos_wgrow), gems, set/endgame attrs,
-- attack speed, and save the character on withdrawal (G.depotTake).
do
	local origSave = Chaos.saveCharacter
	local saves = 0
	Chaos.saveCharacter = function(p)
		saves = saves + 1
		return origSave(p)
	end
	ITEM_ATTRIBUTE_ATTACK_SPEED = ITEM_ATTRIBUTE_ATTACK_SPEED or 17
	local custom = {
		chaos_wgrow = 1,
		chaos_sockets = 2,
		chaos_gem1 = 30001,
		chaos_gem2 = 30002,
		chaos_set = "infernal",
		chaos_faction = "ash",
		chaos_raid = "sepulchre",
		omen_kind = "pyre",
		ascended_kind = "ember",
		descent_sigil = 1,
		ws_mods = "m1",
		ws_corrupt = "c1",
	}
	local std = {[ITEM_ATTRIBUTE_ATTACK_SPEED] = 1500}
	local gear = {
		getId = function() return 2400 end,
		getCount = function() return 1 end,
		isContainer = function() return false end,
		isStoreItem = function() return false end,
		hasAttribute = function(_, k) return std[k] ~= nil end,
		getAttribute = function(_, k) return std[k] or 0 end,
		getCustomAttribute = function(_, k) return custom[k] end,
		getName = function() return "magic sword" end,
		remove = function() return true end,
		isItem = function() return true end,
		getTopParent = function() return leader end,
	}
	ChaosStash = {resolveItem = function() return gear end}
	writes = {}
	local okP, msgP = G.stashPutFrom(leader, {pos = {x = 65535, y = 64, z = 0}, itemId = 3400, tab = 1})
	ok(okP, "deposit gemmed/grown weapon: " .. tostring(msgP))
	local inserted
	for _, q in ipairs(writes) do
		if q:find("INSERT INTO `chaos_guild_depot`", 1, true) then inserted = q end
	end
	ok(inserted, "depot row inserted")
	local encodedAttrs = inserted and inserted:match("VALUES %(5, 2400, 1, 'magic sword', '([^']*)',")
	ok(encodedAttrs and encodedAttrs ~= "", "encoded attrs captured")
	local origCreate = Game.createItem
	local createdStd, createdCustom = {}, {}
	Game.createItem = function(id, count)
		createdStd, createdCustom = {}, {}
		return {
			id = id, count = count,
			setAttribute = function(_, k, v) createdStd[k] = v end,
			setCustomAttribute = function(_, k, v) createdCustom[k] = v end,
			remove = function() end,
		}
	end
	DB.depot = {{id = 99, item_id = 2400, count = 1, name = "magic sword", attrs = encodedAttrs, added_by = 10, added_at = 1, tab = 1, pinned = 0}}
	saves = 0
	local okW, msgW = G.depotTake(leader, 99)
	ok(okW, "withdraw gemmed/grown weapon: " .. tostring(msgW))
	eq(saves, 1, "depotTake saves the character after adding the withdrawn item")
	eq(createdStd[ITEM_ATTRIBUTE_ATTACK_SPEED], 1500, "ITEM_ATTRIBUTE_ATTACK_SPEED preserved")
	for k, v in pairs(custom) do
		eq(createdCustom[k], v, "Guild Stash preserves custom attribute " .. k)
	end
	Game.createItem = origCreate
	Chaos.saveCharacter = origSave
end

-- audit regression: G.stashMove enforces withdrawError (newDays, daily limit) and blocks non-officer tab limit escalation
do
	local savedRules, savedDaily, savedDepot, savedSettings = DB.rules, DB.daily, DB.depot, DB.settings
	DB.depot = {{id = 50, item_id = 3160, count = 1, name = "rune", attrs = "", added_by = 10, added_at = 1, tab = 1, pinned = 0}}
	DB.settings = {{vice_edit = 0, new_days = 0}}
	-- limited tab 1 -> unlimited tab 2 blocked for plain member
	DB.rules = {
		{id = 1, who = "rank", who_id = 1, scope = "all", tab = 1, can_view = 1, can_deposit = 1, can_withdraw = 1, daily_limit = 2},
		{id = 2, who = "rank", who_id = 1, scope = "all", tab = 2, can_view = 1, can_deposit = 1, can_withdraw = 1, daily_limit = -1},
	}
	DB.daily = {}
	local okM, msgM = G.stashMove(plain, 50, 2)
	eq(okM, false, "non-officer cannot move from limited tab to unlimited tab")
	ok(type(msgM) == "string" and msgM:find("limit", 1, true), "mentions limit: " .. tostring(msgM))

	-- daily limit exhausted blocks move even between tabs with the same limit
	DB.rules[2].daily_limit = 2
	DB.daily = {{rule_key = "r:1", count = 2}}
	local okD, msgD = G.stashMove(plain, 50, 2)
	eq(okD, false, "stashMove blocked when daily limit exhausted")
	ok(type(msgD) == "string" and msgD ~= "", "daily limit message returned: " .. tostring(msgD))

	-- newDays wait blocks move for plain member
	DB.daily = {}
	DB.settings = {{vice_edit = 0, new_days = 36500}}
	local okN, msgN = G.stashMove(plain, 50, 2)
	eq(okN, false, "stashMove blocked during newDays wait")
	ok(type(msgN) == "string" and msgN ~= "", "newDays wait message returned: " .. tostring(msgN))

	DB.rules, DB.daily, DB.depot, DB.settings = savedRules, savedDaily, savedDepot, savedSettings
end

-- the SQL file runs at every update that changes server/sql: it must not record a recent member as one of before the wait
-- (joined_at 0); guild.lua does that once, while the table is empty
do
	local f = assert(io.open("sql/chaos_guild.sql"))
	local sql = f:read("*a"):gsub("%-%-[^\n]*", "")
	f:close()
	ok(not sql:find("INSERT[^;]*chaos_guild_stash_members"), "chaos_guild.sql writes no member rows")
	local real, count, wrote = Chaos.select, 0, nil
	Chaos.select = function(q)
		if q:find("COUNT(*)", 1, true) and q:find("chaos_guild_stash_members", 1, true) then return {{n = count}} end
		return real(q)
	end
	local function migrates()
		local from = #writes
		G.ensureTables()
		wrote = false
		for i = from + 1, #writes do
			if writes[i]:find("INSERT IGNORE INTO `chaos_guild_stash_members`", 1, true) then wrote = true end
		end
		return wrote
	end
	ok(migrates(), "the first start records the members of before")
	count = 3
	ok(not migrates(), "a later start leaves a member without a row alone")
	Chaos.select = real
end

-- O1168: the loot perk is one named hook: logins do not pile it on another module's hook
do
	dofile("data/scripts/chaos/wrapchain_core.lua")
	dofile("data/scripts/chaos/wrapchain.lua")
	local calls = 0
	ChaosLootConfig = {rateMult = function() calls = calls + 1 return 1 end}
	for _ = 1, 5 do
		G.wrapLoot()
		ChaosWrapChain.wrap(ChaosLootConfig, "rateMult", "other", function(res) res[1] = res[1] * 2 end)
	end
	ok(ChaosWrapChain.has(ChaosLootConfig.rateMult, "guild"), "the guild's hook is on")
	ok(ChaosLootConfig.rateMult({}) == 2 and calls == 1, "each hook once after five logins")
end

print(string.format("guild_stash_engine_test: %d checks OK", checks))
