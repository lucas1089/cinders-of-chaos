-- Righteous Fury (buff): for 12 s your holy spells deal 10% more.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key righteousfury in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; templar_combat.lua reads it on your holy spell hits.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'righteousfury', CONST_ME_HOLYDAMAGE)
end
