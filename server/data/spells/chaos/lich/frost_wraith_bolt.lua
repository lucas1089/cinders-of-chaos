-- Frost Wraith Bolt: A frost wraith flies at the target, deals ice damage and slows it.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's A1); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key frost_wraith_bolt), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('frost_wraith_bolt', creature, variant)
end
