-- Run from the server/ folder: luajit tests/rotation_rites_test.lua (and lua5.3; CI runs both). No engine.
-- The rotation keystones (O873 item 6, rotation_rites_core.lua): Narrow Rite and Echoing Rite.
--   * the shipped config: on (owner 2026-12-09), numbers in range, a row for all 21 classes, node ids after 708 and placed
--     in the tree (server data and the client tooltips, the numbers of the tooltip against the config);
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
eq(cfg.enabled, true, "the rites are on (owner 2026-12-09: the nodes are placed)")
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
-- the nodes are placed: each a keystone node of its flag, a side branch of a path notable every class reaches, open to
-- the 21 classes of the config, after the last node of before (708)
dofile("data/scripts/chaos/passivetree_data.lua")
dofile("data/scripts/chaos/passivetree_core.lua")
local tree = ChaosPassiveTreeData
local PARENT = {[709] = 290, [710] = 210}
for _, n in ipairs(cfg.nodes) do
	local node = tree.nodes[n.id]
	check(node ~= nil, "node " .. n.id .. " is in the tree")
	if node then
		eq(node.s and node.s[n.flag], 1, "node " .. n.id .. " carries " .. n.flag)
		eq(#node.n, 1, "node " .. n.id .. " is a leaf")
		eq(node.n[1], PARENT[n.id], "node " .. n.id .. " hangs off its parent")
		eq(ChaosPassiveTreeCore.keystoneKind(node), "rite", "node " .. n.id .. " is a keystone of the kind rite")
		check(tree.nodes[PARENT[n.id]].c == nil, "the parent of " .. n.id .. " is open to every class")
		for _, k in ipairs(classes) do
			check(node.c and node.c[k], "node " .. n.id .. " open to " .. k)
		end
	end
end
check(cfg.nodes[1].flag == cfg.narrow.flag and cfg.nodes[2].flag == cfg.echo.flag, "node flags match the rules' flags")
-- the client tooltips say the config's numbers
local TD = "../client/overlay/modules/game_passivetree/treedata/nodes.lua"
local fh = io.open(TD)
if fh then
	fh:close()
	dofile(TD)
	local cn = getTreeNodes()
	local lo, hi, slo, shi = 1, 0, 1, 0
	for _, row in pairs(cfg.classes) do
		lo, hi = math.min(lo, row.other), math.max(hi, row.other)
		slo, shi = math.min(slo, row.share), math.max(shi, row.share)
	end
	local function pct(x) return string.format("%d%%", math.floor(x * 100 + 0.5)) end
	local narrow = table.concat(cn[709].stats, " ")
	check(narrow:find(pct(1 - cfg.narrow.cooldown) .. " sooner", 1, true), "Narrow tooltip: " .. pct(1 - cfg.narrow.cooldown) .. " sooner")
	check(narrow:find(pct(1 - hi) .. " to " .. pct(1 - lo) .. " less", 1, true), "Narrow tooltip: " .. pct(1 - hi) .. " to " .. pct(1 - lo) .. " less")
	local echo = table.concat(cn[710].stats, " ")
	check(echo:find(string.format("%g s after", cfg.echo.delayMs / 1000), 1, true), "Echo tooltip: the delay")
	check(echo:find(pct(slo) .. " to " .. pct(shi), 1, true), "Echo tooltip: " .. pct(slo) .. " to " .. pct(shi))
	check(echo:find(pct(cfg.echo.cooldown - 1) .. " longer", 1, true), "Echo tooltip: cooldown " .. pct(cfg.echo.cooldown - 1) .. " longer")
	eq(cn[709].customStats.rtNarrowRite, 1, "client 709 flag")
	eq(cn[710].customStats.rtEchoRite, 1, "client 710 flag")
	check(cn[709].isKeystone and cn[710].isKeystone, "the client marks both keystones")
end

-- ------------------------------------------------------------------------------------------------ off: nothing changes
local both = {[cfg.narrow.flag] = 1, [cfg.echo.flag] = 1}
local off = {}
for k, v in pairs(cfg) do off[k] = v end
off.enabled = false
local f = R.flagsOf(both, off)
check(not f.narrow and not f.echo, "off: no flag")
eq(R.cooldown({narrow = true, echo = true}, "warrior", cfg.classes.warrior.triad[1], 10000, off), 10000, "off: cooldown kept")
eq(R.hitFactor({narrow = true}, "warrior", 1, true, off), 1, "off: no price")
eq(R.echoShare({echo = true}, "warrior", cfg.classes.warrior.echo, true, 0, off), nil, "off: no echo")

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
-- the combat log rows (keystone_labels_config.lua rtNarrowRite / rtEchoRite): a note of the price, the echo run under its flag
local notes, runs = {}, {}
ChaosKeystoneLabels = {
	note = function(p, flag, amount) notes[#notes + 1] = {flag = flag, amount = amount}; return true end,
	run = function(flag, fn, ...) runs[#runs + 1] = flag; return fn(...) end,
}
eq(M.hitFactor(player, 13, COMBAT_FIREDAMAGE, -500), 0.8, "glue: Narrow price with the hit")
eq(#notes, 1, "the price is noted")
eq(notes[1] and notes[1].flag, "rtNarrowRite", "under the Narrow Rite row")
eq(notes[1] and notes[1].amount, 100, "the price of a 500 hit at x0.80")
M.hitFactor(player, 13, COMBAT_FIREDAMAGE, 0)
eq(#notes, 1, "no note for an empty secondary hit")
M.hitFactor(player, 13, COMBAT_HEALING, -500)
eq(#notes, 1, "no note for a heal")
local labelsCfg = dofile("data/scripts/chaos/keystone_labels_config.lua")
eq(labelsCfg.flags.rtNarrowRite and labelsCfg.flags.rtNarrowRite.kind, "k", "Narrow Rite: a note row")
eq(labelsCfg.flags.rtEchoRite and labelsCfg.flags.rtEchoRite.kind, "p", "Echoing Rite: a row of its own hits")
eq(M.hitFactor(player, 13, COMBAT_HEALING), 1, "glue: a heal has no price")
M.onHit(player, target, -200, COMBAT_FIREDAMAGE, 10)
eq(#pending, 1, "an echo is scheduled")
eq(pending[1] and pending[1].ms, on.echo.delayMs, "after delayMs")
pending[1].fn()
eq(#dealt, 1, "the echo is dealt")
eq(dealt[1] and dealt[1].amount, -100, "half the hit")
eq(dealt[1] and dealt[1].depth, 1, "with the keystone guard up")
eq(runs[1], "rtEchoRite", "the echo is dealt under the Echoing Rite row")
eq(ChaosKeystones.depth, 0, "the guard comes down")
M.onHit(player, target, -200, COMBAT_FIREDAMAGE, 11)
eq(#pending, 1, "no echo for another spell")
ChaosKeystoneLabels = nil
M.onHit(player, target, -200, COMBAT_FIREDAMAGE, 10)
pending[2].fn()
eq(#dealt, 2, "without the combat log the echo is still dealt")
table.remove(pending)
registered.ChaosRotationRitesLogout.onLogout(player)
eq(M.flags[1], nil, "logout forgets the rites")
R.cfg = cfg
eq(M.hitFactor(player, 13, COMBAT_FIREDAMAGE), 1, "after the logout: no price")

-- /reload scripts (O1168): the listener of the first load stays the only one
do
	local n = #ChaosPassiveTree.listeners
	dofile("data/scripts/chaos/rotation_rites.lua")
	eq(#ChaosPassiveTree.listeners, n, "a script reload adds no second tree listener")
end

print(string.format("rotation_rites_test: %d checks, %d failures", checks, failures))
os.exit(failures == 0 and 0 or 1)
