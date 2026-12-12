-- Feral Fury: your wolves deal 20% more damage and run 20% faster for 12 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua feral_fury; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('feral_fury', creature, variant)
end
