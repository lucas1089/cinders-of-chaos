-- Quiver of Dawn: for 15 s each basic attack adds a holy spark of 12% of its hit.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua quiver_of_dawn; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('quiver_of_dawn', creature, variant)
end
