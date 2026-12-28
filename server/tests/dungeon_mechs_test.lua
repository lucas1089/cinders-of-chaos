-- Run from the server/ folder: luajit tests/dungeon_mechs_test.lua (CI runs it with LuaJIT and Lua 5.3)
-- The mechanisms on the way to a dungeon's boss (O1173): the rules, the places on the real generated maps, then dungeon_mechs.lua against a
-- mocked engine: every kind played to its end, the gate that holds and gives way, the boss's health after the altars, the clean-up.
local fails, checks = 0, 0
local function ok(cond, what)
	checks = checks + 1
	if not cond then
		fails = fails + 1
		print("FAIL " .. what)
	end
end
local function eq(a, b, what) ok(a == b, what .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

local unpack = table.unpack or unpack -- luacheck: ignore
dofile("data/scripts/chaos/dungeon_mechs_core.lua")
dofile("data/scripts/chaos/areagen_core.lua")
dofile("data/lib/chaos_dark_tiles.lua")
local K, A = ChaosDungeonMechsCore, ChaosAreaGenCore
local cfg = dofile("data/scripts/chaos/dungeon_mechs_config.lua")
local ag = dofile("data/scripts/chaos/areagen_config.lua")
local I18N = {}
do
	local text = io.open("data/scripts/chaos/i18n_strings.lua"):read("*a")
	function I18N.has(s) return text:find('["' .. s .. '"]', 1, true) ~= nil end
end

-- ---------------------------------------------------------------- the config
local defs = {}
for _, d in ipairs(ag.areas) do
	defs[d.id] = d
end
for _, d in ipairs(ag.areas) do
	if d.dungeon and not d.forge then
		ok(cfg.areas[d.id] ~= nil, d.id .. ": a mechanism of its own")
	end
end
local seenKind = {}
for id, spec in pairs(cfg.areas) do
	ok(defs[id] and defs[id].dungeon, id .. ": is a generated dungeon")
	ok(not seenKind[spec.kind], id .. ": no other dungeon asks the same (" .. spec.kind .. ")")
	seenKind[spec.kind] = true
	ok(I18N.has(spec.title) and I18N.has(spec.start), id .. ": title and start in pt-BR")
	for _, c in ipairs(spec.colours or {}) do
		ok(I18N.has(c.name), id .. ": " .. c.name .. " in pt-BR")
	end
end
for k, text in pairs(cfg.messages) do
	ok(I18N.has(text), "message " .. k .. " in pt-BR")
end

-- ---------------------------------------------------------------- the rules
eq(K.pull({2, 1, 3}, 0, 2), "next", "the first of the order")
eq(K.pull({2, 1, 3}, 1, 2), "already", "a lever that is down")
eq(K.pull({2, 1, 3}, 1, 3), "wrong", "out of order")
local seal = cfg.areas.marrow
local at, broke, waves = 0, false, nil
local came, seconds = {}, 0
while not broke do
	at, broke, waves = K.hold(seal, at, true)
	seconds = seconds + 1
	for _, w in ipairs(waves) do
		came[w] = came[w] or seconds
	end
end
eq(seconds, seal.hold, "a seal breaks after its seconds")
ok(came[1] == 1 and came[2] and came[2] > 5 and came[2] < seconds, "two waves, one at the start and one half way")
eq((K.hold(seal, 5, false)), 5 - seal.slip, "away from it the seal slips back")
eq((K.hold(seal, 0, false)), 0, "never under nothing")
local room = {x1 = 10, y1 = 10, x2 = 16, y2 = 16, z = 9}
local rounds = {}
for r = 1, 3 do
	for _, t in ipairs(K.burns(room, r)) do
		rounds[t.x .. "," .. t.y] = (rounds[t.x .. "," .. t.y] or 0) + 1
	end
	local on = {}
	for _, t in ipairs(K.burns(room, r)) do
		on[t.x .. "," .. t.y] = true
	end
	for y = 10, 16 do
		for x = 11, 15 do
			ok(not on[x .. "," .. y] or not (on[(x - 1) .. "," .. y] or on[(x + 1) .. "," .. y]), "a step aside is safe")
		end
	end
end
local all = 0
for _, n in pairs(rounds) do
	all = all + 1
	ok(n == 1, "each tile burns once in three rounds")
end
eq(all, 49, "no corner of the room is always safe")
eq(K.hurt(0.14, 1000, 1000, 0.4), 140, "a share of the full health")
eq(K.hurt(0.14, 100, 1000, 0.4), 40, "never more than 40% of what is left")
local st = {need = 3, done = 1, stepAt = 1000}
ok(K.holds(cfg, st, 100000, 50000), "the gate holds")
ok(not K.holds(cfg, st, 50000 + cfg.yieldSeconds * 1000, 50000), "and gives way after the wait")
ok(not K.holds(cfg, {need = 3, done = 3}, 0, 0), "done: open")
do
	local far = 1000 + cfg.yieldSeconds * 1000 -- just when the wait is over
	local held = {need = 3, done = 1, stepAt = 1000, spec = seal, standing = true}
	ok(K.holds(cfg, held, far, 0) and K.holds(cfg, held, far + seal.hold * 1000, 0), "a seal held as the wait ends is not cut")
	ok(not K.holds(cfg, held, far + seal.hold * 1000 + 2000, 0), "but only for the time of one hold")
	local p = {done = 1}
	ok(K.advance(p, 5) and p.stepAt == 5, "a first step counts")
	p.done = 0
	ok(not K.advance(p, 6), "back to none is no step")
	p.done = 1
	ok(not K.advance(p, 7) and p.stepAt == 5, "the same one again neither")
	local s, spot = {}, {at = 4}
	ok(K.heldMore(s, spot, 9) and s.stepAt == 9, "a seal held longer than ever is a step")
	spot.at = 3.5
	ok(not K.heldMore(s, spot, 10), "less is none")
	spot.at = 4
	ok(not K.heldMore(s, spot, 11) and s.stepAt == 9, "in and out again is none")
end
ok(not K.holds(cfg, {need = 3, done = 0, optional = true}, 0, 0), "an optional one never holds")
ok(math.abs(K.bossFactor(cfg.areas.throne, 3) - 0.7) < 1e-9 and K.bossFactor(cfg.areas.throne, 0) == 1, "three altars: 70% of the health")
eq(K.bossFactor(cfg.areas.marrow, 3), 1, "only altars touch the boss")

-- ---------------------------------------------------------------- the places on the real maps
local models = {}
for id, spec in pairs(cfg.areas) do
	local m = A.generate(ag, defs[id], {})
	models[id] = m
	local places = K.places(m)
	local need = K.rooms(spec)
	ok(#places >= need + 2, id .. ": rooms to draw from (" .. #places .. ")")
	local items = {}
	for _, t in ipairs(m.tiles) do
		items[t.x .. "," .. t.y] = #t.items
	end
	for _, p in ipairs(places) do
		ok(not K.within(m.bossRoom, p) and m.walk[p.z][p.y * 65536 + p.x], id .. ": on the floor, outside the boss room")
		ok(p.x ~= m.arrival.x or p.y ~= m.arrival.y, id .. ": not on the arrival")
		for dy = -1, 1 do
			for dx = -1, 1 do
				eq(items[(p.x + dx) .. "," .. (p.y + dy)], 0, id .. ": bare round it")
			end
		end
		-- a solid thing there cuts no way: its eight neighbours still walk, so the ring round it is whole
	end
	for seed = 1, 30 do
		math.randomseed(seed)
		local got = K.pick(places, need, cfg.roomGap, math.random)
		local seen = {}
		for _, p in ipairs(got) do
			ok(not seen[K.key(p)], id .. ": no place twice")
			seen[K.key(p)] = true
		end
		eq(#got, need, id .. ": as many places as it needs")
	end
end
eq(K.pick({}, 3, 12, math.random), nil, "a map without rooms: none")

-- ---------------------------------------------------------------- the engine
local clock = 1000000
os.mtime = function() return clock end
local queue = {}
function addEvent(fn, ms, ...)
	queue[#queue + 1] = {at = clock + ms, fn = fn, a = {...}}
end
local function advance(ms)
	local stop = clock + ms
	while true do
		local best
		for i, e in ipairs(queue) do
			if e.at <= stop and (not best or e.at < queue[best].at) then
				best = i
			end
		end
		if not best then
			break
		end
		local e = table.remove(queue, best)
		clock = e.at
		e.fn(e.a[1])
	end
	clock = stop
end
MESSAGE_EVENT_ADVANCE, MESSAGE_STATUS_SMALL = 1, 2
RETURNVALUE_NOERROR, RETURNVALUE_NOTPOSSIBLE = 0, 1
ChaosDepot = {onMoveItem = function() return RETURNVALUE_NOERROR end}
local fx = {}
function Position(x, y, z)
	return {x = x, y = y, z = z, sendMagicEffect = function(_, id) fx[id] = (fx[id] or 0) + 1 end}
end
local things = {}
Game = {}
function Game.createItem(id, _, pos)
	local key = K.key(pos)
	local item = {id = id}
	function item:setActionId(a) self.aid = a end
	function item:getActionId() return self.aid or 0 end
	function item:remove() things[key] = nil end
	things[key] = item
	return item
end
function Tile(pos)
	return {getItemById = function(_, id)
		local t = things[K.key(pos)]
		return t and t.id == id and t or nil
	end}
end
local monsters, nextId = {}, 100
local function newMonster(point)
	nextId = nextId + 1
	local m = {id = nextId, point = point, hp = 1000, max = 1000, pos = Position(point.x, point.y, point.z)}
	function m:getId() return self.id end
	function m:getPosition() return self.pos end
	function m:setDropLoot(v) self.loot = v end
	function m:isMonster() return true end
	function m:getMaster() return nil end
	function m:getHealth() return self.hp end
	function m:getMaxHealth() return self.max end
	monsters[m.id] = m
	return m
end
function Monster(id) return monsters[id] end
function Game.getSpectators(c, _, _, rx, _, ry)
	local out = {}
	for _, m in pairs(monsters) do
		if m.pos.z == c.z and math.abs(m.pos.x - c.x) <= rx and math.abs(m.pos.y - c.y) <= ry then
			out[#out + 1] = m
		end
	end
	return out
end
ChaosAreaGen = {scaled = {}, pointOf = {}, spawnPoint = function(point) return newMonster(point) end}
ChaosOpcodes = {dungeons = 109}
local sent = {}
Chaos = {t = function(_, text, ...) return select("#", ...) > 0 and string.format(text, ...) or text end,
	send = function(_, op, action, data) sent[#sent + 1] = {op, action, data} end, limited = function() return false end,
	heal = function(c, n) c.hp = math.min(c.max, c.hp + n) c.healed = true end}
local used
function Action() return {aid = function(_, a) used = a end, register = function() end} end
local X = dofile("data/scripts/chaos/dungeon_mechs.lua")
eq(used, cfg.aid, "one action id")

local hero = {id = 7, hp = 1000, max = 1000, texts = {}, pos = Position(0, 0, 0)}
function hero:getId() return self.id end
function hero:getGuid() return self.id end
function hero:getPosition() return self.pos end
function hero:getHealth() return self.hp end
function hero:getMaxHealth() return self.max end
function hero:addHealth(kind, n) ok(type(kind) == "string", "damage by type and amount") self.hp = self.hp + n end
function hero:sendTextMessage(_, t) self.texts[#self.texts + 1] = t end
local function start(id)
	things, monsters, sent, hero.texts, hero.hp = {}, {}, {}, {}, 1000
	hero.pos = Position(models[id].arrival.x, models[id].arrival.y, models[id].arrival.z)
	local run = {progressAt = clock}
	local s = X.start(run, defs[id].dungeon.id, {def = defs[id], model = models[id]}, function() return {hero} end)
	X.greet(run)
	return run, s
end
local function count(t)
	local n = 0
	for _ in pairs(t) do
		n = n + 1
	end
	return n
end
local function go(spot) hero.pos = Position(spot.x + 1, spot.y, spot.z) end
local function use(spot) return X.onUse(hero, nil, Position(spot.x, spot.y, spot.z)) end
local function over(run, s, id)
	ok(s.done == s.need, id .. ": done")
	ok(not X.holds(run), id .. ": the gate is free")
	eq(sent[#sent][3].done, s.need, id .. ": the panel shows it")
	run.ended = true
	advance(1500)
	eq(count(things), 0, id .. ": nothing left lying about")
	eq(X.live[s.id], nil, id .. ": the state is gone")
end

-- levers
do
	local run, s = start("vault")
	ok(X.holds(run), "levers: the gate holds")
	eq(count(things), 3, "levers: three of them")
	ok(hero.texts[1]:find("red", 1, true) and hero.texts[1]:find("green", 1, true), "levers: the order is told at the start")
	use(s.spots[s.order[1]])
	eq(s.done, 1, "levers: the first holds")
	use(s.spots[s.order[1]])
	eq(s.done, 1, "levers: twice is once")
	local stepAt = s.stepAt
	advance(5000)
	use(s.spots[s.order[3]])
	eq(s.stepAt, stepAt, "levers: a wrong one is no step")
	ok(s.done == 0 and hero.hp == 900, "levers: a wrong one resets them and stings")
	for i = 1, 3 do
		eq(s.spots[i].id, s.spec.colours[i].id, "levers: up again")
	end
	eq(count(things), 3, "levers: still three")
	for i = 1, 3 do
		use(s.spots[s.order[i]])
	end
	over(run, s, "levers")
end
-- seals
do
	local run, s = start("marrow")
	for _, spot in ipairs(s.spots) do
		go(spot)
		advance(s.spec.hold * 1000 + 1000)
		ok(spot.over, "seals: held")
	end
	eq(count(monsters), 18, "seals: two waves of three at each")
	for _, m in pairs(monsters) do
		ok(m.loot == false, "seals: the called ones carry nothing")
	end
	over(run, s, "seals")
	start("marrow")
	advance(30000)
	eq(count(monsters), 0, "seals: nobody near, nothing comes")
	-- stepping in and out for ever does not hold the gate; an honest hold is not cut by it
	run, s = start("marrow")
	local spot, turns = s.spots[1], 0
	run.neededAt = clock
	while X.holds(run) and turns < 100 do
		go(spot)
		advance(2000)
		hero.pos = Position(0, 0, 0)
		advance(4000)
		turns = turns + 1
	end
	ok(turns * 6 <= cfg.yieldSeconds + 12, "seals: in and out, the gate gives way on time (" .. turns * 6 .. " s)")
	run, s = start("marrow")
	run.neededAt = clock
	advance((cfg.yieldSeconds - 3) * 1000)
	go(s.spots[1])
	for _ = 1, s.spec.hold do
		advance(1000)
		ok(X.holds(run), "seals: held as the wait ends, still shut")
	end
	advance(1000)
	ok(s.done == 1 and X.holds(run), "seals: it broke, and the wait begins again")
end
-- valves
do
	local run, s = start("crucible")
	advance(20000)
	eq(hero.hp, 1000, "valves: the arrival does not burn")
	local r = s.spots[1].room
	hero.pos = Position(r.x1 + 2, r.y1 + 2, r.z)
	advance(s.spec.hazard.every * 3000 + 2000)
	eq(hero.hp, 860, "valves: who stands still burns once in three rounds")
	use(s.spots[1])
	advance(20000)
	eq(hero.hp, 860, "valves: a shut one is quiet")
	use(s.spots[2])
	use(s.spots[2])
	eq(s.done, 2, "valves: each counts once")
	use(s.spots[3])
	over(run, s, "valves")
end
-- keybearers
do
	local run, s = start("sanctum")
	eq(count(monsters), 2, "bearers: two of them")
	for _, m in pairs(monsters) do
		ok(m.point.name == "Keybearer" and m.point.healthMult == 3 and m.loot == nil, "bearers: tougher, named, with their loot")
	end
	advance(3000)
	eq(s.done, 0, "bearers: alive")
	monsters[s.spots[1].mid] = nil
	advance(1500)
	eq(s.done, 1, "bearers: a dead one gives its half")
	monsters[s.spots[2].mid] = nil
	advance(1500)
	over(run, s, "bearers")
end
-- altars
do
	local run, s = start("throne")
	ok(not X.holds(run), "altars: they never hold the gate")
	use(s.spots[1])
	eq(count(monsters), 4, "altars: guards")
	use(s.spots[1])
	eq(s.done, 0, "altars: not while a guard lives")
	monsters = {}
	use(s.spots[1])
	eq(s.done, 1, "altars: broken")
	ok(math.abs(X.bossFactor(run) - 0.9) < 1e-9, "altars: the boss has a tenth less")
	use(s.spots[2])
	eq(count(monsters), 0, "altars: too late once the boss is awake")
	run.ended = true
	advance(1500)
	eq(count(things), 0, "altars: nothing left")
end
-- carry: only a hearth that burns is a step; the flame can be taken again
do
	local run, s = start("priory")
	local stepAt = s.stepAt
	advance(5000)
	use(s.source)
	eq(s.stepAt, stepAt, "carry: taking the flame is no step")
	advance(s.spec.lasts * 1000 + 1000)
	ok(hero.texts[#hero.texts]:find("Take it again at its source", 1, true), "carry: it went out, and where to take another")
	for _, spot in ipairs(s.spots) do
		use(s.source)
		use(spot)
	end
	ok(s.stepAt > stepAt, "carry: a hearth is")
	over(run, s, "carry")
end
-- echo: the tune is sung to whoever is near, answered note by note; a wrong skull stings and the same tune comes again
do
	local run, s = start("gaol")
	eq(count(things), 4, "echo: four skulls")
	eq(#s.tune, 2, "echo: two notes at first")
	fx = {}
	advance(20000)
	eq(fx[19] or fx[20] or fx[22] or fx[24], nil, "echo: nobody near, no song")
	go(s.middle)
	advance(4000)
	local notes = 0
	for _, id in ipairs(s.spec.notes) do
		notes = notes + (fx[id] or 0)
	end
	eq(notes, 2, "echo: sung once, note by note")
	ok(fx[s.spec.notes[s.tune[1]]], "echo: the note of its skull")
	advance(6000)
	for _, id in ipairs(s.spec.notes) do
		notes = notes + (fx[id] or 0)
	end
	ok(notes > 2, "echo: and again while nobody answers")
	local tune, stepAt = s.tune, s.stepAt
	use(s.spots[tune[1]])
	use(s.spots[tune[1]])
	ok(s.note == 0 and s.done == 0 and hero.hp == 900 and s.tune == tune and s.stepAt == stepAt, "echo: a wrong one stings, is no step, the tune stays")
	use(s.spots[tune[1]])
	fx = {}
	advance(5000)
	eq(fx[19] or fx[20] or fx[22] or fx[24], nil, "echo: quiet while somebody answers")
	advance(s.spec.idle * 1000)
	eq(s.note, 0, "echo: who stops half way begins again")
	for round = 1, 3 do
		eq(#s.tune, round + 1, "echo: one note more each time")
		for i, n in ipairs(s.tune) do
			ok(i == 1 or n ~= s.tune[i - 1], "echo: never the same skull twice in a row")
			eq(X.nextPiece(run, hero).x, s.spots[n].x, "echo: the guide knows the next note")
			use(s.spots[n])
		end
		eq(s.done, round, "echo: a tune answered")
	end
	for _, item in pairs(things) do
		ok(item.id == s.spec.gone and item.aid == cfg.aid, "echo: all four lit, and still ours")
	end
	use(s.spots[1])
	eq(s.done, 3, "echo: nothing more to answer")
	over(run, s, "echo")
	-- the skulls cut no way on the real map, wherever they stand
	local m = models.gaol
	local function reach(blocked)
		local z, seen, n = m.arrival.z, {}, 0
		local todo = {{m.arrival.x, m.arrival.y}}
		while #todo > 0 do
			local t = table.remove(todo)
			local k = t[2] * 65536 + t[1]
			if m.walk[z][k] and not seen[k] and not blocked[k] then
				seen[k], n = true, n + 1
				for dy = -1, 1 do
					for dx = -1, 1 do
						todo[#todo + 1] = {t[1] + dx, t[2] + dy}
					end
				end
			end
		end
		return n
	end
	local all = reach({})
	for _, p in ipairs(K.places(m)) do
		local b = {}
		for _, c in ipairs(K.corners(p)) do
			b[c.y * 65536 + c.x] = true
		end
		eq(reach(b), all - 4, "echo: the skulls at " .. K.key(p) .. " cut nothing off")
	end
end
-- race: all nests open in time, or they close again; a nest calls its brood once
do
	local run, s = start("barrow")
	use(s.spots[1])
	use(s.spots[1])
	eq(s.done, 1, "race: a nest counts once")
	eq(count(monsters), s.spec.count, "race: its brood comes")
	local stepAt = s.stepAt
	advance(s.spec.lasts * 1000 + 1500)
	eq(s.done, 0, "race: too slow, closed again")
	eq(sent[#sent][3].done, 0, "race: the panel shows it")
	for _, item in pairs(things) do
		ok(item.id == s.spec.id and item.aid == cfg.aid, "race: all three whole again")
	end
	use(s.spots[1])
	eq(count(monsters), s.spec.count, "race: an empty nest calls nobody")
	eq(s.stepAt, stepAt, "race: the same one again is no step")
	use(s.spots[2])
	ok(s.done == 2 and s.stepAt > stepAt, "race: a second one is")
	use(s.spots[3])
	advance(s.spec.lasts * 1000 + 1500)
	eq(s.done, 3, "race: done stays done")
	over(run, s, "race")
	-- the time is enough on foot: the longest way between three nests at five tiles a second takes half of it
	local m = models.barrow
	local function from(p)
		local z, dist = m.arrival.z, {[p.y * 65536 + p.x] = 0}
		local todo, i = {{p.x, p.y}}, 1
		while todo[i] do
			local t = todo[i]
			for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
				local k = (t[2] + d[2]) * 65536 + t[1] + d[1]
				if m.walk[z][k] and not dist[k] then
					dist[k] = dist[t[2] * 65536 + t[1]] + 1
					todo[#todo + 1] = {t[1] + d[1], t[2] + d[2]}
				end
			end
			i = i + 1
		end
		return dist
	end
	local worst = 0
	for seed = 1, 60 do
		math.randomseed(seed)
		local p = K.pick(K.places(m), 3, cfg.roomGap, math.random)
		local a, b = from(p[1]), from(p[2])
		local ab, ac, bc = a[p[2].y * 65536 + p[2].x], a[p[3].y * 65536 + p[3].x], b[p[3].y * 65536 + p[3].x]
		worst = math.max(worst, math.min(ab + bc, ac + bc, ab + ac)) -- the best order from the best nest
	end
	ok(worst / 5 <= s.spec.lasts * 0.6, "race: the way takes " .. math.floor(worst / 5) .. " s of " .. s.spec.lasts)
end
-- feast: only deaths beside a basin fill it; it calls guests a few times and no more
do
	local run, s = start("masquerade")
	local spot = s.spots[1]
	local far = newMonster({x = spot.x + s.spec.radius + 2, y = spot.y, z = spot.z})
	advance(2000)
	monsters[far.id] = nil
	advance(2000)
	eq(spot.at, 0, "feast: a death far away is none")
	local near = newMonster({x = spot.x + 2, y = spot.y, z = spot.z})
	advance(2000)
	near.pos = Position(spot.x + 30, spot.y, spot.z)
	advance(2000)
	monsters[near.id] = nil
	advance(2000)
	eq(spot.at, 0, "feast: who walked away and died elsewhere is none")
	eq(X.nextPiece(run, hero).act, "use", "feast: nobody near: the guide calls guests")
	local calls = 0
	while not spot.over and calls < 20 do
		calls = calls + 1
		use(spot)
		eq(count(monsters), 3, "feast: three guests")
		use(spot)
		eq(count(monsters), 3, "feast: no more while they live")
		hero.pos = Position(spot.x, spot.y, spot.z)
		eq(X.nextPiece(run, hero).act, "fight", "feast: guests near: the guide fights")
		advance(1500)
		monsters = {}
		advance(1500)
	end
	eq(calls, 2, "feast: two calls fill a basin")
	eq(s.done, 1, "feast: full")
	spot = s.spots[2]
	for i = 1, 6 do -- the guests are led away each time: the calls end
		use(spot)
		eq(count(monsters), i <= s.spec.calls and 3 or 0, "feast: call " .. i)
		for _, m in pairs(monsters) do
			m.pos = Position(spot.x + 30, spot.y, spot.z)
		end
		advance(1500)
		monsters = {}
		advance(1500)
	end
	eq(spot.at, 0, "feast: nothing died there")
	for i = 2, 3 do
		spot = s.spots[i]
		for _ = 1, s.spec.feed do
			newMonster({x = spot.x + 1, y = spot.y, z = spot.z})
		end
		advance(1500)
		monsters = {}
		advance(1500)
	end
	over(run, s, "feast")
end
-- nobody moves a piece: the ones used, the seals, the spent ones; everything else moves as before
do
	for id in pairs(cfg.areas) do
		local run, s = start(id)
		for _, item in pairs(things) do
			eq(ChaosDepot.onMoveItem(hero, item), RETURNVALUE_NOTPOSSIBLE, id .. ": nobody pushes " .. item.id .. " away")
			ok(id ~= "marrow" or item.aid ~= cfg.aid, id .. ": a seal is nothing to use")
		end
		if s.spec.gone and s.spec.kind ~= "altars" and s.spec.kind ~= "carry" then
			local spot = s.spots[s.order and s.order[1] or 1]
			if s.spec.kind == "seals" then
				go(spot)
				advance(s.spec.hold * 1000 + 1000)
			elseif s.spec.kind == "echo" then
				for _ = 1, s.need do
					for _, note in ipairs({unpack(s.tune)}) do
						use(s.spots[note])
					end
				end
			elseif s.spec.kind == "feast" then
				use(spot)
				use(spot)
				for _ = 1, 2 do
					advance(1500)
					monsters = {}
					advance(1500)
					use(spot)
				end
			else
				use(spot)
			end
			local spent = things[K.key(spot)]
			ok(spent and spent.id == s.spec.gone, id .. ": spent")
			eq(ChaosDepot.onMoveItem(hero, spent), RETURNVALUE_NOTPOSSIBLE, id .. ": a spent one stays too")
		end
		run.ended = true -- its clock stops here
		advance(1500)
	end
	eq(ChaosDepot.onMoveItem(hero, {getActionId = function() return 0 end}), RETURNVALUE_NOERROR, "any other thing moves as before")
end
-- the gate gives way, a new run clears the old one's things, no mechanism elsewhere
do
	local run, s = start("vault")
	X.remind(run)
	X.remind(run)
	local n = 0
	for _, t in ipairs(hero.texts) do
		n = n + (t:find("still holds", 1, true) and 1 or 0)
	end
	eq(n, 1, "said once")
	ok(hero.texts[#hero.texts]:find(s.spec.colours[s.order[1]].name .. ", " .. s.spec.colours[s.order[2]].name, 1, true), "with the order of the levers")
	advance(cfg.yieldSeconds * 1000 + 1)
	ok(not X.holds(run), "with nothing done for so long the gate gives way")
	X.opened(run)
	ok(hero.texts[#hero.texts]:find("gives way", 1, true), "and says so")
	local run2 = {progressAt = clock}
	X.start(run2, s.id, {def = defs.vault, model = models.vault}, function() return {hero} end)
	eq(count(things), 3, "a new run: only its own things")
	advance(2000)
	eq(count(things), 3, "the old run's clock does not touch them")
	eq(X.start({}, 99, {def = {id = "nothing"}, model = {}}, function() return {} end), nil, "a dungeon without one")
	eq(X.start({}, 98, {def = {id = "vault", weekly = {}}, model = models.vault}, function() return {} end), nil, "the Weekly Challenge has none")
	eq(X.bossFactor({}), 1, "a run without one")
	eq(X.line({}, hero), nil, "and no line")
end

print(string.format("dungeon mechanisms: %d checks, %d failed", checks, fails))
if fails > 0 then
	os.exit(1)
end
