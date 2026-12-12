-- Arcane Resonance (vael aeth kin, O982 lot 3): aura: the party within 4 sqm regains 0.5% of its maximum mana every 2 s, 60 s.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.aura('arcane_resonance', creature)
end
