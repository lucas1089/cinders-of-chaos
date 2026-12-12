-- Grave Restoration: Heals you for 12% of your health and your shade for 20% of its health.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's heal); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key grave_restoration), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('grave_restoration', creature, variant)
end
