-- Split Arrow: a golden arrow that splits in two behind the target (a short cone, half the hit each).
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua split_arrow; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_PHYSICALDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('split_arrow', creature, variant)
end
