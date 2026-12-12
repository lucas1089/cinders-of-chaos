-- Curse of Frailty: Curses enemies in radius 2: they deal 10% less damage and move 20% slower for 8 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's debuff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key curse_of_frailty), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('curse_of_frailty', creature, variant)
end
