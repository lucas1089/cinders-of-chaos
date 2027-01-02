-- Campaign gates, copies and waypoints (O965, new map phase 1 part C): engine glue. Rules: campaign_core.lua; numbers
-- and texts: campaign_config.lua; client: game_campaign (the waypoint window, extended opcode ChaosOpcodes.campaign = 131).
-- server/README.md "Campaign gates, copies and waypoints (O965)".
--
-- Inert unless data/lib/chaos_campaign.lua (tools/install_world.py, from the world's <id>-campaign.json) exists and names
-- the map of config.lua mapName: no event on a player, no item touched, no answer on the opcode. Today's live map has none.
--
--   startup   the gate portals (gate block 47110-47129, kind portal) lose their engine destination: this file moves the
--             player, so a sealed one can refuse; each hole gate's landing tile below gets the gate's action id, and so
--             does each passage gate's tile (O972: the foot path across the ridge between two acts); the city
--             portal room portals lose their destination and get action id 47130 (one zone each: the copy is chosen on
--             the step); a waypoint stone (magic forcefield, action id 47131) beside each city temple
--   step in   gate portal: through to the gate's destination when the act before is done, else back with the boss's name;
--             hole landing reached from above: back up beside the hole when sealed; passage entered from the act before:
--             back to the tile before it when sealed (the way back is always open); room portal: the act gate, then the
--             copy of the party or the least full one with room, to its start; waypoint stone: the window opens
--   O974      owner 2026-12-11: every act is open on foot from the start; a world of O974 on has no gate, the act
--             gates above stay for an older world and pass everyone while campaign_config.lua `sealed` is off; the
--             sign at each act entry gets its pt-BR level band at startup
--   watch     every watchMs the online players inside a zone's start area unlock its waypoint
--   death     a zone boss (by name, a death event on every spawned monster of a boss name) that dies inside a copy marks
--             the act (with quests on: the act boss bit) for the damage map's players and their party members in the
--             copy's boss room; the last act done also marks the campaign finished (the account skip)
--   quests   (phase 2) every act is a chapter of the Oath: speak with the city's quest giver, slay monsters in each hunt
--             zone, reach the last zone, defeat the act boss (the boss kill sets the boss bit, storage +5); the act bit
--             is set when the quest is done. The watch looks at each quest; a kill event counts the kill step
--   /campanha staff: players in every copy of every zone
--
-- Protocol (JSON {action, data}):
--   client -> server  go {z = zone id}
--   server -> client  list {city, skip, rows = [{z, n, a, lo, hi, s}]}   (n zone name, a act name, s 1 = open by the
--                     account skip only)
--                     msg {text, ok}
-- Assumed engine API (TFS 1.4): Tile (getGround, getItems, getItemByType, hasFlag, getHouse), Item (getActionId,
-- setActionId, setDestination of a teleport, setAttribute(ITEM_ATTRIBUTE_TEXT) of an act entry sign), Game.createItem,
-- Game.getPlayers, MoveEvent stepin by aid, GlobalEvent startup / interval, CreatureEvent death / login / logout /
-- extendedopcode, EventCallback onSpawn, TalkAction, Player:getParty / teleportTo / getAccountId, Party:getLeader / getMembers, Creature:getDamageMap,
-- configManager.getString(configKeys.MAP_NAME). Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/campaign_core.lua")

local K = ChaosCampaignCore
local cfg = dofile("data/scripts/chaos/campaign_config.lua")
local OPCODE = ChaosOpcodes.campaign or cfg.opcode
local ST = cfg.storage
local M = cfg.messages

ChaosCampaign = ChaosCampaign or {}
local X = ChaosCampaign
X.config = cfg
-- filled by X.setup at startup; a script reload runs no startup, so it keeps them
X.portals = X.portals or {} -- key(position) -> zone of a city portal room portal
X.stones = X.stones or {} -- {pos, city}
X.accounts = X.accounts or {} -- account id -> {done, at}
X.busy = X.busy or {}

local function P(p)
	return Position(p.x, p.y, p.z)
end

local function try(what, fn, ...)
	local ok, err = pcall(fn, ...)
	if not ok then
		print("[ChaosCampaign] " .. what .. ": " .. tostring(err))
	end
	return ok, err
end

-- ---------------------------------------------------------------- the data
local function mapName()
	local ok, name = pcall(function()
		return configManager.getString(configKeys.MAP_NAME)
	end)
	return ok and name or nil
end

-- (re)reads data/lib/chaos_campaign.lua; X.idx is nil (inert) unless it is for the running map
function X.load()
	X.idx = nil
	if not cfg.enabled then
		return nil
	end
	local f = io.open(cfg.dataFile, "r")
	if not f then
		return nil
	end
	f:close()
	local ok, data = pcall(dofile, cfg.dataFile)
	if not ok then
		print("[ChaosCampaign] " .. cfg.dataFile .. ": " .. tostring(data))
		return nil
	end
	if not K.forMap(data, mapName()) then
		return nil
	end
	-- F6: no Pathwarden stall, sign or NPC while the Wandering Paths are off (wandering_paths_config.lua enabled)
	local okw, wp = pcall(dofile, "data/scripts/chaos/wandering_paths_config.lua")
	local skip = (okw and type(wp) == "table" and wp.enabled == false) and {Pathwarden = true} or nil
	local idx, err = K.index(data, cfg, skip)
	if not idx then
		print("[ChaosCampaign] " .. cfg.dataFile .. ": " .. tostring(err))
		return nil
	end
	X.idx = idx
	return idx
end
X.load()

function X.active()
	return cfg.enabled and X.idx ~= nil
end

-- the town of the first act's city while the campaign world runs, else nil (newplayer.lua NP.settleHome)
function X.startTown()
	return X.active() and K.startTown(X.idx) or nil
end

-- ---------------------------------------------------------------- player state
local function storage(player, off)
	return math.max(0, tonumber(player:getStorageValue(ST.base + off)) or 0)
end

local function actMask(player)
	return storage(player, ST.acts)
end

X.actMask = actMask -- the acts whose boss the character killed (bounty.lua, O1262)

local function waypointValues(player)
	local v = {}
	for i = 0, ST.waypointKeys - 1 do
		v[ST.waypoints + i] = storage(player, ST.waypoints + i)
	end
	return v
end

local function isUnlocked(player)
	local values = waypointValues(player)
	return function(zone)
		return K.unlocked(cfg, values, zone)
	end
end

-- has a character of this account killed the last act boss? (own storage, else the database, kept accountCacheSec)
function X.accountDone(player)
	if storage(player, ST.finished) >= 1 then
		return true
	end
	local acc = player:getAccountId()
	local c = X.accounts[acc]
	local now = os.time()
	if c and (c.done or now - c.at < cfg.accountCacheSec) then
		return c.done
	end
	local rows = Chaos.select(string.format("SELECT 1 AS `d` FROM `player_storage` `s` INNER JOIN `players` `p` ON " ..
		"`p`.`id` = `s`.`player_id` WHERE `p`.`account_id` = %d AND `s`.`key` = %d AND `s`.`value` >= 1 LIMIT 1",
		tonumber(acc) or 0, ST.base + ST.finished), {{"d", "n"}})
	local done = rows ~= nil and #rows > 0
	X.accounts[acc] = {done = done, at = now}
	return done
end

-- Use the same check for a proposed destination and for a character already there.
function X.sealedAt(player, at)
	if X.active() then
		return K.sealedHere(X.idx, at, function() return actMask(player) end, function() return X.accountDone(player) end)
	end
end

local function say(player, ok, text, ...)
	local line = Chaos.t(player, text, ...)
	player:sendTextMessage(ok and MESSAGE_EVENT_ADVANCE or MESSAGE_STATUS_SMALL, line)
	return line
end

local function send(player, action, data)
	Chaos.send(player, OPCODE, action, data or {})
end

function X.unlock(player, zone)
	local off, bit = K.waypointSlot(cfg, zone)
	local v = storage(player, off)
	if K.hasBit(v, bit) then
		return false
	end
	player:setStorageValue(ST.base + off, K.setBit(v, bit))
	say(player, true, M.unlocked, zone.name)
	return true
end

-- ---------------------------------------------------------------- act quests (phase 2)
local Q = cfg.quests or {}
X.steps = {} -- act id -> the act's quest steps (K.questSteps)

function X.questsOn()
	return X.active() and Q.enabled and true or false
end

local function chapters()
	if X.chapters == nil then
		local ok, mq = pcall(dofile, "data/scripts/chaos/mainquest_config.lua")
		X.chapters = {}
		for _, ch in ipairs(ok and type(mq) == "table" and mq.chapters or {}) do
			X.chapters[ch.key] = ch
		end
	end
	return X.chapters
end

local function stepsOf(act)
	X.steps[act.id] = X.steps[act.id] or K.questSteps(X.idx, act, Q)
	return X.steps[act.id]
end

local function levelOf(player)
	local ok, lv = pcall(function() return player:getLevel() end)
	return ok and tonumber(lv) or nil
end

-- O1038: the hold of a step above the character's level (K.levelHold), nil when the level is there
local function holdOf(player, step)
	local lv = levelOf(player)
	if not lv then
		return nil
	end
	return K.levelHold(X.idx, step, lv)
end

local function isPt(player)
	return Chaos.lang and Chaos.lang(player) == "pt-BR" or false
end

-- owner 2026-12-18: names inside a step's sentence. The boss of a boss step in the character's language with its article in
-- lower case ("Missão: derrote o Carniçal do Poço."; English "Quest: defeat the Well Ghoul."), the quest giver by its pt-BR
-- name in pt-BR (campaign_config.lua npcNames: "Warden Ysolde" -> "a Guardiã Ysolde")
local function shownArgs(player, step, args)
	local pt = isPt(player)
	local out = {}
	for i, a in ipairs(args) do
		if type(a) == "string" and step.kind == "boss" and a == step.name then
			local nm = ChaosI18n and ChaosI18n.bossName and ChaosI18n.bossName(pt and "pt-BR" or "en", a) or a
			a = K.midName(nm)
		elseif type(a) == "string" and step.kind == "talk" and a == step.npc and pt then
			local row = cfg.npcNames and cfg.npcNames[a]
			a = row and row.pt or a
		end
		out[i] = a
	end
	return out
end

local function stepText(player, step, kills, hold)
	local key, args = K.questLine(step, kills, hold)
	return Chaos.t(player, M[key], (table.unpack or unpack)(shownArgs(player, step, args)))
end

local function sayStep(player, step, kills)
	local key, args = K.questLine(step, kills, holdOf(player, step))
	return say(player, true, M[key], (table.unpack or unpack)(shownArgs(player, step, args)))
end

local function actLabel(player, act)
	return K.actLabel(act, isPt(player))
end

-- the band line of a step (owner 2026-12-15): "Campos de Varn: nível recomendado 15 a 35"; the talk step names the act's
-- band. nil with no band
local function bandHint(player, act, step)
	local zone = K.stepZone(act, step)
	local lo, hi
	if zone then
		lo, hi = K.band(zone)
	else
		lo, hi = K.actBand(act)
	end
	if not lo then
		return nil
	end
	return Chaos.t(player, M.levelHint, zone and zone.name or actLabel(player, act), lo, hi)
end

local function sayChapter(player, act)
	local ch = chapters()[K.chapterOf(Q, act) or ""]
	if not ch then
		return nil
	end
	local pt = Chaos.lang and Chaos.lang(player) == "pt-BR"
	local function T(t)
		return type(t) == "table" and (pt and t.pt or t.en) or tostring(t or "")
	end
	return say(player, true, M.qChapter, ch.n or act.index, T(ch.name), T(ch.intro))
end

-- O1038: the act's reward (K.actReward), once: only when its bit is set now. Gold to the bank, items through the inbox
local function income()
	if X.income == nil then
		local ok, e = pcall(dofile, "data/scripts/chaos/embercache_config.lua")
		X.income = ok and type(e) == "table" and e.income or false
	end
	return X.income or nil
end

local function goldOf(row)
	local MQ = rawget(_G, "ChaosMainQuestCore")
	if not (MQ and MQ.income) then
		pcall(dofile, "data/scripts/chaos/mainquest_core.lua")
		MQ = rawget(_G, "ChaosMainQuestCore")
	end
	local points = income()
	if not (MQ and MQ.income and points) then
		return 0
	end
	return math.floor(MQ.income(points, row.level) * (tonumber(row.mins) or 0) / 60 / 100 + 0.5) * 100
end
X.goldOf = goldOf

local function itemName(id)
	local ok, n = pcall(function() return ItemType(id):getName() end)
	return ok and n and n ~= "" and n or tostring(id)
end

function X.payAct(player, act)
	local isLast = act == X.idx.lastAct
	local rw = K.actReward(Q, act, isLast, goldOf)
	if not rw then
		return nil
	end
	if rw.gold > 0 then
		player:setBankBalance(player:getBankBalance() + rw.gold)
		say(player, true, M.reward, tostring(rw.gold))
	end
	for _, it in ipairs(rw.items) do
		if Chaos.giveOrInbox then
			Chaos.giveOrInbox(player, it[1], it[2])
		else
			player:addItem(it[1], it[2])
		end
		say(player, true, M.rewardItem, it[2], itemName(it[1]))
	end
	local final = isLast and Q.final or nil
	if final then
		if ChaosFactions and ChaosFactions.gain and final.repGain then
			pcall(ChaosFactions.gain, player, "vigil", final.repGain, "mainquest", true)
		end
		if ChaosAchievements and ChaosAchievements.set and final.achievement then
			pcall(ChaosAchievements.set, player, final.achievement, 1)
		end
	end
	return rw
end

-- O1192: has the story of this character come to an act (the act before it done, or the account finished the campaign)?
-- An act this map does not have holds nothing back. Walking there early does not count.
function X.reachedAct(player, actId)
	local act = X.idx and X.idx.actById[actId]
	local prev = act and X.idx.acts[act.index - 1]
	return prev == nil or K.actDone(X.idx, actMask(player), prev.id) or X.accountDone(player)
end

function X.actName(player, actId)
	return K.actLabel(X.idx.actById[actId], Chaos.lang and tostring(Chaos.lang(player)):sub(1, 2) == "pt")
end

-- the act done: its bit (the gate after it), its reward (O1038, with quests on), the campaign finished after the last act
function X.completeAct(player, act)
	local mask = actMask(player)
	if not K.hasBit(mask, act.index - 1) then
		player:setStorageValue(ST.base + ST.acts, K.setBit(mask, act.index - 1))
		say(player, true, M.actDone, X.idx.actBoss[act.id] or act.name)
		if X.questsOn() and not act.post then
			try("reward", X.payAct, player, act)
		end
		if ChaosUnlocks and ChaosUnlocks.run then -- O1192: the content of the next act opens
			try("unlocks", ChaosUnlocks.run, player)
		end
	end
	if act == X.idx.lastAct and storage(player, ST.finished) < 1 then
		player:setStorageValue(ST.base + ST.finished, 1)
		X.accounts[player:getAccountId()] = {done = true, at = os.time()}
		say(player, true, M.finished)
		-- O1038: the main quest's Chapter 8 takes over on this map (mainquest.lua W.resumeAfterCampaign);
		-- mark the campaign tracker hidden first so the follow-up X.questTick -> X.refresh does not wipe Chapter 8's row
		local MQ = rawget(_G, "ChaosMainQuest")
		if MQ and MQ.resumeAfterCampaign then
			X.sent[player:getId()] = "hidden"
			try("chapter 8", MQ.resumeAfterCampaign, player)
		end
	end
end

-- O1038: the account skip on the quest: a character of a finished account standing in a later act's zone plays that act
function X.questSkip(player)
	if storage(player, ST.finished) >= 1 then
		return false
	end
	local mask = actMask(player)
	local m = K.skipMask(X.idx, mask, player:getPosition())
	if not m or not X.accountDone(player) then
		return false
	end
	player:setStorageValue(ST.base + ST.acts, m)
	player:setStorageValue(ST.base + ST.step, 0)
	player:setStorageValue(ST.base + ST.kills, 0)
	return true
end

-- one look at a character's quest: done steps move on, the act completes after its last step. announce: say the step
function X.questTick(player, announce)
	if not X.questsOn() then
		return nil
	end
	X.questSkip(player)
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		X.refresh(player)
		return nil
	end
	local steps = stepsOf(act)
	local here = player:getPosition()
	local r = Q.talkRange or 3
	local probe = {
		near = function(p)
			return p and here.z == p.z and math.abs(here.x - p.x) <= r and math.abs(here.y - p.y) <= r
		end,
		unlocked = isUnlocked(player),
		level = levelOf(player)
	}
	local before = storage(player, ST.step)
	local state = {step = before, kills = storage(player, ST.kills), bosses = storage(player, ST.bosses)}
	if before < 1 then
		sayChapter(player, act)
		announce = true
	end
	local i, done, finished, kills = K.questAdvance(act, steps, state, probe)
	if finished then
		player:setStorageValue(ST.base + ST.step, 0)
		player:setStorageValue(ST.base + ST.kills, 0)
		X.completeAct(player, act)
		return X.questTick(player, true)
	end
	if i ~= before then
		player:setStorageValue(ST.base + ST.step, i)
		-- O1031: the giver's mark changes at once, not at poi.lua's next look (a finished act comes back here)
		if ChaosPoi and ChaosPoi.sendMarks then
			pcall(ChaosPoi.sendMarks, player)
		end
	end
	if #done > 0 then
		player:setStorageValue(ST.base + ST.kills, kills)
	end
	local hold = holdOf(player, steps[i])
	local held = hold and hold.need or 0
	X.holds = X.holds or {}
	local wasHeld = X.holds[player:getId()]
	X.holds[player:getId()] = held
	if announce or #done > 0 or (wasHeld ~= nil and wasHeld ~= held) then
		sayStep(player, steps[i], kills)
	end
	X.refresh(player)
	return {act = act, step = i, kills = kills, hold = hold}
end

-- ---------------------------------------------------------------- the quest log and the tracker (O1038)
-- the goals tracker row of the open step (game_goals "welcome", sent on the goals opcode as the main quest's row is) and
-- the chapter window (game_goals "mq", mainquest.lua W.sendState asks X.questState while the campaign replaces the quest)
local function chapterNames(player)
	local names = {}
	local pt = Chaos.lang and Chaos.lang(player) == "pt-BR"
	for _, act in ipairs(X.idx.acts) do
		local ch = chapters()[K.chapterOf(Q, act) or ""]
		local nm = ch and ch.name
		names[act.index] = type(nm) == "table" and (pt and nm.pt or nm.en) or actLabel(player, act)
	end
	return names
end

-- the target of a step (K.questTarget, a table of its own) with the name in the player's language; on another floor of a
-- hunt the target is the stairs that lead there (O1207)
local function shownTarget(player, target)
	if target then
		target.n = Chaos.placeNames(player, target.n)
		local stairs = K.wayTo(X.idx, player:getPosition(), target.pos)
		if stairs then
			local lang = Chaos.lang and Chaos.lang(player) or "en"
			local nm = ChaosI18n and ChaosI18n.bossName and ChaosI18n.bossName(lang, target.n) or target.n
			target.pos, target.n = stairs, Chaos.t(player, M.guideStairs, K.midName(nm))
		end
	end
	return target
end

function X.view(player)
	if not X.questsOn() then
		return nil
	end
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		return {rows = {}}
	end
	local steps = stepsOf(act)
	local i = math.max(1, storage(player, ST.step))
	local step = steps[i]
	if not step then
		return {rows = {}}
	end
	local kills = storage(player, ST.kills)
	local hold = holdOf(player, step)
	local target = shownTarget(player, K.questTarget(X.idx, act, step, player:getPosition(), hold))
	return K.trackerView(act, steps, i, kills, stepText(player, step, kills, hold), target, Chaos.t(player, M.trackerTitle),
		chapterNames(player)[act.index], hold, bandHint(player, act, step) or actLabel(player, act))
end

X.sent = X.sent or {}
function X.refresh(player, force)
	local v = X.view(player)
	if not v then
		return false
	end
	local r = v.rows[1]
	local sig = r and string.format("%s|%d|%s|%d/%d|%s|%s", tostring(r.key), v.step or 0, r.title, r.progress, r.target,
		r.where and r.where.pos and K.key(r.where.pos) or "", tostring(r.hint)) or "hidden"
	local pid = player:getId()
	if not force and X.sent[pid] == sig then
		return false
	end
	X.sent[pid] = sig
	local op = ChaosOpcodes and ChaosOpcodes.goals
	if op then
		Chaos.send(player, op, "welcome", v)
	end
	return true
end

function X.questState(player)
	if not X.questsOn() then
		return nil
	end
	local function line(act, s, i)
		return stepText(player, s, 0, nil)
	end
	return K.questState(X.idx, actMask(player), math.max(1, storage(player, ST.step)), stepsOf, line, chapterNames(player),
		{hint = function(act, s) return bandHint(player, act, s) end, label = function(act) return actLabel(player, act) end})
end

-- ---------------------------------------------------------------- the zone band warning (owner 2026-12-15, beta)
local LH = cfg.levelHint or {}
X.hint = X.hint or {} -- guid -> what this session was told (K.hintLogin)

-- the band of the zone the player stands in, once a zone and a session, when below it: a toast of the ordinary queue
-- (notifications opcode "levelhint", game_chaosnotify LEVEL_HINT: it waits under an open window) and a status line in the
-- chat (the engine sends an extended opcode to a client that does not know it without an error, so the line always goes)
function X.levelHint(player, zone)
	local lv = levelOf(player)
	if LH.enabled == false or not zone or not lv then
		return nil
	end
	local guid = player:getGuid()
	X.hint[guid] = X.hint[guid] or {seen = {}}
	local lo, hi = K.levelHint(X.hint[guid], zone, lv)
	if not lo then
		return nil
	end
	local text = Chaos.t(player, M.levelHint, zone.name, lo, hi)
	pcall(function()
		player:sendExtendedOpcode(ChaosOpcodes.notifications, json.encode({action = "levelhint", level = lo, message = text}))
	end)
	player:sendTextMessage(MESSAGE_STATUS_DEFAULT or MESSAGE_INFO_DESCR, text)
	return text
end

-- the quest guide target of the character's open act quest step (questguide.lua source "campaign"); nil off a
-- campaign map, with quests off, or once every act is done
function X.guideTarget(player)
	if not X.active() or not X.questsOn() then
		return nil
	end
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		return nil
	end
	local steps = stepsOf(act)
	local i = math.max(1, storage(player, ST.step))
	return shownTarget(player, K.questTarget(X.idx, act, steps[i], player:getPosition(), holdOf(player, steps[i])))
end

-- O1031: the mark over the current act's quest giver (gold "!" to start, grey "?" while the act runs)
function X.npcMarks(player)
	if not X.active() or not X.questsOn() then
		return {}
	end
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		return {}
	end
	return K.npcMarks(X.idx, act, stepsOf(act), storage(player, ST.step))
end
ChaosPoi = ChaosPoi or {}
ChaosPoi.markSources = ChaosPoi.markSources or {}
ChaosPoi.markSources.campaign = X.npcMarks

-- the monsters of the current act's open step (poi.lua mob sources)
function X.questMobs(player)
	if not X.active() or not X.questsOn() then
		return {}
	end
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		return {}
	end
	return K.questMobs(X.idx, stepsOf(act)[math.max(1, storage(player, ST.step))], X.idx.actBoss[act.id], player:getPosition())
end
ChaosPoi.mobSources = ChaosPoi.mobSources or {}
ChaosPoi.mobSources.campaign = X.questMobs

-- a monster killed inside a copy of the current kill step's zone counts for one character
local function countKill(player, target)
	local act = K.currentAct(X.idx, actMask(player))
	if not act then
		return false
	end
	local step = stepsOf(act)[math.max(1, storage(player, ST.step))]
	if not K.killCounts(X.idx, step, target:getPosition()) then
		return false
	end
	local kills = storage(player, ST.kills) + 1
	player:setStorageValue(ST.base + ST.kills, kills)
	if kills >= step.count then
		X.questTick(player)
	elseif kills % (Q.killNote or 10) == 0 then
		sayStep(player, step, kills)
	else
		X.refresh(player)
	end
	return true
end

-- the kill event (last hit and most damage both get it): the killer and its party members around it (O1038,
-- K.creditKill), each once a monster (X.counted keeps the last monster counted for each character)
X.counted = X.counted or {}
function X.onKill(player, target)
	if not X.questsOn() or not target or not target:isMonster() or target:getMaster() then
		return false
	end
	local members
	local okP, party = pcall(function() return player:getParty() end)
	local shared = false
	if okP and party then
		members = {party:getLeader()}
		for _, m in ipairs(party:getMembers() or {}) do
			members[#members + 1] = m
		end
		local okS, v = pcall(function() return party:isSharedExperienceActive() end)
		shared = okS and v == true
	end
	local dealt = {}
	local okD, map = pcall(function() return target:getDamageMap() end)
	for id in pairs(okD and type(map) == "table" and map or {}) do
		dealt[id] = true
	end
	local api = {posOf = function(p) return p:getPosition() end, idOf = function(p) return p:getId() end,
		dealt = function(id) return dealt[id] == true end, shared = shared}
	local tid = target:getId()
	local any = false
	for _, p in ipairs(K.creditKill(player, members, api, Q.partyRange)) do
		local pid = p:getId()
		if X.counted[pid] ~= tid then
			X.counted[pid] = tid
			if countKill(p, target) then
				any = true
			end
		end
	end
	return any
end

-- ---------------------------------------------------------------- copies
local function positions()
	local out = {}
	for _, p in ipairs(Game.getPlayers() or {}) do
		local pos = p:getPosition()
		out[#out + 1] = {x = pos.x, y = pos.y, z = pos.z, id = p:getId()}
	end
	return out
end

local function partyOf(player)
	local ok, party = pcall(function()
		return player:getParty()
	end)
	if not ok or not party then
		return nil, {}
	end
	local leader = party:getLeader()
	local members = {}
	for _, m in ipairs(party:getMembers() or {}) do
		if m:getId() ~= player:getId() then
			members[#members + 1] = m:getPosition()
		end
	end
	if leader and leader:getId() ~= player:getId() then
		return leader:getPosition(), members
	end
	return nil, members
end

-- the copy each character was seen in last (K.copyEntry); a portal or the picker records the copy it chose, so the
-- watch never takes that arrival for a walk in
X.inCopy = X.inCopy or {}
function X.placed(player, cp)
	X.inCopy[player:getGuid()] = cp and cp.area or false
end

-- O1134: a system that takes characters into a zone by itself (wandering_paths.lua) put this one here on purpose: the watch
-- does not move it to a copy with more room, which would take it out of that system's area
function X.arrived(player)
	local cp = X.active() and K.copyAt(X.idx, K.pos(player:getPosition()))
	if cp then
		X.placed(player, cp)
	end
end

-- the act gate, then the copy (party first, else least full with room); -> true, or false and the text shown
function X.enter(player, zone, back)
	local idx = X.idx
	local ok, boss = K.actOpen(idx, zone.act, actMask(player), X.accountDone(player))
	local refuse = function(text, ...)
		local line = say(player, false, text, ...)
		if back then
			player:teleportTo(P(back), true)
		end
		player:getPosition():sendMagicEffect(cfg.effects.refuse)
		return false, line
	end
	if not ok then
		return refuse(M.sealed, boss or "?")
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return refuse(cargo)
	end
	local leader, members = partyOf(player)
	local counts, prefer = K.counts(zone, positions(), player:getId()), K.partyPrefer(zone, leader, members)
	local st = X.instState(zone.act)
	local cp = K.chooseCopy(zone, counts, prefer, st and st.open)
	if not cp and st and K.openNext(X.layers[zone.act], st, os.time()) then
		cp = K.chooseCopy(zone, counts, prefer, st.open)
	end
	if not cp then
		return refuse(M.full, zone.name, zone.copies[1].cap)
	end
	player:getPosition():sendMagicEffect(cfg.effects.go)
	player:teleportTo(P(cp.start))
	X.placed(player, cp)
	P(cp.start):sendMagicEffect(cfg.effects.go)
	local line = say(player, true, M.travel, zone.name, cp.copy + 1, #zone.copies)
	X.unlock(player, zone)
	return true, line, cp
end

local function msg(player, ok, text, ...)
	send(player, "msg", {ok = ok and true or false, text = Chaos.t(player, text, ...)})
end

-- ---------------------------------------------------------------- instances
-- the state of an act's instances (nil while instances are off); built on first use from the data
X.inst = X.inst or {}
X.layers = X.layers or {}
function X.instState(actId)
	if not (cfg.instances and cfg.instances.enabled) then
		return nil
	end
	local layer = X.layers[actId]
	if not layer then
		layer = K.layer(X.idx, actId)
		if not layer then
			return nil
		end
		X.layers[actId] = layer
	end
	X.inst[actId] = X.inst[actId] or K.newInstances(layer)
	return X.inst[actId]
end

-- every monster of a closed instance goes (players never stand in one: it closes empty)
local function clearInstance(actId, copy)
	for _, cp in ipairs(X.layers[actId].byCopy[copy] or {}) do
		local b = cp.box
		local cx, cy = math.floor((b[1] + b[3]) / 2), math.floor((b[2] + b[4]) / 2)
		local rx, ry = math.ceil((b[3] - b[1]) / 2) + 1, math.ceil((b[4] - b[2]) / 2) + 1
		for _, z in ipairs({cp.start.z - 1, cp.start.z, cp.start.z + 1}) do
			local ok, specs = pcall(Game.getSpectators, Position(cx, cy, z), false, false, rx, rx, ry, ry)
			for _, c in ipairs(ok and specs or {}) do
				if c:isMonster() and K.copyAt(X.idx, c:getPosition()) == cp then
					c:remove()
				end
			end
		end
	end
end

function X.instancesTick()
	local pos, now = positions(), os.time()
	for _, act in ipairs(X.idx.acts) do
		local st = X.instState(act.id)
		if st then
			local opened, closed = K.instanceTick(X.layers[act.id], st, K.layerCounts(X.idx, act.id, pos), now, cfg.instances)
			for _, c in ipairs(closed) do
				clearInstance(act.id, c)
			end
			if #opened > 0 then
				print(string.format("[campaign] %s: instance %d opened", act.id, opened[1] + 1))
			end
		end
	end
end

-- what is open to a character at a stone: its own waypoints and the first hunts of the city (K.openAt)
local function openAt(player, stone)
	return K.openAt(X.idx, stone and stone.city, isUnlocked(player), X.accountDone(player), actMask(player))
end

-- where a player may pick an instance: the start area of a zone (-> zone, copy) or a waypoint stone or seal (-> nil, nil,
-- the stone); nil when neither. z: the zone asked for. O1210: a hunt's own seal (O1197) lies in its start area, so there
-- another zone picked in the waypoint window counts as asked at the stone, not as the zone under the feet
local function pickerSpot(player, z)
	local zone, cp = K.startArea(X.idx, player:getPosition(), cfg.startRadius)
	local stone = K.nearStone(X.stones, player:getPosition(), cfg.useRange)
	if zone and not (stone and type(z) == "string" and z ~= zone.id and X.idx.zoneById[z:sub(1, 64)]) then
		return zone, cp
	end
	return nil, nil, stone
end

-- the picker list of the zone the player stands at (or of zone id z at a stone)
function X.sendInstances(player, z)
	local zone, cp, stone = pickerSpot(player, z)
	if not zone and stone and type(z) == "string" then
		zone = X.idx.zoneById[z:sub(1, 64)]
	end
	if not zone then
		return msg(player, false, M.instWhere)
	end
	local st = X.instState(zone.act)
	if not st then
		return
	end
	local counts = K.layerCounts(X.idx, zone.act, positions())
	send(player, "inst", {z = zone.id, n = Chaos.placeNames(player, zone.name),
		rows = K.instanceRows(X.layers[zone.act], st, counts, cp and cp.copy, cfg.instances)})
end

-- a picker choice: mode "fewest" | "most" or a copy number c
function X.pickInstance(player, d)
	if Chaos.inCombat and Chaos.inCombat(player) then
		return msg(player, false, M.inFight)
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return msg(player, false, cargo)
	end
	local zone, cp, stone = pickerSpot(player, d.z)
	if not zone and stone and type(d.z) == "string" then
		zone = X.idx.zoneById[d.z:sub(1, 64)]
		if zone then
			local okZ, why, boss = K.canGo(X.idx, zone.id, openAt(player, stone), X.accountDone(player), actMask(player))
			if not okZ then
				return msg(player, false, why == "sealed" and M.sealed or M.closed, boss or "?")
			end
		end
	end
	if not zone then
		return msg(player, false, M.instWhere)
	end
	local st = X.instState(zone.act)
	if not st then
		return
	end
	local layer = X.layers[zone.act]
	local counts = K.layerCounts(X.idx, zone.act, positions(), player:getId())
	local mode = tonumber(d.c) or (d.m == "most" and "most" or "fewest")
	local to, why = K.pickInstance(layer, st, counts, mode, cp and cp.copy)
	if not to then
		return msg(player, false, why == "same" and M.instSame or why == "closed" and M.instClosed or M.instFull)
	end
	local dest = cp and K.shift(zone, player:getPosition(), cp.copy, to) or zone.byCopy[to].start
	player:getPosition():sendMagicEffect(cfg.effects.go)
	player:teleportTo(P(dest))
	X.placed(player, zone.byCopy[to])
	P(dest):sendMagicEffect(cfg.effects.go)
	X.unlock(player, zone)
	send(player, "msg", {ok = true, text = say(player, true, M.instGo, to + 1, zone.name)})
end

-- ---------------------------------------------------------------- the waypoint window
function X.sendList(player, stone)
	local done = X.accountDone(player)
	local city = stone and stone.city
	local rows = K.waypointRows(X.idx, openAt(player, stone), done)
	local back = K.cityRow(stone, Chaos.t(player, M.city))
	if back then
		table.insert(rows, 1, back)
	end
	-- the world map first (O1210): a message of its own, so neither grows past one packet; an older client skips it
	local map, cp = K.mapRows(X.idx), K.copyAt(X.idx, K.pos(player:getPosition()))
	map.acts, map.cities = Chaos.placeNames(player, map.acts, {n = true}), Chaos.placeNames(player, map.cities, {n = true})
	map.lv, map.here = levelOf(player), cp and cp.zone.id or city and city.id or nil
	send(player, "map", map)
	send(player, "list", {city = Chaos.placeNames(player, city and city.name or ""), skip = done and 1 or nil,
		rows = Chaos.placeNames(player, rows, {n = true, a = true})})
end

function X.go(player, zoneId)
	local stone = K.nearStone(X.stones, player:getPosition(), cfg.useRange)
	if not stone then
		return msg(player, false, M.notNear)
	end
	if Chaos.inCombat and Chaos.inCombat(player) then
		return msg(player, false, M.inFight)
	end
	local cargo = Chaos.cargoBlock(player) -- O1353: a caravan cargo goes on foot
	if cargo then
		return msg(player, false, cargo)
	end
	local city = K.cityOf(stone, zoneId)
	if city then
		player:getPosition():sendMagicEffect(cfg.effects.go)
		player:teleportTo(P(city.temple))
		P(city.temple):sendMagicEffect(cfg.effects.go)
		return msg(player, true, M.toCity, city.name)
	end
	local zone, why, boss = K.canGo(X.idx, zoneId, openAt(player, stone), X.accountDone(player), actMask(player))
	if not zone then
		if why == "sealed" then
			return msg(player, false, M.sealed, boss or "?")
		end
		return msg(player, false, M.closed)
	end
	local ok, line = X.enter(player, zone, nil)
	send(player, "msg", {ok = ok and true or false, text = line})
end

-- ---------------------------------------------------------------- gates
local function standable(pos)
	local tile = Tile(P(pos))
	if not tile or not tile:getGround() then
		return false
	end
	for _, flag in ipairs({TILESTATE_BLOCKSOLID, TILESTATE_FLOORCHANGE, TILESTATE_TELEPORT}) do
		if flag and tile:hasFlag(flag) then
			return false
		end
	end
	return true
end

function X.onGate(player, gate, position, fromPosition)
	local kind = K.gateStep(gate, position, fromPosition)
	if not kind then
		return
	end
	local ok, boss = K.gatePass(X.idx, gate, actMask(player), X.accountDone(player))
	if kind == "passage" then
		-- a sealed passage (O972): back to the tile the player came from, the way back is never closed
		if not ok then
			player:teleportTo(fromPosition, true)
			P(position):sendMagicEffect(cfg.effects.refuse)
			say(player, false, M.sealed, boss)
		end
		return
	end
	if kind == "portal" then
		if ok and Chaos.cargoStep(player, fromPosition) then -- O1353
			return
		end
		if ok then
			P(position):sendMagicEffect(cfg.effects.go)
			player:teleportTo(P(gate.to))
			P(gate.to):sendMagicEffect(cfg.effects.go)
		else
			player:teleportTo(fromPosition, true)
			P(position):sendMagicEffect(cfg.effects.refuse)
			say(player, false, M.sealed, boss)
		end
		return
	end
	if ok then
		return
	end
	-- a sealed hole: back up beside it (else the start of the zone's first copy)
	local dest
	for _, s in ipairs(K.backSpots(gate, fromPosition)) do
		if standable(s) then
			dest = s
			break
		end
	end
	local zone = X.idx.zoneById[gate.zone]
	dest = dest or (zone and zone.copies[1].start)
	if dest then
		player:teleportTo(P(dest))
		P(dest):sendMagicEffect(cfg.effects.refuse)
	end
	say(player, false, M.sealed, boss)
end

-- ---------------------------------------------------------------- walking into a copy
-- a character who walked into a copy (no portal chose it: on foot from the act before every walker lands in copy 0) at
-- its cap moves to the same place of the copy X.enter would choose: party first, else least full with room. Never in a
-- fight (tried again next watch); a copy already its own (seen there last) never moves it
function X.overflow(player, cp)
	if Chaos.inCombat and Chaos.inCombat(player) then
		return
	end
	X.placed(player, cp)
	local zone = cp.zone
	if Chaos.carriesCargo(player) then
		return -- O1353: the cities lie in the first copy only, a caravan walks on where it is
	end
	local leader, members = partyOf(player)
	local counts, prefer = K.counts(zone, positions(), player:getId()), K.partyPrefer(zone, leader, members)
	local st = X.instState(zone.act)
	local to = K.overflowCopy(zone, counts, cp.copy, prefer, st and st.open)
	if not to and (counts[cp.copy] or 0) >= cp.cap and st and K.openNext(X.layers[zone.act], st, os.time()) then
		to = K.overflowCopy(zone, counts, cp.copy, prefer, st.open)
	end
	if not to then
		return
	end
	local from = player:getPosition()
	local dest = K.shift(zone, from, cp.copy, to.copy)
	if not (dest and standable(dest)) then
		dest = to.start -- the copy closed that tile (a grove, the ridge): its start
	end
	if player:teleportTo(P(dest)) == false and (dest == to.start or player:teleportTo(P(to.start)) == false) then
		return
	end
	X.placed(player, to)
	from:sendMagicEffect(cfg.effects.go)
	player:getPosition():sendMagicEffect(cfg.effects.go)
	say(player, true, M.travel, zone.name, to.copy + 1, #zone.copies)
end

-- ---------------------------------------------------------------- startup: the map's items
local function teleportOn(tile, aid)
	local item
	pcall(function()
		item = ITEM_TYPE_TELEPORT and tile:getItemByType(ITEM_TYPE_TELEPORT) or nil
	end)
	if item then
		return item
	end
	for _, it in ipairs(tile:getItems() or {}) do
		if (aid and it:getActionId() == aid) or (it.isTeleport and it:isTeleport()) then
			return it
		end
	end
	return nil
end

local function takeOver(pos, aid)
	local tile = Tile(P(pos))
	if not tile then
		return false
	end
	local item = teleportOn(tile, aid)
	if not item then
		return false
	end
	if item.setDestination then
		pcall(item.setDestination, item, Position(0, 0, 0)) -- no tile there: the engine teleport does nothing
	end
	item:setActionId(aid)
	return true
end

local function stoneFree(pos)
	local tile = Tile(P(pos))
	if not tile or not tile:getGround() then
		return false
	end
	if tile.getHouse and tile:getHouse() then
		return false
	end
	if #(tile:getItems() or {}) > 0 then
		return false
	end
	return standable(pos)
end

-- O1197: a 3 x 3 waypoint seal of the map (a city's plaza, the start of a hunt); O1216: its middle tile opens the window
local function useSeal(spot, city, hunt)
	local tile = Tile(P(spot))
	local ground = tile and tile:getGround()
	if ground then
		ground:setActionId(cfg.aid.waypoint)
	end
	X.stones[#X.stones + 1] = {pos = spot, city = city, range = cfg.stone.sealRange, hunt = hunt}
	return true
end

local function placeStone(city)
	local spot = city.waypoint
	if spot then
		return useSeal(spot, city)
	end
	if city.temple then
		for _, s in ipairs(K.stoneSpots(city.temple, cfg.stone.minRange, cfg.stone.maxRange)) do
			local tile = Tile(P(s))
			local old = tile and teleportOn(tile, cfg.aid.waypoint)
			if old and old:getActionId() == cfg.aid.waypoint then
				spot = s -- made before (a reload): kept
				break
			end
			if stoneFree(s) then
				spot = s
				break
			end
		end
	end
	if not spot then
		return false
	end
	local tile = Tile(P(spot))
	local item = tile and teleportOn(tile, cfg.aid.waypoint)
	if not (item and item:getActionId() == cfg.aid.waypoint) then
		item = Game.createItem(cfg.items.waypoint, 1, P(spot))
		if not item then
			return false
		end
		item:setActionId(cfg.aid.waypoint)
	end
	X.stones[#X.stones + 1] = {pos = spot, city = city}
	return true
end

-- O974: the words of an act entry's sign (the act and its level band), set on the sign item
function X.writeSign(g)
	local tile = Tile(P(g.sign))
	if not tile then
		return false
	end
	for _, it in ipairs(tile:getItems() or {}) do
		if not g.signId or it:getId() == g.signId then
			it:setAttribute(ITEM_ATTRIBUTE_TEXT, g.text)
			return true
		end
	end
	print("[ChaosCampaign] act entry " .. tostring(g.id) .. ": no sign at " .. K.key(g.sign))
	return false
end

-- O1197 (owner 2026-12-27): every teleport of the campaign map says where it leads (place_marks.lua sends the texts)
function X.placeLabels()
	if not (X.active() and X.idx) then
		return {}
	end
	local portals = {}
	for _, city in ipairs(X.idx.cities) do
		for _, tp in ipairs(city.portals) do
			portals[#portals + 1] = tp
		end
	end
	return K.placeLabels(X.idx, X.stones, portals)
end

function X.setup()
	X.portals, X.stones = {}, {}
	if not X.active() then
		return false
	end
	local idx, n = X.idx, {gates = 0, portals = 0, stones = 0}
	for _, g in ipairs(idx.gates) do
		if g.kind == "portal" then
			if takeOver(g.at, g.aid) then
				n.gates = n.gates + 1
			else
				print("[ChaosCampaign] gate " .. tostring(g.id) .. ": no portal at " .. K.key(g.at))
			end
		else
			-- a hole gate: its landing tile below; a passage (O972): the passage tile itself
			local at = g.kind == "passage" and g.at or g.to
			local tile = Tile(P(at))
			local ground = tile and tile:getGround()
			if ground then
				ground:setActionId(g.aid)
				n.gates = n.gates + 1
			else
				print("[ChaosCampaign] gate " .. tostring(g.id) .. ": no gate tile at " .. K.key(at))
			end
		end
	end
	for _, e in ipairs(idx.entries) do
		if e.sign and X.writeSign(e) then
			n.signs = (n.signs or 0) + 1
		end
	end
	-- O1030: the sign at the door of every stall
	for _, e in ipairs(idx.shops or {}) do
		if e.sign and X.writeSign({id = e.stall, sign = e.sign, signId = e.signId, text = e.text}) then
			n.signs = (n.signs or 0) + 1
		end
	end
	for _, city in ipairs(idx.cities) do
		for _, tp in ipairs(city.portals) do
			if takeOver(tp.at, cfg.aid.portal) then
				X.portals[K.key(tp.at)] = tp.zone
				n.portals = n.portals + 1
			end
		end
		if placeStone(city) then
			n.stones = n.stones + 1
		else
			print("[ChaosCampaign] " .. city.id .. ": no free tile for the waypoint stone")
		end
	end
	for _, zone in ipairs(idx.zones) do
		for _, cp in ipairs(zone.copies) do
			if cp.waypoint and useSeal(cp.waypoint, idx.cityById[zone.hub], zone) then
				n.stones = n.stones + 1
			end
		end
	end
	print(string.format("[ChaosCampaign] %s: %d acts, %d zones, %d gates, %d room portals, %d waypoint stones", tostring(idx.world),
		#idx.acts, #idx.zones, n.gates, n.portals, n.stones))
	-- the places of the stones and of each zone's first start, one line each: the UI tour video walks to them (tools/ci/ui_tour.sh)
	for i = 1, math.min(#X.stones, #idx.cities) do -- the cities' only
		local st = X.stones[i]
		print(string.format("[ChaosCampaign] stone %s at %d,%d,%d", tostring(st.city and st.city.id), st.pos.x, st.pos.y, st.pos.z))
	end
	for _, zone in ipairs(idx.zones) do
		local s = zone.copies and zone.copies[1] and zone.copies[1].start
		if s then
			print(string.format("[ChaosCampaign] start %s at %d,%d,%d", tostring(zone.id), s.x, s.y, s.z))
		end
	end
	if #(idx.npcs or {}) > 0 or #(idx.shops or {}) > 0 then
		addEvent(function()
			try("npcs", X.placeNpcs)
		end, cfg.npcs.delayMs)
	end
	return n
end

-- the NPCs of our own files on the city spots (phase 2): each unless one of the same name stands within
-- cfg.npcs.radius; that one is moved onto the spot (O991)
function X.placeNpcs()
	if not X.active() then
		return 0
	end
	if not ChaosNpcPlace then
		dofile("data/scripts/chaos/npc_place.lua")
	end
	local r, placed, moved, missed = cfg.npcs.radius, 0, 0, {}
	for _, e in ipairs(X.idx.npcs or {}) do
		local standing = {}
		local ok, specs = pcall(Game.getSpectators, P(e.pos), false, false, r, r, r, r)
		local found = {}
		for _, c in ipairs(ok and specs or {}) do
			if c:isNpc() then
				local p = c:getPosition()
				standing[#standing + 1] = {name = c:getName(), pos = {x = p.x, y = p.y, z = p.z}}
				found[#standing] = c
			end
		end
		local act, i = K.npcAction(e, standing, r)
		if act == "move" then
			-- O991: the temple placer's copy goes to the city spot, where the bots and the plan greet it
			local c, to = found[i], P(e.pos)
			if pcall(c.teleportTo, c, to, true) then
				pcall(c.setMasterPos, c, to)
				moved = moved + 1
			else
				missed[#missed + 1] = e.name .. " (" .. tostring(e.city) .. ", move)"
			end
		elseif act == "place" then
			local okc, npc = pcall(ChaosNpcPlace.create, e.name, P(e.pos))
			if okc and npc then
				placed = placed + 1
			else
				missed[#missed + 1] = e.name .. " (" .. tostring(e.city) .. ")"
			end
		end
	end
	-- O1030: an NPC its own system placed (by the temple, or before the stalls) goes behind its stall's counter
	local sr = cfg.npcs.shopRadius or r
	for _, e in ipairs(X.idx.shops or {}) do
		local ok, specs = pcall(Game.getSpectators, P(e.temple or e.pos), false, false, sr, sr, sr, sr)
		local standing, found = {}, {}
		for _, c in ipairs(ok and specs or {}) do
			if c:isNpc() then
				local p = c:getPosition()
				standing[#standing + 1] = {name = c:getName(), pos = {x = p.x, y = p.y, z = p.z}}
				found[#standing] = c
			end
		end
		local act, i = K.npcAction(e, standing, 2 * sr)
		if act == "move" then
			local c, to = found[i], P(e.pos)
			if pcall(c.teleportTo, c, to, true) then
				pcall(c.setMasterPos, c, to)
				moved = moved + 1
			else
				missed[#missed + 1] = e.name .. " (" .. tostring(e.city) .. ", stall)"
			end
		elseif act == "place" then
			-- an NPC no placer put down (its base town is not on this world: Cantor Velith of town 11) stands in its stall
			local okc, npc = pcall(ChaosNpcPlace.create, e.name, P(e.pos))
			if okc and npc then
				placed = placed + 1
			else
				missed[#missed + 1] = e.name .. " (" .. tostring(e.city) .. ", stall)"
			end
		end
	end
	print(string.format("[ChaosCampaign] %d city NPC(s) placed, %d moved to their spot%s", placed, moved,
		#missed > 0 and ("; not placed: " .. table.concat(missed, ", ")) or ""))
	return placed
end

-- O1030: the stall spot of an NPC for the placers that ask by temple or town (npc_place.lua, npc_booths.lua) -> a
-- Position or nil (no campaign map, or no stall of that name there). The world maps an NPC to the city where its
-- content starts, not to the base map's town: an NPC with no stall in the asked city answers with its stall elsewhere
-- (the Archivist of base town 2 stands in the first city), so every placer puts it in the one stall.
function X.shopSpot(name, temple, townId)
	if not (X.active() and X.idx) then
		return nil
	end
	local e = K.shopFor(X.idx, name, temple, townId)
	if not e and type(name) == "string" then
		for _, s in ipairs(X.idx.shops or {}) do
			if s.name:lower() == name:lower() then
				e = s
				break
			end
		end
	end
	return e and P(e.pos) or nil
end

local startup = GlobalEvent("ChaosCampaignStartup")
function startup.onStartup()
	if X.load() then
		try("setup", X.setup)
	end
	return true
end
startup:type("startup")
startup:register()

-- ---------------------------------------------------------------- steps
local function onStep(creature, item, position, fromPosition)
	local player = creature and creature:getPlayer()
	if not player or not X.active() then
		return true
	end
	local aid = item and item:getActionId() or 0
	if aid == cfg.aid.waypoint then
		local stone = K.nearStone(X.stones, position, 0)
		if not stone or K.opens(stone, position, fromPosition) then
			try("stone", X.sendList, player, stone)
		end
		return true
	end
	if aid == cfg.aid.portal then
		local zone = X.portals[K.key(K.pos(position))]
		if zone then
			try("portal", X.enter, player, zone, fromPosition)
		else
			player:teleportTo(fromPosition, true)
		end
		return true
	end
	local gate = X.idx.gateByAid[aid]
	if gate then
		try("gate", X.onGate, player, gate, K.pos(position), fromPosition)
	end
	return true
end
X.onStep = onStep

local step = MoveEvent()
step:type("stepin")
step.onStepIn = onStep
do
	local aids = {cfg.aid.portal, cfg.aid.waypoint}
	for a = cfg.gateBlock[1], cfg.gateBlock[2] do
		aids[#aids + 1] = a
	end
	step:aid((table.unpack or unpack)(aids))
end
step:register()

-- ---------------------------------------------------------------- the start areas
function X.watch()
	if not X.active() then
		return
	end
	try("instances", X.instancesTick)
	K.hintSweep(X.hint, os.time(), LH.sessionGapSec)
	X.atStart = X.atStart or {}
	for _, player in ipairs(Game.getPlayers() or {}) do
		-- O1052: a character inside a post-campaign zone it may not enter yet (on foot from the zone before) goes back
		local sz, sboss, back = X.sealedAt(player, player:getPosition())
		if sz then
			player:teleportTo(back and P(back) or player:getTown():getTemplePosition(), true)
			say(player, false, M.sealed, sboss or "?")
			player:getPosition():sendMagicEffect(cfg.effects.refuse)
		end
		local guid = player:getGuid()
		if not sz then
			-- the copy box, not the start area: a walker comes in by any opening and crosses the start between two watches
			local cp = K.copyAt(X.idx, player:getPosition())
			local seen = K.copyEntry(X.inCopy[guid], cp)
			if seen == "entry" then
				try("overflow", X.overflow, player, cp)
			elseif seen == "first" or not cp then
				X.placed(player, cp)
			end
		end
		local zone = not sz and K.startArea(X.idx, player:getPosition(), cfg.startRadius) or nil
		if zone then
			X.unlock(player, zone)
		end
		-- the first step into a zone's entrance with more than one open instance offers the picker
		local here = zone and zone.id or nil
		if here ~= X.atStart[guid] then
			X.atStart[guid] = here
			local st = zone and X.instState(zone.act)
			local open = 0
			for _ in pairs(st and st.open or {}) do
				open = open + 1
			end
			if open > 1 then
				try("offer", X.sendInstances, player)
			end
		end
		if not sz then
			local at = K.zoneAt(X.idx, player:getPosition())
			try("level hint", X.levelHint, player, at)
			if at and ChaosAchievements and ChaosAchievements.reached then -- O1161: an achievement may wait for this zone
				try("achievement", ChaosAchievements.reached, player, "zone", at.id)
			end
		end
		if X.questsOn() then
			try("quest", X.questTick, player)
		end
	end
end

local watch = GlobalEvent("ChaosCampaignWatch")
function watch.onThink()
	try("watch", X.watch)
	return true
end
watch:interval(cfg.watchMs)
watch:register()

-- ---------------------------------------------------------------- bosses
local function credited(creature, killer, mostDamage, rec)
	local out, seen = {}, {}
	local function add(c)
		if not c then
			return
		end
		local p = c.getPlayer and c:getPlayer()
		if not p and c.getMaster then
			local m = c:getMaster()
			p = m and m.getPlayer and m:getPlayer() or nil
		end
		if p and not seen[p:getId()] then
			seen[p:getId()] = true
			out[#out + 1] = p
		end
	end
	local ok, map = pcall(function()
		return creature:getDamageMap()
	end)
	for id in pairs(ok and type(map) == "table" and map or {}) do
		add(Creature(id))
	end
	add(killer)
	add(mostDamage)
	-- every party member of theirs inside the copy's boss room
	local base = {}
	for _, p in ipairs(out) do
		base[#base + 1] = p
	end
	for _, p in ipairs(base) do
		local okP, party = pcall(function()
			return p:getParty()
		end)
		if okP and party then
			local all = {party:getLeader()}
			for _, m in ipairs(party:getMembers() or {}) do
				all[#all + 1] = m
			end
			for _, m in ipairs(all) do
				if m and not seen[m:getId()] and K.inBossRoom(rec.zone, rec.copy, m:getPosition(), cfg.roomMargin) then
					seen[m:getId()] = true
					out[#out + 1] = m
				end
			end
		end
	end
	return out
end

function X.onBossDeath(creature, killer, mostDamage)
	if not X.active() then
		return nil
	end
	local TB = rawget(_G, "ChaosTestersBoss")
	if TB and TB.wasCopy and TB.wasCopy(creature) then
		return nil -- O981 b: a tester's copy of an act boss (testers_boss.lua) is no act step, wherever it stood
	end
	local rec = K.bossKill(X.idx, creature:getName(), creature:getPosition())
	if not (rec and rec.isAct) then
		return nil
	end
	local list = credited(creature, killer, mostDamage, rec)
	for _, p in ipairs(list) do
		if rec.act.post then
			-- O1052: an act of the post-campaign has no quest: its boss opens the next one (and its first-kill point is
			-- bosspoints.lua's)
			X.completeAct(p, rec.act)
		elseif X.questsOn() then
			-- phase 2: the kill is the act quest's boss step; the act completes when its quest does
			local bosses = storage(p, ST.bosses)
			if not K.hasBit(bosses, rec.act.index - 1) then
				p:setStorageValue(ST.base + ST.bosses, K.setBit(bosses, rec.act.index - 1))
			end
			X.questTick(p)
			if not K.actDone(X.idx, actMask(p), rec.act.id) then
				say(p, true, M.qBossDown, rec.zone.boss.name)
			end
		else
			X.completeAct(p, rec.act)
		end
	end
	return list
end

local death = CreatureEvent("ChaosCampaignBossDeath")
function death.onDeath(creature, corpse, killer, mostDamageKiller)
	try("boss death", X.onBossDeath, creature, killer, mostDamageKiller)
	return true
end
death:register()

local spawn = EventCallback
spawn.onSpawn = function(self, position)
	if X.active() and not self:getMaster() and next(X.inst) and K.inClosed(X.idx, X.inst, position) then
		return false -- a closed instance spawns nothing
	end
	if X.active() and not self:getMaster() and X.idx.bossNames[(self:getName() or ""):lower()] then
		self:registerEvent("ChaosCampaignBossDeath")
	end
	return true
end
spawn:register()

-- ---------------------------------------------------------------- staff
function X.report()
	local pos = positions()
	local counts = {}
	for _, zone in ipairs(X.idx.zones) do
		counts[zone.id] = K.counts(zone, pos)
	end
	return K.report(X.idx, counts)
end

local talk = TalkAction("/campanha")
function talk.onSay(player, words, param)
	if player:getGroup():getId() < cfg.staffGroup then
		return true
	end
	if not X.active() then
		player:sendTextMessage(MESSAGE_INFO_DESCR, M.off)
		return false
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, string.format("Campaign %s: players in each zone copy", tostring(X.idx.world)))
	for _, line in ipairs(X.report()) do
		player:sendTextMessage(MESSAGE_INFO_DESCR, line)
	end
	return false
end
talk:separator(" ")
talk:register()

-- ---------------------------------------------------------------- protocol, login, logout
local ext = CreatureEvent("ChaosCampaignExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer) -- read before the inert check: the opcode fuzz test sees which opcode this answers
	if not m or not X.active() then
		return
	end
	if Chaos.limited and Chaos.limited(player, "campaign." .. tostring(m.action), 500) then
		return
	end
	local guid = player:getGuid()
	if X.busy[guid] then
		return msg(player, false, M.busy)
	end
	X.busy[guid] = true
	local d = type(m.data) == "table" and m.data or {}
	if m.action == "go" then
		try("go", X.go, player, d.z)
	elseif m.action == "inst" then
		try("inst", X.sendInstances, player, d.z)
	elseif m.action == "instgo" then
		try("instgo", X.pickInstance, player, d)
	end
	X.busy[guid] = nil
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosCampaignLogin")
function login.onLogin(player)
	if X.active() then
		player:registerEvent("ChaosCampaignExtended")
		player:registerEvent("ChaosCampaignLogout")
		X.hint[player:getGuid()] = K.hintLogin(X.hint[player:getGuid()], os.time(), LH.sessionGapSec)
		if X.questsOn() then
			player:registerEvent("ChaosCampaignKill")
			try("quest", X.questTick, player, true)
		end
	end
	return true
end
login:type("login")
login:register()

local kill = CreatureEvent("ChaosCampaignKill")
function kill.onKill(player, target)
	if player and player.isPlayer and player:isPlayer() then
		try("kill", X.onKill, player, target)
	end
	return true
end
kill:type("kill")
kill:register()

local logout = CreatureEvent("ChaosCampaignLogout")
function logout.onLogout(player)
	X.busy[player:getGuid()] = nil
	X.sent[player:getId()], X.counted[player:getId()] = nil, nil
	K.hintLogout(X.hint[player:getGuid()], os.time())
	if X.holds then
		X.holds[player:getId()] = nil
	end
	if X.atStart then
		X.atStart[player:getGuid()] = nil
	end
	X.inCopy[player:getGuid()] = nil
	return true
end
logout:type("logout")
logout:register()
