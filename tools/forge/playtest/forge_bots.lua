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
		if v == nil or run.live[k] then -- a wall that opens is looked at each time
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
	local rec = run.via[B.key(from.x, from.y, from.z)]
	rec = rec and rec[k]
	if rec and B.dist(from, q) >= 1 then -- a locked door or a hidden passage: used, by the game's own rules
		ChaosMapMechs.onUse(player, nil, Position(rec.m.at[1], rec.m.at[2], rec.m.at[3]))
	elseif B.dist(from, q) > 1 then -- a ladder, a hole's far side: used, as a player does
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
	if rec then
		if now.x ~= q.x or now.y ~= q.y or now.z ~= q.z then
			bot.nextStep = ms() + 1000
			return false, "mech"
		end
		rec.done = true
	end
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
			local idx = ChaosMapMechs and ChaosMapMechs.idx
			if not (idx and idx.use and idx.use[ChaosMapMechsCore.key(q)]) then -- a hidden passage may look like a teleport: it is used, not walked on
				B.stuck(run.report, q, "escada ou teleporte que não leva a lugar nenhum")
				B.stuck(run.report, q)
				B.stuck(run.report, q)
			end
		end
	end
	B.step(run.report, now)
	S.trod(run, bot, now)
	bot.steps = bot.steps + 1
	return true
end

-- the way to the nearest place nobody has been to; then the monster group left alone the longest
local function newGoal(run, bot, p)
	local free = freeOf(run)
	S.doors(run, bot, Player(bot.name))
	if not bot.cross then
		local way = S.chore(run, bot, p)
		if way then
			return way
		end
	end
	if not bot.done then
		local way, _, _, more = B.way(p, free, function(k, x, y, z)
			if free(x, y, z) == "change" then
				return run.jumps[k] == nil
			end
			return not run.seen[B.cell(x, y, z)]
		end, run.jumps, bot.uses)
		if way then
			return way
		end
		if bot.cross then -- nothing new behind the wall: back to the other things
			bot.cross = nil
			return S.chore(run, bot, p)
		end
		bot.more = more
		if p.z == run.entry.z and not more then -- a search that stopped at its limit has not seen everything
			bot.done = true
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
	end, run.jumps, bot.uses)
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
		if nxt and B.dist(now, nxt) > 1 and not bot.uses[B.key(now.x, now.y, now.z)] then
			bot.way = nil -- the square led somewhere else
		end
	else
		bot.held = (bot.held or 0) + 1
		if bot.held >= (why == "creature" and 6 or why == "mech" and 8 or 1) then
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
	if player:getMaxMana() ~= 1 then -- no spell of its own, no mana shield; draining it each second would count as a fight
		player:setMaxMana(1)
	end
	local share = player:getHealth() / bot.pool
	bot.low = math.min(bot.low, share)
	if now >= bot.nextHeal then
		bot.nextHeal = now + 1000
		player:setHealth(math.min(bot.pool, player:getHealth() + bot.heal))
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
	if bot.talk and (foe or math.max(math.abs(p.x - bot.talk.rec.x), math.abs(p.y - bot.talk.rec.y)) > 3) then
		bot.talk.rec.by, bot.talk = nil, nil -- another time
	end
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
	if bot.talk then
		return S.talk(bot, player, now)
	end
	if run.mode ~= "boss" and now >= bot.nextStep then
		if not bot.way or not bot.way[1] then
			if bot.task then
				S.perform(run, bot, player, now)
				return
			end
			bot.way = newGoal(run, bot, p)
			if not bot.way then
				bot.nextStep = now + 1000
				bot.idle = (bot.idle or 0) + 1
				if p.x ~= run.entry.x and bot.idle % 5 == 0 then -- nothing leads on from here, back to the arrival
					if bot.idle == 5 and not bot.more then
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

-- ------------------------------------------------------------------ mechanisms and NPCs (O1166)
-- A record is one thing to try: {k, n, x, y, z, m = the mechanism, done, by = the robot on its way, untilMs}. Locked doors and passages are ways
-- (bot.uses, run.via); levers, chests, traps, ambushes and NPCs are things a robot goes to. The rules and the prizes are map_mechs.lua's own.
function S.things(run)
	local X = ChaosMapMechs
	local seen = {}
	local function add(m)
		local at = m.at or m.tiles[1]
		if seen[m] or not inside(run, at[1], at[2]) then
			return
		end
		seen[m] = true
		local r = {k = m.k, n = m.n, x = at[1], y = at[2], z = at[3], m = m}
		run.mech[#run.mech + 1] = r
		if m.k == "wall" then
			r.opened, r.missed, r.wait = 0, 0, 0
			run.wall[#run.wall + 1] = r
			for _, t in ipairs(m.tiles) do
				run.live[B.key(t[1], t[2], t[3])] = r
			end
		end
	end
	local idx = X and X.onUse and X.idx
	if idx then
		for _, part in ipairs({idx.use, idx.step, idx.walls}) do
			for _, m in pairs(part) do
				add(m)
			end
		end
	end
	for _, q in ipairs(run.npcs) do
		run.mech[#run.mech + 1] = {k = "npc", name = q.name, x = q.x, y = q.y, z = q.z, bad = q.bad}
	end
	table.sort(run.mech, function(a, b)
		if a.k ~= b.k then
			return a.k < b.k
		end
		return B.key(a.x, a.y, a.z) < B.key(b.x, b.y, b.z)
	end)
end

local function link(run, bot, rec, a, b)
	local from, to = B.key(a[1], a[2], a[3]), B.key(b[1], b[2], b[3])
	run.via[from] = run.via[from] or {}
	run.via[from][to] = rec
	bot.uses[from] = to
end

-- which doors and passages this robot may take now
function S.doors(run, bot, player)
	local R = ChaosMapMechsCore
	for _, rec in ipairs(run.mech) do
		local m = rec.m
		if rec.k == "passage" and not bot.did[rec] then
			bot.did[rec] = true
			for _, d in ipairs(ForgePlayCore.rings(rec, 1)) do
				link(run, bot, rec, {d.x, d.y, d.z}, m.to)
			end
		elseif rec.k == "door" and not bot.did[rec] then
			local may, why, a, item = R.mayEnter(ChaosMapMechs.config, m, {level = player:getLevel(), count = function(id) return player:getItemCount(id) end,
				value = function(key) return player:getStorageValue(key) end})
			if not may and item and bot.done and not rec.done then -- no chest of the piece had it: a player brings it
				player:addItem(item, a)
				rec.given = true
				may = player:getItemCount(item) >= a
			end
			if may then
				bot.did[rec], bot.done, rec.why = true, false, nil
				link(run, bot, rec, m.outside, m.inside)
				link(run, bot, rec, m.inside, m.outside)
			elseif not rec.done then
				rec.why = {what = why, a = a}
			end
		end
	end
end

-- a new square under a robot
function S.trod(run, bot, now)
	local cell, k = B.cell(now.x, now.y, now.z), B.key(now.x, now.y, now.z)
	if not run.seen[cell] then
		run.seen[cell], run.nseen = true, run.nseen + 1
	end
	if run.live[k] then
		run.live[k].passed = true
	end
	local X = ChaosMapMechs
	local m = X and X.idx and X.idx.step and X.idx.step[ChaosMapMechsCore.key(now)]
	for _, rec in ipairs(m and run.mech or {}) do
		if rec.m == m and not rec.done then
			rec.done, rec.made = true, m.k == "ambush" and #(X.alive[m] or {}) or nil
		end
	end
end

-- the levers that would move a closed wall on
local function wanted(run, now)
	local out = {}
	for _, w in ipairs(run.wall) do
		local st = ChaosMapMechs.state[w.m] or {}
		if not w.over and not st.open and now >= w.wait then
			local down = {}
			for _, n in ipairs(st.down or {}) do
				down[n] = true
			end
			if w.m.ordered then
				local n = w.m.levers[#(st.down or {}) + 1]
				out[w.m.map] = out[w.m.map] or {}
				out[w.m.map][n or 0] = true
			else
				for _, n in ipairs(w.m.levers) do
					if not down[n] then
						out[w.m.map] = out[w.m.map] or {}
						out[w.m.map][n] = true
					end
				end
			end
		end
	end
	return out
end

-- the way to the nearest thing still to try, and bot.task; nil when there is none within reach
function S.chore(run, bot, p)
	local now = ms()
	if #run.mech == 0 or now < (bot.choreAt or 0) then
		return nil
	end
	local levers, targets, any = wanted(run, now), {}, false
	for _, rec in ipairs(run.mech) do
		local mine = not rec.by or rec.by == bot.i or now > (rec.untilMs or 0)
		local want, r
		if rec.k == "chest" then
			want, r = not bot.did[rec], 1
		elseif rec.k == "lever" then
			want, r = mine and levers[rec.m.map] and levers[rec.m.map][rec.n], 1
		elseif rec.k == "npc" then
			want, r = mine and not rec.done and not rec.bad, 2
		elseif rec.k == "trap" or rec.k == "ambush" then
			want, r = mine and not rec.done, 0
		end
		if want then
			any = true
			for _, q in ipairs(r == 0 and rec.m.tiles or ForgePlayCore.rings(rec, r)) do
				local k = B.key(q.x or q[1], q.y or q[2], q.z or q[3])
				targets[k] = targets[k] or rec
			end
		end
	end
	if not any then
		return nil
	end
	local here = targets[B.key(p.x, p.y, p.z)]
	local way = here and {} or B.way(p, freeOf(run), function(k) return targets[k] ~= nil end, run.jumps, bot.uses)
	if not way then
		bot.choreAt = now + 5000
		return nil
	end
	local last = way[#way]
	local rec = here or targets[B.key(last.x, last.y, last.z)]
	rec.by, rec.untilMs, bot.task = bot.i, now + 30000, rec
	return way
end

local function by(p, rec, r)
	return p.z == rec.z and math.max(math.abs(p.x - rec.x), math.abs(p.y - rec.y)) <= r
end

function S.perform(run, bot, player, now)
	local rec, p, X = bot.task, player:getPosition(), ChaosMapMechs
	bot.task, bot.nextStep = nil, now + 500
	if rec.k == "npc" then
		if by(p, rec, 2) then
			player:say("hi", TALKTYPE_SAY)
			rec.untilMs = now + 60000
			bot.talk = {rec = rec, at = now, next = {}, said = {hi = true}, heard = 0, n = 0}
		end
		return
	end
	if (rec.k ~= "lever" and rec.k ~= "chest") or not by(p, rec, 1) then
		return
	end
	X.onUse(player, nil, Position(rec.x, rec.y, rec.z))
	if rec.k == "chest" then
		bot.did[rec] = true
		local key = ChaosMapMechsCore.storage(X.config, rec.m)
		if key and ChaosMapMechsCore.taken(rec.m, player:getStorageValue(key)) then
			rec.done, rec.why = true, nil
		elseif not rec.done and player:getLevel() < rec.m.level then
			rec.why = {what = "needLevel", a = rec.m.level}
		end
		return
	end
	rec.done, rec.by = true, nil
	for _, w in ipairs(run.wall) do
		local st = X.state[w.m]
		if st and st.open and not w.open then
			w.open, w.opened, w.seenAt, w.done, w.through = true, w.opened + 1, run.nseen, true, w.passed
			w.passed = false
			for _, b in ipairs(run.bots) do
				b.done = false
			end
			local tiles = {}
			for _, t in ipairs(w.m.tiles) do
				tiles[B.key(t[1], t[2], t[3])] = true
			end
			bot.way = B.way(p, freeOf(run), function(k) return tiles[k] end, run.jumps, bot.uses)
			bot.cross = bot.way and w or nil
		end
	end
end

-- a wall that closed: worth opening again only while something new was found behind it
function S.walls(run, now)
	for _, w in ipairs(run.wall) do
		local st = ChaosMapMechs.state[w.m]
		if w.open and not (st and st.open) then
			w.open, w.wait = false, now + 3000
			local new = w.passed and run.nseen > w.seenAt
			w.missed = new and 0 or w.missed + 1
			w.over = w.missed >= 2 or w.opened >= 8
			w.passed = w.passed or w.through
			for _, b in ipairs(run.bots) do
				if b.cross == w then
					b.cross = nil
				end
			end
		end
	end
end

-- one talk: "hi", then up to four of the words the NPC offers, then "bye". What it answers comes from the robot's connection (S.hear)
function S.talk(bot, player, now)
	local t = bot.talk
	if t.heard == 0 then
		if now - t.at > 12000 then
			t.rec.silent, t.rec.done, bot.talk = true, true, nil
		end
		return
	end
	if now - t.at < 2000 then
		return
	end
	local word = t.n < 4 and table.remove(t.next, 1)
	if not word and now - t.at < 4000 then
		return
	end
	player:say(word or "bye", TALKTYPE_SAY)
	t.at, t.n = now, t.n + 1
	if not word then
		t.rec.done, t.rec.silent, bot.talk = true, nil, nil
	end
end

function S.hear(list)
	local run = S.run
	for _, h in ipairs(run and list or {}) do
		local t = run.byName[h.bot] and run.byName[h.bot].talk
		if t and t.rec.name:lower() == h.who:lower() then
			t.heard = t.heard + 1
			for _, w in ipairs(h.words) do
				if not t.said[w:lower()] then
					t.said[w:lower()] = true
					t.next[#t.next + 1] = w
				end
			end
		end
	end
	return true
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
			S.walls(run, now)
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
		bot.uses, bot.did = setmetatable({}, {__index = run.uses}), {}
		if run.mode == "map" and not player:getSlotItem(CONST_SLOT_BACKPACK) then
			player:addItem(1988, 1)
		end
	end
	if run.mode == "map" then
		S.things(run)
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
		dry = {}, first = {}, foes = {}, live = {}, via = {}, mech = {}, wall = {}, nseen = 0, npcs = a.npcs or {}, phases = {}, errors = {}, n = 0, report = B.newReport()}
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

-- the squares a walker gets to from the arrival with what was learnt on the way, how many cells of them were visited, and true when there was
-- more to look at. Asked once, at the end of a run: the search may fill the whole box on several floors.
S.REACH_MOST = 1000000
local function reach(run)
	local free, uses = freeOf(run), setmetatable({}, {__index = run.uses})
	for from, to in pairs(run.via) do
		for k, rec in pairs(to) do
			if rec.done then
				uses[from] = k
			end
		end
	end
	local b = run.box
	local most = math.max(B.MAX_NODES, math.min(S.REACH_MOST, (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1) * 16))
	local _, n, back, more = B.way(run.entry, function(x, y, z)
		local w = run.live[B.key(x, y, z)]
		return w and w.opened > 0 or free(x, y, z)
	end, function() return false end, run.jumps, uses, most)
	local cells, all, been = {}, 0, 0
	for k in pairs(back) do
		local p = B.at(k)
		local c = B.cell(p.x, p.y, p.z)
		if not cells[c] then
			cells[c], all = true, all + 1
			been = been + (run.seen[c] and 1 or 0)
		end
	end
	return n, all, been, back, more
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
			local n, all, been, back, more = reach(run)
			out.reach = {squares = n, cells = all, visited = been}
			out.far = {}
			for _, s in ipairs(run.spawns) do
				local how = s.bad and "bad" or not s.reached and ((more or back[B.key(s.x, s.y, s.z)]) and "late" or "never") or nil
				if how then
					out.far[#out.far + 1] = {x = s.x, y = s.y, z = s.z, name = s.name, how = how}
				end
			end
			out.mechs = {}
			for _, r in ipairs(run.mech) do
				local near = more or back[B.key(r.x, r.y, r.z)]
				for _, d in ipairs(ForgePlayCore.rings(r, r.k == "npc" and 2 or 1)) do
					near = near or back[B.key(d.x, d.y, d.z)]
				end
				out.mechs[#out.mechs + 1] = {k = r.k, n = r.n, name = r.name, x = r.x, y = r.y, z = r.z, done = r.done or false, near = near and true or false, why = r.why,
					given = r.given, made = r.made, bad = r.bad, silent = r.silent, opened = r.opened, passed = r.passed, secs = r.m and r.m.secs}
			end
		end
	end
	return out
end
print("[ForgeBots] ready")
