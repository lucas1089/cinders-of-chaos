-- new_spells_necro.lua: the engine side of the Necromancer line's new spells that the spell scripts cannot do alone (O982 lot 5,
-- docs/NOVAS_MAGIAS.md 8). Rules: new_spells_necro_core.lua; numbers: new_spells_necromancer_config.lua.
--   Soul Harvest (the Lich's buff): while its timer is up every kill of the caster adds a stack (player storage
--   ChaosNewSpells.STORAGE.stacks, at most maxStacks); necro_lib.lua M.spellFactor reads the stacks on every spell hit.
-- The rest needs no event: Dark Pact and Soul Harvest are read by necro_lib.lua M.spellFactor, Graveyard Chill by M.hitBonus (the
-- minions' hits), Calcify by the minions' guard in necro_minions.lua.
if not ChaosNecro then
	dofile("data/scripts/chaos/necro_lib.lua")
end
if not ChaosNecroNewCore then
	dofile("data/scripts/chaos/new_spells_necro_core.lua")
end

local L = ChaosNecro
local K = ChaosNecroNewCore

local kill = CreatureEvent("ChaosNecroNewKill")
function kill.onKill(player, target)
	if not player:isPlayer() or not target or not target:isMonster() or target:getMaster() then
		return true
	end
	if L.hasNewSpell(player, "soul_harvest") then
		local key = ChaosNewSpells.STORAGE.stacks
		local now = math.max(0, player:getStorageValue(key))
		player:setStorageValue(key, K.harvestStack(now))
	end
	return true
end
kill:register()

local login = CreatureEvent("ChaosNecroNewLogin")
function login.onLogin(player)
	player:registerEvent("ChaosNecroNewKill")
	return true
end
login:register()
