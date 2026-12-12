-- Bone Cage: A rib cage holds one enemy for 2 s (a boss is slowed by 20% instead).
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's debuff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key bone_cage), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('bone_cage', creature, variant)
end
