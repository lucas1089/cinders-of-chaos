-- Execution Bolt: the ultimate: aim, silence, burst; twice the damage on a target below 30% of its health.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua execution_bolt; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_PHYSICALDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('execution_bolt', creature, variant)
end
