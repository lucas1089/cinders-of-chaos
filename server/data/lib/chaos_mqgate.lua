-- Main quest gates (O570, server/README.md "Deck of Cards (O570)", "Main quest (O551)"): a feature that opens when a character is past
-- a step of the main quest (the Deck of Cards opens with the step "deck", the Badge slot with the step "badge"). Reads the main quest's own storages
-- (mainquest_config.lua `storage`), so any Lua state can ask it: revscripts and NPC scripts. No event, no write.
--   ChaosMQGate.passed(player, stepKey)   true when the character is past the step: its quest is done, skipped or quiet (first
--        seen above level 500), or its current step is after the step. A character the quest has not seen yet (state -1) is not past.
--        O1038: on a campaign map the main quest rests and the acts carry the Oath: a character with campaign progress
--        (campaign_config.lua storage: an act bit, a quest step or the finished mark) is past the step once every act before the
--        act whose level band holds the step's level is done (quests.rewards rows: an act's top level) and its level reaches the step.
--   ChaosMQGate.title(stepKey, lang)      the title of the step in the language of the player ("pt-BR" or anything else = English)
-- Lua 5.1 / LuaJIT and 5.3.

ChaosMQGate = ChaosMQGate or {}
local G = ChaosMQGate

local cache
local ccache

local function campaignCfg()
	if ccache == nil then
		local ok, c = pcall(dofile, "data/scripts/chaos/campaign_config.lua")
		ccache = (ok and type(c) == "table" and c.storage and c.quests and c.quests.rewards) and c or false
	end
	return ccache or nil
end

local function cfg()
	if cache == nil then
		local ok, c = pcall(dofile, "data/scripts/chaos/mainquest_config.lua")
		cache = (ok and type(c) == "table") and c or false
	end
	return cache or nil
end

-- test hook: forget the cached config
function G.reset()
	cache = nil
	ccache = nil
end

-- the act (1 = prologue) whose band holds a level: the first reward row whose top level reaches it
function G.actOf(level)
	local cc = campaignCfg()
	local rows = cc and cc.quests.rewards or {}
	for a, row in ipairs(rows) do
		if level <= (row.level or 0) then
			return a
		end
	end
	return #rows + 1
end

-- nil when the character has no campaign progress, else whether it is past the step on the campaign (O1038)
function G.campaignPassed(player, step)
	local cc = campaignCfg()
	if not (cc and step) then
		return nil
	end
	local st = cc.storage
	local mask = tonumber(player:getStorageValue(st.base + st.acts)) or -1
	local cstep = tonumber(player:getStorageValue(st.base + st.step)) or -1
	local fin = tonumber(player:getStorageValue(st.base + st.finished)) or -1
	if mask <= 0 and cstep < 1 and fin < 1 then
		return nil
	end
	if fin >= 1 then
		return true
	end
	if player.getLevel and player:getLevel() < (step.level or 0) then
		return false
	end
	mask = math.max(0, mask)
	for a = 1, G.actOf(step.level or 0) - 1 do
		if math.floor(mask / 2 ^ (a - 1)) % 2 ~= 1 then
			return false
		end
	end
	return true
end

function G.indexOf(stepKey)
	local c = cfg()
	for i, s in ipairs(c and c.steps or {}) do
		if s.key == stepKey then
			return i
		end
	end
	return nil
end

function G.passed(player, stepKey)
	local c = cfg()
	local idx = G.indexOf(stepKey)
	if not (player and c and idx) then
		return false
	end
	local st = c.storage
	local state = tonumber(player:getStorageValue(st.base + st.state))
	if state == nil then
		return false
	end
	if state < 0 then
		local onCampaign = G.campaignPassed(player, c.steps[idx])
		if onCampaign ~= nil then
			return onCampaign
		end
	end
	if state == c.states.done or state == c.states.skipped or state == c.states.quiet then
		return true
	end
	if state == c.states.active then
		return (tonumber(player:getStorageValue(st.base + st.step)) or 0) > idx
	end
	return false
end

function G.title(stepKey, lang)
	local c = cfg()
	for _, s in ipairs(c and c.steps or {}) do
		if s.key == stepKey then
			return lang == "pt-BR" and s.title.pt or s.title.en
		end
	end
	return tostring(stepKey)
end

return G
