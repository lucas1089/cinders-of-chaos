-- Run from the server/ folder: luajit tests/debuff_icons_test.lua (no engine needed; CI runs it with luajit and lua5.3)
-- Covers the debuff icons under the monsters' health bars (O944; data/scripts/chaos/debuff_icons_core.lua, _config.lua,
-- debuff_icons.lua, the hooks in monster_defence.lua and item_mods.lua): the opcode (free), the kinds held to the client
-- list, marks and owners, merge by kind, the watcher's view (own first, cap), what a watcher is told (only changes, the
-- end slack), batches, the hello answer, and the glue on a mocked engine (only a client that said hello is told, monsters
-- only, only changes, a tick names the owner, a monster that leaves the view is cleared).
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("debuff_icons_test", "ls")
dofile("data/scripts/chaos/chaos_constants.lua")
local boxes = {}
json = {
	encode = function(t) boxes[#boxes + 1] = t; return "#" .. #boxes end,
	decode = function(s) return boxes[tonumber(s:sub(2))] end,
}

local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what)
	ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end
local function readFile(path)
	local f = io.open(path, "r")
	if not f then return nil end
	local s = f:read("*a")
	f:close()
	return s
end

-- ------------------------------------------------------------------ the opcode
eq(ChaosOpcodes.debuffIcons, 185, "opcode 185")
local seen = {}
for name, v in pairs(ChaosOpcodes) do
	ok(seen[v] == nil, "opcode " .. tostring(v) .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 126, 127,
		140, 144, 145, 146, 210, 212, 213, 230, 246}) do
	ok(ChaosOpcodes.debuffIcons ~= v, "not an opcode of the reference server or client: " .. v)
end
local ls = io.popen("ls ../client/overlay/modules 2>/dev/null")
local others, mine = 0, 0
for dir in ls:lines() do
	local ph = io.popen("ls ../client/overlay/modules/" .. dir .. "/*.lua 2>/dev/null")
	for file in ph:lines() do
		local s = readFile(file)
		if s and not file:find("_test.lua", 1, true) and (s:find("[Oo][Pp][Cc][Oo][Dd][Ee][%w_]*%s*=%s*185%f[%D]")
				or s:find("xtended[%w]*Opcode%(%s*185%f[%D]")) then
			if dir == "game_debufficons" then
				mine = mine + 1
			else
				others = others + 1
				print("opcode 185 in " .. file)
			end
		end
	end
	ph:close()
end
ls:close()
eq(others, 0, "no other client module on 185")
eq(mine, 1, "game_debufficons names 185")

local cfg = dofile("data/scripts/chaos/debuff_icons_config.lua")
eq(cfg.opcode, ChaosOpcodes.debuffIcons, "config opcode")
-- the kinds are the client's list, in the same order
local logic = readFile("../client/overlay/modules/game_debufficons/debufficons_logic.lua")
ok(logic ~= nil, "client logic file")
if logic then
	local list = logic:match("L%.KINDS%s*=%s*(%b{})")
	ok(list ~= nil, "client L.KINDS")
	local names = {}
	for n in (list or ""):gmatch("'(%w+)'") do
		names[#names + 1] = n
	end
	eq(#names, #cfg.kinds, "client kinds count")
	for i, n in ipairs(cfg.kinds) do
		eq(names[i], n, "kind " .. i)
	end
end
for _, c in ipairs(cfg.conditions) do
	ok(c[1]:match("^CONDITION_") ~= nil, "condition name " .. c[1])
end

-- ------------------------------------------------------------------ the core
dofile("data/scripts/chaos/debuff_icons_core.lua")
local K = ChaosDebuffIcons
local st = K.new(cfg)
local I = st.idx
eq(I.burn, 1, "burn first")
eq(I.confuse, 11, "confuse keeps its index")
eq(I.taunt, #cfg.kinds, "taunt last")

ok(K.mark(st, 10, "bleed", 5000, 7, 3, 1000), "mark kept")
ok(not K.mark(st, 10, "nope", 5000, 7, 3, 1000), "unknown kind refused")
ok(not K.mark(st, 10, "bleed", 0, 7, 3, 1000), "no time refused")
K.mark(st, 10, "bleed", 2000, 8, 2, 1500) -- a refresh: later end kept (6000), newest owner and stacks
eq(st.marks[10].bleed.u, 6000, "later end kept")
eq(st.marks[10].bleed.src, 8, "newest owner")
eq(st.marks[10].bleed.s, 2, "newest stacks")
ok(K.noteOwner(st, 10, "burn", 5, 1000), "owner noted")
ok(not K.noteOwner(st, 10, "burn", 0, 1000), "no owner refused")

-- engine burn without a known end, a status layer stun, a mark bleed with stacks
local e = K.collect(st, 10, 2000, {{"burn", 0}, {"poison", 3000}}, {stun = 4000, haste = 9000, root = 1000})
eq(#e, 4, "four kinds (haste no debuff, the ended root dropped)")
eq(e[1].k, I.burn, "by kind: burn")
eq(e[1].e, 0, "burn: no known end")
eq(e[1].src, 5, "burn owner from the tick")
eq(e[2].k, I.poison, "poison")
eq(e[2].e, 5000, "poison end from ticks")
eq(e[2].src, 0, "poison: no owner")
eq(e[3].k, I.bleed, "bleed")
eq(e[4].k, I.stun, "stun of the status layer")
eq(e[4].e, 4000, "stun end")
ok(K.needsFallback(e), "poison needs the fallback")
-- an engine condition and a mark of one kind merge
local e2 = K.collect(st, 10, 2000, {{"bleed", 10000}}, nil)
eq(#e2, 1, "an owner alone makes no debuff; bleed merged")
local bleed
for _, d in ipairs(e2) do if d.k == I.bleed then bleed = d end end
eq(bleed.e, 12000, "the later end of the merge")
eq(bleed.s, 2, "stacks of the mark")
eq(bleed.src, 8, "owner of the mark")
-- a stale owner is not used
local e3 = K.collect(st, 10, 1000 + cfg.sourceMs + 1, {{"burn", 0}}, nil)
eq(e3[1].src, 0, "stale tick owner not used")

-- the view: own first, fallback owner, cap
local v = K.view(st, e, 8, 8)
eq(#v, 4, "view rows")
eq(v[1].m, 1, "own first (poison by the fallback)")
eq(v[1].k, I.poison, "own poison first")
eq(v[2].k, I.bleed, "own bleed")
eq(v[3].k, I.stun, "own stun (fallback)")
eq(v[4].m, 0, "burn of player 5 is another's")
eq(v[4].k, I.burn, "burn last")
local many = {}
for k = 1, #cfg.kinds do many[k] = {k = k, e = 0, s = 0, src = 3} end
eq(#K.view(st, many, 1, 0), cfg.perCreature, "capped at perCreature")

-- changes: only what changed, the end slack
local known = {}
local ch = K.changes(st, known, {[10] = v}, 2000)
eq(#ch, 2, "first: one monster")
eq(ch[1], 10, "its id")
eq(#ch[2], 16, "4 numbers a debuff")
eq(ch[2][1], I.poison, "payload kind")
eq(ch[2][2], 3000, "payload ms left")
eq(ch[2][4], 1, "payload own")
eq(#K.changes(st, known, {[10] = v}, 2500), 0, "same list: nothing")
local moved = {}
for i, r in ipairs(v) do moved[i] = {k = r.k, e = r.e ~= 0 and r.e + cfg.endSlackMs - 100 or 0, s = r.s, m = r.m} end
eq(#K.changes(st, known, {[10] = moved}, 2500), 0, "an end inside the slack: nothing")
moved[1].e = moved[1].e + 2 * cfg.endSlackMs
eq(#K.changes(st, known, {[10] = moved}, 2500), 2, "an end refreshed: sent")
local ch2 = K.changes(st, known, {}, 3000)
eq(ch2[1], 10, "left the view: cleared")
eq(#ch2[2], 0, "empty payload")
eq(known[10], nil, "forgotten")
eq(#K.changes(st, known, {[11] = {}}, 3000), 0, "a monster with nothing that was never told: nothing")

-- batches
local flat = {}
for i = 1, 90 do flat[#flat + 1] = i; flat[#flat + 1] = {} end
local b = K.batches(flat, 40)
eq(#b, 3, "90 monsters in 3 messages")
eq(#b[1], 80, "40 pairs")
eq(#b[3], 20, "10 pairs")

-- hello
eq(K.hello(cfg, false).on, 0, "off")
local h = K.hello(cfg, true)
eq(h.on, 1, "on")
eq(#h.k, #cfg.kinds, "kind names")

-- prune and forget
K.prune(st, 1000000)
eq(st.marks[10], nil, "ended mark pruned")
eq(st.owners[10], nil, "stale owner pruned")
eq(st.count, 0, "book empty")
K.mark(st, 20, "stun", 1000, 0, 0, 0)
K.forget(st, 20)
eq(st.count, 0, "forget")
local small = K.new({kinds = cfg.kinds, maxBook = 1})
ok(K.mark(small, 1, "burn", 100, 0, 0, 0), "first in a full book")
ok(not K.mark(small, 2, "burn", 100, 0, 0, 0), "book cap")

-- the new spells' debuffs: a row per spec of a known kind (run 50880851331: these showed nothing on opcode 185)
dofile("data/scripts/chaos/new_spells_config.lua")
ChaosNewSpells.load()
local NS = ChaosNewSpells
local nsRows = K.newSpellRows(cfg, NS.ofKind("debuff"), NS.subOf)
local nsKinds, subs = {}, {}
for _, r in ipairs(nsRows) do
	ok(not subs[r[1]], "one row (one condition lookup) a sub id " .. r[1])
	subs[r[1]] = true
	for _, kind in ipairs(r[2]) do
		ok(st.idx[kind] ~= nil, "new spell row kind " .. tostring(kind))
		nsKinds[r[1]] = (nsKinds[r[1]] or "") .. kind .. ","
	end
end
eq(nsKinds[NS.subOf(263)], "sunder,", "Sunder Cry: armour")
eq(nsKinds[NS.subOf(272)], "weaken,taunt,", "Challenging Roar: damage dealt and taunt")
eq(nsKinds[NS.subOf(281)], "weaken,", "Terrifying Howl")
eq(nsKinds[NS.subOf(344)], "weaken,", "Blinding Powder")
eq(nsKinds[NS.subOf(416)], "weaken,", "Sealing Palm")
eq(nsKinds[NS.subOf(299)], "expose,", "Expose Weakness: resistance")
eq(nsKinds[NS.subOf(335)], "weaken,", "Mind Fog's timer is its damage dealt; its 2 s confusion is the line's own mark")
eq(nsKinds[NS.subOf(326)], "slow,", "Brittle Frost slows")
ok(K.freshTimer(7900, 8000), "a fresh timer")
ok(not K.freshTimer(4000, 8000), "an older timer is not the caster's")
ok(not K.freshTimer(0, 8000), "no time left")
for _, spec in ipairs(NS.ofKind("debuff")) do
	ok(nsKinds[NS.subOf(spec.id)] ~= nil, "debuff " .. spec.id .. " has an icon")
end
eq(#K.newSpellRows(cfg, {{id = 1, axis = "nope"}}, NS.subOf), 0, "unknown axis: no row")

-- ------------------------------------------------------------------ the glue on a mocked engine
ChaosDebuffIcons = nil
local now = 100000
os.mtime = function() return now end
ORIGIN_CONDITION, ORIGIN_SPELL, ORIGIN_MELEE = 1, 2, 3
CONDITION_FIRE, CONDITION_POISON, CONDITION_PARALYZE = 0x10, 0x20, 0x40
CONDITION_FREEZING, CONDITION_ENERGY, CONDITION_BLEEDING, CONDITION_CURSED, CONDITION_DROWN, CONDITION_DAZZLED =
	0x80, 0x100, 0x200, 0x400, 0x800, 0x1000
COMBAT_FIREDAMAGE, COMBAT_EARTHDAMAGE = 8, 16
CONDITION_ATTRIBUTES, CONDITIONID_COMBAT = 0x2000, 1

local sent = {}
local events, globals = {}, {}
local creatures = {}
local function mkCreature(id, isPlayer, conds)
	local c = {id = id, conds = conds or {}, pos = {x = 100, y = 100, z = 7}}
	function c:getId() return self.id end
	function c:isPlayer() return isPlayer end
	function c:isMonster() return not isPlayer end
	function c:getMaster() return nil end
	function c:getPosition() return self.pos end
	function c:getCondition(t, cid, sub)
		local ticks = self.conds[sub and (t .. ":" .. sub) or t]
		if ticks == nil then return nil end
		return {getTicks = function() return ticks end}
	end
	function c:hasCondition(t) return self.conds[t] ~= nil end
	function c:getDamageMap() return self.map or {} end
	function c:registerEvent() end
	function c:sendExtendedOpcode(op, buf)
		sent[#sent + 1] = {to = self.id, op = op, msg = json.decode(buf)}
	end
	creatures[id] = c
	return c
end
Player = function(id) local c = creatures[id]; return c and c:isPlayer() and c or nil end
Creature = function(id) return creatures[id] end
local inView = {}
Game = {getSpectators = function() return inView end}
GlobalEvent = function(name)
	local g = {name = name}
	function g:interval(ms) self.ms = ms end
	function g:register() globals[self.name] = self end
	return g
end
CreatureEvent = function(name)
	local e = {name = name}
	function e:type() end
	function e:register() events[self.name] = self end
	return e
end
Chaos.decode = function(buf) return json.decode(buf) end

dofile("data/scripts/chaos/debuff_icons.lua")
local G = ChaosDebuffIcons
ok(globals.ChaosDebuffIconsScan ~= nil, "scan registered")
eq(globals.ChaosDebuffIconsScan.ms, cfg.scanMs, "scan interval")

local me = mkCreature(1, true)
local other = mkCreature(2, true)
local rat = mkCreature(500, false, {[CONDITION_FIRE] = 0, [CONDITION_POISON] = 4000})
local wolf = mkCreature(501, false, {})
inView = {me, other, rat, wolf}

-- no hello: the scan sends nothing and a tick is not even noted
G.noteTick(rat, me, COMBAT_FIREDAMAGE, ORIGIN_CONDITION)
eq(G.state.owners[500], nil, "no watcher: no tick noted")
globals.ChaosDebuffIconsScan.onThink(500)
eq(#sent, 0, "no hello: nothing")

events.ChaosDebuffIconsExtended.onExtendedOpcode(me, 185, json.encode({action = "hello", data = {on = 1}}))
eq(#sent, 1, "cfg answer")
eq(sent[1].msg.action, "cfg", "cfg action")
eq(sent[1].msg.data.on, 1, "cfg on")
local _, n = G.watchersOf()
eq(n, 1, "one watcher")

-- a fire tick of mine, the poison of another (its damage map)
G.noteTick(rat, me, COMBAT_FIREDAMAGE, ORIGIN_CONDITION)
G.noteTick(rat, me, COMBAT_FIREDAMAGE, ORIGIN_MELEE) -- not a tick: ignored
rat.map = {[2] = {total = 10, ticks = 50}, [1] = {total = 5, ticks = 10}}
sent = {}
globals.ChaosDebuffIconsScan.onThink(500)
eq(#sent, 1, "one change message")
local d = sent[1].msg
eq(d.action, "d", "action d")
eq(#d.data.l, 2, "one monster (the players and the clean wolf are not told)")
eq(d.data.l[1], 500, "the rat")
local p = d.data.l[2]
eq(p[1], G.state.idx.burn, "own burn first")
eq(p[4], 1, "burn is mine")
eq(p[5], G.state.idx.poison, "then poison")
eq(p[6], 4000, "poison time left")
eq(p[8], 0, "poison is another's (most recent attacker)")

sent = {}
now = now + 500
globals.ChaosDebuffIconsScan.onThink(500)
eq(#sent, 0, "no change: nothing")

-- the gear ailment mark with stacks
G.markCreature(501, "bleed", 4000, 1, 3)
sent = {}
globals.ChaosDebuffIconsScan.onThink(500)
eq(#sent, 1, "wolf bleeds")
eq(sent[1].msg.data.l[1], 501, "the wolf")
eq(sent[1].msg.data.l[2][3], 3, "three stacks")

-- a new spell's debuff: Sunder Cry's attribute condition on the wolf shows as sunder
wolf.conds[CONDITION_ATTRIBUTES .. ":" .. NS.subOf(263)] = 7000
sent = {}
globals.ChaosDebuffIconsScan.onThink(500)
eq(#sent, 1, "wolf sundered")
local wl = sent[1].msg.data.l[2]
local sawSunder = false
for j = 1, #wl, 4 do
	if wl[j] == G.state.idx.sunder then
		sawSunder = wl[j + 1] == 7000
	end
end
ok(sawSunder, "sunder with its time left")

-- the owner of a new spell's debuff: the cast event marks the monsters with a fresh timer of that spell as the caster's, so the
-- icon is its own on a monster nobody hit (no damage map: the fallback would say nobody's)
local bat = mkCreature(502, false, {})
bat.conds[CONDITION_ATTRIBUTES .. ":" .. NS.subOf(263)] = NS.spells.sunder_cry.durationMs - 100
local stale = mkCreature(503, false, {})
stale.conds[CONDITION_ATTRIBUTES .. ":" .. NS.subOf(263)] = 2000 -- another caster's older timer
inView = {me, other, rat, wolf, bat, stale}
ok(ChaosSpellEvents and ChaosSpellEvents.handlers.cast, "the spell events are loaded")
ChaosSpellEvents.onSpellCast(me, "Sunder Cry", 263, 0, true, 0, 0)
eq(G.state.marks[502] and G.state.marks[502].sunder and G.state.marks[502].sunder.src, 1, "the bat's sunder is the caster's")
eq(G.state.marks[503], nil, "an older timer is not re-owned")
eq(G.noteNewSpellCast(me, 290), 0, "another spell's cast marks nothing here")
sent = {}
globals.ChaosDebuffIconsScan.onThink(500)
local batOwn
for _, m in ipairs(sent) do
	local l = m.msg.data.l
	for i = 1, #l, 2 do
		if l[i] == 502 then
			for j = 1, #l[i + 1], 4 do
				if l[i + 1][j] == G.state.idx.sunder then
					batOwn = l[i + 1][j + 3]
				end
			end
		end
	end
end
eq(batOwn, 1, "the caster sees its own sunder bright")
-- A second nearby caster misses the bat while the first timer is still fresh.
ChaosSpellEvents.onSpellPreCast(other, "Sunder Cry", 263, 0, true, 0, 0)
ChaosSpellEvents.onSpellCast(other, "Sunder Cry", 263, 0, true, 0, 0)
eq(G.state.marks[502].sunder.src, 1, "an unchanged fresh timer keeps its owner")
do
	ChaosSupportsSpell, Fx, FxMissile = {}, {}, {}
	NORTH, EAST, SOUTH, WEST, NORTHEAST, SOUTHEAST, SOUTHWEST, NORTHWEST = 0, 1, 2, 3, 4, 5, 6, 7
	dofile("data/spells/chaos/_common.lua")
	CONDITION_PARAM_SUBID, CONDITION_PARAM_TICKS = 1, 2
	Condition = function() return {setParameter = function(self, k, v) self[k] = v end} end
	function bat:addCondition(c)
		self.conds[CONDITION_ATTRIBUTES .. ":" .. c[1]] = c[2]
		return true
	end
	local spec = NS.spells.sunder_cry
	ChaosSpell.debuffTimer(me, bat, spec)
	now = now + 300
	ChaosSpellEvents.onSpellPreCast(other, "Sunder Cry", 263, 0, true, 0, 0)
	ChaosSpell.debuffTimer(other, bat, spec)
	ChaosSpellEvents.onSpellCast(other, "Sunder Cry", 263, 0, true, 0, 0)
	eq(G.state.marks[502].sunder.src, 2, "same ticks after 300 ms, actual recipient changes owner")
	sent = {}
	globals.ChaosDebuffIconsScan.onThink(500)
	local own
	for _, m in ipairs(sent) do
		local list = m.msg.data.l
		for i = 1, #list, 2 do
			if list[i] == 502 then own = list[i + 1][4] end
		end
	end
	eq(own, 0, "the previous owner receives the ownership change even at equal ticks")
	function bat:addCondition() return false end
	ChaosSpell.debuffTimer(me, bat, spec)
	eq(G.state.marks[502].sunder.src, 2, "failed application cannot claim ownership")
	ChaosSpellEvents.onSpellPreCast(me, "Sunder Cry", 263, 0, true, 0, 0)
	bat.conds[CONDITION_ATTRIBUTES .. ":" .. NS.subOf(317)] = NS.spells.elemental_unravel.durationMs
	eq(G.noteNewSpellCast(me, 317), 1, "cancelled precast of another id cannot mask a fresh timer")
end
inView = {me, other, rat, wolf}

-- the rat leaves the view
inView = {me, wolf}
sent = {}
globals.ChaosDebuffIconsScan.onThink(500)
eq(sent[1].msg.data.l[1], 500, "rat cleared")
eq(#sent[1].msg.data.l[2], 0, "empty list")

eq(#nsRows, #NS.ofKind("debuff"), "every registered debuff has an icon")
for _, row in ipairs(nsRows) do
	local id = 600 + row[3]
	local victim = mkCreature(id, false, {})
	inView = {me, victim}
	ChaosSpellEvents.onSpellPreCast(me, "test", row[3], 0, true, 0, 0)
	victim.conds[CONDITION_ATTRIBUTES .. ":" .. row[1]] = row[4]
	ChaosSpellEvents.onSpellCast(me, "test", row[3], 0, true, 0, 0)
	sent = {}
	globals.ChaosDebuffIconsScan.onThink(500)
	local own
	for _, m in ipairs(sent) do
		local list = m.msg.data.l
		for i = 1, #list, 2 do
			if list[i] == id then own = list[i + 1][4] end
		end
	end
	eq(own, 1, "own icon after timer application " .. row[3])
end

-- hello off
events.ChaosDebuffIconsExtended.onExtendedOpcode(me, 185, json.encode({action = "hello", data = {on = 0}}))
_, n = G.watchersOf()
eq(n, 0, "stopped")
eq(sent[#sent].msg.data.on, 0, "cfg off")

-- the hooks are in place
local md = readFile("data/scripts/chaos/monster_defence.lua")
ok(md and md:find("ChaosDebuffIcons.noteTick(creature, attacker, primaryType, origin)", 1, true) ~= nil, "monster_defence hook")
local im = readFile("data/scripts/chaos/item_mods.lua")
ok(im and im:find("DI.markCreature(target:getId(), kind", 1, true) ~= nil, "item_mods hook")

print(string.format("debuff_icons_test: %d checks, %d failures", checks, fails))
if fails > 0 then
	os.exit(1)
end
