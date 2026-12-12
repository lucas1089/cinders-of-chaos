-- Marrow Ward: Aura for 60 s: your party within 4 squares takes 4% less physical damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's aura); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key marrow_ward), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('marrow_ward', creature, variant)
end
