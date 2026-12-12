-- Dawnfall Barrage: the ultimate: 12 arrows of light fall on random squares within 3 of the target in 2 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua dawnfall_barrage; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HOLYDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('dawnfall_barrage', creature, variant)
end
