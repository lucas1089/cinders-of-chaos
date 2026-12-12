-- Arcane Surge (vyr aeth, O982 lot 3): buff: your spells cost 20% less mana and deal 5% more damage, 12 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.buff('arcane_surge', creature)
end
