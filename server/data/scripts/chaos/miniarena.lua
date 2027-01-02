-- The small arena of three scheduled mini-events (O1349): Soot Swarm, Safe Ground and Fire Rain. Engine glue; the games are
-- miniarena_core.lua, the numbers minievents_config.lua `arena` and kinds[*].arena, tests tests/miniarena_test.lua and
-- tests/minievents_test.lua. minievents.lua runs the event (schedule, HUD, scores, rewards) and calls in here:
--   X.ready()              the room is there (built at the first need), or false and why
--   X.enter(player, run)   the Join button: into the room, or false and a text
--   X.begin(run)           the door closes, the game starts
--   X.close(run)           everybody home, the chasers and the marks gone; safe to call at any time
--   X.watch(run)           once a second: a loop that died is started again, a room without an event is emptied
--   X.hud(guid)            what the event HUD shows beside the score
-- The server decides by where a player stands. Inside nobody is hurt, nobody casts or pushes, everybody walks at the same
-- speed, a summon is sent away. A player leaves by being out, by the end, by logging out or after offlineSeconds without a
-- connection, and goes back to where it stood when it joined (the temple when that is no floor any more). After a crash
-- the login sends a character saved in the room to its temple.
-- The chasers are NPCs (data/npc, install step miniarena), moved only from here.
-- Engine API used: Game.createTile / createItem / createNpc / getSpectators, Creature:teleportTo / changeSpeed, addEvent,
-- CreatureEvent, EventCallback onMoveCreature. Lua 5.1 / LuaJIT. Not run on a live server.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not (ChaosMiniArenaCore and ChaosMiniArenaCore.step) then
	dofile("data/scripts/chaos/miniarena_core.lua")
end
if not ChaosArenaLook then
	dofile("data/scripts/chaos/arenalook_core.lua")
end
Chaos.miniEventsConfig = Chaos.miniEventsConfig or dofile("data/scripts/chaos/minievents_config.lua")

ChaosMiniArena = ChaosMiniArena or {}
local X = ChaosMiniArena
local A = ChaosMiniArenaCore
-- {sid, members = {guid -> {cid, ret, delta, offAt}}, joined, game, npcs = {id -> cid}, run, startAt, tickAt, cleanAt}
X.session = X.session or nil
X.seq = X.seq or 0
X.built = X.built or false

local EVENTS = {"ChaosMiniArenaHealth", "ChaosMiniArenaPrepareDeath"}

local function C()
	return Chaos.miniEventsConfig.arena
end

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

local function log(text)
	print("[Chaos minievent] arena: " .. text)
end

local function tell(player, text)
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, text))
end

local function toPos(t)
	return Position(t.x, t.y, t.z)
end

local function posOf(x, y)
	return toPos(A.toMap(C(), x, y))
end

function X.at(pos)
	return A.inBox(C(), pos)
end

local function memberOf(player)
	local s = X.session
	local m = s and player and s.members[player:getGuid()]
	return m and m.cid == player:getId() and m or nil
end

function X.isInside(player)
	return memberOf(player) ~= nil
end

Chaos.registerInstance("miniarena", {label = "a mini-event", inside = X.isInside, at = X.at})

-- ======================================================================== the room
function X.ready()
	local cfg = C()
	if not cfg.enabled then
		return false, "switched off"
	end
	if X.built then
		return true
	end
	local foot, walls = A.footprint(cfg), {}
	for _, t in ipairs(foot) do
		-- tiles made at runtime are gone after a restart and X.built outlives a script reload: a tile here belongs to the map
		if Tile(toPos(t)) then
			return false, string.format("tile %d,%d,%d already exists in the map", t.x, t.y, t.z)
		end
		if t.wall then
			walls[#walls + 1] = t
		end
	end
	local wallAt = ChaosArenaLook.wallPlacer(cfg.wallId, walls)
	for _, t in ipairs(foot) do
		local pos = toPos(t)
		Game.createTile(pos, true)
		Game.createItem(cfg.groundId, 1, pos)
		local id = t.wall and wallAt(t.x, t.y)
		if id then
			Game.createItem(id, 1, pos)
		end
	end
	X.built = true
	return true
end

-- ======================================================================== in and out
local function pin(player, m)
	local d = A.speedDelta(player:getSpeed(), C().speed)
	if d ~= 0 then
		player:changeSpeed(d)
		m.delta = m.delta + d
	end
end

-- the speed is given back by what was taken; then home, unless something else moved the player away already
local function release(player, m)
	for _, name in ipairs(EVENTS) do
		player:unregisterEvent(name)
	end
	if m.delta ~= 0 then
		player:changeSpeed(-m.delta)
		m.delta = 0
	end
	if not X.at(player:getPosition()) then
		return
	end
	local home = toPos(m.ret)
	local tile = Tile(home)
	if not (tile and tile:getGround() and player:teleportTo(home)) then
		home = player:getTown():getTemplePosition()
		player:teleportTo(home)
	end
	home:sendMagicEffect(CONST_ME_TELEPORT)
end

-- out of the members first: nothing in release() may find the player inside again
local function drop(guid)
	local s = X.session
	local m = s and s.members[guid]
	if not m then
		return nil
	end
	s.members[guid] = nil
	local player = Player(m.cid)
	if player then
		release(player, m)
	end
	return player
end

function X.count()
	local n = 0
	for _ in pairs(X.session and X.session.members or {}) do
		n = n + 1
	end
	return n
end

local function refusal(player)
	local cfg = C()
	if X.count() >= cfg.maxPlayers then
		return "The arena of this mini-event is full."
	end
	if Chaos.isMultiClient and Chaos.isMultiClient(player) then
		return "You cannot join while another character from your connection is online."
	end
	if Chaos.inAnyInstance(player) then
		return "Leave the place you are in first, then join."
	end
	local tile = Tile(player:getPosition())
	if Chaos.inCombat(player) or not (tile and tile:hasFlag(TILESTATE_PROTECTIONZONE)) then
		return "You can only join from a protection zone, out of combat."
	end
	return Chaos.cargoBlock and Chaos.cargoBlock(player) or nil -- O1353: asked last, a second try leaves the cargo behind
end

local function schedule(sid)
	addEvent(function(id)
		ChaosMiniArena.loop(id)
	end, C().tickMs, sid)
end

local function openSession(run)
	X.seq = X.seq + 1
	local t = nowMs()
	X.session = {sid = X.seq, run = run, members = {}, joined = 0, npcs = {}, tickAt = t, cleanAt = 0}
	schedule(X.seq)
	return X.session
end

function X.enter(player, run)
	if X.isInside(player) then
		return true
	end
	local why = refusal(player)
	if why then
		return false, why
	end
	local ok, err = X.ready()
	if not ok then
		log("not usable: " .. tostring(err))
		return false, "The arena cannot open right now."
	end
	local s = X.session or openSession(run)
	local from = player:getPosition()
	local m = {cid = player:getId(), ret = {x = from.x, y = from.y, z = from.z}, delta = 0}
	local spot = A.arrival(C(), s.joined + 1)
	local to = posOf(spot.x, spot.y)
	s.members[player:getGuid()] = m -- before the step in: the sweep and the other systems see a member
	if not player:teleportTo(to) then
		s.members[player:getGuid()] = nil
		return false, "The arena cannot open right now."
	end
	s.joined = s.joined + 1
	for _, name in ipairs(EVENTS) do
		player:registerEvent(name)
	end
	pin(player, m)
	from:sendMagicEffect(CONST_ME_POFF)
	to:sendMagicEffect(CONST_ME_TELEPORT)
	return true
end

-- ======================================================================== the game
local function entryOf(run, guid)
	return run.book.entries[guid]
end

local function credit(run, guid)
	ChaosMiniEventsCore.credit(Chaos.miniEventsConfig, run.book, run.ev.kind, guid, "round", 1, os.time())
end

function X.begin(run)
	local s = X.session
	if not s or X.count() == 0 then
		ChaosMiniEvents.finish("time") -- nobody came
		return
	end
	s.run, s.startAt = run, nowMs()
	local players = {}
	for guid in pairs(s.members) do
		players[guid] = true
	end
	s.game = A.new(C(), Chaos.miniEventsConfig.kinds[run.ev.kind].arena, s.startAt, players)
end

local function removeChasers(s)
	for _, cid in pairs(s.npcs) do
		local npc = Npc(cid)
		if npc then
			npc:remove()
		end
	end
	s.npcs = {}
end

local function broken(what)
	log(what .. ": the event stops")
	ChaosMiniEvents.finish("stopped")
end

local act = {}

function act.scored(s)
	for guid in pairs(s.members) do
		credit(s.run, guid)
	end
end

function act.round(s, e)
	s.round = e.round
	for _, m in pairs(s.members) do
		local p = Player(m.cid)
		if p then
			p:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(p, "Round %d.", e.round))
		end
	end
end

function act.spawn(s, e)
	local pos = posOf(e.x, e.y)
	local npc = Game.createNpc(C().chaser, pos)
	if not npc then
		broken("no NPC " .. tostring(C().chaser) .. " (install step miniarena)") -- never a chaser nobody can see
		return false
	end
	s.npcs[e.id] = npc:getId()
	pos:sendMagicEffect(CONST_ME_POFF)
end

function act.move(s, e)
	local npc = Npc(s.npcs[e.id])
	if not npc then
		broken("a chaser is gone")
		return false
	end
	npc:teleportTo(posOf(e.x, e.y), true)
end

function act.mark(s, e)
	local tiles = {}
	for i, t in ipairs(e.tiles) do
		tiles[i] = A.toMap(C(), t.x, t.y)
	end
	local T = ChaosTelegraph
	local effect = e.safe and CONST_ME_MAGIC_GREEN or CONST_ME_MAGIC_RED
	local function sprites(who)
		for _, t in ipairs(tiles) do
			if who then
				toPos(t):sendMagicEffect(effect, who)
			else
				toPos(t):sendMagicEffect(effect)
			end
		end
	end
	if T then
		T.draw(T.open("mini:" .. s.sid .. ":" .. e.id, tiles, {ms = e.ms, color = e.safe and "green" or "red"}), sprites)
	else
		sprites(nil)
	end
end

function act.strike(s, e)
	if not e.safe then
		for _, t in ipairs(e.tiles) do
			posOf(t.x, t.y):sendMagicEffect(CONST_ME_HITBYFIRE)
		end
	end
end

local function lasted(s)
	return math.max(1, nowMs() - (s.startAt or nowMs()))
end

function act.out(s, e)
	local entry = entryOf(s.run, e.guid)
	if entry then
		entry.lasted, entry.out = lasted(s), true
	end
	local m = s.members[e.guid]
	local p = m and Player(m.cid)
	if p then
		p:getPosition():sendMagicEffect(CONST_ME_POFF)
	end
	p = drop(e.guid)
	if p then
		tell(p, ChaosI18n.msg("You are out. Rounds survived: %d. The rewards come when the event ends.", entry and entry.score or 0))
	end
end

-- the last one standing: the running round counts, and a win is never under the least score of a reward
function act.win(s, e)
	credit(s.run, e.guid)
	local entry = entryOf(s.run, e.guid)
	if entry then
		entry.score = math.max(entry.score, Chaos.miniEventsConfig.kinds[s.run.ev.kind].minScore or 1)
	end
	local m = s.members[e.guid]
	local p = m and Player(m.cid)
	if p then
		p:getPosition():sendMagicEffect(CONST_ME_FIREWORK_YELLOW)
		tell(p, "You are the last one standing!")
	end
end

function act.over()
	ChaosMiniEvents.finish("time")
	return false
end

-- the server goes down for its save soon: everybody home before the walk lock (server_save.lua)
local function closing()
	local cd = ChaosServerSave and ChaosServerSave.cd
	if cd and cd.lockAt and os.time() >= cd.lockAt - 5 then
		return true
	end
	local state = Game.getGameState and Game.getGameState()
	return state ~= nil and (state == GAME_STATE_SHUTDOWN or state == GAME_STATE_CLOSED)
end

-- once a second: strangers home, summons away
local function clean()
	Chaos.sweepIntruders(X.at, X.isInside)
	local cfg = C()
	local mid = posOf(math.floor((cfg.w + 1) / 2), math.floor((cfg.h + 1) / 2))
	for _, c in ipairs(Game.getSpectators(mid, false, false, cfg.w, cfg.w, cfg.h, cfg.h) or {}) do
		if c:isMonster() and X.at(c:getPosition()) then
			c:remove()
		end
	end
end

function X.tick(s, t)
	if closing() then
		ChaosMiniEvents.finish("stopped")
		return
	end
	local cfg, players, gone = C(), {}, {}
	for guid, m in pairs(s.members) do
		local p = Player(m.cid)
		local x, y
		if p then
			x, y = A.toRoom(cfg, p:getPosition())
			if p:getIp() == 0 then
				m.offAt = m.offAt or t
			else
				m.offAt = nil
			end
		end
		if not x or (m.offAt and t - m.offAt >= cfg.offlineSeconds * 1000) then
			gone[#gone + 1] = guid
		else
			pin(p, m)
			players[guid] = {x = x, y = y}
		end
	end
	for _, guid in ipairs(gone) do
		X.left(guid)
	end
	if t - s.cleanAt >= 1000 then
		s.cleanAt = t
		clean()
	end
	if not s.game then
		return
	end
	for _, e in ipairs(A.step(s.game, t, players, math.random)) do
		if act[e.do_](s, e) == false then
			return
		end
	end
end

-- a player that left on its own (logout, no connection, moved away by something else) keeps its rounds
function X.left(guid)
	local s = X.session
	if not s or not s.members[guid] then
		return
	end
	local entry = s.run and entryOf(s.run, guid)
	if entry and s.game then
		entry.lasted, entry.out = lasted(s), true
	end
	drop(guid)
end

function X.loop(sid)
	local s = X.session
	if not s or s.sid ~= sid then
		return
	end
	s.tickAt = nowMs()
	schedule(sid)
	local ok, err = pcall(X.tick, s, s.tickAt)
	if not ok then
		log("tick failed: " .. tostring(err))
		ChaosMiniEvents.finish("stopped")
	end
end

-- ======================================================================== the end
function X.close(run)
	local s = X.session
	if not s then
		return
	end
	run = run or s.run
	for guid in pairs(s.members) do -- still in: longer than everybody who is out
		local entry = run and s.game and entryOf(run, guid)
		if entry then
			entry.lasted = lasted(s) + 1
		end
	end
	local list = {}
	for guid in pairs(s.members) do
		list[#list + 1] = guid
	end
	for _, guid in ipairs(list) do
		local ok, err = pcall(drop, guid) -- one failure keeps nobody else in
		if not ok then
			log("sending home failed: " .. tostring(err))
		end
	end
	removeChasers(s)
	if ChaosTelegraph then
		ChaosTelegraph.closePrefix("mini:" .. s.sid .. ":")
	end
	X.session = nil
end

function X.watch(run)
	local s = X.session
	if not s then
		return
	end
	if not run or s.run ~= run then
		X.close()
	elseif nowMs() - s.tickAt > 3000 then
		X.seq = X.seq + 1
		s.sid, s.tickAt = X.seq, nowMs()
		schedule(s.sid)
	end
end

function X.hud(run, guid)
	local s = X.session
	local entry = run and guid and entryOf(run, guid)
	return {round = s and s.round or nil, left = s and s.game and X.count() or nil, out = entry and entry.out or nil}
end

-- ======================================================================== nothing but the place counts
local health = CreatureEvent("ChaosMiniArenaHealth")
function health.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING or not X.isInside(creature) then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	return 0, primaryType, 0, secondaryType
end
health:register()

local prepare = CreatureEvent("ChaosMiniArenaPrepareDeath")
function prepare.onPrepareDeath(creature, killer)
	if not X.isInside(creature) then
		return true
	end
	if creature:getHealth() < 1 then
		creature:setHealth(1)
	end
	return false
end
prepare:register()

local push = EventCallback
push.onMoveCreature = function(player, creature, fromPosition, toPosition)
	return not X.at(creature:getPosition())
end
push:register()

-- nothing is laid on the floor: a box would be a wall. The hook every move asks, wrapped as map_mechs.lua wraps it
if ChaosDepot and ChaosDepot.onMoveItem and ChaosDepot.onMoveItem ~= X.depotMove then
	local raw = ChaosDepot.onMoveItem
	X.depotMove = function(player, item, count, fromPosition, toPosition, ...)
		if toPosition and X.at(toPosition) then
			return RETURNVALUE_NOTPOSSIBLE
		end
		return raw(player, item, count, fromPosition, toPosition, ...)
	end
	ChaosDepot.onMoveItem = X.depotMove
end

if ChaosSpellEvents then
	ChaosSpellEvents.set("precast", "miniarena", function(player)
		if ChaosMiniArena.isInside(player) then
			player:sendCancelMessage(Chaos.t(player, "No spells in this mini-event."))
			return false
		end
		return true
	end)
end

-- ======================================================================== login, logout, shutdown
local login = CreatureEvent("ChaosMiniArenaLogin")
function login.onLogin(player)
	player:registerEvent("ChaosMiniArenaLogout")
	if X.at(player:getPosition()) then -- saved in there before a crash
		player:teleportTo(player:getTown():getTemplePosition())
	end
	return true
end
login:register()

local logout = CreatureEvent("ChaosMiniArenaLogout")
function logout.onLogout(player)
	if X.isInside(player) then
		X.left(player:getGuid()) -- home first, so the character is saved there
	end
	return true
end
logout:register()

local shutdown = GlobalEvent("ChaosMiniArenaShutdown")
function shutdown.onShutdown()
	X.close()
	return true
end
shutdown:register()

return X
