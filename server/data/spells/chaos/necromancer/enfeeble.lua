-- Enfeeble: Weakens one enemy: it deals 15% less damage for 10 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's debuff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key enfeeble), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('enfeeble', creature, variant)
end
