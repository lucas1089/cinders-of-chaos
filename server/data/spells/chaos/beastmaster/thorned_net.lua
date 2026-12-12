-- Thorned Net: a 3 x 3 net of thorns on the target for 4 s that hurts and slows.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua thorned_net; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_EARTHDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('thorned_net', creature, variant)
end
