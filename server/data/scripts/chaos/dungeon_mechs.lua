-- Mechanisms on the way to the boss of a generated dungeon (O1173): levers, braziers, seals, valves, keybearers, totems, hearths, altars,
-- singing skulls, nests and basins.
-- Rules: dungeon_mechs_core.lua; numbers and texts: dungeon_mechs_config.lua (areas by the area id of areagen_config.lua).
-- server/README.md "Dungeon mechanisms (O1173)". No opcode, table or storage of its own: the progress goes out on the dungeon opcode
-- (action "mech") and lives as long as the run.
--
--   dungeons.lua   start(run, dungeonId, members)  a run starts: the things are put in rooms drawn anew
--                  holds(run)     the kills are enough, the mechanism is not: the gate stays shut. cfg.yieldSeconds after the kills were
--                                 enough or after the last real step it gives way, so nothing holds a run for good (K.holds)
--                  bossFactor(run)  the altars broken so far, asked once when the boss is made
--                  line(run, player) the start payload's `mech`
--                  nextPiece(run, player)  where a person goes next (ChaosDungeons.probe, the testers' guide)
-- Every second while the run lasts: seals, fires, totems, the carried flame. The things go away when the run is over or the next one starts.
-- Assumed engine API (TFS 1.4): Tile, Game.createItem / getSpectators, Item (setActionId, remove), Monster(id), Monster:setDropLoot,
-- Creature:addHealth(type, amount), Action aid, addEvent.
-- Lua 5.1 / LuaJIT and Lua 5.3.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/dungeon_mechs_core.lua")

local K = ChaosDungeonMechsCore
local cfg = dofile("data/scripts/chaos/dungeon_mechs_config.lua")
local T = cfg.messages

ChaosDungeonMechs = ChaosDungeonMechs or {}
local X = ChaosDungeonMechs
X.config = cfg
X.live = X.live or {} -- dungeon id -> state; a script reload keeps a run's mechanism

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function P(p)
	return Position(p.x, p.y, p.z)
end

local function say(s, text, ...)
	for _, p in ipairs(s.members()) do
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, text, ...))
	end
end

local function toldOne(player, text, ...)
	player:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(player, text, ...))
end

-- the lever order in the player's language: "red, green, yellow"
local function orderText(s, player)
	local names = {}
	for i, n in ipairs(s.order) do
		names[i] = Chaos.t(player, s.spec.colours[n].name)
	end
	return table.concat(names, ", ")
end

local function payload(s, player)
	return {text = Chaos.t(player, s.spec.title), done = s.done, need = s.need, pct = s.pct, optional = s.optional or nil}
end

local function show(s)
	for _, p in ipairs(s.members()) do
		Chaos.send(p, ChaosOpcodes.dungeons, "mech", payload(s, p))
	end
end

-- the mechanism is done: the gate is free, or it still waits for the kills
local function told(s)
	local need = Chaos.dungeons and Chaos.dungeons.progressNeeded or 0
	if s.done < s.need or s.optional then
		return
	elseif (s.run.lastPercent or 0) >= need then
		say(s, T.done)
	else
		say(s, T.doneEarly, need)
	end
end

local function step(s, text, ...)
	s.done, s.pct = s.done + 1, nil
	K.advance(s, nowMs())
	say(s, text, ...)
	told(s)
	show(s)
end

-- ---------------------------------------------------------------- things and monsters
local function put(s, spot, id, use)
	local item = Game.createItem(id, 1, P(spot))
	if item then
		item:setActionId(use and cfg.aid or cfg.still) -- both stay where they are (X.depotMove below)
		spot.id = id
		P(spot):sendMagicEffect(cfg.effects.place)
	end
	return item
end

local function take(spot)
	local tile = spot.id and Tile(P(spot))
	local item = tile and tile:getItemById(spot.id)
	if item then
		item:remove()
	end
	spot.id = nil
end

local function swap(s, spot, id, use)
	take(spot)
	put(s, spot, id, use)
	P(spot):sendMagicEffect(cfg.effects.done)
end

local function levelOf(s)
	local lv = s.def.spawns.level
	return math.floor((lv[1] + lv[2]) / 2)
end

local function kindOf(s)
	local list, total = s.def.spawns.monsters, 0
	for _, m in ipairs(list) do
		total = total + m[2]
	end
	local roll = math.random(1, total)
	for _, m in ipairs(list) do
		roll = roll - m[2]
		if roll <= 0 then
			return m[1]
		end
	end
	return list[1][1]
end

-- a monster of the dungeon at its level (areagen.lua scales and paces it like the packs); extra: healthMult, name, monster
local function monster(s, at, extra)
	local point = {x = at.x, y = at.y, z = at.z, monster = extra.monster or kindOf(s), name = extra.name, level = levelOf(s), count = 1,
		spawntime = 0, alive = {},
		healthMult = (extra.health or 1) * (extra.monster and 1 or s.def.spawns.health or 1)}
	local m = ChaosAreaGen and ChaosAreaGen.spawnPoint and ChaosAreaGen.spawnPoint(point, true) or nil
	if m then
		s.made[#s.made + 1] = m:getId()
	end
	return m
end

-- `count` monsters round a place, with no loot; their ids
local function wave(s, spot, count)
	local ids = {}
	for i = 1, count do
		local a = 2 * math.pi * i / count
		local m = monster(s, {x = spot.x + math.floor(2 * math.cos(a) + 0.5), y = spot.y + math.floor(2 * math.sin(a) + 0.5), z = spot.z},
			{health = cfg.wave.health})
		if m then
			m:setDropLoot(false)
			m:getPosition():sendMagicEffect(cfg.effects.wave)
			ids[#ids + 1] = m:getId()
		end
	end
	return ids
end

local function anyAlive(ids)
	for _, id in ipairs(ids or {}) do
		if Monster(id) then
			return true
		end
	end
	return false
end

local function hurt(player, element, share, effect)
	player:getPosition():sendMagicEffect(effect)
	local n = K.hurt(share, player:getHealth(), player:getMaxHealth(), cfg.most)
	if n > 0 then
		player:addHealth(cfg.elements[element], -n)
	end
end

-- ---------------------------------------------------------------- the kinds: setup, use, tick
local kinds = {}

kinds.levers = {
	setup = function(s)
		s.order = K.shuffled(s.need, math.random)
		for i, spot in ipairs(s.spots) do
			spot.n = i
			put(s, spot, s.spec.colours[i].id, true)
		end
	end,
	use = function(s, spot, player)
		local got = K.pull(s.order, s.done, spot.n)
		if got == "next" then
			swap(s, spot, s.spec.gone, true)
			local colour = s.spec.colours[spot.n].name
			for _, p in ipairs(s.members()) do
				p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, T.lever, Chaos.t(p, colour), s.done + 1, s.need))
			end
			s.done = s.done + 1
			K.advance(s, nowMs())
			told(s)
			show(s)
		elseif got == "wrong" then
			for i, other in ipairs(s.spots) do
				if other.id ~= s.spec.colours[i].id then
					swap(s, other, s.spec.colours[i].id, true)
				end
			end
			s.done = 0
			hurt(player, "energy", cfg.sting, cfg.effects.wrong)
			for _, p in ipairs(s.members()) do
				p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, T.wrong, orderText(s, p)))
			end
			show(s)
		end
	end
}

local function putAll(s)
	for _, spot in ipairs(s.spots) do
		put(s, spot, s.spec.id, true)
	end
end

kinds.light = {
	setup = putAll,
	use = function(s, spot)
		if not spot.over then
			spot.over = true
			swap(s, spot, s.spec.gone)
			wave(s, spot, s.spec.count or 3)
			step(s, T.lit, s.done + 1, s.need)
		end
	end
}

kinds.seals = {
	setup = function(s)
		for _, spot in ipairs(s.spots) do
			put(s, spot, s.spec.id)
			spot.at, spot.came = 0, {}
		end
	end,
	tick = function(s)
		local best
		s.standing = false
		for _, spot in ipairs(s.spots) do
			if not spot.over then
				local r, someone = s.spec.radius, false
				for _, p in ipairs(s.members()) do
					local at = p:getPosition()
					if at.z == spot.z and math.max(math.abs(at.x - spot.x), math.abs(at.y - spot.y)) <= r and p:getHealth() > 0 then
						someone = true
					end
				end
				local broke, waves
				spot.at, broke, waves = K.hold(s.spec, spot.at, someone)
				for _, i in ipairs(waves) do
					if not spot.came[i] then
						spot.came[i] = true
						wave(s, spot, s.spec.waves[i].count)
					end
				end
				if someone then
					s.standing = true
					K.heldMore(s, spot, nowMs())
					for _, d in ipairs({{-r, 0}, {r, 0}, {0, -r}, {0, r}}) do
						Position(spot.x + d[1], spot.y + d[2], spot.z):sendMagicEffect(s.spec.ring)
					end
				end
				if broke then
					spot.over = true
					swap(s, spot, s.spec.gone)
					step(s, T.seal, s.done + 1, s.need)
				elseif spot.at > 0 then
					best = math.max(best or 0, math.floor(spot.at * 100 / s.spec.hold))
				end
			end
		end
		if best ~= s.pct then
			s.pct = best
			show(s)
		end
	end
}

kinds.valves = {
	setup = putAll,
	use = function(s, spot)
		if not spot.over then
			spot.over = true
			swap(s, spot, s.spec.gone)
			step(s, T.valve, s.done + 1, s.need)
		end
	end,
	tick = function(s)
		local h = s.spec.hazard
		s.beat = (s.beat or 0) + 1
		if s.beat % h.every ~= 0 then
			return
		end
		for _, spot in ipairs(s.spots) do
			local near = false
			for _, p in ipairs(s.members()) do
				near = near or K.within(spot.room, p:getPosition())
			end
			if near and not spot.over then
				local tiles = K.burns(spot.room, s.beat / h.every)
				for _, t in ipairs(tiles) do
					P(t):sendMagicEffect(h.warn)
				end
				addEvent(function()
					if X.live[s.id] ~= s or spot.over then
						return
					end
					local on = {}
					for _, t in ipairs(tiles) do
						on[K.key(t)] = true
						P(t):sendMagicEffect(h.hit)
					end
					for _, p in ipairs(s.members()) do
						if on[K.key(p:getPosition())] then
							hurt(p, h.element, h.pct / 100, h.hit)
						end
					end
				end, h.warnMs)
			end
		end
	end
}

kinds.bearers = {
	setup = function(s)
		for _, spot in ipairs(s.spots) do
			local m = monster(s, spot, {name = s.spec.name, health = s.spec.health})
			spot.mid = m and m:getId()
		end
	end,
	tick = function(s)
		for _, spot in ipairs(s.spots) do
			if not spot.over then
				local m = spot.mid and Monster(spot.mid)
				if m then
					m:getPosition():sendMagicEffect(cfg.effects.bearer)
				else
					spot.over = true
					step(s, T.bearer, s.done + 1, s.need)
				end
			end
		end
	end
}

kinds.totems = {
	setup = function(s)
		for _, spot in ipairs(s.spots) do
			local m = monster(s, spot, {monster = s.spec.monster, health = s.spec.health})
			spot.mid = m and m:getId()
		end
	end,
	tick = function(s)
		s.beat = (s.beat or 0) + 1
		for _, spot in ipairs(s.spots) do
			local m = not spot.over and spot.mid and Monster(spot.mid)
			if not spot.over and not m then
				spot.over = true
				step(s, T.totem, s.done + 1, s.need)
			elseif m and s.beat % s.spec.every == 0 then
				local r = s.spec.radius
				for _, c in ipairs(Game.getSpectators(P(spot), false, false, r, r, r, r) or {}) do
					if c:isMonster() and c:getId() ~= spot.mid and c:getHealth() < c:getMaxHealth() then
						Chaos.heal(c, c:getMaxHealth() * s.spec.heal / 100)
						c:getPosition():sendMagicEffect(s.spec.fx)
					end
				end
			end
		end
	end
}

kinds.carry = {
	setup = function(s)
		s.source = table.remove(s.spots)
		put(s, s.source, s.spec.source, true)
		putAll(s)
	end,
	use = function(s, spot, player)
		local flame = s.flames[player:getGuid()]
		if spot == s.source then
			s.flames[player:getGuid()] = nowMs() + s.spec.lasts * 1000 -- taking it is no step: only a hearth that burns is
			toldOne(player, T.take, s.spec.lasts)
		elseif not spot.over then
			if not flame then
				return toldOne(player, T.cold)
			end
			spot.over = true
			swap(s, spot, s.spec.gone)
			wave(s, spot, s.spec.count or 2)
			step(s, T.fed, s.done + 1, s.need)
		end
	end,
	tick = function(s)
		for _, p in ipairs(s.members()) do
			local ends = s.flames[p:getGuid()]
			if ends and nowMs() >= ends then
				s.flames[p:getGuid()] = nil
				toldOne(p, T.out)
			elseif ends then
				p:getPosition():sendMagicEffect(cfg.effects.carry)
			end
		end
	end
}

kinds.altars = {
	setup = putAll,
	use = function(s, spot, player)
		if spot.over then
			return
		elseif s.asked then
			return toldOne(player, T.altarLate)
		elseif not spot.guards then
			spot.guards = wave(s, spot, s.spec.count)
			return toldOne(player, T.altarGuard)
		elseif anyAlive(spot.guards) then
			return toldOne(player, T.altarGuard)
		end
		spot.over = true
		swap(s, spot, s.spec.gone)
		step(s, T.altar, s.spec.boss)
	end
}

-- four skulls sing a tune, note by note; it is sung again while somebody is near and has not begun to answer
local function sing(s)
	s.singing = nowMs() + #s.tune * s.spec.noteMs
	for i, n in ipairs(s.tune) do
		addEvent(function(tune)
			if X.live[s.id] == s and not s.run.ended and s.tune == tune and s.note == 0 then
				P(s.spots[n]):sendMagicEffect(s.spec.notes[n])
			end
		end, (i - 1) * s.spec.noteMs + 1, s.tune)
	end
end

local function newTune(s)
	s.tune, s.note, s.heard = K.tune(s.spec.first + s.done, #s.spots, math.random), 0, s.beat or 0
end

kinds.echo = {
	setup = function(s)
		s.middle = s.spots[1]
		s.spots = K.corners(s.middle)
		putAll(s)
		newTune(s)
	end,
	use = function(s, spot, player)
		if s.done >= s.need then
			return
		end
		local at
		for i, other in ipairs(s.spots) do
			at = other == spot and i or at
		end
		s.heard = s.beat or 0
		if s.tune[s.note + 1] ~= at then
			s.note = 0
			hurt(player, "energy", cfg.sting, cfg.effects.wrong)
			return say(s, T.sour)
		end
		P(spot):sendMagicEffect(s.spec.notes[at])
		s.note = s.note + 1
		if s.note == #s.tune then
			step(s, T.tune, s.done + 1, s.need)
			if s.done < s.need then
				return newTune(s)
			end
			for _, other in ipairs(s.spots) do
				swap(s, other, s.spec.gone, true) -- still ours to use: the stock pillar would go out at a touch
			end
		end
	end,
	tick = function(s)
		s.beat = (s.beat or 0) + 1
		if s.note > 0 and s.beat - s.heard >= s.spec.idle then
			s.note = 0
		end
		if s.note > 0 or nowMs() < (s.singing or 0) or s.beat - (s.sung or -99) < s.spec.every then
			return
		end
		for _, p in ipairs(s.members()) do
			local at = p:getPosition()
			if at.z == s.middle.z and math.max(math.abs(at.x - s.middle.x), math.abs(at.y - s.middle.y)) <= s.spec.radius then
				s.sung = s.beat
				return sing(s)
			end
		end
	end
}

kinds.race = {
	setup = putAll,
	use = function(s, spot)
		if spot.over then
			return
		end
		spot.over = true
		swap(s, spot, s.spec.gone)
		if not spot.woke then -- a nest that closed again is empty
			spot.woke = true
			wave(s, spot, s.spec.count)
		end
		s.ends = s.ends or nowMs() + s.spec.lasts * 1000
		step(s, T.nest, s.done + 1, s.need)
		if s.done == 1 then
			say(s, T.nestTime, s.spec.lasts)
		end
	end,
	tick = function(s)
		if not s.ends or nowMs() < s.ends then
			return
		end
		s.ends, s.done = nil, 0
		for _, spot in ipairs(s.spots) do
			if spot.over then
				spot.over = false
				swap(s, spot, s.spec.id, true)
			end
		end
		say(s, T.knit, s.done, s.need)
		show(s)
	end
}

kinds.feast = {
	setup = function(s)
		putAll(s)
		for _, spot in ipairs(s.spots) do
			spot.at, spot.calls, spot.guards = 0, 0, {}
		end
	end,
	use = function(s, spot, player)
		if spot.over then
			return
		elseif spot.calls < s.spec.calls and not anyAlive(spot.guards) then
			spot.calls = spot.calls + 1
			spot.guards = wave(s, spot, s.spec.count)
		end
		toldOne(player, T.thirst, s.spec.feed - spot.at)
	end,
	-- a called monster dies with no death event, so the basin looks: who stood beside it a second ago and is no more died there
	tick = function(s)
		local r, best = s.spec.radius, nil
		for _, spot in ipairs(s.spots) do
			if not spot.over then
				for _, id in ipairs(spot.guards) do
					if not Monster(id) then
						spot.at = spot.at + 1
						P(spot):sendMagicEffect(cfg.effects.feast)
					end
				end
				K.heldMore(s, spot, nowMs())
				spot.guards = {}
				for _, c in ipairs(Game.getSpectators(P(spot), false, false, r, r, r, r) or {}) do
					if c:isMonster() and not c:getMaster() then
						spot.guards[#spot.guards + 1] = c:getId()
					end
				end
				if spot.at >= s.spec.feed then
					spot.over = true
					swap(s, spot, s.spec.gone)
					step(s, T.basin, s.done + 1, s.need)
				elseif spot.at > 0 then
					best = math.max(best or 0, math.floor(spot.at * 100 / s.spec.feed))
				end
			end
		end
		if best ~= s.pct then
			s.pct = best
			show(s)
		end
	end
}
X.kinds = kinds

-- ---------------------------------------------------------------- the run
local function clear(s)
	for _, spot in ipairs(s.spots) do
		take(spot)
	end
	if s.source then
		take(s.source)
	end
	for _, id in ipairs(s.made) do -- a monster with no loot dies with no death event: its marks go here
		if ChaosAreaGen and not Monster(id) then
			ChaosAreaGen.scaled[id], ChaosAreaGen.pointOf[id] = nil, nil
		end
	end
	if X.live[s.id] == s then
		X.live[s.id] = nil
	end
end

local function beat(s)
	if X.live[s.id] ~= s then
		return
	end
	if s.run.ended then
		return clear(s)
	end
	local kind = kinds[s.spec.kind]
	if kind.tick and s.done < s.need then
		local ok, err = pcall(kind.tick, s)
		if not ok then
			print("[Chaos dungeon mechanisms] " .. s.area .. ": " .. tostring(err))
		end
	end
	addEvent(beat, cfg.tickMs, s)
end

-- a run starts; members() -> the players inside now. Returns the state, or nil when this dungeon has no mechanism
function X.start(run, dungeonId, entry, members)
	if X.live[dungeonId] then
		clear(X.live[dungeonId])
	end
	local spec = cfg.enabled and entry and cfg.areas[entry.def.id]
	if not spec or entry.def.weekly then
		return nil
	end
	local n = K.rooms(spec)
	entry.places = entry.places or K.places(entry.model)
	local spots = K.pick(entry.places, n, cfg.roomGap, math.random)
	if not spots then
		print("[Chaos dungeon mechanisms] " .. entry.def.id .. ": not enough open rooms")
		return nil
	end
	local s = {id = dungeonId, area = entry.def.id, run = run, def = entry.def, spec = spec, need = spec.need, done = 0,
		optional = spec.optional, stepAt = nowMs(), members = members, flames = {}, spots = {}, made = {}}
	for i, q in ipairs(spots) do
		s.spots[i] = {x = q.x, y = q.y, z = q.z, room = q.room}
	end
	X.live[dungeonId] = s
	run.mech = s
	kinds[spec.kind].setup(s)
	addEvent(beat, cfg.tickMs, s)
	return s
end

function X.holds(run)
	local s = run.mech
	return s ~= nil and K.holds(cfg, s, nowMs(), run.neededAt or run.progressAt)
end

-- the kills are enough and the gate still holds: said once; or it gave way
function X.remind(run)
	local s = run.mech
	if not s.reminded then
		s.reminded = true
		for _, p in ipairs(s.members()) do
			local what = Chaos.t(p, s.spec.title)
			p:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(p, T.holds, s.order and what .. ": " .. orderText(s, p) or what))
		end
	end
end

function X.opened(run)
	local s = run.mech
	if s and not s.optional and s.done < s.need and not s.yielded then
		s.yielded = true
		say(s, T.yields)
	end
end

function X.bossFactor(run)
	local s = run.mech
	if not s then
		return 1
	end
	s.asked = true
	return K.bossFactor(s.spec, s.done)
end

function X.line(run, player)
	return run.mech and payload(run.mech, player) or nil
end

-- the next piece for this player: {x, y, z, act = "use" | "stand" | "fight", id, reach}, or nil when there is none left
function X.nextPiece(run, player)
	local s = run.mech
	if not s or run.ended then
		return nil
	end
	local ends = s.flames[player:getGuid()]
	return K.nextPiece(s, {pos = player:getPosition(), flame = ends ~= nil and nowMs() < ends, at = function(spot)
		local m = spot.mid and Monster(spot.mid)
		return m and m:getPosition() or nil
	end, guarded = function(spot)
		return anyAlive(spot.guards)
	end, guest = function(spot)
		local pos, best, bestD = player:getPosition(), nil, nil
		for _, id in ipairs(spot.guards) do
			local m = Monster(id)
			local at = m and m:getPosition()
			local d = at and math.max(math.abs(at.x - pos.x), math.abs(at.y - pos.y))
			if d and (not bestD or d < bestD) then
				best, bestD = at, d
			end
		end
		return best
	end})
end

function X.greet(run)
	local s = run.mech
	for _, p in ipairs(s and s.members() or {}) do
		p:sendTextMessage(MESSAGE_EVENT_ADVANCE, s.order and Chaos.t(p, s.spec.start, orderText(s, p)) or Chaos.t(p, s.spec.start))
	end
end

-- ---------------------------------------------------------------- events
local action = Action()
function X.onUse(player, _, fromPosition)
	for _, s in pairs(X.live) do
		local mine = false
		for _, p in ipairs(s.members()) do
			mine = mine or p:getId() == player:getId()
		end
		local list = mine and not s.run.ended and s.spots or {}
		for i = 1, #list + 1 do
			local spot = list[i] or (mine and s.source)
			if spot and spot.id and spot.x == fromPosition.x and spot.y == fromPosition.y and spot.z == fromPosition.z then
				if not Chaos.limited(player, "dungeonmech", cfg.use.limitMs) then
					kinds[s.spec.kind].use(s, spot, player)
				end
				return true
			end
		end
	end
	return true
end
action.onUse = X.onUse
action:aid(cfg.aid)
action:register()

-- nobody pushes a piece away, a used one neither: the hook every move asks, wrapped as map_mechs.lua wraps it
if ChaosDepot and ChaosDepot.onMoveItem and ChaosDepot.onMoveItem ~= X.depotMove then
	local raw = ChaosDepot.onMoveItem
	X.depotMove = function(player, item, ...)
		local aid = item:getActionId()
		if aid == cfg.aid or aid == cfg.still then
			return RETURNVALUE_NOTPOSSIBLE
		end
		return raw(player, item, ...)
	end
	ChaosDepot.onMoveItem = X.depotMove
end

return X
