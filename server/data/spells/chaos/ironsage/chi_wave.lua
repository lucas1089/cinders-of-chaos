-- Chi Wave: a green wave of chi 3 tiles deep toward the target: it hurts the enemies in it (earth damage) and heals the party
-- members in it for 40% of the damage of one hit. Builds 1 chi.
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key chi_wave.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('chi_wave')
	local target = ChaosSpell.targetOf(variant)
	local lo, hi = NM.values(player, 'chi_wave')
	if not NM.cast('chi_wave', creature, variant) then
		return false
	end
	local pos = player:getPosition()
	local tpos = target and target:getPosition() or pos
	local set = {}
	for _, t in ipairs(ChaosAttackKitCore.tiles(spec, pos, ChaosAttackKitCore.dirTo(pos, tpos))) do
		set[t[1] .. ":" .. t[2]] = true
	end
	for _, ally in ipairs(NM.party(player, spec.range)) do
		local p = ally:getPosition()
		if ally ~= player and set[p.x .. ":" .. p.y] then
			NM.heal(player, ally, (lo + hi) / 2 * spec.healShare, spec.nsfx)
		end
	end
	return true
end
