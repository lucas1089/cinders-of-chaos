-- Bone Chain: A spinning bone jumps through up to 3 enemies, dealing physical damage to each.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's A2); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key bone_chain), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('bone_chain', creature, variant)
end
