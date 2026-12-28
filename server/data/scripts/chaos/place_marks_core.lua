-- Place labels and interaction marks (O889), the pure part: place_marks.lua is the engine side, place_marks_config.lua the
-- numbers; tests/place_marks_test.lua. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- What the client gets (opcode 129, JSON {action, data}, through Chaos.send, which splits a list over 8192 bytes):
--   server -> client  marks {l = [[x, y, z, en, pt], ...]   the place labels (English and pt-BR text)
--                            n = {name (lower case) = kind}  the NPCs named one by one
--                            w = [[word, kind], ...]        a whole word of a name that names the kind
--                            o = {clientId = kind}          the usable objects by client item id
--                            p = [[x, y, z, kind], ...]}    objects at fixed tiles
--   client -> server  hello {on = 1 | 0}   at every game start and when the option changes; on = 0: the server keeps
--                                          sending its orange labels to this player and sends no list
ChaosPlaceMarksCore = ChaosPlaceMarksCore or {}
local K = ChaosPlaceMarksCore

local MAX_TEXT = 60

local function int(v)
	v = tonumber(v)
	if not v or v ~= v or v ~= math.floor(v) then
		return nil
	end
	return v
end

local function validPos(p)
	if type(p) ~= "table" then
		return nil
	end
	local x, y, z = int(p.x), int(p.y), int(p.z)
	if not x or not y or not z or x < 0 or x > 65535 or y < 0 or y > 65535 or z < 0 or z > 15 then
		return nil
	end
	return x, y, z
end

local function cleanText(s)
	if type(s) ~= "string" then
		return nil
	end
	s = s:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", "")
	if s == "" then
		return nil
	end
	if #s > MAX_TEXT then
		s = s:sub(1, MAX_TEXT)
	end
	return s
end

function K.kindSet(cfg)
	local set = {}
	for _, k in ipairs(cfg.kinds or {}) do
		set[k] = true
	end
	return set
end

-- the problems of a config (empty list = fine)
function K.validate(cfg)
	local out = {}
	if type(cfg) ~= "table" then
		return {"config is not a table"}
	end
	if int(cfg.opcode) == nil or cfg.opcode < 1 or cfg.opcode > 255 then
		out[#out + 1] = "opcode must be 1-255"
	end
	local kinds = K.kindSet(cfg)
	for name, kind in pairs(cfg.npcs or {}) do
		if not kinds[kind] then
			out[#out + 1] = "npc " .. tostring(name) .. ": unknown kind " .. tostring(kind)
		end
	end
	for i, w in ipairs(cfg.npcWords or {}) do
		if type(w) ~= "table" or type(w[1]) ~= "string" or w[1] ~= w[1]:lower() or not kinds[w[2]] then
			out[#out + 1] = "npcWords " .. i .. ": {lower case word, known kind}"
		end
	end
	for kind, ids in pairs(cfg.objects or {}) do
		if not kinds[kind] then
			out[#out + 1] = "objects: unknown kind " .. tostring(kind)
		end
		for _, id in ipairs(type(ids) == "table" and ids or {}) do
			if not int(id) or id < 100 then
				out[#out + 1] = "objects " .. tostring(kind) .. ": bad item id " .. tostring(id)
			end
		end
	end
	for i, pt in ipairs(cfg.points or {}) do
		if type(pt) ~= "table" or not kinds[pt.kind] or not validPos(pt.pos) then
			out[#out + 1] = "points " .. i .. ": {kind, pos = {x, y, z}}"
		end
	end
	local seenAid = {}
	for kind, aids in pairs(cfg.find or {}) do
		if not kinds[kind] then
			out[#out + 1] = "find: unknown kind " .. tostring(kind)
		end
		for _, aid in ipairs(type(aids) == "table" and aids or {}) do
			if not int(aid) or aid < 1 or aid > 65535 then
				out[#out + 1] = "find " .. tostring(kind) .. ": bad action id " .. tostring(aid)
			elseif seenAid[aid] then
				out[#out + 1] = "find: action id " .. aid .. " twice"
			end
			seenAid[aid] = true
		end
	end
	if cfg.find and ((int(cfg.findMax) or 0) < 1) then
		out[#out + 1] = "findMax must be a positive number"
	end
	if (int(cfg.maxLabels) or 0) < 1 then
		out[#out + 1] = "maxLabels must be a positive number"
	end
	return out
end

-- one label: pos {x, y, z}, en, pt (pt falls back to en). nil when it cannot be drawn
function K.label(pos, en, pt)
	local x, y, z = validPos(pos)
	en = cleanText(en)
	if not x or not en then
		return nil
	end
	return {x, y, z, en, cleanText(pt) or en}
end

-- labels from several sources (each a list of {pos, en, pt}): one per tile (the first source wins), at most maxLabels,
-- sorted by floor, y, x so the list is the same for the same map
function K.labels(cfg, sources)
	local seen, out = {}, {}
	for _, list in ipairs(sources or {}) do
		for _, l in ipairs(type(list) == "table" and list or {}) do
			local row = type(l) == "table" and K.label(l.pos, l.en, l.pt)
			if row then
				local key = row[1] .. "," .. row[2] .. "," .. row[3]
				if not seen[key] then
					seen[key] = true
					out[#out + 1] = row
				end
			end
		end
	end
	table.sort(out, function(a, b)
		if a[3] ~= b[3] then
			return a[3] < b[3]
		end
		if a[2] ~= b[2] then
			return a[2] < b[2]
		end
		return a[1] < b[1]
	end)
	local max = int(cfg.maxLabels) or 800
	while #out > max do
		out[#out] = nil
	end
	return out
end

-- name (lower case) -> kind, of the NPCs the config names
function K.npcKinds(cfg)
	local kinds, out = K.kindSet(cfg), {}
	for name, kind in pairs(cfg.npcs or {}) do
		if type(name) == "string" and kinds[kind] then
			out[name:lower()] = kind
		end
	end
	return out
end

-- the kind of an NPC by its name: the name itself, else the first whole word of npcWords in it; nil = no mark
function K.kindOfName(cfg, name, npcs)
	if type(name) ~= "string" or name == "" then
		return nil
	end
	local lower = name:lower()
	npcs = npcs or K.npcKinds(cfg)
	if npcs[lower] then
		return npcs[lower]
	end
	local words = {}
	for w in lower:gmatch("%a+") do
		words[w] = true
	end
	for _, w in ipairs(cfg.npcWords or {}) do
		if words[w[1]] then
			return w[2]
		end
	end
	return nil
end

-- kind -> server item ids: the config's objects plus the depot lockers and mailboxes of the other configs
function K.objectIds(cfg, depotCfg, seasonCfg)
	local out = {}
	local function add(kind, ids)
		if type(ids) ~= "table" then
			return
		end
		out[kind] = out[kind] or {}
		local have = {}
		for _, id in ipairs(out[kind]) do
			have[id] = true
		end
		for _, id in ipairs(ids) do
			if int(id) and not have[id] then
				have[id] = true
				out[kind][#out[kind] + 1] = id
			end
		end
		table.sort(out[kind])
	end
	add("depot", depotCfg and depotCfg.lockerIds)
	add("mailbox", seasonCfg and seasonCfg.isolation and seasonCfg.isolation.mailboxIds)
	local kinds = K.kindSet(cfg)
	for kind, ids in pairs(cfg.objects or {}) do
		if kinds[kind] then
			add(kind, ids)
		end
	end
	return out
end

-- {clientId (string key, JSON objects have string keys) = kind}; toClient(serverId) -> client id or nil
function K.clientObjects(objectIds, toClient)
	local out = {}
	local kinds = {}
	for kind in pairs(objectIds) do
		kinds[#kinds + 1] = kind
	end
	table.sort(kinds)
	for _, kind in ipairs(kinds) do
		for _, id in ipairs(objectIds[kind]) do
			local cid = toClient and toClient(id) or id
			cid = int(cid)
			if cid and cid > 0 and not out[tostring(cid)] then
				out[tostring(cid)] = kind
			end
		end
	end
	return out
end

-- fixed points: the config's and the registered ones, one per tile
function K.points(cfg, extra)
	local kinds, seen, out = K.kindSet(cfg), {}, {}
	for _, list in ipairs({cfg.points or {}, extra or {}}) do
		for _, pt in ipairs(list) do
			local x, y, z = validPos(type(pt) == "table" and pt.pos)
			if x and kinds[pt.kind] then
				local key = x .. "," .. y .. "," .. z
				if not seen[key] then
					seen[key] = true
					out[#out + 1] = {x, y, z, pt.kind}
				end
			end
		end
	end
	return out
end

-- action id -> kind of the config's `find`
function K.findKinds(cfg)
	local kinds, out = K.kindSet(cfg), {}
	for kind, aids in pairs(cfg.find or {}) do
		if kinds[kind] then
			for _, aid in ipairs(type(aids) == "table" and aids or {}) do
				if int(aid) then
					out[aid] = kind
				end
			end
		end
	end
	return out
end

-- The points the install step found on the map (data/lib/chaos_place_marks_found.lua, tools/gen_place_marks.py):
-- found = {points = {{kind, aid, x, y, z}, ...}, missing = {aid, ...}}. A row is kept when its action id is still in
-- `find` (the kind is the config's, not the file's) and its tile is a map tile, at most findMax of one action id.
-- -> the extra list K.points takes ({kind, pos}), and the lines to log (the ids with no mark)
function K.foundPoints(cfg, found)
	local byAid, out, logs = K.findKinds(cfg), {}, {}
	if type(found) ~= "table" then
		if next(byAid) then
			logs[1] = "no map scan yet (install step placemarks): no roulette or forge marks"
		end
		return out, logs
	end
	local max, per, have = int(cfg.findMax) or 4, {}, {}
	for _, r in ipairs(type(found.points) == "table" and found.points or {}) do
		local aid = type(r) == "table" and int(r.aid)
		local kind = aid and byAid[aid]
		local x, y, z = validPos(r)
		if kind and x and (per[aid] or 0) < max then
			per[aid] = (per[aid] or 0) + 1
			have[aid] = true
			out[#out + 1] = {kind = kind, aid = aid, pos = {x = x, y = y, z = z}}
		end
	end
	local missing = {}
	for aid in pairs(byAid) do
		if not have[aid] then
			missing[#missing + 1] = aid
		end
	end
	table.sort(missing)
	for _, aid in ipairs(missing) do
		logs[#logs + 1] = "no " .. byAid[aid] .. " mark: action id " .. aid .. " is not on the map"
	end
	return out, logs
end

-- the texts over the found objects (config foundLabels by action id, O1197) -> {{pos, en, pt}, ...}
function K.foundLabels(cfg, points)
	local out, names = {}, cfg.foundLabels or {}
	for _, p in ipairs(points or {}) do
		local l = p.aid and names[p.aid]
		if l then
			out[#out + 1] = {pos = p.pos, en = l.en, pt = l.pt}
		end
	end
	return out
end

function K.payload(cfg, labels, objects, points)
	local words = {}
	for _, w in ipairs(cfg.npcWords or {}) do
		words[#words + 1] = {w[1], w[2]}
	end
	return {l = labels or {}, n = K.npcKinds(cfg), w = words, o = objects or {}, p = points or {}}
end

-- hello {on}: true when the client draws the labels (a missing or odd value counts as on: an old hello had no field)
function K.helloOn(data)
	if type(data) ~= "table" then
		return true
	end
	local on = data.on
	return not (on == 0 or on == false or on == "0")
end

return K
