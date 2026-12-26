-- Scenes that play by themselves (O1151; server/README.md "Cutscenes (O1061)"): a scene of cutscene_config.lua with
-- `when = {on, of}` plays once a character at that moment: the first login, a level, a zone found, an act ended, an act
-- boss beaten. The campaign's moments come from its own functions (campaign.lua unlock, completeAct, onBossDeath) through
-- ChaosWrapChain. A scene waits whenWaitMs and tries again while the player fights or another scene plays, for at most
-- whenForMs. The rules of a start (seen, busy, fight) stay those of ChaosCutscene.play. Tests: tests/cutscene_when_test.lua.
-- Assumed engine API (TFS 1.4): CreatureEvent login / advance, addEvent, Player(id), Player:getLastLoginSaved, SKILL_LEVEL.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosCutsceneCore then
	dofile("data/scripts/chaos/cutscene_core.lua")
end
if not (ChaosWrapChain and ChaosWrapChain.wrap) then
	dofile("data/scripts/chaos/wrapchain_core.lua")
end
ChaosCutsceneWhen = ChaosCutsceneWhen or {}
local X = ChaosCutsceneWhen
local C = ChaosCutsceneCore

local function log(text)
	print("[cutscene when] " .. text)
end

-- tries until the scene plays, cannot play any more, or the time is up
local function try(pid, id, left)
	local player, S = Player(pid), rawget(_G, "ChaosCutscene")
	if not player or not S then
		return
	end
	local ok, why = S.play(player, id)
	local wait = S.config.whenWaitMs or 3000
	if not ok and (why == "busy" or why == "fight") and left > wait then
		addEvent(try, wait, pid, id, left - wait)
	end
end

-- the moment came for a player: its scenes line up
function X.moment(player, on, of, was)
	local S = rawget(_G, "ChaosCutscene")
	local cfg = S and S.config
	if not cfg or not cfg.enabled or not player or not player:isPlayer() then
		return 0
	end
	local n = 0
	for _, s in ipairs(C.at(cfg, on, of, was)) do
		n = n + 1
		addEvent(try, cfg.whenWaitMs or 3000, player:getId(), s.id, cfg.whenForMs or 180000)
	end
	return n
end

function X.hook()
	local G = rawget(_G, "ChaosCampaign")
	if not G or not G.unlock or not G.completeAct or not G.onBossDeath then
		return false
	end
	local W = ChaosWrapChain
	W.wrap(G, "unlock", "cutscene", function(res, player, zone)
		if res[1] then
			X.moment(player, "zone", zone.id)
		end
	end, log)
	W.wrap(G, "completeAct", "cutscene", function(_, player, act)
		X.moment(player, "act", act.id)
	end, log)
	W.wrap(G, "onBossDeath", "cutscene", function(res, creature)
		for _, player in ipairs(type(res[1]) == "table" and res[1] or {}) do
			X.moment(player, "boss", creature:getName())
		end
	end, log)
	return true
end
X.hook()

local login = CreatureEvent("ChaosCutsceneWhenLogin")
function login.onLogin(player)
	player:registerEvent("ChaosCutsceneWhenAdvance")
	if (tonumber(player:getLastLoginSaved()) or 0) <= 0 then
		X.moment(player, "login")
	end
	return true
end
login:type("login")
login:register()

local advance = CreatureEvent("ChaosCutsceneWhenAdvance")
function advance.onAdvance(player, skill, oldLevel, newLevel)
	if skill == SKILL_LEVEL and newLevel > oldLevel then
		X.moment(player, "level", newLevel, oldLevel)
	end
	return true
end
advance:type("advance")
advance:register()
