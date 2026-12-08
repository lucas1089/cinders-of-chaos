-- The Christmas event, the pure part (O795; xmas_event.lua is the engine side, numbers in xmas_event_config.lua; the dates
-- are the Christmas decor's, xmas_decor_core.lua; server/README.md "Christmas event (O795)").
-- No engine calls: tests/xmas_event_test.lua runs it under LuaJIT and Lua 5.3; tools/gold_faucets_model.lua reads the gift gold.
--   E.isOpen(cfg, decorCfg, t, force, pairOk)  the event is open: cfg.enabled and the decor is wanted (ChaosXmasDecorCore.wanted)
--   E.dayKey(t, offset)              yyyymmdd of time t in the zone (offset hours from UTC; Brasilia -3)
--   E.lerp(points, x)                linear between {x, y} points, flat beyond (the hunt gold curve)
--   E.giftGold(cfg, level, hunting)  the gift's gold at a level: goldHours x the curve, whole coins
--   E.canGift(cfg, level, charDay, today, accountTaken)  true, or false and the reason ("level", "already", "account")
--   E.rollGift(cfg, level, hunting, rng)  {gold, tokens, orbs = {{item, count}}, decor = item or nil}; rng(a, b) like math.random
--   E.monsterFor(cfg, level)         the Christmas monster name of the band holding a pool level, or nil
--   E.isEventMonster(cfg, name)      a name of cfg.monsters (any case)
--   E.cellOf(cfg, pos)               the key of the spawn cell of a position
--   E.mayReplace(cfg, state, info, roll)  a natural respawn becomes a Christmas monster: the name, or nil and the reason
--                                    (info: {name, pos, natural, startup, summon, boss, poolLevel}; state: {alive, cells})
--   E.offer(cfg, key)                the shop offer of a key, or nil
--   E.buyCheck(offer, tokens, owned) true, or false and the reason ("tokens", "owned")
--   E.choices(cfg, giftOpen)         the window's rows {kind = "gift" | "offer", key, offer}: the gift row first, then the shop
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible.

if not (ChaosTimezone and ChaosTimezone.date) then -- the game clock on Brasilia time (O439)
	if not pcall(dofile, "data/scripts/chaos/timezone_core.lua") then dofile("server/data/scripts/chaos/timezone_core.lua") end
end

ChaosXmasEventCore = ChaosXmasEventCore or {}
local E = ChaosXmasEventCore

local floor = math.floor

function E.isOpen(cfg, decorCfg, t, force, pairOk)
	if not cfg.enabled then
		return false
	end
	if not (ChaosXmasDecorCore and ChaosXmasDecorCore.wanted) then
		return false
	end
	return ChaosXmasDecorCore.wanted(decorCfg, t, force, pairOk) == true
end

-- offset nil: the game clock (Brasilia, timezone_config.lua through ChaosTimezone.dayKey)
function E.dayKey(t, offset)
	if offset == nil then
		return ChaosTimezone.dayKey(floor(t))
	end
	local d = os.date("!*t", floor(t + offset * 3600))
	return d.year * 10000 + d.month * 100 + d.day
end

function E.lerp(points, x)
	if x <= points[1][1] then
		return points[1][2]
	end
	for i = 2, #points do
		local a, b = points[i - 1], points[i]
		if x <= b[1] then
			return a[2] + (b[2] - a[2]) * (x - a[1]) / (b[1] - a[1])
		end
	end
	return points[#points][2]
end

function E.giftGold(cfg, level, hunting)
	return floor(E.lerp(hunting, level) * (cfg.gift.goldHours or 0) + 0.5)
end

function E.canGift(cfg, level, charDay, today, accountTaken)
	if (level or 0) < (cfg.gift.minLevel or 1) then
		return false, "level"
	end
	if charDay == today then
		return false, "already"
	end
	if (accountTaken or 0) >= (cfg.accountPerDay or 1) then
		return false, "account"
	end
	return true
end

function E.rollGift(cfg, level, hunting, rng)
	local g = cfg.gift
	local out = {gold = E.giftGold(cfg, level, hunting), tokens = g.tokens or 0, orbs = {}}
	for _, o in ipairs(g.orbs or {}) do
		if (o.chance or 100) >= 100 or rng(1, 10000) <= (o.chance or 0) * 100 then
			out.orbs[#out.orbs + 1] = {item = o.item, count = o.count or 1}
		end
	end
	if #(cfg.decor or {}) > 0 and rng(1, 10000) <= (g.decorChance or 0) * 100 then
		out.decor = cfg.decor[rng(1, #cfg.decor)].item
	end
	return out
end

function E.monsterFor(cfg, level)
	level = tonumber(level) or 0
	for _, m in ipairs(cfg.monsters or {}) do
		if level >= m.from and level <= m.to then
			return m.name
		end
	end
	return nil
end

function E.isEventMonster(cfg, name)
	name = tostring(name or ""):lower()
	for _, m in ipairs(cfg.monsters or {}) do
		if m.name:lower() == name then
			return true
		end
	end
	return false
end

function E.cellOf(cfg, pos)
	local c = (cfg.spawn and cfg.spawn.cell) or 64
	return floor(pos.x / c) .. ":" .. floor(pos.y / c) .. ":" .. pos.z
end

function E.mayReplace(cfg, state, info, roll)
	local s = cfg.spawn or {}
	if not info.natural or info.startup then
		return nil, "not natural"
	end
	if info.summon or info.boss then
		return nil, "summon or boss"
	end
	if E.isEventMonster(cfg, info.name) then
		return nil, "christmas"
	end
	local name = E.monsterFor(cfg, info.poolLevel)
	if not name then
		return nil, "no band"
	end
	if (state.alive or 0) >= (s.maxAlive or 0) then
		return nil, "max alive"
	end
	if ((state.cells or {})[E.cellOf(cfg, info.pos)] or 0) >= (s.perCell or 1) then
		return nil, "cell"
	end
	if roll ~= 1 then
		return nil, "miss"
	end
	return name
end

function E.offer(cfg, key)
	for _, o in ipairs(cfg.shop or {}) do
		if o.key == key then
			return o
		end
	end
	return nil
end

function E.buyCheck(offer, tokens, owned)
	if offer.kind == "cosmetic" and owned then
		return false, "owned"
	end
	if (tokens or 0) < offer.price then
		return false, "tokens"
	end
	return true
end

function E.choices(cfg, giftOpen)
	local out = {{kind = "gift", key = "gift", open = giftOpen == true}}
	for _, o in ipairs(cfg.shop or {}) do
		out[#out + 1] = {kind = "offer", key = o.key, offer = o}
	end
	return out
end

return E
