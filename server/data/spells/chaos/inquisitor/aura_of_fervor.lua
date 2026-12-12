-- Aura of Fervor (aura): for 60 s you and your party within 4 sqm deal 3% more damage (the strongest aura of the kind counts).
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key auraoffervor in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; new_spells_effects.lua covers the party (kind damageDealt).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'auraoffervor', CONST_ME_HOLYAREA)
end
