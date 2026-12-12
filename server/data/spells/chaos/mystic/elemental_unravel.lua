-- Elemental Unravel (hesh aeth frak, O982 lot 3): debuff: the monsters within 2 sqm of your target lose 8 points of resistance, 8 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.debuff('elemental_unravel', creature)
end
