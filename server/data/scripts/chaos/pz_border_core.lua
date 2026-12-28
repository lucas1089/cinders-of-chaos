-- The edge of the protection zone round every waypoint and teleport (O1256): pure rules, no engine calls
-- (tests/pz_border_test.lua). Numbers: pz_border_config.lua; engine glue: pz_border.lua; the picture: client
-- game_placemarks pzborder.lua. Lua 5.1 / LuaJIT and Lua 5.3.
ChaosPzBorderCore = ChaosPzBorderCore or {}
local K = ChaosPzBorderCore
local floor, abs = math.floor, math.abs

K.SIZE = 16 -- tiles of a square's side (the client's PzBorderLogic.SIZE)
-- the four sides of a tile: bit, step to the neighbour, step along the line
K.SIDES = {{1, 0, -1, 1, 0}, {2, 1, 0, 0, 1}, {4, 0, 1, 1, 0}, {8, -1, 0, 0, 1}}

function K.isWaypoint(cfg, aid)
	aid = tonumber(aid) or 0
	if aid == 0 then
		return false
	end
	for _, r in ipairs(cfg.waypointIds or {}) do
		if aid >= r[1] and aid <= r[2] then
			return true
		end
	end
	return false
end

-- the squares a client asked for: {{cx, cy}, ...} on the player's own floor and near the player, each once
function K.wanted(cfg, data, pos)
	local out, seen = {}, {}
	if type(data) ~= "table" or type(data.k) ~= "table" or not pos or tonumber(data.z) ~= pos.z then
		return out
	end
	local half = K.SIZE / 2
	for i = 1, cfg.maxChunks do
		local r = data.k[i]
		local cx, cy = type(r) == "table" and tonumber(r[1]), type(r) == "table" and tonumber(r[2])
		if cx and cy and cx == floor(cx) and cy == floor(cy) and abs(cx * K.SIZE + half - pos.x) <= cfg.reach
			and abs(cy * K.SIZE + half - pos.y) <= cfg.reach then
			local key = cx .. "," .. cy
			if not seen[key] then
				seen[key] = true
				out[#out + 1] = {cx, cy}
			end
		end
	end
	return out
end

-- a reader of the map in squares. probe(x, y, z) -> nil (no tile), or pz, open (a character can stand there), anchor (a
-- waypoint or a teleport); now() -> seconds
function K.newReader(cfg, probe, now)
	local cache, count = {}, 0
	local R = {}

	function R.square(cx, cy, z)
		local key = cx .. "," .. cy .. "," .. z
		local s, t = cache[key], now()
		if s and t - s.at < cfg.cacheS then
			return s
		end
		if not s then
			if count >= cfg.cacheMax then
				cache, count = {}, 0
			end
			count = count + 1
		end
		s = {at = t, pz = {}, open = {}, anchors = {}, any = false}
		for dy = 0, K.SIZE - 1 do
			for dx = 0, K.SIZE - 1 do
				local x, y = cx * K.SIZE + dx, cy * K.SIZE + dy
				local pz, open, anchor = probe(x, y, z)
				local i = dy * K.SIZE + dx
				if pz then
					s.pz[i] = true
					s.any = true
				end
				if open then
					s.open[i] = true
				end
				if anchor then
					s.anchors[#s.anchors + 1] = {x, y}
				end
			end
		end
		cache[key] = s
		return s
	end

	local function read(x, y, z)
		local cx, cy = floor(x / K.SIZE), floor(y / K.SIZE)
		local s, i = R.square(cx, cy, z), (y - cy * K.SIZE) * K.SIZE + (x - cx * K.SIZE)
		return s.pz[i] == true, s.open[i] == true
	end

	-- the tiles of a square where the zone ends: {i1, mask1, i2, mask2, ...}, i = dy * 16 + dx, mask = sum of K.SIDES bits.
	-- A side is an edge when the neighbour is no protection zone and a character could cross there. One blocked tile (a rock,
	-- a tree) does not break the line; a wall or the water has none, nobody walks out through it.
	function R.edges(cx, cy, z)
		local s, out = R.square(cx, cy, z), {}
		if not s.any then
			return out
		end
		local anchors
		local function near(x, y)
			if not anchors then
				anchors = {}
				local n = math.ceil(cfg.radius / K.SIZE)
				for ay = cy - n, cy + n do
					for ax = cx - n, cx + n do
						for _, a in ipairs(R.square(ax, ay, z).anchors) do
							anchors[#anchors + 1] = a
						end
					end
				end
			end
			for _, a in ipairs(anchors) do
				if abs(a[1] - x) <= cfg.radius and abs(a[2] - y) <= cfg.radius then
					return true
				end
			end
			return false
		end
		-- can a character stand on a tile of this row, there or one tile beside it?
		local function along(x, y, ax, ay, pz)
			for _, d in ipairs({0, -1, 1}) do
				local p, o = read(x + ax * d, y + ay * d, z)
				if o and p == pz then
					return true
				end
			end
			return false
		end
		for i = 0, K.SIZE * K.SIZE - 1 do
			if s.pz[i] then
				local x, y = cx * K.SIZE + i % K.SIZE, cy * K.SIZE + floor(i / K.SIZE)
				local mask = 0
				for _, side in ipairs(K.SIDES) do
					local nx, ny = x + side[2], y + side[3]
					if not read(nx, ny, z) and along(x, y, side[4], side[5], true) and along(nx, ny, side[4], side[5], false) then
						mask = mask + side[1]
					end
				end
				if mask > 0 and near(x, y) then
					out[#out + 1] = i
					out[#out + 1] = mask
				end
			end
		end
		return out
	end

	return R
end

return K
