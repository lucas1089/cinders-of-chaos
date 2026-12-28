-- Run from the server/ folder: luajit tests/campaign_test.lua (or lua5.3; CI runs both)
-- Campaign gates, copies and waypoints (O965), the pure rules of campaign_core.lua on a small campaign in the shape
-- tools/install_world.py writes (data/lib/chaos_campaign.lua): the index and its refusals, the map check, act gates and
-- gate steps, the way back beside a hole, copy counts, the copy choice with caps and parties, waypoint bits, the start
-- areas, the window rows with the account skip, travel checks, boss kills and boss rooms, the staff report; the opcode
-- and storage block against chaos_constants.lua, the reference lists and the client modules; pt-BR of every message.
local POSIX = dofile("tests/lib/posix.lua")
POSIX.need("campaign_test", "grep")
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
			boss = {name = "The Well Ghoul", room = {40130, 40010, 40140, 40020, 8}, at = {40135, 40015, 8}},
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
			boss = "The Well Ghoul", from_act = "prologo", to_act = "ato1", zone = "poco", next_zone = "varn"},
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
-- O974 (owner 2026-12-11): every act open by default; the sealed rules of O965 stay for `sealed = true`
check(cfg.sealed == false, "every act open by default")
do
	local open = K.index(deep(DATA), cfg)
	check(open and open.open, "the default index is open")
	check(K.actOpen(open, open.acts[#open.acts].id, 0, false), "open: the last act enters with no act done")
	if open.gates[1] then
		check(K.gatePass(open, open.gates[1], 0, false), "open: an old world's gate passes")
	end
end
local sealedCfg = {}
for k, v in pairs(cfg) do sealedCfg[k] = v end
sealedCfg.sealed = true
local idx, err = K.index(deep(DATA), sealedCfg)
check(idx ~= nil, "the small campaign indexes: " .. tostring(err))
eq(#idx.acts, 3, "three acts")
eq(#idx.zones, 4, "four zones")
eq(idx.acts[2].index, 2, "act places")
eq(idx.zoneById.poco.index, 2, "zone places")
eq(#idx.zoneById.poco.copies, 3, "three copies of the well")
eq(idx.areaToCopy.poco_c2.copy, 2, "area id to copy")
eq(idx.actBoss.prologo, "The Well Ghoul", "act boss from the gate")
eq(idx.actBoss.ato5, "Caelith", "last act boss from its last boss zone")
eq(idx.lastAct.id, "ato5", "the last act")
eq(idx.firstZoneOfAct.prologo.id, "chamas", "first zone of an act")
eq(idx.gateByAid[47111].kind, "portal", "gates by action id")
eq(#idx.cityById.brenmoor.portals, 2, "room portals to known areas only")
eq(idx.cityById.brenmoor.portals[2].zone.id, "chamas", "a room portal names its zone")
eq(idx.cityById.ostenvale.waypoint.x, 40152, "a city may name its stone")
check(idx.bossNames["grael"], "boss names in lower case")

-- the start town of a new character (owner 2026-12-17): the first act's city town, else the first city with a town
do
	local d = deep(DATA)
	d.acts[1].city = "brenmoor"
	d.cities[1].town, d.cities[2].town = 1, 2
	eq(K.startTown(K.index(d, cfg)), 1, "start town: the first act's city")
	d.cities[1].town = nil
	eq(K.startTown(K.index(d, cfg)), 2, "start town: else the first city with a town")
	d.cities[2].town = nil
	eq(K.startTown(K.index(d, cfg)), nil, "start town: none without a town")
	eq(K.startTown(nil), nil, "start town: none without the campaign")
end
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
check(not ok and boss == "The Well Ghoul", "act I sealed by the prologue boss")
check(K.actOpen(idx, "ato1", 1, false), "act I open after the prologue boss")
ok, boss = K.actOpen(idx, "ato5", 1, false)
check(not ok and boss == "Grael", "act V sealed by Grael")
check(K.actOpen(idx, "ato5", 0, true), "the account skip opens every act")
check(not K.actOpen(idx, "nowhere", 7, true), "an unknown act is never open")

local hole, portal = idx.gateByAid[47110], idx.gateByAid[47111]
ok, boss = K.gatePass(idx, hole, 0, false)
check(not ok and boss == "The Well Ghoul", "the hole is sealed")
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

-- a passage gate (O972): the tile of the foot path across the ridge; sealed from the act before only
do
	local d2 = deep(DATA)
	d2.gates[1] = {id = "prologo_to_ato1", aid = 47110, kind = "passage", at = {40145, 40030, 7}, from = {40144, 40030, 7},
		to = {40146, 40030, 7}, boss = "The Well Ghoul", from_act = "prologo", to_act = "ato1", zone = "poco",
		next_zone = "varn"}
	local idx2 = assert(K.index(d2, sealedCfg))
	local pass = idx2.gateByAid[47110]
	eq(pass.kind, "passage", "the passage kind is kept")
	eq(K.gateStep(pass, {x = 40145, y = 40030, z = 7}, {x = 40144, y = 40030, z = 7}), "passage", "entered from the act before")
	eq(K.gateStep(pass, {x = 40145, y = 40030, z = 7}, {x = 40146, y = 40031, z = 7}), nil, "walked back from the next act")
	eq(K.gateStep(pass, {x = 40145, y = 40030, z = 7}, nil), "passage", "no known origin: a step that asks")
	eq(K.gateStep(pass, {x = 40146, y = 40030, z = 7}, {x = 40145, y = 40030, z = 7}), nil, "not the passage tile")
	check(not K.gatePass(idx2, pass, 0, false), "the passage is sealed before the prologue boss")
	check(K.gatePass(idx2, pass, 1, false), "the passage opens after it")
	d2.gates[1].from = nil
	check(not K.index(d2, cfg), "a passage without its tile before is refused")
end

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
-- on foot into copy 0 (no portal chose it): stay while it has room, else the least full copy with room
eq(K.overflowCopy(poco, {[0] = 1, [1] = 0, [2] = 0}, 0, {}), nil, "on foot: copy 0 with room keeps the walker")
eq(K.overflowCopy(poco, {[0] = 2, [1] = 1, [2] = 0}, 0, {}).copy, 2, "on foot into a full copy 0: the least full")
eq(K.overflowCopy(poco, {[0] = 2, [1] = 1, [2] = 0}, 0, {1}).copy, 1, "on foot into a full copy 0: the party's copy")
eq(K.overflowCopy(poco, {[0] = 2, [1] = 2, [2] = 2}, 0, {}), nil, "on foot, every copy full: stays")
eq(K.overflowCopy(poco, {[0] = 2}, 7, {}), nil, "an unknown copy: stays")
eq(K.copyEntry(nil, poco.byCopy[0]), "first", "first sight (a login): no entry")
eq(K.copyEntry(nil, nil), "first", "first sight outside: no entry")
eq(K.copyEntry(false, poco.byCopy[0]), "entry", "from outside every copy: an entry")
eq(K.copyEntry(poco.byCopy[1].area, poco.byCopy[0]), "entry", "from another copy: an entry")
eq(K.copyEntry(poco.byCopy[0].area, poco.byCopy[0]), nil, "inside its own copy: no entry")
eq(K.copyEntry(poco.byCopy[0].area, nil), nil, "leaving a copy: no entry")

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

do -- the world map (O1210): every zone, none by name
	local map = K.mapRows(idx)
	check(#map.acts == #idx.acts and #map.zones == #idx.zones and #map.cities == #idx.cities, "the whole world on the map")
	check(map.zones[1].z == "chamas" and map.zones[1].k == 1 and map.zones[1].lo == 1 and map.zones[1].hi == 5, "a zone's row")
	for i, row in ipairs(map.zones) do
		check(row.n == nil, "no name of a zone that may be undiscovered: " .. row.z)
		check(map.acts[row.k].n == idx.actById[idx.zones[i].act].name, "the number of its act: " .. row.z)
		check((row.b == 1) == (idx.zones[i].boss ~= nil), "the boss mark: " .. row.z)
	end
end

check(K.canGo(idx, "poco", opened({poco = true}), false, 0) == poco, "go to an unlocked zone")
local zz, why = K.canGo(idx, "varn", opened({}), false, 0)
check(zz == nil and why == "closed", "a zone not unlocked")
zz, why, boss = K.canGo(idx, "varn", opened({varn = true}), false, 0)
check(zz == nil and why == "sealed" and boss == "The Well Ghoul", "unlocked but sealed (bit lost)")
check(K.canGo(idx, "trono", opened({}), true, 0) == idx.zoneById.trono, "the skip opens act V's first zone")
check(K.canGo(idx, "poco", opened({}), true, 0) == nil, "the skip opens only the first zone of an act")
check(K.canGo(idx, 42, opened({}), true, 0) == nil, "a bad zone id")

do -- O1216: what the hunt portals of the teleport room gave a new character
	local ost = idx.cityById.ostenvale
	local at = K.openAt(idx, ost, opened({}), false, 0)
	check(not at(idx.zoneById.varn), "a sealed act stays closed")
	local mask = K.setBit(0, 0)
	at = K.openAt(idx, ost, opened({}), false, mask)
	check(at(idx.zoneById.varn) and not at(idx.zoneById.chamas) and K.canGo(idx, "varn", at, false, mask) == idx.zoneById.varn,
		"the first zone of the act the city serves, no zone of another city")
	check(K.openAt(idx, nil, opened({poco = true}), false, 0)(poco), "without a city: its own waypoints")
	local hunt = {pos = {x = 1, y = 1, z = 7}, city = ost, hunt = idx.zoneById.varn}
	check(K.cityRow(hunt, "City").z == "city:ostenvale" and K.cityOf(hunt, "city:ostenvale") == ost and K.cityOf(hunt, "city:x") == nil,
		"the way back at a hunt's seal")
	check(K.cityRow({pos = hunt.pos, city = ost}, "City") == nil and K.cityOf({city = ost}, nil) == nil, "none at the city's own seal")
end

local ring = K.stoneSpots({x = 100, y = 100, z = 7}, 2, 3)
eq(#ring, 16 + 24, "two rings")
check(ring[1].x == 98 and ring[1].y == 98, "the north-west corner of the first ring first")
local stones = {{pos = {x = 100, y = 100, z = 7}, city = "c"}}
check(K.nearStone(stones, {x = 101, y = 99, z = 7}, 1) ~= nil, "near a stone")
check(K.nearStone(stones, {x = 102, y = 100, z = 7}, 1) == nil, "too far from a stone")
do -- O1197: a 3 x 3 seal
	local seal = {pos = {x = 100, y = 100, z = 7}, range = 1}
	check(K.nearStone({seal}, {x = 101, y = 99, z = 7}, 0) == seal and K.nearStone({seal}, {x = 102, y = 100, z = 7}, 0) == nil,
		"every tile of the seal is the stone")
	check(K.nearStone({seal}, {x = 102, y = 100, z = 7}, 1) == seal, "a tile beside the seal is near it")
	check(K.onStone(seal, {x = 99, y = 101, z = 7}) and not K.onStone(seal, {x = 98, y = 100, z = 7}) and not K.onStone(seal, nil),
		"on the seal or not")
	check(K.opens(seal, seal.pos, {x = 101, y = 101, z = 7}) and not K.opens(seal, {x = 99, y = 101, z = 7}, {x = 98, y = 102, z = 7})
		and not K.opens(seal, seal.pos, {x = 5, y = 5, z = 7}) and not K.opens(seal, seal.pos, seal.pos) and not K.opens(nil),
		"O1216: only a step onto the middle of the seal opens the window")
	check(K.opens(stones[1], stones[1].pos, {x = 5, y = 5, z = 7}), "a made stone opens as it is")
	local l = K.placeLabels({exits = {{x = 5, y = 6, z = 7}}}, {seal}, {{at = {x = 1, y = 2, z = 7}, zone = {name = "Campos"}}})
	check(#l == 3 and l[1].pos.x == 100 and l[2].en == "Campos" and l[3].pt == "Voltar à cidade", "a text over each teleport")
end
check(K.nearStone(stones, {x = 100, y = 100, z = 6}, 1) == nil, "another floor")

-- ---------------------------------------------------------------- bosses
local rec = K.bossKill(idx, "the well ghoul", {x = 40135, y = 40215, z = 8})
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

-- ---------------------------------------------------------------- city NPCs (phase 2)
local plan = K.npcPlan({npcs = {
	{kind = "apothecary", npc = "Veyra the Apothecary", at = {40010, 40010, 7}, city = "brenmoor"},
	{kind = "quest", npc = "Warden Ysolde", at = {40014, 40010, 7}, city = "brenmoor"},
	{kind = "wandering_paths", npc = "Pathwarden", at = {40018, 40010, 7}, city = "ostenvale"},
	{kind = "gambler", npc = "Mordecai Ashwager", at = {40010, 40010, 7}, city = "brenmoor"},
	{kind = "gambler", npc = "../evil", at = {40022, 40010, 7}, city = "brenmoor"},
	{kind = "broker", npc = "Material Broker", city = "brenmoor"}}}, cfg)
eq(#plan, 2, "the NPC plan: known kinds, a file name, a position, one NPC a spot")
check(plan[1].name == "Veyra the Apothecary" and plan[1].pos.x == 40010 and plan[2].kind == "quest", "the plan keeps the data order")
eq(#K.npcPlan({}, cfg), 0, "no npcs: an empty plan")
eq(#K.npcPlan(nil, cfg), 0, "no data: an empty plan")
for _, k in ipairs({"apothecary", "gambler", "loot_buyer", "broker", "quest"}) do
	local found = false
	for _, x in ipairs(cfg.npcs.kinds) do found = found or x == k end
	check(found, "the config names the NPC kind " .. k)
end
local e = plan[1]
check(K.npcNeeded(e, {}, 40), "nobody stands there: placed")
check(not K.npcNeeded(e, {{name = "Veyra the Apothecary", pos = {x = 40030, y = 40000, z = 7}}}, 40), "the same NPC near: skipped")
check(K.npcNeeded(e, {{name = "Veyra the Apothecary", pos = {x = 40051, y = 40010, z = 7}}}, 40), "the same NPC far: placed")
check(K.npcNeeded(e, {{name = "Veyra the Apothecary", pos = {x = 40010, y = 40010, z = 6}}}, 40), "another floor: placed")
check(K.npcNeeded(e, {{name = "Loot Buyer", pos = {x = 40010, y = 40011, z = 7}}}, 40), "another NPC near: placed")
-- O991: a same-name NPC of a temple placer near the spot moves onto it, one on the spot stays
do
	local a1 = K.npcAction(e, {}, 40)
	check(a1 == "place", "npcAction: nobody near: place")
	local a2, i2 = K.npcAction(e, {{name = "Loot Buyer", pos = {x = 40010, y = 40011, z = 7}},
		{name = "Veyra the Apothecary", pos = {x = 40030, y = 40000, z = 7}}}, 40)
	check(a2 == "move" and i2 == 2, "npcAction: the same NPC 20 tiles off: move it")
	local a3, i3 = K.npcAction(e, {{name = "Veyra the Apothecary", pos = {x = 40030, y = 40000, z = 7}},
		{name = "Veyra the Apothecary", pos = {x = e.pos.x + 1, y = e.pos.y, z = 7}}}, 40)
	check(a3 == "keep" and i3 == 2, "npcAction: one beside the spot: keep")
	check(K.npcAction(e, {{name = "Veyra the Apothecary", pos = {x = 40051, y = 40010, z = 7}}}, 40) == "place",
		"npcAction: the same NPC far: place")
	check(K.npcAction(e, {{name = "Veyra the Apothecary", pos = {x = 40010, y = 40010, z = 6}}}, 40) == "place",
		"npcAction: another floor: place")
end

-- ---------------------------------------------------------------- O1030: the stalls of the city NPCs
do
	local d = deep(DATA)
	local temple = d.cities[1].temple
	d.shops = {
		{npc = "Iselde Varrow", city = d.cities[1].id, town = 2, trade = "trade", stall = "stall_iselde_varrow",
			at = {40030, 40002, 7}, talk = {{40029, 40004, 7}, {40030, 40004, 7}}, door = {40030, 40005, 7},
			sign = {40029, 40005, 7}, sign_id = 5346, text = "Câmbio da Conquista\nConquest Exchange"},
		{npc = "Keeper of Trials", city = d.cities[1].id, town = 2, at = {40040, 40002, 7}},
		{npc = "../evil", city = d.cities[1].id, town = 2, at = {40050, 40002, 7}},
		{npc = "Loot Buyer", city = d.cities[1].id, town = 2, at = {40030, 40002, 7}},
		{npc = "Pell Ashmere", city = d.cities[1].id, town = 2}}
	local ix = assert(K.index(d, cfg))
	eq(#ix.shops, 2, "the stall plan: a file name, a position, one NPC a spot")
	local s1 = ix.shops[1]
	check(s1.name == "Iselde Varrow" and s1.pos.x == 40030 and #s1.talk == 2 and s1.talk[2].x == 40030, "a stall keeps its spot and talk tiles")
	check(s1.sign and s1.sign.x == 40029 and s1.signId == 5346 and s1.text:find("Conquest Exchange", 1, true), "a stall keeps its sign")
	check(ix.shops[2].sign == nil, "a stall without a sign in the data writes none")
	check(K.same(s1.temple, K.pos(temple)), "a stall knows its city's temple")
	check(K.shopFor(ix, "iselde varrow", temple) == s1, "shopFor: by the temple, without case")
	check(K.shopFor(ix, "Keeper of Trials", nil, 2) == ix.shops[2], "shopFor: by the town id")
	check(K.shopFor(ix, "Keeper of Trials", nil, 3) == nil, "shopFor: another town has no stall")
	check(K.shopFor(ix, "Iselde Varrow", {x = 1, y = 2, z = 7}) == nil, "shopFor: another temple has no stall")
	check(K.shopFor(ix, "Loot Buyer", temple) == nil, "shopFor: an NPC without a stall")
	check(K.shopFor(nil, "Iselde Varrow", temple) == nil and #(K.index(deep(DATA), cfg).shops) == 0, "no data: no stall")
	check(type(cfg.npcs.shopRadius) == "number" and cfg.npcs.shopRadius >= cfg.npcs.radius, "the stall search radius")
end

-- F6: the Pathwarden's stall, sign and NPC stay out while the Wandering Paths are off
do
	local d = deep(DATA)
	d.shops = {
		{npc = "Pathwarden", city = d.cities[1].id, town = 2, trade = "lore", stall = "stall_pathwarden",
			at = {40030, 40002, 7}, sign = {40029, 40005, 7}, sign_id = 5334, text = "Guia das Sendas Errantes"},
		{npc = "Iselde Varrow", city = d.cities[1].id, town = 2, at = {40040, 40002, 7}}}
	eq(#assert(K.index(deep(d), cfg)).shops, 2, "F6: the Pathwarden's stall with the paths on")
	local ix = assert(K.index(d, cfg, {Pathwarden = true}))
	check(#ix.shops == 1 and ix.shops[1].name == "Iselde Varrow", "F6: no Pathwarden stall or sign with the paths off")
	check(K.shopFor(ix, "Pathwarden", nil, 2) == nil, "F6: no stall spot for the Pathwarden with the paths off")
	local wp = dofile("data/scripts/chaos/wandering_paths_config.lua")
	check(wp.enabled == true, "F6: the Wandering Paths ship on")
end

-- ---------------------------------------------------------------- act quests (phase 2)
do
	local d = deep(DATA)
	d.npcs = {{kind = "quest", npc = "Warden Ysolde", at = {40060, 40500, 7}, city = "brenmoor"},
		{kind = "quest", npc = "Warden Ysolde", at = {40160, 40500, 7}, city = "ostenvale"}}
	local qi = assert(K.index(d, cfg))
	local Q = cfg.quests
	check(Q.enabled, "the act quests ship on")
	local mq = dofile("data/scripts/chaos/mainquest_config.lua")
	local keys = {}
	for _, ch in ipairs(mq.chapters) do keys[ch.key] = true end
	for i, k in ipairs(Q.chapters) do
		check(keys[k], "chapter " .. i .. " of the acts is a chapter of the main quest: " .. k)
	end
	check(keys[Q.endgame], "the endgame chapter is a chapter of the main quest")
	eq(#Q.chapters, 7, "seven acts take the seven chapters before the endgame")
	eq(K.chapterOf(Q, qi.acts[1]), "cinderborn", "the prologue is chapter 1")
	eq(K.chapterOf(Q, {index = 9}), "beyond", "an act past the seventh is the endgame")
	check(mq.campaign and mq.campaign.replaced, "the old main quest rests on a campaign map")
	local pro = qi.actById.prologo
	local g = K.questGiver(qi, pro)
	check(g and g.name == "Warden Ysolde" and g.pos.x == 40060 and g.city == "Acampamento de Brenmoor", "the prologue's giver: the city that serves it")
	local st = K.questSteps(qi, pro, {kills = 5})
	-- the guide targets (questguide.lua source "campaign")
	do
		local T = K.questTarget
		local t = T(qi, pro, st[1], {x = 40050, y = 40500, z = 7})
		check(t and t.pos.x == 40060 and t.n == "Warden Ysolde", "guide: the quest giver")
		t = T(qi, pro, st[2], {x = 40050, y = 40500, z = 7})
		check(t and t.pos.x == 40005 and t.pos.y == 40005, "guide: a kill zone's start from the city")
		eq(T(qi, pro, st[2], {x = 40010, y = 40010, z = 7}), nil, "guide: nothing inside the kill zone")
		t = T(qi, pro, st[3], {x = 40010, y = 40110, z = 7})
		check(t and t.pos.y == 40105, "guide: the reach zone in the character's instance")
		t = T(qi, pro, st[#st], {x = 40110, y = 40210, z = 7})
		check(t and t.pos.x == 40135 and t.pos.y == 40215 and t.pos.z == 8, "guide: the boss in the character's instance")
		-- O1207: the boss stands one floor down: the way leads over the stairs, not to the ground above the boss
		do
			local dw = deep(d)
			dw.zones[2].stairs = {{down = {40120, 40020, 7}, up = {40120, 40020, 8}, room = {40115, 40008, 40142, 40025}}}
			local wi = assert(K.index(dw, cfg))
			local function way(hx, hy, hz, gx, gy, gz)
				local p, dir = K.wayTo(wi, {x = hx, y = hy, z = hz}, {x = gx, y = gy, z = gz})
				return p and string.format("%d,%d,%d %s", p.x, p.y, p.z, dir) or "straight"
			end
			eq(way(40130, 40010, 7, 40135, 40015, 8), "40120,40020,7 down", "way: right above the boss, the stairs")
			eq(way(40050, 40500, 7, 40135, 40015, 8), "40120,40020,7 down", "way: from the city, the stairs")
			eq(way(40125, 40015, 8, 40135, 40015, 8), "straight", "way: on the boss's floor, the boss")
			eq(way(40110, 40210, 7, 40135, 40215, 8), "40120,40220,7 down", "way: the stairs of the character's instance")
			eq(way(40135, 40015, 8, 40060, 40500, 7), "40120,40020,8 up", "way: out of the depth, the stairs up")
			eq(way(40135, 40015, 8, 40105, 40005, 7), "40120,40020,8 up", "way: up to the open floor of the same hunt")
			eq(way(40103, 40003, 8, 40135, 40015, 8), "40120,40020,7 down", "way: a cave beside the depth is not the boss's floor")
			eq(way(40110, 40010, 7, 40060, 40500, 7), "straight", "way: two places on the open floor")
			check(K.wayTo(qi, {x = 40130, y = 40010, z = 7}, {x = 40135, y = 40015, z = 8}) == nil, "way: a world without stairs data")
			check(K.wayTo(wi, nil, nil) == nil, "way: no positions")
		end
		local a1 = qi.actById.ato1
		local s1 = K.questSteps(qi, a1, {kills = 5})
		t = T(qi, a1, s1[1], {x = 40110, y = 40010, z = 7})
		check(t and t.pos.x == 40145 and t.pos.y == 40030, "guide: the act gate while still in the act before")
		t = T(qi, a1, s1[1], {x = 40150, y = 40500, z = 7})
		check(t and t.pos.x == 40160, "guide: the giver once past the gate")
		-- O974: a world with no gate: the talk step points at the act's entry while in the act before
		local de = deep(d)
		de.gates = nil
		de.entries = {{id = "prologo_to_ato1", act = "ato1", from_act = "prologo", at = {40147, 40031, 7},
			sign = {40148, 40033, 7}, sign_id = 1438, text = "Ato I: nível 15-80"}}
		local qe = assert(K.index(de, cfg))
		eq(#qe.gates, 0, "an O974 world: no gate")
		check(qe.entries[1] and qe.entries[1].text == "Ato I: nível 15-80" and qe.entries[1].sign.y == 40033,
			"the act entry and its sign are read")
		t = T(qe, qe.actById.ato1, s1[1], {x = 40110, y = 40010, z = 7})
		check(t and t.pos.x == 40147 and t.pos.y == 40031, "guide: the act's entry while still in the act before")
		-- an act without a city (acts I, IV and VI of the example) is served by the city of the act before: its giver
		-- stands behind the entry, so the guide points at her from the act before and from past the entry alike
		local dn = deep(de)
		dn.acts[2].city = nil
		dn.cities[2] = nil
		dn.cities[1].serves = {"prologo", "ato1"}
		dn.zones[3].hub = "brenmoor"
		dn.npcs = {{kind = "quest", npc = "Warden Ysolde", at = {40060, 40500, 7}, city = "brenmoor"}}
		local qn = assert(K.index(dn, cfg))
		local sn = K.questSteps(qn, qn.actById.ato1, {kills = 5})
		check(sn[1].kind == "talk" and sn[1].city == "Acampamento de Brenmoor" and sn[1].cityAct == "prologo",
			"an act without a city: the talk step names the city of the act before")
		t = T(qn, qn.actById.ato1, sn[1], {x = 40110, y = 40010, z = 7})
		check(t and t.pos.x == 40060 and t.pos.y == 40500 and t.n == "Warden Ysolde",
			"guide: a giver behind the entry, from the act before: the giver, not the entry")
		t = T(qn, qn.actById.ato1, sn[1], {x = 40170, y = 40060, z = 7})
		check(t and t.pos.x == 40060 and t.n == "Warden Ysolde", "guide: a giver behind the entry, past the entry: the giver")
		local dbad = deep(de)
		dbad.entries[1].act = "nowhere"
		check(K.index(dbad, cfg) == nil, "an entry of an unknown act is refused")
		eq(T(qi, a1, nil, {x = 1, y = 1, z = 7}), nil, "guide: no step")
	end
	local kinds = {}
	for _, x in ipairs(st) do kinds[#kinds + 1] = x.kind .. (x.zone and (":" .. x.zone.id) or "") end
	eq(table.concat(kinds, " "), "talk kill:chamas reach:poco boss", "the prologue's steps: giver, hunt zones, the boss zone, the boss")
	eq(st[2].count, 5, "the kill count of the config")
	eq(st[#st].name, "The Well Ghoul", "the boss step names the act boss")
	local a1 = K.questSteps(qi, qi.actById.ato1, Q)
	eq(a1[1].pos.x, 40160, "act I's giver stands in Ostenvale")
	eq(#K.questSteps(qi, qi.actById.ato5, Q), 2, "an act no city serves: no talk step (reach, boss)")
	-- O1031: the mark over the act's giver: gold ! before the talk, grey ? while the act runs, none without a giver
	do
		local m = K.npcMarks(qi, pro, st, 0)
		check(#m == 1 and m[1].npc == "Warden Ysolde" and m[1].mark == "new", "marks: a fresh act, gold ! over its giver")
		eq(K.npcMarks(qi, pro, st, 1)[1].mark, "new", "marks: step 1 is the talk")
		eq(K.npcMarks(qi, pro, st, 2)[1].mark, "progress", "marks: the kill step, grey ?")
		eq(K.npcMarks(qi, pro, st, #st)[1].mark, "progress", "marks: the boss step, grey ?")
		eq(#K.npcMarks(qi, pro, st, #st + 1), 0, "marks: past the last step, none")
		eq(#K.npcMarks(qi, qi.actById.ato5, K.questSteps(qi, qi.actById.ato5, Q), 1), 0, "marks: an act with no giver, none")
		-- the gold "!" over the monsters of a step (O1251, owner 2026-12-28)
		local kill
		for _, s in ipairs(st) do kill = kill or (s.kind == "kill" and s) end
		eq(#K.questMobs(qi, nil, "Boss", {x = 1, y = 1, z = 7}), 0, "quest monsters: no step, none")
		eq(#K.questMobs(qi, kill, "Boss", {x = 1, y = 1, z = 7}), 0, "quest monsters: a kill step outside its zone, none")
		eq(K.questMobs(qi, st[#st], "Boss", {x = 1, y = 1, z = 7})[1], "Boss", "quest monsters: the act boss")
		eq(#K.questMobs(qi, st[1], "Boss", {x = 1, y = 1, z = 7}), 0, "quest monsters: a talk step, none")
		eq(#K.npcMarks(qi, nil, st, 1), 0, "marks: no act, none")
	end
	eq(K.currentAct(qi, 0).id, "prologo", "a new character plays the prologue")
	eq(K.currentAct(qi, 1).id, "ato1", "the prologue done: act I")
	check(K.currentAct(qi, 7) == nil, "every act done: no act")
	local near, open = false, {}
	local probe = {near = function() return near end, unlocked = function(z) return open[z.id] end}
	local i, done, fin = K.questAdvance(pro, st, {step = 0, kills = 0, bosses = 0}, probe)
	check(i == 1 and #done == 0 and not fin, "nothing done: step 1")
	near = true
	i, done = K.questAdvance(pro, st, {step = 1, kills = 9, bosses = 0}, probe)
	-- the kills counted before the talk step are not the kill step's: the count starts at 0 after a step
	check(i == 2 and #done == 1, "the giver spoken to: step 2, the count starts again")
	i = K.questAdvance(pro, st, {step = 2, kills = 4, bosses = 0}, probe)
	eq(i, 2, "4 of 5 kills: still step 2")
	open.poco = true
	i, done, fin = K.questAdvance(pro, st, {step = 2, kills = 5, bosses = 1}, probe)
	check(i == 5 and #done == 3 and fin, "kills done, the zone reached, the boss bit: finished in one look")
	i, done, fin = K.questAdvance(pro, st, {step = 4, kills = 0, bosses = 2}, probe)
	check(i == 4 and not fin, "another act's boss bit does not count")
	check(K.killCounts(qi, st[2], {x = 40005, y = 40005, z = 7}), "a kill in the zone's copy counts")
	eq(K.questMobs(qi, st[2], "Boss", {x = 40005, y = 40005, z = 7})[1], "*", "quest monsters: every monster inside the zone")
	check(not K.killCounts(qi, st[2], {x = 40105, y = 40005, z = 7}), "a kill in another zone does not")
	check(not K.killCounts(qi, st[3], {x = 40005, y = 40005, z = 7}), "a kill on a step that is no kill step does not")
	for _, x in ipairs(st) do
		local key, args = K.questLine(x, 2)
		check(cfg.messages[key] ~= nil and #args >= 1, "a message for the step " .. x.kind)
		check(pcall(string.format, cfg.messages[key], (table.unpack or unpack)(args)), "the step line formats: " .. x.kind)
	end
	eq(cfg.storage.bosses, 5, "+5 act bosses")
	eq(cfg.storage.step, 6, "+6 quest step")
	eq(cfg.storage.kills, 7, "+7 quest kills")
end

-- ---------------------------------------------------------------- level bands and the journal (owner 2026-12-15)
do
	local d = deep(DATA)
	d.npcs = {{kind = "quest", npc = "Warden Ysolde", at = {40060, 40500, 7}, city = "brenmoor"}}
	local qi = assert(K.index(d, cfg))
	local varn, chamas, poco = qi.zoneById.varn, qi.zoneById.chamas, qi.zoneById.poco
	local pro = qi.actById.prologo
	eq(select(1, K.band(varn)) .. "-" .. select(2, K.band(varn)), "15-35", "the band of a zone")
	eq(K.band({level = {0, 0}}), nil, "no band")
	eq(K.band(nil), nil, "no zone, no band")
	local lo, hi = K.actBand(pro)
	eq(lo .. "-" .. hi, "1-15", "the band of an act: its zones' lowest lo and highest hi")
	eq(K.actBand({zones = {}}), nil, "an act with no band")
	eq(K.zoneAt(qi, {x = 40005, y = 40005, z = 7}), chamas, "the zone of a position")
	eq(K.zoneAt(qi, {x = 40005, y = 40105, z = 7}), chamas, "the zone of a position in another copy")
	eq(K.zoneAt(qi, {x = 1, y = 1, z = 7}), nil, "outside every zone")
	-- the zone of a step: the kill and reach steps' own, the boss's zone, none for the talk
	local st = K.questSteps(qi, pro, {kills = 5})
	eq(K.stepZone(pro, st[1]), nil, "the talk step has no zone")
	eq(K.stepZone(pro, st[2]), chamas, "the kill step's zone")
	eq(K.stepZone(pro, st[3]), poco, "the reach step's zone")
	eq(K.stepZone(pro, st[#st]), poco, "the boss step: the zone that holds the boss")
	eq(K.stepZone(pro, nil), nil, "no step")
	-- once a zone and a session
	local memo = K.hintLogin(nil, 1000, 900)
	lo, hi = K.levelHint(memo, varn, 10)
	eq(lo and (lo .. "-" .. hi), "15-35", "below the band: told")
	eq(K.levelHint(memo, varn, 10), nil, "told once a zone")
	eq(K.levelHint(memo, chamas, 3), nil, "within the band: nothing")
	eq(K.levelHint(memo, chamas, 9), nil, "above the band: nothing")
	eq(K.levelHint(memo, poco, 10), nil, "at the band's lo: nothing")
	eq(K.levelHint(memo, {name = "Nowhere", level = {0, 0}, id = "x"}, 1), nil, "a zone with no band: nothing")
	K.hintLogout(memo, 2000)
	memo = K.hintLogin(memo, 2000 + 900, 900)
	eq(K.levelHint(memo, varn, 10), nil, "a reconnect within the gap: the same session")
	K.hintLogout(memo, 3000)
	memo = K.hintLogin(memo, 3000 + 901, 900)
	check(K.levelHint(memo, varn, 10) ~= nil, "a login after the gap: a new session")
	eq(K.levelHint(nil, varn, 10), nil, "no memory: nothing")
	local memos = {a = {seen = {}, leftAt = 100}, b = {seen = {}, leftAt = 1000}, c = {seen = {}}}
	K.hintSweep(memos, 1100, 900)
	check(memos.a == nil and memos.b ~= nil and memos.c ~= nil, "sweep: only the memos gone longer than the gap")
	check(cfg.levelHint.enabled and cfg.levelHint.sessionGapSec >= 60, "the band warning ships on")
	-- the words (owner 2026-12-18): the act names in English, the boss's article in lower case inside a sentence
	eq(K.actLabel(pro, true), "Prólogo", "pt-BR: the act's name")
	eq(K.actLabel(pro, false), "Prologue", "English: Prologue")
	eq(K.actLabel(qi.actById.ato5, false), "Act V", "English: Act V")
	eq(K.actLabel({name = "The Forge"}, false), "The Forge", "another name stays")
	eq(K.midName("The Well Ghoul"), "the Well Ghoul", "English article in lower case")
	eq(K.midName("O Carniçal do Poço"), "o Carniçal do Poço", "pt-BR article in lower case")
	eq(K.midName("Grael"), "Grael", "no article: the name stays")
	eq(K.midName("Ostenvale"), "Ostenvale", "a name that starts like an article stays")
	eq(cfg.npcNames["Warden Ysolde"].pt, "a Guardiã Ysolde", "the quest giver's pt-BR name")
	-- the tracker row: the band line as its hint, no skip line
	local v = K.trackerView(pro, st, 2, 3, "Quest: slay", nil, "Campaign", "Cinder-Born", nil, "Brenmoor em chamas: band")
	eq(v.rows[1].hint, "Brenmoor em chamas: band", "tracker: the band line")
	check(v.noSkip == true, "tracker: the act quest has no skip line")
	eq(K.trackerView(pro, st, 2, 3, "x", nil, "Campaign", nil, nil).rows[1].hint, "Prólogo", "tracker: no band, the act's name")
	-- the page: the band line replaces "(level N)", the act's label is the intro, no Go and no Skip
	local stepsOf = function(a) return K.questSteps(qi, a, {kills = 5}) end
	local lines = function(a, s) return s.kind end
	local page = K.questState(qi, 0, 2, stepsOf, lines, nil, {
		hint = function(a, s) local z = K.stepZone(a, s) return z and (z.name .. " band") or nil end,
		label = function(a) return K.actLabel(a, false) end})
	check(page.noGo == true, "page: no Go and no Skip")
	eq(page.chapters[1].intro, "Prologue", "page: the act's label")
	eq(page.steps[2].hint, "Brenmoor em chamas band", "page: the step's band line")
	eq(page.steps[2].level, 0, "page: a step with a band line shows no level of its own")
	eq(page.steps[1].hint, "Prologue", "page: the talk step without a band line: the act's label")
	local plain = K.questState(qi, 0, 2, stepsOf, lines, nil)
	eq(plain.steps[2].hint, "Prólogo", "page without opts: the act's name")
	eq(plain.steps[2].level, st[2].level or 0, "page without opts: the step's level")
	-- the words of the band, pt-BR and English: "Fortaleza do Dízimo: nível recomendado 55 a 80"
	local pt = dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
	eq(string.format(pt[cfg.messages.levelHint], "Fortaleza do Dízimo", 55, 80), "Fortaleza do Dízimo: nível recomendado 55 a 80",
		"the band in pt-BR")
	eq(string.format(cfg.messages.levelHint, "Fortaleza do Dízimo", 55, 80), "Fortaleza do Dízimo: recommended level 55 to 80",
		"the band in English")
end

-- ---------------------------------------------------------------- instances
do
	local icfg = cfg.instances
	check(icfg and icfg.enabled and icfg.openShare > 0 and icfg.openShare <= 1 and icfg.closeAfterSec >= 60,
		"instances config")
	local L = K.layer(idx, "prologo")
	eq(#L.copies, 3, "the prologue has three instances")
	eq(L.cap, 2, "an instance holds the copy cap")
	eq(#L.byCopy[1], 2, "an instance is every zone of the act")
	eq(K.layer(idx, "nope"), nil, "no layer of an unknown act")
	local st = K.newInstances(L)
	check(st.open[0] and not st.open[1], "only the first instance is open at the start")
	-- counts over the whole act: one player in chamas copy 0, one in poco copy 0
	local lc = K.layerCounts(idx, "prologo", {{x = 40005, y = 40005, z = 7, id = 1}, {x = 40105, y = 40005, z = 7, id = 2},
		{x = 40105, y = 40105, z = 7, id = 3}})
	eq(lc[0], 2, "two players in instance 1 over its two zones")
	eq(lc[1], 1, "one in instance 2")
	-- crowded: the next opens
	local op, cl = K.instanceTick(L, st, {[0] = 2}, 1000, icfg)
	eq(op[1], 1, "instance 2 opens when the open one is near its cap")
	eq(#cl, 0, "nothing closes while one opens")
	op = K.instanceTick(L, st, {[0] = 2, [1] = 0}, 1001, icfg)
	eq(#op, 0, "no third while the second has room")
	-- the second stays empty: it closes after closeAfterSec
	op, cl = K.instanceTick(L, st, {[0] = 1}, 1000 + icfg.closeAfterSec - 1, icfg)
	eq(#cl, 0, "an empty instance waits")
	op, cl = K.instanceTick(L, st, {[0] = 1}, 1000 + icfg.closeAfterSec, icfg)
	eq(cl[1], 1, "an empty instance closes after closeAfterSec")
	check(not st.open[1], "closed")
	-- a player keeps it open
	K.instanceTick(L, st, {[0] = 2}, 5000, icfg)
	check(st.open[1], "opened again")
	K.instanceTick(L, st, {[0] = 2, [1] = 1}, 5000 + icfg.closeAfterSec * 2, icfg)
	check(st.open[1], "a player keeps it open")
	-- the first never closes
	local s2 = K.newInstances(L)
	K.instanceTick(L, s2, {}, 99999, icfg)
	check(s2.open[0], "the first instance never closes")
	eq(K.openNext(L, s2, 1), 1, "an entry opens the lowest closed instance")
	-- closed instances: no copy choice there, no spawn there
	local s3 = K.newInstances(L)
	eq(K.chooseCopy(poco, {[0] = 1}, {}, s3.open).copy, 0, "only the open instance")
	eq(K.chooseCopy(poco, {[0] = 2}, {2}, s3.open), nil, "the open one full and the party's closed: none")
	check(K.inClosed(idx, {prologo = s3}, {x = 40105, y = 40105, z = 7}), "a tile of a closed instance")
	check(not K.inClosed(idx, {prologo = s3}, {x = 40105, y = 40005, z = 7}), "a tile of the open one")
	check(not K.inClosed(idx, {}, {x = 40105, y = 40105, z = 7}), "no state: never closed")
	-- the picker
	s3.open[1], s3.open[2] = true, true
	local rows = K.instanceRows(L, s3, {[0] = 2, [1] = 1}, 0, icfg)
	eq(#rows, 3, "a row an open instance")
	eq(rows[1].lv, "high", "full is high")
	eq(rows[2].lv, "medium", "half is medium")
	eq(rows[3].lv, "low", "empty is low")
	eq(rows[1].here, true, "the current instance is marked")
	eq(K.crowd(5, 50, icfg), "low", "5 of 50 low")
	eq(K.crowd(30, 50, icfg), "medium", "30 of 50 medium")
	eq(K.crowd(45, 50, icfg), "high", "45 of 50 high")
	eq(K.pickInstance(L, s3, {[0] = 2, [1] = 1}, "fewest", 0), 2, "fewest players")
	eq(K.pickInstance(L, s3, {[0] = 1, [1] = 1, [2] = 0}, "most", 2), 0, "most players with room, ties: the lower")
	eq(K.pickInstance(L, s3, {[0] = 2, [1] = 1}, "most", 2), 1, "most players passes a full one")
	local c, why = K.pickInstance(L, s3, {}, 0, 0)
	eq(why, "same", "the current instance is refused")
	s3.open[2] = nil
	c, why = K.pickInstance(L, s3, {}, 2, 0)
	eq(why, "closed", "a closed instance is refused")
	c, why = K.pickInstance(L, s3, {[1] = 2}, 1, 0)
	eq(why, "full", "a full instance is refused")
	c, why = K.pickInstance(L, s3, {[1] = 2}, "fewest", 0)
	eq(why, "full", "no open instance with room")
	local to = K.shift(poco, {x = 40110, y = 40012, z = 8}, 0, 2)
	check(to.x == 40110 and to.y == 40212 and to.z == 8, "the step keeps the relative position")
	eq(K.shift(poco, {x = 1, y = 1, z = 7}, 0, 9), nil, "no shift to an unknown instance")
	for _, k in ipairs({"instGo", "instSame", "instFull", "instClosed", "instWhere", "instOpened"}) do
		check(cfg.messages[k] ~= nil, "instance message " .. k)
	end
end

-- ---------------------------------------------------------------- staff report
local lines = K.report(idx, {poco = {[0] = 2, [1] = 1}})
eq(#lines, 3, "one line an act")
check(lines[1]:find("Poço de Brenmoor [c0 2/2, c1 1/2, c2 0/2] 3/6", 1, true) ~= nil, "copy counts: " .. lines[1])
check(lines[3]:find("Trono sem Rosto [c0 0/50] 0/50", 1, true) ~= nil, "an empty zone: " .. lines[3])

-- ---------------------------------------------------------------- O1052: the post-campaign acts (the Confins)
do
	local D = deep(DATA)
	D.acts[#D.acts + 1] = {id = "confins1", name = "Capítulo I", cont = "confins", city = "marco", zones = {"costa", "fenda"}, post = true}
	D.acts[#D.acts + 1] = {id = "confins2", name = "Capítulo II", cont = "confins", city = "marco", zones = {"vale"}, post = true}
	D.zones[#D.zones + 1] = {id = "costa", name = "Costa Partida", act = "confins1", hub = "marco", level = {400, 450},
		start = {40405, 40005, 7}, copies = copies("costa", 2, 50, 40400, 40000)}
	D.zones[#D.zones + 1] = {id = "fenda", name = "Fenda Rubra", act = "confins1", hub = "marco", level = {550, 600},
		start = {40505, 40005, 7}, boss = {name = "Vharzul the Verdant Eye", at = {40535, 40015, 7}},
		copies = copies("fenda", 2, 50, 40500, 40000)}
	D.zones[#D.zones + 1] = {id = "vale", name = "Vale", act = "confins2", hub = "marco", level = {600, 800},
		start = {40605, 40005, 7}, copies = copies("vale", 2, 50, 40600, 40000)}
	local px = K.index(D, cfg)
	check(px ~= nil, "an index with post-campaign acts")
	eq(px.lastAct.id, "ato5", "the campaign's last act is the last act that is not post")
	check(px.actById.confins1.post and not px.actById.ato5.post, "post flags")
	eq(px.actBoss.confins1, "Vharzul the Verdant Eye", "a post act's boss")
	-- sealed whatever `sealed` says (idx.open): the first opens after the campaign's last act, the next after its boss
	local ato5 = px.actById.ato5.index - 1
	local c1 = px.actById.confins1.index - 1
	check(px.open, "the campaign acts stay open (sealed = false)")
	local ok, boss = K.actOpen(px, "confins1", 0, false)
	check(not ok and boss == "Caelith", "chapter I is sealed until the campaign's last boss")
	check(K.actOpen(px, "confins1", K.setBit(0, ato5), false), "the last campaign boss opens chapter I")
	check(K.actOpen(px, "confins1", 0, true), "an account that finished the campaign skips into chapter I")
	ok, boss = K.actOpen(px, "confins2", K.setBit(0, ato5), true)
	check(not ok and boss == "Vharzul the Verdant Eye", "chapter II needs chapter I's boss, account skip or not")
	check(K.actOpen(px, "confins2", K.setBit(0, c1), false), "chapter I's boss opens chapter II")
	-- no quest on a post act: the campaign done means no current act
	local all = 0
	for i = 1, px.actById.ato5.index do
		all = K.setBit(all, i - 1)
	end
	check(K.currentAct(px, all) == nil, "no act quest after the campaign's last act")
	eq(K.currentAct(px, 0).id, "prologo", "the quest starts at the prologue")
	-- the window: g = 1 on post zones, never the account skip row of a post act
	local rows = K.waypointRows(px, function(z) return z.id == "costa" or z.id == "chamas" end, true)
	local byZ = {}
	for _, r in ipairs(rows) do
		byZ[r.z] = r
	end
	check(byZ.costa and byZ.costa.g == 1, "a post zone row carries g = 1")
	check(byZ.chamas and byZ.chamas.g == nil, "a campaign row carries no g")
	check(byZ.vale == nil, "no account skip row into a post act")
	local z, why = K.canGo(px, "vale", function() return false end, true, all)
	check(z == nil and why == "closed", "the account skip never opens a post waypoint")
	z, why, boss = K.canGo(px, "costa", function() return true end, false, 0)
	check(z == nil and why == "sealed" and boss == "Caelith", "a sealed chapter's waypoint")
	-- on foot: inside a sealed post zone -> its boss and the way back (the same copy of the act before's last zone)
	local sz, sb, back = K.sealedHere(px, {x = 40410, y = 40110, z = 7}, 0, false)
	check(sz and sz.id == "costa" and sb == "Caelith", "a sealed post zone on foot")
	check(back and back.x == 40305 and back.y == 40005, "sent back to the start of the act before's last zone")
	local asked = false
	check(K.sealedHere(px, {x = 40010, y = 40010, z = 7}, function() asked = true return 0 end, false) == nil and not asked,
		"a campaign zone is never sealed and the mask is not asked")
	check(K.sealedHere(px, {x = 40410, y = 40010, z = 7}, function() return K.setBit(0, ato5) end, false) == nil,
		"an open chapter")
	sz, sb, back = K.sealedHere(px, {x = 40610, y = 40110, z = 7}, K.setBit(0, ato5), true)
	check(sz and sz.id == "vale" and back and back.x == 40505 and back.y == 40105, "chapter II's way back keeps the copy")
	-- the account skip moves a character over campaign acts, never into a post act
	check(K.skipMask(px, 0, {x = 40410, y = 40010, z = 7}) == nil, "no skip into a post act")
end

-- audit regression: K.gatePass enforces act.post seal even when idx.open == true
do
	local ato5 = {id = "ato5", index = 1, name = "Ato 5"}
	local epilogue = {id = "epilogue", index = 2, name = "Epilogue", post = true}
	local postIdx = {
		open = true,
		acts = {ato5, epilogue},
		actById = {ato5 = ato5, epilogue = epilogue},
		actBoss = {ato5 = "Caelith"},
	}
	local gate = {from_act = "ato5", to_act = "epilogue"}
	eq(K.gatePass(postIdx, gate, 0, false), false, "K.gatePass enforces post-act seal even when idx.open is true")
	eq(K.gatePass(postIdx, gate, K.setBit(0, 0), false), true, "K.gatePass allows post-act once required act is done")
end

print(string.format("campaign_test: %d checks, %d failures", count, failures))
if failures > 0 then
	os.exit(1)
end
