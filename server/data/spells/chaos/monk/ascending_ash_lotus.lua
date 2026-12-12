-- Ascending Ash Lotus: the ultimate of the Monk. A lotus of ashes opens round you: three fire pulses within 3 tiles, the last the
-- strongest; ember petals rise.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key ascending_ash_lotus.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local ok = NewMonkSpell.cast('ascending_ash_lotus', creature, variant)
	if ok then
		NewMonkSpell.fx(creature:getPosition(), NewMonkSpell.spec('ascending_ash_lotus').lotusFx)
	end
	return ok
end
