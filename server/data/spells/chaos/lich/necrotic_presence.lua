-- Necrotic Presence: Aura for 60 s: your party within 4 squares deals 5% more damage over time.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's aura); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key necrotic_presence), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('necrotic_presence', creature, variant)
end
