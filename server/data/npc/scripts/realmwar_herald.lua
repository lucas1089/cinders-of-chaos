-- Herald of the Frontier: the side NPC of the Realm War (O864; server/data/scripts/chaos/realmwar.lua, realmwar_config.lua;
-- server/README.md "Realm War (O864)"). Runs in the NPC's own Lua state: it only opens the war window (extended opcode 158,
-- action "npc"); the side is chosen there and realmwar.lua checks everything again (level, account, tokens). Opens nothing
-- while the war is off (realmwar_config.lua enabled = false; the NPC is not placed then either).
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
local cfg = dofile("data/scripts/chaos/realmwar_config.lua")
for en, pt in pairs(cfg.ptBR or {}) do
	local t = ChaosI18n.strings["pt-BR"]
	if t and t[en] == nil then
		t[en] = pt
	end
end
local function t(cid, key, ...)
	return ChaosI18n.npcText(cid, key, ...)
end

local function has(text, ...)
	for _, w in ipairs({...}) do
		if text:find(w, 1, true) then
			return true
		end
	end
	return false
end

local function creatureSayCallback(cid, type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	local player = Player(cid)
	if not player then
		return false
	end
	local text = msg:lower()
	if has(text, "war", "guerra", "side", "lado", "heaven", "hell", "sky", "céu", "ceu", "inferno", "frontier", "fronteira") then
		if not cfg.enabled then
			-- off: the Herald is not placed; if a staff member makes one, it opens nothing
			npcHandler:say(t(cid, "The Frontier is quiet for now."), cid)
			return true
		end
		if player:getLevel() < cfg.minLevel then
			npcHandler:say(t(cid, "The Realm War opens at level %d.", cfg.minLevel), cid)
			return true
		end
		pcall(function()
			player:sendExtendedOpcode(cfg.opcode, '{"action":"npc","data":{}}')
		end)
		npcHandler:say(t(cid, "Every hunt, every rift, every fallen boss counts for your side. Choose it in the war window."), cid)
		return true
	end
	return false
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
ChaosI18n.npcMessages(npcHandler)
npcHandler:addModule(FocusModule:new())
