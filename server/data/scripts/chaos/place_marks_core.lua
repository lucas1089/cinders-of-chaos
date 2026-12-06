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
