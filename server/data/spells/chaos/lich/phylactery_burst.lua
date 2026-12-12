-- Phylactery Burst: Marks the target for 1.5 s, then it bursts for death damage in radius 2.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's A4); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key phylactery_burst), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('phylactery_burst', creature, variant)
end
