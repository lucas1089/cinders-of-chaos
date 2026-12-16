-- Campaign gates, copies and waypoints (O965): pure rules, no engine calls (tests/campaign_test.lua). Numbers:
-- campaign_config.lua; engine glue: campaign.lua. server/README.md "Campaign gates, copies and waypoints (O965)".
--
-- The data is the table of data/lib/chaos_campaign.lua (tools/install_world.py writes it from <id>-campaign.json of
-- tools/world_campaign.py):
--   world, name, gate_block = {lo, hi}
--   acts   = {{id, name, cont, city, zones = {zone id, ...}}}                      in play order
--   zones  = {{id, name, act, hub, level = {lo, hi}, start = {x, y, z}, floors,
--              boss = {name, room = {x1, y1, x2, y2, z}, at} or nil,
--              copies = {{copy, area, dx, dy, box = {x1, y1, x2, y2}, start = {x, y, z}, cap}}}}   in play order
--   gates  = {{id, aid, kind = "hole" | "portal" | "passage", at = {x, y, z}, to = {x, y, z}, from = {x, y, z}, boss,
--              from_act, to_act, zone}}   (passage, O972: a tile of the foot path across the ridge between two acts;
--              from is the tile before it on the side of the act before, to the tile after it; worlds of O974 on have
--              none: every act is open on foot, owner 2026-12-11)
--   entries = {{id, act, from_act, at = {x, y, z}, sign = {x, y, z} or nil, sign_id, text}}   (O974: the end of the
--              open passage into an act and the sign there with its level band in pt-BR; it informs, it never refuses)
--   cities = {{id, name, act, cont, temple = {x, y, z}, serves = {act id}, waypoint = {x, y, z} or nil,
--              tp_portals = {{at = {x, y, z}, target = area id, kind = "zone" | ...}}}}
--   shops  = {{npc, city, town, trade, stall, at = {x, y, z}, talk = {{x, y, z}}, door, outside, sign = {x, y, z} or nil,
--              sign_id, text, placer}}   (O1030: every trading or service NPC of a city behind the counter of its own
--              stall in the market; `at` its spot, `talk` the tiles in front of the counter, the sign at the door)
-- Positions are {x, y, z} lists in the data; the core turns them into {x =, y =, z =}.
-- Lua 5.1 / LuaJIT and 5.3.

ChaosCampaignCore = ChaosCampaignCore or {}
local K = ChaosCampaignCore

local floor = math.floor

-- ---------------------------------------------------------------- small helpers
function K.pos(p)
	if type(p) ~= "table" then
		return nil
	end
	local x, y, z = tonumber(p.x or p[1]), tonumber(p.y or p[2]), tonumber(p.z or p[3])
	if not (x and y and z) then
		return nil
	end
	return {x = floor(x), y = floor(y), z = floor(z)}
end

function K.key(p)
	return p.x .. "," .. p.y .. "," .. p.z
end

function K.same(a, b)
	return a ~= nil and b ~= nil and a.x == b.x and a.y == b.y and a.z == b.z
end

-- bit i (0-based) of a non-negative number, in plain arithmetic (Lua 5.1 has no bit operators)
function K.hasBit(v, i)
	v = tonumber(v) or 0
	if v < 0 then
		return false
	end
	return floor(v / 2 ^ i) % 2 == 1
end

function K.setBit(v, i)
	v = tonumber(v) or 0
	if v < 0 then
		v = 0
	end
	if K.hasBit(v, i) then
		return floor(v)
	end
	return floor(v + 2 ^ i)
end

local function inBox(box, p)
	return p.x >= box[1] and p.x <= box[3] and p.y >= box[2] and p.y <= box[4]
end

local function lower(s)
	return type(s) == "string" and s:lower() or nil
end

-- ---------------------------------------------------------------- the index
-- -> idx or nil, error text. idx: acts (list, each with .index), actById, zones (list, .index, .copies with .box and
-- .start as positions), zoneById, areaToCopy[area] = {zone, copy}, gates, gateByAid, cities, cityById, actBoss[act id]
-- = boss name, bossNames[lower name] = true, lastAct, firstZoneOfAct[act id] = zone
function K.index(data, cfg)
	if type(data) ~= "table" then
		return nil, "no campaign data"
	end
	if type(data.acts) ~= "table" or type(data.zones) ~= "table" or #data.acts == 0 or #data.zones == 0 then
		return nil, "no acts or zones"
	end
	local idx = {world = data.world, name = data.name, acts = {}, actById = {}, zones = {}, zoneById = {}, areaToCopy = {},
		gates = {}, gateByAid = {}, cities = {}, cityById = {}, actBoss = {}, bossNames = {}, firstZoneOfAct = {},
		entries = {}, open = not (cfg and cfg.sealed)}
	local bitsMax = cfg and cfg.storage and (cfg.storage.waypointKeys * cfg.storage.bitsPerKey) or 90
	if #data.acts > 30 then
		return nil, "more than 30 acts (one storage bit each)"
	end
	if #data.zones > bitsMax then
		return nil, "more than " .. bitsMax .. " zones (one waypoint bit each)"
	end
	for i, a in ipairs(data.acts) do
		if type(a) ~= "table" or type(a.id) ~= "string" or idx.actById[a.id] then
			return nil, "act " .. i .. ": no id or the id twice"
		end
		local act = {id = a.id, name = a.name or a.id, cont = a.cont, city = a.city, index = i, zones = {}}
		idx.acts[i] = act
		idx.actById[a.id] = act
	end
	for i, z in ipairs(data.zones) do
		if type(z) ~= "table" or type(z.id) ~= "string" or idx.zoneById[z.id] then
			return nil, "zone " .. i .. ": no id or the id twice"
		end
		local act = idx.actById[z.act]
		if not act then
			return nil, "zone " .. z.id .. ": unknown act " .. tostring(z.act)
		end
		local zone = {id = z.id, name = z.name or z.id, act = z.act, hub = z.hub, index = i, start = K.pos(z.start),
			level = type(z.level) == "table" and {tonumber(z.level[1]) or 0, tonumber(z.level[2]) or 0} or {0, 0},
			copies = {}, byCopy = {}}
		if type(z.boss) == "table" and type(z.boss.name) == "string" then
			local room = z.boss.room
			zone.boss = {name = z.boss.name, at = K.pos(z.boss.at)}
			if type(room) == "table" and #room >= 5 then
				zone.boss.room = {tonumber(room[1]), tonumber(room[2]), tonumber(room[3]), tonumber(room[4]), tonumber(room[5])}
			end
			idx.bossNames[z.boss.name:lower()] = true
		end
		for _, c in ipairs(type(z.copies) == "table" and z.copies or {}) do
			local box, start = c.box, K.pos(c.start)
			if type(box) ~= "table" or #box < 4 or not start then
				return nil, "zone " .. z.id .. ": a copy without box or start"
			end
			local cp = {copy = tonumber(c.copy) or #zone.copies, area = c.area, dx = tonumber(c.dx) or 0, dy = tonumber(c.dy) or 0,
				box = {tonumber(box[1]), tonumber(box[2]), tonumber(box[3]), tonumber(box[4])}, start = start,
				cap = math.max(1, tonumber(c.cap) or 50), zone = zone}
			zone.copies[#zone.copies + 1] = cp
			zone.byCopy[cp.copy] = cp
			if type(c.area) == "string" then
				idx.areaToCopy[c.area] = cp
			end
		end
		if #zone.copies == 0 then
			return nil, "zone " .. z.id .. ": no copy"
		end
		zone.start = zone.start or zone.copies[1].start
		idx.zones[i] = zone
		idx.zoneById[z.id] = zone
		act.zones[#act.zones + 1] = zone
		if not idx.firstZoneOfAct[act.id] then
			idx.firstZoneOfAct[act.id] = zone
		end
	end
	for _, act in ipairs(idx.acts) do
		if #act.zones == 0 then
			return nil, "act " .. act.id .. ": no zone"
		end
	end
	local lo, hi = 47110, 47129
	if cfg and cfg.gateBlock then
		lo, hi = cfg.gateBlock[1], cfg.gateBlock[2]
	end
	for i, g in ipairs(type(data.gates) == "table" and data.gates or {}) do
		local aid = tonumber(g.aid)
		if not aid or aid < lo or aid > hi or idx.gateByAid[aid] then
			return nil, "gate " .. i .. ": action id " .. tostring(g.aid) .. " outside " .. lo .. "-" .. hi .. " or twice"
		end
		if not idx.actById[g.from_act] then
			return nil, "gate " .. tostring(g.id) .. ": unknown act " .. tostring(g.from_act)
		end
		local kind = (g.kind == "portal" or g.kind == "passage") and g.kind or "hole"
		local gate = {id = g.id, aid = aid, kind = kind, at = K.pos(g.at), to = K.pos(g.to), from = K.pos(g["from"]),
			boss = g.boss, from_act = g.from_act, to_act = g.to_act, zone = g.zone}
		if not (gate.at and gate.to) or (kind == "passage" and not gate.from) then
			return nil, "gate " .. tostring(g.id) .. ": no position"
		end
		idx.gates[#idx.gates + 1] = gate
		idx.gateByAid[aid] = gate
		if type(g.boss) == "string" then
			idx.actBoss[g.from_act] = g.boss
		end
	end
	-- O974: the entries of the acts (the open passage's end and its sign)
	for i, e in ipairs(type(data.entries) == "table" and data.entries or {}) do
		if not idx.actById[e.act] then
			return nil, "entry " .. i .. ": unknown act " .. tostring(e.act)
		end
		local en = {id = e.id, act = e.act, from_act = e.from_act, at = K.pos(e.at)}
		if not en.at then
			return nil, "entry " .. tostring(e.id) .. ": no position"
		end
		if K.pos(e.sign) and type(e.text) == "string" and e.text ~= "" then
			en.sign, en.signId, en.text = K.pos(e.sign), tonumber(e.sign_id), e.text
		end
		idx.entries[#idx.entries + 1] = en
	end
	-- an act without a gate after it (the last act): the boss of its last zone with a boss
	for _, act in ipairs(idx.acts) do
		if not idx.actBoss[act.id] then
			for i = #act.zones, 1, -1 do
				if act.zones[i].boss then
					idx.actBoss[act.id] = act.zones[i].boss.name
					break
				end
			end
		end
	end
	idx.lastAct = idx.acts[#idx.acts]
	for i, c in ipairs(type(data.cities) == "table" and data.cities or {}) do
		if type(c) == "table" and type(c.id) == "string" then
			local city = {id = c.id, name = c.name or c.id, act = c.act, cont = c.cont, temple = K.pos(c.temple),
				waypoint = K.pos(c.waypoint), serves = type(c.serves) == "table" and c.serves or {}, portals = {}, index = i}
			for _, tp in ipairs(type(c.tp_portals) == "table" and c.tp_portals or {}) do
				local at, cp = K.pos(tp.at), type(tp.target) == "string" and idx.areaToCopy[tp.target] or nil
				if at and cp and (tp.kind == nil or tp.kind == "zone") then
					city.portals[#city.portals + 1] = {at = at, zone = cp.zone, copy = cp.copy}
				end
			end
			idx.cities[#idx.cities + 1] = city
			idx.cityById[c.id] = city
		end
	end
	idx.npcs = K.npcPlan(data, cfg)
	idx.shops = K.shopPlan(data, idx)
	return idx
end

-- ---------------------------------------------------------------- city NPCs (phase 2)
-- the NPCs of our own files the server places at startup on the spots of the data (`npcs`: {kind, npc, at, city}):
-- kinds of cfg.npcs.kinds only (the Guia das Sendas, kind wandering_paths, is wandering_paths.lua's), an NPC name made
-- of letters, spaces and apostrophes (a data/npc/<name>.xml), one entry a spot -> {{name, kind, city, pos}} in data order
function K.npcPlan(data, cfg)
	local kinds = {}
	for _, k in ipairs(cfg and cfg.npcs and cfg.npcs.kinds or {}) do
		kinds[k] = true
	end
	local out, seen = {}, {}
	for _, n in ipairs(type(data) == "table" and type(data.npcs) == "table" and data.npcs or {}) do
		local pos = type(n) == "table" and K.pos(n.at) or nil
		local name = type(n) == "table" and n.npc or nil
		if pos and kinds[n.kind] and type(name) == "string" and name:match("^[%a][%a '%-]*$") and not seen[K.key(pos)] then
			seen[K.key(pos)] = true
			out[#out + 1] = {name = name, kind = n.kind, city = n.city, pos = pos}
		end
	end
	return out
end

-- O1030: the stalls of the data -> {{name, city, town, trade, stall, pos, talk = {pos}, sign, signId, text, temple}} in
-- data order: an NPC name of letters, spaces and apostrophes, one entry a spot. temple: the city's temple (idx.cityById)
function K.shopPlan(data, idx)
	local out, seen = {}, {}
	for _, s in ipairs(type(data) == "table" and type(data.shops) == "table" and data.shops or {}) do
		local pos = type(s) == "table" and K.pos(s.at) or nil
		local name = type(s) == "table" and s.npc or nil
		if pos and type(name) == "string" and name:match("^[%a][%a '%-]*$") and not seen[K.key(pos)] then
			seen[K.key(pos)] = true
			local talk = {}
			for _, t in ipairs(type(s.talk) == "table" and s.talk or {}) do
				talk[#talk + 1] = K.pos(t)
			end
			local city = idx and idx.cityById and idx.cityById[s.city]
			local e = {name = name, city = s.city, town = tonumber(s.town), trade = s.trade, stall = s.stall, pos = pos,
				talk = talk, temple = city and city.temple or nil}
			if K.pos(s.sign) and type(s.text) == "string" and s.text ~= "" then
				e.sign, e.signId, e.text = K.pos(s.sign), tonumber(s.sign_id), s.text
			end
			out[#out + 1] = e
		end
	end
	return out
end

-- O1030: the stall of an NPC for a placer that asks by its temple or its town id (npc_place.lua, trials.lua) -> the
-- entry or nil. The name is matched without case
function K.shopFor(idx, name, temple, townId)
	if type(idx) ~= "table" or type(name) ~= "string" then
		return nil
	end
	local want = name:lower()
	for _, e in ipairs(idx.shops or {}) do
		if e.name:lower() == want and ((temple and e.temple and K.same(K.pos(temple), e.temple))
				or (townId and e.town == tonumber(townId))) then
			return e
		end
	end
	return nil
end

-- one NPC of the plan is placed unless an NPC of the same name already stands within `radius` tiles on its floor (the
-- per-temple placements of item_prices.lua, professions.lua, gamble.lua, factions.lua). standing: {{name, pos}}
function K.npcNeeded(entry, standing, radius)
	radius = radius or 0
	for _, s in ipairs(standing or {}) do
		local p = s.pos
		if s.name == entry.name and p and p.z == entry.pos.z and math.abs(p.x - entry.pos.x) <= radius and
			math.abs(p.y - entry.pos.y) <= radius then
			return false
		end
	end
	return true
end

-- O991: what to do with a campaign NPC spot -> "keep" (one of the same name stands on the spot or beside it),
-- "move", i (the nearest of the same name within radius stands elsewhere: a placer of its own put it at the
-- temple; the bots and the city plan greet it on the spot, so it moves there) or "place" (none near)
function K.npcAction(entry, standing, radius)
	radius = radius or 0
	local best, bestD
	for i, s in ipairs(standing or {}) do
		local p = s.pos
		if s.name == entry.name and p and p.z == entry.pos.z then
			local d = math.max(math.abs(p.x - entry.pos.x), math.abs(p.y - entry.pos.y))
			if d <= radius and (not bestD or d < bestD) then
				best, bestD = i, d
			end
		end
	end
	if not best then
		return "place"
	end
	if bestD <= 1 then
		return "keep", best
	end
	return "move", best
end

-- the campaign file is for the map the server runs (config.lua mapName): else the whole system stays inert
function K.forMap(data, mapName)
	return type(data) == "table" and type(data.world) == "string" and data.world ~= "" and data.world == mapName
end

-- ---------------------------------------------------------------- acts and gates
function K.actDone(idx, mask, actId)
	local act = idx.actById[actId]
	return act ~= nil and K.hasBit(mask, act.index - 1)
end

-- may a character enter the zones of an act? -> true, or false and the boss name that opens it. O974 (owner
-- 2026-12-11): every act is open unless campaign_config.lua `sealed` is set (idx.open)
function K.actOpen(idx, actId, mask, accountDone)
	local act = idx.actById[actId]
	if not act then
		return false, nil
	end
	if idx.open or act.index == 1 or accountDone then
		return true
	end
	local prev = idx.acts[act.index - 1]
	if K.hasBit(mask, prev.index - 1) then
		return true
	end
	return false, idx.actBoss[prev.id] or prev.name
end

-- a gate tile of the gate block: open when the act before it is done (or the account finished the campaign)
function K.gatePass(idx, gate, mask, accountDone)
	if idx.open or accountDone or K.actDone(idx, mask, gate.from_act) then
		return true
	end
	return false, gate.boss or idx.actBoss[gate.from_act] or gate.from_act
end

-- what a step on a tile of a gate's action id means: "portal" (the portal itself), "arrival" (a hole's landing tile
-- reached from another floor or from afar), "passage" (the passage tile entered from the side of the act before, or
-- from afar), or nil (the hole tile itself, a walk over the landing tile, the passage walked back from the next act)
function K.gateStep(gate, position, fromPosition)
	if gate.kind == "portal" then
		return K.same(position, gate.at) and "portal" or nil
	end
	if gate.kind == "passage" then
		if not K.same(position, gate.at) then
			return nil
		end
		local f = K.pos(fromPosition)
		if f and f.z == position.z and gate.from and gate.to then
			local function d(a)
				return math.max(math.abs(f.x - a.x), math.abs(f.y - a.y))
			end
			if d(gate.to) < d(gate.from) then
				return nil
			end
		end
		return "passage"
	end
	if not K.same(position, gate.to) then
		return nil
	end
	local f = K.pos(fromPosition)
	if not f or f.z ~= position.z or math.max(math.abs(f.x - position.x), math.abs(f.y - position.y)) > 1 then
		return "arrival"
	end
	return nil
end

-- a refused hole arrival goes back up beside the hole: the 8 tiles round it on its floor, the nearest to the tile the
-- player came from first (then north, east, south, west order); the engine takes the first it can stand on
function K.backSpots(gate, fromPosition)
	local at, f = gate.at, K.pos(fromPosition)
	local out = {}
	for _, d in ipairs({{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {1, -1}, {1, 1}, {-1, 1}, {-1, -1}}) do
		out[#out + 1] = {x = at.x + d[1], y = at.y + d[2], z = at.z}
	end
	if f and f.z == at.z then
		table.sort(out, function(a, b)
			local da = math.max(math.abs(a.x - f.x), math.abs(a.y - f.y))
			local db = math.max(math.abs(b.x - f.x), math.abs(b.y - f.y))
			if da ~= db then
				return da < db
			end
			return (a.y * 100000 + a.x) < (b.y * 100000 + b.x)
		end)
	end
	return out
end

-- ---------------------------------------------------------------- copies
-- the copy a position lies in (any floor: the copy boxes never overlap), or nil
function K.copyAt(idx, p)
	p = K.pos(p)
	if not p then
		return nil
	end
	for _, zone in ipairs(idx.zones) do
		for _, cp in ipairs(zone.copies) do
			if inBox(cp.box, p) then
				return cp
			end
		end
	end
	return nil
end

-- players in each copy of a zone: positions = {{x, y, z, id}}; skip = the id not counted (the one who moves)
function K.counts(zone, positions, skip)
	local out = {}
	for _, cp in ipairs(zone.copies) do
		out[cp.copy] = 0
	end
	for _, p in ipairs(positions or {}) do
		if p.id == nil or p.id ~= skip then
			for _, cp in ipairs(zone.copies) do
				if inBox(cp.box, p) then
					out[cp.copy] = out[cp.copy] + 1
					break
				end
			end
		end
	end
	return out
end

-- the party's copies of this zone in order: the leader's first, then the members' by how many stand there (ties: the
-- lower copy number). leader = position or nil, members = {position}
function K.partyPrefer(zone, leader, members)
	local out, seen = {}, {}
	local function copyOf(p)
		p = K.pos(p)
		if not p then
			return nil
		end
		for _, cp in ipairs(zone.copies) do
			if inBox(cp.box, p) then
				return cp.copy
			end
		end
		return nil
	end
	local lc = copyOf(leader)
	if lc then
		out[1] = lc
		seen[lc] = true
	end
	local tally = {}
	for _, m in ipairs(members or {}) do
		local c = copyOf(m)
		if c and not seen[c] then
			tally[c] = (tally[c] or 0) + 1
		end
	end
	local rest = {}
	for c, n in pairs(tally) do
		rest[#rest + 1] = {c = c, n = n}
	end
	table.sort(rest, function(a, b)
		if a.n ~= b.n then
			return a.n > b.n
		end
		return a.c < b.c
	end)
	for _, r in ipairs(rest) do
		out[#out + 1] = r.c
	end
	return out
end

-- the copy to send a player to: the first of `prefer` with room, else the least full with room (ties: the lowest copy
-- number); nil when every copy is at its cap. open = {[copy] = true} limits it to the open instances (nil: every copy)
function K.chooseCopy(zone, counts, prefer, open)
	for _, c in ipairs(prefer or {}) do
		local cp = zone.byCopy[c]
		if cp and (counts[c] or 0) < cp.cap and (not open or open[c]) then
			return cp
		end
	end
	local best
	for _, cp in ipairs(zone.copies) do
		local n = counts[cp.copy] or 0
		if n < cp.cap and (not open or open[cp.copy]) and (not best or n < (counts[best.copy] or 0) or (n == (counts[best.copy] or 0) and cp.copy < best.copy)) then
			best = cp
		end
	end
	return best
end

-- ---------------------------------------------------------------- waypoints
-- the storage offset (from storage.waypoints) and the bit of a zone
function K.waypointSlot(cfg, zone)
	local per = cfg.storage.bitsPerKey
	local i = zone.index - 1
	return cfg.storage.waypoints + floor(i / per), i % per
end

-- values = {[offset] = storage value}: is the zone's waypoint unlocked?
function K.unlocked(cfg, values, zone)
	local off, bit = K.waypointSlot(cfg, zone)
	return K.hasBit(values[off], bit)
end

-- the zone whose start area holds a position (startRadius tiles round the start of any of its copies, same floor)
function K.startArea(idx, p, radius)
	p = K.pos(p)
	if not p then
		return nil
	end
	for _, zone in ipairs(idx.zones) do
		for _, cp in ipairs(zone.copies) do
			local s = cp.start
			if s.z == p.z and math.abs(s.x - p.x) <= radius and math.abs(s.y - p.y) <= radius then
				return zone, cp
			end
		end
	end
	return nil
end

-- the rows of the waypoint window: every unlocked zone in play order; for an account that finished the campaign also
-- the first zone of every act (s = 1 when only the skip opens it). isUnlocked(zone) -> bool
function K.waypointRows(idx, isUnlocked, accountDone)
	local rows = {}
	for _, zone in ipairs(idx.zones) do
		local open = isUnlocked(zone)
		local skip = not open and accountDone and idx.firstZoneOfAct[zone.act] == zone
		if open or skip then
			local act = idx.actById[zone.act]
			rows[#rows + 1] = {z = zone.id, n = zone.name, a = act.name, lo = zone.level[1], hi = zone.level[2],
				s = skip and 1 or nil}
		end
	end
	return rows
end

-- may the character travel to this zone from a waypoint? -> zone, or nil and the reason ("closed" | "sealed", boss)
function K.canGo(idx, zoneId, isUnlocked, accountDone, mask)
	local zone = type(zoneId) == "string" and idx.zoneById[zoneId:sub(1, 64)] or nil
	if not zone then
		return nil, "closed"
	end
	local open = isUnlocked(zone) or (accountDone and idx.firstZoneOfAct[zone.act] == zone)
	if not open then
		return nil, "closed"
	end
	local ok, boss = K.actOpen(idx, zone.act, mask, accountDone)
	if not ok then
		return nil, "sealed", boss
	end
	return zone
end

-- the stone spots round a city temple: rings from minRange to maxRange, each ring north side first, west to east
function K.stoneSpots(temple, minRange, maxRange)
	local out = {}
	for r = minRange, maxRange do
		for dy = -r, r do
			for dx = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					out[#out + 1] = {x = temple.x + dx, y = temple.y + dy, z = temple.z}
				end
			end
		end
	end
	return out
end

-- is a position within `range` of one of the stones (same floor)?
function K.nearStone(stones, p, range)
	p = K.pos(p)
	if not p then
		return nil
	end
	for _, s in ipairs(stones or {}) do
		if s.pos.z == p.z and math.abs(s.pos.x - p.x) <= range and math.abs(s.pos.y - p.y) <= range then
			return s
		end
	end
	return nil
end

-- ---------------------------------------------------------------- bosses
-- a dead monster: -> {zone, copy, act, isAct, isLast} when it is the boss of a zone and died inside one of its copies
function K.bossKill(idx, name, p)
	local n = lower(name)
	p = K.pos(p)
	if not n or not p or not idx.bossNames[n] then
		return nil
	end
	for _, zone in ipairs(idx.zones) do
		if zone.boss and zone.boss.name:lower() == n then
			for _, cp in ipairs(zone.copies) do
				if inBox(cp.box, p) then
					local act = idx.actById[zone.act]
					local actBoss = lower(idx.actBoss[act.id])
					return {zone = zone, copy = cp, act = act, isAct = actBoss == n, isLast = actBoss == n and act == idx.lastAct}
				end
			end
		end
	end
	return nil
end

-- the boss room of a copy (the zone's room moved by the copy's offset), with a margin
function K.inBossRoom(zone, cp, p, margin)
	p = K.pos(p)
	local r = zone.boss and zone.boss.room
	if not (p and r) then
		return false
	end
	margin = margin or 0
	return p.z == r[5] and p.x >= r[1] + cp.dx - margin and p.x <= r[3] + cp.dx + margin and
		p.y >= r[2] + cp.dy - margin and p.y <= r[4] + cp.dy + margin
end

-- ---------------------------------------------------------------- act quests (phase 2)
-- every act is a chapter of the Oath (mainquest_config.lua chapters, by the act's place: quests.chapters). Its steps come
-- from the data alone: speak with the act's quest giver (the `quest` NPC spot of the city that serves the act), slay
-- quests.kills monsters in each hunt zone of the act but the last, reach the last zone, defeat the act boss. The act is
-- complete (its bit of storage +0, the gate after it opens) when the last step is done

-- the quest giver of an act: {name, pos, city} of the `quest` NPC of the city whose `serves` holds the act, or nil
function K.questGiver(idx, act)
	for _, c in ipairs(idx.cities) do
		for _, a in ipairs(c.serves) do
			if a == act.id then
				for _, n in ipairs(idx.npcs or {}) do
					if n.kind == "quest" and n.city == c.id then
						return {name = n.name, pos = n.pos, city = c.name}
					end
				end
			end
		end
	end
	return nil
end

function K.questSteps(idx, act, qcfg)
	local steps = {}
	local giver = K.questGiver(idx, act)
	if giver then
		steps[#steps + 1] = {kind = "talk", npc = giver.name, city = giver.city, pos = giver.pos}
	end
	local n = #act.zones
	for i, zone in ipairs(act.zones) do
		if i == n and zone.boss then
			steps[#steps + 1] = {kind = "reach", zone = zone}
		else
			steps[#steps + 1] = {kind = "kill", zone = zone, count = math.max(1, tonumber(qcfg and qcfg.kills) or 30)}
		end
	end
	local boss = idx.actBoss[act.id]
	if boss then
		steps[#steps + 1] = {kind = "boss", name = boss}
	end
	return steps
end

-- the act a character plays: the first act whose bit is not set, or nil once every act is done
function K.currentAct(idx, mask)
	for _, act in ipairs(idx.acts) do
		if not K.hasBit(mask, act.index - 1) then
			return act
		end
	end
	return nil
end

-- the chapter of an act: quests.chapters[act place], else quests.endgame
function K.chapterOf(qcfg, act)
	local list = qcfg and qcfg.chapters or {}
	return list[act.index] or (qcfg and qcfg.endgame) or nil
end

-- moves the quest on while its step is done. state = {step, kills, bosses}; probe = {near(pos) -> bool,
-- unlocked(zone) -> bool}. -> step index, the steps done now, finished (every step done)
function K.questAdvance(act, steps, state, probe)
	local i = math.max(1, math.floor(tonumber(state.step) or 1))
	local kills = math.max(0, tonumber(state.kills) or 0)
	local done = {}
	while steps[i] do
		local s, ok = steps[i], false
		if s.kind == "talk" then
			ok = probe.near(s.pos) and true or false
		elseif s.kind == "kill" then
			ok = kills >= s.count
		elseif s.kind == "reach" then
			ok = probe.unlocked(s.zone) and true or false
		elseif s.kind == "boss" then
			ok = K.hasBit(state.bosses or 0, act.index - 1)
		end
		if not ok then
			break
		end
		done[#done + 1] = s
		i = i + 1
		kills = 0
	end
	return i, done, i > #steps, kills
end

-- does a kill at p count for the step? (a kill step, inside a copy of its zone)
function K.killCounts(idx, step, p)
	if not step or step.kind ~= "kill" then
		return false
	end
	local cp = K.copyAt(idx, p)
	return cp ~= nil and cp.zone == step.zone
end

-- the message of a step: text key of cfg.messages and its arguments
function K.questLine(step, kills)
	if step.kind == "talk" then
		return "qTalk", {step.npc, step.city}
	elseif step.kind == "kill" then
		return "qKill", {step.zone.name, math.min(kills or 0, step.count), step.count}
	elseif step.kind == "reach" then
		return "qReach", {step.zone.name}
	end
	return "qBoss", {step.name}
end

-- the guide target of a quest step (the quest guide wisp, questguide.lua source "campaign"): -> {pos, n} or nil.
-- here = the character's position. The places follow the character's instance (the same copy number when the target
-- zone has it). A talk step of an act after the first points at the act's entry (O974: the end of the open passage)
-- while the character still stands in the act before; a kill step points nowhere once the character is in its zone
function K.questTarget(idx, act, step, here)
	if type(step) ~= "table" then
		return nil
	end
	local cpHere = K.copyAt(idx, here)
	local function inCopy(zone, p)
		local cp = zone.byCopy[cpHere and cpHere.copy or 0] or zone.copies[1]
		if not p then
			return cp.start
		end
		local base = zone.copies[1]
		return {x = p.x + cp.dx - base.dx, y = p.y + cp.dy - base.dy, z = p.z}
	end
	if step.kind == "talk" then
		for _, e in ipairs(idx.entries) do
			if e.act == act.id and cpHere and cpHere.zone.act == e.from_act then
				return {pos = e.at, n = act.name}
			end
		end
		for _, g in ipairs(idx.gates) do
			if g.to_act == act.id and cpHere and cpHere.zone.act == g.from_act then
				return {pos = g.at, n = act.name}
			end
		end
		return step.pos and {pos = step.pos, n = step.npc} or nil
	elseif step.kind == "kill" then
		if cpHere and cpHere.zone == step.zone then
			return nil
		end
		return {pos = inCopy(step.zone), n = step.zone.name}
	elseif step.kind == "reach" then
		return {pos = inCopy(step.zone), n = step.zone.name}
	end
	for i = #act.zones, 1, -1 do
		local zone = act.zones[i]
		if zone.boss and zone.boss.name == step.name and zone.boss.at then
			return {pos = inCopy(zone, zone.boss.at), n = step.name}
		end
	end
	return nil
end

-- ---------------------------------------------------------------- staff report
-- counts[zone id] = {[copy] = n} -> lines "Act: zone c0 12/50, c1 3/50 (15 / 100)"
-- ---------------------------------------------------------------- instances (phase 2, owner 2026-12-11)
-- A copy of an act is one instance: every zone of the act with the foot links inside it, moved by one offset, so a
-- step to another instance keeps the relative position. Copy 0 is always open. Another opens when every open one is
-- near its cap; an empty one closes after cfg.instances.closeAfterSec with its spawns cleared. A closed instance has
-- no spawn and no player. The state of an act: {open = {[copy] = true}, empty = {[copy] = seconds when it emptied}}

-- the instances of an act: {copies = {copy numbers in order}, cap = players an instance, byCopy = {[copy] = {zone
-- copies}}}; nil for an unknown act
function K.layer(idx, actId)
	local out = {copies = {}, cap = 0, byCopy = {}}
	for _, zone in ipairs(idx.zones) do
		if zone.act == actId then
			for _, cp in ipairs(zone.copies) do
				if not out.byCopy[cp.copy] then
					out.byCopy[cp.copy] = {}
					out.copies[#out.copies + 1] = cp.copy
				end
				local list = out.byCopy[cp.copy]
				list[#list + 1] = cp
				if cp.cap > out.cap then
					out.cap = cp.cap
				end
			end
		end
	end
	if #out.copies == 0 then
		return nil
	end
	table.sort(out.copies)
	return out
end

-- players in each instance of an act (every zone of the act counted). positions = {{x, y, z, id}}, skip = id not counted
function K.layerCounts(idx, actId, positions, skip)
	local out = {}
	for _, zone in ipairs(idx.zones) do
		if zone.act == actId then
			for c, n in pairs(K.counts(zone, positions, skip)) do
				out[c] = (out[c] or 0) + n
			end
		end
	end
	return out
end

function K.newInstances(layer)
	local st = {open = {}, empty = {}}
	st.open[layer.copies[1]] = true
	return st
end

-- one look at an act's instances: -> opened {copy}, closed {copy} (the state is changed in place). icfg = {openShare,
-- closeAfterSec}. An instance opens when every open one holds openShare of the cap or more; an open instance but the
-- first that stays empty closeAfterSec closes
function K.instanceTick(layer, st, counts, now, icfg)
	local opened, closed = {}, {}
	local first = layer.copies[1]
	st.open[first] = true
	local need = math.ceil(layer.cap * (icfg.openShare or 0.8))
	local crowded, nextClosed = true, nil
	for _, c in ipairs(layer.copies) do
		if st.open[c] then
			if (counts[c] or 0) < need then
				crowded = false
			end
		elseif not nextClosed then
			nextClosed = c
		end
	end
	for _, c in ipairs(layer.copies) do
		if st.open[c] and c ~= first then
			if (counts[c] or 0) > 0 then
				st.empty[c] = nil
			else
				st.empty[c] = st.empty[c] or now
				if now - st.empty[c] >= (icfg.closeAfterSec or 600) then
					st.open[c], st.empty[c] = nil, nil
					closed[#closed + 1] = c
				end
			end
		end
	end
	if crowded and nextClosed and #closed == 0 then
		st.open[nextClosed] = true
		st.empty[nextClosed] = now
		opened[#opened + 1] = nextClosed
	end
	return opened, closed
end

-- the lowest closed instance opened at once (an entry found every open one full); -> copy or nil
function K.openNext(layer, st, now)
	for _, c in ipairs(layer.copies) do
		if not st.open[c] then
			st.open[c] = true
			st.empty[c] = now
			return c
		end
	end
	return nil
end

-- "low" | "medium" | "high" for n players of cap
function K.crowd(n, cap, icfg)
	local share = cap > 0 and n / cap or 1
	if share < (icfg.lowShare or 0.34) then
		return "low"
	elseif share < (icfg.highShare or 0.75) then
		return "medium"
	end
	return "high"
end

-- the rows of the instance picker: every open instance {c, n, cap, lv, here}
function K.instanceRows(layer, st, counts, current, icfg)
	local rows = {}
	for _, c in ipairs(layer.copies) do
		if st.open[c] then
			local n = counts[c] or 0
			rows[#rows + 1] = {c = c, n = n, cap = layer.cap, lv = K.crowd(n, layer.cap, icfg), here = c == current or nil}
		end
	end
	return rows
end

-- the instance a picker choice goes to: mode "fewest" | "most" | a copy number; only open instances with room, never
-- the current one. -> copy or nil, reason ("same" | "full" | "closed")
function K.pickInstance(layer, st, counts, mode, current)
	if type(mode) == "number" then
		if mode == current then
			return nil, "same"
		end
		if not st.open[mode] then
			return nil, "closed"
		end
		if (counts[mode] or 0) >= layer.cap then
			return nil, "full"
		end
		return mode
	end
	local best
	for _, c in ipairs(layer.copies) do
		local n = counts[c] or 0
		if st.open[c] and c ~= current and n < layer.cap then
			local b = best and (counts[best] or 0)
			if not best or (mode == "most" and n > b) or (mode ~= "most" and n < b) then
				best = c
			end
		end
	end
	if not best then
		return nil, "full"
	end
	return best
end

-- a position in instance `from` moved to the same place of instance `to` of the zone; nil when either is unknown
function K.shift(zone, p, from, to)
	local a, b = zone.byCopy[from], zone.byCopy[to]
	p = K.pos(p)
	if not (a and b and p) then
		return nil
	end
	return {x = p.x + b.dx - a.dx, y = p.y + b.dy - a.dy, z = p.z}
end

-- is the position inside a closed instance? states = {[act id] = state}
function K.inClosed(idx, states, p)
	local cp = K.copyAt(idx, p)
	if not cp then
		return false
	end
	local st = states[cp.zone.act]
	return st ~= nil and not st.open[cp.copy]
end

function K.report(idx, countsByZone)
	local lines = {}
	for _, act in ipairs(idx.acts) do
		local parts = {}
		for _, zone in ipairs(act.zones) do
			local c, total, cap = countsByZone[zone.id] or {}, 0, 0
			local cells = {}
			for _, cp in ipairs(zone.copies) do
				local n = c[cp.copy] or 0
				total, cap = total + n, cap + cp.cap
				cells[#cells + 1] = string.format("c%d %d/%d", cp.copy, n, cp.cap)
			end
			parts[#parts + 1] = string.format("%s [%s] %d/%d", zone.name, table.concat(cells, ", "), total, cap)
		end
		lines[#lines + 1] = act.name .. ": " .. table.concat(parts, "; ")
	end
	return lines
end

return K
