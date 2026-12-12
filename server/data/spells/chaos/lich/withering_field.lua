-- Withering Field: A withering field of 3x3 squares deals death damage for 4 s; damage over time spreads to a neighbour when its target dies.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's A3); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key withering_field), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('withering_field', creature, variant)
end
