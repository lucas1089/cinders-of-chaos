-- Judgment Chains (debuff): the enemies within 2 sqm are held for 1.5 s (no player; a boss is slowed), then deal 10% less damage for 8 s.
--
-- A new spell of the Templar line (O982 lot 7, docs/NOVAS_MAGIAS.md 8; key judgmentchains in
-- data/scripts/chaos/new_spells_templar_config.lua). The timer on each enemy; new_spells_effects.lua enters it in the cap (axis damageDealt).
dofile('data/spells/scripts/chaos/templar/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewTemplar.debuffAround(creature, 'judgmentchains', function(c, spec)
		NewTemplar.control(c, 'root', 1, spec.rootMs)
	end)
end
