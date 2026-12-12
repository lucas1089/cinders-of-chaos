-- Colossus Rebound: the shield thrown at a target within 4 sqm jumps to 3 more monsters, each jump 15% weaker.
-- O982 (docs/NOVAS_MAGIAS.md 8): numbers in data/scripts/chaos/new_spells_warrior_config.lua, key colossus_rebound; the cast is
-- AttackKit.cast (data/spells/chaos/_attackkit.lua).
dofile('data/spells/scripts/chaos/warrior/_warrior_line.lua')

function onCastSpell(creature, variant, isHotkey)
	return AttackKit.cast('colossus_rebound', creature, variant)
end
