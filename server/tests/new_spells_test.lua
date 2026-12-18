-- new_spells_test.lua: the reservation of the new spells of every class (O982 lot 0, docs/NOVAS_MAGIAS.md 10.1): the id blocks,
-- slots, levels and cooldown rungs of data/scripts/chaos/new_spells_config.lua, the registry a lot fills, the sub ids and storage
-- keys no other system uses, and the line markers of spells_chaos.xml. Run from server/: luajit tests/new_spells_test.lua
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("new_spells_test", "find")
package.path = "./?.lua;" .. package.path

local checks = 0
local function ok(cond, msg)
	checks = checks + 1
	if not cond then error(msg, 2) end
end
local function eq(a, b, msg)
	checks = checks + 1
	if a ~= b then error(msg .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

ChaosNewSpells = nil
dofile("data/scripts/chaos/new_spells_config.lua")
local N = ChaosNewSpells

-- ------------------------------------------------------------------------------------------------ the blocks
eq(N.FIRST_ID, 256, "the first id")
eq(N.LAST_ID, 444, "the last id")
local count, starts = 0, {}
for name, c in pairs(N.classes) do
	count = count + 1
	starts[#starts + 1] = c.first
	ok(N.lines[c.line], name .. ": its line exists")
	ok(c.tier == "start" or c.tier == "advanced", name .. ": tier")
	ok((c.tier == "start") == (c.line == name), name .. ": a starting class is its own line")
	eq(N.startOf(name), c.line, name .. ": startOf")
end
eq(count, 21, "21 classes")
table.sort(starts)
for i, s in ipairs(starts) do
	eq(s, 256 + (i - 1) * 9, "the blocks follow each other")
end
eq(N.classOf(255), nil, "255 is no block")
eq(N.classOf(445), nil, "445 is no block")
local cls, slot = N.classOf(256)
ok(cls == "Warrior" and slot == "A1", "256 is the Warrior's A1")
cls, slot = N.classOf(444)
ok(cls == "Sentinel" and slot == "heal", "444 is the Sentinel's heal")
eq(N.idOf("Warrior", "heal"), 264, "idOf")
eq(N.idOf("Templar", "A5"), 422, "idOf Templar A5")
eq(N.idOf("Nobody", "A1"), nil, "idOf of no class")
eq(N.idOf("Warrior", "nothing"), nil, "idOf of no slot")
for id = N.FIRST_ID, N.LAST_ID do
	local c, s = N.classOf(id)
	ok(c and s, "every id has a class: " .. id)
	eq(N.idOf(c, s), id, "idOf inverts classOf at " .. id)
	ok(type(N.levelOf(id)) == "number", "every id has a level: " .. id)
	eq(N.subOf(id), 9820000 + id, "sub id of " .. id)
end
eq(N.levelOf(256), 12, "Warrior A1 level")
eq(N.levelOf(269), 700, "Juggernaut A5 level 700")
eq(N.levelOf(262), 45, "Warrior buff level")
eq(N.rungOf(256), 4000, "A1 rung")
eq(N.rungOf(260), 45000, "A5 rung: the ultimate")
eq(N.rungOf(261), nil, "an aura has no rung")

-- ------------------------------------------------------------------------------------------------ the art blocks
local fx, ms = {}, {}
for _, line in ipairs(N.LINE_ORDER) do
	local l = N.lines[line]
	eq(l.fx[2] - l.fx[1] + 1, 64, line .. ": 64 effects")
	eq(l.missiles[2] - l.missiles[1] + 1, 8, line .. ": 8 missiles")
	fx[#fx + 1] = l.fx
	ms[#ms + 1] = l.missiles
end
eq(fx[1][1], N.FX_BEFORE + 1, "the effects start after pair 120")
eq(ms[1][1], N.MISSILES_BEFORE + 1, "the missiles start after pair 120")
for i = 2, #fx do
	eq(fx[i][1], fx[i - 1][2] + 1, "effect blocks follow each other")
	eq(ms[i][1], ms[i - 1][2] + 1, "missile blocks follow each other")
end
eq(fx[#fx][2], 9756, "the last effect")
eq(ms[#ms][2], 419, "the last missile")

-- ------------------------------------------------------------------------------------------------ the registry
eq(#N.validate(), 0, "the registry of the lots merged so far is sound")
local saved, savedById = N.spells, N.byId
N.spells, N.byId = {}, {}
N.register({
	w_a1 = {id = 256, cooldown = 4000},
	w_aura = {id = 261, slot = "aura", kind = "damageTaken", value = 0.05, radius = 3},
	w_debuff = {id = 263},
})
eq(N.spells.w_a1.key, "w_a1", "register sets the key")
ok(N.byId[261] == N.spells.w_aura, "byId")
eq(#N.validate(), 0, "a sound registry")
eq(#N.ofKind("attack"), 1, "ofKind attack")
eq(#N.ofKind("aura"), 1, "ofKind aura")
eq(#N.ofKind("debuff"), 1, "ofKind debuff by the id's slot")
eq(#N.ofKind("heal"), 0, "ofKind heal")
N.register({
	bad_out = {id = 500},
	bad_slot = {id = 257, slot = "aura"},
	bad_cd = {id = 258, cooldown = 3000},
	dup = {id = 256},
})
local bad = N.validate()
eq(#bad, 4, "out of block, wrong slot, wrong rung, the duplicate: " .. table.concat(bad, "; "))

-- load: a line config that exists is run, one that fails is named, not raised
N.spells, N.byId = {}, {}
local ran = {}
local found = N.load(function(path) ran[#ran + 1] = path end)
for _, p in ipairs(ran) do ok(p:find("^data/scripts/chaos/new_spells_%l+_config%.lua$"), "load runs a line config path") end
eq(#found, #ran, "every config found ran")
N.spells, N.byId = saved, savedById

-- ------------------------------------------------------------------------------------------------ no other system uses the sub ids or keys
local function lines(cmd)
	local out = {}
	local h = io.popen(cmd)
	for l in h:lines() do out[#out + 1] = l end
	h:close()
	POSIX.found(#out, "the listed files")
	return out
end
for _, file in ipairs(lines("find data -name '*.lua'")) do
	if not file:find("new_spells") then
		local f = io.open(file, "r")
		local text = f:read("*a")
		f:close()
		for n in text:gmatch("%f[%d](%d%d%d%d%d%d%d)%f[%D]") do
			local v = tonumber(n)
			ok(not (v >= 9820000 and v <= 9820444), file .. " uses " .. n .. ", a sub id of the new spells")
			ok(not (v >= 7103400 and v <= 7103409), file .. " uses " .. n .. ", a storage key of the new spells")
		end
	end
end

-- ------------------------------------------------------------------------------------------------ the line markers of spells_chaos.xml
local f = io.open("data/spells/chaos/spells_chaos.xml", "r")
local xml = f:read("*a")
f:close()
local outer = xml:match("<!%-%- BEGIN new spells %(O982.-%-%->(.-)<!%-%- END new spells %-%->")
ok(outer, "the new spells block of spells_chaos.xml")
for _, line in ipairs(N.LINE_ORDER) do
	local body = outer:match("<!%-%- BEGIN new spells " .. line .. " line.-%-%->(.-)<!%-%- END new spells " .. line .. " line %-%->")
	ok(body, line .. ": its markers")
	for id in body:gmatch('spellid="(%d+)"') do
		local c = N.classOf(tonumber(id))
		ok(c and N.classes[c].line == line, line .. ": spell id " .. id .. " belongs to its line")
	end
end
for id in xml:gmatch('spellid="(%d+)"') do
	local v = tonumber(id)
	if v >= N.FIRST_ID then
		ok(outer:find('spellid="' .. id .. '"', 1, true), "spell id " .. id .. " is inside the new spells block")
	end
end

print("new_spells_test: " .. checks .. " checks ok")
