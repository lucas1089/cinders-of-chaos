-- Pack Bond: aura: your party within 4 squares deals 2% more damage and your wolves 6% more for 60 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua pack_bond; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('pack_bond', creature, variant)
end
