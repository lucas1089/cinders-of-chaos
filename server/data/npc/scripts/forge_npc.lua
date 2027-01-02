-- Shared dialogue of the NPCs made in the Forge (O1082). Each NPC's own script sets FORGE_NPC (its key in
-- data/scripts/chaos/forge_npcs_config.lua) and runs this file, in that NPC's own Lua state. What a line means, what it costs and what
-- it does: forge_npcs_core.lua. The shop, if any, is the XML's (module_shop). server/README.md "Forge NPCs (O1082)".
local keywordHandler = KeywordHandler:new()
local npcHandler = NpcHandler:new(keywordHandler)
NpcSystem.parseParameters(npcHandler)

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not ChaosI18n or not ChaosI18n.npcText then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/forge_npcs_core.lua")
local K = ChaosForgeNpcsCore
local npc = K.byKey(dofile("data/scripts/chaos/forge_npcs_config.lua"), FORGE_NPC)
local at = {} -- player id -> where in the conversation

function onCreatureAppear(cid)			npcHandler:onCreatureAppear(cid)			end
function onCreatureDisappear(cid)		at[cid] = nil npcHandler:onCreatureDisappear(cid)	end
-- only the nearest NPC answers a greeting (data/lib/chaos_npc_focus.lua)
if not ChaosNpcFocus then pcall(dofile, "data/lib/chaos_npc_focus.lua") end
function onCreatureSay(cid, type, msg)
	if not ChaosNpcFocus or ChaosNpcFocus.hears(cid, npcHandler, msg) then
		raw = msg -- the tree hears the player's own words, the library the English ones ({troca} opens the shop)
		npcHandler:onCreatureSay(cid, type, ChaosI18n.npcWords and ChaosI18n.npcWords(msg) or msg)
		raw = nil
	end
end
function onThink()				npcHandler:onThink()					end

local function say(cid, player, text)
	npcHandler:say((ChaosI18n.npcText(cid, text):gsub("|PLAYERNAME|", function() return player:getName() end)), cid)
end

local ACT = {}

function ACT.travel(player, d)
	local to = Position(d.x, d.y, d.z)
	local from = player:getPosition()
	if not player:teleportTo(to) then
		return false
	end
	from:sendMagicEffect(CONST_ME_POFF)
	to:sendMagicEffect(CONST_ME_TELEPORT)
	return true
end

function ACT.heal(player)
	Chaos.heal(player, player:getMaxHealth())
	return true
end

function ACT.give(player, d)
	for _, it in ipairs(d.items) do
		player:addItem(it[1], it[2])
	end
	return true
end

function ACT.window(player, d)
	local service = dofile("data/scripts/chaos/service_npcs_config.lua").npcs[d.window]
	local w = service and service.window
	if not w or not ChaosOpcodes[w.opcode] then
		return false
	end
	player:sendExtendedOpcode(ChaosOpcodes[w.opcode], w.json)
	return true
end

-- takes the cost of an answer; every part is there (K.lacks asked first). Only stackable items: a rolled piece is never taken. What was
-- taken goes back when a later part fails
local function pay(player, node)
	for _, it in ipairs(node.items or {}) do
		if not ItemType(it[1]):isStackable() then
			return false
		end
	end
	local taken = {}
	local function back()
		for _, it in ipairs(taken) do
			player:addItem(it[1], it[2])
		end
		return false
	end
	for _, it in ipairs(node.items or {}) do
		if not player:removeItem(it[1], it[2]) then
			return back()
		end
		taken[#taken + 1] = it
	end
	if node.gold and not Chaos.pay(player, node.gold, nil, "npc") then
		return back()
	end
	return true
end

-- true when the tree answered the line
local function creatureSayCallback(cid, _type, msg)
	if not npcHandler:isFocused(cid) then
		return false
	end
	local player = Player(cid)
	if not player or not npc then
		return false
	end
	local node, path
	if raw then
		node, path = K.hear(npc, at[cid] or {}, raw)
	end
	if not node then
		node, path = K.hear(npc, at[cid] or {}, msg)
	end
	if not node then
		return false
	end
	local why = K.lacks(node, {level = player:getLevel(), gold = Chaos.totalMoney(player), items = function(id) return player:getItemCount(id) end})
	if why then
		say(cid, player, node.refuse)
		return true
	end
	local d = node.does
	if d and d.act == "travel" and (player:isPzLocked() or player:hasCondition(CONDITION_INFIGHT)) then
		say(cid, player, "Not while you are in a fight.")
		return true
	end
	if d and d.act == "travel" then -- O1353: a caravan cargo goes on foot
		if not ChaosCaravan then
			dofile("data/lib/chaos_caravan.lua")
		end
		local cargo = ChaosCaravan.block(player)
		if cargo then
			say(cid, player, cargo)
			return true
		end
	end
	if not pay(player, node) then
		say(cid, player, node.refuse or "That cannot be done now.")
		return true
	end
	at[cid] = path
	say(cid, player, node.say)
	if d then
		ACT[d.act](player, d)
	end
	return true
end

npcHandler:setCallback(CALLBACK_MESSAGE_DEFAULT, creatureSayCallback)
npcHandler:setCallback(CALLBACK_GREET, function(cid)
	at[cid] = nil
	return true
end)
ChaosI18n.npcMessages(npcHandler) -- the XML's greet / farewell / walk away lines in the player's language
npcHandler:addModule(FocusModule:new())
