-- The hunts made in the Forge (O1086): the committed rows against the campaign world and the rules, the rules one by one, the tale of a
-- row on a map with and without its hunt, its storages. From server/:  luajit tests/forge_hunts_test.lua  &&  lua5.3 tests/forge_hunts_test.lua
local C, checks = "data/scripts/chaos/", 0
local function check(ok, what) checks = checks + 1 if not ok then error(what, 2) end end
local function eq(a, b, what) check(a == b, what .. ": " .. tostring(a) .. " is not " .. tostring(b)) end
local cfg, H = dofile(C .. "forge_hunts_config.lua"), dofile(C .. "forge_hunts_core.lua")

-- the zones of the committed campaign world: id, band, the monsters it names
local f = assert(io.open("tools/areaplan/world/examples/campaign_world.json"))
local text, zones, n = f:read("*a"), {}, 0
f:close()
for id, body in text:gmatch('"id": "([a-z0-9_]+)",%s+"name": "[^"]+",%s+("level": %b[].-"size")') do
	local lo, hi = body:match('"level": %[%s*(%d+),%s*(%d+)%s*%]')
	zones[id], n = {low = tonumber(lo), high = tonumber(hi), monsters = {}}, n + 1
	local at = text:find('"id": "' .. id .. '"', 1, true)
	local list = text:sub(at, (text:find('"id": "', at + 8, true) or #text)):match('"monsters": (%b[])')
	zones[id].monsters = list and zones[id].monsters -- left to the generator: not known here
	for m in (list or ""):gmatch('"([^"]+)"') do
		zones[id].monsters[m:lower()] = true
	end
end
check(n >= 55, "the zones of the campaign world: " .. n)
check(zones.costa_do_sal.monsters["bony sea devil"] and zones.costa_do_sal.low == 400, "a zone's band and monsters")
local bad = H.faults(cfg, zones)
eq(#bad, 0, "the committed hunts" .. (bad[1] and " (" .. table.concat(bad[1], " ") .. ")" or ""))

-- what the tales pay: held to the Archivist's own
local own = dofile(C .. "tales_config.lua")
for _, t in ipairs(own.tales) do
	local gold = H.worth(cfg, t.minLevel)
	check(t.rewards.gold <= gold * cfg.over + 1000 and t.rewards.gold >= gold * 0.5 - 1000, "the curve near " .. t.key .. ": " .. gold)
end
eq((H.worth(cfg, 1)), 2000, "below the curve") eq((H.worth(cfg, 9999)), 5000000, "above it") eq((H.worth(cfg, 30)), 10500, "between two rows")

local function row(over)
	local h = {key = "salt_march", slot = 40, zone = "costa_do_sal", level = 400, top = 440, faction = "circle", name = {en = "The Salt March", pt = "A Marcha do Sal"},
		zoneName = "Costa do Sal", story = {en = "a", pt = "b"}, kill = {count = 60, monsters = {"Bony Sea Devil", "Saltkin Raider"}},
		lord = {name = "Old Brinejaw", monster = "Bony Sea Devil"}, rewards = {xpLevels = 0.5, gold = 300000, rep = 700}, outro = {en = "c", pt = "d"}}
	for k, v in pairs(over or {}) do h[k] = v end
	return h
end
local function try(...)
	local t = {slots = cfg.slots, used = 60, over = cfg.over, curve = cfg.curve, hunts = {...}}
	return H.faults(t, zones)
end
eq(#try(row()), 0, "a sound hunt")
for code, over in pairs({key = {key = "Bad Key"}, slot = {slot = 39}, faction = {faction = "none"}, text = {story = {en = "a"}}, count = {kill = {count = 5, monsters = {"Saltkin Raider"}}},
	lord = {lord = {name = "Bony Sea Devil", monster = "bony sea devil"}}, gold = {rewards = {xpLevels = 0.5, gold = 9e6, rep = 1}}, xp = {rewards = {xpLevels = 2, gold = 1, rep = 1}},
	rep = {rewards = {xpLevels = 0.1, gold = 1, rep = 9000}}, zone = {zone = "nowhere"}, level = {level = 300}, notthere = {kill = {count = 50, monsters = {"Rat"}}}}) do
	local got = try(row(over))
	local seen = {}
	for _, q in ipairs(got) do seen[q[2]] = true end
	check(seen[code], code .. " is refused: " .. tostring(got[1] and got[1][2]))
end
eq(try(row(), row({key = "other", lord = {name = "Someone Else", monster = "Rat"}}))[1][2], "slot", "a slot used twice")
eq(H.faults({slots = cfg.slots, used = 39, over = 1, curve = cfg.curve, hunts = {row({slot = 41, zone = "nowhere"})}}, nil)[1][2], "used", "without the world the zone is not asked")

-- the tale: only where the world marks the lord's spot
eq(H.tale(row(), function(_, p) return p end), nil, "no tale on a map without the hunt")
local asked
local t = H.tale(row(), function(name) asked = name return {pos = {x = 41000, y = 41000, z = 7}, campaignZone = "Costa do Sal"} end)
eq(asked, "tale.salt_march.elite", "the place the generator writes")
eq(#t.steps, 3, "kill, the lord, the report") eq(t.steps[2].pos.x, 41000, "the lord's spot") eq(t.steps[3].kind, "report", "ends at the Archivist")
eq(t.steps[1].text.pt, "Mate 60 criaturas de Costa do Sal: Bony Sea Devil ou Saltkin Raider", "the kill step in pt-BR")
local en = dofile("data/lib/chaos_place_names.lua")["Costa do Sal"]
check(en and en ~= "Costa do Sal", "the zone has an English name (O1064)")
eq(t.steps[1].text.en, "Slay 60 creatures of " .. en .. ": Bony Sea Devil or Saltkin Raider", "the kill step in English")
check(t.steps[2].text.en:find("marked spot in " .. en, 1, true), "and the lord's step")

-- in the tales' own rules and storages
ChaosTalesConfig, own.tales[#own.tales + 1] = nil, t
local T = dofile(C .. "tales_core.lua")
local M = type(T) == "table" and T or ChaosTales
eq(#M.problems(own), 0, "sound for tales_core.lua: " .. table.concat(M.problems(own), "; "))
eq(M.stateKey({slot = 40}), 7102120, "the first slot's state") eq(M.countKey({slot = 40}), 7102170, "its count")
eq(M.stateKey({slot = 89}), 7102169, "the last slot's state") eq(M.countKey({slot = 89}), 7102219, "the last count is inside the block")
eq(M.stateKey({slot = 39}), 7101579, "the old slots stay")
print("forge_hunts_test: " .. checks .. " checks passed (" .. _VERSION .. ")")
