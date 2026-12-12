-- Mark Detonation: the Deadeye's marks on the target burst, 15% more damage for each one.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua mark_detonation; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_PHYSICALDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('mark_detonation', creature, variant)
end
