-- Run from the server/ folder: luajit tests/combat_feel_test.lua (also lua5.3). Combat feel (O872): the killing hit, the element
-- of a hit, the dissolve mode of every element, the overkill rule, the notes and the kill message fields; then the glue
-- (combat_feel.lua) on a mocked monster, fed through combat_fx.lua's health change event.
local checks, fails = 0, 0
local function eq(a, b, what)
	checks = checks + 1
	if a ~= b then
		fails = fails + 1
		print("FAIL " .. what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
	end
end

dofile("data/scripts/chaos/combat_feel_core.lua")
local C = ChaosCombatFeelCore
local cfg = dofile("data/scripts/chaos/combat_feel_config.lua")
local T = C.TYPES
local env = {} -- no engine globals: the core's own numbers

-- ---------------------------------------------------------------- elements
eq(C.elementOf(T.fire, env), "fire", "fire")
eq(C.elementOf(T.ice, env), "ice", "ice")
eq(C.elementOf(T.healing, env), nil, "a heal has no element")
eq(C.elementOf(0, env), nil, "none")
eq(C.elementOf(16, env), nil, "undefined damage")
eq(C.elementOf(T.fire, {COMBAT_FIREDAMAGE = 77}), nil, "the engine's numbers win")
eq(C.elementOf(77, {COMBAT_FIREDAMAGE = 77}), "fire", "the engine's fire")
local e, dmg = C.hitOf(-30, T.physical, -70, T.fire, env)
eq(e, "fire", "the bigger part names the hit") eq(dmg, 100, "the whole damage")
e, dmg = C.hitOf(90, T.physical, 10, T.energy, env)
eq(e, "physical", "positive numbers too") eq(dmg, 100, "sum")
eq(C.hitOf(50, T.healing, 0, 0, env), nil, "a heal is no hit")
eq(C.hitOf(0, T.fire, 0, 0, env), nil, "a zero hit")

-- every element of the engine has a mode the client draws, and every mode is a dissolve of cosmetics_config.lua
local cos = dofile("data/scripts/chaos/cosmetics_config.lua")
local known = {}
for _, m in ipairs(cos.dissolve.modes) do known[m] = true end
for key in pairs(T) do
	if key ~= "healing" then
		local m = C.modeOf(cfg, key, cos.dissolve.modes)
		eq(known[m], true, key .. " -> " .. tostring(m) .. " is a dissolve mode")
		eq(cfg.overkill.vfx[key] ~= nil, true, key .. " has an overkill burst")
	end
end
eq(known[cfg.fallback], true, "the fallback is a mode")
eq(C.modeOf(cfg, "fire"), "burn", "fire burns to ash")
eq(C.modeOf(cfg, "ice"), "frost", "ice shatters")
eq(C.modeOf(cfg, "energy"), "pixels", "energy disintegrates")
eq(C.modeOf(cfg, "earth"), "melt", "poison melts")
eq(C.modeOf(cfg, "death"), "vapour", "death fades to smoke")
eq(C.modeOf(cfg, "physical"), "ash", "physical collapses")
eq(C.modeOf(cfg, nil), cfg.fallback, "unknown: the fallback")
eq(C.modeOf(cfg, "earth", {"sand", "ash"}), "sand", "below pair 73: the next mode of the list")
eq(C.modeOf(cfg, "death", {"ash"}), cfg.fallback, "none known: the fallback")
eq(cfg.speed > 0 and cfg.speed <= 1, true, "the free death is never longer than the paid one")

-- ---------------------------------------------------------------- overkill
eq(C.isOverkill(cfg, 600, 100, 1000), true, "500 past the 100 left of 1000: half the max health")
eq(C.isOverkill(cfg, 599, 100, 1000), false, "just under")
eq(C.isOverkill(cfg, 50, 100, 1000), false, "no kill")
eq(C.isOverkill(cfg, 1000, 0, 30), false, "a critter under minMaxHealth")
eq(C.isOverkill(cfg, 1e9, 1, 0), false, "no max health")
eq(C.isOverkill(cfg, 0 / 0, 1, 100), false, "nan")

-- ---------------------------------------------------------------- notes
local st = C.newState()
eq(C.note(cfg, st, 10, 1, "fire", 50, 40, 100, 1000), true, "noted")
eq(C.note(cfg, st, 10, 1, nil, 50, 40, 100, 1000), false, "no element: nothing")
local n = C.take(cfg, st, 10, 1, 1500)
eq(n and n.e, "fire", "taken") eq(n and n.k, nil, "not overkill")
eq(C.take(cfg, st, 10, 1, 1500), nil, "taken once") eq(st.n, 0, "count back to 0")
C.note(cfg, st, 11, 1, "ice", 500, 40, 100, 1000)
eq(C.take(cfg, st, 11, 2, 1100), nil, "another killer") eq(st.n, 0, "dropped anyway")
C.note(cfg, st, 12, 1, "ice", 500, 40, 100, 1000)
eq(C.take(cfg, st, 12, 1, 1000 + cfg.noteMs + 1), nil, "too old")
C.note(cfg, st, 13, 1, "ice", 500, 40, 100, 1000)
eq(C.take(cfg, st, 13, 1, 1001).k, true, "overkill noted")
-- the cap: never more than maxNotes kept
local small = {noteMs = 3000, maxNotes = 10}
local st2 = C.newState()
for i = 1, 50 do C.note(small, st2, i, 1, "fire", 1, 10, 10, i) end
eq(st2.n <= 10, true, "the cap holds (" .. st2.n .. ")")
local real = 0
for _ in pairs(st2.notes) do real = real + 1 end
eq(real, st2.n, "the count is true")
eq(st2.notes[50] ~= nil, true, "the newest is kept")
C.prune(small, st2, 1e9)
eq(st2.n, 0, "old notes go")

-- ---------------------------------------------------------------- the message
local vfx = {frost_nova = {id = 454, dx = 1, dy = 1}, fire_explosion = {id = 453, dx = 0, dy = 0}}
local msg = {action = "kdis", data = {i = 5, m = "frost", t = 3, v = {id = 9}, p = {id = 8}}}
C.decorate(cfg, msg, {e = "ice", k = true}, 77, true, vfx)
local d = msg.data
eq(d.w, 77, "killer") eq(d.f, 1, "free") eq(d.t, nil, "no tint") eq(d.v, nil, "no plain effect") eq(d.p, nil, "no overlay")
eq(d.e, "ice", "element") eq(d.k, 1, "overkill") eq(d.b.id, 454, "burst id") eq(d.b.dx, 1, "burst shift") eq(d.s, cfg.speed, "speed")
msg = {action = "kdis", data = {i = 5, m = "sand", v = {id = 9}}}
C.decorate(cfg, msg, {e = "fire"}, 77, false, vfx)
eq(msg.data.f, nil, "paid: not free") eq(msg.data.v.id, 9, "paid keeps its plain effect") eq(msg.data.b, nil, "no overkill no burst")
msg = {action = "kdis", data = {}}
C.decorate(cfg, msg, {e = "fire", k = true}, 1, true, vfx)
eq(msg.data.b.id, 453, "fire burst") eq(msg.data.b.dx, nil, "a zero shift is left out")
C.decorate(cfg, msg, {e = "holy", k = true}, 1, true, {})
eq(msg.data.b, nil, "an unknown effect: no burst")
eq(C.decorate(cfg, nil, nil, 1, true), nil, "no message")

-- ---------------------------------------------------------------- glue: combat_fx.lua's event feeds combat_feel.lua
local clock = 100000
os.mtime = function() return clock end
COMBAT_NONE, COMBAT_PHYSICALDAMAGE, COMBAT_FIREDAMAGE, COMBAT_ICEDAMAGE, COMBAT_HEALING = 0, 1, 8, 512, 128
local registry = {}
function CreatureEvent(name) local o = {}; function o:register() registry[name] = o end; return o end
EventCallback = setmetatable({}, {__newindex = function(t, k, v) rawset(t, k, v) end})
function EventCallback:register() end
Game = {getSpectators = function() return {} end}
function Position(x, y, z) return {x = x, y = y, z = z, sendMagicEffect = function() end} end
dofile("data/scripts/chaos/combat_feel.lua")
dofile("data/scripts/chaos/combat_fx.lua")
local F = ChaosCombatFeel
local function mob(id, health, maxHealth)
	return {getId = function() return id end, getPosition = function() return Position(10, 10, 7) end,
		isPlayer = function() return false end, isMonster = function() return true end,
		getHealth = function() return health end, getMaxHealth = function() return maxHealth end}
end
local hero = {getId = function() return 1 end, isPlayer = function() return true end, getPosition = function() return Position(9, 10, 7) end,
	getStorageValue = function() return -1 end, isMonster = function() return false end}
local ev = registry.ChaosCombatFx
local monster = mob(500, 60, 200)
local a, b = ev.onHealthChange(monster, hero, -180, COMBAT_FIREDAMAGE, 0, COMBAT_NONE, 1, false)
eq(a, -180, "the hit is not changed") eq(b, COMBAT_FIREDAMAGE, "nor its type")
n = F.take(monster, hero)
eq(n and n.e, "fire", "combat_fx noted the killing fire hit") eq(n and n.k, true, "120 past the 60 left of 200: overkill")
ev.onHealthChange(monster, hero, 50, COMBAT_HEALING, 0, COMBAT_NONE, 1, false)
eq(F.take(monster, hero), nil, "a heal is no killing hit")
ev.onHealthChange(monster, monster, -50, COMBAT_FIREDAMAGE, 0, COMBAT_NONE, 1, false)
eq(F.take(monster, monster), nil, "a monster's hit is not noted")
local hurtPlayer = mob(600, 10, 10)
hurtPlayer.isMonster = function() return false end
eq(F.noteHit(hurtPlayer, hero, -50, COMBAT_FIREDAMAGE, 0, 0), false, "a player target is not noted (PvP has no death look)")
F.config.enabled = false
eq(F.noteHit(monster, hero, -50, COMBAT_FIREDAMAGE, 0, 0), false, "off: nothing noted")
F.config.enabled = true

print(string.format("combat_feel_test: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
