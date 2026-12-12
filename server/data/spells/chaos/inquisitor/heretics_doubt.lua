-- Heretic's Doubt (debuff): the enemies within 3 sqm deal 10% less damage and are slowed 15% for 8 s.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key hereticsdoubt in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on each enemy; new_spells_effects.lua enters it in the cap (axis damageDealt).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.debuffAround(creature, 'hereticsdoubt', function(c, spec)
		NewTemplar.control(c, 'slow', spec.slow, spec.durationMs)
	end)
end
