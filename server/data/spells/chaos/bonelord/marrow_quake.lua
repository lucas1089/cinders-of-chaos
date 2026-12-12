-- Marrow Quake: The ground cracks in radius 2 around your golem, or around you with no golem, for physical damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's A3); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key marrow_quake), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('marrow_quake', creature, variant)
end
