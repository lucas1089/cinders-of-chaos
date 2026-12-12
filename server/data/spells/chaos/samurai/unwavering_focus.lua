-- Unwavering Focus (buff): for 12 s you parry 15% of the attacks that reach you (a parried hit deals nothing).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key unwaveringfocus in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; data/scripts/chaos/thief_combat.lua rolls the parry.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'unwaveringfocus', CONST_ME_BLOCKHIT)
end
