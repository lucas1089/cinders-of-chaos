-- Overflow (vyr gal aeth, O982 lot 3): buff: your spells deal 12% more to every target after the first they hit, 10 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.buff('overflow', creature)
end
