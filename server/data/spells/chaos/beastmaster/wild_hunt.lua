-- Wild Hunt: the ultimate: six spectral wolves run a line of 8 toward the target.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua wild_hunt; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_PHYSICALDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('wild_hunt', creature, variant)
end
