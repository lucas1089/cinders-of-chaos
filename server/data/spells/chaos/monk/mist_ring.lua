-- Mist Ring: a ring of white mist grows round you from 1 to 3 tiles in 0.6 s; each ring hits once.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key mist_ring.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewMonkSpell.cast('mist_ring', creature, variant)
end
