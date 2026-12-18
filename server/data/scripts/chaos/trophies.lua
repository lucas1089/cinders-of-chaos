-- Boss trophies (O932): engine glue. Rules: trophies_core.lua; numbers: trophies_config.lua; client: the Trophies tab of
-- the Hideout window (game_trophies, extended opcode ChaosOpcodes.trophies = 182). server/README.md "Boss trophies (O932)".
--
-- The drop rides the achievement counter of the boss (achievements.lua A.progressHooks): the kill that the hideout
-- already counts for its trophy decoration. The fusion takes plain copies only (item_fusion_core.lua F.take). The
-- dedicated grade is the achievement stat cfg.gradeStat .. stat (A.set keeps the highest), read by hideout.lua for the
-- decoration's look text, also while the owner is offline.
--
-- Protocol (JSON {action, data}):
--   client -> server  open | fuse {id} | dedicate {id}
--   server -> client  state {rows = [{b, boss, kills, shown, counts = {n per grade}, ids = {id per grade}, look,
--                     price = {gold per grade, 0 at the top}}], grades, copies, gold}
--                     result {ok, text}
-- Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/trophies_core.lua")

local K = ChaosTrophiesCore
local cfg = dofile("data/scripts/chaos/trophies_config.lua")
local OPCODE = ChaosOpcodes.trophies or cfg.opcode
local ST = cfg.storage
local M = cfg.messages

ChaosTrophies = ChaosTrophies or {}
local X = ChaosTrophies
X.config = cfg
X.busy = X.busy or {}
X.random = X.random or function()
	return math.random()
end

local function storage(player, key)
	return math.max(0, tonumber(player:getStorageValue(ST.base + ST[key])) or 0)
end

local function bump(player, key)
	player:setStorageValue(ST.base + ST[key], storage(player, key) + 1)
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

local function result(player, ok, text, ...)
	text = Chaos.t(player, text, ...)
	send(player, "result", {ok = ok and true or false, text = text})
	player:sendTextMessage(ok and (MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR) or (MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR),
		text)
	return ok
end

-- the achievement counter of a character, online (ChaosAchievements.stats) or 0
local function stat(player, name)
	local A = ChaosAchievements
	local live = A and A.stats and A.stats[player:getGuid()]
	return live and tonumber(live[name]) or 0
end

local function shownGrade(player, b)
	return math.floor(stat(player, cfg.gradeStat .. cfg.bosses[b].stat))
end

local function plainCount(player, id)
	local F = ChaosItemFusion
	if F and F.copies then
		local ok, list = pcall(F.copies, player, id)
		if ok and type(list) == "table" then
			local n = 0
			for _, e in ipairs(list) do
				n = n + (e.count or 1)
			end
			return n
		end
	end
	local ok, n = pcall(function() return player:getItemCount(id) end)
	return ok and tonumber(n) or 0
end

local function clientId(id)
	local ok, c = pcall(function() return ItemType(id):getClientId() end)
	return ok and c or 0
end

function X.state(player)
	local rows = {}
	local grades = K.grades(cfg)
	for b, boss in ipairs(cfg.bosses) do
		local counts, ids, price = {}, {}, {}
		local any = false
		for g = 1, grades do
			ids[g] = K.itemId(cfg, b, g)
			counts[g] = plainCount(player, ids[g])
			price[g] = K.fusePrice(cfg, g) or 0
			any = any or counts[g] > 0
		end
		local kills = math.floor(stat(player, boss.stat))
		local shown = shownGrade(player, b)
		if kills > 0 or any or shown > 0 then
			rows[#rows + 1] = {b = b, boss = Chaos.t(player, boss.boss), kills = kills, shown = shown, counts = counts,
				ids = ids, price = price, look = clientId(ids[1])}
		end
	end
	return {rows = rows, grades = cfg.grades, copies = cfg.fuse.copies, gold = ChaosPay and ChaosPay.total(player) or 0,
		won = storage(player, "won"), fused = storage(player, "fused")}
end

function X.send(player)
	send(player, "state", X.state(player))
end

-- a boss kill counted in its stat (achievements.lua A.progressHooks)
function X.onProgress(player, key, amount, total)
	if not cfg.enabled then
		return
	end
	local b = K.bossOfStat(cfg, key)
	if not b or (tonumber(amount) or 0) <= 0 then
		return
	end
	if X.random() >= K.dropChance(cfg, total) then
		return
	end
	local id = K.itemId(cfg, b, 1)
	local ok, item = pcall(function() return player:addItem(id, 1) end)
	if not ok or not item then
		player:sendTextMessage(MESSAGE_STATUS_SMALL or MESSAGE_INFO_DESCR, Chaos.t(player, M.bag))
		return
	end
	bump(player, "won")
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE or MESSAGE_INFO_DESCR, Chaos.t(player, M.dropped, K.name(cfg, b, 1)))
end

function X.fuse(player, id)
	local b, g = K.parse(cfg, id)
	if not b then
		return result(player, false, M.noItem, "?")
	end
	local copies = plainCount(player, id)
	local price = K.fusePrice(cfg, g) or 0
	local ok, why = K.fuseCheck(cfg, g, copies, ChaosPay and ChaosPay.canPay(player, price))
	if not ok then
		if why == K.reasons.top then
			return result(player, false, M.top, K.name(cfg, b, g))
		elseif why == K.reasons.copies then
			return result(player, false, M.noCopies, cfg.fuse.copies, K.name(cfg, b, g))
		end
		return result(player, false, M.gold, price)
	end
	local F = ChaosItemFusion
	if not (F and F.take and F.take(player, id, cfg.fuse.copies)) then
		return result(player, false, M.noCopies, cfg.fuse.copies, K.name(cfg, b, g))
	end
	-- the new trophy first (a full bag gives the copies back and costs nothing), then the gold
	local next = K.itemId(cfg, b, g + 1)
	local okAdd, item = pcall(function() return player:addItem(next, 1) end)
	if not okAdd or not item then
		player:addItem(id, cfg.fuse.copies)
		return result(player, false, M.bag)
	end
	if not Chaos.pay(player, price, true, cfg.sink) then
		pcall(function() item:remove() end)
		player:addItem(id, cfg.fuse.copies)
		return result(player, false, M.gold, price)
	end
	bump(player, "fused")
	Chaos.saveCharacter(player)
	result(player, true, M.fused, K.name(cfg, b, g + 1), price)
	X.send(player)
end

function X.dedicate(player, id)
	local b, g = K.parse(cfg, id)
	if not b or plainCount(player, id) < 1 then
		return result(player, false, M.noItem, b and K.name(cfg, b, g) or "?")
	end
	local boss = cfg.bosses[b]
	local shown = shownGrade(player, b)
	local ok, why = K.dedicateCheck(cfg, g, shown, stat(player, boss.stat) >= 1)
	if not ok then
		if why == K.reasons.noHideout then
			return result(player, false, M.noHideout)
		end
		return result(player, false, M.lower, Chaos.t(player, cfg.grades[shown] or "?"), Chaos.t(player, boss.boss))
	end
	local F = ChaosItemFusion
	if not (F and F.take and F.take(player, id, 1)) then
		return result(player, false, M.noItem, K.name(cfg, b, g))
	end
	ChaosAchievements.set(player, cfg.gradeStat .. boss.stat, g)
	bump(player, "dedicated")
	Chaos.saveCharacter(player)
	result(player, true, M.dedicated, Chaos.t(player, boss.boss), Chaos.t(player, cfg.grades[g]))
	X.send(player)
end

-- the hideout decoration's look text with the grade the owner dedicated (hideout.lua trophyText); nil: no grade
function X.gradeText(statOf, ownerGuid, decoKey, ownerName, kills)
	local b = K.bossOfKey(cfg, decoKey)
	if not cfg.enabled or not b then
		return nil
	end
	local g = math.floor(tonumber(statOf(ownerGuid, cfg.gradeStat .. cfg.bosses[b].stat)) or 0)
	local t = K.text(cfg, g, ownerName, cfg.bosses[b].boss, kills)
	if not t then
		return nil
	end
	return string.format(t[1], select(2, (table.unpack or unpack)(t)))
end

if ChaosAchievements and ChaosAchievements.progressHooks and not X.hooked then
	X.hooked = true
	table.insert(ChaosAchievements.progressHooks, function(...)
		return X.onProgress(...)
	end)
end

-- ---------------------------------------------------------------- protocol, login
local ext = CreatureEvent("ChaosTrophiesExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	if Chaos.limited and Chaos.limited(player, "trophies." .. tostring(m.action), 400) then
		return
	end
	if not cfg.enabled then
		return result(player, false, M.disabled)
	end
	local d = type(m.data) == "table" and m.data or {}
	local guid = player:getGuid()
	if X.busy[guid] then
		return result(player, false, M.busy)
	end
	X.busy[guid] = true
	local ok, err = pcall(function()
		local id = Chaos.toInt and Chaos.toInt(d.id, 0, 99999) or tonumber(d.id)
		if m.action == "open" then
			X.send(player)
		elseif m.action == "fuse" then
			X.fuse(player, id)
		elseif m.action == "dedicate" then
			X.dedicate(player, id)
		end
	end)
	X.busy[guid] = nil
	if not ok then
		print("[ChaosTrophies] " .. tostring(err))
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosTrophiesLogin")
function login.onLogin(player)
	player:registerEvent("ChaosTrophiesExtended")
	if cfg.enabled and Chaos.send then
		Chaos.send(player, OPCODE, "hello", {})
	end
	return true
end
login:type("login")
login:register()
