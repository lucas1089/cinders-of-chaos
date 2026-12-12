-- Lance of Morning: a 7 square beam of morning light that pierces every enemy on it.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua lance_of_morning; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HOLYDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('lance_of_morning', creature, variant)
end
