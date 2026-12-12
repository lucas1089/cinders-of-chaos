-- Plague Pit: Opens a plague pit under the target that pulses death damage in radius 1 for 4 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's A3); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key plague_pit), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('plague_pit', creature, variant)
end
