-- mega5_fx_test.lua: the five spell effects and three stock projectiles of the purchased Vol. 5 set (O1060, client pair 122;
-- data/lib/chaos_mega5_fx.lua and its generated data/lib/chaos_mega5_fx_ids.lua): the pair gate, the rows against the spells
-- they serve (names, tags, a play long enough for a `once` zone or ultimate), the in-place missiles against the engine map of
-- data/lib/chaos_pack29_vfx.lua, and the new spell door (data/lib/chaos_new_spell_fx.lua) sending them ahead of every layer.
-- Run from server/: luajit tests/mega5_fx_test.lua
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

ChaosMega5FxIds = nil
dofile("data/lib/chaos_mega5_fx_ids.lua")
local I = ChaosMega5FxIds
eq(I.pair, 122, "the ids file is of pair 122")
eq(I.first, 10438, "after the 10,437 effects of pair 121 and the Vol. 4 step")

-- the spells of the new lines, by their effect name
ChaosNewSpells = nil
dofile("data/scripts/chaos/new_spells_config.lua")
ChaosNewSpells.load()
local byFx = {}
for _, s in pairs(ChaosNewSpells.spells) do
	if s.nsfx then byFx[s.nsfx] = s end
end
local tags = {}
for line in io.lines("data/spells/spell_fx_elements.csv") do
	local id, name, el = line:match("^(%d+),([^,]*),(%a+)$")
	if id then tags[tonumber(id)] = {name = name, el = el} end
end
local want = {nsf_necromancer_plague_pit = 366, nsf_necromancer_eternal_winter = 377, nsf_thief_caltrops = 339,
	nsf_thief_serpent = 348, nsf_thief_footsteps = 351}
local n, seen = 0, {}
for name, e in pairs(I.effects) do
	n = n + 1
	local s = byFx[name]
	ok(s and want[name] == s.id, name .. ": the effect name of spell " .. tostring(want[name]))
	ok(e.id >= I.first and e.id < I.first + I.count and not seen[e.id], name .. ": its own new id")
	seen[e.id] = true
	ok(tags[e.id] and tags[e.id].name == e.fx and tags[e.id].el == e.el, name .. ": tagged in spell_fx_elements.csv")
	-- a `once` effect is sent on the first step only: its art must last the spell (zone pulses, the last phase of an ultimate)
	if e.once then
		local life = 0
		if s.shape == "zone" then
			life = s.pulses * s.pulseMs
		elseif s.shape == "phased" then
			life = s.phases[#s.phases].atMs + 500
		end
		ok(life > 0, name .. ": once only on a zone or a phased ultimate")
		ok(e.ms >= life, name .. ": plays " .. e.ms .. " ms, the spell lasts " .. life)
	end
	if e.centre then
		ok(e.once and s.shape == "zone", name .. ": centred once on a zone")
	end
end
eq(n, 5, "five spells")

local stock = {CONST_ANI_BOLT = 2, CONST_ANI_POWERBOLT = 14, CONST_ANI_ARROW = 3}
local m = 0
for name, r in pairs(I.missiles) do
	m = m + 1
	eq(stock[r.stock], r.id, name .. ": rebuilt in place at its stock id")
	ok(r.dx == 1 and r.dy == 1, name .. ": a 3 x 3 sent at (1, 1)")
end
eq(m, 3, "three missiles")
ChaosPack29Vfx = nil
dofile("data/lib/chaos_pack29_vfx.lua")
for key, id in pairs(stock) do
	local name = ChaosPack29Vfx.missiles[key]
	ok(name and I.missiles[name] and I.missiles[name].id == id, key .. ": the engine map names its in-place art")
end

-- the gate
ChaosMega5Fx = nil
local C = dofile("data/lib/chaos_mega5_fx.lua")
eq(C.parsePair("chaosClientPair = 122 -- x"), 122, "parsePair")
C.ON = false
ok(C.spell("nsf_thief_caltrops") == nil, "below pair 122: no row")
ChaosVfxMissile = {}
eq(C.register(), 0, "below pair 122: no missile name")
ok(next(C.stockNames()) == nil, "below pair 122: no stock name")
C.ON = true
ok(C.spell("nsf_thief_caltrops").centre == true, "pair 122: the row")
ok(C.spell("nsf_nothing") == nil and C.spell(nil) == nil, "an unknown name")
eq(C.register(), 3, "pair 122: three missile names")
eq(ChaosVfxMissile.m5_wpn_crossbow_bolt.id, 2, "the crossbow bolt is missile 2")
eq(C.stockNames().CONST_ANI_POWERBOLT, "m5_wpn_ballista_bolt", "the power bolt")

-- the new spell door: Vol. 5 ahead of the O993 pick, only from pair 122
ChaosNewSpellFx = nil
local D = dofile("data/lib/chaos_new_spell_fx.lua")
ChaosNewSpellPackIds = nil
dofile("data/lib/chaos_new_spell_pack_ids.lua")
local sent = {}
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function(self, id) sent[#sent + 1] = {id = id, x = self.x, y = self.y} end}
end
D.ON = true
C.ON = false
ok(D.at({x = 100, y = 100, z = 7}, "nsf_thief_caltrops") and sent[1].id == ChaosNewSpellPackIds.effects.nsf_thief_caltrops.id,
	"below pair 122: the O993 pick")
ok(D.plan("nsf_thief_caltrops") == nil, "below pair 122: no send rule")
C.ON = true
ok(D.at({x = 100, y = 100, z = 7}, "nsf_thief_caltrops") and sent[2].id == I.effects.nsf_thief_caltrops.id and sent[2].x == 101,
	"pair 122: the Vol. 5 effect at its offset")
local plan = D.plan("nsf_thief_caltrops")
ok(plan and plan.once and plan.centre, "pair 122: once, centre")
-- O1060 review: Plague Pit sends one 2 x 2 pool on the middle tile, not nine overlapping pools; the damage keeps every tile
plan = D.plan("nsf_necromancer_plague_pit")
ok(plan and plan.once and plan.centre, "Plague Pit: once, centre")
eq(I.effects.nsf_necromancer_plague_pit.dx, 0, "Plague Pit: the 2 x 2 pool sent at (0, 0)")
ok(D.plan("nsf_necromancer_eternal_winter") and not D.plan("nsf_necromancer_eternal_winter").centre,
	"Eternal Winter: still on every tile")
ok(D.plan("nsf_thief_serpent") == nil and D.plan("nsf_thief_drip") == nil, "no rule for a name sent on every tile")
ok(D.at({x = 100, y = 100, z = 7}, "nsf_thief_footsteps") and sent[3].id == I.effects.nsf_thief_footsteps.id,
	"Silent Step: the stealth smoke, a new id (not 9516 or 7918)")
D.M5 = false
ok(D.at({x = 100, y = 100, z = 7}, "nsf_thief_caltrops") and sent[4].id == ChaosNewSpellPackIds.effects.nsf_thief_caltrops.id,
	"the switch off: the O993 pick again")
ok(D.plan("nsf_thief_caltrops") == nil, "the switch off: no send rule")
D.M5 = true
D.ON = false
ok(not D.at({x = 100, y = 100, z = 7}, "nsf_thief_caltrops") and D.plan("nsf_thief_caltrops") == nil, "below pair 121 nothing")


-- owner 2026-12-26: from pair 127 Plague Pit and Caltrop Scatter send the redrawn 3 x 3 effects; below it, the pair 122 ones
C.ON = true
C.ON_FIX = false
eq(C.spell("nsf_necromancer_plague_pit").id, 10438, "below pair 127: the pair 122 pool")
C.ON_FIX = true
for name, id in pairs({nsf_necromancer_plague_pit = 10443, nsf_thief_caltrops = 10444}) do
	local r = C.spell(name)
	eq(r.id, id, name .. ": the redrawn effect")
	ok(r.once and r.centre and r.dx == 1 and r.dy == 1, name .. ": 3 x 3 on the centre tile, sent once")
end
eq(C.spell("nsf_thief_serpent").id, 10441, "the other Vol. 5 names stay")
C.ON_FIX = false

print("mega5_fx_test: " .. checks .. " checks ok")
