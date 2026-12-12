-- War Drums: for 60 s the Berserker and the party within 4 sqm deal 3% more damage.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key war_drums.
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = WarriorLine.spec('war_drums')
	-- the timer the aura think of data/scripts/chaos/new_spells_effects.lua reads every second: the party round the caster is covered
	WarriorLine.timer(player, spec, spec.durationMs)
	WarriorLine.fx(player:getPosition(), spec, "aura_burst_red", CONST_ME_SOUND_RED)
	return true
end
