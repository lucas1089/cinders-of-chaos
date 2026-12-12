-- Four Winds of the Weave (drai zar ul aeth, O982 lot 3): four waves round you, fire, ice, energy and earth one after another, along the four ways (arm 4, three tiles wide).
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.fourWinds(creature, variant)
end
