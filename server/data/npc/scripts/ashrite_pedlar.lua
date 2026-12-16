-- Vesk the Ash Tinker: the pedlar of the Ashen Rite (O922; server/data/scripts/chaos/ashrite.lua, ashrite_config.lua;
-- server/README.md "Ashen Rite (O922)"). Runs in the NPC's own Lua state: it only asks the client to open the rite's
-- pedlar window (extended opcode 132, action "open"); the client asks ashrite.lua for the wares, and ashrite.lua checks
-- everything again (the rite's members only, the reach, the gold, one of each offer).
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
local cfg = dofile("data/scripts/chaos/ashrite_config.lua")
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"wares", "mercadoria", "trade", "troca", "buy", "comprar"}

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
			npcHandler:say(t(cid, "Quick now. The embers will not wait, and neither will I."), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
