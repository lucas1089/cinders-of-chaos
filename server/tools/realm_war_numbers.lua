-- Realm War numbers for tools/realm_war_model.py (O864): the configs it reads and the core's answers on a grid, as JSON.
-- Run from server/: luajit tools/realm_war_numbers.lua (also lua5.3). Read only, no engine.
local cfg = dofile("data/scripts/chaos/realmwar_config.lua")
dofile("data/scripts/chaos/realmwar_core.lua")
local K = ChaosRealmWarCore
local gf = dofile("data/scripts/chaos/gold_faucets_balance_config.lua")
local hg = dofile("data/scripts/chaos/hunt_gold_config.lua")
local cq = dofile("data/scripts/chaos/conquest_config.lua")
local pc = dofile("data/scripts/chaos/pinnacle_config.lua")

-- ---------------------------------------------------------------- a small JSON writer (sorted keys: same bytes twice)
local function enc(v)
	local t = type(v)
	if t == "nil" then
		return "null"
	elseif t == "boolean" then
		return tostring(v)
	elseif t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			return "null"
		end
		if v == math.floor(v) and math.abs(v) < 1e15 then
			return string.format("%d", v)
		end
		return string.format("%.10g", v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t == "table" then
		local n = #v
		local isList = n > 0 or next(v) == nil
		if isList then
			for k in pairs(v) do
				if type(k) ~= "number" then
					isList = false
					break
				end
			end
		end
		local out = {}
		if isList then
			for i = 1, n do
				out[i] = enc(v[i])
			end
			return "[" .. table.concat(out, ",") .. "]"
		end
		local keys = {}
		for k in pairs(v) do
			if type(k) ~= "function" then
				keys[#keys + 1] = tostring(k)
			end
		end
		table.sort(keys)
		for _, k in ipairs(keys) do
			local x = v[k]
			if x == nil then
				x = v[tonumber(k)]
			end
			if type(x) ~= "function" then
				out[#out + 1] = enc(k) .. ":" .. enc(x)
			end
		end
		return "{" .. table.concat(out, ",") .. "}"
	end
	return "null"
end

-- ---------------------------------------------------------------- the core on a grid
local vectors = {content = {}, dr = {}, barMove = {}, barNow = {}, owner = {}, chest = {}}
for _, kind in ipairs({"rift", "greater", "descent", "waystone", "pinnacle", "invasion"}) do
	for x = 0, 50, 1 do
		vectors.content[#vectors.content + 1] = {kind, x, K.contentPoints(cfg, kind, x)}
	end
end
for _, day in ipairs({0, 300, 1199, 1200, 2000, 2399, 2400, 5000}) do
	for _, amount in ipairs({1, 50, 400, 1500, 4000}) do
		vectors.dr[#vectors.dr + 1] = {day, amount, K.dr(cfg, day, amount)}
	end
end
for _, s in ipairs({0, 100, 500, 980, 1176, 2000, 5000}) do
	for _, h in ipairs({0, 100, 784, 980, 3000}) do
		vectors.barMove[#vectors.barMove + 1] = {s, h, K.barMove(cfg, s, h)}
	end
end
for _, c in ipairs({{0, 50000, 30000, 40, 30, ""}, {55, 1000, 9000, 10, 30, "sky"}, {-70, 90000, 1000, 60, 1, "hell"},
	{10, 0, 0, 0, 0, ""}, {99, 200000, 0, 50, 0, "hell"}}) do
	vectors.barNow[#vectors.barNow + 1] = {c[1], c[2], c[3], c[4], c[5], c[6],
		K.barNow(cfg, c[1], {sky = c[2], hell = c[3]}, {sky = c[4], hell = c[5]}, c[6], nil)}
end
for _, prev in ipairs({"", "sky", "hell"}) do
	for _, bar in ipairs({-100, -60, -59, 0, 59, 60, 100}) do
		vectors.owner[#vectors.owner + 1] = {prev, bar, K.owner(cfg, prev, bar)}
	end
end
for _, level in ipairs({1500, 2000, 2500}) do
	for _, kind in ipairs({"victory", "consolation"}) do
		local c = K.chest(cfg, kind, K.huntGold(hg.hunting, level))
		vectors.chest[#vectors.chest + 1] = {level, kind, c.gold, c.tokens}
	end
end

local bossZones = 0
for _, z in ipairs(cfg.zones) do
	if z.boss then
		bossZones = bossZones + 1
	end
end
local zones = {}
for _, z in ipairs(cfg.zones) do
	zones[#zones + 1] = {id = z.id, key = z.key, name = z.name, box = z.box, bossAt = z.bossAt or false, boss = z.boss and true or false}
end
local pinnacle = {}
for _, b in ipairs(pc.bosses) do
	pinnacle[#pinnacle + 1] = {level = b.level, health = b.health, perExtra = b.perExtra}
end

io.write(enc({
	cfg = {points = cfg.points, daily = cfg.daily, weekCap = cfg.weekCap, fieldWinsPerWeek = cfg.fieldWinsPerWeek,
		loserBonus = cfg.loserBonus, bar = cfg.bar, boss = {respawnHours = cfg.boss.respawnHours,
		holdPerHour = cfg.boss.holdPerHour, fullShares = cfg.boss.fullShares, level = cfg.boss.level,
		monsters = cfg.boss.monsters}, rewards = {victory = cfg.rewards.victory, consolation = cfg.rewards.consolation,
		qualify = cfg.rewards.qualify}, model = cfg.model, zones = #cfg.zones, bossZones = bossZones,
		minLevel = cfg.minLevel, minContentLevel = cfg.minContentLevel, multiClientPoints = cfg.multiClientPoints, enabled = cfg.enabled},
	huntKills = gf.huntKills, greaterReach = gf.rift.greaterReach, riftAround = gf.rift.around,
	descent = {depth = gf.descent.depth, minutes = gf.descent.minutes}, invasionMinutes = gf.invasion.minutes,
	zoneList = zones, hunting = hg.hunting, riftClearCap = cq.sources.rift_clear.cap, pinnacle = pinnacle, vectors = vectors
}))
io.write("\n")
