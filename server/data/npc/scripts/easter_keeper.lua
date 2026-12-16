-- Ovidia the Egg Keeper: the exchange of Ember Easter (O924; server/data/scripts/chaos/easter_event.lua, easter_event_config.lua;
-- server/README.md "Ember Easter (O924)"). Runs in the NPC's own Lua state: it only asks the client to open the Easter window
-- (extended opcode 143, action "open"); the client asks easter_event.lua for the state, and easter_event.lua checks every
-- trade again (the event open, Ovidia in reach, the eggs, a cosmetic not owned yet).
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
local cfg = dofile("data/scripts/chaos/easter_event_config.lua")
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"eggs", "ovos", "trade", "troca", "gift", "presente", "easter", "pascoa", "páscoa"}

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
			pcall(function()
				player:sendExtendedOpcode(cfg.opcode, '{"action":"open","data":{}}')
			end)
			npcHandler:say(t(cid, "Eggs from the hunts, eggs from the temples, all welcome. Look what the old fire gives back."), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
