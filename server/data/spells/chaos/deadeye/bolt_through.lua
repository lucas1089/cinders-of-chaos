-- Bolt Through: a heavy bolt that pierces a line of 4 and marks its target.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua bolt_through; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_PHYSICALDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('bolt_through', creature, variant)
end
