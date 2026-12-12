-- Unbreakable Siege: a wall of light round the Juggernaut, radius 3, 2, then 1; up to 40% more by the damage taken in the last 10 s. The ultimate of the Juggernaut.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key unbreakable_siege; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

-- the damage taken over the last 10 s (per mille of the maximum health) is written by data/scripts/chaos/new_spells_warrior.lua
WarriorLine.pre.unbreakable_siege = function(player, target, spec)
	local base = ChaosNewSpells.STORAGE.base
	local at = player:getStorageValue(base + 4)
	if at <= 0 or os.time() - at > spec.absorbWindowS then
		return 1
	end
	local share = math.max(0, player:getStorageValue(base + 3)) / 1000
	return 1 + spec.absorbBonus * math.min(1, share / spec.absorbFull)
end

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('unbreakable_siege', creature, variant)
end
