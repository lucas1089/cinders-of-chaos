-- Run from the server/ folder: luajit tests/campaign_test.lua (or lua5.3; CI runs both)
-- Campaign gates, copies and waypoints (O965), the pure rules of campaign_core.lua on a small campaign in the shape
-- tools/install_world.py writes (data/lib/chaos_campaign.lua): the index and its refusals, the map check, act gates and
-- gate steps, the way back beside a hole, copy counts, the copy choice with caps and parties, waypoint bits, the start
-- areas, the window rows with the account skip, travel checks, boss kills and boss rooms, the staff report; the opcode
-- and storage block against chaos_constants.lua, the reference lists and the client modules; pt-BR of every message.
dofile("data/scripts/chaos/chaos_constants.lua")
dofile("data/scripts/chaos/campaign_core.lua")
local K = ChaosCampaignCore
local cfg = dofile("data/scripts/chaos/campaign_config.lua")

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
local function deep(t)
	if type(t) ~= "table" then
		return t
	end
	local o = {}
	for k, v in pairs(t) do
		o[k] = deep(v)
	end
	return o
end

-- ---------------------------------------------------------------- a small campaign
-- prologue: two zones (the second with the act boss, 3 copies of cap 2), act I: one zone (boss), act V: one zone (the
-- last boss, 1 copy); a hole gate after the prologue, a portal gate after act I
local function copies(zid, n, cap, x0, y0)
	local out = {}
	for i = 0, n - 1 do
		local dy = i * 100
		out[#out + 1] = {copy = i, area = i == 0 and zid or (zid .. "_c" .. i), dx = 0, dy = dy,
			box = {x0, y0 + dy, x0 + 49, y0 + dy + 39}, start = {x0 + 5, y0 + dy + 5, 7}, cap = cap}
	end
	return out
end
local DATA = {
	schema = "chaos-campaign/1", world = "small_campaign", name = "Small Campaign", gate_block = {47110, 47129},
	acts = {
		{id = "prologo", name = "Prólogo", cont = "terra", city = "brenmoor", zones = {"chamas", "poco"}},
		{id = "ato1", name = "Ato I", cont = "terra", city = "ostenvale", zones = {"varn"}},
		{id = "ato5", name = "Ato V", cont = "inferno", city = "bastiao", zones = {"trono"}}
	},
	zones = {
		{id = "chamas", name = "Brenmoor em chamas", act = "prologo", hub = "brenmoor", level = {1, 5}, start = {40005, 40005, 7},
			copies = copies("chamas", 3, 2, 40000, 40000)},
		{id = "poco", name = "Poço de Brenmoor", act = "prologo", hub = "brenmoor", level = {10, 15}, start = {40105, 40005, 7},
			boss = {name = "O Carniçal do Poço", room = {40130, 40010, 40140, 40020, 8}, at = {40135, 40015, 8}},
			copies = copies("poco", 3, 2, 40100, 40000)},
		{id = "varn", name = "Campos de Varn", act = "ato1", hub = "ostenvale", level = {15, 35}, start = {40205, 40005, 7},
			boss = {name = "Grael", room = {40230, 40010, 40240, 40020, 7}, at = {40235, 40015, 7}},
			copies = copies("varn", 2, 50, 40200, 40000)},
		{id = "trono", name = "Trono sem Rosto", act = "ato5", hub = "bastiao", level = {395, 400}, start = {40305, 40005, 7},
			boss = {name = "Caelith", room = {40330, 40010, 40340, 40020, 7}, at = {40335, 40015, 7}},
			copies = copies("trono", 1, 50, 40300, 40000)}
	},
	gates = {
		{id = "prologo_to_ato1", aid = 47110, kind = "hole", at = {40145, 40030, 7}, to = {40145, 40030, 8},
			boss = "O Carniçal do Poço", from_act = "prologo", to_act = "ato1", zone = "poco", next_zone = "varn"},
		{id = "ato1_to_ato5", aid = 47111, kind = "portal", at = {40245, 40030, 7}, to = {40500, 40500, 7}, boss = "Grael",
			from_act = "ato1", to_act = "ato5", zone = "varn", next_zone = "trono"}
	},
	cities = {
		{id = "brenmoor", name = "Acampamento de Brenmoor", act = "prologo", cont = "terra", temple = {40050, 40500, 7},
			serves = {"prologo"}, tp_portals = {{at = {40040, 40490, 7}, target = "chamas", kind = "zone"},
				{at = {40042, 40490, 7}, target = "chamas_c1", kind = "zone"}, {at = {40044, 40490, 7}, target = "nope"}}},
		{id = "ostenvale", name = "Ostenvale", act = "ato1", cont = "terra", temple = {40150, 40500, 7}, serves = {"ato1"},
			waypoint = {40152, 40502, 7}, tp_portals = {{at = {40140, 40490, 7}, target = "varn_c1", kind = "zone"}}}
	}
}

-- ---------------------------------------------------------------- the opcode and the storage block
eq(ChaosOpcodes.campaign, 131, "opcode 131")
eq(cfg.opcode, ChaosOpcodes.campaign, "config opcode = ChaosOpcodes.campaign")
for name, v in pairs(ChaosOpcodes) do
	if name ~= "campaign" then
		check(v ~= 131, "no other ChaosOpcodes value is 131: " .. name)
	end
end
for _, v in ipairs({1, 67, 73, 89, 91, 92, 99, 106, 107, 136, 181, 201, 202, 144, 145, 146, 210, 212, 213, 230, 246, 140}) do
	check(v ~= 131, "131 is not in the reference server list or the base client's ExtendedIds")
end
do -- only game_campaign names 131 among the client modules
	local p = io.popen('grep -rlE "(OPCODE|opcode)[ ]*=[ ]*131\\b|ExtendedJSONOpcode\\(131|ExtendedOpcode\\(131" ../client/overlay/modules 2>/dev/null')
	local hits = p and p:read("*a") or ""
	if p then p:close() end
	check(hits:find("game_campaign/campaign.lua", 1, true) ~= nil, "the client module game_campaign names 131")
	for f in hits:gmatch("[^\n]+") do
		check(f:find("game_campaign/", 1, true) ~= nil, "no other client module names 131: " .. f)
	end
end
eq(Chaos.storage.campaign, cfg.storage.base, "storage base = Chaos.storage.campaign")
eq(cfg.storage.base, 7101030, "storages 7101030 - 7101039")
eq(cfg.storage.last, cfg.storage.base + 9, "a block of ten")
check(cfg.storage.waypoints + cfg.storage.waypointKeys - 1 < cfg.storage.finished, "the waypoint keys end before the finished mark")
for name, v in pairs(Chaos.storage) do
	if name ~= "campaign" and type(v) == "number" then
		check(v < cfg.storage.base or v > cfg.storage.last, "no other Chaos.storage value in the block: " .. name)
	end
end
check(cfg.aid.portal >= 47130 and cfg.aid.waypoint <= 47139 and cfg.aid.portal ~= cfg.aid.waypoint, "own action ids 47130-47139")
check(cfg.aid.portal > cfg.gateBlock[2], "own action ids outside the gate block")

-- ---------------------------------------------------------------- pt-BR of every message
do
	local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
	for key, text in pairs(cfg.messages) do
		if key ~= "off" then -- the staff answer stays English
			check(pt[text] ~= nil, "pt-BR for the message " .. key)
		end
	end
end

-- ---------------------------------------------------------------- the index
local idx, err = K.index(deep(DATA), cfg)
check(idx ~= nil, "the small campaign indexes: " .. tostring(err))
eq(#idx.acts, 3, "three acts")
eq(#idx.zones, 4, "four zones")
eq(idx.acts[2].index, 2, "act places")
eq(idx.zoneById.poco.index, 2, "zone places")
eq(#idx.zoneById.poco.copies, 3, "three copies of the well")
eq(idx.areaToCopy.poco_c2.copy, 2, "area id to copy")
eq(idx.actBoss.prologo, "O Carniçal do Poço", "act boss from the gate")
eq(idx.actBoss.ato5, "Caelith", "last act boss from its last boss zone")
eq(idx.lastAct.id, "ato5", "the last act")
eq(idx.firstZoneOfAct.prologo.id, "chamas", "first zone of an act")
eq(idx.gateByAid[47111].kind, "portal", "gates by action id")
eq(#idx.cityById.brenmoor.portals, 2, "room portals to known areas only")
eq(idx.cityById.brenmoor.portals[2].zone.id, "chamas", "a room portal names its zone")
eq(idx.cityById.ostenvale.waypoint.x, 40152, "a city may name its stone")
check(idx.bossNames["grael"], "boss names in lower case")

check(K.index(nil) == nil, "no data")
do
	local d = deep(DATA)
	d.gates[1].aid = 47000
	local i2, e2 = K.index(d, cfg)
	check(i2 == nil and e2:find("outside"), "a gate outside the block is refused")
	d = deep(DATA)
	d.gates[2].aid = 47110
	check(K.index(d, cfg) == nil, "a gate action id twice is refused")
	d = deep(DATA)
	d.zones[1].act = "nowhere"
	check(K.index(d, cfg) == nil, "a zone of an unknown act is refused")
	d = deep(DATA)
	d.zones[1].copies = {}
	check(K.index(d, cfg) == nil, "a zone without copies is refused")
	d = deep(DATA)
	d.zones[2].id = "chamas"
	check(K.index(d, cfg) == nil, "a zone id twice is refused")
	d = deep(DATA)
	for i = 1, 31 do
		d.acts[#d.acts + 1] = {id = "x" .. i, name = "X", zones = {}}
	end
	check(K.index(d, cfg) == nil, "more than 30 acts are refused")
end

check(K.forMap(DATA, "small_campaign"), "the data is for the map that runs")
check(not K.forMap(DATA, "forgotten"), "another map: inert")
check(not K.forMap({}, "small_campaign"), "no world name: inert")
check(not K.forMap(nil, "small_campaign"), "no data: inert")

-- ---------------------------------------------------------------- bits
check(not K.hasBit(0, 0) and K.hasBit(1, 0) and K.hasBit(4, 2) and not K.hasBit(4, 1), "hasBit")
eq(K.setBit(0, 3), 8, "setBit")
eq(K.setBit(8, 3), 8, "setBit twice")
eq(K.setBit(-1, 0), 1, "setBit on an unset storage (-1)")
check(not K.hasBit(-1, 0), "an unset storage has no bit")
eq(K.setBit(K.setBit(0, 29), 0), 2 ^ 29 + 1, "bit 29 of a key")

-- ---------------------------------------------------------------- act gates
check(K.actOpen(idx, "prologo", 0, false), "the first act is open")
local ok, boss = K.actOpen(idx, "ato1", 0, false)
check(not ok and boss == "O Carniçal do Poço", "act I sealed by the prologue boss")
check(K.actOpen(idx, "ato1", 1, false), "act I open after the prologue boss")
ok, boss = K.actOpen(idx, "ato5", 1, false)
check(not ok and boss == "Grael", "act V sealed by Grael")
check(K.actOpen(idx, "ato5", 0, true), "the account skip opens every act")
check(not K.actOpen(idx, "nowhere", 7, true), "an unknown act is never open")

local hole, portal = idx.gateByAid[47110], idx.gateByAid[47111]
ok, boss = K.gatePass(idx, hole, 0, false)
check(not ok and boss == "O Carniçal do Poço", "the hole is sealed")
check(K.gatePass(idx, hole, 1, false), "the hole opens after the prologue boss")
check(not K.gatePass(idx, portal, 1, false), "the portal is still sealed")
check(K.gatePass(idx, portal, 3, false), "the portal opens after Grael")
check(K.gatePass(idx, portal, 0, true), "the account skip passes a gate")

eq(K.gateStep(portal, {x = 40245, y = 40030, z = 7}, {x = 40244, y = 40030, z = 7}), "portal", "a step on the portal")
eq(K.gateStep(portal, {x = 40246, y = 40030, z = 7}, nil), nil, "not the portal tile")
eq(K.gateStep(hole, {x = 40145, y = 40030, z = 7}, {x = 40144, y = 40030, z = 7}), nil, "the hole tile itself: nothing")
eq(K.gateStep(hole, {x = 40145, y = 40030, z = 8}, {x = 40145, y = 40030, z = 7}), "arrival", "landing from above")
eq(K.gateStep(hole, {x = 40145, y = 40030, z = 8}, {x = 40144, y = 40031, z = 8}), nil, "a walk over the landing tile")
eq(K.gateStep(hole, {x = 40145, y = 40030, z = 8}, nil), "arrival", "no known origin: an arrival")
eq(K.gateStep(hole, {x = 40145, y = 40030, z = 8}, {x = 40100, y = 40030, z = 8}), "arrival", "a teleport onto the landing tile")

local spots = K.backSpots(hole, {x = 40144, y = 40030, z = 7})
eq(#spots, 8, "eight tiles round the hole")
check(spots[1].x == 40144 and spots[1].y == 40030 and spots[1].z == 7, "the tile the player came from first")
for _, s in ipairs(spots) do
	check(not (s.x == hole.at.x and s.y == hole.at.y), "never the hole itself")
end
eq(K.backSpots(hole, nil)[1].y, 40029, "no origin: north first")

-- ---------------------------------------------------------------- copies
local poco = idx.zoneById.poco
eq(K.copyAt(idx, {x = 40110, y = 40110, z = 9}).area, "poco_c1", "copy at any floor")
eq(K.copyAt(idx, {x = 39000, y = 40110, z = 7}), nil, "outside every copy")
local crowd = {{x = 40101, y = 40001, z = 7, id = 1}, {x = 40102, y = 40001, z = 8, id = 2}, {x = 40103, y = 40101, z = 7, id = 3},
	{x = 1, y = 1, z = 7, id = 4}}
local counts = K.counts(poco, crowd)
check(counts[0] == 2 and counts[1] == 1 and counts[2] == 0, "players counted in each copy box")
counts = K.counts(poco, crowd, 2)
eq(counts[0], 1, "the mover is not counted")
counts = K.counts(poco, crowd)
eq(K.chooseCopy(poco, counts, {}).copy, 2, "the least full copy")
eq(K.chooseCopy(poco, {[0] = 1, [1] = 1, [2] = 1}, {}).copy, 0, "ties: the lowest copy number")
eq(K.chooseCopy(poco, counts, {0}).copy, 2, "the party's copy at its cap is passed over")
eq(K.chooseCopy(poco, counts, {1}).copy, 1, "the party's copy with room first")
eq(K.chooseCopy(poco, counts, {7}).copy, 2, "an unknown copy number in the party list is passed over")
eq(K.chooseCopy(poco, {[0] = 2, [1] = 2, [2] = 2}, {1}), nil, "every copy full: none")
eq(K.chooseCopy(poco, {[0] = 2, [1] = 2, [2] = 1}, {0, 1}).copy, 2, "full party copies: the one with room")

local pref = K.partyPrefer(poco, {x = 40110, y = 40210, z = 7},
	{{x = 40101, y = 40001, z = 7}, {x = 40111, y = 40111, z = 7}, {x = 40112, y = 40112, z = 7}, {x = 1, y = 1, z = 7}})
check(pref[1] == 2 and pref[2] == 1 and pref[3] == 0 and #pref == 3, "the leader's copy, then by members: " .. table.concat(pref, ","))
pref = K.partyPrefer(poco, {x = 1, y = 1, z = 7}, {{x = 40101, y = 40001, z = 7}})
check(pref[1] == 0 and #pref == 1, "a leader outside the zone: the members' copy")
eq(#K.partyPrefer(poco, nil, {}), 0, "no party")

-- ---------------------------------------------------------------- waypoints
local off, bit = K.waypointSlot(cfg, idx.zoneById.chamas)
check(off == cfg.storage.waypoints and bit == 0, "the first zone: key +1, bit 0")
off, bit = K.waypointSlot(cfg, {index = 31})
check(off == cfg.storage.waypoints + 1 and bit == 0, "zone 31: the second key")
local values = {[cfg.storage.waypoints] = K.setBit(0, 1)}
check(K.unlocked(cfg, values, poco) and not K.unlocked(cfg, values, idx.zoneById.chamas), "unlocked by its bit")

local z, cp = K.startArea(idx, {x = 40108, y = 40108, z = 7}, cfg.startRadius)
check(z == poco and cp.copy == 1, "a start area of a copy")
check(K.startArea(idx, {x = 40115, y = 40108, z = 7}, cfg.startRadius) == nil, "outside the radius")
check(K.startArea(idx, {x = 40105, y = 40105, z = 8}, cfg.startRadius) == nil, "another floor")

local function opened(set)
	return function(zone)
		return set[zone.id] == true
	end
end
local rows = K.waypointRows(idx, opened({chamas = true, poco = true}), false)
check(#rows == 2 and rows[1].z == "chamas" and rows[2].z == "poco" and rows[2].a == "Prólogo", "unlocked zones in order")
check(rows[1].lo == 1 and rows[1].hi == 5 and rows[1].s == nil, "levels, not a skip row")
rows = K.waypointRows(idx, opened({chamas = true}), true)
check(#rows == 3 and rows[1].z == "chamas" and rows[1].s == nil and rows[2].z == "varn" and rows[2].s == 1 and
	rows[3].z == "trono" and rows[3].s == 1, "the account skip adds the first zone of every act")

check(K.canGo(idx, "poco", opened({poco = true}), false, 0) == poco, "go to an unlocked zone")
local zz, why = K.canGo(idx, "varn", opened({}), false, 0)
check(zz == nil and why == "closed", "a zone not unlocked")
zz, why, boss = K.canGo(idx, "varn", opened({varn = true}), false, 0)
check(zz == nil and why == "sealed" and boss == "O Carniçal do Poço", "unlocked but sealed (bit lost)")
check(K.canGo(idx, "trono", opened({}), true, 0) == idx.zoneById.trono, "the skip opens act V's first zone")
check(K.canGo(idx, "poco", opened({}), true, 0) == nil, "the skip opens only the first zone of an act")
check(K.canGo(idx, 42, opened({}), true, 0) == nil, "a bad zone id")

local ring = K.stoneSpots({x = 100, y = 100, z = 7}, 2, 3)
eq(#ring, 16 + 24, "two rings")
check(ring[1].x == 98 and ring[1].y == 98, "the north-west corner of the first ring first")
local stones = {{pos = {x = 100, y = 100, z = 7}, city = "c"}}
check(K.nearStone(stones, {x = 101, y = 99, z = 7}, 1) ~= nil, "near a stone")
check(K.nearStone(stones, {x = 102, y = 100, z = 7}, 1) == nil, "too far from a stone")
check(K.nearStone(stones, {x = 100, y = 100, z = 6}, 1) == nil, "another floor")

-- ---------------------------------------------------------------- bosses
local rec = K.bossKill(idx, "o carniçal do poço", {x = 40135, y = 40215, z = 8})
check(rec and rec.zone == poco and rec.copy.copy == 2 and rec.act.id == "prologo" and rec.isAct and not rec.isLast,
	"the prologue boss in copy 2")
rec = K.bossKill(idx, "Caelith", {x = 40335, y = 40015, z = 7})
check(rec and rec.isAct and rec.isLast, "the last act boss")
check(K.bossKill(idx, "Grael", {x = 1, y = 1, z = 7}) == nil, "a boss outside its copies")
check(K.bossKill(idx, "Rat", {x = 40135, y = 40015, z = 8}) == nil, "not a boss")
local c2 = poco.byCopy[2]
check(K.inBossRoom(poco, c2, {x = 40135, y = 40215, z = 8}, 0), "inside the copy's boss room")
check(not K.inBossRoom(poco, c2, {x = 40135, y = 40015, z = 8}, 0), "copy 0's room is not copy 2's")
check(K.inBossRoom(poco, c2, {x = 40142, y = 40215, z = 8}, 3) and not K.inBossRoom(poco, c2, {x = 40144, y = 40215, z = 8}, 3),
	"the margin")
check(not K.inBossRoom(poco, c2, {x = 40135, y = 40215, z = 7}, 3), "another floor")
check(not K.inBossRoom(idx.zoneById.chamas, idx.zoneById.chamas.copies[1], {x = 40005, y = 40005, z = 7}, 3), "no boss room")

-- ---------------------------------------------------------------- staff report
local lines = K.report(idx, {poco = {[0] = 2, [1] = 1}})
eq(#lines, 3, "one line an act")
check(lines[1]:find("Poço de Brenmoor [c0 2/2, c1 1/2, c2 0/2] 3/6", 1, true) ~= nil, "copy counts: " .. lines[1])
check(lines[3]:find("Trono sem Rosto [c0 0/50] 0/50", 1, true) ~= nil, "an empty zone: " .. lines[3])

print(string.format("campaign_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
