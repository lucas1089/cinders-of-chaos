-- unlocks.lua: the top menu reveals systems by level (unlocks_config.lua, unlocks_core.lua; client client_chaos_topbar;
-- extended opcode ChaosOpcodes.unlocks = 115; server/README.md "The top menu reveals systems by level (O259)").
-- The server keeps what a character has unlocked (bits in the storages of the config) and tells the client:
--     state {entries = [{key, level, menu}], unlocked = [key], seen = [key], next = {key, level}?, all = true?}
--     new   {key, level, menu, title, why = [line1, line2]}      one entry just unlocked (screen text, small window)
-- at login, when the client asks (`hello`) and at every level change; `new` comes one entry per cfg.pace.gapMs (75 s, the
-- first hour's pace) when several unlock at once. The client sends `seen {key}` when the player opens an entry (the "New"
-- badge goes). A character above cfg.quietAbove at its first login gets the entries of its level silently; entries added to
-- the config later at a level it already passed are marked silently too. Staff (cfg.staffGroup) get `all = true`.
-- Every system keeps its own level check; this decides what the menu shows, and (O1192) holds the entries with an `act`
-- until the story of the campaign reaches it: the systems ask U.refusal before a leader starts. U.tried(player, key, n) is
-- told what a run reached, for the short mission of a new entry.
-- Assumed engine API (TFS 1.4): CreatureEvent login/advance/extendedopcode, Player storage. Lua 5.1 / LuaJIT and 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosUnlocksCore or not ChaosUnlocksCore.nextLocked then
	dofile("data/scripts/chaos/unlocks_core.lua")
end

local M = ChaosUnlocksCore
ChaosUnlocks = ChaosUnlocks or {}
local U = ChaosUnlocks

local function C()
	return M.cfg()
end

local OPCODE = (ChaosOpcodes and ChaosOpcodes.unlocks) or 115

local function key(name)
	local s = C().storage
	return s.base + s[name]
end

-- A mask of the character (O368: up to 50 entries). A storage holds 31 bits, so bits 1-30 live in `name` (unlocked,
-- seen) and bits 31-50 in `name .. "2"`; -1 = never stored. A number up to 2^50 is exact in LuaJIT and Lua 5.3.
local SPLIT = 2 ^ 30

function U.getMask(player, name)
	local lo = player:getStorageValue(key(name))
	if lo < 0 then
		return lo
	end
	local s = C().storage
	local hi = s[name .. "2"] and player:getStorageValue(s.base + s[name .. "2"]) or 0
	if hi < 0 then
		hi = 0
	end
	return lo + hi * SPLIT
end

function U.setMask(player, name, mask)
	mask = math.max(0, math.floor(tonumber(mask) or 0))
	local hi = math.floor(mask / SPLIT)
	player:setStorageValue(key(name), math.floor(mask - hi * SPLIT))
	local s = C().storage
	local k2 = s[name .. "2"] and s.base + s[name .. "2"]
	if k2 and (hi > 0 or player:getStorageValue(k2) > 0) then
		player:setStorageValue(k2, hi)
	end
end

function U.langOf(player)
	if ChaosFirstHour and ChaosFirstHour.langOf then
		return ChaosFirstHour.langOf(player)
	end
	local lang = Chaos.lang and Chaos.lang(player)
	return (lang == "pt" or lang == "pt-BR") and "pt" or "en"
end

local function isStaff(player)
	local ok, id = pcall(function() return player:getGroup():getId() end)
	return ok and type(id) == "number" and id >= (C().staffGroup or 4)
end

-- the whole menu: staff, or the module off
local function wholeMenu(player)
	return not C().enabled or isStaff(player)
end

-- ---------------------------------------------------------------- the acts (O1192)
local function campaign()
	local X = rawget(_G, "ChaosCampaign")
	return X and X.reachedAct and X.active and X.active() and X or nil
end

-- reached(actId) of a character, nil where the story holds nothing back: no campaign on this map, staff, a tester bot
local function reachedOf(player)
	local X = campaign()
	if not X or wholeMenu(player) or (Chaos.isTester and Chaos.isTester(player)) then
		return nil
	end
	return function(actId)
		local ok, yes = pcall(X.reachedAct, player, actId)
		return not ok or yes ~= false
	end
end

local function actNameOf(player)
	local X = campaign()
	return X and function(actId)
		local ok, name = pcall(X.actName, player, actId)
		return ok and name or nil
	end or nil
end

-- why the story still holds a system back from this character: a sentence in its language, or nil (the level of the
-- system itself is the system's own check)
function U.refusal(player, name)
	local i = C() and C().enabled and M.index(name)
	local e = i and C().entries[i]
	if not e or not e.act then
		return nil
	end
	local need = M.levelFor(i, U.getMask(player, "unlocked"), reachedOf(player))
	if need <= e.level or player:getLevel() >= need then
		return nil
	end
	local act = actNameOf(player)
	return Chaos.t(player, "%s opens when your story reaches %s, or at level %d.", M.title(e, U.langOf(player)),
		act and act(e.act) or e.act, need)
end

-- what a run reached (tower floors, Descent rooms, waves, a sealed rift): the short mission of the entry, paid once
function U.tried(player, name, value)
	if not C() or not C().enabled then
		return
	end
	local missions = M.missionDone(name, value, player:getStorageValue(key("missions")))
	if not missions then
		return
	end
	player:setStorageValue(key("missions"), missions) -- first: a failed gift is never given twice
	for _, r in ipairs(C().missionReward or {}) do
		Chaos.giveOrInbox(player, r[1], r[2])
	end
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "Mission complete: %s. You received crafting orbs.",
		M.title(C().entries[M.index(name)], U.langOf(player))))
end

-- the next entry of a character: {level, title = {en, pt}} or nil (goalboard.lua)
function U.nextEntry(player)
	local n = M.nextLocked(U.getMask(player, "unlocked"), player:getLevel(), reachedOf(player))
	return n and {level = n.level, title = C().entries[n.index].title} or nil
end

function U.sendState(player)
	local data = M.state(U.getMask(player, "unlocked"), U.getMask(player, "seen"), player:getLevel(),
		wholeMenu(player), reachedOf(player), actNameOf(player))
	return Chaos.send(player, OPCODE, "state", data)
end

-- unlock what is due at the character's level, one entry per run; the rest after the gap
U.pending = U.pending or {} -- player id -> true while the next announcement waits

function U.later(player)
	local pid = player:getId()
	if U.pending[pid] then
		return
	end
	U.pending[pid] = true
	local _, gapMs = M.pace()
	addEvent(function()
		U.pending[pid] = nil
		local p = Player(pid)
		if p and C() and C().enabled then
			pcall(U.run, p)
		end
	end, gapMs)
end

function U.run(player)
	-- O761: on a quiet first login the "New" callouts wait for their introduction (intros.lua); the menu state still goes
	if ChaosIntros and ChaosIntros.allowed and not ChaosIntros.allowed(player, "unlocks") then
		U.sendState(player)
		return
	end
	local mask = U.getMask(player, "unlocked")
	local perRun = M.pace()
	local lang = U.langOf(player)
	for n, i in ipairs(M.due(mask, player:getLevel(), reachedOf(player))) do
		if n > perRun then
			U.later(player)
			break
		end
		-- the bit first: a failed message is not repeated
		mask = M.set(mask, i)
		U.setMask(player, "unlocked", mask)
		Chaos.send(player, OPCODE, "new", M.announcement(i, lang))
	end
	U.sendState(player)
end

-- entries added to the config since the character's last login: the ones of levels it already passed are marked
-- unlocked and seen, silently; the rest come at their level
function U.sync(player)
	local c, level = C(), player:getLevel()
	local known = player:getStorageValue(key("known"))
	if known < 0 then
		known = 0
	end
	if known < #c.entries then
		local function levelOf(i) return c.entries[i].level end
		U.setMask(player, "unlocked", M.sync(U.getMask(player, "unlocked"), known, #c.entries, levelOf, level))
		U.setMask(player, "seen", M.sync(U.getMask(player, "seen"), known, #c.entries, levelOf, level))
		player:setStorageValue(key("known"), #c.entries)
	end
end

local login = CreatureEvent("ChaosUnlocksLogin")
function login.onLogin(player)
	if not C() or not C().enabled then
		return true
	end
	player:registerEvent("ChaosUnlocksAdvance")
	player:registerEvent("ChaosUnlocksExtended")
	if player:getStorageValue(key("unlocked")) < 0 then
		local unlocked, seen = M.firstMasks(player:getLevel())
		U.setMask(player, "unlocked", unlocked)
		U.setMask(player, "seen", seen)
		player:setStorageValue(key("known"), #C().entries)
	else
		U.sync(player)
		-- O1192: a character of before the acts keeps every entry of its level, silently
		if player:getStorageValue(key("kept")) < 1 then
			local mask = U.getMask(player, "unlocked")
			for i, e in ipairs(C().entries) do
				if e.act and e.level <= player:getLevel() then
					mask = M.set(mask, i)
				end
			end
			U.setMask(player, "unlocked", mask)
		end
	end
	player:setStorageValue(key("kept"), 1)
	local pid = player:getId()
	-- the client may not listen yet: it also asks with `hello` once its module is up
	addEvent(function()
		local p = Player(pid)
		if p then
			pcall(U.sendState, p)
		end
	end, C().stateDelayMs or 1500)
	-- what is due waits for the welcome and the first hint
	addEvent(function()
		local p = Player(pid)
		if p then
			pcall(U.run, p)
		end
	end, C().delayMs or 20000)
	return true
end
login:register()

local advance = CreatureEvent("ChaosUnlocksAdvance")
function advance.onAdvance(player, skill, oldLevel, newLevel)
	if skill == SKILL_LEVEL and newLevel ~= oldLevel and C() and C().enabled then
		pcall(U.run, player)
	end
	return true
end
advance:register()

local ext = CreatureEvent("ChaosUnlocksExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE or not C() or not C().enabled then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg then
		return
	end
	if msg.action == "hello" then
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "unlocks.hello", 1000) then
			return
		end
		pcall(U.sendState, player)
	elseif msg.action == "seen" then
		local data = type(msg.data) == "table" and msg.data or msg
		local i = type(data.key) == "string" and M.index(data.key) or nil
		local mask = U.getMask(player, "unlocked")
		if i and not M.has(mask, i) and M.levelFor(i, mask, reachedOf(player)) <= player:getLevel() then
			-- reached and opened from the menu before its "New" callout came (V34): no callout for it any more
			mask = M.set(mask, i)
			U.setMask(player, "unlocked", mask)
		end
		if i and M.has(mask, i) then
			U.setMask(player, "seen", M.set(U.getMask(player, "seen"), i))
		end
	end
end
ext:type("extendedopcode")
ext:register()
