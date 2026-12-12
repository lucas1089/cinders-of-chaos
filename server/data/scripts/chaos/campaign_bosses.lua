-- The act bosses of the campaign (O966; campaign_bosses_config.lua, pure logic campaign_bosses_core.lua; server/README.md
-- "Act bosses of the campaign (O966)"). The campaign world spawns each in its zone's boss room (tools/world_campaign.py); the pace layer
-- skips bosses, so this file gives the boss H of the spell ranks (Chaos.scaleHealth, 1 while the ranks are off) at its zone's level,
-- once, at its first think. boss_mechanics.lua scales the maximum by a factor of its own at the same think: the two multiply whichever
-- runs first. Assumed engine API (TFS 1.4): EventCallback onSpawn, CreatureEvent onThink, Creature (getMaxHealth, getHealth,
-- setMaxHealth, setHealth, unregisterEvent, isMonster, getName, getMaster, getOutfit, setOutfit with lookShader). Lua 5.1 / LuaJIT.
-- O981: the effect layers. At the same first think the boss gets the outfit shader of its accent (data/lib/chaos_campaign_boss_fx.lua,
-- generated; client game_chaosshaders draws it), and boss_mechanics.lua calls X.onPhase when the fight enters a phase: a phase that
-- turns the accent (Caelith) swaps the shader. Only from config.lua chaosClientPair 120 on (the bosses' outfits of pair 120).
-- O981 b: every layer set is noted (X.layers, a console line) for the tester bots' boss_copy_walk.
-- O989: the act bosses are a source of the hit cap (ChaosHitCap "campaign", campaign_bosses_config.lua hitCap).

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
	if ok then
		X.noteLayer(creature, phase or 1, id)
	end
	return ok and id or nil
end

-- O981 b: the layers set on each act boss, in order ({phase, id}), and one console line each, so a tester bot (testers_boss.lua probe)
-- and the log show the swap of every phase even when the bot looked between two of them. A few lines a fight; the table forgets a
-- boss that is gone when it holds more than 32.
X.layers = X.layers or {}
function X.noteLayer(creature, phase, id)
	local cid = creature:getId()
	local list = X.layers[cid]
	if not list then
		local n = 0
		for k in pairs(X.layers) do
			n = n + 1
			if n > 32 and not Monster(k) then
				X.layers[k] = nil
			end
		end
		list = {}
		X.layers[cid] = list
	end
	list[#list + 1] = {phase = phase, id = id}
	print(string.format("[Chaos campaign bosses] %s: phase %d, outfit shader %d", creature:getName(), phase, id))
end

-- the shader ids of the boss's phases ({33, 34, 35}), nil when it is no act boss or the pair is under the layers' pair
function X.phaseShaders(name)
	return K.phaseShaders(FX, name, X.pair)
end

-- boss_mechanics.lua: the fight of `boss` entered phase `phase`
function X.onPhase(boss, phase)
	return X.applyLayer(boss, phase)
end

-- ======================================================================== hit cap (O989)
-- One hit of an act boss on a player takes at most campaign_bosses_config.lua hitCap.share (its fight's marked attacks: .telegraph) x the
-- player's pool. The cut, the pool, the mana shield bookkeeping and the events are the rift guardian's (hitcap_core.lua, rift.lua
-- ChaosRiftHitCapHealth / Mana, RF.capLast, O478); hunt_hitcap.lua puts those events last on every character at the login. This file is a
-- source of ChaosHitCap, as pinnacle.lua (O690). Live run O981 c: Caelith hit a level 500 Mystic for 57% of its health.
if not ChaosHitCap then
	dofile("data/scripts/chaos/hitcap_core.lua")
end
function X.capShare(attacker, victim)
	if not attacker or not victim or not victim.isPlayer or not attacker.isMonster then
		return nil
	end
	local facts = {victimPlayer = victim:isPlayer() == true, attackerMonster = attacker:isMonster() == true}
	if not facts.victimPlayer or not facts.attackerMonster then
		return nil
	end
	facts.attackerMaster = attacker.getMaster and attacker:getMaster() and true or false
	facts.name = attacker:getName()
	facts.scripted = ChaosBossMech and ChaosBossMech.scriptedHit and ChaosBossMech.scriptedHit(attacker) or false
	return K.capShare(Chaos.campaignBossesConfig, facts)
end
ChaosHitCap.setSource("campaign", X.capShare)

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
