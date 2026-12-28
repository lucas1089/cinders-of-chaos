-- Run from the server/ folder: luajit tests/unlocks_test.lua (no engine needed; CI runs it with luajit and lua5.3)
-- Covers the level-gated top menu (unlocks_core.lua, unlocks_config.lua, unlocks.lua; O259):
--   * the opcode 115 is free (not the reference server's, the reference client's, a ChaosOpcodes value, any client module's
--     other than client_chaos_topbar) and the storage block 7103000-7103009 is used by this module only;
--   * EVERY entry's level equals the level the system itself enforces: each system's config (or, for the Infinity Tower,
--     its run file) is read here, and the check fails on a mismatch (a mutation of the table is checked to fail too);
--   * the entries: unique keys, the topbar entry and the client module exist, English and Portuguese texts, two lines;
--   * the rules (bits, due, next, silent first masks, later entries) and the glue against a mocked engine: login, the
--     state and new messages, the 75 s pace, seen, staff, a level lost;
--   * O368: the new player level gates (gamble, factions, ...): each entry's level is the system's own minLevel, a menu
--     entry added by a module (ChaosTopBar.addEntry) counts as a menu entry, and the masks split over two storages
--     (entries 31-50).
local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})

local function eq(a, b, m) if a ~= b then error((m or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b), 2) end end
local function ok(c, m) if not c then error(m or "failed", 2) end end

dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/unlocks_core.lua")
local M = ChaosUnlocksCore
local cfg = M.cfg()
eq(type(cfg), "table", "config loads")

local function readFile(path)
	local f = io.open(path, "r")
	if not f then return nil end
	local s = f:read("*a")
	f:close()
	return s
end

-- the names in a folder (its subfolders when dirs is set), with the shell of Linux or Windows
local windows = package.config:sub(1, 1) == "\\"
local function names(dir, dirs)
	local p = io.popen(windows and ('dir /b /a' .. (dirs and "d" or "-d") .. ' "' .. dir:gsub("/", "\\") .. '" 2>nul')
		or ("ls -1p '" .. dir .. "' 2>/dev/null"))
	local out = {}
	for line in p:lines() do
		line = line:gsub("\r$", "")
		local isDir = windows and dirs or line:sub(-1) == "/"
		if line ~= "" and isDir == (dirs == true) then out[#out + 1] = (line:gsub("/$", "")) end
	end
	p:close()
	return out
end
local function files(dir, suffix)
	local out = {}
	for _, name in ipairs(names(dir)) do
		if name:sub(-#suffix) == suffix then out[#out + 1] = dir .. "/" .. name end
	end
	return out
end

-- ------------------------------------------------------------------ opcode
eq(ChaosOpcodes.unlocks, 115, "opcode 115")
eq(cfg.opcode, 115, "config opcode")
local seen = {}
for name, v in pairs(ChaosOpcodes) do
	ok(seen[v] == nil, "opcode " .. v .. " used twice (" .. name .. ", " .. tostring(seen[v]) .. ")")
	seen[v] = name
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, -- the reference server
		126, 127, -- its NPC scripts' currency opcodes
		140, 144, 145, 146, 210, 212, 213, 230, 246}) do -- the reference client's own ExtendedIds
	ok(ChaosOpcodes.unlocks ~= v, "not an opcode of the reference server or client: " .. v)
end
local scanned = 0
for _, dir in ipairs(names("../client/overlay/modules", true)) do
	for _, file in ipairs(files("../client/overlay/modules/" .. dir, ".lua")) do
		local s = readFile(file)
		scanned = scanned + (s and 1 or 0)
		if s and not file:find("_test.lua", 1, true) and dir ~= "client_chaos_topbar"
				and (s:find("[Oo]pcode[%w_]*%s*=%s*115%f[%D]") or s:find("xtended[%w]*Opcode%(%s*115%f[%D]")) then
			error("opcode 115 also in " .. file)
		end
	end
end
ok(scanned > 100, "the client module scripts were scanned for 115 (" .. scanned .. ")")
local topbar = readFile("../client/overlay/modules/client_chaos_topbar/chaos_topbar.lua")
local topbarUnlocks = readFile("../client/overlay/modules/client_chaos_topbar/topbar_unlocks.lua")
ok(topbar and topbarUnlocks, "the topbar module files exist")
ok(topbarUnlocks:find("115", 1, true), "the client listens on 115")

-- ------------------------------------------------------------------ storage: the block is this module's alone
local s = cfg.storage
ok(s.base == 7103000 and s.last == 7103009, "block 7103000-7103009")
ok(s.base + s.unlocked >= s.base and s.base + s.known <= s.last, "storages inside the block")
local serverFiles = files("data/scripts/chaos", ".lua")
for _, file in ipairs(files("data/lib", ".lua")) do serverFiles[#serverFiles + 1] = file end
ok(#serverFiles > 100, "the server scripts were scanned for the storage block (" .. #serverFiles .. ")")
for _, file in ipairs(serverFiles) do
	if not file:find("unlocks", 1, true) then
		local text = readFile(file)
		if text and text:find("710300%d") and not file:find("chaos_constants") then
			-- 7103010 and up belong to O260 / O261
			for hit in text:gmatch("710300%d") do error("storage " .. hit .. " also in " .. file) end
		end
	end
end

-- ------------------------------------------------------------------ the entries
ok(#cfg.entries >= 1 and #cfg.entries <= 50, "bits fit two storages of 30 (O368)")
local keys = {}
local function modules()
	local out = {}
	for _, d in ipairs(names("../client/overlay/modules", true)) do out[d] = true end
	return out
end
local clientModules = modules()
for _, e in ipairs(cfg.entries) do
	ok(e.key and not keys[e.key], "unique key " .. tostring(e.key))
	keys[e.key] = true
	ok(type(e.level) == "number" and e.level >= 1, "level of " .. e.key)
	ok(type(e.title) == "table" and e.title[1] and e.title[2], "title in both languages: " .. e.key)
	ok(type(e.why) == "table" and #e.why == 2, "two lines: " .. e.key)
	for _, line in ipairs(e.why) do
		ok(type(line[1]) == "string" and type(line[2]) == "string" and line[1] ~= "" and line[2] ~= "", "both languages: " .. e.key)
		ok(not line[1]:find("\226\128\148") and not line[2]:find("\226\128\148"), "no em dash: " .. e.key)
	end
	ok(type(e.go) == "table" and e.go.open and clientModules[e.go.open], "the client module of Go exists: " .. e.key)
	-- the menu text is an entry of the top menu, or one the Go module adds itself (ChaosTopBar.addEntry, O368)
	local added = false
	for _, file in ipairs(files("../client/overlay/modules/" .. e.go.open, ".lua")) do
		local src = not file:find("_test.lua", 1, true) and readFile(file) or ""
		if src:find("addEntry", 1, true) and src:find("text = '" .. e.menu .. "'", 1, true) then
			added = true
		end
	end
	ok(topbar:find("entry('" .. e.menu .. "'", 1, true) or added, "the top menu has an entry '" .. e.menu .. "'")
end

-- ------------------------------------------------------------------ the levels: what each system enforces
-- one reader per key; a reader returns the level the system's own config (or run file) holds
local function fromFile(path, pattern)
	local text = readFile(path)
	ok(text, "readable: " .. path)
	local v = text:match(pattern)
	ok(v, "pattern in " .. path)
	return tonumber(v)
end
local readers = {
	bounty = function() return dofile("data/scripts/chaos/bounty_config.lua").bands[1].min end,
	market = function() return dofile("data/scripts/chaos/market_config.lua").minLevel end,
	passive = function() local b = Chaos.passive.bands[1]; return b.fromLevel + b.levelsPerPoint end, -- the first point (O899 bands)
	events = function() return dofile("data/scripts/chaos/invasion_config.lua").minLevel end,
	arena = function() return dofile("data/scripts/chaos/arena_config.lua").minLevel end,
	rifts = function() return dofile("data/scripts/chaos/rift_config.lua").tiers[1].minLevel end,
	siege = function() return dofile("data/scripts/chaos/siege_config.lua").minLevel end,
	tower = function() return fromFile("data/scripts/chaos/infinitytower_run.lua", "\n\tminLevel = (%d+),") end,
	-- O1182: the lowest level of every queue dungeon there is: the base ones and the generated ones (never the Weekly Challenge)
	dungeons = function()
		local low
		for _, d in ipairs(dofile("data/scripts/chaos/bossspawns_config.lua").dungeons.defaults) do
			low = math.min(low or d.level, d.level)
		end
		for _, a in ipairs(dofile("data/scripts/chaos/areagen_config.lua").areas) do
			if a.dungeon and a.enabled ~= false and not a.weekly and not a.forge then
				low = math.min(low, a.dungeon.level)
			end
		end
		return low
	end,
	-- crafting has no config file of its own: its orbs and numbers live in data/lib/chaos_crafting.lua (needs the engine
	-- libs to load, so the field is read from the text, like the Tower's); the gate itself is ChaosCrafting.levelGate
	crafting = function() return fromFile("data/lib/chaos_crafting.lua", "\n\tminLevel = (%d+),") end,
	pets = function() return dofile("data/scripts/chaos/pets_config.lua").minLevel end,
	salvage = function() return fromFile("data/lib/chaos_crafting.lua", "\n\tminLevel = (%d+),") end,
	-- O368: the new player level gates, each the system's own config field
	loadouts = function() return dofile("data/scripts/chaos/loadouts_config.lua").minLevel end,
	orbexchange = function() return dofile("data/scripts/chaos/orbexchange_config.lua").minLevel end,
	charms = function() return dofile("data/scripts/chaos/charms_config.lua").minLevel end,
	seasonpass = function() return dofile("data/scripts/chaos/seasonpass_config.lua").minLevel end,
	professions = function() return dofile("data/scripts/chaos/professions_config.lua").minLevel end,
	transmog = function() return dofile("data/scripts/chaos/transmog_config.lua").minLevel end,
	hideout = function() return dofile("data/scripts/chaos/hideout_config.lua").minLevel end,
	gamble = function() return dofile("data/scripts/chaos/gamble_config.lua").minLevel end,
	factions = function() return dofile("data/scripts/chaos/factions_config.lua").minLevel end,
	conquest = function() return dofile("data/scripts/chaos/conquest_config.lua").minLevel end,
	guildwar = function() return dofile("data/scripts/chaos/guildwar_config.lua").minLevel end,
	nemesis = function() return dofile("data/scripts/chaos/nemesis_config.lua").birth.minLevel end,
	riftatlas = function() return dofile("data/scripts/chaos/atlas_config.lua").minLevel end,
	slaughter = function() return dofile("data/scripts/chaos/slaughter_config.lua").minLevel end,
	descent = function() return dofile("data/scripts/chaos/descent_config.lua").minLevel end,
	battleground = function() return dofile("data/scripts/chaos/battleground_config.lua").minLevel end,
	pvpzone = function() return dofile("data/scripts/chaos/pvpzone_config.lua").minLevel end,
	raid = function() return dofile("data/scripts/chaos/raid_config.lua").minLevel end,
	waystoneatlas = function() return dofile("data/scripts/chaos/waystone_atlas_config.lua").minLevel end,
}
-- every entry has a reader and every reader an entry
for _, e in ipairs(cfg.entries) do
	ok(readers[e.key], "a reader for " .. e.key .. ": the level must come from the system's own config")
end
for k in pairs(readers) do
	ok(keys[k], "an entry for the reader " .. k)
end
-- the check itself: a list of the entries whose level differs from the system's
local function mismatches(entries)
	local bad = {}
	for _, e in ipairs(entries) do
		local real = readers[e.key]()
		if real ~= e.level then
			bad[#bad + 1] = e.key .. " " .. e.level .. " ~= " .. tostring(real)
		end
	end
	return bad
end
local bad = mismatches(cfg.entries)
ok(#bad == 0, "levels differ from the systems' own: " .. table.concat(bad, "; "))
-- the check does fail on a mismatch
do
	local copy = {}
	for i, e in ipairs(cfg.entries) do
		local c = {}
		for k, v in pairs(e) do c[k] = v end
		copy[i] = c
	end
	copy[#copy].level = copy[#copy].level + 1
	eq(#mismatches(copy), 1, "a changed level is found")
end

-- O368: every new gate is enforced by the system itself (its engine file reads its own minLevel)
do
	local gates = {
		{"gamble.lua", "cfg.minLevel"}, {"factions.lua", "cfg.minLevel"}, {"professions.lua", "cfg.minLevel"},
		{"transmog.lua", "K.levelGate(player:getLevel(), cfg)"}, {"hideout.lua", "cfg.minLevel"},
		{"conquest.lua", "cfg.minLevel"}, {"guildwar.lua", "cfg().minLevel"}, {"atlas.lua", "cfg.minLevel"},
		{"waystone_atlas.lua", "cfg.minLevel"}, {"seasonpass.lua", "P.levelGate(player:getLevel(), cfg)"},
	}
	for _, g in ipairs(gates) do
		local src = readFile("data/scripts/chaos/" .. g[1])
		ok(src and src:find(g[2], 1, true), g[1] .. " checks its level gate")
		ok(src:find("getLevel()", 1, true), g[1] .. " reads the character's level")
	end
	-- the levels stay gentle: nothing of the first minutes (8) is moved, the economy basics come before the PvP ones
	local lv = {}
	for _, e in ipairs(cfg.entries) do lv[e.key] = e.level end
	ok(lv.seasonpass <= 15 and lv.loadouts <= 15 and lv.charms <= 15, "economy basics by 15")
	ok(lv.professions <= 30 and lv.transmog <= 30 and lv.hideout <= 30, "crafting band by 30")
	ok(lv.gamble >= 40 and lv.factions >= 40 and lv.guildwar >= 40, "gambling and PvP from 40")
end

-- ------------------------------------------------------------------ bits, due, next
eq(M.has(-1, 1), false); eq(M.has(0, 1), false); eq(M.has(5, 1), true); eq(M.has(5, 2), false); eq(M.has(5, 3), true)
eq(M.set(-1, 2), 2); eq(M.set(2, 2), 2); eq(M.set(2, 1), 3); eq(M.all(3), 7)
local function indexOf(k) return M.index(k) end
local due = M.due(0, 8)
eq(#due, 2, "bounty and market at level 8"); eq(cfg.entries[due[1]].key, "bounty", "ties by index")
eq(#M.due(0, 7), 0, "nothing below 8")
eq(#M.due(M.set(0, indexOf("bounty")), 8), 1)
-- O984: an entry whose system is switched off is never due (the Waystone Atlas is off for the beta)
local offCount = 0
for _, e in ipairs(cfg.entries) do
	if M.off(e) then offCount = offCount + 1 end
end
eq(M.off(cfg.entries[M.index("waystoneatlas")]), dofile("data/scripts/chaos/waystone_atlas_config.lua").enabled == false,
	"the waystone atlas entry follows its switch")
eq(M.off(cfg.entries[M.index("riftatlas")]), false, "the Rift Atlas is on (O984: the beta's atlas)")
eq(#M.due(0, 2000), #cfg.entries - offCount, "everything at 2000 but the switched off")
do
	local i = M.index("waystoneatlas")
	local saved = M.switches[cfg.entries[i].switch]
	M.switches[cfg.entries[i].switch] = true
	for _, k in ipairs(M.due(0, 2000)) do ok(k ~= i, "off: never announced") end
	eq(M.nextLocked(0, 1050), nil, "off: not the next unlock (nothing else above 1050)")
	local st = M.state(0, 0, 2000, false)
	eq(st.entries[i].off, true, "off: marked in the state")
	for _, k in ipairs(st.unlocked) do ok(k ~= "waystoneatlas", "off: never unlocked") end
	M.switches[cfg.entries[i].switch] = false
	eq(M.nextLocked(0, 1050).key, "waystoneatlas", "on: the next unlock above 1050")
	M.switches[cfg.entries[i].switch] = saved
end
eq(#M.due(M.all(#cfg.entries), 2000), 0)
do
	local nxt = M.nextLocked(0, 8)
	-- 8 is due but not announced: next is the first entry above the level
	eq(nxt.key, "passive"); eq(nxt.level, 10) -- O899: the first tree point at 10, with the season pass (ties by index)
	eq(M.nextLocked(M.all(#cfg.entries), 5), nil, "all unlocked: no next")
	eq(M.nextLocked(0, 2000), nil, "no entry above 2000")
	-- a level lost after unlocking: the entry stays unlocked and is not next
	local mask = M.set(0, indexOf("passive"))
	eq(M.nextLocked(mask, 5).key, "bounty", "lowest locked above the level")
	eq(M.nextLocked(M.set(M.set(M.set(M.set(0, 1), 2), 3), indexOf("seasonpass")), 8).key, "loadouts",
		"passive and the pass unlocked: loadouts (15, before charms by index) is next")
end
-- silent first masks
do
	local u, sn = M.firstMasks(8)
	eq(u, 0); eq(sn, 0)
	u, sn = M.firstMasks(cfg.quietAbove)
	eq(u, 0, "at quietAbove it is announced")
	u, sn = M.firstMasks(cfg.quietAbove + 1)
	ok(u > 0 and u == sn, "above it silent and seen")
	ok(M.has(u, indexOf("passive")) and not M.has(u, indexOf("events")), "only the entries of its level")
	u = M.firstMasks(500)
	ok(M.has(u, indexOf("arena")) and M.has(u, indexOf("dungeons")), "level 500")
	-- entries added later
	local mask = M.sync(M.all(3), 3, #cfg.entries, function(i) return cfg.entries[i].level end, 100)
	for i, e in ipairs(cfg.entries) do
		eq(M.has(mask, i), i <= 3 or e.level <= 100, "sync " .. e.key)
	end
end
-- the state message
do
	local d = M.state(M.set(0, 1), 0, 8, false)
	eq(#d.entries, #cfg.entries); eq(d.entries[1].key, "bounty"); eq(d.entries[1].menu, "Bounty Board")
	-- V34: the Market (level 8) waits for its callout but the menu opens it already
	eq(#d.unlocked, 2); eq(d.unlocked[1], "bounty"); eq(d.unlocked[2], "market"); eq(#d.seen, 0)
	eq(d.next.key, "passive"); eq(d.all, nil) -- O899: the tree's first point at 10, before the season pass by index
	-- V34: a quiet character (O761) at level 10 with no callout yet: the Season Pass it saw grey at 8 is open, not hidden
	d = M.state(0, 0, 10, false)
	local open = {}
	for _, k in ipairs(d.unlocked) do open[k] = true end
	ok(open.bounty and open.market and open.seasonpass and open.passive, "reached entries open before their callout")
	local above
	for _, e in ipairs(cfg.entries) do
		if e.level > 10 and (not above or e.level < above.level) then above = e end
	end
	ok(not open[above.key], "an entry above the level stays closed"); eq(d.next.key, above.key)
	d = M.state(0, 0, 8, false)
	eq(d.next.key, "passive", "the next one stays grey")
	d = M.state(M.set(M.set(0, 1), 2), M.set(0, 1), 8, true)
	eq(#d.seen, 1); eq(d.all, true)
	d = M.state(M.all(#cfg.entries), 0, 8, false)
	eq(d.next, nil, "no next when all unlocked")
	-- seen counts only unlocked entries
	d = M.state(M.set(0, 1), M.set(0, 2), 8, false)
	eq(#d.seen, 0)
	local a = M.announcement(indexOf("passive"), "pt")
	eq(a.title, "Árvore Passiva"); eq(#a.why, 2); eq(a.menu, "Passive Tree"); eq(a.level, 10)
	eq(M.announcement(indexOf("passive"), "en").title, "Passive Tree")
	-- O1192: a mission names its number in both languages, its bit is its own; an act is one of the campaign map's and
	-- the level for who leaves the story alone is the end of that act, past the first rift's solo recommendation
	local world = readFile("tools/areaplan/world/examples/campaign_world.json")
	local missionBits, acts = {}, 0
	for i, e in ipairs(cfg.entries) do
		local m = e.mission
		if m then
			ok(not missionBits[m.bit], "mission bit used twice: " .. e.key)
			missionBits[m.bit] = true
			for _, lang in ipairs({"en", "pt"}) do
				local line = M.announcement(i, lang).why[2]
				ok(line:find(lang == "pt" and "^Quest: " or "^Mission: "), "the second line is the mission: " .. e.key)
				eq(tonumber(line:match("%d+") or 1), m.need, "the mission's number: " .. e.key .. " " .. lang)
			end
		end
		if e.act then
			acts = acts + 1
			local at = world:find('"id": "' .. e.act .. '"', 1, true)
			local stop = at and world:find('"id": "ato' .. (tonumber(e.act:match("%d")) + 1) .. '"', at, true)
			local last = 0
			for hi in (at and world:sub(at, stop) or ""):gmatch('"level": %[%s*%d+,%s*(%d+)%s*%]') do last = math.max(last, tonumber(hi)) end
			eq(e.late, last, "the level without the story is the act's last: " .. e.key)
		end
	end
	eq(acts, 5, "Tower, Descent, Rifts, Rift Atlas, Slaughtering Grounds")
	local tier = dofile("data/scripts/chaos/rift_config.lua")
	ok(cfg.entries[indexOf("rifts")].late >= tier.warn.levels[1], "rifts open past the solo recommendation of tier 1")
	do local perRun, gap = M.pace(); eq(perRun, 1); eq(gap, 75000, "the first hour's pace") end
	local fh = dofile("data/scripts/chaos/firsthour_config.lua")
	eq(cfg.pace.gapMs, fh.pace.gapMs, "the same pace as the first hour")
end

-- ------------------------------------------------------------------ unlocks.lua against a mocked engine
local events = {}
local function reg(name)
	local o = {name = name}
	function o:register() events[name] = self end
	function o:type() end
	return o
end
CreatureEvent = reg
local queued = {}
function addEvent(fn, ms) queued[#queued + 1] = {fn = fn, ms = ms} end
local function flush()
	local q = queued
	queued = {}
	local gaps = {}
	for _, e in ipairs(q) do gaps[#gaps + 1] = e.ms; e.fn() end
	return gaps
end
SKILL_LEVEL = 8
Chaos.decode = function(b) return b end
local sent = {}
Chaos.send = function(p, op, action, data) sent[#sent + 1] = {p = p, op = op, action = action, data = data} end
local function take(action)
	local out = {}
	for _, m in ipairs(sent) do if m.action == action then out[#out + 1] = m end end
	return out
end
local players = {}
Player = function(id) return players[id] end
local function mk(id, level, group)
	local p = {id = id, level = level, st = {}, group = group or 1}
	function p:getId() return self.id end
	function p:getLevel() return self.level end
	function p:getStorageValue(k) return self.st[k] or -1 end
	function p:setStorageValue(k, v) self.st[k] = v end
	function p:registerEvent() end
	function p:getGroup() local g = self.group return {getId = function() return g end} end
	players[id] = p
	return p
end
dofile("data/scripts/chaos/unlocks.lua")
local U = ChaosUnlocks
ok(events.ChaosUnlocksLogin and events.ChaosUnlocksAdvance and events.ChaosUnlocksExtended, "events registered")
local S = cfg.storage
local function bits(p, name) return p.st[S.base + S[name]] end

-- a new character at level 8: nothing at login, the state after 1.5 s, the first announcement after 20 s, the next 75 s later
local new = mk(1, 8)
events.ChaosUnlocksLogin.onLogin(new)
eq(bits(new, "unlocked"), 0); eq(bits(new, "known"), #cfg.entries)
local gaps = flush()
eq(gaps[1], 1500); eq(gaps[2], 20000)
local st = take("state")
ok(#st >= 2, "state at login and after the run")
eq(#st[1].data.unlocked, 2, "the first state opens the entries of the level (V34), before any callout")
local nw = take("new")
eq(#nw, 1, "one per run"); eq(nw[1].data.key, "bounty"); eq(nw[1].data.title, "Bounty Board")
ok(U.pending[1], "the next waits")
eq(st[#st].data.unlocked[1], "bounty", "the state after the announcement")
gaps = flush()
eq(gaps[1], 75000, "75 s later"); eq(#take("new"), 2, "market"); eq(take("new")[2].data.key, "market")
eq(U.pending[1], nil, "none left")
eq(#queued, 0)
-- seen
sent = {}
events.ChaosUnlocksExtended.onExtendedOpcode(new, 115, {action = "seen", data = {key = "bounty"}})
ok(M.has(bits(new, "seen"), indexOf("bounty")), "seen bit")
events.ChaosUnlocksExtended.onExtendedOpcode(new, 115, {action = "seen", data = {key = "arena"}})
ok(not M.has(bits(new, "seen"), indexOf("arena")), "a locked entry cannot be seen")
events.ChaosUnlocksExtended.onExtendedOpcode(new, 115, {action = "seen", data = {key = "nonsense"}})
events.ChaosUnlocksExtended.onExtendedOpcode(new, 114, {action = "seen", data = {key = "market"}})
ok(not M.has(bits(new, "seen"), indexOf("market")), "other opcode ignored")
events.ChaosUnlocksExtended.onExtendedOpcode(new, 115, {action = "hello"})
eq(#take("state"), 1, "hello answers with the state")
eq(take("state")[1].data.seen[1], "bounty")
-- V34: an entry reached and opened from the menu before its callout: unlocked and seen, no callout for it later
do
	local q = mk(7, 10)
	events.ChaosUnlocksLogin.onLogin(q)
	queued = {}
	sent = {}
	events.ChaosUnlocksExtended.onExtendedOpcode(q, 115, {action = "seen", data = {key = "seasonpass"}})
	ok(M.has(bits(q, "unlocked"), indexOf("seasonpass")) and M.has(bits(q, "seen"), indexOf("seasonpass")), "opened before the callout")
	events.ChaosUnlocksExtended.onExtendedOpcode(q, 115, {action = "seen", data = {key = "loadouts"}})
	ok(not M.has(bits(q, "unlocked"), indexOf("loadouts")), "an entry above the level cannot be opened")
	U.run(q); flush(); flush(); flush()
	local keys = {}
	for _, m in ipairs(take("new")) do keys[#keys + 1] = m.data.key end
	eq(table.concat(keys, ","), "bounty,market,passive", "no callout for the one already opened")
	players[7] = nil
	sent = {}
	queued = {}
end
-- a level up: passive (O899: the first tree point at 10) and the Season Pass at 10 (O368), one per gap, ties by index
sent = {}
new.level = 10
events.ChaosUnlocksAdvance.onAdvance(new, SKILL_LEVEL, 9, 10)
eq(take("new")[1].data.key, "passive"); eq(take("new")[1].data.why[1], "Your first passive point is ready.")
sent = {}
flush()
eq(take("new")[1].data.key, "seasonpass")
eq(take("state")[#take("state")].data.next.key, "loadouts")
-- several at once, one per 75 s (a jump from 10 to 100)
sent = {}
queued = {}
new.level = 100
events.ChaosUnlocksAdvance.onAdvance(new, SKILL_LEVEL, 10, 100)
eq(#take("new"), 1, "loadouts first (lowest level)"); eq(take("new")[1].data.key, "loadouts")
local order = {"loadouts"}
for _ = 1, 40 do
	if #queued == 0 then break end
	local g = flush()
	eq(g[1], 75000)
	local t = take("new")
	order[#order + 1] = t[#t].data.key
end
eq(table.concat(order, ","), "loadouts,charms,crafting,salvage,orbexchange,professions,pets,events,transmog,hideout," ..
	"gamble,factions,arena,dungeons,conquest,guildwar,nemesis,rifts,siege,tower,riftatlas,slaughter,descent,battleground",
	"one per gap in level order, ties by index")
eq(take("state")[#take("state")].data.next.level > 100, true, "the next one is above its level")
-- a level lost: nothing is taken back, the state follows
sent = {}
new.level = 40
events.ChaosUnlocksAdvance.onAdvance(new, SKILL_LEVEL, 100, 40)
local function upTo(level)
	local n = 0
	for _, e in ipairs(cfg.entries) do if e.level <= level then n = n + 1 end end
	return n
end
eq(#take("new"), 0); eq(#take("state")[1].data.unlocked, upTo(100), "still unlocked after dying")
-- a veteran: silent
sent = {}
local vet = mk(2, 600)
events.ChaosUnlocksLogin.onLogin(vet)
flush()
eq(#take("new"), 0, "silent"); eq(bits(vet, "unlocked"), bits(vet, "seen"))
ok(M.has(bits(vet, "unlocked"), indexOf("dungeons")))
eq(#take("state")[1].data.unlocked, upTo(600), "everything up to its level")
-- a character with masks from before an entry was added: the passed one silent, the rest at its level
local old = mk(3, 60)
old.st[S.base + S.unlocked] = 3; old.st[S.base + S.seen] = 3; old.st[S.base + S.known] = 2
sent = {}
events.ChaosUnlocksLogin.onLogin(old)
flush()
eq(#take("new"), 0, "entries it passed are silent")
ok(M.has(bits(old, "unlocked"), indexOf("arena")) and not M.has(bits(old, "unlocked"), indexOf("rifts")))
-- O368: the masks of entries 31-50 live in the second storages (+3, +4); a mask splits at 2^30 and comes back whole
do
	local p = mk(6, 10)
	local mask = M.set(M.set(5, 31), 36)
	U.setMask(p, "unlocked", mask)
	eq(p.st[S.base + S.unlocked], 5, "bits 1-30 in the first storage")
	eq(p.st[S.base + S.unlocked2], 33, "bits 31-50 in the second")
	eq(U.getMask(p, "unlocked"), mask, "read back whole")
	ok(M.has(U.getMask(p, "unlocked"), 36) and not M.has(U.getMask(p, "unlocked"), 35), "bit 36")
	local q = mk(7, 10)
	U.setMask(q, "seen", 3)
	eq(q.st[S.base + S.seen2], nil, "no second storage written while it is empty")
	eq(U.getMask(q, "seen"), 3)
	eq(U.getMask(mk(8, 10), "unlocked"), -1, "never stored")
	ok(S.base + S.seen2 <= S.last, "inside the block")
	eq(M.has(M.all(50), 50), true, "50 bits exact")
end
-- staff see the whole menu
sent = {}
local gm = mk(4, 8, 4)
events.ChaosUnlocksLogin.onLogin(gm)
flush()
eq(take("state")[1].data.all, true)
-- the module off: nothing happens at login; the state would carry all = true
cfg.enabled = false
sent = {}
local off = mk(5, 8)
events.ChaosUnlocksLogin.onLogin(off)
eq(off.st[S.base + S.unlocked], nil, "nothing stored while off")
cfg.enabled = true

-- ------------------------------------------------------------------ O1192: the content of the acts
do
	local done = {} -- the acts the story came to
	ChaosCampaign = {active = function() return true end, reachedAct = function(_, id) return done[id] == true end,
		actName = function(_, id) return ({ato2 = "Act II", ato3 = "Act III", ato4 = "Act IV", ato5 = "Act V"})[id] end}
	Chaos.t = function(_, s, ...) return select("#", ...) > 0 and string.format(s, ...) or s end
	MESSAGE_EVENT_ADVANCE = 1
	local p = mk(20, 19)
	local gifts, said = {}, {}
	Chaos.giveOrInbox = function(_, id, c) gifts[#gifts + 1] = id .. "x" .. c return c, 0 end
	function p:sendTextMessage(_, s) said[#said + 1] = s end
	events.ChaosUnlocksLogin.onLogin(p)
	p.level = 120
	U.setMask(p, "unlocked", 0)
	sent, queued = {}, {}
	U.sendState(p)
	local st = take("state")[1].data
	local open = {}
	for _, k in ipairs(st.unlocked) do open[k] = true end
	ok(open.battleground and open.siege, "what has no act opens by level")
	ok(not (open.tower or open.descent or open.rifts or open.riftatlas or open.slaughter), "the acts hold their content")
	eq(st.entries[indexOf("tower")].act, "Act II"); eq(st.entries[indexOf("tower")].level, 180)
	eq(st.entries[indexOf("arena")].act, nil)
	eq(U.refusal(p, "tower"), "Infinity Tower opens when your story reaches Act II, or at level 180.")
	eq(U.refusal(p, "arena"), nil); eq(U.refusal(p, "nonsense"), nil)
	-- the act comes: that one opens, the next one waits; the announcement carries the mission
	done.ato2 = true
	eq(U.refusal(p, "tower"), nil); ok(U.refusal(p, "descent"), "one act at a time")
	U.setMask(p, "unlocked", M.sync(0, 0, #cfg.entries, function(i) return cfg.entries[i].act and 9999 or cfg.entries[i].level end, 120))
	sent = {}
	U.run(p)
	eq(#take("new"), 1); eq(take("new")[1].data.key, "tower")
	eq(take("state")[1].data.next.key, "pvpzone", "the next by its real level")
	-- the mission: under the number nothing, then once
	U.tried(p, "tower", 2); eq(#gifts, 0)
	U.tried(p, "tower", 3); eq(#gifts, #cfg.missionReward); ok(said[1]:find("Infinity Tower", 1, true))
	U.tried(p, "tower", 9); eq(#gifts, #cfg.missionReward, "once a character")
	U.tried(p, "arena", 9); eq(#gifts, #cfg.missionReward, "no mission")
	-- who leaves the story alone: the level opens it; reaching the act below the system's own level does not
	done = {}
	local q = mk(21, 180)
	eq(U.refusal(q, "tower"), nil); ok(U.refusal(q, "descent"))
	done = {ato2 = true}
	q.level = 85
	eq(U.refusal(q, "tower"), nil, "below its level the system itself answers")
	for _, i in ipairs(M.due(0, 85, function() return true end)) do ok(cfg.entries[i].key ~= "tower", "not announced below level 100") end
	-- staff, a tester bot and a map without the campaign: nothing is held
	done = {}
	eq(U.refusal(mk(22, 120, 4), "tower"), nil)
	Chaos.isTester = function(x) return x.id == 23 end
	eq(U.refusal(mk(23, 120), "tower"), nil); ok(U.refusal(mk(24, 120), "tower"))
	-- a character of before the acts keeps what its level had opened, once
	local v = mk(25, 150)
	v.st[S.base + S.unlocked] = 3; v.st[S.base + S.known] = #cfg.entries
	events.ChaosUnlocksLogin.onLogin(v)
	eq(U.refusal(v, "tower"), nil); eq(U.refusal(v, "slaughter"), nil)
	local w = mk(26, 90)
	w.st[S.base + S.unlocked] = 3; w.st[S.base + S.known] = #cfg.entries
	events.ChaosUnlocksLogin.onLogin(w)
	w.level = 120
	events.ChaosUnlocksLogin.onLogin(w)
	ok(U.refusal(w, "tower"), "kept once, at the first login only")
	ChaosCampaign = nil
	eq(U.refusal(w, "tower"), nil, "a map without the campaign: the level alone")
	-- every system asks before a leader starts
	for file, key in pairs({["infinitytower_run.lua"] = "tower", ["descent.lua"] = "descent", ["rift.lua"] = "rifts",
		["atlas.lua"] = "riftatlas", ["slaughter.lua"] = "slaughter"}) do
		ok(readFile("data/scripts/chaos/" .. file):find('ChaosUnlocks.refusal(player, "' .. key .. '")', 1, true), file .. " asks for the act")
	end
	for file, key in pairs({["infinitytower_run.lua"] = "tower", ["slaughter.lua"] = "slaughter", ["rift.lua"] = "rifts"}) do
		ok(readFile("data/scripts/chaos/" .. file):find('ChaosUnlocks.tried, player, "' .. key .. '"', 1, true), file .. " tells the mission")
	end
	ok(readFile("data/scripts/chaos/descent.lua"):find('ChaosUnlocks.tried, Player(pid), "descent"', 1, true), "the Descent tells the mission")
end

print("unlocks_test: OK")
