-- The quest chests of a generated world (O860, server/tools/world_gen.py; server/README.md "World generator phase 2
-- (O860)"). world_gen.py writes this file to <out>/scripts/chaos_world/<world id>_quests.lua with the QUESTS line below
-- filled in (one row per continent). A revscript: one Action per row on the row's action id (block 47100-47109, one per
-- continent), and one player storage per row (block 7103200-7103209, server/README.md "Storage keys"). Each chest gives
-- its reward once per character. Lua 5.1 / LuaJIT and 5.3; ChaosWorldQuest.claim is tested on a mocked player
-- (tests/world_quest_test.lua).
local QUESTS = {} -- @QUESTS@

ChaosWorldQuest = ChaosWorldQuest or {}
local Q = ChaosWorldQuest
Q.ACTION_BLOCK = {47100, 47109}
Q.STORAGE_BLOCK = {7103200, 7103209}

local TEXT = {
	empty = {en = "The chest is empty.", pt = "O baú está vazio."},
	heavy = {en = "The reward is too heavy for you.", pt = "A recompensa é pesada demais para você."},
	found = {en = "You found a reward.", pt = "Você encontrou uma recompensa."}
}

local function lang(player)
	local ok, v = pcall(function()
		return player:getStorageValue(7101830)
	end)
	return (ok and v == 1) and "pt" or "en"
end

-- give the row's reward to the player once: "empty" (already taken), "heavy" (no capacity) or "ok"
function Q.claim(player, q)
	if player:getStorageValue(q.storage) > 0 then
		return "empty"
	end
	local weight = 0
	for _, it in ipairs(q.items or {}) do
		weight = weight + ItemType(it.id):getWeight(it.count)
	end
	if weight > player:getFreeCapacity() then
		return "heavy"
	end
	for _, it in ipairs(q.items or {}) do
		player:addItem(it.id, it.count)
	end
	if (q.gold or 0) > 0 then
		player:addMoney(q.gold)
	end
	if (q.experience or 0) > 0 then
		player:addExperience(q.experience, true)
	end
	player:setStorageValue(q.storage, 1)
	return "ok"
end

-- the text the player reads after a claim
function Q.text(q, code, lng)
	if code == "ok" then
		local m = q.message and (q.message[lng] or q.message.en)
		return (m and m ~= "") and m or TEXT.found[lng] or TEXT.found.en
	end
	return (TEXT[code] or TEXT.empty)[lng] or TEXT.empty.en
end

if not (Action and MESSAGE_INFO_DESCR) then
	return
end

for aid, q in pairs(QUESTS) do
	local action = Action()
	function action.onUse(player, item, fromPosition, target, toPosition, isHotkey)
		local code = Q.claim(player, q)
		player:sendTextMessage(MESSAGE_INFO_DESCR, Q.text(q, code, lang(player)))
		return true
	end
	action:aid(aid)
	action:register()
end
