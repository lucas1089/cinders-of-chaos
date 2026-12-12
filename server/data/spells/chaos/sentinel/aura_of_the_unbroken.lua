-- Aura of the Unbroken (aura): for 60 s you and your party within 4 sqm take 5% less damage (one kind with the Templar aura: the larger counts).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key auraoftheunbroken in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; new_spells_effects.lua covers the party (kind damageTaken, merged with the Templar aura).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'auraoftheunbroken', CONST_ME_HOLYAREA)
end
