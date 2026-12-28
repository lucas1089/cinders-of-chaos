-- Run from the server/ folder: luajit tests/campaign_engine_test.lua (or lua5.3; CI runs both)
-- Campaign gates, copies and waypoints (O965), the engine file campaign.lua on a mocked engine: inert with no data file
-- and with a data file of another map (no event on a player, no item touched, no answer on the opcode); then a
-- synthetic campaign for the running map: startup takes over the gate portal, the hole landing and the room portals and
-- places the waypoint stone; room portal to the least full copy with room, the party's copy first, every copy full;
-- the gate portal sealed and open; a sealed hole arrival goes back up beside the hole; the waypoint stone opens the
-- window; "go" refused away from a stone, in a fight, to a closed zone, then done; the watch unlocks a waypoint; a boss
-- death marks the damage map and the party in the boss room, the last boss the finished flag and the account skip;
-- /campanha for staff only. Owner 2026-12-15: the level band once a zone and a session below it, the band lines of the
-- tracker row and the Journal page; owner 2026-12-18: the names inside a step's sentence.

local n = 0
setmetatable(_G, {__index = function(t, k)
	if type(k) == "string" and k:match("^[A-Z_0-9]+$") then n = n + 1; rawset(t, k, n); return n end
end})
dofile("data/scripts/chaos/chaos_constants.lua")

local failures, count = 0, 0
local function check(cond, label)
	count = count + 1
	if not cond then
		failures = failures + 1
		print("FAIL " .. label)
	end
end
local function eq(a, b, label)
	check(a == b, label .. ": " .. tostring(a) .. " ~= " .. tostring(b))
end

-- ---------------------------------------------------------------- the mocked engine
local registry, globals, talks, callbacks, steps = {}, {}, {}, {}, {}
function CreatureEvent(name)
	local o = {}
	function o:type() end
	function o:register() registry[name] = o end
	return o
end
function GlobalEvent(name)
	local o = {}
	function o:type() end
	function o:interval() end
	function o:register() globals[name] = o end
	return o
end
function MoveEvent()
	local o = {aids = {}}
	function o:type() end
	function o:aid(...) for _, a in ipairs({...}) do self.aids[#self.aids + 1] = a end end
	function o:register() steps[#steps + 1] = o end
	return o
end
function TalkAction(words)
	local o = {}
	function o:separator() end
	function o:register() talks[words] = o end
	return o
end
EventCallback = setmetatable({}, {__index = function(t, k)
	if k == "register" then
		return function() end
	end
end, __newindex = function(_, k, v) callbacks[k] = v end})

local MAP = "forgotten"
configKeys = {MAP_NAME = "MAP_NAME"}
configManager = {getString = function() return MAP end}

local sent = {}
json = {encode = function(t) return t end, decode = function(s) return s end}
Chaos.decode = function(buffer) return buffer end
Chaos.send = function(player, opcode, action, data)
	sent[#sent + 1] = {player = player, opcode = opcode, action = action, data = data}
	return true
end
local selects, accountRows = {}, {}
Chaos.select = function(query)
	selects[#selects + 1] = query
	local acc = tonumber(query:match("`account_id` = (%d+)"))
	return accountRows[acc] or {}
end
local fighting = {}
Chaos.inCombat = function(p) return fighting[p] == true end
Chaos.limited = function() return false end

local function key(x, y, z) return x .. "," .. y .. "," .. z end
local effects = {}
Position = function(x, y, z)
	local p = {x = x, y = y, z = z}
	function p:sendMagicEffect(e) effects[#effects + 1] = {x = self.x, y = self.y, z = self.z, e = e} end
	return p
end

-- tiles: key -> {ground, items, flags, house}
local tiles = {}
local function mkItem(id, aid)
	local it = {id = id, aid = aid or 0}
	function it:getId() return self.id end
	function it:getActionId() return self.aid end
	function it:setActionId(a) self.aid = a end
	function it:setAttribute(k, v) self.attr = self.attr or {}; self.attr[k] = v end
	return it
end
local function mkTeleport(x, y, z, dest)
	local it = mkItem(1387)
	it.dest = dest
	function it:isTeleport() return true end
	function it:setDestination(p) self.dest = {x = p.x, y = p.y, z = p.z} end
	local t = tiles[key(x, y, z)]
	t.items[#t.items + 1] = it
	return it
end
local function floor(x1, y1, x2, y2, z)
	for x = x1, x2 do
		for y = y1, y2 do
			tiles[key(x, y, z)] = {ground = mkItem(351), items = {}, flags = {}}
		end
	end
end
Tile = function(p)
	local t = tiles[key(p.x, p.y, p.z)]
	if not t then
		return nil
	end
	return {
		getGround = function() return t.ground end,
		getItems = function() return t.items end,
		getItemByType = function() return nil end,
		hasFlag = function(_, f) return t.flags[f] == true end,
		getHouse = function() return t.house end,
	}
end
local created = {}
Game = {}
Game.createItem = function(id, cnt, p)
	local t = tiles[key(p.x, p.y, p.z)]
	local it = mkItem(id)
	t.items[#t.items + 1] = it
	created[#created + 1] = {id = id, x = p.x, y = p.y, z = p.z, item = it}
	return it
end

local creatures, players, nextId = {}, {}, 1000
Game.getPlayers = function() return players end
Game.getSpectators = function(...) return Game_getSpectators(...) end
local function mkPlayer(name, account, pos, group)
	nextId = nextId + 1
	local p = {id = nextId, guid = nextId, name = name, account = account, pos = Position(pos.x, pos.y, pos.z), msgs = {},
		storage = {}, events = {}, group = group or 1, ext = {}}
	function p:sendExtendedOpcode(op, msg) self.ext[#self.ext + 1] = {op = op, msg = msg} end
	function p:getId() return self.id end
	function p:getGuid() return self.guid end
	function p:getName() return self.name end
	function p:getAccountId() return self.account end
	function p:getPlayer() return self end
	function p:isPlayer() return true end
	function p:isMonster() return false end
	function p:getMaster() return nil end
	function p:getPosition() return self.pos end
	function p:getStorageValue(k) return self.storage[k] or -1 end
	function p:setStorageValue(k, v) self.storage[k] = v end
	function p:sendTextMessage(_, text) self.msgs[#self.msgs + 1] = text end
	function p:registerEvent(e) self.events[e] = true end
	function p:getParty() return self.party end
	function p:getGroup() local g = self.group return {getId = function() return g end} end
	function p:teleportTo(q) self.pos = Position(q.x, q.y, q.z) end
	p.bank = 0
	function p:getBankBalance() return self.bank end
	function p:setBankBalance(v) self.bank = v end
	creatures[p.id] = p
	players[#players + 1] = p
	return p
end
local function mkParty(leader, members)
	local party = {}
	function party:getLeader() return leader end
	function party:getMembers() return members end
	leader.party = party
	for _, m in ipairs(members) do m.party = party end
	return party
end
Creature = function(id) return creatures[id] end
local function last(p) return p.msgs[#p.msgs] or "" end

-- the city NPCs (phase 2): timers, spectators and the NPC placer
local timers, npcsMade = {}, {}
addEvent = function(fn, ms) timers[#timers + 1] = {fn = fn, ms = ms} end
local standingNpcs = {} -- {name, pos}
local function mkNpc(name, p)
	local o = {name = name, pos = p}
	function o:isNpc() return true end
	function o:getName() return self.name end
	function o:getPosition() return self.pos end
	function o:teleportTo(to) self.pos = {x = to.x, y = to.y, z = to.z}; return true end
	function o:setMasterPos(to) self.master = {x = to.x, y = to.y, z = to.z}; return true end
	return o
end
Game_getSpectators = function(pos, _a, _b, rx, rx2, ry, ry2)
	local out = {}
	for _, c in ipairs(standingNpcs) do
		if c.pos.z == pos.z and math.abs(c.pos.x - pos.x) <= rx and math.abs(c.pos.y - pos.y) <= ry then
			out[#out + 1] = c
		end
	end
	return out
end
ChaosNpcPlace = {create = function(name, p)
	local o = mkNpc(name, {x = p.x, y = p.y, z = p.z})
	npcsMade[#npcsMade + 1] = o
	standingNpcs[#standingNpcs + 1] = o
	return o
end}

-- ---------------------------------------------------------------- the engine file, inert: no data file
dofile("data/scripts/chaos/campaign.lua")
local X = ChaosCampaign
local cfg = X.config
local ST = cfg.storage
local questsOn = cfg.quests.enabled
cfg.quests.enabled = false -- the boss kill sets the act bit (phase 1); the act quests are looked at at the end
check(cfg.sealed == false, "O974: every act open by default (owner 2026-12-11)")
cfg.sealed = true -- the gates of an older world, sealed as in O965 (the open default is checked at the end)
eq(cfg.opcode, 131, "the campaign opcode")
eq(ChaosOpcodes.campaign, 131, "ChaosOpcodes.campaign")
eq(ST.base, Chaos.storage.campaign, "the storage block of chaos_constants.lua")
check(not X.active(), "no data file: inert")
check(globals.ChaosCampaignStartup and globals.ChaosCampaignWatch and registry.ChaosCampaignBossDeath and talks["/campanha"]
	and #steps == 1, "every event registered")
local aids = {}
for _, a in ipairs(steps[1].aids) do aids[a] = true end
check(aids[47130] and aids[47131] and aids[47110] and aids[47129] and not aids[47109] and not aids[47132],
	"the step event: room portal, waypoint stone and the gate block")
local idle = mkPlayer("Idle", 1, {x = 1, y = 1, z = 7})
registry.ChaosCampaignLogin.onLogin(idle)
check(next(idle.events) == nil, "inert: no event on a login")
registry.ChaosCampaignExtended.onExtendedOpcode(idle, 131, {action = "go", data = {z = "z1"}})
eq(#sent, 0, "inert: no answer on the opcode")
globals.ChaosCampaignStartup.onStartup()
eq(#created, 0, "inert: startup touches no item")

-- ---------------------------------------------------------------- a campaign for the running map
local function lua(v, ind)
	ind = ind or ""
	if type(v) == "table" then
		local parts, inner = {}, ind .. "\t"
		local keys = {}
		for k in pairs(v) do keys[#keys + 1] = k end
		table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
		for _, k in ipairs(keys) do
			local kk = type(k) == "number" and ("[" .. k .. "]") or ("[" .. string.format("%q", k) .. "]")
			parts[#parts + 1] = inner .. kk .. " = " .. lua(v[k], inner) .. ",\n"
		end
		return "{\n" .. table.concat(parts) .. ind .. "}"
	elseif type(v) == "string" then
		return string.format("%q", v)
	end
	return tostring(v)
end
local DATA = {
	schema = "chaos-campaign/1", world = MAP, name = "Test Realm",
	acts = {{id = "a1", name = "Act One", zones = {"z1"}}, {id = "a2", name = "Act Two", zones = {"z2"}},
		{id = "a3", name = "Chapter One", zones = {"z4"}, post = true}},
	zones = {
		{id = "z1", name = "Ash Fields", act = "a1", level = {8, 20}, start = {100, 100, 7},
			boss = {name = "The Rot King", room = {104, 104, 110, 110, 7}, at = {107, 107, 7}},
			copies = {{copy = 0, area = "z1", box = {90, 90, 110, 110}, start = {100, 100, 7}, cap = 50}}},
		{id = "z2", name = "Varn", act = "a2", level = {20, 40}, start = {210, 210, 7},
			boss = {name = "Grael", room = {205, 205, 215, 215, 7}, at = {212, 212, 7}},
			copies = {{copy = 0, area = "z2", box = {200, 200, 220, 220}, start = {210, 210, 7}, cap = 2},
				{copy = 1, area = "z2#1", dx = 100, box = {300, 200, 320, 220}, start = {310, 210, 7}, cap = 2}}},
		{id = "z3", name = "Cinder Road", act = "a1", level = {12, 20}, start = {410, 410, 7},
			copies = {{copy = 0, area = "z3", box = {400, 400, 420, 420}, start = {410, 410, 7}, cap = 50}}},
		-- O1052: a post-campaign act after the last act, sealed by the last act's boss
		{id = "z4", name = "Broken Coast", act = "a3", level = {400, 450}, start = {610, 610, 7},
			boss = {name = "Vharzul the Verdant Eye", room = {612, 612, 618, 618, 7}, at = {615, 615, 7}},
			copies = {{copy = 0, area = "z4", box = {600, 600, 620, 620}, start = {610, 610, 7}, cap = 50}}},
	},
	gates = {
		{id = "g1", aid = 47110, kind = "portal", at = {95, 95, 7}, to = {210, 210, 7}, boss = "The Rot King",
			from_act = "a1", to_act = "a2", zone = "z2"},
		{id = "g2", aid = 47111, kind = "hole", at = {96, 96, 7}, to = {96, 96, 8}, boss = "The Rot King",
			from_act = "a1", to_act = "a2", zone = "z2"},
		{id = "g3", aid = 47112, kind = "passage", at = {104, 100, 7}, from = {104, 101, 7}, to = {104, 99, 7},
			boss = "The Rot King", from_act = "a1", to_act = "a2", zone = "z2"},
	},
	entries = {{id = "a1_to_a2", act = "a2", from_act = "a1", at = {104, 98, 7}, sign = {106, 101, 7}, sign_id = 1438,
		text = "Act Two: nível 20-40"}},
	cities = {{id = "hold", name = "Hold", act = "a1", temple = {50, 50, 7}, serves = {"a1", "a2"},
		tp_portals = {{at = {52, 52, 7}, target = "z1", kind = "zone"}, {at = {53, 52, 7}, target = "z2", kind = "zone"},
			{at = {54, 52, 7}, target = "elsewhere", kind = "zone"}}}},
	npcs = {{kind = "gambler", npc = "Mordecai Ashwager", at = {56, 50, 7}, city = "hold"},
		{kind = "loot_buyer", npc = "Loot Buyer", at = {44, 50, 7}, city = "hold"},
		{kind = "wandering_paths", npc = "Pathwarden", name = "Guia das Sendas", at = {50, 56, 7}, city = "hold"},
		{kind = "quest", npc = "Warden Ysolde", at = {50, 44, 7}, city = "hold"},
		{kind = "bogus", npc = "Someone", at = {58, 58, 7}, city = "hold"},
		{kind = "gambler", npc = "Bad<Name>", at = {58, 56, 7}, city = "hold"}},
	-- O1030: the stalls of the market: one keeper its own system places, one the campaign places (same spot as npcs)
	shops = {{npc = "Keeper of Trials", city = "hold", town = 1, trade = "arms", stall = "stall_keeper_of_trials",
		at = {58, 42, 7}, talk = {{58, 44, 7}}, sign = {57, 45, 7}, sign_id = 5348, text = "Salão das Provações\nHall of Trials"},
		{npc = "Mordecai Ashwager", city = "hold", town = 1, trade = "tavern", stall = "stall_mordecai_ashwager", at = {56, 50, 7}},
		{npc = "Cantor Velith", city = "hold", town = 1, trade = "lore", stall = "stall_cantor_velith", at = {54, 42, 7}}},
}
floor(40, 40, 60, 60, 7)
floor(90, 90, 110, 110, 7)
floor(95, 95, 97, 97, 8)
floor(200, 200, 220, 220, 7)
floor(300, 200, 320, 220, 7)
local gatePortal = mkTeleport(95, 95, 7, {x = 210, y = 210, z = 7})
tiles[key(96, 96, 7)].flags[TILESTATE_FLOORCHANGE] = true -- the hole
tiles[key(95, 96, 7)].flags[TILESTATE_BLOCKSOLID] = true -- a wall beside it
local roomA = mkTeleport(52, 52, 7, {x = 100, y = 100, z = 7})
local roomB = mkTeleport(53, 52, 7, {x = 210, y = 210, z = 7})
tiles[key(48, 48, 7)].items[1] = mkItem(1650) -- a statue on the first stone spot
local gateSign = mkItem(1438)       -- O974: the sign at the entry of act 2
tiles[key(106, 101, 7)].items[1] = gateSign
local stallSign = mkItem(5348)      -- O1030: the sign at the door of a stall
tiles[key(57, 45, 7)].items[1] = stallSign

local file = os.tmpname()
local fh = assert(io.open(file, "w"))
fh:write("return " .. lua(DATA) .. "\n")
fh:close()
cfg.dataFile = file

MAP = "another_map"
globals.ChaosCampaignStartup.onStartup()
check(not X.active(), "a data file of another map: inert")
eq(#created, 0, "another map: no item touched")
MAP = "forgotten"
globals.ChaosCampaignStartup.onStartup()
check(X.active(), "the data file of the running map: active")
eq(gatePortal.aid, 47110, "the gate portal gets its action id")
check(gatePortal.dest.x == 0 and gatePortal.dest.y == 0 and gatePortal.dest.z == 0, "the gate portal loses its destination")
eq(tiles[key(96, 96, 8)].ground.aid, 47111, "the hole landing tile gets the gate's action id")
eq(tiles[key(104, 100, 7)].ground.aid, 47112, "the passage tile gets the gate's action id")
local signText = gateSign.attr and gateSign.attr[ITEM_ATTRIBUTE_TEXT or "text"]
check(signText == "Act Two: nível 20-40", "the act entry sign carries its level band (O974)")
eq(roomA.aid, 47130, "a room portal gets action id 47130")
check(roomA.dest.x == 0 and roomB.dest.x == 0, "the room portals lose their destination")
check(X.portals[key(52, 52, 7)] and X.portals[key(52, 52, 7)].id == "z1" and X.portals[key(53, 52, 7)].id == "z2",
	"each room portal names its zone")
eq(#created, 1, "one waypoint stone")
local stone = created[1]
check(stone.id == 1387 and stone.item.aid == 47131 and not (stone.x == 48 and stone.y == 48), "the stone: forcefield, aid 47131, on a free tile")
check(math.max(math.abs(stone.x - 50), math.abs(stone.y - 50)) == 2, "the stone stands 2 tiles from the temple")
-- O1197: every teleport of the map says where it leads
do
	local at = {}
	for _, l in ipairs(X.placeLabels()) do
		at[key(l.pos.x, l.pos.y, l.pos.z)] = l
	end
	check(at[key(stone.x, stone.y, 7)] and at[key(stone.x, stone.y, 7)].pt == "Pedra de viagem: ir para as caçadas", "a text over the waypoint stone")
	check(at[key(52, 52, 7)] and at[key(52, 52, 7)].pt == X.portals[key(52, 52, 7)].name, "a room portal names its zone")
end
globals.ChaosCampaignStartup.onStartup()
eq(#created, 1, "a second startup reuses the stone")
-- the city NPCs: one timer a startup with NPCs (the first startup of another map set none), our own NPCs of the known
-- kinds, the Guia das Sendas left to wandering_paths.lua, a name standing near (the per-temple placement) moved (O991)
eq(#timers, 2, "a timer for the city NPCs on each active startup")
eq(timers[1].ms, cfg.npcs.delayMs, "after the per-temple placements")
eq(#X.idx.npcs, 3, "the plan: three NPCs of known kinds with a file name")
local lb = mkNpc("Loot Buyer", {x = 47, y = 51, z = 7})
standingNpcs[#standingNpcs + 1] = lb
local kt = mkNpc("Keeper of Trials", {x = 52, y = 49, z = 7}) -- trials.lua put it by the temple (an older world)
standingNpcs[#standingNpcs + 1] = kt
timers[1].fn()
local made = {}
for _, o in ipairs(npcsMade) do made[#made + 1] = o.name .. "@" .. o.pos.x .. "," .. o.pos.y end
eq(table.concat(made, " "), "Mordecai Ashwager@56,50 Warden Ysolde@50,44 Cantor Velith@54,42", "the city NPCs placed on their spots, the stall NPC no placer put down too")
timers[2].fn()
eq(#npcsMade, 3, "a second run places none again (they stand there)")
-- O991: the temple placer's Loot Buyer stood 3 tiles off its spot: it was moved onto the spot, not doubled
eq(lb.pos.x .. "," .. lb.pos.y, "44,50", "the Loot Buyer of the temple placer moved onto its city spot")
check(lb.master and lb.master.x == 44 and lb.master.y == 50, "its master position is the spot (it walks home there)")
-- O1030: the stalls
eq(#X.idx.shops, 3, "the stall plan")
local st = stallSign.attr and stallSign.attr[ITEM_ATTRIBUTE_TEXT or "text"]
check(st == "Salão das Provações\nHall of Trials", "the stall's sign carries its words in pt-BR and English")
eq(kt.pos.x .. "," .. kt.pos.y, "58,42", "the Keeper of Trials its own system placed went behind its stall's counter")
check(kt.master and kt.master.x == 58, "its master position is the stall")
eq(#npcsMade, 3, "a stall NPC of its own system is moved, never made twice")
eq(npcsMade[3].name .. "@" .. npcsMade[3].pos.x .. "," .. npcsMade[3].pos.y, "Cantor Velith@54,42",
	"Cantor Velith (base town 11, no city of the world) stands in his stall")
local sp = X.shopSpot("keeper of trials", Position(50, 50, 7))
check(sp and sp.x == 58 and sp.y == 42 and sp.z == 7, "shopSpot: the stall by the temple")
local sp2 = X.shopSpot("Keeper of Trials", nil, 1)
check(sp2 and sp2.x == 58, "shopSpot: the stall by the town id")
local sp3 = X.shopSpot("Keeper of Trials", Position(1, 1, 7))
check(sp3 and sp3.x == 58 and sp3.y == 42, "shopSpot: an NPC asked for another town stands in its one stall (the world's map)")
check(X.shopSpot("Loot Buyer", Position(50, 50, 7)) == nil, "shopSpot: no stall for an NPC with none")

local step = steps[1].onStepIn
local function stepOn(p, pos, from, aid)
	local t = tiles[key(pos.x, pos.y, pos.z)]
	local item
	for _, it in ipairs(t.items) do if it.aid == aid then item = it end end
	item = item or (t.ground.aid == aid and t.ground) or mkItem(0, aid)
	p.pos = Position(pos.x, pos.y, pos.z)
	return step(p, item, Position(pos.x, pos.y, pos.z), Position(from.x, from.y, from.z))
end

-- ---------------------------------------------------------------- room portals and copies
local A = mkPlayer("Aster", 10, {x = 52, y = 53, z = 7})
registry.ChaosCampaignLogin.onLogin(A)
check(A.events.ChaosCampaignExtended and A.events.ChaosCampaignLogout, "active: the login registers the opcode and logout")
stepOn(A, {x = 52, y = 52, z = 7}, {x = 52, y = 53, z = 7}, 47130)
check(A.pos.x == 100 and A.pos.y == 100, "act 1 is open: to the zone's start")
check(last(A):find("Ash Fields", 1, true) ~= nil, "the travel line names the zone: " .. last(A))
local function bit(p, off) return math.max(0, p.storage[ST.base + off] or 0) end
check(bit(A, ST.waypoints) >= 1, "the travel unlocks the waypoint")
A.pos = Position(52, 53, 7)
stepOn(A, {x = 53, y = 52, z = 7}, {x = 52, y = 53, z = 7}, 47130)
check(A.pos.x == 52 and A.pos.y == 53, "act 2 sealed: back where the player came from")
check(last(A):find("The Rot King", 1, true) ~= nil, "the refusal names the boss: " .. last(A))
local stray = mkPlayer("Stray", 11, {x = 54, y = 53, z = 7})
tiles[key(54, 52, 7)].items[1] = mkItem(1387, 47130)
stepOn(stray, {x = 54, y = 52, z = 7}, {x = 54, y = 53, z = 7}, 47130)
check(stray.pos.x == 54 and stray.pos.y == 53, "a room portal of no zone sends back")

local actBit = ST.base + ST.acts
local B1 = mkPlayer("Brann", 20, {x = 53, y = 53, z = 7})
local B2 = mkPlayer("Bree", 21, {x = 53, y = 53, z = 7})
local B3 = mkPlayer("Bode", 22, {x = 53, y = 53, z = 7})
local B4 = mkPlayer("Bex", 23, {x = 53, y = 53, z = 7})
local B5 = mkPlayer("Bly", 24, {x = 53, y = 53, z = 7})
for _, p in ipairs({B1, B2, B3, B4, B5}) do p.storage[actBit] = 1 end
stepOn(B1, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
eq(B1.pos.x, 210, "act 1 done: the first copy")
stepOn(B2, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
eq(B2.pos.x, 210, "the first instance while it has room (the second is closed)")
mkParty(B1, {B3})
stepOn(B3, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
eq(B3.pos.x, 310, "the leader's instance full: the next instance opens")
check(ChaosCampaign.inst.a2 and ChaosCampaign.inst.a2.open[1], "the second instance is open")
stepOn(B4, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
eq(B4.pos.x, 310, "copy 1 full (cap 2): copy 2")
stepOn(B5, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
check(B5.pos.x == 53 and B5.pos.y == 53, "every copy full: back")
check(last(B5):find("full", 1, true) ~= nil, "the full line: " .. last(B5))

-- ---------------------------------------------------------------- gates
local G = mkPlayer("Gale", 30, {x = 94, y = 95, z = 7})
stepOn(G, {x = 95, y = 95, z = 7}, {x = 94, y = 95, z = 7}, 47110)
check(G.pos.x == 94 and G.pos.y == 95, "the sealed gate portal sends back")
check(last(G):find("The Rot King", 1, true) ~= nil, "the sealed gate names the boss")
G.storage[actBit] = 1
stepOn(G, {x = 95, y = 95, z = 7}, {x = 94, y = 95, z = 7}, 47110)
check(G.pos.x == 210 and G.pos.y == 210, "the open gate portal: through")
local H = mkPlayer("Hollis", 31, {x = 97, y = 96, z = 7})
stepOn(H, {x = 96, y = 96, z = 8}, {x = 96, y = 96, z = 7}, 47111)
check(H.pos.z == 7 and math.max(math.abs(H.pos.x - 96), math.abs(H.pos.y - 96)) == 1, "a sealed hole: back up beside it")
check(not (H.pos.x == 95 and H.pos.y == 96), "not onto the wall")
check(not (H.pos.x == 96 and H.pos.y == 96), "not onto the hole")
H.pos = Position(97, 96, 8)
stepOn(H, {x = 96, y = 96, z = 8}, {x = 97, y = 96, z = 8}, 47111)
eq(H.pos.z, 8, "a walk over the landing tile is no arrival")
H.storage[actBit] = 1
stepOn(H, {x = 96, y = 96, z = 8}, {x = 96, y = 96, z = 7}, 47111)
check(H.pos.z == 8 and H.pos.x == 96, "an open hole: the player stays below")

-- ---------------------------------------------------------------- the waypoint window and go
local W = mkPlayer("Wren", 40, {x = 30, y = 30, z = 7})
W.storage[ST.base + ST.waypoints] = 1 -- z1 unlocked (bit 0)
sent = {}
stepOn(W, {x = stone.x, y = stone.y, z = 7}, {x = stone.x + 1, y = stone.y, z = 7}, 47131)
local list = sent[#sent]
check(list and list.opcode == 131 and list.action == "list", "the stone opens the window")
check(list and list.data.city == "Hold" and #list.data.rows == 1 and list.data.rows[1].z == "z1" and list.data.skip == nil,
	"the list: the city and the unlocked zone only")
do -- O1210: the world map comes just before the list
	local map = sent[#sent - 1]
	check(map and map.opcode == 131 and map.action == "map", "the world map before the list")
	eq(#map.data.zones, #X.idx.zones, "every zone of the world on it")
	eq(map.data.here, X.idx.cities[1].id, "the city of the stone: you are here")
	W.getLevel = function() return 8 end
	X.sendList(W, {city = X.idx.cities[1]})
	eq(sent[#sent - 1].data.lv, 8, "the character's level")
	W.getLevel = nil
end
W.pos = Position(30, 30, 7)
registry.ChaosCampaignExtended.onExtendedOpcode(W, 131, {action = "go", data = {z = "z1"}})
check(sent[#sent].action == "msg" and sent[#sent].data.ok == false and W.pos.x == 30, "go away from a stone: refused")
W.pos = Position(stone.x + 1, stone.y, 7)
fighting[W] = true
registry.ChaosCampaignExtended.onExtendedOpcode(W, 131, {action = "go", data = {z = "z1"}})
check(sent[#sent].data.ok == false and sent[#sent].data.text:find("fight", 1, true), "go in a fight: refused")
fighting[W] = nil
registry.ChaosCampaignExtended.onExtendedOpcode(W, 131, {action = "go", data = {z = "z2"}})
check(sent[#sent].data.ok == false and W.pos.x == stone.x + 1, "go to a zone not unlocked: refused")
registry.ChaosCampaignExtended.onExtendedOpcode(W, 131, {action = "go", data = {z = "z1"}})
check(sent[#sent].data.ok == true and W.pos.x == 100 and W.pos.y == 100, "go to an unlocked zone: its start")
check(X.busy[W:getGuid()] == nil, "the busy guard is released")
registry.ChaosCampaignExtended.onExtendedOpcode(W, 77, {action = "go", data = {z = "z1"}})

-- ---------------------------------------------------------------- the watch
local V = mkPlayer("Vale", 50, {x = 211, y = 209, z = 7})
globals.ChaosCampaignWatch.onThink()
check(bit(V, ST.waypoints) == 2, "the watch unlocks the zone of the start area (bit 1)")
check(last(V):find("Varn", 1, true) ~= nil, "the unlock line names the zone")
local before = #V.msgs
globals.ChaosCampaignWatch.onThink()
eq(#V.msgs, before, "a second watch says nothing")
-- walking into a copy (no portal chose it): copy 0 holds B1, B2, G and V (over its cap 2), copy 1 B3 and B4
do
	local think = globals.ChaosCampaignWatch.onThink
	local saved = {}
	for _, p in ipairs(players) do saved[p] = p.pos end
	B4.pos = Position(1, 1, 7)
	X.inst.a2.open[1] = nil -- closed: the walk in must open it
	local walker = mkPlayer("Walker", 51, {x = 1, y = 2, z = 7})
	think()
	walker.pos = Position(218, 217, 7) -- by an opening of the box, 8 tiles off the start area (radius 5)
	think()
	check(walker.pos.x == 318 and walker.pos.y == 217, "on foot into a full copy 0: copy 1 at the same place")
	check(X.inst.a2.open[1], "the walk in opened the closed instance")
	think()
	eq(walker.pos.x, 318, "a second watch in copy 1: no move again")
	V.pos = Position(215, 215, 7)
	think()
	eq(V.pos.x, 215, "a resident walking inside its own full copy stays")
	walker.pos = Position(1, 3, 7) -- copy 1 has room again
	local fighter = mkPlayer("Fighter", 53, {x = 1, y = 4, z = 7})
	think()
	fighting[fighter] = true
	fighter.pos = Position(213, 209, 7)
	think()
	eq(fighter.pos.x, 213, "in a fight: never moved")
	fighting[fighter] = nil
	think()
	eq(fighter.pos.x, 313, "out of the fight: moved on the next watch")
	fighter.pos = Position(1, 7, 7)
	-- a portal's copy is the player's own: a walker arriving after it is the one moved
	B2.pos, V.pos, G.pos = Position(1, 5, 7), Position(1, 6, 7), Position(1, 8, 7) -- copy 0: B1 alone
	local q = mkPlayer("Quill", 54, {x = 53, y = 53, z = 7})
	q.storage[actBit] = 1
	think()
	stepOn(q, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
	eq(q.pos.x, 210, "the portal: copy 0 (one there)")
	B2.pos = Position(211, 211, 7)
	think()
	eq(q.pos.x, 210, "the portal's arrival is not moved by the watch")
	eq(B2.pos.x, 311, "the walker who came after it is")
	-- a teleport the engine refuses: nothing said, the player stays
	B2.pos = Position(1, 5, 7)
	walker.pos = Position(1, 3, 7)
	think()
	local refuse = walker.teleportTo
	walker.teleportTo = function() return false end
	walker.pos = Position(218, 218, 7) -- off the start area; copy 0 holds B1 and Quill (its cap), copy 1 B3
	local said = #walker.msgs
	think()
	check(walker.pos.x == 218 and #walker.msgs == said, "a refused teleport: no move, no travel line")
	walker.teleportTo = refuse
	for _, p in ipairs(players) do
		p.pos = saved[p] or Position(1, 9, 7)
		X.inCopy[p:getGuid()] = nil
	end
	think()
end

-- ---------------------------------------------------------------- instances (phase 2)
do
	local offer
	for i = #sent, 1, -1 do
		if sent[i].player == V and sent[i].action == "inst" then offer = sent[i] break end
	end
	check(offer and offer.data.z == "z2" and #offer.data.rows == 2, "the entrance offers the picker with two open instances")
	check(offer and offer.data.rows[1].here == true, "the picker marks the current instance")
	fighting[V] = true
	registry.ChaosCampaignExtended.onExtendedOpcode(V, 131, {action = "instgo", data = {m = "fewest"}})
	check(sent[#sent].data.ok == false and V.pos.x == 211, "no instance step in a fight")
	fighting[V] = nil
	registry.ChaosCampaignExtended.onExtendedOpcode(V, 131, {action = "instgo", data = {m = "fewest"}})
	check(sent[#sent].data.ok == false and V.pos.x == 211, "every other instance full: refused")
	B4.pos = Position(30, 30, 7)
	registry.ChaosCampaignExtended.onExtendedOpcode(V, 131, {action = "instgo", data = {m = "fewest"}})
	check(sent[#sent].data.ok == true and V.pos.x == 311 and V.pos.y == 209, "fewest players: the same place in the next instance")
	registry.ChaosCampaignExtended.onExtendedOpcode(V, 131, {action = "instgo", data = {c = 1}})
	check(sent[#sent].data.ok == false and V.pos.x == 311, "the current instance: refused")
	local far = mkPlayer("Faro", 51, {x = 30, y = 31, z = 7})
	registry.ChaosCampaignExtended.onExtendedOpcode(far, 131, {action = "inst", data = {}})
	check(sent[#sent].data.ok == false and sent[#sent].action == "msg", "away from an entrance or a stone: no picker")
	-- a closed instance spawns nothing
	X.inst.a2.open[1] = nil
	local imp = {name = "Imp", pos = Position(305, 205, 7), getMaster = function() return nil end,
		getName = function(self) return self.name end, registerEvent = function() end}
	eq(callbacks.onSpawn(imp, imp.pos), false, "no spawn in a closed instance")
	imp.pos = Position(205, 205, 7)
	eq(callbacks.onSpawn(imp, imp.pos), true, "a spawn in an open one")
	X.inst.a2.open[1] = true
end

-- ---------------------------------------------------------------- bosses
local function mkMonster(name, pos)
	nextId = nextId + 1
	local m = {id = nextId, name = name, pos = Position(pos.x, pos.y, pos.z), events = {}, damage = {}}
	function m:getId() return self.id end
	function m:getName() return self.name end
	function m:getPosition() return self.pos end
	function m:getMaster() return nil end
	function m:getPlayer() return nil end
	function m:isMonster() return true end
	function m:registerEvent(e) self.events[e] = true end
	function m:getDamageMap() return self.damage end
	creatures[m.id] = m
	return m
end
local rot = mkMonster("The Rot King", {x = 107, y = 107, z = 7})
callbacks.onSpawn(rot, rot.pos)
check(rot.events.ChaosCampaignBossDeath, "a boss of the campaign gets the death event")
local rat = mkMonster("Rat", {x = 100, y = 100, z = 7})
callbacks.onSpawn(rat, rat.pos)
check(not rat.events.ChaosCampaignBossDeath, "another monster does not")
local K1 = mkPlayer("Kael", 60, {x = 106, y = 106, z = 7})
local K2 = mkPlayer("Kira", 61, {x = 108, y = 108, z = 7})
local K3 = mkPlayer("Kort", 62, {x = 60, y = 60, z = 7})
mkParty(K1, {K2, K3})
rot.damage[K1.id] = {total = 100}
registry.ChaosCampaignBossDeath.onDeath(rot, nil, K1, K1)
eq(K1.storage[actBit], 1, "the damage map's player gets the act")
eq(K2.storage[actBit], 1, "a party member in the boss room gets the act")
check(K3.storage[actBit] == nil, "a party member outside the room does not")
check(K1.storage[ST.base + ST.finished] == nil, "act 1 is not the last act")
local far = mkMonster("The Rot King", {x = 500, y = 500, z = 7})
far.damage[K3.id] = {total = 1}
registry.ChaosCampaignBossDeath.onDeath(far, nil, K3, K3)
check(K3.storage[actBit] == nil, "a boss of that name outside its copies marks nothing")
local grael = mkMonster("Grael", {x = 312, y = 212, z = 7})
grael.damage[K1.id] = {total = 50}
registry.ChaosCampaignBossDeath.onDeath(grael, nil, K1, K1)
eq(K1.storage[actBit], 3, "the last boss (in the second copy) adds act 2")
eq(K1.storage[ST.base + ST.finished], 1, "the last boss marks the campaign finished")
check(X.accounts[60] and X.accounts[60].done, "the account cache knows the skip")

-- ---------------------------------------------------------------- the account skip
for _, p in ipairs({B1, B2, B3, B4, G}) do p.pos = Position(1, 1, 7) end -- out of the copies
local alt = mkPlayer("Kael Alt", 60, {x = stone.x, y = stone.y + 1, z = 7})
sent = {}
X.sendList(alt, {pos = stone}) -- a stone of no city: O1216 opens the first zones of the city's acts by itself
local rows = sent[#sent].data.rows
check(sent[#sent].data.skip == 1 and #rows == 2 and rows[1].s == 1 and rows[2].s == 1, "the account skip: every act start, marked")
registry.ChaosCampaignExtended.onExtendedOpcode(alt, 131, {action = "go", data = {z = "z2"}})
check(sent[#sent].data.ok == true and (alt.pos.x == 210 or alt.pos.x == 310), "the skip: straight to act 2")
X.accounts = {}
local other = mkPlayer("Mira", 70, {x = stone.x, y = stone.y + 1, z = 7})
accountRows[70] = {{d = 1}}
check(X.accountDone(other), "another character of a finished account: by the database")
local nsel = #selects
check(X.accountDone(other) and #selects == nsel, "the answer is cached")
local fresh = mkPlayer("Nox", 80, {x = 1, y = 1, z = 7})
check(not X.accountDone(fresh), "an account without a finished character")

-- ---------------------------------------------------------------- staff
local staff = mkPlayer("Staff", 90, {x = 1, y = 1, z = 7}, 6)
local r = talks["/campanha"].onSay(staff, "/campanha", "")
eq(r, false, "the staff command is handled")
local joined = table.concat(staff.msgs, "\n")
check(joined:find("Varn", 1, true) and joined:find("Ash Fields", 1, true), "the report names every zone: " .. joined)
local plain = mkPlayer("Plain", 91, {x = 1, y = 1, z = 7})
eq(talks["/campanha"].onSay(plain, "/campanha", ""), true, "a player's /campanha is not handled")
eq(#plain.msgs, 0, "and says nothing")


-- ---------------------------------------------------------------- act quests (phase 2)
check(questsOn, "the act quests ship on")
cfg.quests.enabled = true
cfg.quests.kills = 3
X.steps = {}
check(registry.ChaosCampaignKill ~= nil, "the kill event is registered")
local Q1 = mkPlayer("Quill", 100, {x = 1, y = 1, z = 7})
registry.ChaosCampaignLogin.onLogin(Q1)
check(Q1.events.ChaosCampaignKill, "a login registers the kill event")
local all = table.concat(Q1.msgs, "\n")
check(all:find("Chapter 1", 1, true) and all:find("Cinder", 1, true), "the first look names chapter 1 of the Oath: " .. all)
check(last(Q1):find("Warden Ysolde", 1, true) and last(Q1):find("Hold", 1, true), "step 1: speak with the act's quest giver")
eq(bit(Q1, ST.step), 1, "the quest stands on step 1")
Q1.pos = Position(51, 45, 7)
globals.ChaosCampaignWatch.onThink()
eq(bit(Q1, ST.step), 2, "beside the quest giver: step 2")
check(last(Q1):find("Ash Fields", 1, true) and last(Q1):find("0 of 3", 1, true), "step 2: slay in the first zone: " .. last(Q1))
local function killAt(p, x, y)
	return registry.ChaosCampaignKill.onKill(p, mkMonster("Rat", {x = x, y = y, z = 7}))
end
killAt(Q1, 1, 1)
eq(bit(Q1, ST.kills), 0, "a kill outside the zone does not count")
killAt(Q1, 100, 101)
killAt(Q1, 101, 101)
eq(bit(Q1, ST.kills), 2, "kills inside a copy of the zone count")
killAt(Q1, 102, 101)
eq(bit(Q1, ST.step), 3, "the third kill: step 3")
check(last(Q1):find("Cinder Road", 1, true), "step 3: slay in the next zone")
eq(bit(Q1, ST.kills), 0, "the count starts again")
for i = 1, 3 do killAt(Q1, 405 + i, 410) end
eq(bit(Q1, ST.step), 4, "step 4: the act boss")
check(last(Q1):find("defeat the Rot King", 1, true), "step 4 names the boss, its article in lower case: " .. last(Q1))
check(bit(Q1, ST.acts) == 0, "no act bit before the boss")
-- a boss kill before its step: the boss bit, no act
local Q2 = mkPlayer("Quinn", 101, {x = 107, y = 106, z = 7})
local rot2 = mkMonster("The Rot King", {x = 107, y = 107, z = 7})
rot2.damage[Q2.id] = {total = 10}
registry.ChaosCampaignBossDeath.onDeath(rot2, nil, Q2, Q2)
eq(bit(Q2, ST.bosses), 1, "the boss kill sets the boss bit")
eq(bit(Q2, ST.acts), 0, "the act waits for its quest")
check(last(Q2):find("Finish the act", 1, true), "the boss line says the quest is not done: " .. last(Q2))
-- the boss step: the act bit, the next chapter
Q1.pos = Position(106, 106, 7)
local rot3 = mkMonster("The Rot King", {x = 107, y = 107, z = 7})
rot3.damage[Q1.id] = {total = 10}
registry.ChaosCampaignBossDeath.onDeath(rot3, nil, Q1, Q1)
eq(bit(Q1, ST.acts), 1, "the boss step completes the act: its bit")
all = table.concat(Q1.msgs, "\n")
check(all:find("the next act is open", 1, true) and all:find("Chapter 2", 1, true), "act done, chapter 2 opens")
eq(bit(Q1, ST.step), 1, "act 2 starts on step 1")
-- act 2: the giver, the last zone reached, the last boss
Q1.pos = Position(50, 45, 7)
globals.ChaosCampaignWatch.onThink()
eq(bit(Q1, ST.step), 2, "act 2 step 2: reach the last zone")
check(last(Q1):find("Varn", 1, true), "the reach step names the zone")
Q1.pos = Position(310, 210, 7)
globals.ChaosCampaignWatch.onThink()
eq(bit(Q1, ST.step), 3, "the zone's start reached (the waypoint): the boss step")
local grael2 = mkMonster("Grael", {x = 312, y = 212, z = 7})
grael2.damage[Q1.id] = {total = 10}
registry.ChaosCampaignBossDeath.onDeath(grael2, nil, Q1, Q1)
eq(bit(Q1, ST.acts), 3, "the last act done")
eq(Q1.storage[ST.base + ST.finished], 1, "the campaign finished")
local n1 = #Q1.msgs
globals.ChaosCampaignWatch.onThink()
eq(#Q1.msgs, n1, "nothing left to say after the last act")
-- Q2 plays its quest: the boss bit it holds passes the boss step at once
Q2.pos = Position(50, 44, 7)
globals.ChaosCampaignWatch.onThink()
for i = 1, 3 do killAt(Q2, 100 + i, 100) end
for i = 1, 3 do killAt(Q2, 405 + i, 405) end
eq(bit(Q2, ST.acts), 1, "a boss killed before its step completes the act once the steps before it are done")

-- ---------------------------------------------------------------- O1038: levels, rewards, party credit, skip, tracker
do
	ChaosOpcodes.goals = ChaosOpcodes.goals or 99
	local gave = {}
	Chaos.giveOrInbox = function(p, id, n) gave[#gave + 1] = {p = p, id = id, n = n} end
	ItemType = function(id) return {getName = function() return "item " .. id end} end
	local resumed = {}
	ChaosMainQuest = ChaosMainQuest or {}
	local oldResume = ChaosMainQuest.resumeAfterCampaign
	ChaosMainQuest.resumeAfterCampaign = function(p) resumed[#resumed + 1] = p end
	local function leveled(name, acc, pos, lv)
		local p = mkPlayer(name, acc, pos)
		p.level = lv
		function p:getLevel() return self.level end
		return p
	end
	-- Q1 (above) finished both acts: act 1 paid its row, act 2 its row and the final (the campaign's Vael)
	-- a fresh character at level 5: the first kill step (Ash Fields, band 8-20) is held, no zone below: no hunt named
	local L = leveled("Lowe", 110, {x = 50, y = 44, z = 7}, 5)
	registry.ChaosCampaignLogin.onLogin(L)
	globals.ChaosCampaignWatch.onThink()
	eq(bit(L, ST.step), 2, "the talk step is never held")
	check(last(L):find("level 8", 1, true) and last(L):find("Ash Fields", 1, true), "the kill step waits for level 8: " .. last(L))
	for i = 1, 3 do killAt(L, 100 + i, 100) end
	eq(bit(L, ST.step), 2, "held: the kills count, the step waits")
	eq(bit(L, ST.kills), 3, "the kills are kept")
	L.level = 9
	globals.ChaosCampaignWatch.onThink()
	eq(bit(L, ST.step), 3, "the level reached: the step is done at the next look")
	-- step 3 (Cinder Road, 12): held at 9, the hunt of its band named (Ash Fields holds 9)
	check(last(L):find("level 12", 1, true) and last(L):find("Ash Fields", 1, true) and last(L):find("Cinder Road", 1, true),
		"the next step names the hunt of the character's band: " .. last(L))
	local g = X.guideTarget(L)
	check(g and g.n == "Ash Fields", "the wisp points at the hunt of the band")
	L.pos = Position(100, 100, 7)
	check(X.guideTarget(L) == nil, "standing there: nowhere")
	-- O1207: the act boss one floor down: the wisp points at the stairs first, at the boss on its own floor
	do
		local z1 = X.idx.zoneById.z1
		local wasAt, wasLv, wasStep = z1.boss.at, L.level, bit(L, ST.step)
		z1.boss.at = {x = 107, y = 107, z = 8}
		z1.stairs = {{down = {x = 98, y = 98, z = 7}, up = {x = 98, y = 98, z = 8}, room = {95, 95, 110, 110}}}
		L.level = 30
		L.storage[ST.base + ST.step] = 4
		for _, w in ipairs({{"en", "Stairs to the Rot King"}, {"pt-BR", "Escada para "}}) do
			Chaos.setLang(L, w[1])
			L.pos = Position(107, 107, 7)
			local s = X.guideTarget(L)
			check(s and s.pos.x == 98 and s.pos.y == 98 and s.pos.z == 7, w[1] .. ": above the boss the wisp points at the stairs")
			eq(s and s.n:sub(1, #w[2]), w[2], w[1] .. ": the stairs named")
			L.pos = Position(100, 100, 8)
			s = X.guideTarget(L)
			check(s and s.pos.x == 107 and s.pos.z == 8 and not s.n:find(w[2], 1, true), w[1] .. ": on the boss's floor the boss itself")
		end
		Chaos.setLang(L, "en")
		z1.boss.at, z1.stairs, L.level = wasAt, {}, wasLv
		L.storage[ST.base + ST.step] = wasStep
		L.pos = Position(100, 100, 7)
	end
	-- the tracker: a welcome row on the goals opcode with the step's text and the place
	local row
	for i = #sent, 1, -1 do
		if sent[i].player == L and sent[i].action == "welcome" then row = sent[i].data.rows[1] break end
	end
	check(row and row.title:find("level 12", 1, true), "the tracker row of the open step")
	eq(sent[#sent].opcode, ChaosOpcodes.goals, "on the goals opcode")
	local st = X.questState(L)
	check(st and #st.chapters == 2 and st.steps[3].state == "open" and st.steps[1].state == "done" and st.steps[5].state == "todo",
		"the chapter window: two acts, the open step")
	-- owner 2026-12-15: the band line of the step's zone in place of "(level N)", the act's band on the talk step
	eq(st.steps[3].level, 0, "a step with a band line shows no level of its own")
	eq(st.steps[3].hint, "Cinder Road: recommended level 12 to 20", "the page: the step's band line")
	eq(st.steps[1].hint, "Act One: recommended level 8 to 20", "the page: the talk step names the act's band")
	eq(st.steps[4].hint, "Ash Fields: recommended level 8 to 20", "the page: the boss step names its zone's band")
	check(st.noGo == true, "the page: no Go and no Skip")
	eq(row.hint, "Cinder Road: recommended level 12 to 20", "the tracker row: the band line")
	local wel
	for i = #sent, 1, -1 do
		if sent[i].player == L and sent[i].action == "welcome" then wel = sent[i].data break end
	end
	check(wel and wel.noSkip == true, "the tracker row has no skip line")
	-- owner 2026-12-18: the boss's article in lower case inside the sentence, in each language; the giver's pt-BR name
	check(st.steps[4].title:find("defeat the Rot King", 1, true), "English: the boss in a sentence: " .. st.steps[4].title)
	ChaosI18n.bossNames["the rot king"] = "O Rei Podre"
	Chaos.setLang(L, "pt-BR")
	local stp = X.questState(L)
	check(stp.steps[4].title:find("derrote o Rei Podre", 1, true), "pt-BR: the boss's pt-BR name in a sentence: " .. stp.steps[4].title)
	check(stp.steps[1].title:find("fale com a Guardiã Ysolde", 1, true), "pt-BR: the giver's pt-BR name: " .. stp.steps[1].title)
	eq(stp.steps[3].hint, "Cinder Road: nível recomendado 12 a 20", "pt-BR: the band line")
	Chaos.setLang(L, "en")
	ChaosI18n.bossNames["the rot king"] = nil
	check(X.questState(L).steps[1].title:find("speak with Warden Ysolde", 1, true), "English keeps the giver's name")
	-- party credit: a member in range that dealt damage counts, one too far or idle does not, each kill once
	L.level = 20
	globals.ChaosCampaignWatch.onThink()
	local M1 = leveled("Mena", 111, {x = 50, y = 44, z = 7}, 20)
	local M2 = leveled("Moss", 112, {x = 50, y = 44, z = 7}, 20)
	local M3 = leveled("Mute", 113, {x = 50, y = 44, z = 7}, 20)
	for _, p in ipairs({M1, M2, M3}) do
		registry.ChaosCampaignLogin.onLogin(p)
		globals.ChaosCampaignWatch.onThink()
		p.storage[ST.base + ST.step] = 3
	end
	L.pos, M1.pos, M2.pos, M3.pos = Position(405, 410, 7), Position(408, 410, 7), Position(405, 410, 6), Position(409, 409, 7)
	mkParty(L, {M1, M2, M3})
	local before = {bit(L, ST.kills), bit(M1, ST.kills), bit(M2, ST.kills), bit(M3, ST.kills)}
	local mon = mkMonster("Rat", {x = 406, y = 410, z = 7})
	mon.damage[M1.id] = {total = 5}
	mon.damage[M2.id] = {total = 5}
	registry.ChaosCampaignKill.onKill(L, mon)
	registry.ChaosCampaignKill.onKill(M1, mon) -- the most damage event of the same kill
	eq(bit(L, ST.kills), before[1] + 1, "the killer counts once")
	eq(bit(M1, ST.kills), before[2] + 1, "a member in range that dealt damage counts once")
	eq(bit(M2, ST.kills), before[3], "a member on another floor does not")
	eq(bit(M3, ST.kills), before[4], "a member that did nothing (no shared experience) does not")
	L.party, M1.party, M2.party, M3.party = nil, nil, nil, nil
	-- act rewards: Q1 finished both acts with quests on
	local r1, r2 = cfg.quests.rewards[1], cfg.quests.rewards[2]
	local want = X.goldOf(r1) + X.goldOf(r2) + cfg.quests.final.gold
	check(X.goldOf(r1) > 0, "an act row pays gold")
	eq(Q1.bank, want, "Q1: act 1, act 2 and the final gold")
	local n1 = 0
	for _, it in ipairs(gave) do if it.p == Q1 then n1 = n1 + it.n end end
	check(n1 == 0, "Q1 finished before the items mock (the items went through the inbox path)")
	-- a new run: the reward is paid once, the final calls the main quest's Chapter 8
	local R = leveled("Rook", 120, {x = 107, y = 106, z = 7}, 30)
	R.storage[ST.base + ST.step] = 4
	local rk = mkMonster("The Rot King", {x = 107, y = 107, z = 7})
	rk.damage[R.id] = {total = 10}
	R.storage[ST.base + ST.step] = 1
	R.pos = Position(50, 44, 7)
	globals.ChaosCampaignWatch.onThink()
	for i = 1, 3 do killAt(R, 100 + i, 100) end
	for i = 1, 3 do killAt(R, 405 + i, 405) end
	R.pos = Position(106, 106, 7)
	registry.ChaosCampaignBossDeath.onDeath(rk, nil, R, R)
	eq(bit(R, ST.acts), 1, "act 1 done")
	eq(R.bank, X.goldOf(r1), "act 1 paid its gold")
	local items = 0
	for _, it in ipairs(gave) do if it.p == R then items = items + it.n end end
	eq(items, 1, "and its Orb of Awakening")
	registry.ChaosCampaignBossDeath.onDeath(rk, nil, R, R)
	eq(R.bank, X.goldOf(r1), "never twice")
	R.pos = Position(50, 44, 7)
	globals.ChaosCampaignWatch.onThink()
	R.pos = Position(310, 210, 7)
	globals.ChaosCampaignWatch.onThink()
	local gr = mkMonster("Grael", {x = 312, y = 212, z = 7})
	gr.damage[R.id] = {total = 10}
	registry.ChaosCampaignBossDeath.onDeath(gr, nil, R, R)
	eq(bit(R, ST.acts), 3, "the last act done")
	eq(R.bank, X.goldOf(r1) + X.goldOf(r2) + cfg.quests.final.gold, "the last act pays its row and the final")
	check(resumed[#resumed] == R, "the main quest's Chapter 8 is asked to take over")
	-- the account skip: an alt of R's account standing in act 2's zone plays act 2 (act 1 skipped, unpaid)
	local alt2 = leveled("Rook Alt", 120, {x = 210, y = 210, z = 7}, 25)
	registry.ChaosCampaignLogin.onLogin(alt2)
	eq(bit(alt2, ST.acts), 1, "the skip sets the bits of the acts before")
	eq(alt2.bank, 0, "a skipped act pays nothing")
	local stx = X.questState(alt2)
	check(stx.steps[1].state == "done" and stx.chapters[2].done < stx.chapters[2].total, "the quest is on act 2")
	local plainAlt = leveled("Newbie", 121, {x = 210, y = 210, z = 7}, 25)
	registry.ChaosCampaignLogin.onLogin(plainAlt)
	eq(bit(plainAlt, ST.acts), 0, "no skip for an account that did not finish")
	ChaosMainQuest.resumeAfterCampaign = oldResume
	for _, p in ipairs({alt2, plainAlt, R, L, M1, M2, M3}) do p.pos = Position(1, 1, 7) end -- out of the copies
	-- level bands (owner 2026-12-15): below the band of the zone it stands in, a character is told once a zone and a
	-- session, in the ordinary queue and in the chat; nothing is refused
	local function drop(p)
		for i, q in ipairs(players) do
			if q == p then table.remove(players, i) return end
		end
	end
	local function hints(p)
		local out = {}
		for _, e in ipairs(p.ext) do
			if e.op == ChaosOpcodes.notifications and e.msg.action == "levelhint" then out[#out + 1] = e.msg end
		end
		return out
	end
	local function said(p, text)
		local c = 0
		for _, m in ipairs(p.msgs) do
			if m == text then c = c + 1 end
		end
		return c
	end
	local LINE = "Cinder Road: recommended level 12 to 20"
	local B = leveled("Lowly", 130, {x = 410, y = 410, z = 7}, 5)
	registry.ChaosCampaignLogin.onLogin(B)
	globals.ChaosCampaignWatch.onThink()
	local h = hints(B)
	eq(#h, 1, "below the band: told once")
	eq(h[1] and h[1].message, LINE, "the zone and its band")
	check(h[1] and h[1].level == 12, "the band's lo rides along")
	local dangers = 0
	for _, e in ipairs(B.ext) do
		if e.msg.action == "danger" then dangers = dangers + 1 end
	end
	eq(dangers, 0, "informative: never the urgent danger slot")
	eq(said(B, LINE), 1, "the chat line goes too, once")
	check(B.pos.x == 410 and B.pos.y == 410, "nobody is moved: the band never refuses")
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(B), 1, "the same zone again: not told twice")
	B.pos = Position(100, 100, 7)
	B.level = 8
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(B), 1, "at the band's lo (Ash Fields 8-20 at level 8): nothing")
	B.pos = Position(410, 410, 7)
	-- a reconnect in the same session: a new player object of the same character
	drop(B)
	registry.ChaosCampaignLogout.onLogout(B)
	local B2 = leveled("Lowly", 130, {x = 410, y = 410, z = 7}, 5)
	B2.guid = B.guid
	registry.ChaosCampaignLogin.onLogin(B2)
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(B2), 0, "a reconnect in the same session: not told again")
	-- a login long after the logout is a new session
	drop(B2)
	registry.ChaosCampaignLogout.onLogout(B2)
	X.hint[B.guid].leftAt = os.time() - cfg.levelHint.sessionGapSec - 5
	local B3 = leveled("Lowly", 130, {x = 410, y = 410, z = 7}, 5)
	B3.guid = B.guid
	registry.ChaosCampaignLogin.onLogin(B3)
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(B3), 1, "a new session: told again")
	eq(said(B3, LINE), 1, "and in the chat")
	drop(B3)
	registry.ChaosCampaignLogout.onLogout(B3)
	-- the memo of a character gone longer than the session gap is swept by the watch
	X.hint[B.guid].leftAt = os.time() - cfg.levelHint.sessionGapSec - 5
	globals.ChaosCampaignWatch.onThink()
	eq(X.hint[B.guid], nil, "a memo older than the gap is swept")
	-- a client without the window: the engine sends the opcode without an error, the chat line is what it shows
	local Old = leveled("Oldclient", 132, {x = 410, y = 411, z = 7}, 5)
	function Old:sendExtendedOpcode() error("no such opcode") end
	registry.ChaosCampaignLogin.onLogin(Old)
	globals.ChaosCampaignWatch.onThink()
	eq(said(Old, LINE), 1, "a client without the window: the line in the chat")
	drop(Old)
	cfg.levelHint.enabled = false
	local Off = leveled("Off", 133, {x = 410, y = 412, z = 7}, 5)
	registry.ChaosCampaignLogin.onLogin(Off)
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(Off) + said(Off, LINE), 0, "levelHint off: nothing")
	cfg.levelHint.enabled = true
	drop(Off)
	-- a character of no known level is never told
	local Nol = mkPlayer("Nolevel", 134, {x = 410, y = 413, z = 7})
	globals.ChaosCampaignWatch.onThink()
	eq(#hints(Nol), 0, "no level known: nothing")
	drop(Nol)
end
cfg.quests.enabled = questsOn
-- O974 (owner 2026-12-11): the open default: a new character goes through the act gates and into act 2's zone
cfg.sealed = false
globals.ChaosCampaignStartup.onStartup()
local O = mkPlayer("Open", 90, {x = 53, y = 53, z = 7})
registry.ChaosCampaignLogin.onLogin(O)
stepOn(O, {x = 53, y = 52, z = 7}, {x = 53, y = 53, z = 7}, 47130)
check(O.pos.x ~= 53 or O.pos.y ~= 53, "open: the room portal of act 2 takes a new character in")
O.pos = Position(95, 94, 7)
stepOn(O, {x = 95, y = 95, z = 7}, {x = 95, y = 94, z = 7}, 47110)
check(O.pos.x == 210 and O.pos.y == 210, "open: an old world's gate portal lets a new character through")
registry.ChaosCampaignLogout.onLogout(O)
registry.ChaosCampaignLogout.onLogout(W)
-- ---------------------------------------------------------------- O1052: a post-campaign act
do
	X.accounts[91] = {done = false, at = os.time()}
	local R = mkPlayer("Reacher", 91, {x = 605, y = 605, z = 7})
	check(X.sealedAt(R, R.pos), "a proposed hunt in a sealed chapter is unavailable")
	globals.ChaosCampaignWatch.onThink()
	check(R.pos.x == 210 and R.pos.y == 210, "on foot into a sealed chapter: back to the last zone of the act before")
	local named = false
	for _, m in ipairs(R.msgs) do
		named = named or m:find("Grael", 1, true) ~= nil
	end
	check(named, "the refusal names the boss that opens it")
	R.storage[actBit] = 3 -- the campaign's two acts done
	check(not X.sealedAt(R, Position(605, 605, 7)), "the same hunt opens after the boss")
	R.pos = Position(605, 605, 7)
	globals.ChaosCampaignWatch.onThink()
	check(R.pos.x == 605 and R.pos.y == 605, "an open chapter keeps the character")
	local placed, realPlaced = nil, X.placed
	X.placed = function(_, cp) placed = cp end
	X.arrived(R)
	check(placed and placed.zone.id == "z4", "O1134 arrived: the copy under the character is recorded")
	placed, R.pos = nil, Position(1, 1, 7)
	X.arrived(R)
	check(placed == nil, "O1134 arrived: outside the zones nothing is recorded")
	X.placed, R.pos = realPlaced, Position(605, 605, 7)
	local vh = mkMonster("Vharzul the Verdant Eye", {x = 615, y = 615, z = 7})
	callbacks.onSpawn(vh, vh.pos)
	check(vh.events.ChaosCampaignBossDeath, "the chapter boss gets the death event")
	vh.damage[R.id] = {total = 100}
	R.bank = 0
	registry.ChaosCampaignBossDeath.onDeath(vh, nil, R, R)
	eq(R.storage[actBit], 7, "the chapter boss completes the chapter (no quest)")
	eq(R.bank, 0, "a chapter pays no act reward (its point is bosspoints.lua's)")
	registry.ChaosCampaignLogout.onLogout(R)
end
-- ---------------------------------------------------------------- O1064: the places in the player's language
-- the same world with real pt-BR names: an English character reads the English ones on every payload, a pt-BR character what
-- the world says; the names in the index stay
do
	local idx, city = X.idx, X.stones[1].city
	local z1, z2, z4, a1, a3 = idx.zoneById.z1, idx.zoneById.z2, idx.zoneById.z4, idx.actById.a1, idx.actById.a3
	z1.name, z2.name, z4.name = "Campos de Varn", "Fortaleza do Dízimo", "Costa do Sal"
	a1.name, a3.name, city.name = "Ato I", "Capítulo I: Costa Partida", "O Mirante"
	X.steps = {}
	local function row(rows, z)
		for _, r in ipairs(rows) do
			if r.z == z then return r end
		end
		return {}
	end
	local want = {
		["en"] = {z1 = "Varn's Fields", z2 = "Tithe Fortress", z4 = "Brinescar Strand", a1 = "Act I", a3 = "Chapter I: Broken Coast",
			city = "The Overlook", hint = "Varn's Fields: recommended level 8 to 20"},
		["pt-BR"] = {z1 = z1.name, z2 = z2.name, z4 = z4.name, a1 = a1.name, a3 = a3.name, city = city.name,
			hint = "Campos de Varn: nível recomendado 8 a 20"},
	}
	for i, lang in ipairs({"en", "pt-BR"}) do
		local w = want[lang]
		X.accounts[94 + i] = {done = false, at = os.time()}
		local p = mkPlayer("Reader" .. i, 94 + i, {x = 1, y = 1, z = 7})
		Chaos.setLang(p, lang)
		p.storage[ST.base + ST.step] = 2 -- the first kill step
		local v = X.view(p)
		check(v.rows[1].title:find(w.z1, 1, true), lang .. ": the step names the zone: " .. v.rows[1].title)
		eq(v.rows[1].where.label, w.z1, lang .. ": the place of the tracker row")
		eq(v.rows[1].hint, w.hint, lang .. ": the band line")
		eq(X.guideTarget(p).n, w.z1, lang .. ": the quest guide")
		p.storage[actBit] = 3
		p.storage[ST.base + ST.waypoints] = 1 + 2 + 8 -- z1, z2, z4
		sent = {}
		X.sendList(p, X.stones[1])
		local d = sent[#sent].data
		eq(d.city, w.city, lang .. ": the city of the waypoint window")
		eq(row(d.rows, "z1").n, w.z1, lang .. ": a zone of the waypoint window")
		eq(row(d.rows, "z1").a, w.a1, lang .. ": its act label")
		eq(row(d.rows, "z4").n, w.z4, lang .. ": the chapter's zone")
		eq(row(d.rows, "z4").a, w.a3, lang .. ": the chapter's label")
		p.pos = Position(210, 210, 7)
		sent = {}
		X.sendInstances(p, "z2")
		eq(sent[#sent] and sent[#sent].action, "inst", lang .. ": the instance list is sent")
		eq(sent[#sent] and sent[#sent].data.n, w.z2, lang .. ": the zone of the instance list")
		p.pos = Position(1, 1, 7)
	end
	eq(z1.name .. "|" .. a1.name .. "|" .. city.name, "Campos de Varn|Ato I|O Mirante", "the world's names are not touched")
end
-- ---------------------------------------------------------------- a /reload scripts
-- every script file runs again and no startup event does: the room portals and the waypoint stones of the startup stay
do
	local realOpen, realDofile, DATA = io.open, dofile, "data/lib/chaos_campaign.lua"
	io.open = function(p, m) return realOpen(p == DATA and file or p, m) end
	dofile = function(p) return realDofile(p == DATA and file or p) end
	dofile("data/scripts/chaos/campaign.lua")
	io.open, dofile = realOpen, realDofile
	eq(#X.stones, 1, "after a reload: the waypoint stone is known")
	local r = mkPlayer("Reload", 92, {x = 52, y = 53, z = 7})
	stepOn(r, {x = 52, y = 52, z = 7}, {x = 52, y = 53, z = 7}, 47130)
	check(r.pos.x == 100 and r.pos.y == 100, "after a reload: the room portal leads to its zone (" .. r.pos.x .. "," .. r.pos.y .. ")")
	r.pos = Position(stone.x + 1, stone.y, 7)
	registry.ChaosCampaignExtended.onExtendedOpcode(r, 131, {action = "go", data = {z = "z1"}})
	check(sent[#sent].data.ok == true and r.pos.x == 100, "after a reload: travel from the stone (" .. tostring(sent[#sent].data.text) .. ")")
end
-- ---------------------------------------------------------------- O1197: the 3 x 3 waypoint seal of the map
do
	local city = X.idx.cities[1]
	city.waypoint = {x = 300, y = 300, z = 7}
	for x = 299, 301 do
		for y = 299, 301 do
			tiles[key(x, y, 7)] = {ground = mkItem(351), items = {}, flags = {}}
		end
	end
	local made = #created
	X.setup()
	eq(#created, made, "the seal lies on the map: no forcefield is made")
	local function groundAid(x, y)
		return tiles[key(x, y, 7)].ground.aid or 0
	end
	eq(groundAid(300, 300), 47131, "the middle of the seal opens the window")
	for x = 299, 301 do
		for y = 299, 301 do
			check((x == 300 and y == 300) or groundAid(x, y) == 0, "O1216: no other tile of the seal does (" .. x .. "," .. y .. ")")
		end
	end
	local w = mkPlayer("Seal", 93, {x = 299, y = 300, z = 7})
	local before = #sent
	stepOn(w, {x = 299, y = 301, z = 7}, {x = 298, y = 301, z = 7}, 47131)
	eq(#sent, before, "the corner of the seal does not open it, also with an id left from before")
	stepOn(w, {x = 300, y = 300, z = 7}, {x = 299, y = 301, z = 7}, 47131)
	eq(#sent, before + 2, "the step onto the middle opens the window: the map and the list")
	stepOn(w, {x = 300, y = 300, z = 7}, {x = 100, y = 100, z = 7}, 47131)
	eq(#sent, before + 2, "an arrival by teleport does not open it")
	-- O1216: the first zone of every act the city serves is open to a new character (the portals of the teleport room)
	local n = mkPlayer("Newborn", 193, {x = 300, y = 300, z = 7})
	X.accounts[193] = {done = false, at = os.time()}
	stepOn(n, {x = 300, y = 300, z = 7}, {x = 299, y = 300, z = 7}, 47131)
	local rows = sent[#sent].data.rows
	check(#rows == 2 and rows[1].z == "z1" and rows[2].z == "z2" and rows[1].s == nil,
		"a new character sees the first hunt of each act of the city: " .. #rows)
	registry.ChaosCampaignExtended.onExtendedOpcode(n, 131, {action = "go", data = {z = "z3"}})
	check(sent[#sent].data.ok ~= true and n.pos.x == 300, "not a zone it never reached")
	registry.ChaosCampaignExtended.onExtendedOpcode(n, 131, {action = "go", data = {z = "city:hold"}})
	check(sent[#sent].data.ok ~= true and n.pos.x == 300, "no way back to the city from its own plaza")
	registry.ChaosCampaignExtended.onExtendedOpcode(n, 131, {action = "go", data = {z = "z1"}})
	check(sent[#sent].data.ok == true and n.pos.x == 100, "it travels there: " .. tostring(sent[#sent].data.text))
	-- the start of a hunt has one too
	local cp = X.idx.zones[1].copies[1]
	X.idx.zones[1].hub = "hold"
	cp.waypoint = {x = cp.start.x + 2, y = cp.start.y, z = cp.start.z}
	X.setup()
	local at = cp.waypoint
	eq(tiles[key(at.x, at.y, at.z)].ground.aid, 47131, "the seal of a hunt")
	before = #sent
	stepOn(w, at, {x = at.x + 2, y = at.y, z = at.z}, 47131)
	eq(#sent, before, "two tiles away is no step")
	Chaos.setLang(w, "pt-BR")
	w.pos = Position(at.x, at.y, at.z)
	stepOn(w, at, {x = at.x + 1, y = at.y, z = at.z}, 47131)
	check(#sent == before + 2 and sent[#sent].action == "list", "walking onto it opens the window")
	-- O1216: no exit portal beside it any more: the first row leads back to the city
	local back = sent[#sent].data.rows[1]
	check(back.z == "city:hold" and back.c == 1 and back.a == "Cidade" and back.lo == nil, "the first row is the city")
	registry.ChaosCampaignExtended.onExtendedOpcode(w, 131, {action = "go", data = {z = "city:elsewhere"}})
	check(sent[#sent].data.ok ~= true and w.pos.x == at.x, "a city that is not of this hunt")
	registry.ChaosCampaignExtended.onExtendedOpcode(w, 131, {action = "go", data = {z = back.z}})
	local t = X.idx.cities[1].temple
	check(sent[#sent].data.ok == true and w.pos.x == t.x and w.pos.y == t.y and w.pos.z == t.z, "back at the city's temple")
	-- O1210: on a hunt's own seal the instances of ANOTHER zone of the window can be asked (the zone underfoot answered)
	local here, other = X.idx.zones[1], X.idx.zones[2]
	w.pos = Position(here.copies[1].start.x, here.copies[1].start.y, here.copies[1].start.z)
	registry.ChaosCampaignExtended.onExtendedOpcode(w, 131, {action = "inst", data = {z = other.id}})
	check(sent[#sent].action == "inst" and sent[#sent].data.z == other.id, "the instances of the zone asked for")
	registry.ChaosCampaignExtended.onExtendedOpcode(w, 131, {action = "inst", data = {z = here.id}})
	check(sent[#sent].data.z == here.id, "and of the zone underfoot")
	registry.ChaosCampaignExtended.onExtendedOpcode(w, 131, {action = "instgo", data = {z = other.id, m = "fewest"}})
	check(sent[#sent].action == "msg" and sent[#sent].data.ok == false and w.pos.x == here.copies[1].start.x,
		"no instance of a zone not discovered")
end
os.remove(file)
print(string.format("campaign_engine_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
