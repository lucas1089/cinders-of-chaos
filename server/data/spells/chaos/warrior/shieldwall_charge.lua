-- Shieldwall Charge: a dash of 3 sqm behind the shield, every monster on the path is hit.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key shieldwall_charge; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('shieldwall_charge', creature, variant)
end
