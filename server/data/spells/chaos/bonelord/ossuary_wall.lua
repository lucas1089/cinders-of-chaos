-- Ossuary Wall: A line of bone spikes 5 squares wide bursts from the ground in front of you for physical damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Bone Lord's A2); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key ossuary_wall), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('ossuary_wall', creature, variant)
end
