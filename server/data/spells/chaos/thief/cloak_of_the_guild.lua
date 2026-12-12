-- Cloak of the Guild (aura): for 60 s you and your party within 4 tiles dodge 3 points more.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key cloakoftheguild in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the caster; new_spells_effects.lua covers the party (kind dodge), thief_combat.lua adds the dodge to the player defence layer.
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	return NewThief.selfTimer(creature, 'cloakoftheguild', CONST_ME_MAGIC_BLUE)
end
