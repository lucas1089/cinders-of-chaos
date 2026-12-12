-- Quickhand (buff): for 12 s your attack speed is 15% higher (your weapon hits deal 15% more).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key quickhand in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; data/scripts/chaos/thief_combat.lua reads it on the weapon hits.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'quickhand', CONST_ME_MAGIC_GREEN)
end
