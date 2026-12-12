-- Den Rest: heals you 8% and each of your wolves 15%.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua den_rest; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HEALING.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('den_rest', creature, variant)
end
