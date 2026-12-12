-- Calcify: For 15 s your minions have 25% more health and take 15% less damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's buff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key calcify), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('calcify', creature, variant)
end
