-- Hawk Dive: a spirit hawk dives at the target and jumps on 3 more times.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua hawk_dive; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_EARTHDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('hawk_dive', creature, variant)
end
