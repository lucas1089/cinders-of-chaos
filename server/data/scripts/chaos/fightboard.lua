-- Fight board (O928): the live damage ranking of a boss fight for every fighter in it (client game_fightboard, extended
-- opcode ChaosOpcodes.fightBoard = 150). Fights:
--   worldboss  the world boss (worldboss.lua): its own tally state.stats (damage, healing), the fighters online
--   guildboss  a guild boss run (guildboss.lua): run.damage / run.healing by guid, the players in the run
--   raid       a raid boss (raid.lua) keeps no tally of its own: this file counts the damage the run's players deal to
--              each boss creature and the healing they do while it is up, through two combat log hooks
--              (ChaosCombatLog.fightHook, fightHealHook; combatlog.lua), one board per boss pull
-- Only damage to a fight's monsters is counted (no PvP). A tester's board shows testers only, a player's board players
-- only (O592: the boards of the game never mix them). Every fighter gets at most one board a second, and none when nothing
-- changed (cfg.quietMs keeps a quiet one alive); "end" when the fight is over for it. A player who turned the board off
-- (client: the board's menu or the DPS meter's menu) has storage Chaos.storage.fightBoard = 1 and gets nothing.
--   server -> client  board {k, t, total, top = {{n, d, s, h?}}, me = {r, d, s, h?}?, heal?, of}  |  end {k}  |  on {on}
--   client -> server  set {on}  |  hello
-- Rules: fightboard_core.lua (tests/fightboard_test.lua), numbers: fightboard_config.lua.
ChaosFightBoardConfig = dofile("data/scripts/chaos/fightboard_config.lua")
dofile("data/scripts/chaos/fightboard_core.lua")

ChaosFightBoard = ChaosFightBoard or {}
local FB = ChaosFightBoard
local F = ChaosFightBoardCore
local OPCODE = ChaosOpcodes.fightBoard
local OFF = Chaos.storage.fightBoard

local function cfg()
	return ChaosFightBoardConfig
end

local function nowMs()
	return os.mtime and os.mtime() or os.time() * 1000
end

FB.raid = FB.raid or {}     -- boss creature id -> {slot, name, tally}: the raid tallies (one per boss pull)
FB.last = FB.last or {}     -- player id -> {k, at, sig}: the last board sent
FB.names = FB.names or {}   -- guid -> name seen in a fight (a guild boss fighter who left keeps the name on the board)

local function isOff(player)
	return player:getStorageValue(OFF) == 1
end

-- ------------------------------------------------------------------ raid tallies (combat log hooks)
local function raidRunOf(player)
	local X = ChaosRaid
	if not X or not X.runs then
		return nil
	end
	local pid = player:getId()
	for slot, run in pairs(X.runs) do
		if run.players and run.players[pid] then
			return run, slot
		end
	end
	return nil
end

local function isRaidBoss(run, cid)
	for _, id in pairs(run.bossId or {}) do
		if id == cid then
			return true
		end
	end
	return false
end

-- the combat log calls this for every hit of a player (or its summon) on a monster
function FB.onDealt(owner, creature, amount)
	if not cfg().enabled or not cfg().fights.raid or not owner or not owner:isPlayer() then
		return
	end
	local cid = creature:getId()
	local entry = FB.raid[cid]
	if not entry then
		local run, slot = raidRunOf(owner)
		if not run or not isRaidBoss(run, cid) then
			return
		end
		entry = {slot = slot, run = run, name = creature:getName(), tally = {}}
		FB.raid[cid] = entry
	elseif not (entry.run.players and entry.run.players[owner:getId()]) then
		return -- someone outside the run (cannot happen in a sealed wing, but never counted)
	end
	F.add(entry.tally, owner:getGuid(), owner:getName(), "damage", amount)
end

-- and for every heal of a player on a player: counted on the pull of the healer's run that is up
function FB.onHealed(healer, amount)
	if not cfg().enabled or not cfg().fights.raid or not healer or not healer:isPlayer() or next(FB.raid) == nil then
		return
	end
	local pid = healer:getId()
	for _, entry in pairs(FB.raid) do
		if entry.run.players and entry.run.players[pid] then
			F.add(entry.tally, healer:getGuid(), healer:getName(), "healing", amount)
			return
		end
	end
end

-- ------------------------------------------------------------------ the fights now
-- each fight: {key, title, tally, viewers = {player, ...}, healing}
local function fights()
	local out = {}
	local c = cfg()
	-- the world boss
	local W = ChaosWorldBoss
	local ws = W and W.state
	if c.fights.worldboss and ws and ws.phase == "fight" and type(ws.stats) == "table" and next(ws.stats) then
		local boss = ws.bossId and Monster(ws.bossId)
		local viewers = {}
		for _, p in ipairs(Game.getPlayers()) do
			if ws.stats[p:getGuid()] then
				viewers[#viewers + 1] = p
			end
		end
		out[#out + 1] = {key = "wb:" .. tostring(ws.token), title = boss and boss:getName() or "World boss", tally = ws.stats,
			viewers = viewers, healing = true}
	end
	-- guild boss runs
	local GB = ChaosGuildBoss
	if c.fights.guildboss and GB and GB.runs then
		for slot, run in pairs(GB.runs) do
			if run.state == "running" and not run.ended and run.damage then
				local viewers, tally = {}, {}
				for id, e in pairs(run.players or {}) do
					local p = Player(id)
					if p then
						viewers[#viewers + 1] = p
					end
					if e.guid then
						FB.names[e.guid] = e.name
					end
				end
				for guid, d in pairs(run.damage) do
					tally[guid] = {name = FB.names[guid] or "?", damage = d, healing = run.healing and run.healing[guid] or 0}
				end
				for guid, h in pairs(run.healing or {}) do
					if not tally[guid] then
						tally[guid] = {name = FB.names[guid] or "?", damage = 0, healing = h}
					end
				end
				local boss = run.bossId and Monster(run.bossId)
				out[#out + 1] = {key = "gb:" .. tostring(slot) .. ":" .. tostring(run.id), title = boss and boss:getName() or "Guild boss",
					tally = tally, viewers = viewers, healing = true}
			end
		end
	end
	-- raid boss pulls (the creature still up and the run still open)
	local X = ChaosRaid
	for cid, entry in pairs(FB.raid) do
		local boss = Monster(cid)
		local run = X and X.runs and X.runs[entry.slot]
		if not boss or run ~= entry.run then
			FB.raid[cid] = nil
		elseif c.fights.raid then
			local viewers = {}
			for id in pairs(run.players or {}) do
				local p = Player(id)
				if p then
					viewers[#viewers + 1] = p
				end
			end
			out[#out + 1] = {key = "rd:" .. tostring(cid), title = entry.name, tally = entry.tally, viewers = viewers, healing = true}
		end
	end
	return out
end

function FB.tick()
	if not cfg().enabled then
		return
	end
	local t = nowMs()
	local seen = {}
	for _, f in ipairs(fights()) do
		local playerRows, testerRows
		for _, p in ipairs(f.viewers) do
			local pid = p:getId()
			if not isOff(p) then
				local tester = Chaos.isTester(p)
				local rows
				if tester then
					testerRows = testerRows or F.rows(f.tally, function(guid) return not Chaos.isTesterGuid(guid) end)
					rows = testerRows
				else
					playerRows = playerRows or F.rows(f.tally, function(guid) return Chaos.isTesterGuid(guid) end)
					rows = playerRows
				end
				local b = F.board(rows, p:getGuid(), {key = f.key, title = f.title, top = cfg().top, healing = f.healing})
				local sig = F.signature(b)
				seen[pid] = f.key
				local last = FB.last[pid]
				if last and last.k ~= f.key then
					last = nil -- another fight: the first board at once
				end
				if F.due(last, t, sig, cfg().intervalMs, cfg().quietMs) then
					Chaos.send(p, OPCODE, "board", b)
					FB.last[pid] = {k = f.key, at = t, sig = sig}
				end
			end
		end
	end
	for pid, last in pairs(FB.last) do
		if not seen[pid] then
			FB.last[pid] = nil
			local p = Player(pid)
			if p then
				Chaos.send(p, OPCODE, "end", {k = last.k})
			end
		end
	end
end

-- the combat log's hooks (combatlog.lua calls them in pcall); kept when another file loads after
if ChaosCombatLog then
	ChaosCombatLog.fightHook = FB.onDealt
	ChaosCombatLog.fightHealHook = FB.onHealed
end

local think = GlobalEvent("ChaosFightBoardThink")
function think.onThink(interval)
	FB.tick()
	return true
end
think:interval(1000)
think:register()

local ext = CreatureEvent("ChaosFightBoardExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local m = Chaos.decode(buffer)
	if not m then
		return
	end
	local data = type(m.data) == "table" and m.data or {}
	if m.action == "set" then
		player:setStorageValue(OFF, data.on == false and 1 or 0)
		FB.last[player:getId()] = nil
		if data.on == false then
			Chaos.send(player, OPCODE, "end", {})
		end
		Chaos.send(player, OPCODE, "on", {on = not isOff(player)})
	elseif m.action == "hello" then
		Chaos.send(player, OPCODE, "on", {on = not isOff(player)})
	end
end
ext:type("extendedopcode")
ext:register()

local login = CreatureEvent("ChaosFightBoardLogin")
function login.onLogin(player)
	player:registerEvent("ChaosFightBoardExtended")
	return true
end
login:type("login")
login:register()
