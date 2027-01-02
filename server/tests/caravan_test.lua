-- Run from the server/ folder: luajit tests/caravan_test.lua (or lua5.3; CI runs both)
-- Caravans (O1353), the pure rules of caravan_core.lua on a small campaign: the road over the act passages, the offers of a day, the pay,
-- who may take a cargo, an arrival or a step that was no walk, the absence, the ambush's monsters; every text in both languages.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. " (" .. tostring(a) .. " ~= " .. tostring(b) .. ")")
end

local idx = dofile("tests/lib/caravan_world.lua")
local K = dofile("data/scripts/chaos/caravan_core.lua")
local cfg = dofile("data/scripts/chaos/caravan_config.lua")
local function at(x, y, z) return {x = x, y = y or 1000, z = z or 7} end

-- the city of a place
eq(K.cityAt(cfg, idx, at(1010, 1005)), 1, "beside the broker of the first city")
eq(K.cityAt(cfg, idx, at(1000 + cfg.cityRange)), 1, "the edge of the city")
eq(K.cityAt(cfg, idx, at(1001 + cfg.cityRange)), nil, "past it")
eq(K.cityAt(cfg, idx, at(1000, 1000, 12)), nil, "far under it")
eq(K.cityAt(cfg, nil, at(1000)), nil, "no campaign, no city")

-- the road
local road = K.road(idx, 1, 2)
eq(road.tiles, 500 + 300 + 200, "the road over two passages")
eq(#road.stops, 3, "two passages and the broker")
eq(road.stops[3].x, 2010, "the last stop is the broker")
eq(K.road(idx, 2, 1).tiles, road.tiles, "as long on the way back")
eq(K.road(idx, 2, 1).stops[1].x, 1800, "the way back crosses the same passages")
eq(K.road(idx, 2, 3).stops[2].x, 3000, "a city without a broker in the data: its temple")
eq(K.road(idx, 1, 1), nil, "no road from a city to itself")
eq(K.road(idx, 1, 9), nil, "no road to a city that is not there")
eq(K.roadLevel(road), 90, "the level of the hardest act, its first hunt")
local gone = table.remove(idx.entries, 2)
eq(K.road(idx, 1, 2), nil, "a passage missing: no road")
table.insert(idx.entries, 2, gone)
eq(K.leg(cfg, road, 1, at(1000)), 1, "the first passage ahead")
eq(K.leg(cfg, road, 1, at(1490, 1090)), 2, "near it: the next one")
eq(K.leg(cfg, road, 3, at(2010, 1005)), 3, "the last stop stays")

-- the offers
local one = K.offers(cfg, idx, 1, 20270102)
eq(#one, 2, "both other cities are in reach")
local again = K.offers(cfg, idx, 1, 20270102)
check(one[1].size == again[1].size and one[2].size == again[2].size, "the same for everyone all day")
local sizes, short = {}, {}
for k, v in pairs(cfg) do short[k] = v end
for day = 1, 60 do sizes[K.offers(cfg, idx, 1, 20270000 + day)[1].size] = true end
check(sizes[1] and sizes[2] and sizes[3], "every size comes up")
short.maxTiles = 1000
eq(#K.offers(short, idx, 1, 1), 1, "a road too long is not offered")
short.maxTiles, short.offers = 3000, 1
eq(#K.offers(short, idx, 1, 1), 1, "at most the number of the config")
local seen = {}
for day = 1, 60 do seen[K.offers(short, idx, 1, day)[1].to] = true end
check(seen[2] and seen[3], "and the days take turns")
eq(#K.offers(cfg, nil, 1, 1), 0, "no campaign, no offers")

-- the pay
local curve = {{100, 100000}, {200, 200000}}
eq(K.curve(curve, 150), 150000, "the curve between two points")
eq(K.curve(curve, 50), 100000, "flat before the first")
eq(K.curve(curve, 900), 200000, "flat after the last")
local offer = {to = 2, size = 3, tiles = 1000, secs = K.secs(cfg, 1000), level = 90}
eq(offer.secs, 188, "1000 tiles are about three minutes")
eq(K.pay(cfg, curve, offer, 100), math.floor(100000 * 188 / 3600 * cfg.sizes[3].share / 10) * 10, "the share of the planned time")
check(K.pay(cfg, curve, offer, 100) > K.pay(cfg, curve, {size = 1, secs = 188}, 100), "a large cargo pays more")
check(K.pay(cfg, curve, {size = 1, secs = 400}, 100) > K.pay(cfg, curve, {size = 1, secs = 188}, 100), "so does a long road")
for _, s in ipairs(cfg.sizes) do
	check(s.share / cfg.minShare < 1, s.key .. ": the fastest paid run stays under a hunt")
end

-- who may take it
local function who(t)
	return K.refusal(cfg, offer, road.acts, {level = t.level or 90, paid = t.paid or 0, taken = t.taken or 0, open = t.open or function() return true end})
end
eq(who({}), nil, "a character of the level")
eq(who({level = 89}), "level", "one level under")
eq(who({paid = cfg.paidPerDay}), "dayPaid", "the deliveries of the day done")
eq(who({taken = cfg.takenPerDay}), "dayTaken", "the cargos of the day taken")
local why, boss = who({open = function(act) return act.id ~= "a3", "Gatekeeper" end})
check(why == "sealed" and boss == "Gatekeeper", "a closed act on the road")

-- a walk or not
check(K.early(cfg, 188, 93) and not K.early(cfg, 188, 94), "an arrival in under half of the planned time")
check(not K.jumped(cfg, at(1000), at(1024), 1), "a dash and a fast step are a walk")
check(K.jumped(cfg, at(1000), at(1025), 1), "more is none")
check(not K.jumped(cfg, at(1000), at(1066), 4), "a late look allows more")
check(not K.jumped(cfg, at(1000, 1000, 7), at(1001, 1000, 8), 1), "stairs")
check(K.jumped(cfg, at(1000, 1000, 7), at(1001, 1000, 12), 1), "five floors at once")
check(not K.lost(cfg, 1000, 1000 - cfg.graceSec, 0), "back in time")
check(K.lost(cfg, 1001, 1000 - cfg.graceSec, 0), "too late")
check(not K.lost(cfg, 100000, 5, 99900), "the time the server was down does not count")

-- the ambush
local hunt = dofile("data/scripts/chaos/bounty_pool.lua").hunt
local byName = {}
for _, m in ipairs(hunt) do byName[m.name] = m end
for _, level in ipairs({80, 100, 200, 300, 400, 500, 650, 800, 1000, 1300, 1600, 2000, 2500, 3000}) do
	local names = K.monsters(cfg, hunt, level)
	check(#names > 0, "level " .. level .. " has monsters")
	for _, n in ipairs(names) do
		if byName[n].level > level * cfg.ambush.level[2] or byName[n].level < level * cfg.ambush.level[1] * 0.5 then
			check(false, "level " .. level .. ": " .. n .. " of level " .. byName[n].level)
		end
	end
end
eq(#K.ring(1, 1), 8, "the ring round a tile")
eq(#K.ring(3, 5), 121 - 25, "the ring of the ambush")

-- the texts
local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
for key, text in pairs(cfg.messages) do
	check(pt[text] ~= nil, "pt-BR of the message " .. key)
end

print(string.format("caravan_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
