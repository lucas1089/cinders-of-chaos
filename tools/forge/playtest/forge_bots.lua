-- TEST ONLY: never shipped (it is not under server/data). The Forge puts it into its own throwaway copy of the server as
-- data/scripts/zz_forge_robots.lua. The characters "Loadbot ..." are logged in by server/tools/loadtest.py and stand still; this script
-- plays them: they walk the map, fight and die. A robot has the numbers of the typical character of its class and level (damage, pool,
-- healing, share of a hit that gets through) as the balance models give them (tools/forge/bot_numbers.py), so nothing depends on gear.
-- The monsters, their blows, the experience and the boss's mechanics are the game's own.
-- Loaded after zz_forge_play.lua, whose requests "bots" and "botsays" come here.

dofile("data/forge_bots_core.lua")
local B = ForgeBotsCore
ForgeBots = ForgeBots or {}
local S = ForgeBots
local TICK = 100
local UP = {[1386] = true, [3678] = true, [5543] = true, [22845] = true, [22846] = true} -- used from below; the stock teleport action
local DOWN = {[430] = true, [8580] = true}
local KINDS = {COMBAT_PHYSICALDAMAGE, COMBAT_ENERGYDAMAGE, COMBAT_FIREDAMAGE, COMBAT_HOLYDAMAGE, COMBAT_DEATHDAMAGE, COMBAT_ICEDAMAGE, COMBAT_EARTHDAMAGE}

local function ms()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function plain(p)
	return {x = p.x, y = p.y, z = p.z}
end

-- ------------------------------------------------------------------ the ground
local function inside(run, x, y)
	local b = run.box
	return x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2
end

local function look(run, x, y, z)
	if not inside(run, x, y) then
		return false
	end
	local tile = Tile(Position(x, y, z))
	if not tile or not tile:getGround() then
		return false
	end
	if tile:hasFlag(TILESTATE_FLOORCHANGE) or tile:hasFlag(TILESTATE_TELEPORT) then
		return "change"
	end
	for _, it in ipairs(tile:getItems() or {}) do
		local id, k = it:getId(), B.key(x, y, z)
		if UP[id] then
			run.uses[k] = B.key(x, y + 1, z - 1)
			for _, d in ipairs(B.DIRS) do
				run.uses[B.key(x + d[1], y + d[2], z)] = run.uses[k]
			end
		elseif DOWN[id] then
			run.uses[k] = B.key(x, y, z + 1)
		end
	end
	return not tile:hasFlag(TILESTATE_BLOCKSOLID)
end

local function freeOf(run)
	return function(x, y, z)
		local k = B.key(x, y, z)
		local v = run.ground[k]
		if v == nil then
			v = look(run, x, y, z)
			run.ground[k] = v
		end
		if v and (run.shut[k] or 0) > ms() then
			return false
		end
		return v
	end
end

-- ------------------------------------------------------------------ monsters
local function foesNear(p, range)
	local out = {}
	for _, c in ipairs(Game.getSpectators(p, false, false, range, range, range, range)) do
		if c:isMonster() and not c:getMaster() and c:getHealth() > 0 then
			out[#out + 1] = c
		end
	end
	return out
end

local function hurt(run, bot, player, foe, want)
	local name, id = foe:getName(), foe:getId()
	local key = name .. bot.i
	local kind = KINDS[(run.kind[key] or 0) % #KINDS + 1]
	local before = foe:getHealth()
	local n = B.blow(want, run.rate[key])
	run.first[id] = run.first[id] or ms()
	doTargetCombatHealth(player, foe, kind, -n, -n, CONST_ME_NONE)
	local now = Monster(id)
	local left = now and now:getHealth() or 0
	if left <= 0 then
		B.killed(run.report, name, (ms() - run.first[id]) / 1000)
		run.first[id] = nil
		return
	end
	if left < before then
		run.rate[key], run.dry[key] = B.learn(run.rate[key], n, before - left), 0
	else
		run.dry[key] = (run.dry[key] or 0) + 1
		if run.dry[key] % 4 == 0 then -- it may be immune: another element
			run.kind[key] = (run.kind[key] or 0) + 1
			run.rate[key] = nil
		end
	end
end

local function swing(run, bot, player, foe)
	local n = 0
	hurt(run, bot, player, foe, bot.dps1)
	local side = (bot.dps5 - bot.dps1) / 4
	if side <= 0 then
		return
	end
	local at, id = foe:getPosition(), foe:getId()
	for _, c in ipairs(foesNear(at, 3)) do
		if n >= 4 then
			break
		end
		if c:getId() ~= id then
			n = n + 1
			hurt(run, bot, player, c, side)
		end
	end
end

-- ------------------------------------------------------------------ steps
local function pace(player, tile)
	local ground = tile and tile:getGround()
	local s = ground and ItemType(ground:getId()).getSpeed and ItemType(ground:getId()):getSpeed() or 150
	return B.stepMs(player:getSpeed(), s and s > 0 and s or 150)
end

-- one step toward q; learns where a stair or a teleport leads
local function stepTo(run, bot, player, q)
	local from = player:getPosition()
	local k, free = B.key(q.x, q.y, q.z), freeOf(run)
	if B.dist(from, q) > 1 then -- a ladder, a hole's far side: used, as a player does
		player:teleportTo(Position(q.x, q.y, q.z))
	else
		local dx, dy = q.x - from.x, q.y - from.y
		local dir = dy < 0 and DIRECTION_NORTH or dy > 0 and DIRECTION_SOUTH or dx > 0 and DIRECTION_EAST or DIRECTION_WEST
		if dx ~= 0 and dy ~= 0 then
			dir = dy < 0 and (dx < 0 and DIRECTION_NORTHWEST or DIRECTION_NORTHEAST) or (dx < 0 and DIRECTION_SOUTHWEST or DIRECTION_SOUTHEAST)
		end
		player:move(dir)
	end
	local now = player:getPosition()
	bot.nextStep = ms() + pace(player, Tile(from)) * ((q.x ~= from.x and q.y ~= from.y) and 3 or 1)
	if now == from then
		local tile = Tile(Position(q.x, q.y, q.z))
		if tile and (tile:getCreatureCount() or 0) > 0 then
			return false, "creature"
		end
		if B.stuck(run.report, q, "o passo foi recusado") >= 3 then
			run.shut[k] = ms() + 60000
		end
		return false, "refused"
	end
	if free(q.x, q.y, q.z) == "change" then
		if now.x ~= q.x or now.y ~= q.y or now.z ~= q.z then
			run.jumps[k] = B.key(now.x, now.y, now.z)
		else
			run.ground[k] = true -- it leads nowhere: a plain square
			B.stuck(run.report, q, "escada ou teleporte que não leva a lugar nenhum")
			B.stuck(run.report, q)
			B.stuck(run.report, q)
		end
	end
	B.step(run.report, now)
	run.seen[B.cell(now.x, now.y, now.z)] = true
	bot.steps = bot.steps + 1
	return true
end

-- the way to the nearest place nobody has been to; then the monster group left alone the longest
local function newGoal(run, bot, p)
	local free = freeOf(run)
	if not run.done then
		local way = B.way(p, free, function(k, x, y, z)
			if free(x, y, z) == "change" then
				return run.jumps[k] == nil
			end
			return not run.seen[B.cell(x, y, z)]
		end, run.jumps, run.uses)
		if way then
			return way
		end
		if p.z == run.entry.z then
			run.done = true
		end
	end
	local best
	for _, s in ipairs(run.spawns) do
		if s.reached and (not best or (s.visit or 0) < (best.visit or 0)) then
			best = s
		end
	end
	if not best then
		return nil
	end
	best.visit = ms()
	return B.way(p, free, function(_, x, y, z)
		return z == best.z and math.abs(x - best.x) <= 1 and math.abs(y - best.y) <= 1
	end, run.jumps, run.uses)
end

local function follow(run, bot, player)
	local q = bot.way and bot.way[1]
	if not q then
		bot.way = nil
		return
	end
	local ok, why = stepTo(run, bot, player, q)
	if ok then
		table.remove(bot.way, 1)
		bot.held = 0
		local now, nxt = player:getPosition(), bot.way[1]
		if nxt and B.dist(now, nxt) > 1 and not run.uses[B.key(now.x, now.y, now.z)] then
			bot.way = nil -- the square led somewhere else
		end
	else
		bot.held = (bot.held or 0) + 1
		if bot.held >= (why == "creature" and 6 or 1) then
			bot.way, bot.held = nil, 0
		end
	end
end

-- ------------------------------------------------------------------ one robot, one tick
local function count(run)
	for _, bot in ipairs(run.bots) do
		local player = bot.exp and Player(bot.name)
		if player then
			bot.gained = player:getExperience() - bot.exp
		end
	end
end

local function finish(run, why)
	if not run.over then
		count(run)
		run.over, run.ended = why, ms()
	end
end

-- the boss, or the first of the pack that still stands
local function boss(run)
	for _, id in ipairs(run.foes) do
		local m = Monster(id)
		if m and m:getHealth() > 0 then
			return m
		end
	end
end

local function dodge(run, bot, player)
	local M = ChaosBossMech
	local b = boss(run)
	local d = b and M and M.dangerFor and M.dangerFor(b:getId(), player:getPosition(), player:getId())
	if not d then
		bot.mark = nil
		return false
	end
	local p = player:getPosition()
	if not d.goal and not d.route then
		return false
	end
	if not bot.mark then
		bot.mark = {care = math.random() < run.care}
	end
	if not bot.mark.care then
		return false
	end
	local q = d.route and d.route[1] or d.goal
	if q and ms() >= bot.nextStep and (q.x ~= p.x or q.y ~= p.y) then
		if B.dist(p, q) > 1 then
			q = {x = p.x + math.max(-1, math.min(1, q.x - p.x)), y = p.y + math.max(-1, math.min(1, q.y - p.y)), z = p.z}
		end
		stepTo(run, bot, player, q)
	end
	return true
end

local function act(run, bot)
	local player = Player(bot.name)
	if not player then
		bot.lost = (bot.lost or 0) + 1
		return
	end
	local now = ms()
	if bot.out then
		if now < bot.out or run.mode == "boss" then
			return
		end
		bot.out = nil
		player:teleportTo(Position(run.entry.x, run.entry.y, run.entry.z))
		bot.way = nil
	end
	if player:getMaxHealth() ~= bot.pool then
		player:setMaxHealth(bot.pool)
		player:setHealth(bot.pool)
	end
	local share = player:getHealth() / bot.pool
	bot.low = math.min(bot.low, share)
	if now >= bot.nextHeal then
		bot.nextHeal = now + 1000
		player:setHealth(math.min(bot.pool, player:getHealth() + bot.heal))
		player:addMana(-player:getMana())
	end
	local p = player:getPosition()
	local foe = bot.foe and Monster(bot.foe)
	if foe and (foe:getHealth() <= 0 or B.dist(p, foe:getPosition()) > 10) then
		foe = nil
	end
	if run.mode == "boss" then
		local moved = dodge(run, bot, player)
		local adds = {}
		for _, id in ipairs(ChaosBossMech and ChaosBossMech.addsFor and run.bossId and ChaosBossMech.addsFor(run.bossId) or {}) do
			adds[#adds + 1] = Monster(id)
		end
		foe = adds[1] or foe or boss(run)
		if moved then
			if foe and now >= bot.nextHit and B.dist(player:getPosition(), foe:getPosition()) <= bot.reach then
				bot.nextHit = now + 1000
				swing(run, bot, player, foe)
			end
			return
		end
	elseif not foe then
		local best
		for _, c in ipairs(foesNear(p, 7)) do
			local d = B.dist(p, c:getPosition())
			if (not best or d < best) and (bot.skip[c:getId()] or 0) < now then
				foe, best = c, d
			end
		end
	end
	bot.foe = foe and foe:getId() or nil
	if foe then
		bot.fight = bot.fight + TICK
		local q = foe:getPosition()
		if B.dist(p, q) <= bot.reach and p:isSightClear(q) then
			bot.chase = nil
			if now >= bot.nextHit then
				bot.nextHit = now + 1000
				swing(run, bot, player, foe)
			end
			return
		end
		bot.chase = bot.chase or now
		if now - bot.chase > 8000 and run.mode ~= "boss" then -- it cannot be reached from here
			bot.skip[foe:getId()] = now + 20000
			bot.foe, bot.chase = nil, nil
			return
		end
		if now >= bot.nextStep then
			local way = player:getPathTo(q, 0, bot.reach, true, true)
			if way and way[1] then
				local t = Position(p.x, p.y, p.z)
				t:getNextPosition(way[1], 1)
				if freeOf(run)(t.x, t.y, t.z) ~= "change" then
					stepTo(run, bot, player, t)
				end
				bot.way = nil
			else
				bot.nextStep = now + 300
			end
		end
		return
	end
	bot.chase = nil
	if run.mode ~= "boss" and now >= bot.nextStep then
		if not bot.way or not bot.way[1] then
			bot.way = newGoal(run, bot, p)
			if not bot.way then
				bot.nextStep = now + 1000
				bot.idle = (bot.idle or 0) + 1
				if p.x ~= run.entry.x and bot.idle % 5 == 0 then -- nothing leads on from here, back to the arrival
					if bot.idle == 5 then
						for _ = 1, 3 do
							B.stuck(run.report, p, "não há saída daqui")
						end
					end
					player:teleportTo(Position(run.entry.x, run.entry.y, run.entry.z))
				end
				return
			end
		end
		follow(run, bot, player)
	end
end

-- ------------------------------------------------------------------ the monsters come back, as a spawn does
local function respawn(run, now)
	for _, s in ipairs(run.spawns) do
		local m = s.id and Monster(s.id)
		if m then
			s.gone = nil
		elseif s.id or s.gone then
			s.gone = s.gone or now
			s.id = nil
			if now - s.gone >= (s.every or 60) * 1000 then
				local at = Position(s.x, s.y, s.z)
				if #Game.getSpectators(at, false, true, 8, 8, 6, 6) == 0 then
					local new = Game.createMonster(s.name, at, true, true)
					if new then
						s.id, s.gone = new:getId(), nil
					end
				end
			end
		end
	end
end

local function near(run)
	for _, bot in ipairs(run.bots) do
		local player = Player(bot.name)
		local p = player and player:getPosition()
		if p then
			for _, s in ipairs(run.spawns) do
				if not s.reached and s.z == p.z and math.abs(s.x - p.x) <= 7 and math.abs(s.y - p.y) <= 5 and p:isSightClear(Position(s.x, s.y, s.z)) then
					s.reached = true
				end
			end
		end
	end
end

local function tick(token)
	local run = S.run
	if not run or run.token ~= token or run.over then
		return
	end
	addEvent(tick, TICK, token)
	local now = ms()
	if not run.started then
		local n = 0
		for _, bot in ipairs(run.bots) do
			n = n + (S.ready[bot.name] and Player(bot.name) and 1 or 0)
		end
		if n < #run.bots then
			if now - run.made > 60000 then
				finish(run, "login")
			end
			return
		end
		S.begin(run, now)
		return
	end
	if now >= run.untilMs then
		return finish(run, "time")
	end
	run.n = run.n + 1
	if run.n % 10 == 0 then
		if run.mode == "map" then
			respawn(run, now)
			near(run)
		else
			local b = boss(run)
			if not b then
				return finish(run, "won")
			end
			local sum = 0
			for _, id in ipairs(run.foes) do
				local m = Monster(id)
				sum = sum + (m and m:getHealth() or 0)
			end
			run.left = sum / math.max(1, run.bossHealth)
			local ph = ChaosBossMech and ChaosBossMech.phaseOf and ChaosBossMech.phaseOf(run.bossId)
			if type(ph) == "number" and ph ~= run.phase then
				run.phase = ph
				run.phases[#run.phases + 1] = {phase = ph, at = math.floor((now - run.started) / 1000)}
			end
			local tally = ChaosBossMech and ChaosBossMech.tallyFor and ChaosBossMech.tallyFor(run.bossId)
			run.tally = type(tally) == "table" and tally or run.tally
		end
	end
	local up = 0
	for _, bot in ipairs(run.bots) do
		local ok, why = pcall(act, run, bot)
		if not ok then
			run.errors[#run.errors + 1] = #run.errors < 5 and tostring(why) or nil
		end
		up = up + (bot.out and 0 or 1)
	end
	if run.mode == "boss" and up == 0 and not run.over then
		finish(run, boss(run) and "lost" or "won")
	end
end

-- the arrival: the free square nearest to the asked one
local function arrival(run)
	local free = freeOf(run)
	for _, p in ipairs(ForgePlayCore.rings(run.entry, 12)) do
		if free(p.x, p.y, p.z) == true then
			return p
		end
	end
end

function S.begin(run, now)
	run.entry = arrival(run)
	if not run.entry then
		return finish(run, "noentry")
	end
	run.started, run.untilMs = now, now + run.seconds * 1000
	for i, bot in ipairs(run.bots) do
		local player = Player(bot.name)
		bot.i, bot.steps, bot.fight, bot.low, bot.skip = i, 0, 0, 1, {}
		bot.nextStep, bot.nextHeal, bot.nextHit = now + i * 120, now, now + i * 90
		player:registerEvent("ForgeBotsHurt")
		player:registerEvent("ForgeBotsDeath")
		player:teleportTo(Position(run.entry.x, run.entry.y, run.entry.z))
		player:setMaxHealth(bot.pool)
		player:setHealth(bot.pool)
		bot.exp = player:getExperience()
		bot.level = player:getLevel()
	end
	if run.mode == "map" then
		for _, s in ipairs(run.spawns) do
			local m = MonsterType(s.name) and Game.createMonster(s.name, Position(s.x, s.y, s.z), true, true)
			if m then
				s.id = m:getId()
			else
				s.bad = true
			end
		end
	else
		run.bossHealth, run.left = 0, 1
		for _ = 1, run.boss.count do
			local m = MonsterType(run.boss.name) and Game.createMonster(run.boss.name, Position(run.boss.x, run.boss.y, run.boss.z), true, true)
			if m then
				run.foes[#run.foes + 1] = m:getId()
				run.bossHealth = run.bossHealth + m:getMaxHealth()
			end
		end
		run.bossId = run.foes[1]
		if not run.bossId then
			return finish(run, "noboss")
		end
	end
end

-- a robot's body: the share of a hit that gets through its class's armour, absorbs, blocks and dodges
local hurtEv = CreatureEvent("ForgeBotsHurt")
function hurtEv.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local run = S.run
	local bot = run and run.byName[creature:getName()]
	if not bot or primaryType == COMBAT_HEALING then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	if bot.out or run.over then
		return 0, primaryType, 0, secondaryType
	end
	local a, b = math.floor(primaryDamage * bot.through), math.floor(secondaryDamage * bot.through)
	bot.taken = (bot.taken or 0) + math.abs(a) + math.abs(b)
	return a, primaryType, b, secondaryType
end
hurtEv:register()

local death = CreatureEvent("ForgeBotsDeath")
function death.onPrepareDeath(creature, killer)
	local run = S.run
	local bot = run and run.byName[creature:getName()]
	if not bot then
		return true
	end
	if not bot.out and not run.over then
		local d = plain(creature:getPosition())
		d.bot, d.by, d.at = bot.i, killer and killer:getName() or "?", math.floor((ms() - run.started) / 1000)
		run.report.deaths[#run.report.deaths + 1] = d
		bot.out = ms() + B.REST * 1000
		bot.low, bot.foe = 0, nil
		if run.mode == "boss" then -- out of the arena, as a dead player is
			creature:teleportTo(Position(run.away.x, run.away.y, run.away.z))
		end
	end
	creature:setHealth(creature:getMaxHealth())
	return false
end
death:register()

S.ready = S.ready or {}
local login = CreatureEvent("ForgeBotsLogin")
function login.onLogin(player)
	local name = player:getName()
	if name:sub(1, 8) == "Loadbot " then
		local id = player:getId()
		S.ready[name] = nil
		addEvent(function()
			if Player(id) then
				S.ready[name] = true
			end
		end, 2000)
	end
	return true
end
login:register()

-- ------------------------------------------------------------------ what the Forge asks
function S.start(a)
	S.stop()
	local now = ms()
	local run = {token = (S.token or 0) + 1, made = now, mode = a.mode, seconds = a.seconds, entry = a.entry, box = a.box, bots = a.bots, byName = {},
		spawns = a.spawns or {}, boss = a.boss, away = a.away, care = a.care or 1, ground = {}, shut = {}, jumps = {}, uses = {}, seen = {}, kind = {}, rate = {},
		dry = {}, first = {}, foes = {}, phases = {}, errors = {}, n = 0, report = B.newReport()}
	S.token = run.token
	for _, b in ipairs(run.bots) do
		run.byName[b.name] = b
	end
	S.run = run
	addEvent(tick, TICK, run.token)
	return true, #run.bots .. " robôs"
end

function S.stop()
	local run = S.run
	if run then
		finish(run, "stopped")
		for _, s in ipairs(run.spawns) do
			local m = s.id and Monster(s.id)
			if m then
				m:remove()
			end
		end
		for _, id in ipairs(run.foes) do
			local m = Monster(id)
			if m then
				m:remove()
			end
		end
		for _, bot in ipairs(run.bots) do
			local player = Player(bot.name)
			if player then
				player:remove()
			end
			S.ready[bot.name] = nil
		end
	end
	return true, "parado"
end

-- the squares a walker gets to from the arrival with what was learnt on the way, and how many cells of them were visited
local function reach(run)
	local _, n, back = B.way(run.entry, freeOf(run), function() return false end, run.jumps, run.uses)
	local cells, all, been = {}, 0, 0
	for k in pairs(back) do
		local p = B.at(k)
		local c = B.cell(p.x, p.y, p.z)
		if not cells[c] then
			cells[c], all = true, all + 1
			been = been + (run.seen[c] and 1 or 0)
		end
	end
	return n, all, been, back
end

function S.state(full)
	local run = S.run
	if not run then
		return {none = true}
	end
	local now = run.ended or ms()
	local secs = run.started and math.max(1, (now - run.started) / 1000) or 0
	local out = {mode = run.mode, over = run.over, secs = math.floor(secs), of = run.seconds, bots = {}, deaths = #run.report.deaths, errors = run.errors, left = run.left,
		phases = run.phases, bossHealth = run.bossHealth}
	if not run.over then
		count(run)
	end
	for _, bot in ipairs(run.bots) do
		local player = Player(bot.name)
		out.bots[#out.bots + 1] = {name = bot.name, online = player ~= nil, exp = bot.gained or 0, steps = bot.steps or 0, fight = math.floor((bot.fight or 0) / 1000),
			low = math.floor((bot.low or 1) * 100), taken = bot.taken or 0}
	end
	if run.tally then
		out.tally = {fired = run.tally.fired, exposed = run.tally.exposed, taken = run.tally.taken}
	end
	if full then
		out.report = B.plain(run.report)
		if run.mode == "map" then
			local n, all, been, back = reach(run)
			out.reach = {squares = n, cells = all, visited = been}
			out.far = {}
			for _, s in ipairs(run.spawns) do
				local how = s.bad and "bad" or not s.reached and (back[B.key(s.x, s.y, s.z)] and "late" or "never") or nil
				if how then
					out.far[#out.far + 1] = {x = s.x, y = s.y, z = s.z, name = s.name, how = how}
				end
			end
		end
	end
	return out
end
print("[ForgeBots] ready")
