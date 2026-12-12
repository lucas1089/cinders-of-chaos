-- Legion March: Your skeletons march a line of 6 squares to the target, dealing death damage on the way.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's A4); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key legion_march), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('legion_march', creature, variant)
end
