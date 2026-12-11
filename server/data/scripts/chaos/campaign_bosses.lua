-- The act bosses of the campaign (O966; campaign_bosses_config.lua, pure logic campaign_bosses_core.lua; server/README.md
-- "Act bosses of the campaign (O966)"). The campaign world spawns each in its zone's boss room (tools/world_campaign.py); the pace layer
-- skips bosses, so this file gives the boss H of the spell ranks (Chaos.scaleHealth, 1 while the ranks are off) at its zone's level,
-- once, at its first think. boss_mechanics.lua scales the maximum by a factor of its own at the same think: the two multiply whichever
-- runs first. Assumed engine API (TFS 1.4): EventCallback onSpawn, CreatureEvent onThink, Creature (getMaxHealth, getHealth,
-- setMaxHealth, setHealth, unregisterEvent, isMonster, getName, getMaster, getOutfit, setOutfit with lookShader). Lua 5.1 / LuaJIT.
-- O981: the effect layers. At the same first think the boss gets the outfit shader of its accent (data/lib/chaos_campaign_boss_fx.lua,
-- generated; client game_chaosshaders draws it), and boss_mechanics.lua calls X.onPhase when the fight enters a phase: a phase that
-- turns the accent (Caelith) swaps the shader. Only from config.lua chaosClientPair 120 on (the bosses' outfits of pair 120).

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
dofile("data/scripts/chaos/campaign_bosses_core.lua")

Chaos.campaignBossesConfig = Chaos.campaignBossesConfig or dofile("data/scripts/chaos/campaign_bosses_config.lua")
local K = ChaosCampaignBossesCore
local okFx, fxTable = pcall(dofile, "data/lib/chaos_campaign_boss_fx.lua")
local FX = okFx and fxTable or nil
local function recordedPair()
	local f = io.open("config.lua", "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	return K.parsePair(text)
end

ChaosCampaignBosses = ChaosCampaignBosses or {}
local X = ChaosCampaignBosses
X.pair = recordedPair() -- the client pair of config.lua, read once at load (tests set it)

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

-- O981: the outfit shader of the boss in fight phase `phase` (its effect layer); returns the shader id set, or nil
function X.applyLayer(creature, phase)
	if not creature or not creature:isMonster() then
		return nil
	end
	local id = K.shaderFor(FX, creature:getName(), phase or 1, X.pair)
	if not id then
		return nil
	end
	local outfit = creature:getOutfit()
	if outfit.lookShader == id then
		return id
	end
	outfit.lookShader = id
	local ok = pcall(function() creature:setOutfit(outfit) end)
	return ok and id or nil
end

-- boss_mechanics.lua: the fight of `boss` entered phase `phase`
function X.onPhase(boss, phase)
	return X.applyLayer(boss, phase)
end

local healthEv = CreatureEvent("ChaosCampaignBossHealth")
function healthEv.onThink(creature, interval)
	creature:unregisterEvent("ChaosCampaignBossHealth")
	X.applyHealth(creature)
	X.applyLayer(creature, 1)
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
