-- Dark Pact: Pay 10% of your health: your spells deal 10% more damage for 15 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Necromancer's buff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key dark_pact), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('dark_pact', creature, variant)
end
