-- Silent Step (aura): for 60 s you and your party within 4 tiles move 5% faster and dodge 2 points more.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key silentstep in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; new_spells_effects.lua covers the party (kind speed), thief_combat.lua gives the speed and the dodge.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'silentstep', CONST_ME_MAGIC_BLUE)
end
