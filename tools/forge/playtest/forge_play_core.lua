-- TEST ONLY: never shipped. The pure part of the Forge's play helper (forge_play.lua; tools/forge/README.md "Testar no jogo (O1076)").
-- What a request line may ask, which requests wait for the character, where a picture of the map goes. No engine calls.
ForgePlayCore = {}
local K = ForgePlayCore

K.CHARACTER = "Forja Teste"
K.IN = "data/forge_play.in"
K.OUT = "data/forge_play.out"
K.MAX_WAITING = 50
K.MAX_MONSTERS = 60

local function int(v, lo, hi)
	v = tonumber(v)
	if not v or v ~= math.floor(v) or v < lo or v > hi then
		return nil
	end
	return v
end

local function name(v)
	if type(v) ~= "string" or #v == 0 or #v > 80 or v:find("[%c]") then
		return nil
	end
	return v
end

local function place(r)
	local x, y, z = int(r.x, 0, 65535), int(r.y, 0, 65535), int(r.z, 0, 15)
	return x and y and z and {x = x, y = y, z = z} or nil
end

-- what each request needs: a function that returns the cleaned request, or nil. `player`: it waits for the character
K.KINDS = {
	info = {clean = function() return {} end},
	reload = {clean = function(r) return ({monsters = 1, npcs = 1, items = 1, spells = 1})[r.what] and {what = r.what} or nil end},
	empty = {clean = function(r)
		local p, w, h = place(r), int(r.w, 1, 1024), int(r.h, 1, 1024)
		return p and w and h and {pos = p, w = w, h = h} or nil
	end},
	map = {clean = function(r)
		local file = type(r.file) == "string" and r.file:match("^forge_area_%d+%.otbm$")
		return file and {file = file} or nil
	end},
	spawns = {clean = function(r)
		if type(r.list) ~= "table" or #r.list > 5000 then
			return nil
		end
		local out = {}
		for _, s in ipairs(r.list) do
			local p, n = place(s), name(s.name)
			if not p or not n then
				return nil
			end
			out[#out + 1] = {pos = p, name = n}
		end
		return {list = out}
	end},
	go = {player = true, clean = function(r) local p = place(r); return p and {pos = p} or nil end},
	npc = {player = true, clean = function(r) local n = name(r.name); return n and {name = n} or nil end},
	class = {player = true, clean = function(r)
		local v, l = int(r.vocation, 0, 200), int(r.level, 1, 2500)
		return v and l and {vocation = v, level = l, magic = int(r.magic or 0, 0, 500) or 0} or nil
	end},
	monster = {player = true, clean = function(r)
		local n, c = name(r.name), int(r.count or 1, 1, K.MAX_MONSTERS)
		return n and c and {name = n, count = c} or nil
	end},
	clear = {player = true, clean = function() return {} end},
	item = {player = true, clean = function(r)
		local i, c = int(r.item, 100, 65535), int(r.count or 1, 1, 10000)
		return i and c and {item = i, count = c} or nil
	end},
	spell = {player = true, clean = function(r) local n = name(r.name); return n and {name = n} or nil end},
	kit = {player = true, clean = function() return {} end},
	heal = {player = true, clean = function() return {} end},
	immortal = {player = true, clean = function(r) return {on = r.on and true or false} end},
	storage = {player = true, clean = function(r)
		local k, v = int(r.key, 1, 2147483647), int(r.value, -1, 2147483647)
		return k and v and {key = k, value = v} or nil
	end}
}

-- the mechanisms and the NPCs of the piece of map that was just laid (core/play_store.py, O1166)
K.KINDS.mechs = {clean = function(r)
	if type(r.list) ~= "table" or #r.list > 200 then
		return nil
	end
	for _, m in ipairs(r.list) do
		if type(m) ~= "table" or not int(m.n, 1, 9999) or type(m.k) ~= "string" or not (type(m.at) == "table" or type(m.tiles) == "table") then
			return nil
		end
	end
	return {list = r.list, level = int(r.level or 1, 1, 2500) or 1}
end}
K.KINDS.npcs = {clean = K.KINDS.spawns.clean}
K.KINDS.bothear = {clean = function(r)
	if type(r.list) ~= "table" or #r.list > 200 then
		return nil
	end
	local out = {}
	for _, h in ipairs(r.list) do
		if type(h) == "table" and name(h.bot) and name(h.who) then
			local words = {}
			for _, w in ipairs(type(h.words) == "table" and h.words or {}) do
				words[#words + 1] = name(w)
			end
			out[#out + 1] = {bot = h.bot, who = h.who, words = words}
		end
	end
	return {list = out}
end}

-- the robots (forge_bots.lua, O1148)
local function robot(b)
	local n = type(b) == "table" and type(b.name) == "string" and b.name:match("^Loadbot %a+$")
	local out = {name = n, dps1 = int(b.dps1, 1, 1e9), dps5 = int(b.dps5, 1, 1e9), pool = int(b.pool, 1, 2e9), heal = int(b.heal, 0, 1e9), reach = int(b.reach, 1, 7),
		through = tonumber(b.through)}
	return n and out.dps1 and out.dps5 and out.pool and out.heal and out.reach and out.through and out.through > 0 and out.through <= 3 and out or nil
end
K.KINDS.bots = {clean = function(r)
	local entry, box = type(r.entry) == "table" and place(r.entry), r.box
	local seconds = int(r.seconds, 10, 3600)
	if (r.mode ~= "map" and r.mode ~= "boss") or not entry or not seconds or type(box) ~= "table" or type(r.bots) ~= "table" or #r.bots < 1 or #r.bots > 10 then
		return nil
	end
	local out = {mode = r.mode, entry = entry, seconds = seconds, bots = {}, spawns = {}, care = math.max(0, math.min(1, tonumber(r.care) or 1)),
		box = {x1 = int(box.x1, 0, 65535), y1 = int(box.y1, 0, 65535), x2 = int(box.x2, 0, 65535), y2 = int(box.y2, 0, 65535)}}
	if not (out.box.x1 and out.box.y1 and out.box.x2 and out.box.y2) then
		return nil
	end
	for i, b in ipairs(r.bots) do
		out.bots[i] = robot(b)
		if not out.bots[i] then
			return nil
		end
	end
	if r.mode == "map" then
		if type(r.spawns) ~= "table" or #r.spawns > 5000 then
			return nil
		end
		for i, s in ipairs(r.spawns) do
			local p, n = place(s), name(s.name)
			if not p or not n then
				return nil
			end
			p.name, p.every = n, int(s.every or 60, 1, 86400) or 60
			out.spawns[i] = p
		end
		out.npcs = {}
		for i, s in ipairs(type(r.npcs) == "table" and r.npcs or {}) do
			local p, n = place(s), name(s.name)
			if not p or not n or i > 200 then
				return nil
			end
			p.name, p.bad = n, s.bad and true or nil
			out.npcs[i] = p
		end
	else
		local b = type(r.boss) == "table" and place(r.boss)
		out.away = type(r.away) == "table" and place(r.away)
		if not b or not out.away or not name(r.boss.name) then
			return nil
		end
		b.name, b.count = r.boss.name, int(r.boss.count or 1, 1, 20) or 1
		out.boss = b
	end
	return out
end}
K.KINDS.botsays = {clean = function(r) return {full = r.full and true or false} end}
K.KINDS.botstop = {clean = function() return {} end}

-- one decoded line -> {id, kind, args, waits} or nil, reason
function K.request(r)
	if type(r) ~= "table" then
		return nil, "not a request"
	end
	local kind = type(r["do"]) == "string" and K.KINDS[r["do"]]
	if not kind then
		return nil, "unknown request"
	end
	local args = kind.clean(r)
	if not args then
		return nil, "bad values for " .. r["do"]
	end
	return {id = tostring(r.id or ""):sub(1, 40), kind = r["do"], args = args, waits = kind.player or false}
end

-- the tiles round a place, near ones first: the middle, then ring by ring
function K.rings(pos, most)
	local out = {{x = pos.x, y = pos.y, z = pos.z}}
	for r = 1, most do
		for dy = -r, r do
			for dx = -r, r do
				if math.max(math.abs(dx), math.abs(dy)) == r then
					out[#out + 1] = {x = pos.x + dx, y = pos.y + dy, z = pos.z}
				end
			end
		end
	end
	return out
end

-- the sample tiles that say whether a box of the world is free: its edge and a grid inside, on every floor
function K.samples(pos, w, h, step)
	local out = {}
	for z = 0, 15 do
		for y = 0, h, step do
			for x = 0, w, step do
				out[#out + 1] = {x = math.min(65535, pos.x + math.min(x, w - 1)), y = math.min(65535, pos.y + math.min(y, h - 1)), z = z}
			end
		end
	end
	return out
end

return K
