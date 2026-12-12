-- Sunlit Salve: a sunbeam heals you and your allies within 1 square a little.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua sunlit_salve; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HEALING.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('sunlit_salve', creature, variant)
end
