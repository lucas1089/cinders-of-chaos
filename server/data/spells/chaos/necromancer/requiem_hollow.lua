-- Requiem of the Hollow: Ultimate: three waves of death damage in radius 4, 8% stronger for each corpse nearby (up to 5).
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's A5); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key requiem_hollow), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('requiem_hollow', creature, variant)
end
