-- The chest presence (O1032), pure rules: which chests of the map a player sees, of what kind, whether this player has opened
-- them, the messages to the client (game_chestshow, through game_chestaura's opcode 118) and the reveal of an opening.
-- No engine API here: tests/chestshow_test.lua runs it with luajit and lua5.3. Engine file: chestshow.lua.
--   kinds   quest  a quest chest of the map (base quest system or a planned area), per character: opened when its storage is set
--           event  a chest of a content run that waits for its finishers (the rift chest, the Sealed Coffer: reward_sparkle.lua)
--           cursed the Cursed Chest (cursedchest.lua): sealed, its hordes running, or unsealed and waiting for its party
--   message {action = "chests", data = {c = [{p = {x, y, z}, k = kind, o = 0 | 1}]}}: the whole list in view, only when it changed
--           {action = "chestopen", data = {p, k, r = [{i = client id, n = name, c = count, q = rarity}], g = gold}}: an opening
ChaosChestShowCore = {}
local K = ChaosChestShowCore

K.KINDS = {quest = true, event = true, cursed = true}

local function set(list)
	local out = {}
	for _, v in ipairs(list or {}) do
		out[v] = true
	end
	return out
end

-- the static kind of a map item {id, aid, uid}: "quest" and how its state is read ({how = "system", storage} or
-- {how = "area", aid}), or nil
function K.classify(cfg, it)
	if type(it) ~= "table" then
		return nil
	end
	local q = cfg.quest or {}
	q._ids = q._ids or set(q.itemIds)
	q._sys = q._sys or set(q.systemAids)
	if not q._ids[it.id] then
		return nil
	end
	local aid, uid = tonumber(it.aid) or 0, tonumber(it.uid) or 0
	if q._sys[aid] and uid > 0 then
		return "quest", {how = "system", storage = uid}
	end
	local a = q.areaAids or {}
	if a[1] and aid >= a[1] and aid <= (a[2] or a[1]) then
		return "quest", {how = "area", aid = aid}
	end
	return nil
end

function K.posKey(p)
	return p.x .. ":" .. p.y .. ":" .. p.z
end

-- the 8 x 8 block of a tile
function K.chunkKey(x, y, z, size)
	size = size or 8
	return math.floor(x / size) .. ":" .. math.floor(y / size) .. ":" .. z
end

-- the blocks a view round `pos` touches: {{key, x0, y0, z}} (x0, y0: the block's first tile)
function K.chunksInView(pos, view, size)
	size = size or 8
	local out = {}
	local cx0, cx1 = math.floor((pos.x - view.x) / size), math.floor((pos.x + view.x) / size)
	local cy0, cy1 = math.floor((pos.y - view.y) / size), math.floor((pos.y + view.y) / size)
	for cy = cy0, cy1 do
		for cx = cx0, cx1 do
			out[#out + 1] = {key = cx .. ":" .. cy .. ":" .. pos.z, x0 = cx * size, y0 = cy * size, z = pos.z}
		end
	end
	return out
end

function K.inView(p, pos, view)
	return p.z == pos.z and math.abs(p.x - pos.x) <= view.x and math.abs(p.y - pos.y) <= view.y
end

local function dist(a, b)
	return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- the list for one player: chests = {{pos, kind, opened}} (any order) -> the nearest `max` in view, sorted by distance
-- then position (a stable order, so the signature does not flicker)
function K.listFor(pos, chests, view, max)
	local inview = {}
	for _, c in ipairs(chests) do
		if K.KINDS[c.kind] and K.inView(c.pos, pos, view) then
			inview[#inview + 1] = c
		end
	end
	table.sort(inview, function(a, b)
		local da, db = dist(a.pos, pos), dist(b.pos, pos)
		if da ~= db then
			return da < db
		end
		return K.posKey(a.pos) < K.posKey(b.pos)
	end)
	local out = {}
	for i = 1, math.min(max or 16, #inview) do
		local c = inview[i]
		out[i] = {p = {c.pos.x, c.pos.y, c.pos.z}, k = c.kind, o = c.opened and 1 or 0}
	end
	return out
end

function K.signature(list)
	local parts = {}
	for i, e in ipairs(list) do
		parts[i] = e.p[1] .. ":" .. e.p[2] .. ":" .. e.p[3] .. e.k .. e.o
	end
	return table.concat(parts, ",")
end

-- send only on a change: sent = {[pid] = signature}; returns the list to send, or nil. An empty list is sent once, when the
-- player had chests before (the client clears them).
function K.decide(sent, pid, list)
	local sig = K.signature(list)
	local before = sent[pid]
	if before == sig or (before == nil and sig == "") then
		return nil
	end
	sent[pid] = sig
	return list
end

-- the quest chests that turned opened since the last pass while the player stood within `radius`: prev = {[posKey] = 0 | 1}
-- of the player's last pass (updated in place) -> {chest}
function K.flips(prev, list, ppos, radius)
	local out = {}
	for _, e in ipairs(list) do
		local key = e.p[1] .. ":" .. e.p[2] .. ":" .. e.p[3]
		if e.k == "quest" and prev[key] == 0 and e.o == 1 and
				math.max(math.abs(e.p[1] - ppos.x), math.abs(e.p[2] - ppos.y)) <= radius and e.p[3] == ppos.z then
			out[#out + 1] = e
		end
		prev[key] = e.o
	end
	return out
end

-- the kit's rarity token of one item of a reveal: a unique, the rolled rarity id of gear, else by its sell value
function K.rarity(cfg, value, rarityId, unique)
	if unique then
		return "unique"
	end
	local r = cfg.rarityIds and cfg.rarityIds[tonumber(rarityId) or -1]
	if r then
		return r
	end
	value = tonumber(value) or 0
	for _, t in ipairs(cfg.rarity or {}) do
		if value >= t.value then
			return t.key
		end
	end
	return "common"
end

-- the reveal rows: items = {{clientId, name, count, value, rarityId, unique}} -> at most maxRows rows, the rarest first
local ORDER = {unique = 8, divine = 7, legendary = 6, rare = 5, magic = 4, uncommon = 3, common = 2, set = 7}
function K.rows(cfg, items)
	local out = {}
	for _, it in ipairs(items or {}) do
		local name = tostring(it.name or "")
		if name ~= "" then
			out[#out + 1] = {i = tonumber(it.clientId) or 0, n = name:sub(1, 40), c = math.max(1, math.floor(tonumber(it.count) or 1)),
				q = K.rarity(cfg, it.value, it.rarityId, it.unique)}
		end
	end
	table.sort(out, function(a, b)
		local oa, ob = ORDER[a.q] or 0, ORDER[b.q] or 0
		if oa ~= ob then
			return oa > ob
		end
		return a.n < b.n
	end)
	local max = cfg.maxRows or 12
	while #out > max do
		out[#out] = nil
	end
	return out
end

function K.openMessage(cfg, pos, kind, items, gold)
	if not K.KINDS[kind] then
		return nil
	end
	return {p = {pos.x, pos.y, pos.z}, k = kind, r = K.rows(cfg, items), g = math.max(0, math.floor(tonumber(gold) or 0))}
end

-- the per-character memory of the runtime chests a player opened (event and cursed chests have no storage):
-- state.opened[pid][posKey] = true, dropped with the chest or the player
function K.newState()
	return {opened = {}, sent = {}, prev = {}}
end

function K.markOpened(state, pid, pos)
	state.opened[pid] = state.opened[pid] or {}
	state.opened[pid][K.posKey(pos)] = true
end

function K.isOpened(state, pid, pos)
	local o = state.opened[pid]
	return o ~= nil and o[K.posKey(pos)] == true
end

-- forget the players who left and the runtime chests that are gone (alive = {[posKey] = true})
function K.prune(state, online, alive)
	for pid, o in pairs(state.opened) do
		if not online[pid] then
			state.opened[pid] = nil
		else
			for key in pairs(o) do
				if alive and not alive[key] then
					o[key] = nil
				end
			end
		end
	end
	for _, t in ipairs({state.sent, state.prev}) do
		for pid in pairs(t) do
			if not online[pid] then
				t[pid] = nil
			end
		end
	end
end

-- the state of a planned area's chest at pos: areas = ChaosAreaChests ({[aid] = {origin, chests = {["dx:dy:dz"] = {storage}}}})
-- -> the storage key, or nil when the area did not register (an older generated script)
function K.areaStorage(areas, aid, pos)
	local a = areas and areas[aid]
	if not a or not a.origin or not a.chests then
		return nil
	end
	local c = a.chests[(pos.x - a.origin.x) .. ":" .. (pos.y - a.origin.y) .. ":" .. (pos.z - a.origin.z)]
	return c and tonumber(c.storage) or nil
end

return K
