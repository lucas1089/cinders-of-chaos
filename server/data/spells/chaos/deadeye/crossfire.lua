-- Crossfire: two electric bolts come in from the flanks and burst in a cross of radius 1 on the target.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua crossfire; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_ENERGYDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('crossfire', creature, variant)
end
