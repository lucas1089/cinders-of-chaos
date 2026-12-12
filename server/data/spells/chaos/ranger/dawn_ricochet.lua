-- Dawn Ricochet: a sunray that jumps through 3 targets, a golden glint on each.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua dawn_ricochet; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HOLYDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('dawn_ricochet', creature, variant)
end
