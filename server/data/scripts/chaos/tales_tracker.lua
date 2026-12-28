-- The tales in the quest tracker (engine side; rules in tales_tracker_core.lua, client game_goals, extended opcode
-- ChaosOpcodes.goals = 178, the Next Goals channel; no new opcode). Sends  tales {rows = [{key, title, hint, progress,
-- target, state, where?}]}  (rows = [] hides the section) when the client asks for the tracker and whenever what it shows
-- changes: a sweep every 3 s compares a signature per online character, as spellquest_tracker.lua does. A client that does
-- not know the action ignores it. server/README.md "Side quests in the quest tracker".

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosTalesTrackerCore then
	dofile("data/scripts/chaos/tales_tracker_core.lua")
end

ChaosTalesTracker = ChaosTalesTracker or {}
local A = ChaosTalesTracker
local K = ChaosTalesTrackerCore
local M = ChaosTalesCore
local OPCODE = ChaosOpcodes.goals
local SWEEP_MS = 3000

A.sent = A.sent or {} -- player id -> the signature the client has

-- the tales' own language (the one the character reads them in), else the client's
local function langOf(player)
	if ChaosTales and ChaosTales.langOf then
		return ChaosTales.langOf(player)
	end
	return Chaos.lang and Chaos.lang(player) or "en"
end

-- sends the rows when they differ from what the client has
function A.refresh(player)
	local pid, lang = player:getId(), langOf(player)
	local rows = K.rows(function(t) return player:getStorageValue(M.stateKey(t)) end,
		function(t) return player:getStorageValue(M.countKey(t)) end, player:getLevel(), lang)
	local sig = #rows == 0 and "hidden" or K.sig(rows, lang)
	if A.sent[pid] == sig then
		return false
	end
	local first = A.sent[pid] == nil
	A.sent[pid] = sig
	if #rows == 0 and first then
		return false -- never shown: the client's section is hidden already
	end
	Chaos.send(player, OPCODE, "tales", {rows = rows})
	return true
end

local login = CreatureEvent("ChaosTalesTrackerLogin")
function login.onLogin(player)
	A.sent[player:getId()] = nil
	player:registerEvent("ChaosTalesTrackerLogout")
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosTalesTrackerLogout")
function logout.onLogout(player)
	A.sent[player:getId()] = nil
	return true
end
logout:type("logout")
logout:register()

local think = GlobalEvent("ChaosTalesTrackerThink")
function think.onThink(interval)
	for _, player in ipairs(Game.getPlayers()) do
		local ok, err = pcall(A.refresh, player)
		if not ok then
			print("[Chaos tales tracker] " .. tostring(err))
		end
	end
	return true
end
think:interval(SWEEP_MS)
think:register()
