-- Tempered Palm: a palm of tempered steel at the target next to you; the nearest party member within 5 tiles (you without one)
-- heals 30% of the strike's damage. Builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key tempered_palm.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('tempered_palm')
	local lo, hi = NM.values(player, 'tempered_palm')
	if not NM.cast('tempered_palm', creature, variant) then
		return false
	end
	NM.heal(player, NM.nearestAlly(player, spec.healRange), (lo + hi) / 2 * spec.healShare, spec.nsfx)
	return true
end
