-- Code of the Blade (aura): for 60 s you and your party within 4 tiles take 4% less damage (the kind of the tank auras: the strongest counts).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key codeoftheblade in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; new_spells_effects.lua covers the party and applies it (kind damageTaken).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'codeoftheblade', CONST_ME_MAGIC_BLUE)
end
