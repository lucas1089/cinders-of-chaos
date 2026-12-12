-- Eternal Winter of the Grave: Ultimate: a storm of ice and death strikes in radius 4 six times over 3 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's A5); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key eternal_winter), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('eternal_winter', creature, variant)
end
