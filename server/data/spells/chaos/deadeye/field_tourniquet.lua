-- Field Tourniquet: stops your bleeding and heals you over 6 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua field_tourniquet; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HEALING.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('field_tourniquet', creature, variant)
end
