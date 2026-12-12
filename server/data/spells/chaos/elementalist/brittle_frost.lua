-- Brittle Frost (hesh hyr frak, O982 lot 3): debuff: the monsters within 2 sqm of your target are slowed 40%, 6 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.debuff('brittle_frost', creature)
end
