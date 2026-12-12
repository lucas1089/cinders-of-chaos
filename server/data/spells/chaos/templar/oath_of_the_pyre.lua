-- Oath of the Pyre (buff): for 15 s the holy strike of every weapon hit deals 25% more.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key oathofthepyre in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; templar_combat.lua reads it on the Radiant Strike.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'oathofthepyre', CONST_ME_FIREAREA)
end
