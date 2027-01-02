-- questguide.lua: the quest guide wisp (O890; rules questguide_core.lua, numbers questguide_config.lua; client game_questguide;
-- server/README.md "Quest guide wisp (O890)"). The client draws a small ember wisp that floats ahead of the character toward
-- the current quest target; this file tells it the target.
--
-- Channel: extended opcode ChaosOpcodes.questGuide = 123 (JSON {action, data}).
--   client -> server  hello {on} (game start) | set {on} (the option or the level rule changed)
--   server -> client  target {x, y, z, n, s} (the place, its name, the source "mainquest" | "quests") | target {} (none)
--                     sent after an `on` hello / set and then only when the target changed (looked at every cfg.checkMs)
-- Sources (cfg.order, first with a place wins): the open step of the campaign act quest or the act entry on the way (O974)
-- (ChaosCampaign.guideTarget, phase 2; nothing off a campaign map), the open main quest step's `where` (ChaosMainQuest.view, the place resolved by
-- ChaosMainQuest.resolveWhere: an NPC by its map mark, a hunt by its hunting mark), then the first quest goal of the map markers
-- (ChaosPoi.goalsOf, O410: tales, the spell quest). A picked map marker is the client's own (game_mapmarkers Ctrl+click) and
-- is never sent here. Nothing is stored. Staff get no target. Assumed engine API (TFS 1.4): CreatureEvent
-- login / logout / extendedopcode, GlobalEvent think, Player:getGroup. Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosQuestGuideCore or not ChaosQuestGuideCore.pick then
	dofile("data/scripts/chaos/questguide_core.lua")
end

local G = ChaosQuestGuideCore
local cfg = dofile("data/scripts/chaos/questguide_config.lua")
ChaosQuestGuide = ChaosQuestGuide or {}
local Q = ChaosQuestGuide
Q.cfg = cfg
Q.watch = Q.watch or {} -- creature id -> true while the client wants targets
Q.sent = Q.sent or {}   -- creature id -> signature of the target last sent

local OPCODE = ChaosOpcodes.questGuide or 123

local function staff(player)
	local g = player:getGroup()
	return g and g:getId() >= (cfg.staffGroup or 4)
end

local function langOf(player)
	if Chaos.lang then
		local ok, l = pcall(Chaos.lang, player)
		if ok and l then
			return l
		end
	end
	return "en"
end

-- the target of a character now (nil: none)
function Q.targetOf(player)
	if not cfg.enabled or staff(player) then
		return nil
	end
	local max = cfg.nameMax
	return G.pick(cfg.order, {
		caravan = function()
			local C = ChaosCaravan
			return C and C.guideTarget and G.clean(C.guideTarget(player), "caravan", max) or nil
		end,
		campaign = function()
			local C = ChaosCampaign
			if not C or not C.guideTarget then
				return nil
			end
			return G.clean(C.guideTarget(player), "campaign", max)
		end,
		mainquest = function()
			local W = ChaosMainQuest
			if not W or not W.view then
				return nil
			end
			local v, lang = W.view(player)
			local row = v and v.rows and v.rows[1]
			if row and W.resolveWhere then
				row.where = W.resolveWhere(player, row.where, lang or langOf(player))
			end
			return G.fromMainQuest(v, max)
		end,
		quests = function()
			local P = ChaosPoi
			if not P or not P.goalsOf then
				return nil
			end
			return G.fromGoals(P.goalsOf(player), max)
		end,
	})
end

function Q.send(player, force)
	local id = player:getId()
	if not Q.watch[id] then
		return false
	end
	local t = Q.targetOf(player)
	local sig = G.sig(t)
	if not force and Q.sent[id] == sig then
		return false
	end
	Q.sent[id] = sig
	Chaos.send(player, OPCODE, "target", G.payload(t))
	return true
end

if CreatureEvent then
	local login = CreatureEvent("ChaosQuestGuideLogin")
	function login.onLogin(player)
		player:registerEvent("ChaosQuestGuideExtended")
		player:registerEvent("ChaosQuestGuideLogout")
		return true
	end
	login:type("login")
	login:register()

	local logout = CreatureEvent("ChaosQuestGuideLogout")
	function logout.onLogout(player)
		local id = player:getId()
		Q.watch[id], Q.sent[id] = nil, nil
		return true
	end
	logout:type("logout")
	logout:register()

	local ext = CreatureEvent("ChaosQuestGuideExtended")
	function ext.onExtendedOpcode(player, opcode, buffer)
		if opcode ~= OPCODE then
			return
		end
		local on = G.parseSwitch(Chaos.decode(buffer))
		if on == nil then
			return
		end
		if ChaosRateLimit and not ChaosRateLimit.allow(player, "questguide", cfg.setMs or 1000) then
			return
		end
		local id = player:getId()
		if on then
			Q.watch[id] = true
			Q.send(player, true)
		else
			Q.watch[id], Q.sent[id] = nil, nil
		end
	end
	ext:type("extendedopcode")
	ext:register()
end

if GlobalEvent then
	local think = GlobalEvent("ChaosQuestGuideThink")
	function think.onThink(interval)
		for id in pairs(Q.watch) do
			local p = Player(id)
			if p then
				local ok, err = pcall(Q.send, p)
				if not ok then
					print("[Chaos quest guide] " .. tostring(err))
				end
			else
				Q.watch[id], Q.sent[id] = nil, nil
			end
		end
		return true
	end
	think:interval(cfg.checkMs or 2000)
	think:register()
end
