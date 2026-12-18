-- Ember Reveler: a dancer of the Ember Carnival's parade (O923; server/data/scripts/chaos/carnaval.lua walks it; server/README.md
-- "Ember Carnival (O923)"). It greets ("hi" and "bye" through the focus module, its lines from the XML, pt-BR through
-- ChaosI18n.npcMessages) and tells about the parade.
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
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local WORDS = {"parade", "desfile", "gift", "presente"}

local function creatureSayCallback(cid, type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	local text = msg:lower()
	for _, w in ipairs(WORDS) do
		if text:find(w, 1, true) then
			npcHandler:say(t(cid, "Walk with us round the temple, close to the front, and stay to the last step: the gift waits at the end."), cid)
			return true
		end
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
