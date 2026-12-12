-- Lucid Haven (vael spek ael, O982 lot 3): aura: the party within 4 sqm receives 6% more healing, 60 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.aura('lucid_haven', creature)
end
