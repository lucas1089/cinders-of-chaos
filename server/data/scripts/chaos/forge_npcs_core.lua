-- The conversation of the NPCs made in the Forge (O1082, forge_npcs_config.lua): what a line of a player means, what it costs and what
-- happens. Pure: no engine calls (tests/forge_npcs_test.lua, tools/forge/npctalk.lua). Lua 5.1 / LuaJIT and Lua 5.3.
ChaosForgeNpcsCore = {}
local K = ChaosForgeNpcsCore

K.ACTS = {travel = true, heal = true, give = true, window = true}
K.LAST = {yes = true, sim = true, no = true, ["não"] = true, nao = true} -- an answer to a question ends it
-- words the NPC library and the shop hear by themselves
K.TAKEN = {hi = true, hello = true, oi = true, bye = true, farewell = true, tchau = true, trade = true, troca = true, offer = true,
	buy = true, sell = true, comprar = true, vender = true}
K.MOST = {nodes = 12, depth = 6, words = 8, items = 5}

-- a line as words with single spaces round it: whole words are found by a plain search
local function flat(text)
	return " " .. (tostring(text or ""):lower():gsub("[%s%p]+", " "):gsub("^ ", ""):gsub(" $", "")) .. " "
end
K.flat = flat

local function taken(line)
	for w in line:gmatch("%S+") do
		if K.TAKEN[w] then
			return true
		end
	end
	return false
end

-- the row of `nodes` whose word stands in the line; the longest word wins, then the first row
local function find(nodes, line)
	local best, size
	for i, n in ipairs(nodes or {}) do
		for _, w in ipairs(n.words or {}) do
			local f = flat(w)
			if #f > 2 and line:find(f, 1, true) and (not size or #f > size) then
				best, size = i, #f
			end
		end
	end
	return best
end

-- the node a path of places leads to
function K.at(npc, path)
	local nodes, node = npc.nodes, nil
	for _, i in ipairs(path or {}) do
		node = nodes and nodes[i]
		if not node then
			return nil
		end
		nodes = node.nodes
	end
	return node
end

-- what the line means for a player who stands at `path` ({} = the top): node, the path after it; nil when nothing hears it
function K.hear(npc, path, text)
	local line = flat(text)
	local here = K.at(npc, path)
	local i = here and find(here.nodes, line)
	local from = {}
	if i then
		for k, v in ipairs(path) do
			from[k] = v
		end
	else
		i = find(npc.nodes, line)
		if not i then
			return nil
		end
	end
	local node = (#from > 0 and here.nodes or npc.nodes)[i]
	if node.nodes and #node.nodes > 0 then
		from[#from + 1] = i
		return node, from
	end
	for _, w in ipairs(node.words) do
		if K.LAST[w:lower()] then
			return node, {}
		end
	end
	return node, from
end

-- why a player cannot have this answer: nil, "level", "gold" or "items". who = {level, gold, items = function(id) -> count}
function K.lacks(node, who)
	if node.level and who.level < node.level then
		return "level"
	end
	if node.gold and who.gold < node.gold then
		return "gold"
	end
	for _, it in ipairs(node.items or {}) do
		if who.items(it[1]) < it[2] then
			return "items"
		end
	end
	return nil
end

-- every text a player may read, in the order of the tree
function K.texts(npc)
	local out = {}
	local function walk(nodes)
		for _, n in ipairs(nodes or {}) do
			out[#out + 1] = n.say
			if n.refuse then
				out[#out + 1] = n.refuse
			end
			walk(n.nodes)
		end
	end
	walk(npc.nodes)
	return out
end

local function whole(v, lo, hi)
	return type(v) == "number" and v % 1 == 0 and v >= lo and v <= hi
end

local function itemList(list)
	if type(list) ~= "table" or #list < 1 or #list > K.MOST.items then
		return false
	end
	for _, it in ipairs(list) do
		if type(it) ~= "table" or not whole(it[1], 100, 65535) or not whole(it[2], 1, 100) then
			return false
		end
	end
	return true
end

-- the faults of one NPC: {{path, code, value}, ...}; path is the place in the tree ("" = the NPC, "2.1" = the first answer below the
-- second). windows: the set of window keys that exist, nil = not asked
function K.faults(npc, windows)
	local out = {}
	local function bad(path, code, value)
		out[#out + 1] = {path, code, value or ""}
	end
	if type(npc.key) ~= "string" or not npc.key:match("^[a-z][a-z0-9_]*$") or #npc.key > 24 then
		bad("", "key")
	end
	if type(npc.name) ~= "string" or not npc.name:match("^%u[%a' %-]+$") or #npc.name > 29 then
		bad("", "name")
	end
	local p = npc.place
	if type(p) ~= "table" or not (whole(p.town, 1, 1000) or (whole(p.x, 1, 65535) and whole(p.y, 1, 65535) and whole(p.z, 0, 15))) then
		bad("", "place")
	end
	if type(npc.nodes) ~= "table" then
		bad("", "nodes")
		return out
	end
	local function walk(nodes, path, depth)
		if #nodes > K.MOST.nodes then
			bad(path, "many", K.MOST.nodes)
		end
		if depth > K.MOST.depth then
			bad(path, "deep", K.MOST.depth)
			return
		end
		local heard = {}
		for i, n in ipairs(nodes) do
			local at = (path == "" and "" or path .. ".") .. i
			if type(n.words) ~= "table" or #n.words < 1 or #n.words > K.MOST.words then
				bad(at, "words", K.MOST.words)
			end
			for _, w in ipairs(type(n.words) == "table" and n.words or {}) do
				local f = type(w) == "string" and flat(w) or ""
				if #f < 4 or #f > 32 then
					bad(at, "word", w)
				elseif taken(f) then
					bad(at, "taken", w)
				elseif heard[f] then
					bad(at, "twice", w)
				end
				heard[f] = true
			end
			if type(n.say) ~= "string" or #n.say < 2 or #n.say > 240 then
				bad(at, "say")
			elseif (n.say .. tostring(n.refuse or "")):find("%", 1, true) then -- a % is a place for a value in the texts
				bad(at, "percent")
			end
			local costs = n.level or n.gold or n.items
			if costs and (type(n.refuse) ~= "string" or #n.refuse < 2) then
				bad(at, "refuse")
			end
			if n.level and not whole(n.level, 1, 2500) then
				bad(at, "level")
			end
			if n.gold and not whole(n.gold, 1, 100000000) then
				bad(at, "gold")
			end
			if n.items and not itemList(n.items) then
				bad(at, "items")
			end
			local d = n.does
			if d then
				if type(d) ~= "table" or not K.ACTS[d.act] then
					bad(at, "act")
				elseif d.act == "travel" and not (whole(d.x, 1, 65535) and whole(d.y, 1, 65535) and whole(d.z, 0, 15)) then
					bad(at, "travel")
				elseif d.act == "give" and not itemList(d.items) then
					bad(at, "give")
				elseif d.act == "give" and not (n.gold or n.items) then
					bad(at, "free")
				elseif d.act == "window" and windows and not windows[d.window] then
					bad(at, "window", d.window)
				end
			end
			if n.nodes then
				walk(n.nodes, at, depth + 1)
			end
		end
	end
	walk(npc.nodes, "", 1)
	-- {word}: a word the player can click has an answer where it is said
	local function promises(nodes, path)
		for i, n in ipairs(nodes) do
			local at = (path == "" and "" or path .. ".") .. i
			for w in tostring(n.say):gmatch("{([^}]+)}") do
				if not find(n.nodes, flat(w)) and not find(npc.nodes, flat(w)) and not find(nodes, flat(w)) and not K.TAKEN[w:lower()] then
					bad(at, "promise", w)
				end
			end
			if n.nodes then
				promises(n.nodes, at)
			end
		end
	end
	promises(npc.nodes, "")
	return out
end

-- the faults of the whole list, a key or a name used twice too
function K.validate(cfg, windows)
	local out, keys, names = {}, {}, {}
	for _, npc in ipairs(cfg.npcs or {}) do
		for _, f in ipairs(K.faults(npc, windows)) do
			out[#out + 1] = tostring(npc.name) .. " " .. f[1] .. ": " .. f[2] .. " " .. tostring(f[3])
		end
		if keys[npc.key] or names[tostring(npc.name):lower()] then
			out[#out + 1] = tostring(npc.name) .. ": the key or the name is used twice"
		end
		keys[npc.key or ""], names[tostring(npc.name):lower()] = true, true
	end
	return out
end

function K.byKey(cfg, key)
	for _, npc in ipairs(cfg.npcs or {}) do
		if npc.key == key then
			return npc
		end
	end
	return nil
end

return K
