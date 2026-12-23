-- brews_core.lua: the rules of the brews (O1104, brews_config.lua). Pure: no engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
local K = {}

-- id -> {kind = the kind row, grade = 1..3} of a full flask
function K.byId(cfg)
	local out = {}
	for _, kind in ipairs(cfg.kinds) do
		for grade, id in ipairs(kind.ids) do
			out[id] = {kind = kind, grade = grade}
		end
	end
	return out
end

-- id -> grade of an empty flask
function K.empties(cfg)
	local out = {}
	for grade, g in ipairs(cfg.grades) do
		out[g.empty] = grade
	end
	return out
end

-- may a character of `level` drink the brew: true, or false and the level it asks for
function K.canDrink(cfg, brew, level)
	local need = cfg.grades[brew.grade].level
	return level >= need, need
end

-- the brew a refill gives: rnd(a, b) -> integer
function K.refill(cfg, grade, rnd)
	return cfg.kinds[rnd(1, #cfg.kinds)].ids[grade]
end

-- the highest grade a monster of this level carries, or nil
function K.gradeFor(cfg, level)
	local best
	for grade, g in ipairs(cfg.grades) do
		if level >= g.level then
			best = grade
		end
	end
	return best
end

-- the loot rows {monster, item id, chance per 100000}; monsters: list of {name, level}. The kinds go round, so each is equally common.
function K.lootRows(cfg, monsters)
	local rows, turn = {}, {}
	for _, m in ipairs(monsters) do
		local grade = K.gradeFor(cfg, m[2])
		if grade then
			for _ = 1, cfg.drop.perMonster do
				turn[grade] = (turn[grade] or 0) % #cfg.kinds + 1
				rows[#rows + 1] = {m[1], cfg.kinds[turn[grade]].ids[grade], cfg.drop.chance}
			end
		end
	end
	return rows
end

return K
