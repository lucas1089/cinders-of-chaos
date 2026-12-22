-- Run from server/: luajit tests/mystic_debuff_icons_test.lua (CI runs luajit and lua5.3)
-- The Mystic line's debuffs (data/spells/chaos/_mysticline.lua ML.debuff) and the debuff icons (debuff_icons_core.lua
-- K.newSpellRows): the debuff's icon comes from its timer only (the axis kind), so Elemental Unravel 317 shows one icon (expose,
-- not curse as well) and Mind Fog 335 shows weaken; the cast marks only Mind Fog's 2 s confusion, and only on a common monster.
local checks = 0
local function ok(c, m)
	checks = checks + 1
	if not c then error(m or "check failed", 2) end
end
local function eq(a, b, m)
	checks = checks + 1
	if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end
end

dofile("data/scripts/chaos/new_spells_config.lua")
local N = ChaosNewSpells
N.spells, N.byId = {}, {}
dofile("data/scripts/chaos/new_spells_mystic_config.lua")
dofile("data/scripts/chaos/spell_shapes_core.lua")

-- ------------------------------------------------------------------------------------------------ a fake engine
function Position(x, y, z) return {x = x, y = y, z = z} end
CONST_ME_MAGIC_BLUE, CONST_ME_HITAREA = 1, 2
local function creature(id, opts)
	opts = opts or {}
	local c = {id = id, pos = Position(opts.x or 100, opts.y or 100, 7)}
	function c:getId() return self.id end
	function c:isPlayer() return opts.player == true end
	function c:isMonster() return opts.player ~= true end
	function c:getPlayer() return self end
	function c:getPosition() return Position(self.pos.x, self.pos.y, self.pos.z) end
	function c:getTarget() return nil end
	function c:getType() return {isBoss = function() return opts.boss == true end} end
	return c
end
local victims = {}
local dropped = {}
ChaosSpell = {
	fx = function() end,
	debuffTimer = function() end,
	slow = function() end,
	dropTarget = function(c) dropped[c:getId()] = true end,
}
AttackKit = {
	newFx = function() return nil end,
	shapeVictims = function() return victims end,
}
local marks = {}
ChaosDebuffIcons = {markCreature = function(id, kind, ms, src) marks[#marks + 1] = {id, kind, ms, src} end}

local realDofile = dofile
dofile = function(path)
	if path == "data/spells/scripts/chaos/_attackkit.lua" then return end
	return realDofile(path)
end
dofile("data/spells/chaos/_mysticline.lua")
dofile = realDofile
local ML = MysticLine

local me = creature(1, {player = true})
local mob = creature(500, {x = 101})
local boss = creature(501, {x = 102, boss = true})
victims = {mob, boss}

-- Elemental Unravel: the cast marks nothing; its one icon is the timer's
ok(ML.debuff("elemental_unravel", me), "Elemental Unravel casts")
eq(#marks, 0, "Elemental Unravel marks no icon of its own")

-- Mind Fog: confuse 2 s on the common monster only, never the spec's whole 6 s, never on a boss
marks = {}
ok(ML.debuff("mind_fog", me), "Mind Fog casts")
eq(#marks, 1, "Mind Fog marks one icon")
eq(marks[1][1], 500, "on the common monster")
eq(marks[1][2], "confuse", "the confusion")
eq(marks[1][3], N.spells.mind_fog.confuseMs, "for confuseMs")
eq(marks[1][3], 2000, "2 s")
ok(dropped[500] and not dropped[501], "the common monster lets go, the boss does not")

-- the icons of their timers: one kind each
local cfg = dofile("data/scripts/chaos/debuff_icons_config.lua")
ChaosDebuffIcons = nil
dofile("data/scripts/chaos/debuff_icons_core.lua")
local K = ChaosDebuffIcons
local rows = {}
for _, r in ipairs(K.newSpellRows(cfg, {N.byId[317], N.byId[335]}, N.subOf)) do
	rows[r[3]] = table.concat(r[2], ",")
end
eq(rows[317], "expose", "Elemental Unravel shows expose only")
eq(rows[335], "weaken", "Mind Fog's timer shows weaken")

print(string.format("mystic_debuff_icons_test: %d checks", checks))
