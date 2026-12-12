-- Five Element Chain: a chain of chi that jumps through 5 targets (the target and 4 jumps of up to 3 tiles, each x0.85), each
-- link in another element: physical, fire, ice, energy, earth (the coloured links; spell_fx_allow.csv names them).
-- O982 lot 6 (docs/NOVAS_MAGIAS.md 8). Numbers: data/scripts/chaos/new_spells_monk_config.lua, key five_element_chain.
dofile('data/spells/scripts/chaos/monk/_newspells.lua')

local HIT = {physical = CONST_ME_HITAREA, fire = CONST_ME_FIREATTACK, ice = CONST_ME_ICEATTACK, energy = CONST_ME_ENERGYHIT,
	earth = CONST_ME_POISONAREA}
-- the link effect below the pair of the new art (ChaosSpell.fx names of the link's element)
local LINK_FALLBACK = {physical = "blood_slash", fire = "fire_ring", ice = "frost_burst", energy = "lightning_zap",
	earth = "poison_burst"}

function onCastSpell(creature, variant, isHotkey)
	local NM = NewMonkSpell
	local player = creature:getPlayer()
	if not player then
		return false
	end
	local spec = NM.spec('five_element_chain')
	local target = ChaosSpell.targetOf(variant)
	if not target or target == player then
		return ChaosSpell.cancel(player, RETURNVALUE_YOUCANONLYUSEITONCREATURES)
	end
	local pos, tpos = player:getPosition(), target:getPosition()
	if tpos.z ~= pos.z or math.max(math.abs(tpos.x - pos.x), math.abs(tpos.y - pos.y)) > spec.range then
		return ChaosSpell.cancel(player, RETURNVALUE_TOOFARAWAY)
	end
	if not ChaosSpell.canAttack(player, target) then
		return ChaosSpell.cancel(player, RETURNVALUE_YOUMAYNOTATTACKTHISPLAYER)
	end
	local lo, hi = NM.values(player, 'five_element_chain')
	local list = {}
	for _, c in ipairs(NM.enemiesAround(player, tpos, spec.jumpRadius * spec.jumps + 1)) do
		local p = c:getPosition()
		if c ~= target then
			list[#list + 1] = {id = c:getId(), x = p.x, y = p.y, z = p.z}
		end
	end
	local order = ChaosSpellShapes.chainOrder({id = target:getId(), x = tpos.x, y = tpos.y, z = tpos.z}, list, spec.jumps,
		spec.jumpRadius, spec.falloff)
	for i, h in ipairs(order) do
		local c = Creature(h[1])
		if c and ChaosSpell.canAttack(player, c) then
			local el = spec.elements[(i - 1) % #spec.elements + 1]
			NM.fx(c:getPosition(), "nsf_monk_link_" .. el, LINK_FALLBACK[el])
			AttackKit.hit(player, c, setmetatable({ctype = el}, {__index = spec}), lo * h[2], hi * h[2], HIT[el])
		end
	end
	return true
end
