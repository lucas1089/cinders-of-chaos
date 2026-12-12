-- Phantasm Swirl (drai wrai spir, O982 lot 3): phantasms whirl round you: every enemy within 2 sqm.
-- Numbers: data/scripts/chaos/new_spells_mystic_config.lua; the cast: data/spells/chaos/_mysticline.lua.
-- Element: COMBAT_ENERGYDAMAGE (client/tools/gen_spell_data.py reads it here).
dofile('data/spells/scripts/chaos/_mysticline.lua')
function onCastSpell(creature, variant, isHotkey)
	return MysticLine.cast('phantasm_swirl', creature, variant)
end
