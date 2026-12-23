-- Cinders Forge, the passive tree (O1089): the client's tree as JSON, and what is wrong in a changed one. Run from server/.
--   lua tree.lua view            the tree of the repository: nodes, icons, stats, classes, builds
--   lua tree.lua check < TEXT    a changed nodes.lua: its nodes, problems, warnings. The rules of the layout are those of
--                                tests/passivetree_layout_test.lua; the medians are those of tools/gen_passive_builds.lua
local TD = "../client/overlay/modules/game_passivetree/treedata/"
local ORBIT = {[0] = 0, 60, 80, 120, 191, 250, 290}

local function sorted(t)
	local keys = {}
	for k in pairs(t) do
		keys[#keys + 1] = k
	end
	table.sort(keys, function(a, b)
		if type(a) == type(b) then
			return a < b
		end
		return tostring(a) < tostring(b)
	end)
	return keys
end

local function json(v)
	local t = type(v)
	if t == "number" then
		return v == math.floor(v) and string.format("%d", v) or string.format("%.4f", v)
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c)
			return string.format("\\u%04x", c:byte())
		end) .. '"'
	elseif t ~= "table" then
		return tostring(v)
	end
	local out = {}
	if not v._map and (#v > 0 or next(v) == nil) then
		for i = 1, #v do
			out[i] = json(v[i])
		end
		return "[" .. table.concat(out, ",") .. "]"
	end
	for _, k in ipairs(sorted(v)) do
		if k ~= "_map" then
			out[#out + 1] = json(tostring(k)) .. ":" .. json(v[k])
		end
	end
	return "{" .. table.concat(out, ",") .. "}"
end

local function map(t)
	t = t or {}
	local out = {_map = true}
	for k, v in pairs(t) do
		out[k] = v
	end
	return out
end

local function isFlag(stat)
	return stat:match("^ar%u") or stat:match("^ks%u") or stat:match("^ct%u") or stat:match("^rt%u") or stat:match("^flask%u") or stat == "spellMod" or stat == "comboMod"
end

dofile(TD .. "groups.lua")
local G = getTreeGroups()
local function nodesOf(text)
	local fn = assert((loadstring or load)(text, "=nodes.lua"))
	fn()
	return getTreeNodes()
end
local function read(path)
	local f = assert(io.open(path, "rb"))
	local s = f:read("*a")
	f:close()
	return s
end

local function rank(n)
	return n.isStartNode and "start" or n.jewelSocket and "socket" or n.isMastery and "mastery" or n.isDivine and "divine" or n.isRare and "rare" or n.isVeryRare and "veryrare"
		or n.isMythic and "mythic" or n.isUncommon and "uncommon" or "small"
end
local function place(n)
	local g = G[n.group]
	if not g then
		return nil
	end
	if n.isStartNode then
		return g.x, g.y
	end
	local a, d = (n.orbitIndex or 0) * math.pi / 180, (n.orbitDist and n.orbitDist > 0) and n.orbitDist or ORBIT[n.orbit or 0]
	return g.x + math.sin(a) * d, g.y - math.cos(a) * d
end
local function sizeOf(n)
	return n.isStartNode and (n.line and 150 or 245) or n.isDivine and 60 or n.isRare and 41 or (n.isUncommon or n.isVeryRare or n.isMythic) and 38 or 27
end

local function rows(N)
	local out = {}
	for _, id in ipairs(sorted(N)) do
		local n = N[id]
		local x, y = place(n)
		local m
		if n.masteries then
			m = {}
			for i, e in ipairs(n.masteries) do
				m[i] = {name = e.name, s = map(e.customStats)}
			end
		end
		out[#out + 1] = {id = id, x = x or 0, y = y or 0, size = sizeOf(n), rank = rank(n), name = n.name or "", icon = n.icon or "", s = map(n.customStats), text = type(n.stats) == "table" and n.stats or nil,
			classes = n.classes, line = n.line, hidden = n.hidden, key = n.isKeystone, m = m, group = n.group, orbit = n.orbit or 0, style = n.playstyle, out = n.out or {}, inputs = n.inputs or {}}
	end
	return out
end

local function medians(N)
	local values = {}
	for _, id in ipairs(sorted(N)) do
		local n = N[id]
		if not n.hidden and not n.isStartNode then
			for stat, v in pairs(n.customStats or {}) do
				if not isFlag(stat) and type(v) == "number" and v > 0 then
					values[stat] = values[stat] or {}
					table.insert(values[stat], v)
				end
			end
		end
	end
	local out = {_map = true}
	for stat, list in pairs(values) do
		table.sort(list)
		out[stat] = list[math.floor((#list + 1) / 2)]
	end
	return out
end

local function eachStat(n, fn)
	for stat, v in pairs(n.customStats or {}) do
		fn(stat, v)
	end
	for _, e in ipairs(n.masteries or {}) do
		for stat, v in pairs(e.customStats or {}) do
			fn(stat, v)
		end
	end
end

local function statTexts()
	return dofile("data/scripts/chaos/passivetree_stats_config.lua") or ChaosPassiveStatsConfig
end

local function check(N, old)
	local bad, warn = {}, {}
	local function say(list, id, code, a, b)
		list[#list + 1] = {id = id, code = code, a = a or "", b = b or ""}
	end
	local pos, ids, links, drawn, adj = {}, {}, {}, {}, {}
	for _, id in ipairs(sorted(N)) do
		local x, y = place(N[id])
		if not x then
			say(bad, id, "group")
		elseif not N[id].hidden then
			pos[id], adj[id] = {x, y}, {}
			ids[#ids + 1] = id
		end
	end
	local function key(a, b)
		return a < b and a .. "-" .. b or b .. "-" .. a
	end
	local pairsOf = {}
	for _, id in ipairs(ids) do
		for _, list in ipairs({N[id].out or {}, N[id].inputs or {}}) do
			for _, o in ipairs(list) do
				if o == id or not adj[o] then
					say(bad, id, "link", tostring(o))
				else
					local k = key(id, o)
					if not links[k] then
						links[k] = true
						pairsOf[#pairsOf + 1] = {id, o, k}
						adj[id][#adj[id] + 1], adj[o][#adj[o] + 1] = o, id
					end
					if list == N[id].out then
						drawn[k] = true
					end
				end
			end
		end
	end
	local function root(id)
		return N[id].isStartNode and not N[id].line
	end
	for _, p in ipairs(pairsOf) do
		if not drawn[p[3]] and not root(p[1]) and not root(p[2]) then
			say(bad, p[1], "undrawn", tostring(p[2]))
		end
		if N[p[1]].line ~= N[p[2]].line and not (root(p[1]) or root(p[2])) then
			say(bad, p[1], "section", tostring(p[2]))
		end
	end
	-- every node is reached from a start through nodes that share a class with it
	local seen, queue = {}, {}
	for _, id in ipairs(ids) do
		if N[id].isStartNode then
			seen[id] = true
			queue[#queue + 1] = id
		end
	end
	local at = 1
	while queue[at] do
		for _, o in ipairs(adj[queue[at]]) do
			if not seen[o] then
				seen[o] = true
				queue[#queue + 1] = o
			end
		end
		at = at + 1
	end
	for _, id in ipairs(ids) do
		if not seen[id] then
			say(bad, id, "reach")
		end
	end
	-- what a class can take and does not reach any more
	local all, held = {}, {}
	for class in pairs(statTexts().classes) do
		all[#all + 1] = class
	end
	table.sort(all)
	local function reach(T, class)
		local may, got, line, i = {}, {}, {}, 1
		for id, n in pairs(T) do
			may[id] = not n.hidden and not n.classes
			for _, c in ipairs(n.classes or {}) do
				may[id] = may[id] or c == class and not n.hidden
			end
			if n.isStartNode then
				got[id] = true
				line[#line + 1] = id
			end
		end
		local ways = {}
		for id, n in pairs(T) do
			for _, list in ipairs({n.out or {}, n.inputs or {}}) do
				for _, o in ipairs(list) do
					ways[id], ways[o] = ways[id] or {}, ways[o] or {}
					ways[id][o], ways[o][id] = true, true
				end
			end
		end
		while line[i] do
			for o in pairs(ways[line[i]] or {}) do
				if not got[o] and may[o] then
					got[o] = true
					line[#line + 1] = o
				end
			end
			i = i + 1
		end
		return got, may
	end
	for _, class in ipairs(all) do
		local had = reach(old, class)
		local got, may = reach(N, class)
		for _, id in ipairs(ids) do
			if may[id] and not got[id] and seen[id] and (had[id] or N[id].classes) then
				held[id] = held[id] or {}
				table.insert(held[id], class)
			end
		end
	end
	for _, id in ipairs(sorted(held)) do
		say(bad, id, "class", table.concat(held[id], ", "))
	end
	-- the picture: nothing on top of another, no line through a node
	local function dist(a, b)
		return math.sqrt((pos[a][1] - pos[b][1]) ^ 2 + (pos[a][2] - pos[b][2]) ^ 2)
	end
	local function together(a, b)
		return not N[a].line or not N[b].line or N[a].line == N[b].line
	end
	for i = 1, #ids do
		for j = i + 1, #ids do
			local a, b = ids[i], ids[j]
			local far = (sizeOf(N[a]) + sizeOf(N[b])) / 2
			if math.abs(pos[a][1] - pos[b][1]) < far + 150 and not root(a) and not root(b) and not (N[a].isStartNode and N[b].isStartNode) then
				local d = dist(a, b)
				if together(a, b) and d < far then
					say(bad, b, "overlap", tostring(a))
				elseif (N[a].line and not N[b].line or N[b].line and not N[a].line) and d < far + 150 then
					say(bad, b, "near", tostring(a))
				end
			end
		end
	end
	for _, p in ipairs(pairsOf) do
		local a, b = p[1], p[2]
		local arc = N[a].group == N[b].group and N[a].orbit == N[b].orbit and not N[a].isStartNode and not N[b].isStartNode
		if drawn[p[3]] and not arc and not root(a) and not root(b) then
			local ax, ay, dx, dy = pos[a][1], pos[a][2], pos[b][1] - pos[a][1], pos[b][2] - pos[a][2]
			for _, c in ipairs(ids) do
				if c ~= a and c ~= b and together(c, a) and together(c, b) and not root(c) then
					local t = ((pos[c][1] - ax) * dx + (pos[c][2] - ay) * dy) / (dx * dx + dy * dy)
					if t > 0 and t < 1 and math.sqrt((pos[c][1] - ax - t * dx) ^ 2 + (pos[c][2] - ay - t * dy) ^ 2) < sizeOf(N[c]) / 2 then
						say(bad, a, "through", tostring(b), tostring(c))
					end
				end
			end
		end
	end
	-- the stats: known ones, a keystone's own flag only where it already is, no more than its kind of node gives today
	local known, most = statTexts().stats, {}
	for id, n in pairs(old) do
		eachStat(n, function(stat, v)
			local k = rank(n) .. " " .. stat
			most[k] = math.max(most[k] or 0, type(v) == "number" and v or 0)
		end)
	end
	for _, id in ipairs(ids) do
		local n, had = N[id], {}
		if old[id] then
			eachStat(old[id], function(stat, v)
				had[stat .. "=" .. tostring(v)] = true
			end)
		end
		if n.isStartNode then
			-- nothing to give
		elseif n.name == nil or n.name == "" then
			say(bad, id, "name")
		elseif not n.jewelSocket and not n.masteries and next(n.customStats or {}) == nil and next((old[id] or {}).customStats or {}) then
			say(bad, id, "empty")
		end
		eachStat(n, function(stat, v)
			if had[stat .. "=" .. tostring(v)] then
				return
			end
			if isFlag(stat) then
				say(bad, id, "flag", stat)
			elseif not known[stat] then
				say(bad, id, "stat", stat)
			elseif type(v) ~= "number" or v ~= v or v <= 0 or v > 1000 then
				say(bad, id, "value", stat)
			else
				local top = most[rank(n) .. " " .. stat]
				if top and v > top then
					say(warn, id, "big", stat, tostring(top))
				end
			end
		end)
	end
	local was, now = medians(old), medians(N)
	for _, stat in ipairs(sorted(now)) do
		if stat ~= "_map" and was[stat] and was[stat] ~= now[stat] then
			say(warn, 0, "median", stat, string.format("%g>%g", was[stat], now[stat]))
		end
	end
	return bad, warn
end

local base = nodesOf(read(TD .. "nodes.lua"))
if arg[1] == "check" then
	local N = nodesOf(io.read("*a"))
	local bad, warn = check(N, base)
	print(json({nodes = rows(N), problems = bad, warnings = warn}))
	return
end
dofile(TD .. "icons.lua")
dofile(TD .. "classlanes.lua")
local C, pt = statTexts(), dofile("data/scripts/chaos/i18n_strings.lua")["pt-BR"]
local icons, stats, classes = {}, {}, {}
for k, i in pairs(getTreeIcons()) do
	icons[k] = {i.x, i.y, i.w, i.h, (i.file or "/images/passivetree/skills"):gsub("^.*/", ""):gsub("%.png$", "")}
	icons[k][6] = nil
end
for k, t in pairs(C.stats) do
	stats[k] = {name = pt[t[1]] or t[1], text = pt[t[2]] or t[2]}
end
for k, c in pairs(C.classes) do
	local function open(list)
		local out = {}
		for _, s in ipairs(list or {}) do
			if s:sub(1, 1) == "@" then
				for _, q in ipairs(C.groups[s:sub(2)]) do
					out[#out + 1] = q
				end
			else
				out[#out + 1] = s
			end
		end
		return out
	end
	classes[k] = {primary = open(c.primary), secondary = open(c.secondary), irrelevant = open(c.irrelevant)}
end
local lanes = {_map = true}
for key, list in pairs(getClassLanes()) do
	for id, s in pairs(list) do
		lanes[id] = lanes[id] or {_map = true}
		lanes[id][key] = map(s)
	end
end
local uses, builds = {_map = true}, 0
for _, list in pairs(dofile("data/scripts/chaos/passive_builds_data.lua").classes) do
	for _, b in ipairs(list) do
		builds = builds + 1
		for _, id in ipairs(b.order) do
			uses[id] = (uses[id] or 0) + 1
		end
	end
end
local groups = {}
for i, g in ipairs(G) do
	groups[i] = {g.x, g.y}
end
print(json({nodes = rows(base), icons = icons, stats = stats, classes = classes, lanes = lanes, uses = uses, builds = builds, groups = groups, medians = medians(base)}))
