-- Graveyard Chill: Aura for 60 s: your minions deal 6% more damage and your party within 4 squares deals 3% more death damage.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's aura); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key graveyard_chill), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('graveyard_chill', creature, variant)
end
