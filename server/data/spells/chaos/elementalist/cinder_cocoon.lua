-- Cinder Cocoon (reth pyr ghar, O982 lot 3): heal: a heal over 4 s and a shield of 5% of your maximum health for 6 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cinderCocoon(creature)
end
