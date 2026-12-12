-- Dark Meridian: dark lines mark the target; 1.2 s later the mark bursts on it and the tiles round it, death damage.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key dark_meridian.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewMonkSpell.cast('dark_meridian', creature, variant)
end
