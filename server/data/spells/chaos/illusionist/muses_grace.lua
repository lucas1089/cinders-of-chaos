-- Muse's Grace (vyr kin nir, O982 lot 3): buff: you and the party within 4 sqm deal 4% more damage, 12 s (Inspiring Illusion's bonus is the larger).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.buff('muses_grace', creature)
end
