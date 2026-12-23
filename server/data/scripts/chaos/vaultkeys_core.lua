-- vaultkeys_core.lua: the rules of the vault keys (O1104, vaultkeys_config.lua). Pure: no engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
local K = {}

function K.byId(cfg)
	local out = {}
	for _, k in ipairs(cfg.keys) do
		out[k.id] = k
	end
	return out
end

-- the loot rows {monster, key id, chance per 100000}; monsters: list of {name, level}. The keys go round, so each key a level allows is
-- about equally common.
function K.lootRows(cfg, monsters)
	local rows, given = {}, {}
	for _, m in ipairs(monsters) do
		local best
		for _, k in ipairs(cfg.keys) do
			if m[2] >= k.level and (not best or (given[k.id] or 0) < (given[best.id] or 0)) then
				best = k
			end
		end
		if best then
			given[best.id] = (given[best.id] or 0) + 1
			rows[#rows + 1] = {m[1], best.id, cfg.drop.chance}
		end
	end
	return rows
end

-- the pack pieces (chaos_item_packs.lua) a key may add at a chest of this level: its element, the closest in level, at most `n`, never
-- above the chest by more than a fifth
function K.pieces(key, pieces, level, n)
	local list = {}
	for _, p in ipairs(pieces) do
		if p.element ~= "" and (key.piece == "any" or p.element == key.piece) and p.tier ~= "unique" and p.level <= level * 1.2 + 5 then
			list[#list + 1] = p
		end
	end
	table.sort(list, function(a, b)
		local da, db = math.abs(a.level - level), math.abs(b.level - level)
		if da == db then
			return a.id < b.id
		end
		return da < db
	end)
	while #list > n do
		list[#list] = nil
	end
	return list
end

return K
