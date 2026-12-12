-- Expose Weakness: the target's resistances drop 10 points against every element for 10 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua expose_weakness; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('expose_weakness', creature, variant)
end
