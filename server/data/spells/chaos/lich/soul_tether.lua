-- Soul Tether: Binds the target and 2 neighbours with a soul thread, splitting death damage among them over 3 s.
--
-- Developer note: O982 lot 5, docs/NOVAS_MAGIAS.md 8 (the Lich's A2); numbers in data/scripts/chaos/new_spells_necromancer_config.lua
-- (key soul_tether), the cast in data/spells/chaos/_necro_new.lua.
dofile('data/spells/scripts/chaos/_necro_new.lua')

function onCastSpell(creature, variant, isHotkey)
	return NecroNew.cast('soul_tether', creature, variant)
end
