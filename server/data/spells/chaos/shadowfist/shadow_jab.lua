-- Shadow Jab: a quick jab of shadow at the target next to you, death damage; builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key shadow_jab.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewMonkSpell.cast('shadow_jab', creature, variant)
end
