-- Seven Point Strike: a finisher at the target next to you. It spends all chi and strikes 2 + 1 a chi spent times (7 at 5 chi),
-- the damage of Sundering Palm x the finisher scale shared by the strikes; seven points of light on the target.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key seven_point_strike.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local target = MonkSpell.meleeTarget(player, variant)
	if not target then
		return false
	end
	local spent = MonkSpell.finisher(player)
	if not spent then
		return false
	end
	local spec = NM.spec('seven_point_strike')
	local lo, hi = NM.values(player, 'seven_point_strike', ChaosMonk.finisherScale(spent))
	local hits = math.min(spec.hits, 2 + spent)
	local t = target:getPosition()
	NM.strikeTiles(player:getId(), 'seven_point_strike', {{t.x, t.y}}, t.z, lo, hi, hits, spec.gapMs, spec.nsfx, spec.fx)
	return true
end
