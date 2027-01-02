-- Scheduled mini-events (O829): short world events at fixed Brasilia times through the day, so a player logging in at a
-- known hour always has something to join. Engine glue; pure logic in minievents_core.lua, numbers in
-- minievents_config.lua, tests in tests/minievents_test.lua. Overview: server/README.md "Scheduled mini-events (O829)".
--
-- Kinds (the first five reuse existing content and places; no map tile is added):
--   emberrush   Ember Rush: a swarm of treasure goblins (ChaosTreasureGoblin.spawn, flagged minievent: no hoard of their
--               own) in the hunt of one level band in turn; hits and kills score, the reward is shared by score
--   champion    Champion Hunt: a legendary champion (ChaosApplyTier) in the hunt of every band; damage scores, the party
--               that slays one first gets the top reward on top
--   gathering   Gathering Race: the most of one profession's materials gathered (professions.lua P.reward calls
--               ChaosMiniEvents.onGather); the profession turns with the day and slot
--   ffa         Arena Free-for-all: opt-in (the HUD's Join button), only inside a PvP place the config names (the Scorched
--               Marches); kills between the joined count, a lethal hit between two joined knocks out instead of killing.
--               It enables no fight: outside a PvP place the engine and the places' own rules forbid it as before.
--   surge       Profession Surge: double profession experience for everyone (professions.lua asks profXpMult); no reward
--   survival, safetiles, firerain   Soot Swarm, Safe Ground, Fire Rain (O1349): games in a small arena where only the
--               place a player stands on decides; the room, the way in and out and the games are miniarena.lua
-- Phases: announce (10 and 1 minutes before: broadcast + toast "worldevent") -> open (join window) -> running -> reward
-- -> closed. A slot that finds an invasion or a world boss running is skipped (announced).
-- Joining: walking into the event's place (Ember Rush, Champion Hunt), the first gather (Gathering Race), or the
-- HUD's Join button (opcode 251 action "minijoin"); no chat command (owner rule: only !bless). Anti-AFK: only the seconds a participant acted within
-- afkSeconds count; a reward needs a share of the running time. A disconnect keeps the score; a rejoin goes on with it.
-- Rewards: bank gold by the one gold curve, orbs by level band, season pass XP; at most dailyRewards events a day per
-- character (storages 7106620 - 7106629). A participant offline at the end gets it at the next login (memory: a restart
-- forgets it).
-- Client: game_invasion (opcode 251, no new opcode): "mini" (the HUD), "minihide"; the upcoming-events window lists the
-- mini-events (ChaosInvasion.calendar asks ChaosMiniEvents.calendar). Staff: /minievent start KIND | stop | next | status.
-- chaos-ctl.sh minievent-status reads the status file (cfg.statusFile, written every minute).
-- Engine API used: GlobalEvent onThink, CreatureEvent login / logout / healthchange / preparedeath / death /
-- extendedopcode, TalkAction, Game.createMonster, Tile, Player bank and items. Lua 5.1 / LuaJIT.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
if not ChaosMiniEventsCore or not ChaosMiniEventsCore.hud then
	dofile("data/scripts/chaos/minievents_core.lua")
end
Chaos.miniEventsConfig = Chaos.miniEventsConfig or dofile("data/scripts/chaos/minievents_config.lua")
local HUNTING = dofile("data/scripts/chaos/hunt_gold_config.lua").hunting

ChaosMiniEvents = ChaosMiniEvents or {}
local V = ChaosMiniEvents
local M = ChaosMiniEventsCore
local OPCODE = ChaosOpcodes.invasion or 251
local NOTIFY = ChaosOpcodes.notifications or 79

local function C()
	return Chaos.miniEventsConfig
end

V.run = V.run or nil -- {ev, phase, book, goblins = {cid}, champions = {cid -> {band, max, taggers}}, hudAt, waveAt, extra}
V.done = V.done or {} -- event key -> true (run, skipped or stopped)
V.warned = V.warned or {}
V.pending = V.pending or {} -- guid -> list of reward rows (offline at the end)
V.nextKind = V.nextKind or nil -- /minievent next KIND: the kind of the next scheduled slot

local function now()
	return os.time()
end

local function log(text)
	print("[Chaos minievent] " .. text)
end

-- ======================================================================== messages
local function toastAll(text)
	for _, p in ipairs(Game.getPlayers()) do
		p:sendExtendedOpcode(NOTIFY, json.encode({action = "worldevent", message = Chaos.t(p, text)}))
	end
end

local function announce(text)
	Chaos.broadcast(MESSAGE_EVENT_ADVANCE, text)
	toastAll(text)
	log(tostring(text))
end
V.announce = announce

local function tell(player, text)
	player:sendTextMessage(MESSAGE_INFO_DESCR, Chaos.t(player, text))
end

-- ======================================================================== places
local function profArea(key)
	local pc = Chaos.professionsConfig
	for _, a in ipairs(pc and pc.areas or {}) do
		if a.key == key then
			return a
		end
	end
	return nil
end

local function bandPlace(band)
	local a = band and profArea(band.area)
	if not a then
		return nil
	end
	return {key = a.key, name = a.name, center = a.center, r = a.r or 20, level = band.level, champion = band.champion}
end

local function placesOf(ev)
	local c = C()
	if ev.kind == "emberrush" then
		local p = bandPlace(M.huntBand(c, ev))
		return p and {p} or {}
	elseif ev.kind == "champion" then
		local out = {}
		for _, b in ipairs(c.huntBands or {}) do
			local p = bandPlace(b)
			if p then
				out[#out + 1] = p
			end
		end
		return out
	end
	return {}
end

local function inPlace(pos, place)
	local ctr = place.center
	return pos.z == ctr.z and math.max(math.abs(pos.x - ctr.x), math.abs(pos.y - ctr.y)) <= place.r
end

-- a free tile near the centre of a place (walkable, no protection zone, no creature): ChaosInvasion.tileOk's rules
local function freeTile(place, radius)
	local ctr = place.center
	local ok = ChaosInvasion and ChaosInvasion.tileOk
	for _ = 1, 60 do
		local pos = Position(ctr.x + math.random(-radius, radius), ctr.y + math.random(-radius, radius), ctr.z)
		if ok then
			if ok(pos, nil) then
				return pos
			end
		else
			local tile = Tile(pos)
			if tile and tile:getGround() and not tile:hasFlag(TILESTATE_PROTECTIONZONE) and tile:getCreatureCount() == 0
				and not tile:hasProperty(CONST_PROP_BLOCKSOLID) then
				return pos
			end
		end
	end
	return nil
end

local function pvpPlace(player)
	local B = rawget(_G, "ChaosBlessings")
	if not (B and B.pvpPlace) then
		return nil
	end
	local ok, place = pcall(B.pvpPlace, player)
	return ok and place or nil
end

local function playerOf(creature)
	if not creature then
		return nil
	end
	if creature:isPlayer() then
		return creature
	end
	local m = creature:getMaster()
	return m and m:isPlayer() and m or nil
end

local function isStaffPlayer(player)
	local ok, gid = pcall(function()
		return player:getGroup():getId()
	end)
	return ok and (tonumber(gid) or 0) >= (C().staffGroup or 4)
end

-- ======================================================================== the event's text
local function placeText(ev)
	local c = C()
	if ev.kind == "emberrush" then
		local p = placesOf(ev)[1]
		return p and p.name or "?"
	elseif ev.kind == "gathering" then
		local prof = M.profession(c, ev)
		for _, pr in ipairs((Chaos.professionsConfig or {}).professions or {}) do
			if pr.key == prof then
				return pr.name
			end
		end
		return prof or "?"
	elseif ev.kind == "ffa" then
		return (c.kinds.ffa or {}).placeName or "?"
	end
	return ""
end

local function describe(ev)
	local k = C().kinds[ev.kind] or {}
	local text = k.text or ev.name
	if text:find("%%s") then
		return ChaosI18n.msg(text, ChaosI18n.msg(placeText(ev)))
	end
	return ChaosI18n.msg(text)
end

-- ======================================================================== client
local function isArena(ev)
	return (C().kinds[ev.kind] or {}).arena ~= nil
end

local function hudExtra(ev, guid)
	if isArena(ev) and V.run and ChaosMiniArena then
		return ChaosMiniArena.hud(V.run, guid)
	end
	local extra = {}
	if ev.kind == "emberrush" or ev.kind == "gathering" or ev.kind == "ffa" then
		extra.place = placeText(ev)
	end
	if V.run and ev.kind == "champion" then
		local alive = 0
		for _ in pairs(V.run.champions or {}) do
			alive = alive + 1
		end
		extra.left = alive
	end
	return extra
end

local function sendHud(player, ev, phase)
	local book = V.run and V.run.ev.key == ev.key and V.run.book or nil
	Chaos.send(player, OPCODE, "mini", M.hud(C(), ev, phase, now(), book, player:getGuid(),
		Chaos.placeNames(player, hudExtra(ev, player:getGuid()), {place = true})))
end

local function broadcastHud(ev, phase)
	local minLevel = M.hudLevel(C(), ev.kind)
	for _, p in ipairs(Game.getPlayers()) do
		if p:getLevel() >= minLevel then
			sendHud(p, ev, phase)
		end
	end
end

local function hideAll()
	for _, p in ipairs(Game.getPlayers()) do
		Chaos.send(p, OPCODE, "minihide", {})
	end
end

-- rows of the upcoming-events window (invasion.lua V.calendar adds them)
function V.calendar(t)
	local c = C()
	if not c.enabled then
		return {}
	end
	t = t or now()
	local out = {}
	for _, ev in ipairs(M.upcoming(c, t, 8)) do
		local live = V.run and V.run.ev.key == ev.key
		if (live or not V.done[ev.key]) and #out < 6 then
			local ph = M.phase(c, ev, t)
			local now_ = live or ph == "open" or ph == "running"
			out[#out + 1] = {kind = "minievent", at = ev.at, inSeconds = now_ and 0 or math.max(0, ev.at - t),
				when = now_ and "now" or M.label(c, ev.at), name = ev.name}
		end
	end
	return out
end

-- ======================================================================== joining
function V.join(player, why)
	local run = V.run
	if not run or (run.phase ~= "open" and run.phase ~= "running") then
		return false, "No mini-event is open right now."
	end
	local c = C()
	local k = c.kinds[run.ev.kind] or {}
	if player:getLevel() < (k.minLevel or c.minLevel or 0) then
		return false, ChaosI18n.msg("You need level %d for this mini-event.", k.minLevel or c.minLevel or 0)
	end
	if run.ev.kind == "surge" then
		return false, "The Profession Surge needs no joining: every gather counts."
	end
	if Chaos.isTester and Chaos.isTester(player) and not (ChaosTesters and ChaosTesters.closed and ChaosTesters.closed()) then
		return false, "The mini-events are the players': the testers stay out of them."
	end
	local arena = isArena(run.ev)
	if arena then
		if run.phase ~= "open" then
			return false, "This mini-event has started: its arena is closed."
		end
		local inside, no = ChaosMiniArena.enter(player, run)
		if not inside then
			return false, no
		end
	end
	local e, isNew = M.join(run.book, {guid = player:getGuid(), name = player:getName(), level = player:getLevel(),
		staff = isStaffPlayer(player)}, now())
	if isNew then
		if arena then
			tell(player, ChaosI18n.msg("You joined the %s. It starts when the time is up. Logging out takes you back.", ChaosI18n.msg(run.ev.name)))
		else
			tell(player, ChaosI18n.msg("You joined the %s. Act at least every %d seconds to keep counting.", ChaosI18n.msg(run.ev.name), c.afkSeconds or 60))
		end
		sendHud(player, run.ev, run.phase)
	end
	return true, e
end

local function joinCommand(player)
	local ok, why = V.join(player, "command")
	if not ok then
		tell(player, why)
	end
end

-- ======================================================================== spawning
local function spawnGoblins(run, want)
	local place = placesOf(run.ev)[1]
	local TG = rawget(_G, "ChaosTreasureGoblin")
	if not place or not (TG and TG.spawn) then
		return 0
	end
	local g = (C().kinds.emberrush or {}).goblins or {}
	local made = 0
	for _ = 1, want do
		local pos = freeTile(place, g.radius or 12)
		local m = pos and TG.spawn(pos, {level = place.level, minievent = true})
		if m then
			run.goblins[m:getId()] = true
			m:registerEvent("ChaosMiniEventMonster")
			made = made + 1
		end
	end
	return made
end

local function goblinWant(run)
	local g = (C().kinds.emberrush or {}).goblins or {}
	local n = 0
	for _ in pairs(run.book.entries) do
		n = n + 1
	end
	return math.min(g.max or 14, (g.count or 6) + (g.perPlayer or 1) * n)
end

local function aliveGoblins(run)
	local n = 0
	for cid in pairs(run.goblins) do
		if Creature(cid) then
			n = n + 1
		else
			run.goblins[cid] = nil
		end
	end
	return n
end

local function spawnChampions(run)
	for _, place in ipairs(placesOf(run.ev)) do
		local pos = freeTile(place, math.max(4, math.floor(place.r / 2)))
		local m = pos and Game.createMonster(place.champion, pos, true, false)
		if m then
			if ChaosApplyTier then
				pcall(ChaosApplyTier, m, "legendary")
			end
			if ChaosMarkMiniboss then
				ChaosMarkMiniboss(m) -- its own bar (O1220)
			end
			m:registerEvent("ChaosMiniEventMonster")
			m:registerEvent("ChaosMiniEventMonsterDeath")
			run.champions[m:getId()] = {place = place, max = math.max(1, m:getMaxHealth())}
			pos:sendMagicEffect(CONST_ME_TELEPORT)
		else
			log("no champion at " .. place.key .. " (" .. tostring(place.champion) .. ")")
		end
	end
end

local function removeMonsters(run)
	for cid in pairs(run.goblins or {}) do
		local m = Creature(cid)
		if m then
			m:getPosition():sendMagicEffect(CONST_ME_POFF)
			m:remove()
		end
	end
	for cid in pairs(run.champions or {}) do
		local m = Creature(cid)
		if m then
			m:getPosition():sendMagicEffect(CONST_ME_POFF)
			m:remove()
		end
	end
	run.goblins, run.champions = {}, {}
end

-- ======================================================================== rewards
local function capRec(player)
	local s = C().storage
	return {day = player:getStorageValue(s.day), count = math.max(0, player:getStorageValue(s.count)), last = player:getStorageValue(s.last)}
end

local function giveStack(player, id, count)
	local added = Chaos.giveItem(player, id, count)
	local rest = count - added
	local inbox = rest > 0 and player:getInbox()
	while inbox and rest > 0 do
		local n = math.min(rest, 100)
		inbox:addItem(id, n, INDEX_WHEREEVER or -1, FLAG_NOLIMIT)
		rest = rest - n
	end
end

function V.deliver(player, row, ev)
	local c = C()
	-- the cap again at the delivery (a pending row after another event the same day)
	local d = M.day(c, now())
	local ok, why = M.capOk(c, capRec(player), d, row.key)
	if not ok then
		local text = ChaosI18n.msg("Mini-event: this reward was already given.")
		if why == "cap" then
			text = ChaosI18n.msg("Mini-event: you already had %d rewards today.", c.dailyRewards or 3)
		end
		tell(player, text)
		return false
	end
	local rec = M.capAfter(capRec(player), d, row.key)
	player:setStorageValue(c.storage.day, rec.day)
	player:setStorageValue(c.storage.count, rec.count)
	player:setStorageValue(c.storage.last, rec.last)
	if row.gold > 0 then
		player:setBankBalance(player:getBankBalance() + row.gold)
	end
	local parts = {}
	for _, it in ipairs(row.items) do
		giveStack(player, it.id, it.count)
		local itype = ItemType(it.id)
		parts[#parts + 1] = it.count .. "x " .. (itype and itype:getName() or tostring(it.id))
	end
	if row.passXp > 0 and ChaosSeasonPass and ChaosSeasonPass.progress then
		pcall(ChaosSeasonPass.progress, player, "minievent", 1)
	end
	player:sendTextMessage(MESSAGE_EVENT_ADVANCE, Chaos.t(player, "%s reward (rank %d, %d%% of the score): %d gold to your bank%s%s.",
		ChaosI18n.msg(tostring(row.eventName)), row.rank, math.floor(row.share * 100 + 0.5), row.gold, #parts > 0 and ", " or "",
		table.concat(parts, ", ")))
	return true
end

local function finish(reason)
	local run = V.run
	if not run then
		return
	end
	V.run = nil
	V.done[run.ev.key] = true
	removeMonsters(run)
	if ChaosMiniArena then
		ChaosMiniArena.close(run) -- everybody home before the rewards
	end
	local c = C()
	local t = now()
	M.tick(c, run.book, t)
	local caps, online = {}, {}
	for guid in pairs(run.book.entries) do
		local p = Player(guid)
		if p then
			online[guid] = p
			caps[guid] = capRec(p)
		end
	end
	local rows = reason == "stopped" and {} or M.rewards(c, run.ev, run.book, HUNTING, caps, M.day(c, t))
	local names, given = {}, 0
	for _, row in ipairs(rows) do
		if row.rank <= 3 and row.score > 0 then
			names[#names + 1] = string.format("%s (%d)", row.name, row.score)
		end
		if row.ok then
			row.key, row.eventName = run.ev.key, run.ev.name
			local p = online[row.guid]
			if p then
				if V.deliver(p, row, run.ev) then
					given = given + 1
				end
			else
				V.pending[row.guid] = V.pending[row.guid] or {}
				table.insert(V.pending[row.guid], row)
				given = given + 1
			end
		elseif online[row.guid] and row.why == "idle" then
			tell(online[row.guid], "Mini-event: no reward, you were idle for most of it.")
		elseif online[row.guid] and row.why == "cap" then
			tell(online[row.guid], ChaosI18n.msg("Mini-event: you already had %d rewards today.", c.dailyRewards or 3))
		end
	end
	for _, p in ipairs(Game.getPlayers()) do
		Chaos.send(p, OPCODE, "minihide", {})
	end
	if reason == "stopped" then
		announce(ChaosI18n.msg("The %s was stopped.", ChaosI18n.msg(run.ev.name)))
	elseif (c.kinds[run.ev.kind] or {}).reward == false then
		announce(ChaosI18n.msg("The %s is over.", ChaosI18n.msg(run.ev.name)))
	else
		announce(ChaosI18n.msg("The %s is over. Top: %s. Players rewarded: %d.", ChaosI18n.msg(run.ev.name),
			#names > 0 and table.concat(names, ", ") or "-", given))
	end
	log(string.format("%s ended (%s): %d ranked, %d rewarded", run.ev.name, tostring(reason), #rows, given))
end
V.finish = finish

-- ======================================================================== the run
local function busyReason()
	local inv = rawget(_G, "ChaosInvasion")
	if inv and inv.state and inv.state.phase and inv.state.phase ~= "idle" then
		return ChaosI18n.msg("an invasion")
	end
	local wb = rawget(_G, "ChaosWorldBoss")
	if wb and wb.state and wb.state.phase and wb.state.phase ~= "idle" then
		return ChaosI18n.msg("the world boss")
	end
	return nil
end

function V.start(ev)
	if V.run then
		return false, "a mini-event is already running"
	end
	if isArena(ev) then
		local ok, why = false, "no miniarena.lua"
		if ChaosMiniArena then
			ok, why = ChaosMiniArena.ready()
		end
		if not ok then
			V.done[ev.key] = true
			log(ev.name .. " cannot run, the arena: " .. tostring(why))
			announce(ChaosI18n.msg("The %s was stopped.", ChaosI18n.msg(ev.name)))
			return false, "its arena cannot open (see the server console)"
		end
	end
	V.run = {ev = ev, phase = "open", book = M.newBook(ev), goblins = {}, champions = {}, hudAt = 0, waveAt = 0}
	V.done[ev.key] = true
	announce(ChaosI18n.msg("%s has begun! %s", ChaosI18n.msg(ev.name), describe(ev)))
	broadcastHud(ev, "open")
	log(string.format("%s started (key %d%s)", ev.name, ev.key, ev.staff and ", staff" or ""))
	return true
end

local function onRunning(run)
	if run.ev.kind == "emberrush" then
		local n = spawnGoblins(run, goblinWant(run))
		run.waveAt = now()
		local place = placesOf(run.ev)[1]
		announce(ChaosI18n.msg("Ember Rush: %d treasure goblins pour into %s!", n, place and place.name or "?"))
	elseif run.ev.kind == "champion" then
		spawnChampions(run)
		local names = {}
		for _, ch in pairs(run.champions) do
			names[#names + 1] = ch.place.champion .. " (" .. ch.place.name .. ")"
		end
		table.sort(names)
		announce(ChaosI18n.msg("Champion Hunt: the champions are out: %s.", ChaosI18n.msg(table.concat(names, ", "))))
	elseif isArena(run.ev) then
		ChaosMiniArena.begin(run)
	end
end

-- walking into the place joins (Ember Rush, Champion Hunt)
local function autoJoin(run)
	local places = placesOf(run.ev)
	if #places == 0 then
		return
	end
	local minLevel = C().minLevel or 0
	for _, p in ipairs(Game.getPlayers()) do
		if p:getLevel() >= minLevel and not run.book.entries[p:getGuid()] then
			local pos = p:getPosition()
			for _, place in ipairs(places) do
				if inPlace(pos, place) then
					V.join(p, "place")
					break
				end
			end
		end
	end
end

local function tickRun(t)
	local run = V.run
	local c = C()
	local phase = M.phase(c, run.ev, t)
	if phase == "reward" or phase == "closed" then
		run.phase = "reward"
		finish("time")
		return
	end
	if phase == "running" and run.phase ~= "running" then
		run.phase = "running"
		onRunning(run)
		if V.run ~= run then
			return -- an arena nobody joined
		end
	end
	run.phase = phase
	M.tick(c, run.book, t)
	if phase == "running" then
		autoJoin(run)
		if run.ev.kind == "emberrush" then
			local g = (c.kinds.emberrush or {}).goblins or {}
			if t - run.waveAt >= (g.waveSeconds or 120) then
				run.waveAt = t
				local want = goblinWant(run) - aliveGoblins(run)
				if want > 0 then
					spawnGoblins(run, want)
				end
			end
		elseif run.ev.kind == "champion" and next(run.champions) == nil and run.spawned then
			run.ev.endsAt = math.min(run.ev.endsAt, t) -- every champion slain: to the rewards
			run.ev.closeAt = run.ev.endsAt + (c.rewardSeconds or 10)
		end
		if run.ev.kind == "champion" and next(run.champions) ~= nil then
			run.spawned = true
		end
	end
	if t - run.hudAt >= (c.hudSeconds or 2) then
		run.hudAt = t
		broadcastHud(run.ev, phase)
	end
end

local lastStatus = 0
local function writeStatus(t)
	local c = C()
	local status = M.status(c, t, V.run, V.run and V.run.book)
	local f = io.open(c.statusFile or "data/chaos_minievents.json", "w")
	if f then
		f:write(json.encode(status))
		f:close()
	end
end

local function scheduleTick()
	local c = C()
	local t = now()
	if t - lastStatus >= 60 then
		lastStatus = t
		pcall(writeStatus, t)
	end
	if ChaosMiniArena then
		ChaosMiniArena.watch(V.run)
	end
	if V.run then
		tickRun(t)
		return
	end
	if not c.enabled then
		return
	end
	local forced = false
	for _, ev in ipairs(M.upcoming(c, t, 2)) do
		if V.nextKind and not forced and not V.done[ev.key] then
			forced = true -- /minievent next KIND: the first slot not run yet takes that kind
			local over = M.event(c, ev.day, ev.slot, V.nextKind)
			if over then
				ev = over
			end
		end
		local phase = M.phase(c, ev, t)
		if not V.done[ev.key] then
			for _, m in ipairs(M.warningsDue(c, ev, t, V.warned)) do
				local text = "%s in %d minute%s! %s Join from its window or walk in."
				if isArena(ev) then
					text = "%s in %d minute%s! %s Wait in a protection zone: the door is open for one minute."
				end
				announce(ChaosI18n.msg(text, ChaosI18n.msg(ev.name), m, m == 1 and "" or "s", describe(ev)))
				broadcastHud(ev, "announce")
			end
			if phase == "open" or phase == "running" then
				local busy = busyReason()
				if busy then
					V.done[ev.key] = true
					announce(ChaosI18n.msg("The %s is skipped: %s is running. The next one comes as planned.", ChaosI18n.msg(ev.name), busy))
					hideAll()
				else
					if V.nextKind and ev.kind == V.nextKind then
						V.nextKind = nil
					end
					V.start(ev)
				end
				return
			end
		end
	end
end

-- ======================================================================== hooks of other systems
-- professions.lua P.reward: a gather of `count` materials of profession `prof`
function V.onGather(player, prof, count)
	local run = V.run
	if not run or run.phase ~= "running" or run.ev.kind ~= "gathering" or (tonumber(count) or 0) <= 0 then
		return
	end
	if prof ~= M.profession(C(), run.ev) then
		return
	end
	if not run.book.entries[player:getGuid()] then
		V.join(player, "gather")
	end
	M.credit(C(), run.book, "gathering", player:getGuid(), "gather", count, now())
end

-- professions.lua P.reward: the profession experience multiplier (2 during a Profession Surge)
function V.profXpMult()
	local run = V.run
	if run and run.ev.kind == "surge" and (run.phase == "running" or run.phase == "open") then
		return (C().kinds.surge or {}).profXp or 2
	end
	return 1
end

-- treasure_goblin.lua: an Ember Rush goblin was slain (it dropped no hoard of its own)
function V.onGoblinKilled(player, creature)
	local run = V.run
	if not run or run.ev.kind ~= "emberrush" or not player then
		return
	end
	if not run.book.entries[player:getGuid()] then
		V.join(player, "kill")
	end
	M.credit(C(), run.book, "emberrush", player:getGuid(), "kill", 1, now())
end

-- ======================================================================== events
local monsterHit = CreatureEvent("ChaosMiniEventMonster")
function monsterHit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	local run = V.run
	local p = playerOf(attacker)
	if run and p and primaryType ~= COMBAT_HEALING and run.phase == "running" then
		local guid = p:getGuid()
		if not run.book.entries[guid] then
			V.join(p, "hit")
		end
		if run.ev.kind == "emberrush" and run.goblins[creature:getId()] then
			M.credit(C(), run.book, "emberrush", guid, "hit", 1, now())
		elseif run.ev.kind == "champion" then
			local ch = run.champions[creature:getId()]
			if ch then
				local dmg = math.abs(primaryDamage) + (secondaryType == COMBAT_HEALING and 0 or math.abs(secondaryDamage))
				dmg = math.min(dmg, creature:getHealth())
				M.credit(C(), run.book, "champion", guid, "damage", dmg / ch.max, now())
			end
		end
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
monsterHit:register()

local monsterDeath = CreatureEvent("ChaosMiniEventMonsterDeath")
function monsterDeath.onDeath(creature, corpse, killer, mostDamageKiller)
	local run = V.run
	if not run then
		return true
	end
	local ch = run.champions[creature:getId()]
	if ch then
		run.champions[creature:getId()] = nil
		local owner = playerOf(killer) or playerOf(mostDamageKiller)
		if owner then
			local party = owner:getParty()
			local members = party and party:getMembers() or {}
			if party then
				members[#members + 1] = party:getLeader()
			else
				members = {owner}
			end
			local names = {}
			for _, m in ipairs(members) do
				local e = run.book.entries[m:getGuid()]
				if e and e.score > 0 and not run.firstAt then
					e.first = true
					names[#names + 1] = m:getName()
				end
			end
			if not run.firstAt and #names > 0 then
				run.firstAt = now()
				announce(ChaosI18n.msg("Champion Hunt: %s slew the first champion (%s)! The top reward is theirs.",
					table.concat(names, ", "), ch.place.champion))
			else
				announce(ChaosI18n.msg("Champion Hunt: the %s champion of %s is slain.", ch.place.champion, ch.place.name))
			end
			M.credit(C(), run.book, "champion", owner:getGuid(), "kill", 1, now())
		end
	end
	return true
end
monsterDeath:register()

-- the free-for-all: a hit between two joined players in the same allowed PvP place counts; a lethal one knocks out
local function ffaPair(creature, attacker)
	local run = V.run
	if not run or run.ev.kind ~= "ffa" or run.phase ~= "running" or not creature:isPlayer() then
		return nil
	end
	local a = playerOf(attacker)
	if not a or a:getId() == creature:getId() then
		return nil
	end
	local book = run.book
	local ae, ve = book.entries[a:getGuid()], book.entries[creature:getGuid()]
	if not M.ffaCounts(C(), ae ~= nil and not ae.offline, ve ~= nil and not ve.offline, pvpPlace(a), pvpPlace(creature)) then
		return nil
	end
	return run, a, ae, ve
end

local function knockOut(run, victim, attacker, ve)
	ve.koUntil = now() + ((C().kinds.ffa or {}).graceSeconds or 6)
	M.credit(C(), run.book, "ffa", attacker:getGuid(), "kill", 1, now())
	Chaos.heal(victim, victim:getMaxHealth() - victim:getHealth())
	victim:getPosition():sendMagicEffect(CONST_ME_HOLYAREA or CONST_ME_MAGIC_BLUE)
	tell(victim, ChaosI18n.msg("Knocked out by %s: no loss in the free-for-all. You are safe for a few seconds.", attacker:getName()))
	tell(attacker, ChaosI18n.msg("You knocked out %s (+1 kill).", victim:getName()))
end

local playerHit = CreatureEvent("ChaosMiniEventPlayer")
function playerHit.onHealthChange(creature, attacker, primaryDamage, primaryType, secondaryDamage, secondaryType, origin)
	if primaryType == COMBAT_HEALING then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	local run, a, ae, ve = ffaPair(creature, attacker)
	if not run then
		return primaryDamage, primaryType, secondaryDamage, secondaryType
	end
	if ve.koUntil and now() < ve.koUntil then
		return 0, primaryType, 0, secondaryType -- just knocked out: a few safe seconds
	end
	M.credit(C(), run.book, "ffa", a:getGuid(), "hit", 1, now())
	M.credit(C(), run.book, "ffa", creature:getGuid(), "defend", 0, now()) -- being in the fight is acting too
	local sd = secondaryType == COMBAT_HEALING and 0 or math.abs(secondaryDamage)
	local shield = creature.getEnergyShield and creature:getEnergyShield() or 0
	local through, lethal = M.catchLethal(creature:getHealth() + shield, math.abs(primaryDamage) + sd)
	if lethal then
		knockOut(run, creature, a, ve)
		return 0, primaryType, 0, secondaryType
	end
	if through < math.abs(primaryDamage) + sd then
		return -through, primaryType, 0, secondaryType
	end
	return primaryDamage, primaryType, secondaryDamage, secondaryType
end
playerHit:register()

-- the safety net: whatever got past the health event between two joined players is a knock-out, not a death
local prepare = CreatureEvent("ChaosMiniEventPrepareDeath")
function prepare.onPrepareDeath(creature, killer)
	local run, a, ae, ve = ffaPair(creature, killer)
	if not run then
		return true
	end
	knockOut(run, creature, a, ve)
	if creature:getHealth() < 1 then
		creature:setHealth(1)
	end
	return false
end
prepare:register()

local login = CreatureEvent("ChaosMiniEventLogin")
function login.onLogin(player)
	player:registerEvent("ChaosMiniEventPlayer")
	player:registerEvent("ChaosMiniEventPrepareDeath")
	player:registerEvent("ChaosMiniEventLogout")
	player:registerEvent("ChaosMiniEventOpcode")
	local guid = player:getGuid()
	local run = V.run
	if run and run.book.entries[guid] then
		M.join(run.book, {guid = guid, name = player:getName(), level = player:getLevel()}, now()) -- back after a disconnect
	end
	local list = V.pending[guid]
	if list then
		V.pending[guid] = nil
		addEvent(function(name, rows)
			local p = Player(name)
			if not p then
				V.pending[guid] = rows
				return
			end
			for _, row in ipairs(rows) do
				V.deliver(p, row)
			end
		end, 2500, player:getName(), list)
	end
	return true
end
login:register()

local logout = CreatureEvent("ChaosMiniEventLogout")
function logout.onLogout(player)
	if V.run then
		M.leave(V.run.book, player:getGuid())
	end
	return true
end
logout:register()

local opcode = CreatureEvent("ChaosMiniEventOpcode")
function opcode.onExtendedOpcode(player, op, buffer)
	if op ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or (msg.action ~= "minijoin" and msg.action ~= "miniquery") then
		return
	end
	if Chaos.limited and Chaos.limited(player, "minievent." .. tostring(msg.action), 500) then
		return
	end
	if msg.action == "minijoin" then
		joinCommand(player)
	elseif V.run and player:getLevel() >= M.hudLevel(C(), V.run.ev.kind) then
		sendHud(player, V.run.ev, V.run.phase)
	end
end
opcode:register()

-- ======================================================================== schedule
local schedule = GlobalEvent("ChaosMiniEventSchedule")
function schedule.onThink(interval)
	local ok, err = pcall(scheduleTick)
	if not ok then
		log("tick failed: " .. tostring(err))
	end
	return true
end
schedule:interval(1000)
schedule:register()

-- ======================================================================== commands
-- no chat command for players (owner rule, tests/no_player_talkactions_test.lua): the Join button of the HUD, walking in, the
-- first act; the commands menu can call it by id
ChaosCommands = ChaosCommands or {}
if ChaosCommands.register then
	ChaosCommands.register("minievent", function(player, param)
		joinCommand(player)
	end)
end

function V.statusText()
	local c = C()
	local t = now()
	local s = M.status(c, t, V.run, V.run and V.run.book)
	local lines = {}
	if s.running then
		lines[#lines + 1] = string.format("Running: %s (%s, ends %s, %d participants%s).", s.running.name, s.running.phase,
			s.running.ends, s.running.participants, s.running.staff and ", staff start" or "")
	else
		lines[#lines + 1] = "No mini-event is running."
	end
	lines[#lines + 1] = string.format("Schedule %s; now %s (Brasilia).", c.enabled and "on" or "off", s.now)
	for _, n in ipairs(s.next) do
		lines[#lines + 1] = "- " .. n.when .. ": " .. n.name .. (V.done[n.key or 0] and " (skipped)" or "")
	end
	if V.nextKind then
		lines[#lines + 1] = "Next scheduled slot forced to: " .. V.nextKind
	end
	return table.concat(lines, "\n")
end

local gm = TalkAction("/minievent")
function gm.onSay(player, words, param)
	local allowed, staff = Chaos.staffCommand(player, words, param, false)
	if not allowed then
		return not staff
	end
	local args = {}
	for w in tostring(param or ""):gmatch("%S+") do
		args[#args + 1] = w:lower()
	end
	local c = C()
	local reply
	if args[1] == "start" then
		local ev = M.adhoc(c, args[2] or "", now())
		if not ev then
			reply = "Usage: /minievent start emberrush|champion|gathering|ffa|surge|survival|safetiles|firerain"
		elseif V.run then
			reply = "A mini-event is already running: /minievent stop first."
		else
			local ok, why = V.start(ev)
			reply = ok and "Started: " .. ev.name .. " (open now, running in " .. (c.openSeconds or 60) .. " s)."
				or ev.name .. " did not start: " .. tostring(why) .. "."
		end
	elseif args[1] == "stop" then
		if V.run then
			finish("stopped")
			reply = "Mini-event stopped (no rewards)."
		else
			reply = "No mini-event is running."
		end
	elseif args[1] == "next" then
		if args[2] and c.kinds[args[2]] then
			V.nextKind = args[2]
			reply = "The next scheduled slot runs: " .. c.kinds[args[2]].name .. "."
		elseif args[2] == "clear" then
			V.nextKind = nil
			reply = "The next slot follows the rotation again."
		else
			reply = V.statusText()
		end
	else
		reply = V.statusText() .. "\nUsage: /minievent start KIND | stop | next [KIND|clear] | status"
	end
	player:showTextDialog(2175, reply)
	return false
end
gm:separator(" ")
gm:register()
