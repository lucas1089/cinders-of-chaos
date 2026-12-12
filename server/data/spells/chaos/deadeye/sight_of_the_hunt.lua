-- Sight of the Hunt: aura: your party within 4 squares has 2 more points of critical hit chance for 60 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua sight_of_the_hunt; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('sight_of_the_hunt', creature, variant)
end
