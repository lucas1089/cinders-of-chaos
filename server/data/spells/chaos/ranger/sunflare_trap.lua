-- Sunflare Trap: a sun trap on the target's tile bursts in radius 2 when an enemy steps on it or after 3 s.
-- O982 lot 2 (docs/NOVAS_MAGIAS.md 8, Ranger line). Numbers: data/scripts/chaos/new_spells_ranger_config.lua sunflare_trap; cast:
-- data/spells/chaos/_new_spells_ranger.lua. Damage: COMBAT_HOLYDAMAGE.
dofile('data/spells/scripts/chaos/_new_spells_ranger.lua')

function onCastSpell(creature, variant, isHotkey)
	return RangerNew.cast('sunflare_trap', creature, variant)
end
