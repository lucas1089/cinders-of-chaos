-- Run from the server/ folder: luajit tests/bounty_zones_test.lua (and lua5.3; CI runs both)
-- O1254: a contract whose monster lives only in acts the character has not opened. The board stays the same for everyone; that character sees,
-- before taking it, the contract that takes its place, free: no reroll spent, the same one however often it is given up and taken again, never a
-- monster of a closed act. Rules on a year of boards for every state of the Confins, then bounty.lua on a mocked engine.
setmetatable(_G, {__index = function(_, k)
	if type(k) == "string" and k:match("^[A-Z][A-Z0-9_]*$") then return 0 end
	return nil
end})
loadstring = loadstring or load
local checks = 0
local function yes(v, what) checks = checks + 1 if not v then error(what, 2) end end
local function eq(a, b, what) checks = checks + 1 if a ~= b then error((what or "") .. ": expected " .. tostring(b) .. ", got " .. tostring(a), 2) end end

local events, queries, ROWS = {}, {}, {}
local function maker(kind) return function(name) local o = {} events[name or kind] = o return setmetatable(o, {__index = function() return function() return true end end}) end end
EventCallback = setmetatable({}, {__index = function(_, k) if k == "register" then return function() end end end})
CreatureEvent, GlobalEvent, TalkAction, MoveEvent, Action = maker("c"), maker("g"), maker("t"), maker("m"), maker("a")
db = {query = function(q) queries[#queries + 1] = q return true end, asyncQuery = function(q) queries[#queries + 1] = q return true end,
	escapeString = function(v) return "'" .. tostring(v) .. "'" end,
	storeQuery = function(q) if q:find("`mc` FROM") and #ROWS > 0 then return {i = 1} end return false end}
result = {free = function() end, next = function(r) r.i = r.i + 1 return ROWS[r.i] ~= nil end,
	getNumber = function(r, c) return ROWS[r.i][c] or 0 end, getString = function(r, c) return ROWS[r.i][c] or "" end,
	getDataInt = function(r, c) return ROWS[r.i][c] or 0 end, getDataString = function(r, c) return ROWS[r.i][c] or "" end}
addEvent = function() return 1 end
MonsterType = function() return {} end
Game = {getMonsterTypes = function() return {} end, getPlayers = function() return {} end, getExperienceStage = function() return 1 end}
json = {encode = function(t) return t end, decode = function(t) return t end}
configKeys = {MAP_NAME = "mapName"}
configManager = {getString = function() return "campaign_world" end}
local realPrint = print
local said = {}
print = function(...) said[#said + 1] = table.concat({...}, " ") end

-- the campaign: each act is one box; every spawn entry of the fixture stands in its act's box
local world = dofile("tests/fixtures/campaign_monster_acts.lua")
local zones, boxOf, xml = {}, {}, {"<spawns>\n"}
for i, a in ipairs(world.acts) do
	boxOf[a.id] = i * 100
	zones[i] = {act = a.id, copies = {{box = {i * 100, 100, i * 100 + 49, 149}}}}
end
for name, acts in pairs(world.monsters) do
	for act, n in pairs(acts) do
		for k = 1, math.min(n, 25) do
			xml[#xml + 1] = string.format('<spawn centerx="%d" centery="120" centerz="7" radius="1"><monster name="%s" x="%d" y="-1" z="7" spawntime="90" /></spawn>\n',
				boxOf[act] + 20, (name:gsub("'", "&apos;")), k % 5 - 2)
		end
	end
end
xml[#xml + 1] = "</spawns>\n"
local realOpen = io.open
io.open = function(path, mode)
	if path ~= "data/world/campaign_world-spawn.xml" then return realOpen(path, mode) end
	return {read = function() return table.concat(xml) end, close = function() end}
end

dofile("data/scripts/chaos/chaos_constants.lua")
ChaosPlace.setData({schema = ChaosPlace.SCHEMA, world = "campaign_world", places = {}}, "campaign_world")
local sent, realSend = {}, Chaos.send
Chaos.send = function(p, _, action, data) sent[action] = data end
Chaos.isMultiClient = function() return false end
dofile("data/scripts/chaos/campaign_core.lua")
ChaosPaceConfig = dofile("data/scripts/chaos/pace_config.lua")
dofile("data/scripts/chaos/bounty.lua")
local B, cfg, K = ChaosBounty, Chaos.bountyConfig, ChaosCampaignCore
-- campaign.lua, after bounty.lua as on the server
local idx = {zones = zones, acts = {}, actById = {}, actBoss = {}, open = true}
for i, a in ipairs(world.acts) do idx.acts[i] = {id = a.id, name = a.id, post = a.post, index = i} idx.actById[a.id] = idx.acts[i] end
local active = true
ChaosCampaign = {idx = idx, active = function() return active end, actMask = function(p) return p.mask end, accountDone = function(p) return p.done end}
events.ChaosBountyStartup.onStartup()
yes(B.acts, "the monsters' acts were read at the startup")
eq(#said, 1, "nothing but the pool's line on the console")

-- a place between two zones is of the nearest one
local at = B.actFinder(zones)
eq(at(120, 120), world.acts[1].id, "inside")
eq(at(160, 120), world.acts[1].id, "nearer to the first")
eq(at(190, 300), world.acts[2].id, "nearer to the second")

-- ---------------------------------------------------------------- a year of boards for each state of the Confins
local posts, firstPost = {}, nil
for i, a in ipairs(world.acts) do if a.post then posts[#posts + 1] = a.id firstPost = firstPost or i end end
eq(#posts, 5, "five chapters")
local function opened(n) -- the first n chapters
	local ok = {}
	for i, a in ipairs(world.acts) do ok[a.id] = i < firstPost + n end
	return function(act) return ok[act] end
end
B.board()
local stats = {}
for n = 0, 5 do
	local isOpen = opened(n)
	local open = B.openPool(B.pool, B.acts, isOpen)
	local lives = {}
	for _, l in ipairs({open.hunt, open.bosses}) do for _, e in ipairs(l) do lives[e.name:lower()] = e end end
	local st = {closed = {0, 0, 0, 0, 0, 0}, lower = {0, 0, 0, 0, 0, 0}, none = 0, kinds = {{}, {}, {}, {}, {}, {}}}
	stats[n] = st
	for d = 0, 364 do
		local board = B.roll(B.day(1800000000 + d * 86400, cfg), cfg, B.pool)
		local swaps, again = B.swaps(board, cfg, open), B.swaps(board, cfg, open)
		local names = {}
		for bi, band in ipairs(board.bands) do
			for _, c in ipairs(band.contracts) do
				local s = swaps[c.key]
				if lives[c.name:lower()] then
					eq(s, nil, "an open contract stays the board's")
				else
					yes(s, "a closed one has another: " .. c.name)
					st.closed[bi] = st.closed[bi] + 1
					if s.none then
						st.none = st.none + 1
					else
						yes(lives[s.name:lower()], "an open monster: " .. s.name)
						yes(not names[s.name:lower()], "no monster twice among the contracts given: " .. s.name)
						names[s.name:lower()] = true
						st.kinds[bi][s.name] = true
						yes(s.key == c.key and s.band == c.band and s.slot == c.slot and s.closed == c.name, "in the same place of the same band")
						yes(s.type == c.type or c.type == "boss" and s.type == "hunt", "the same type, or a hunt for a boss")
						eq(s.tier, s.type == "elite" and c.tier or nil, "the same elite tier")
						yes(s.count >= 1, "a count")
						if s.type == "hunt" then yes(s.count >= 25, "a hunt of a hunt's size: " .. s.count) end
						if s.level < cfg.bands[bi].pick[1] then st.lower[bi] = st.lower[bi] + 1 end
						eq(again[c.key].name .. again[c.key].count, s.name .. s.count, "the same one every time it is asked")
					end
				end
			end
		end
	end
	eq(st.none, 0, "every closed contract finds another (" .. n .. " chapters open)")
end
for bi = 1, 6 do eq(stats[5].closed[bi], 0, "all five chapters open: the board as it is") end
for bi = 1, 3 do eq(stats[0].closed[bi], 0, "below level 300 nothing is closed") end
yes(stats[0].closed[6] > 1000, "level 800 without the Confins: most of the board was closed")

-- the order when nothing fits: the same type of a lower band, a hunt for a boss, none at all
local mon = function(name, level) return {name = name, level = level, spawns = 30, exp = 100, health = 100, look = 1} end
local boss = {key = "6-4", band = 6, slot = 4, type = "boss", name = "Far Boss", level = 900, count = 1}
local hunt = {key = "6-1", band = 6, slot = 1, type = "hunt", name = "Far Beast", level = 900, count = 100}
local elite = {key = "6-3", band = 6, slot = 3, type = "elite", tier = "rare", name = "Far Elite", level = 900, count = 30}
local function pick(c, open) return B.openContract(c, cfg, open, {}, B.rng(5)) end
eq(pick(boss, {hunt = {mon("Beast", 900)}, bosses = {mon("Boss", 900)}}).name, "Boss", "a boss for a boss")
eq(pick(boss, {hunt = {mon("Beast", 900)}, bosses = {mon("Weak Boss", 600)}}).name, "Beast", "a hunt of the band before a weaker boss")
eq(pick(boss, {hunt = {mon("Beast", 900)}, bosses = {}}).type, "hunt", "and it is a hunt")
eq(pick(boss, {hunt = {}, bosses = {mon("Weak Boss", 600)}}).name, "Weak Boss", "then the band below")
eq(pick(hunt, {hunt = {mon("Mid", 450), mon("Low", 30)}, bosses = {}}).name, "Mid", "the nearest band that has one")
eq(pick(hunt, {hunt = {mon("Low", 30)}, bosses = {}}).band, 6, "with the reward of its own band")
eq(pick(elite, {hunt = {mon("Mid", 450)}, bosses = {}}).tier, "rare", "an elite stays one")
eq(pick(hunt, {hunt = {}, bosses = {mon("Boss", 900)}}), nil, "a hunt is never a boss")
local alone = B.swaps({day = 20270101, bands = {{contracts = {hunt}}}}, cfg, {hunt = {}, bosses = {}})
yes(alone["6-1"].none and alone["6-1"].closed == "Far Beast", "nothing open at all: none")

-- ---------------------------------------------------------------- the window, taking, giving up, rerolling
local store, messages, cancel = {}, {}, nil
local function player(level, mask, done, guid)
	store, messages, cancel = {}, {}, nil
	return setmetatable({mask = mask, done = done, getStorageValue = function(_, k) return store[k] or -1 end, setStorageValue = function(_, k, v) store[k] = v end,
		getGuid = function() return guid or 7 end, getId = function() return guid or 7 end, getLevel = function() return level end, getName = function() return "Ivo" end,
		sendTextMessage = function(_, _, t) messages[#messages + 1] = t end, sendCancelMessage = function(_, t) cancel = t end, save = function() return true end},
		{__index = function() return function() return nil end end})
end
local function ask(p, action, key) events.ChaosBountyExtended.onExtendedOpcode(p, ChaosOpcodes.bounty, {action = action, data = {key = key}}) end
Chaos.decode = function(t) return t end
local function band6() for _, b in ipairs(sent.board.bands) do if b.index == 6 then return b.contracts end end end
local realTime, now = os.time, 1800000000
os.time = function(t) if t then return realTime(t) end return now end
local bossMask = 0
for i = 1, firstPost - 1 do bossMask = bossMask + 2 ^ (i - 1) end -- the campaign done: the first chapter is open
local took = 0
for day = 0, 29 do
	now = 1800000000 + day * 86400
	B.players = {}
	local all = {}
	for _, c in ipairs(B.board().bands[6].contracts) do all[c.key] = c.name end
	local p = player(900, 0, false)
	store[cfg.rerollStorage] = 3
	ask(p, "open")
	eq(#band6(), 4, "a full band")
	local shown, first = {}, nil
	for _, c in ipairs(band6()) do
		shown[c.key] = c
		if c.closed then
			first = first or c
			eq(c.closed, all[c.key], "the window names the board's monster")
			yes(c.name ~= c.closed and c.state == "open", "and shows the one in its place before it is taken")
		else
			eq(c.name, all[c.key], "an open one is the board's")
		end
	end
	if first then
		took = took + 1
		eq(#messages, 1, "one line says so")
		ask(p, "open")
		eq(#messages, 1, "once a day")
		-- another character in the same state sees the same; one with every chapter open sees the board
		local q = player(900, 0, false, 8)
		ask(q, "open")
		for _, c in ipairs(band6()) do eq(c.name, shown[c.key].name, "the same for everyone in that state") end
		q = player(900, 2 ^ #world.acts - 1, true, 9)
		ask(q, "open")
		for _, c in ipairs(band6()) do eq(c.name, all[c.key], "every chapter open: the board") eq(c.closed, nil, "no mark") end
		p = player(900, 0, false)
		store[cfg.rerollStorage] = 3
		B.players = {}
		for try = 1, 5 do
			queries = {}
			ask(p, "accept", first.key)
			local e = B.players[7].entries[first.key]
			eq(e.monster, first.name, "what was shown is what is taken, try " .. try)
			eq(e.required, first.count, "with its count")
			local insert
			for _, s in ipairs(queries) do if s:find("^INSERT") then insert = s end end
			yes(insert:find("'" .. first.name .. "'", 1, true) and insert:find("`monster` = VALUES", 1, true), "and saved")
			yes(B.anyReroll, "its kills count, though it is not on the board")
			if try < 5 then ask(p, "abandon", first.key) end
		end
		eq(store[cfg.rerollStorage], 3, "no reroll is spent")
		-- the next login: the row is the same contract
		local e = B.players[7].entries[first.key]
		ROWS[1] = {contract = first.key, monster = e.monster, progress = 4, required = e.required, status = 0, mc = 0}
		B.players = {}
		ask(p, "open")
		for _, c in ipairs(band6()) do if c.key == first.key then
			eq(c.name, first.name, "the same after a login") eq(c.type, first.type, "and the same type") eq(c.progress, 4, "with its kills") eq(c.reward.gold, first.reward.gold, "and its reward")
		end end
		ROWS = {}
		-- a bought reroll never leads into a closed zone
		ask(p, "reroll", first.key)
		local r = B.players[7].entries[first.key]
		eq(store[cfg.rerollStorage], 2, "a bought reroll is spent")
		yes(r.monster ~= first.name, "on another monster")
		local acts, ok = B.acts[r.monster:lower()], false
		for a in pairs(acts) do ok = ok or opened(0)(a) end
		yes(ok, "of an open act: " .. r.monster)
	end
	-- the first chapter opens (the last boss of the campaign): less is closed
	local q = player(900, bossMask, false, 10)
	ask(q, "open")
	for _, c in ipairs(band6()) do
		local a, ok = B.acts[c.name:lower()], false
		for act in pairs(a) do ok = ok or opened(1)(act) end
		yes(ok, "with the first chapter open: " .. c.name)
	end
end
yes(took >= 25, "most days had a closed contract at level 900: " .. took)

-- what cannot be known changes nothing
local p = player(900, 0, false)
B.players = {}
active = false
ask(p, "open")
for _, c in ipairs(band6()) do eq(c.closed, nil, "no campaign: the board as it is") end
active = true
ChaosCampaign.accountDone = function() error("database") end
B.players = {}
ask(p, "open")
for _, c in ipairs(band6()) do eq(c.closed, nil, "an error reading the character: the board as it is") end
yes(table.concat(said, "\n"):find("were not read", 1, true), "and the console says so")

print = realPrint
if arg and arg[1] == "stats" then
	for n = 0, 5 do
		for bi = 4, 6 do
			local k = 0
			for _ in pairs(stats[n].kinds[bi]) do k = k + 1 end
			print(string.format("%d chapters open, band %s: %.0f%% of a year's contracts closed; %.0f%% of those from a lower band; %d monsters given", n, B.bandLabel(cfg.bands[bi]),
				stats[n].closed[bi] / 14.6, stats[n].closed[bi] > 0 and 100 * stats[n].lower[bi] / stats[n].closed[bi] or 0, k))
		end
	end
end
print("bounty_zones_test: " .. checks .. " checks OK")
