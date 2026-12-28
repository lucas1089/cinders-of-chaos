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
-- = boss name, bossNames[lower name] = true, lastAct, firstZoneOfAct[act id] = zone. skip: shopPlan's (NPCs left out)
function K.index(data, cfg, skip)
	if type(data) ~= "table" then
		return nil, "no campaign data"
	end
	if type(data.acts) ~= "table" or type(data.zones) ~= "table" or #data.acts == 0 or #data.zones == 0 then
		return nil, "no acts or zones"
	end
	local idx = {world = data.world, name = data.name, acts = {}, actById = {}, zones = {}, zoneById = {}, areaToCopy = {},
		gates = {}, gateByAid = {}, cities = {}, cityById = {}, actBoss = {}, bossNames = {}, firstZoneOfAct = {},
		entries = {}, exits = {}, open = not (cfg and cfg.sealed)}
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
		-- O1052: post = an act of the post-campaign (the Confins): no act quest, sealed by the boss of the act before
		local act = {id = a.id, name = a.name or a.id, cont = a.cont, city = a.city, index = i, zones = {}, post = a.post == true}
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
			copies = {}, byCopy = {}, stairs = {}}
		for _, s in ipairs(type(z.stairs) == "table" and z.stairs or {}) do
			local down, up, r = K.pos(s.down), K.pos(s.up), s.room
			if down and up and type(r) == "table" and #r >= 4 then
				zone.stairs[#zone.stairs + 1] = {down = down, up = up,
					room = {tonumber(r[1]), tonumber(r[2]), tonumber(r[3]), tonumber(r[4])}}
			end
		end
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
				cap = math.max(1, tonumber(c.cap) or 50), zone = zone, waypoint = K.pos(c.waypoint)} -- its seal (O1197)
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
	-- O1197: the exit portals of the zones and districts (they lead to the city), for the text over them
	for _, e in ipairs(type(data.exits) == "table" and data.exits or {}) do
		idx.exits[#idx.exits + 1] = K.pos(e)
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
	-- the campaign's last act: the last act that is not of the post-campaign (O1052)
	for i = #idx.acts, 1, -1 do
		if not idx.acts[i].post then
			idx.lastAct = idx.acts[i]
			break
		end
	end
	idx.lastAct = idx.lastAct or idx.acts[#idx.acts]
	for i, c in ipairs(type(data.cities) == "table" and data.cities or {}) do
		if type(c) == "table" and type(c.id) == "string" then
			local city = {id = c.id, name = c.name or c.id, act = c.act, cont = c.cont, temple = K.pos(c.temple), town = tonumber(c.town),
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
	idx.shops = K.shopPlan(data, idx, skip)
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
-- data order: an NPC name of letters, spaces and apostrophes, one entry a spot. temple: the city's temple (idx.cityById).
-- skip: {[NPC name] = true} left out with their sign (F6: the Pathwarden while the Wandering Paths are off)
function K.shopPlan(data, idx, skip)
	local out, seen = {}, {}
	for _, s in ipairs(type(data) == "table" and type(data.shops) == "table" and data.shops or {}) do
		local pos = type(s) == "table" and K.pos(s.at) or nil
		local name = type(s) == "table" and s.npc or nil
		if pos and type(name) == "string" and name:match("^[%a][%a '%-]*$") and not seen[K.key(pos)]
				and not (skip and skip[name]) then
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
	local prev = idx.acts[act.index - 1]
	-- O1052 (owner 2026-12-17: "alguns lugares com bosses para irem desbloqueando as outras partes"): an act of the
	-- post-campaign is sealed whatever `sealed` says, until the character killed the boss of the act before it. The
	-- first one also opens to a character of an account that finished the campaign (the skip); the later ones never skip
	if act.post and prev then
		if K.hasBit(mask, prev.index - 1) or (accountDone and not prev.post) then
			return true
		end
		return false, idx.actBoss[prev.id] or prev.name
	end
	if idx.open or act.index == 1 or accountDone then
		return true
	end
	if K.hasBit(mask, prev.index - 1) then
		return true
	end
	return false, idx.actBoss[prev.id] or prev.name
end

-- a gate tile of the gate block: open when the act before it is done (or the account finished the campaign)
function K.gatePass(idx, gate, mask, accountDone)
	local toAct = gate and gate.to_act and idx.actById and idx.actById[gate.to_act]
	if toAct and toAct.post then
		return K.actOpen(idx, gate.to_act, mask, accountDone)
	end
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

-- O1052: a position inside a copy of a post-campaign zone the character may not enter yet -> zone, the boss that opens
-- it, and where to send it back (the start of the same copy of the act before's last zone, else nil: the caller sends it
-- to its temple); nil when the position is open to it. mask and accountDone may be functions, asked only inside a
-- post-campaign zone (the account check may read the database)
function K.sealedHere(idx, p, mask, accountDone)
	local cp = K.copyAt(idx, p)
	if not cp then
		return nil
	end
	local act = idx.actById[cp.zone.act]
	if not (act and act.post) then
		return nil
	end
	if type(mask) == "function" then
		mask = mask()
	end
	if type(accountDone) == "function" then
		accountDone = accountDone()
	end
	local ok, boss = K.actOpen(idx, act.id, mask, accountDone)
	if ok then
		return nil
	end
	local prev = idx.acts[act.index - 1]
	local back
	if prev and #prev.zones > 0 then
		local z = prev.zones[#prev.zones]
		local bc = z.byCopy[cp.copy] or z.copies[1]
		back = bc and bc.start or nil
	end
	return cp.zone, boss, back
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

-- a player who walked into copy `current` of a zone (on foot, no portal chose the copy): the copy to move them to when
-- `current` is at its cap (party first, else least full with room, chooseCopy), nil to stay. counts leave the mover out
function K.overflowCopy(zone, counts, current, prefer, open)
	local cp = zone.byCopy[current]
	if not cp or (counts[current] or 0) < cp.cap then
		return nil
	end
	return K.chooseCopy(zone, counts, prefer, open)
end

-- the copy a player stands in now (cp or nil) against the one seen last (prev: nil never seen, false outside every copy,
-- else the copy's area id) -> "first" (just seen: a login is no entry), "entry" (stepped into another copy), or nil
function K.copyEntry(prev, cp)
	if prev == nil then
		return "first"
	end
	if cp and prev ~= cp.area then
		return "entry"
	end
	return nil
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
		local skip = not open and accountDone and idx.firstZoneOfAct[zone.act] == zone and not idx.actById[zone.act].post
		if open or skip then
			local act = idx.actById[zone.act]
			rows[#rows + 1] = {z = zone.id, n = zone.name, a = act.name, lo = zone.level[1], hi = zone.level[2],
				s = skip and 1 or nil, g = act.post and 1 or nil}
		end
	end
	return rows
end

-- the world map of the waypoint window (O1210): every act, zone and city in the order of the campaign. A zone carries no
-- name, so the client cannot show the name of one the character has not found: the names come with waypointRows.
-- -> {acts = {{n, c = continent, g}}, zones = {{z, k = act number, lo, hi, b = 1 when a boss lives there}}, cities = {{c, n}}}
function K.mapRows(idx)
	local out = {acts = {}, zones = {}, cities = {}}
	for i, act in ipairs(idx.acts) do
		out.acts[i] = {n = act.name, c = act.cont, g = act.post and 1 or nil}
	end
	for i, zone in ipairs(idx.zones) do
		out.zones[i] = {z = zone.id, k = idx.actById[zone.act].index, lo = zone.level[1], hi = zone.level[2],
			b = zone.boss and 1 or nil}
	end
	for i, city in ipairs(idx.cities) do
		out.cities[i] = {c = city.id, n = city.name}
	end
	return out
end

-- may the character travel to this zone from a waypoint? -> zone, or nil and the reason ("closed" | "sealed", boss)
function K.canGo(idx, zoneId, isUnlocked, accountDone, mask)
	local zone = type(zoneId) == "string" and idx.zoneById[zoneId:sub(1, 64)] or nil
	if not zone then
		return nil, "closed"
	end
	local open = isUnlocked(zone) or (accountDone and idx.firstZoneOfAct[zone.act] == zone and not idx.actById[zone.act].post)
	if not open then
		return nil, "closed"
	end
	local ok, boss = K.actOpen(idx, zone.act, mask, accountDone)
	if not ok then
		return nil, "sealed", boss
	end
	return zone
end

-- O1216 (owner 2026-12-28, 16 hunt portals in one teleport room): the first zone of every act a city serves is open at the
-- city's waypoint from the start, as its portals were; the acts themselves ask what they always asked. isUnlocked(zone)
-- -> the same question with those zones in it
function K.openAt(idx, city, isUnlocked, accountDone, mask)
	local start = {}
	for _, id in ipairs(city and city.serves or {}) do
		local zone = idx.firstZoneOfAct[id]
		if zone and K.actOpen(idx, id, mask, accountDone) then
			start[zone] = true
		end
	end
	return function(zone)
		return start[zone] == true or isUnlocked(zone)
	end
end

-- the way back to the city in the window of a hunt's seal: the row, and the city a "go" of that row names (or nil).
-- stone = {pos, city, hunt = zone}; only the city of that very seal
K.CITY_ROW = "city:"
function K.cityRow(stone, label)
	local city = stone and stone.hunt and stone.city or nil
	return city and city.temple and {z = K.CITY_ROW .. city.id, n = city.name, a = label, c = 1} or nil
end

function K.cityOf(stone, z)
	local row = K.cityRow(stone)
	return row and row.z == z and stone.city or nil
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

-- is a position on the stone itself (a seal has nine tiles, O1197)?
function K.onStone(s, p)
	p = K.pos(p)
	local r = s.range or 0
	return p ~= nil and s.pos.z == p.z and math.abs(s.pos.x - p.x) <= r and math.abs(s.pos.y - p.y) <= r
end

-- O1216 (owner 2026-12-28: "é ativado onde o personagem está na foto", on a corner of the seal): only the middle tile of a
-- seal opens the window, and only a step onto it from a tile beside it does (an arrival by teleport does not). A made
-- stone (one tile) opens as it is
function K.opens(stone, position, fromPosition)
	if not stone then
		return false
	end
	if (stone.range or 0) == 0 then
		return true
	end
	return K.same(stone.pos, K.pos(position)) and not K.same(stone.pos, K.pos(fromPosition)) and K.beside(position, fromPosition)
end

-- one step apart, on the same floor?
function K.beside(a, b)
	a, b = K.pos(a), K.pos(b)
	return a ~= nil and b ~= nil and a.z == b.z and math.abs(a.x - b.x) <= 1 and math.abs(a.y - b.y) <= 1
end

-- is a position within `range` of one of the stones (same floor)?
function K.nearStone(stones, p, range)
	p = K.pos(p)
	if not p then
		return nil
	end
	for _, s in ipairs(stones or {}) do
		local r = range + (s.range or 0)
		if s.pos.z == p.z and math.abs(s.pos.x - p.x) <= r and math.abs(s.pos.y - p.y) <= r then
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

-- the quest giver of an act: {name, pos, city, cityAct} of the `quest` NPC of the city whose `serves` holds the act, or
-- nil. cityAct = the act the city stands in: an act without a city is served by the last city before it (world_campaign.py)
function K.questGiver(idx, act)
	for _, c in ipairs(idx.cities) do
		for _, a in ipairs(c.serves) do
			if a == act.id then
				for _, n in ipairs(idx.npcs or {}) do
					if n.kind == "quest" and n.city == c.id then
						return {name = n.name, pos = n.pos, city = c.name, cityAct = c.act}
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
		steps[#steps + 1] = {kind = "talk", npc = giver.name, city = giver.city, pos = giver.pos, cityAct = giver.cityAct}
	end
	local n = #act.zones
	-- O1038: a kill or reach step carries the lowest level of its zone's band, the boss step the band's lowest level of the
	-- zone that holds the boss (K.levelHold: a character below it is held and sent to a hunt in its own band)
	local bossLevel
	for i, zone in ipairs(act.zones) do
		local lv = math.max(0, math.floor(tonumber(zone.level and zone.level[1]) or 0))
		if i == n and zone.boss then
			steps[#steps + 1] = {kind = "reach", zone = zone, level = lv}
		else
			steps[#steps + 1] = {kind = "kill", zone = zone, count = math.max(1, tonumber(qcfg and qcfg.kills) or 30), level = lv}
		end
		if zone.boss then
			bossLevel = lv
		end
	end
	local boss = idx.actBoss[act.id]
	if boss then
		steps[#steps + 1] = {kind = "boss", name = boss, level = bossLevel or 0}
	end
	return steps
end

-- O1031: the mark over the act's quest giver (poi.lua mark sources): gold "!" while the act's quest waits for its first
-- talk (the act to start), grey "?" once it runs (the zones and the boss are out in the field; the act ends at the
-- boss, not back at the giver). step = the character's step index (0 or 1 before the talk). -> {{npc, mark}} or {}
function K.npcMarks(idx, act, steps, step)
	if not act then
		return {}
	end
	local giver = K.questGiver(idx, act)
	if not giver or not giver.name then
		return {}
	end
	local i = math.max(1, math.floor(tonumber(step) or 1))
	local s = steps and steps[i]
	if not s then
		return {}
	end
	if s.kind == "talk" then
		return {{npc = giver.name, mark = "new"}}
	end
	return {{npc = giver.name, mark = "progress"}}
end

-- O1038: the zone a character of this level hunts in while a step is above it: the zone whose band holds the level (the
-- one with the highest lowest level when several do), else the highest zone below the level; nil when no zone is below it
function K.bandZone(idx, level)
	level = tonumber(level) or 0
	local best, below
	for _, zone in ipairs(idx.zones) do
		local lo, hi = zone.level[1] or 0, zone.level[2] or 0
		if level >= lo and level <= hi then
			if not best or lo > best.level[1] then
				best = zone
			end
		elseif hi < level and (not below or hi > below.level[2]) then
			below = zone
		end
	end
	return best or below
end

-- O1038: is the step above the character? -> nil, or {need = the step's level, zone = the zone to hunt in meanwhile (may
-- be nil)}. A talk step is never held: speaking is safe at any level
function K.levelHold(idx, step, level)
	if type(step) ~= "table" or step.kind == "talk" then
		return nil
	end
	local need = tonumber(step.level) or 0
	if (tonumber(level) or 0) >= need then
		return nil
	end
	return {need = need, zone = K.bandZone(idx, level)}
end

-- O1038 (owner audit 2026-12-16, an alt with the account skip stayed on the prologue): a character whose account finished
-- the campaign and who stands in a zone of a later act than its quest's act skips to that act. -> the new act mask (the
-- bits of every act before the zone's act set, never a reward), or nil when nothing is skipped
function K.skipMask(idx, mask, here)
	local cp = K.copyAt(idx, here)
	local cur = K.currentAct(idx, mask)
	if not (cp and cur) then
		return nil
	end
	local act = idx.actById[cp.zone.act]
	if not act or act.post or act.index <= cur.index then
		return nil
	end
	local m = tonumber(mask) or 0
	for i = 1, act.index - 1 do
		m = K.setBit(m, i - 1)
	end
	return m
end

-- the act a character plays: the first act whose bit is not set, or nil once every act is done. O1052: the acts of the
-- post-campaign carry no act quest, so they are never the current act
function K.currentAct(idx, mask)
	for _, act in ipairs(idx.acts) do
		if not act.post and not K.hasBit(mask, act.index - 1) then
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
-- O1038: probe.level (the character's level, optional) holds a kill or reach step whose level is above it: its kills still
-- count, the step is done once the level is there too
function K.questAdvance(act, steps, state, probe)
	local i = math.max(1, math.floor(tonumber(state.step) or 1))
	local kills = math.max(0, tonumber(state.kills) or 0)
	local done = {}
	while steps[i] do
		local s, ok = steps[i], false
		local held = probe.level ~= nil and (s.kind == "kill" or s.kind == "reach") and (tonumber(s.level) or 0) > probe.level
		if held then
			ok = false
		elseif s.kind == "talk" then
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

-- the monsters a step asks for (the gold "!" over them): every monster while the character stands inside a copy of a kill
-- step's zone (any of them counts), the act boss on the way to it
function K.questMobs(idx, step, bossName, p)
	if not step then
		return {}
	end
	if step.kind == "kill" then
		return K.killCounts(idx, step, p) and {"*"} or {}
	end
	if (step.kind == "reach" or step.kind == "boss") and bossName then
		return {bossName}
	end
	return {}
end

-- the message of a step: text key of cfg.messages and its arguments. hold (K.levelHold): the step waits for a level
function K.questLine(step, kills, hold)
	if hold then
		local what = step.zone and step.zone.name or step.name or "?"
		if hold.zone then
			return "qHold", {hold.need, what, hold.zone.name}
		end
		return "qHoldNo", {hold.need, what}
	end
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
-- while the character still stands in the act before, when the giver's city lies in the act; the giver of an act
-- without a city stands behind, in the city of an act before, and the step points at her. A kill step points nowhere
-- once the character is in its zone
function K.questTarget(idx, act, step, here, hold)
	if type(step) ~= "table" then
		return nil
	end
	local cpHere = K.copyAt(idx, here)
	if hold then
		-- O1038: a step above the character's level points at the hunt of its own band (nowhere once it stands there)
		local z = hold.zone
		if not z or (cpHere and cpHere.zone == z) then
			return nil
		end
		local cp = z.byCopy[cpHere and cpHere.copy or 0] or z.copies[1]
		return {pos = cp.start, n = z.name}
	end
	local function inCopy(zone, p)
		local cp = zone.byCopy[cpHere and cpHere.copy or 0] or zone.copies[1]
		if not p then
			return cp.start
		end
		local base = zone.copies[1]
		return {x = p.x + cp.dx - base.dx, y = p.y + cp.dy - base.dy, z = p.z}
	end
	if step.kind == "talk" then
		-- the act gates and entries lead forward: a giver behind them (the city of an earlier act) is not past them
		if step.pos and step.cityAct ~= nil and step.cityAct ~= act.id then
			return {pos = step.pos, n = step.npc}
		end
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

-- O1207: a target on another floor of a hunt -> the stairs that lead there, else nil (the target itself is right). The
-- zone's stairs (world_campaign.py zone_stairs): down = the tile that leads down, up = the tile below that leads back up,
-- room = the box of the zone's floor under it (a cave between two hunts lies on the same floor, outside it). A character
-- outside the target's hunt is led to the first stairs, one deep in a hunt out of it first
function K.wayTo(idx, here, goal)
	here, goal = K.pos(here), K.pos(goal)
	if not here or not goal then
		return nil
	end
	-- the hunt copy of a position and how many stairs down it lies in it (0 = the hunt's open floor)
	local function depth(p)
		local cp = K.copyAt(idx, p)
		for i, s in ipairs(cp and cp.zone.stairs or {}) do
			local base = cp.zone.copies[1]
			local dx, dy = cp.dx - base.dx, cp.dy - base.dy
			if p.z == s.up.z and inBox({s.room[1] + dx, s.room[2] + dy, s.room[3] + dx, s.room[4] + dy}, p) then
				return cp, i
			end
		end
		return cp, 0
	end
	local function at(cp, p)
		local base = cp.zone.copies[1]
		return {x = p.x + cp.dx - base.dx, y = p.y + cp.dy - base.dy, z = p.z}
	end
	local cpHere, from = depth(here)
	local cpGoal, to = depth(goal)
	if cpHere ~= cpGoal then
		if from > 0 then
			return at(cpHere, cpHere.zone.stairs[from].up), "up"
		end
		from = 0
	end
	if from < to then
		return at(cpGoal, cpGoal.zone.stairs[from + 1].down), "down"
	elseif from > to then
		return at(cpHere, cpHere.zone.stairs[from].up), "up"
	end
	return nil
end

-- ---------------------------------------------------------------- the quest log and tracker (O1038)
-- the row the goals tracker shows (game_goals "welcome", the main quest's own row) for the open step: line = the text of
-- the step (K.questLine said in the character's language), target = K.questTarget. -> {title, step, count, chapter,
-- chapterName, noSkip, rows = {{key, title, progress, target, state, hint, where}}}. hint: the row's second line (the band
-- of the step's zone, owner 2026-12-15), the act's name without one. noSkip: the act quest has no skip line
function K.trackerView(act, steps, i, kills, line, target, title, chapterName, hold, hint)
	local s = steps[i]
	if not s then
		return {rows = {}}
	end
	local progress, goal = 0, 1
	if s.kind == "kill" then
		progress, goal = math.min(tonumber(kills) or 0, s.count), s.count
	end
	local where
	if target and target.pos then
		where = {k = "pos", pos = {x = target.pos.x, y = target.pos.y, z = target.pos.z}, label = target.n}
	end
	return {title = title, step = i, count = #steps, chapter = act.index, chapterName = chapterName or act.name, noSkip = true,
		rows = {{key = "campaign_" .. act.id .. "_" .. i, title = line, progress = progress, target = goal,
			state = (not hold and progress >= goal and s.kind == "kill") and "done" or "open", hint = hint or act.name, where = where}}}
end

-- the whole campaign for the chapter window (game_goals "mq"): every act a chapter, the steps of the open act. lines(act,
-- step, i) -> the text of a step. opts (owner 2026-12-15): hint(act, step) -> the step's band line (nil: the act's label),
-- label(act) -> the act's name in the character's language. A step with a band line shows no "(level N)" of its own (the
-- band says it). noGo: the page has no Go and no Skip button (the campaign has neither). -> the shape of mainquest.lua W.state
function K.questState(idx, mask, stepIndex, stepsOf, lines, chapterNames, opts)
	opts = opts or {}
	local function label(act)
		return opts.label and opts.label(act) or act.name
	end
	local cur = K.currentAct(idx, mask)
	local out = {state = cur and 0 or 1, noGo = true, step = 1, count = 0, chapters = {}, steps = {}, epilogue = {}}
	local n = 0
	for _, act in ipairs(idx.acts) do
		if act.post then
			break -- O1052: the post-campaign acts carry no quest (they come after the last act)
		end
		local steps = stepsOf(act)
		local done = K.hasBit(mask, act.index - 1)
		local lo, hi = math.huge, 0
		for _, z in ipairs(act.zones) do
			lo, hi = math.min(lo, z.level[1] or 0), math.max(hi, z.level[2] or 0)
		end
		local doneSteps = done and #steps or (act == cur and math.max(0, (stepIndex or 1) - 1) or 0)
		out.chapters[#out.chapters + 1] = {n = act.index, name = chapterNames and chapterNames[act.index] or act.name,
			intro = label(act), from = lo == math.huge and 0 or lo, to = hi, done = doneSteps, total = #steps}
		for i, s in ipairs(steps) do
			n = n + 1
			local st = (done or (act == cur and i < (stepIndex or 1))) and "done" or ((act == cur and i == (stepIndex or 1)) and "open" or "todo")
			if st == "open" then
				out.step = n
			end
			local band = opts.hint and opts.hint(act, s) or nil
			out.steps[#out.steps + 1] = {i = n, key = "campaign_" .. act.id .. "_" .. i, ch = act.index,
				level = band and 0 or (s.level or 0), title = lines(act, s, i), hint = band or label(act), state = st}
		end
	end
	out.count = n
	if not cur then
		out.step = n + 1
	end
	return out
end

-- ---------------------------------------------------------------- act rewards (O1038)
-- the reward of an act: gold = minutes of hunting income at the reward row's level (mainquest_core.lua K.gold, the same
-- income table), its items; the last act also pays `final` (the act boss of the campaign: the main quest boss's reward).
-- rewards = quests.rewards, a row per act place. -> {gold, items = {{id, n}}}, or nil for a row that is missing
function K.actReward(qcfg, act, isLast, goldOf)
	local row = qcfg and qcfg.rewards and qcfg.rewards[act.index]
	if not row then
		return nil
	end
	local out = {gold = goldOf(row) or 0, items = {}}
	for _, it in ipairs(row.items or {}) do
		out.items[#out.items + 1] = {it[1], it[2] or 1}
	end
	local final = isLast and qcfg.final or nil
	if final then
		out.gold = out.gold + (tonumber(final.gold) or 0)
		for _, it in ipairs(final.items or {}) do
			out.items[#out.items + 1] = {it[1], it[2] or 1}
		end
	end
	return out
end

-- O1193: what the quest giver says about the step a character is on. state = {mask, step, kills, level}. The talk step is done by
-- asking her, so it tells the one after it. -> {act, key = a line of quests.brief, args (after the act's name), pay = {gold, items}} or nil
-- once every act is done
function K.brief(idx, qcfg, state, goldOf)
	local act = K.currentAct(idx, state.mask or 0)
	if not act then
		return nil
	end
	local steps = K.questSteps(idx, act, qcfg)
	local i = math.max(1, math.floor(tonumber(state.step) or 1))
	local s = steps[i]
	local kills = tonumber(state.kills) or 0
	if s and s.kind == "talk" then
		s, kills = steps[i + 1], 0
	end
	if not s then
		return nil
	end
	local out = {act = act, pay = K.actReward(qcfg, act, act == idx.lastAct, goldOf)}
	local hold = K.levelHold(idx, s, state.level)
	if hold then
		out.key, out.args = hold.zone and "hold" or "holdNo", {hold.need, hold.zone and hold.zone.name or nil}
	elseif s.kind == "boss" then
		out.key, out.args = "boss", {s.name}
	else
		local lo, hi = K.band(s.zone)
		out.key, out.args = s.kind, {s.zone.name, lo or s.level or 0, hi or s.level or 0}
		if s.kind == "kill" then
			out.args[4], out.args[5] = s.count, math.min(kills, s.count)
		end
	end
	return out
end

-- O1038: the party credit of a kill step. killer = the player of the kill event; members = its party (leader included, or
-- nil); api: posOf, idOf, dealt(id) -> it damaged the monster, shared -> the party shares experience. The rule of
-- mainquest_core.lua M.credited (the bounty board's and the spell quests'): a member counts on the killer's floor within
-- `range` tiles when it dealt damage or the share works. -> the players, the killer first
function K.creditKill(killer, members, api, range)
	local out, seen = {killer}, {[api.idOf(killer)] = true}
	local kp = api.posOf(killer)
	range = tonumber(range) or 30
	local list = {}
	for _, m in ipairs(members or {}) do
		local id = api.idOf(m)
		if not seen[id] then
			local mp = api.posOf(m)
			local near = kp and mp and kp.z == mp.z and math.max(math.abs(kp.x - mp.x), math.abs(kp.y - mp.y)) <= range
			if near and (api.dealt(id) or api.shared) then
				seen[id] = true
				list[#list + 1] = m
			end
		end
	end
	table.sort(list, function(a, b) return api.idOf(a) < api.idOf(b) end)
	for _, m in ipairs(list) do
		out[#out + 1] = m
	end
	return out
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


-- the town a new character of the campaign world lives in (owner 2026-12-17 "colocar todos os personagens para já
-- nascerem no mapa novo"): the town of the city of the first act, else of the first city with a town; nil without one
function K.startTown(idx)
	if not idx then
		return nil
	end
	local first = idx.acts and idx.acts[1]
	local city = first and first.city and idx.cityById[first.city]
	if city and city.town and city.town > 0 then
		return city.town
	end
	for _, c in ipairs(idx.cities or {}) do
		if c.town and c.town > 0 then
			return c.town
		end
	end
	return nil
end

-- ---------------------------------------------------------------- level bands (owner 2026-12-15, beta)
-- The band of a zone is the `level` {lo, hi} of campaign_world.json. It informs and never refuses: every zone stays open
-- on foot. A character below a zone's lo is told once a zone and a session (campaign.lua, the top centre window), and
-- the act quest's journal rows name the band of the step's zone.

-- the band of a zone -> lo, hi; nil when the data has none
function K.band(zone)
	local l = type(zone) == "table" and zone.level
	local lo = type(l) == "table" and tonumber(l[1]) or 0
	if lo <= 0 then
		return nil
	end
	return lo, math.max(lo, tonumber(l[2]) or lo)
end

-- the band of an act: the lowest lo and the highest hi of its zones; nil when none has a band
function K.actBand(act)
	local lo, hi
	for _, zone in ipairs(act and act.zones or {}) do
		local a, b = K.band(zone)
		if a then
			lo, hi = math.min(lo or a, a), math.max(hi or b, b)
		end
	end
	return lo, hi
end

-- the zone of a quest step: the kill and reach steps' own, the zone that holds the boss of a boss step; nil for a talk step
function K.stepZone(act, step)
	if type(step) ~= "table" then
		return nil
	end
	if step.zone then
		return step.zone
	end
	if step.kind == "boss" then
		for i = #(act and act.zones or {}), 1, -1 do
			local zone = act.zones[i]
			if zone.boss and zone.boss.name == step.name then
				return zone
			end
		end
	end
	return nil
end

-- the zone a position lies in (any copy), or nil
function K.zoneAt(idx, p)
	local cp = K.copyAt(idx, p)
	return cp and cp.zone or nil
end

-- what one session of a character was told: memo = {seen = {[zone id] = true}, leftAt}. A login more than gapSec after
-- the logout starts a new session (nothing seen); a reconnect within gapSec keeps it
function K.hintLogin(memo, now, gapSec)
	memo = memo or {seen = {}}
	if memo.leftAt and now - memo.leftAt > (tonumber(gapSec) or 0) then
		memo.seen = {}
	end
	memo.leftAt = nil
	return memo
end

function K.hintLogout(memo, now)
	if memo then
		memo.leftAt = now
	end
	return memo
end

-- the memos of characters gone longer than gapSec are dropped (a new login starts a new session anyway)
function K.hintSweep(memos, now, gapSec)
	for guid, memo in pairs(memos or {}) do
		if memo.leftAt and now - memo.leftAt > (tonumber(gapSec) or 0) then
			memos[guid] = nil
		end
	end
	return memos
end

-- is a character of `level` in `zone` told the band now? -> lo, hi (the zone is marked as told) or nil: no band, at or
-- above its lo, or told already this session
function K.levelHint(memo, zone, level)
	local lo, hi = K.band(zone)
	if not (memo and lo and zone.id) or (tonumber(level) or 0) >= lo or memo.seen[zone.id] then
		return nil
	end
	memo.seen[zone.id] = true
	return lo, hi
end

-- ---------------------------------------------------------------- names in a sentence (owner 2026-12-18)
-- the act's name in the character's language: the campaign data names the acts in pt-BR ("Prólogo", "Ato I"); English
-- reads "Prologue", "Act I", a chapter its name of the place table ("Chapter I: Broken Coast", O1064). Another name stays as
-- it is
function K.actLabel(act, pt)
	local name = tostring(act and act.name or "")
	if pt then
		return name
	end
	local I18n = rawget(_G, "ChaosI18n")
	local en = I18n and I18n.placeName and I18n.placeName("en", name) or name
	if en ~= name then
		return en
	end
	if name == "Prólogo" then
		return "Prologue"
	end
	local roman = name:match("^Ato (%u+)$")
	return roman and ("Act " .. roman) or name
end

-- the texts over the teleports of the campaign map (O1197, drawn by the client: place_marks.lua) -> {{pos, en, pt}, ...}
-- stones = {{pos, city}}, portals = {{at, zone}}: a waypoint stone, a portal to a hunt, a way back to the city
K.LABELS = {
	stone = {en = "Waypoint: travel to the hunts", pt = "Pedra de viagem: ir para as caçadas"},
	exit = {en = "Back to the city", pt = "Voltar à cidade"}
}
function K.placeLabels(idx, stones, portals)
	local out = {}
	local I18n = rawget(_G, "ChaosI18n")
	local function add(pos, en, pt)
		if pos then
			out[#out + 1] = {pos = {x = pos.x, y = pos.y, z = pos.z}, en = en, pt = pt}
		end
	end
	for _, s in ipairs(stones or {}) do
		add(s.pos, K.LABELS.stone.en, K.LABELS.stone.pt)
	end
	for _, p in ipairs(portals or {}) do
		local name = p.zone and p.zone.name
		if name then
			add(p.at, I18n and I18n.placeName and I18n.placeName("en", name) or name, name)
		end
	end
	for _, e in ipairs(idx and idx.exits or {}) do
		add(e, K.LABELS.exit.en, K.LABELS.exit.pt)
	end
	return out
end

-- a name inside a sentence: its leading article in lower case ("The Well Ghoul" -> "the Well Ghoul", "O Carniçal do Poço"
-- -> "o Carniçal do Poço"); a name without one stays
local ARTICLES = {"The", "O", "A", "Os", "As"}
function K.midName(name)
	if type(name) ~= "string" then
		return name
	end
	for _, a in ipairs(ARTICLES) do
		if name:sub(1, #a + 1) == a .. " " then
			return a:lower() .. name:sub(#a + 1)
		end
	end
	return name
end

return K
