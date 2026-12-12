-- Bone Mending: Heals you for 8% of your health and each of your minions for 20% of its health.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's heal); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key bone_mending), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('bone_mending', creature, variant)
end
