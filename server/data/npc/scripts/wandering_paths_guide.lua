-- The Pathwarden ("Guia das Sendas"): the guide of the Wandering Paths (O964; server/data/scripts/chaos/wandering_paths.lua,
-- wandering_paths_config.lua; server/README.md "Sendas Errantes (O964)"). Runs in the NPC's own Lua state: it only asks
-- the client to open the path window (extended opcode 100, action "open"); the client asks wandering_paths.lua for the
-- offer, and wandering_paths.lua checks everything again (the level, the reach of the guide, the party leader, the gold).
local keywordHandler = KeywordHandler:new()
local npcHandler = NpcHandler:new(keywordHandler)
NpcSystem.parseParameters(npcHandler)

function onCreatureAppear(cid)			npcHandler:onCreatureAppear(cid)			end
function onCreatureDisappear(cid)		npcHandler:onCreatureDisappear(cid)			end
if not ChaosNpcFocus then pcall(dofile, "data/lib/chaos_npc_focus.lua") end
function onCreatureSay(cid, type, msg)
	if not ChaosNpcFocus or ChaosNpcFocus.hears(cid, npcHandler, msg) then
		npcHandler:onCreatureSay(cid, type, ChaosI18n and ChaosI18n.npcWords and ChaosI18n.npcWords(msg) or msg)
	end
end
function onThink()				npcHandler:onThink()					end

if not ChaosI18n or not ChaosI18n.npcText then
	dofile("data/scripts/chaos/i18n_core.lua")
end
local cfg = dofile("data/scripts/chaos/wandering_paths_config.lua")
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"path", "senda", "caminho", "hunt", "trilha"}

local function creatureSayCallback(cid, type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	local player = Player(cid)
	if not player then
		return false
	end
	local text = msg:lower()
	for _, w in ipairs(WORDS) do
		if text:find(w, 1, true) then
			-- the paths switched off (wandering_paths_config.lua enabled = false): no window opens
			if cfg.enabled == false then
				npcHandler:say(t(cid, "The paths are closed for now. Come back another day."), cid)
				return true
			end
			if player:getLevel() < cfg.minLevel then
				npcHandler:say(t(cid, "Come back at level %d. The paths would eat you alive.", cfg.minLevel), cid)
				return true
			end
			pcall(function()
				player:sendExtendedOpcode(cfg.opcode, '{"action":"open","data":{}}')
			end)
			npcHandler:say(t(cid, "Here is where the hunts lead today. Pay, and I make the road harder and richer."), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
