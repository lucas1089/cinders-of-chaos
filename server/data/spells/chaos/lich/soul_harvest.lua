-- Soul Harvest: For 15 s every kill gives 2% more spell damage, up to 10 stacks.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's buff); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key soul_harvest), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('soul_harvest', creature, variant)
end
