-- Soot Rat: the chaser of the mini-event Soot Swarm (O1349). server/data/scripts/chaos/miniarena.lua walks it; here it only squeaks
-- back ("hi" and "bye" through the focus module, its lines from the XML, pt-BR through ChaosI18n.npcMessages).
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

if not ChaosI18n or not ChaosI18n.npcMessages then
	dofile("data/scripts/chaos/i18n_core.lua")
end
local WORDS = {"game", "jogo"}

local function creatureSayCallback(cid, type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	for _, w in ipairs(WORDS) do
		if msg:lower():find(w, 1, true) then
			npcHandler:say(ChaosI18n.npcText(cid, "One touch and you are out. Squeak!"), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
