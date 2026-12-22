-- Shadow Bind (debuff): ribbons of shadow hold one enemy in place for 1.5 s (a boss: slowed 30%; a player is never held).
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key shadowbind in data/scripts/chaos/new_spells_thief_config.lua).
-- The timer on the target (axis slow) and the hold through ChaosClassAuras.control (_newthief.lua).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local spec = NewThief.spec('shadowbind')
	local target = player and NewThief.target(player, variant)
	if not target then
		return false
	end
	NewThief.debuff(player, target, spec)
	NewThief.control(target, spec.control, 1, spec.durationMs)
	return true
end
