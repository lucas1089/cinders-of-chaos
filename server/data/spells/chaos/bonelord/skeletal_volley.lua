-- Skeletal Volley: Each of your skeletons throws a bone at the target for physical damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's A1); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key skeletal_volley), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('skeletal_volley', creature, variant)
end
