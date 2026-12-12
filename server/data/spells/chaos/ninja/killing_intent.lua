-- Killing Intent (buff): for 10 s your critical hits deal 25% more.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key killingintent in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; data/scripts/chaos/thief_combat.lua reads it on a critical hit.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'killingintent', CONST_ME_MORTAREA)
end
