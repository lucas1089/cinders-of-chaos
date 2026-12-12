-- Corpse Feast: Consumes a corpse within 3 squares to heal 12% of your health, or 6% with no corpse.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's heal); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key corpse_feast), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('corpse_feast', creature, variant)
end
