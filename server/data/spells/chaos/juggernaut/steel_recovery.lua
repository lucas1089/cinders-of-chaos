-- Steel Recovery: heals 8% of the maximum health + 2% for each adjacent monster (5 at most) + level / 5 + magic level x 2.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key steel_recovery.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('steel_recovery')
	local n = math.min(spec.maxAdjacent, #ChaosSpell.enemiesAround(player, player:getPosition(), 1))
	WarriorLine.heal(player, WarriorLine.healAmount(player, spec, spec.healShare + spec.perAdjacent * n), CONST_ME_MAGIC_BLUE)
	WarriorLine.fx(player:getPosition(), spec, "healing_bloom", CONST_ME_MAGIC_BLUE)
	return true
end
