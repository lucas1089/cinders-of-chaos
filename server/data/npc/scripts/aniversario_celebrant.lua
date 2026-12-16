-- Celebrant Ilwen: the host of the Cinders Anniversary (O925; server/data/scripts/chaos/aniversario.lua,
-- aniversario_config.lua; server/README.md "Cinders Anniversary (O925)"). Runs in the NPC's own Lua state: it only asks
-- the client to open the anniversary window (extended opcode 148, action "open"); the client asks aniversario.lua for the
-- state, and aniversario.lua checks everything again (the window, the reach, the day, the tokens).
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
local cfg = dofile("data/scripts/chaos/aniversario_config.lua")
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"gift", "presente", "candle", "vela", "trade", "troca", "buy", "comprar"}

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
			npcHandler:say(t(cid, "Here, see what the candles hold for you today."), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
