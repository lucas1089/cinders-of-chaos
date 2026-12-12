-- Throne of Bones: Ultimate: a throne of bones rises and a ring of spikes in radius 3 erupts three times.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's A5); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key throne_of_bones), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('throne_of_bones', creature, variant)
end
