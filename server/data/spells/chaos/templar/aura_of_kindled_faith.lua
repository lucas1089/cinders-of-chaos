-- Aura of Kindled Faith (aura): for 60 s you and your party within 4 sqm deal 3% more holy damage and win 0.5% of your mana every 2 s.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key kindledfaith in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on the caster; new_spells_effects.lua covers the party (kind elemental, the strongest counts), templar_combat.lua deals the holy bonus and the mana.
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.selfTimer(creature, 'kindledfaith', CONST_ME_HOLYAREA)
end
