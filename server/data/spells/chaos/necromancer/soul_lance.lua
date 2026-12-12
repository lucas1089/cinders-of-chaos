-- Soul Lance: A beam of screaming souls deals death damage along a line of 6 squares.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's A4); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key soul_lance), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('soul_lance', creature, variant)
end
