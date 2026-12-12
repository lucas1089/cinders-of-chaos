-- Rising Dragon Kick: a rising kick through the target next to you and the one behind it (a line of 2); builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key rising_dragon_kick.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewMonkSpell.cast('rising_dragon_kick', creature, variant)
end
