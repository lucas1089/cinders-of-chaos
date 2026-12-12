-- Pinning Shot: pins the target 2 s (a boss is slowed 30%), then slows it 20% for 6 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua pinning_shot; cast:
-- data/spells/chaos/_new_spells_ranger.lua.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('pinning_shot', creature, variant)
end
