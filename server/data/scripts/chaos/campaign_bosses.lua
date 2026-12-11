-- The act bosses of the campaign (O966; campaign_bosses_config.lua, pure logic campaign_bosses_core.lua; server/README.md
-- "Act bosses of the campaign (O966)"). The campaign world spawns each in its zone's boss room (tools/world_campaign.py); the pace layer
-- skips bosses, so this file gives the boss H of the spell ranks (Chaos.scaleHealth, 1 while the ranks are off) at its zone's level,
-- once, at its first think. boss_mechanics.lua scales the maximum by a factor of its own at the same think: the two multiply whichever
-- runs first. Assumed engine API (TFS 1.4): EventCallback onSpawn, CreatureEvent onThink, Creature (getMaxHealth, getHealth,
-- setMaxHealth, setHealth, unregisterEvent, isMonster, getName, getMaster). Lua 5.1 / LuaJIT.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/campaign_bosses_core.lua")

Chaos.campaignBossesConfig = Chaos.campaignBossesConfig or dofile("data/scripts/chaos/campaign_bosses_config.lua")
local K = ChaosCampaignBossesCore

ChaosCampaignBosses = ChaosCampaignBosses or {}
local X = ChaosCampaignBosses

-- the boss's maximum health x H of its level, the health share kept; returns the new maximum or nil
function X.applyHealth(creature)
	local b = creature and creature:isMonster() and K.bossOf(Chaos.campaignBossesConfig, creature:getName()) or nil
	if not b then
		return nil
	end
	local max = creature:getMaxHealth()
	local want = Chaos.scaleHealth(max, b.level)
	local newMax, newHp = K.scaled(max, creature:getHealth(), want / math.max(1, max))
	if not newMax then
		return nil
	end
	creature:setMaxHealth(newMax)
	creature:setHealth(newHp)
	return newMax
end

local healthEv = CreatureEvent("ChaosCampaignBossHealth")
function healthEv.onThink(creature, interval)
	creature:unregisterEvent("ChaosCampaignBossHealth")
	X.applyHealth(creature)
	return true
end
healthEv:register()

local spawn = EventCallback
spawn.onSpawn = function(self, position, startup, artificial)
	if not self:getMaster() and K.bossOf(Chaos.campaignBossesConfig, self:getName()) then
		self:registerEvent("ChaosCampaignBossHealth")
	end
	return true
end
spawn:register()
