-- King Momo: the confete exchange of the Ember Carnival (O923; server/data/scripts/chaos/carnaval.lua, carnaval_config.lua;
-- server/README.md "Ember Carnival (O923)"). Runs in the NPC's own Lua state: it only asks the client to open the
-- carnival window (extended opcode 134, action "open"); the client asks carnaval.lua for the state, and carnaval.lua
-- checks every trade again (open, the reach of King Momo, the confete, an owned cosmetic).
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
local cfg = dofile("data/scripts/chaos/carnaval_config.lua")
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"trade", "troco", "troca", "confete", "wares", "mercadoria", "buy", "comprar"}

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
			npcHandler:say(t(cid, "Look at my wares, reveler. Bring confete!"), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
