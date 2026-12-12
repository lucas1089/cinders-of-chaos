-- Venom Dart: a green dart at one target (range 4); earth damage from your shuriken power, then a poison drips on it.
--
-- A new spell of the Thief line (O982 lot 4, docs/NOVAS_MAGIAS.md 8; key venomdart in new_spells_thief_config.lua): the hit is the
-- attack kit's, the poison spec.poison x the mean hit over spec.poisonTicks ticks (_newthief.lua).
dofile('data/spells/scripts/chaos/thief/_newthief.lua')

function onCastSpell(creature, variant, isHotkey)
	local player = creature:getPlayer()
	local target = ChaosSpell.targetOf(variant)
	if not AttackKit.cast('venomdart', creature, variant) then
		return false
	end
	if player and target and target ~= player then
		local spec = NewThief.spec('venomdart')
		local lo, hi = AttackKit.values(player, spec)
		NewThief.poison(player, target, spec, lo, hi)
	end
	return true
end
