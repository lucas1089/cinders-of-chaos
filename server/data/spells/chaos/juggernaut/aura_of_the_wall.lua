-- Aura of the Wall: for 60 s the Juggernaut and the party within 4 sqm take 6% less damage (one kind with the Templar's aura: the larger counts).
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key aura_of_the_wall.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('aura_of_the_wall')
	-- the timer the aura think of data/scripts/chaos/new_spells_effects.lua reads every second: the party round the caster is covered
	WarriorLine.timer(player, spec, spec.durationMs)
	WarriorLine.fx(player:getPosition(), spec, "aura_burst_gold", CONST_ME_MAGIC_RED)
	return true
end
