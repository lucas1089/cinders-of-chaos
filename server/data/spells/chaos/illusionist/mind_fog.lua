-- Mind Fog (hesh mynd nebh, O982 lot 3): debuff: the monsters within 2 sqm of your target deal 12% less damage, 6 s; a common monster lets go of its target for 2 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.debuff('mind_fog', creature)
end
