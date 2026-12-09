-- Run from the server/ folder: luajit tests/rotation_rites_test.lua (and lua5.3; CI runs both). No engine.
-- The rotation keystones (O873 item 6, rotation_rites_core.lua): Narrow Rite and Echoing Rite.
--   * the shipped config: off, numbers in range, a row for all 21 classes, node ids after 708 and not in the tree yet;
--   * the rules with the system switched on in a copy: flags, cooldowns, the Narrow price, the echo and its guard;
--   * off means nothing changes;
--   * the engine glue (rotation_rites.lua) on a mocked engine: the cooldown event and the echo with the keystone guard.
local checks, failures = 0, 0
local function check(cond, label)
	checks = checks + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label) check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

dofile("data/scripts/chaos/rotation_rites_core.lua")
local R, cfg = ChaosRotationRitesCore, ChaosRotationRitesConfig

-- ------------------------------------------------------------------------------------------------ the shipped config
eq(cfg.enabled, false, "the rites ship off (owner places the nodes)")
eq(#R.check(cfg), 0, "config problems: " .. table.concat(R.check(cfg), "; "))
local classes = {"warrior", "juggernaut", "berserker", "ranger", "deadeye", "beastmaster", "mystic", "elementalist",
	"illusionist", "thief", "ninja", "samurai", "necromancer", "lich", "bonelord", "monk", "shadowfist", "ironsage",
	"templar", "inquisitor", "sentinel"}
for _, k in ipairs(classes) do
	check(cfg.classes[k] ~= nil, "row for " .. k)
end
eq(cfg.narrow.cooldown, 0.60, "Narrow Rite: -40% cooldown")
for _, n in ipairs(cfg.nodes) do
	check(n.id > 708, "node id after round 4: " .. n.id)
end
-- the nodes are reserved, not placed: no old tree or build code can hold them
local tree = io.open("data/scripts/chaos/passivetree_data.lua"):read("*a")
for _, n in ipairs(cfg.nodes) do
	check(not tree:find("%[" .. n.id .. "%]%s*=") and not tree:find("id%s*=%s*" .. n.id .. "[^%d]"), "node " .. n.id .. " not in the tree yet")
end

-- ------------------------------------------------------------------------------------------------ off: nothing changes
local both = {[cfg.narrow.flag] = 1, [cfg.echo.flag] = 1}
local f = R.flagsOf(both)
check(not f.narrow and not f.echo, "off: no flag")
eq(R.cooldown({narrow = true, echo = true}, "warrior", cfg.classes.warrior.triad[1], 10000), 10000, "off: cooldown kept")
eq(R.hitFactor({narrow = true}, "warrior", 1, true), 1, "off: no price")
eq(R.echoShare({echo = true}, "warrior", cfg.classes.warrior.echo, true, 0), nil, "off: no echo")

-- ------------------------------------------------------------------------------------------------ on (a copy)
local on = {}
for k, v in pairs(cfg) do on[k] = v end
on.enabled = true
on.classes = {
	test = {triad = {10, 11, 12}, other = 0.8, echo = 10, share = 0.5},
}
f = R.flagsOf(both, on)
check(f.narrow and f.echo, "on: both flags")
f = R.flagsOf({[on.narrow.flag] = 1}, on)
check(f.narrow and not f.echo, "on: Narrow only")
check(not R.flagsOf(nil, on).narrow, "no bonuses: no flag")

eq(R.cooldown({narrow = true}, "test", 11, 10000, on), 6000, "Narrow: a triad spell x0.60")
eq(R.cooldown({narrow = true}, "test", 13, 10000, on), 10000, "Narrow: another spell kept")
eq(R.cooldown({echo = true}, "test", 10, 10000, on), 14000, "Echoing: the echo spell x1.40")
eq(R.cooldown({narrow = true, echo = true}, "test", 10, 10000, on), 8400, "both on one spell")
eq(R.cooldown({narrow = true}, "nobody", 11, 10000, on), 10000, "no class row: kept")
eq(R.cooldown({narrow = true}, "test", 11, 0, on), 0, "no cooldown stays none")
check(R.inTriad("test", 12, on) and not R.inTriad("test", 13, on), "inTriad")

eq(R.hitFactor({narrow = true}, "test", 13, true, on), 0.8, "Narrow price on another spell")
eq(R.hitFactor({narrow = true}, "test", 11, true, on), 0.8, "Narrow price on the triad too")
eq(R.hitFactor({narrow = true}, "test", 11, false, on), 1, "not an attack: no price")
eq(R.hitFactor({narrow = true}, "test", nil, true, on), 1, "no spell: no price")
eq(R.hitFactor({echo = true}, "test", 11, true, on), 1, "Echoing alone: no price")

eq(R.echoShare({echo = true}, "test", 10, true, 0, on), 0.5, "the echo spell echoes")
eq(R.echoShare({echo = true}, "test", 11, true, 0, on), nil, "another spell does not")
eq(R.echoShare({echo = true}, "test", 10, true, 1, on), nil, "an echo never echoes")
eq(R.echoShare({echo = true}, "test", 10, false, 0, on), nil, "a heal does not echo")
eq(R.echoAmount(-101, 0.5), -50, "echo amount keeps the sign, toward zero")
eq(R.echoAmount(0, 0.5), 0, "nothing to echo")

local badCfg = {narrow = {cooldown = 1.2}, echo = {cooldown = 0.5, delayMs = 0},
	classes = {x = {triad = {1}, other = 1.5, share = 0}}, nodes = {{id = 1}, {id = 1}}}
check(#R.check(badCfg) >= 7, "check finds every problem: " .. #R.check(badCfg))

-- ------------------------------------------------------------------------------------------------ engine glue (mocked)
local registered = {}
CreatureEvent = function(name)
	local ev = {name = name}
	function ev:register() registered[name] = self end
	return ev
end
COMBAT_HEALING, CONST_ME_NONE, ORIGIN_SPELL, COMBAT_FIREDAMAGE = 128, 0, 3, 8
Chaos = {classes = {ids = {test = 99}}}
local pending = {}
addEvent = function(fn, ms) pending[#pending + 1] = {fn = fn, ms = ms} end
local dealt = {}
doTargetCombat = function(a, t, ctype, mn, mx, eff, origin)
	dealt[#dealt + 1] = {ctype = ctype, amount = mn, depth = ChaosKeystones.depth, origin = origin}
	return true
end
local function mockCreature(id, voc)
	local c = {}
	function c:getId() return id end
	function c:getHealth() return 100 end
	function c:getVocation() return {getId = function() return voc end} end
	return c
end
local player, target = mockCreature(1, 99), mockCreature(2, 0)
Player = function(id) return id == 1 and player or nil end
Creature = function(id) return id == 2 and target or nil end
dofile("data/lib/chaos_spell_events.lua")
dofile("data/scripts/chaos/rotation_rites.lua")
local M = ChaosRotationRites
R.cfg = on
ChaosPassiveTree.listeners[#ChaosPassiveTree.listeners](player, both)
eq(ChaosSpellEvents.onSpellCooldown and ChaosSpellEvents.onSpellCooldown(player, "x", 11, "attack", true, "spell", 10000)
	or R.cooldown(M.flags[1], "test", 11, 10000), 6000, "the cooldown event shortens a triad spell")
eq(M.hitFactor(player, 13, COMBAT_FIREDAMAGE), 0.8, "glue: Narrow price")
eq(M.hitFactor(player, 13, COMBAT_HEALING), 1, "glue: a heal has no price")
M.onHit(player, target, -200, COMBAT_FIREDAMAGE, 10)
eq(#pending, 1, "an echo is scheduled")
eq(pending[1] and pending[1].ms, on.echo.delayMs, "after delayMs")
pending[1].fn()
eq(#dealt, 1, "the echo is dealt")
eq(dealt[1] and dealt[1].amount, -100, "half the hit")
eq(dealt[1] and dealt[1].depth, 1, "with the keystone guard up")
eq(ChaosKeystones.depth, 0, "the guard comes down")
M.onHit(player, target, -200, COMBAT_FIREDAMAGE, 11)
eq(#pending, 1, "no echo for another spell")
registered.ChaosRotationRitesLogout.onLogout(player)
eq(M.flags[1], nil, "logout forgets the rites")
R.cfg = cfg
eq(M.hitFactor(player, 13, COMBAT_FIREDAMAGE), 1, "shipped config: off")

print(string.format("rotation_rites_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
