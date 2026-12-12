-- Ember Palm Strike: a palm of embers at the target next to you, fire damage; builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key ember_palm_strike.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewMonkSpell.cast('ember_palm_strike', creature, variant)
end
