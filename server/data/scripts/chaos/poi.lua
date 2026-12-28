-- Points of interest on the map (client game_mapmarkers, extended opcode ChaosOpcodes.mapMarkers = 153, shared with
-- partymarkers.lua; server/README.md "Map markers").
--
-- The marks: data/chaos_poi.lua (generated at install by tools/gen_poi.py from the map, items, NPC files and spawn data:
-- temples, depots, crafting tables, service NPCs, hunting areas, boss places) plus what the systems place when the
-- server starts, found cfg.firstScanMs after the start and every cfg.rescanMs: the Chaos NPCs and the portals next to
-- the temples, the Chaos NPCs in the stalls of the hub (npc_booths_config.lua) and the dungeons of the base dungeon system. Rules (keys, reveal, view): poi_core.lua
-- (tests/poi_test.lua); numbers and names: poi_config.lua.
-- Discovery: marks with r = 1 are shown once the character came within cfg.revealRange squares (checked every
-- cfg.checkMs for every online character, also when its client shows no markers, so turning them on later shows what
-- was found). The discoveries are one row per character in chaos_poi_seen (sql/chaos_poi.sql), read at login and
-- written at most every cfg.saveMs and at logout.
--
-- Protocol (JSON {action, data}):
--   client -> server  hello {poi = true|false, party = ...} | set {poi = true|false}
--   server -> client  poi {v = version, marks = [{k, x, y, z, n}]}   (Chaos.sendChunked: it can pass 8 KB)
--                     reveal {marks = [{k, x, y, z, n}]}               (newly discovered)
--                     quests {marks = [{k = "questgoal", x, y, z, n}]} (O410: the character's next quest steps, the
--                                                                       whole list, when it changed; poi_core.lua P.goals)
--                     npcmarks {full, set = [{n, m}], clear = [n]}     (O415: the marks over NPC heads, by NPC name, m =
--                                                                       new | ready | locked; a difference, `full` after the
--                                                                       hello; sent when the client's hello / set has
--                                                                       npcmarks = true)
--                     huntports {ports = [{i, n, l = [lo, hi], t, f, a, b}]}  (O568: the hall's hunt teleports, each hunt's
--                                                                       arrival and way out as {x, y, z}; chunked; sent
--                                                                       once when the client's hello / set has
--                                                                       huntports = true, which a client that does not
--                                                                       know the action never sends;
--                                                                       ChaosHuntTeleportsCore.ports)
--                     mobmarks {list = [name]}                         (the quest monsters of the open steps, "*" for every
--                                                                       monster in view; the whole list when it changes,
--                                                                       with npcmarks = true)
-- Quest monsters: ChaosPoi.mobSources[name] = fn(player) -> {monster names} or {"*"} (tales.lua, mainquest.lua,
-- campaign.lua); poi_core.lua P.mergeMobs.
-- Mark sources (O415): ChaosPoi.markSources[name] = fn(player) -> {{npc = name, mark = "new" | "ready" | "locked"}}
-- (tales.lua, spellquest.lua, ascension_quest.lua); poi_core.lua P.mergeMarks / P.markDiff.
-- Quest sources (O410): a quest system registers ChaosPoi.addQuestSource(name, fn); fn(player) -> entries of P.goals
-- ({x, y, z, n} | {npc = name, n} | {hunts = {monster names}, n}). tales.lua and spellquest.lua do.
-- Staff: /poi status | reset (forget my discoveries) | all (discover everything). Lua 5.1 / LuaJIT compatible.

if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end
if not Chaos.t then
	dofile("data/scripts/chaos/i18n_core.lua")
end
dofile("data/scripts/chaos/poi_core.lua")

local I = ChaosPoi
local cfg = dofile("data/scripts/chaos/poi_config.lua")
I.cfg = cfg
local OPCODE = ChaosOpcodes.mapMarkers or 153
local TABLE = Chaos.tables.poiSeen or "chaos_poi_seen"

I.watch = I.watch or {} -- creature id -> true while the client shows points of interest
I.seen = I.seen or {} -- player guid -> set of keys
I.dirty = I.dirty or {} -- player guid -> true while unsaved
I.runtime = I.runtime or {}
I.stats = I.stats or {checks = 0, checkMs = 0, reveals = 0}
I.questSources = I.questSources or {} -- name -> fn(player) -> quest goal entries (O410)
I.goalSent = I.goalSent or {} -- creature id -> hash of the goal list last sent
I.markSources = I.markSources or {} -- name -> fn(player) -> {{npc, mark}} (O415, the marks over NPC heads)
I.markWatch = I.markWatch or {} -- creature id -> true while the client draws the NPC marks
I.markSent = I.markSent or {} -- creature id -> the marks last sent {[lower case name] = {n, m}}

I.mobSources = I.mobSources or {} -- name -> fn(player) -> monster names of the open quest steps
I.mobSent = I.mobSent or {} -- creature id -> the names last sent, joined

function I.addQuestSource(name, fn)
	I.questSources[name] = fn
end

function I.addMarkSource(name, fn)
	I.markSources[name] = fn
end

local function loadStatic()
	-- a generated world (O969, data/lib/chaos_place.lua): data/chaos_poi.lua holds the base map's marks, so on a world they
	-- stay out and the world's own marks (temples, hunts, boss rooms) come with its places file (tools/world_places.py)
	if ChaosPlace and ChaosPlace.oldMap and not ChaosPlace.oldMap() then
		I.static, I.staticVersion = I.load(ChaosPlace.poi and ChaosPlace.poi() or nil)
		return
	end
	local ok, data = pcall(dofile, cfg.dataFile)
	if not ok then
		print("[Chaos poi] " .. cfg.dataFile .. " not loaded (run tools/gen_poi.py, install step poi): " .. tostring(data))
		data = nil
	end
	I.static, I.staticVersion = I.load(data)
end

local function rebuild()
	I.all, I.version = I.merge(I.static or {}, I.runtime, I.staticVersion)
	I.idx = I.index(I.all)
end

loadStatic()
rebuild()

-- ---------------------------------------------------------------- the database
local tableReady = false
local function ensureTable()
	if tableReady then
		return
	end
	db.query("CREATE TABLE IF NOT EXISTS `" .. TABLE .. "` (`player_id` int(11) NOT NULL, `seen` mediumtext NOT NULL, " ..
		"PRIMARY KEY (`player_id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8")
	tableReady = true
end

local function loadSeen(guid)
	ensureTable()
	local set = {}
	local rid = db.storeQuery("SELECT `seen` FROM `" .. TABLE .. "` WHERE `player_id` = " .. tonumber(guid))
	if rid then
		set = I.decodeSeen(result.getString(rid, "seen"))
		result.free(rid)
	end
	I.seen[guid] = set
	return set
end

local function saveSeen(guid)
	local set = I.seen[guid]
	if not set or not I.dirty[guid] then
		return
	end
	ensureTable()
	db.asyncQuery(string.format("REPLACE INTO `%s` (`player_id`, `seen`) VALUES (%d, %s)", TABLE, tonumber(guid),
		db.escapeString(I.encodeSeen(set))))
	I.dirty[guid] = nil
end

local function seenOf(player)
	local guid = player:getGuid()
	return I.seen[guid] or loadSeen(guid), guid
end

-- ---------------------------------------------------------------- sending
local function sendAll(player)
	local set = seenOf(player)
	local buffer = json.encode({action = "poi", data = {v = I.version, marks = Chaos.placeNames(player, I.view(I.all, set), {n = true})}})
	Chaos.sendChunked(player, OPCODE, buffer)
end

-- O568: the hunt teleports of the hall for the client's map markers (a static list, built again only after a reload of
-- the hunt teleports)
local function sendHuntPorts(player)
	local HT = ChaosHuntTeleports
	if not HT or not HT.ports then
		return
	end
	local idx = HT.idx
	if I.portsIdx ~= idx or not I.portsBuffer then
		I.portsIdx = idx
		I.portsBuffer = json.encode({action = "huntports", data = {ports = HT.ports()}})
	end
	Chaos.sendChunked(player, OPCODE, I.portsBuffer)
end
I.sendHuntPorts = sendHuntPorts

-- the character's next quest steps from every quest source (O410), sent when they changed (or `force`)
local function goalsOf(player)
	local names, entries = {}, {}
	for name in pairs(I.questSources) do
		names[#names + 1] = name
	end
	table.sort(names)
	for _, name in ipairs(names) do
		local ok, list = pcall(I.questSources[name], player)
		if ok and type(list) == "table" then
			for _, e in ipairs(list) do
				entries[#entries + 1] = e
			end
		elseif not ok then
			print("[Chaos poi] quest source " .. name .. ": " .. tostring(list))
		end
	end
	return Chaos.placeNames(player, I.goals(entries, I.all or {}, cfg), {n = true})
end
I.goalsOf = goalsOf -- O890: the quest guide wisp (questguide.lua) takes the first goal

local function sendGoals(player, force)
	local list = goalsOf(player)
	local h = I.goalsHash(list)
	if force or I.goalSent[player:getId()] ~= h then
		I.goalSent[player:getId()] = h
		Chaos.send(player, OPCODE, "quests", {marks = list})
	end
end
I.sendGoals = sendGoals

-- the marks go out at the client's hello, which may come before the one that tells the language: sent again then (O1064)
if ChaosI18n and ChaosI18n.onLang then
	ChaosI18n.onLang.poi = function(player)
		if I.watch[player:getId()] then
			sendAll(player)
			sendGoals(player, true)
		end
	end
end

-- O415: the NPCs that get a mark over their heads for this character, from every mark source
local function marksOf(player)
	local names, entries = {}, {}
	for name in pairs(I.markSources) do
		names[#names + 1] = name
	end
	table.sort(names)
	for _, name in ipairs(names) do
		local ok, list = pcall(I.markSources[name], player)
		if ok and type(list) == "table" then
			for _, e in ipairs(list) do
				entries[#entries + 1] = e
			end
		elseif not ok then
			print("[Chaos poi] mark source " .. name .. ": " .. tostring(list))
		end
	end
	return I.mergeMarks(entries, cfg)
end

-- the monsters the open quest steps of this character ask for, from every source
local function mobsOf(player)
	local lists = {}
	for name, fn in pairs(I.mobSources) do
		local ok, list = pcall(fn, player)
		if ok then
			lists[#lists + 1] = list
		else
			print("[Chaos poi] mob source " .. name .. ": " .. tostring(list))
		end
	end
	return I.mergeMobs(lists, cfg)
end

local function sendMobs(player, force)
	local id, list = player:getId(), mobsOf(player)
	local sig = table.concat(list, "|")
	if force or I.mobSent[id] ~= sig then
		I.mobSent[id] = sig
		Chaos.send(player, OPCODE, "mobmarks", {list = list})
	end
end

-- sent as a difference ({set = [{n, m}], clear = [name]}); `force` (hello) sends the whole list as a full reset
local function sendMarks(player, force)
	local id = player:getId()
	if not I.markWatch[id] then
		return
	end
	local now = marksOf(player)
	local set, clear = I.markDiff(not force and I.markSent[id] or {}, now)
	if force or #set > 0 or #clear > 0 then
		I.markSent[id] = now
		Chaos.send(player, OPCODE, "npcmarks", {full = force == true, set = set, clear = clear})
	end
	sendMobs(player, force)
end
I.sendMarks = sendMarks

local function sendReveal(player, found)
	local list = {}
	for _, m in ipairs(found) do
		list[#list + 1] = {k = m.k, x = m.x, y = m.y, z = m.z, n = Chaos.placeNames(player, m.n)}
	end
	Chaos.send(player, OPCODE, "reveal", {marks = list})
end

-- ---------------------------------------------------------------- the runtime marks
local portalIds
local function portals()
	if not portalIds then
		portalIds = I.portalIds(cfg.portals, function(file)
			local ok, t = pcall(dofile, "data/scripts/chaos/" .. file)
			return ok and type(t) == "table" and t or nil
		end, _G)
	end
	return portalIds
end

local function scanRuntime()
	local list = {}
	local byAid = portals()
	local towns = Game.getTowns and Game.getTowns() or {}
	local r = cfg.templeRadius
	for _, town in ipairs(towns) do
		local temple = town:getTemplePosition()
		if temple then
			for _, c in ipairs(Game.getSpectators(temple, false, false, r, r, r, r) or {}) do
				if c:isNpc() then
					local name = I.npcName(cfg, c:getName())
					local pos = c:getPosition()
					local m = name and I.mark(I.npcKind(cfg, c:getName()), pos.x, pos.y, pos.z, name, 0)
					if m then
						list[#list + 1] = m
					end
				end
			end
			for x = temple.x - r, temple.x + r do
				for y = temple.y - r, temple.y + r do
					local tile = Tile(Position(x, y, temple.z))
					if tile then
						for _, item in ipairs(tile:getItems() or {}) do
							local p = byAid[item:getActionId()]
							local m = p and I.mark(p.kind, x, y, temple.z, p.name, 0)
							if m then
								list[#list + 1] = m
							end
						end
					end
				end
			end
		end
	end
	-- the Chaos NPCs in the stalls of the hub: far from every temple, found at their stall tiles
	if ChaosNpcBoothsCore or pcall(dofile, "data/scripts/chaos/npc_booths_core.lua") then
		local K = ChaosNpcBoothsCore
		local hubR = cfg.hubRadius or 1
		local stalls = K.booths(K.cfg())
		for _, m in ipairs(I.hubMarks(cfg, stalls, function(b)
			local found = {}
			for _, c in ipairs(Game.getSpectators(Position(b.x, b.y, b.z), false, false, hubR, hubR, hubR, hubR) or {}) do
				if c:isNpc() then
					local pos = c:getPosition()
					found[#found + 1] = {name = c:getName(), x = pos.x, y = pos.y, z = pos.z}
				end
			end
			return found
		end)) do
			list[#list + 1] = m
		end
	end
	if cfg.dungeons and type(DUNGEON_SYSTEM) == "table" and type(DUNGEON_SYSTEM.Dungeons) == "table" then
		local extra = Chaos.dungeons and Chaos.dungeons.extra or {}
		for id, d in pairs(DUNGEON_SYSTEM.Dungeons) do
			local pos = type(d) == "table" and d.DungeonPos
			local ex = extra[id]
			local name = ex and ex.title
			if pos and name then
				local m = I.mark("dungeon", pos.x, pos.y, pos.z, string.format("%s (dungeon, level %d)", name,
					tonumber(d.Level) or 0), 1)
				if m then
					list[#list + 1] = m
				end
			end
		end
	end
	table.sort(list, function(a, b)
		return I.key(a) < I.key(b)
	end)
	return list
end

local function refreshRuntime()
	local ok, list = pcall(scanRuntime)
	if not ok then
		print("[Chaos poi] runtime scan: " .. tostring(list))
		return
	end
	local old = I.version
	I.runtime = list
	rebuild()
	if I.version ~= old then
		for id in pairs(I.watch) do
			local p = Player(id)
			if p then
				sendAll(p)
			end
		end
	end
end

-- ---------------------------------------------------------------- events
local start = GlobalEvent("ChaosPoiStartup")
function start.onStartup()
	addEvent(refreshRuntime, cfg.firstScanMs)
	return true
end
start:type("startup")
start:register()

local lastRescan, lastSave, lastGoals = os.time(), os.time(), os.time()
local think = GlobalEvent("ChaosPoiThink")
function think.onThink(interval)
	local t0 = os.mtime and os.mtime() or os.clock() * 1000
	for _, player in ipairs(Game.getPlayers()) do
		local set, guid = seenOf(player)
		local found = I.reveal(I.idx, player:getPosition(), cfg.revealRange, set)
		if #found > 0 then
			I.dirty[guid] = true
			I.stats.reveals = I.stats.reveals + #found
			if I.watch[player:getId()] then
				sendReveal(player, found)
			end
			local names = {}
			for i = 1, math.min(#found, 3) do
				names[i] = found[i].n
			end
			player:sendTextMessage(MESSAGE_STATUS_SMALL, Chaos.t(player, "Discovered on your map: %s",
				Chaos.placeNames(player, table.concat(names, "; "))) ..
				(#found > 3 and Chaos.t(player, " and %d more", #found - 3) or ""))
		end
	end
	I.stats.checks, I.stats.checkMs = I.stats.checks + 1, I.stats.checkMs + ((os.mtime and os.mtime() or os.clock() * 1000) - t0)
	local now = os.time()
	if (now - lastSave) * 1000 >= cfg.saveMs then
		lastSave = now
		for guid in pairs(I.dirty) do
			saveSeen(guid)
		end
	end
	if (now - lastGoals) * 1000 >= (cfg.questMs or 4000) then
		lastGoals = now
		for id in pairs(I.watch) do
			local p = Player(id)
			if p then
				sendGoals(p)
			end
		end
		for id in pairs(I.markWatch) do
			local p = Player(id)
			if p then
				sendMarks(p)
			end
		end
	end
	if (now - lastRescan) * 1000 >= cfg.rescanMs then
		lastRescan = now
		refreshRuntime()
	end
	return true
end
think:interval(cfg.checkMs)
think:register()

local login = CreatureEvent("ChaosPoiLogin")
function login.onLogin(player)
	player:registerEvent("ChaosPoiExtended")
	player:registerEvent("ChaosPoiLogout")
	seenOf(player) -- a death runs no onLogout: the set in memory, with its unsaved marks, goes before the stored one
	return true
end
login:type("login")
login:register()

local logout = CreatureEvent("ChaosPoiLogout")
function logout.onLogout(player)
	local guid = player:getGuid()
	saveSeen(guid)
	I.seen[guid], I.dirty[guid] = nil, nil
	I.watch[player:getId()] = nil
	I.goalSent[player:getId()] = nil
	I.markWatch[player:getId()], I.markSent[player:getId()], I.mobSent[player:getId()] = nil, nil, nil
	return true
end
logout:type("logout")
logout:register()

local ext = CreatureEvent("ChaosPoiExtended")
function ext.onExtendedOpcode(player, opcode, buffer)
	if opcode ~= OPCODE then
		return
	end
	local msg = Chaos.decode(buffer)
	if not msg or (msg.action ~= "hello" and msg.action ~= "set") then
		return
	end
	local data = type(msg.data) == "table" and msg.data or {}
	-- O415: the marks over NPC heads are their own switch (the client's option), apart from the map markers
	if data.npcmarks ~= nil and not (msg.action == "set" and ChaosRateLimit
			and not ChaosRateLimit.allow(player, "poi.marks", cfg.setMs)) then
		local id = player:getId()
		if data.npcmarks == true then
			I.markWatch[id] = true
			sendMarks(player, true)
		else
			I.markWatch[id], I.markSent[id], I.mobSent[id] = nil, nil, nil
		end
	end
	-- O568: the hunt teleports on the map are their own switch too (a static list, sent when it is turned on)
	if data.huntports == true and not (msg.action == "set" and ChaosRateLimit
			and not ChaosRateLimit.allow(player, "poi.ports", cfg.setMs)) then
		sendHuntPorts(player)
	end
	if data.poi == nil then
		return
	end
	if msg.action == "set" and ChaosRateLimit and not ChaosRateLimit.allow(player, "poi.set", cfg.setMs) then
		return
	end
	if data.poi == true then
		I.watch[player:getId()] = true
		sendAll(player)
		sendGoals(player, true)
	else
		I.watch[player:getId()] = nil
		I.goalSent[player:getId()] = nil
	end
end
ext:type("extendedopcode")
ext:register()

local talk = TalkAction("/poi")
function talk.onSay(player, words, param)
	if not player:getGroup():getAccess() or player:getGroup():getId() < cfg.staffGroup then
		return false
	end
	local cmd = tostring(param or ""):match("^%s*(%S*)")
	local set, guid = seenOf(player)
	if cmd == "reset" then
		I.seen[guid] = {}
		I.dirty[guid] = true
		saveSeen(guid)
	elseif cmd == "all" then
		for _, m in ipairs(I.all) do
			if m.r == 1 then
				set[I.key(m)] = true
			end
		end
		I.dirty[guid] = true
		saveSeen(guid)
	elseif cmd == "rescan" then
		refreshRuntime()
	end
	if I.watch[player:getId()] then
		sendAll(player)
	end
	local discoverable, mine = 0, 0
	for _, m in ipairs(I.all) do
		if m.r == 1 then
			discoverable = discoverable + 1
			if (I.seen[guid] or {})[I.key(m)] then
				mine = mine + 1
			end
		end
	end
	player:sendTextMessage(MESSAGE_INFO_DESCR, string.format(
		"POI %s: %d marks (%d static, %d runtime), %d discoverable, %d discovered by you; checks %d (%.2f ms each), %d reveals.",
		I.version, #I.all, #(I.static or {}), #I.runtime, discoverable, mine, I.stats.checks,
		I.stats.checks > 0 and I.stats.checkMs / I.stats.checks or 0, I.stats.reveals))
	return false
end
talk:separator(" ")
talk:register()
