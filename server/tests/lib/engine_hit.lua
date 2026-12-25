-- tests/lib/engine_hit.lua: one hit on a player the way the engine deals it (Game::combatChangeHealth, the damage
-- branch, for a hit with an origin), for the tests of the systems that scale a hit (server/README.md "Magic Shield").
-- With the mana shield up and mana left, the onManaChange events get the whole hit, the mana pays what it can, and only
-- the rest goes to the onHealthChange events, inside the same call. Without either, the health events get it all.
--   local engineHit = dofile("tests/lib/engine_hit.lua")
--   local total, fromMana, fromHealth = engineHit(events, target, attacker, amount, mana, opts)
-- events: the event objects in the order the player registered them. mana: nil for no mana shield. opts (optional):
-- type, origin, between (a function run between the two parts: the clock may tick there).
-- The target's getMana and hasCondition(CONDITION_MANASHIELD) are the hit's own while it runs.
return function(events, target, attacker, amount, mana, opts)
	opts = opts or {}
	local p, pt, s, st = math.abs(amount), opts.type or COMBAT_PHYSICALDAMAGE, 0, COMBAT_NONE or 0
	local origin = opts.origin or ORIGIN_MELEE
	local left, fromMana = mana or 1000, 0 -- without the shield the mana is there and untouched
	local getMana, hasCondition = rawget(target, "getMana"), rawget(target, "hasCondition")
	local baseCondition = target.hasCondition
	target.getMana = function() return left end
	target.hasCondition = function(self, kind, ...)
		if kind == CONDITION_MANASHIELD then
			return mana ~= nil
		end
		return baseCondition and baseCondition(self, kind, ...) or false
	end
	local ok, a, b, c = pcall(function()
		if mana and left > 0 then
			for _, e in ipairs(events) do
				if rawget(e, "onManaChange") then
					p, pt, s, st = e.onManaChange(target, attacker, p, pt, s, st, origin)
				end
			end
			p, s = math.abs(p), math.abs(s)
			if p + s == 0 then
				return 0, 0, 0
			end
			fromMana = math.min(left, p + s)
			left = left - fromMana
			p = p - fromMana
			if p < 0 then
				p, s = 0, math.max(0, s + p)
			end
			if p + s == 0 then
				return fromMana, fromMana, 0
			end
		end
		if opts.between then
			opts.between()
		end
		for _, e in ipairs(events) do
			if rawget(e, "onHealthChange") then
				p, pt, s, st = e.onHealthChange(target, attacker, p, pt, s, st, origin)
				p, s = -math.abs(p), -math.abs(s) -- the engine turns the sign after every event
			end
		end
		p, s = math.abs(p), math.abs(s)
		return fromMana + p + s, fromMana, p + s
	end)
	target.getMana, target.hasCondition = getMana, hasCondition
	if not ok then
		error(a, 2)
	end
	return a, b, c
end
