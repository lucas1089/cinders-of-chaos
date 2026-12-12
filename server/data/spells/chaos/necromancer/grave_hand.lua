-- Grave Hand: A grave hand rises under the target a moment later, deals death damage and holds it for 1 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's A1); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key grave_hand), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('grave_hand', creature, variant)
end
