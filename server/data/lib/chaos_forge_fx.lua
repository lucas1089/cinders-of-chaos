-- chaos_forge_fx.lua: the effects and projectiles made in the Forge (O1078), by their key. The one door: a row answers only when
-- config.lua `chaosClientPair` (README "Client pair guard") is the row's pair or more, so nothing goes out to a client that does not draw
-- it. The rows are the generated data/lib/chaos_forge_fx_ids.lua (client/tools/sprites/forge_objects.py); the art is in the sprite pair.
--   C.effect(key[, dir])          id, dx, dy, ms of an effect; dir (n ne e se s sw w nw) for one with headings, else its first
--   C.at(pos, key[, dir[, who]])  sends it at a position; who = one player, nil = everybody near. false: nothing was sent
--   C.shoot(from, to, key)        the projectile, or its one-byte fallback where 16-bit ids do not exist (chaos_wide_missiles.lua)
--   C.dir(from, to)               the heading between two positions ("s" for the same tile)
-- Plain Lua, no engine call at load (server/tests/forge_fx_test.lua).

local C = {}

function C.parsePair(text)
	if type(text) ~= "string" then
		return nil
	end
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)")
	return v and tonumber(v) or nil
end

local function recorded()
	local f = io.open("config.lua", "r")
	if not f then
		return 0
	end
	local text = f:read("*a")
	f:close()
	return C.parsePair(text) or 0
end

C.pair = recorded()

function C.ids()
	if ChaosForgeFxIds == nil and dofile then
		ChaosForgeFxIds = false
		pcall(dofile, "data/lib/chaos_forge_fx_ids.lua")
	end
	return ChaosForgeFxIds or nil
end

local function row(kind, key)
	local I = type(key) == "string" and C.ids() or nil
	local r = I and I[kind][key]
	return r and r.pair <= C.pair and r or nil
end

local AT = {[1] = {}, [4] = {n = 0, e = 1, s = 2, w = 3, ne = 1, se = 1, sw = 3, nw = 3}, [8] = {n = 0, ne = 1, e = 2, se = 3, s = 4, sw = 5, w = 6, nw = 7}}

function C.effect(key, dir)
	local r = row("effects", key)
	if not r then
		return nil
	end
	return r.id + (AT[r.dirs][dir] or (r.dirs == 1 and 0) or AT[r.dirs].s), r.dx, r.dy, r.ms
end

function C.dir(from, to)
	local dx, dy = to.x - from.x, to.y - from.y
	local ax, ay = math.abs(dx), math.abs(dy)
	local v = ay * 2 > ax and dy ~= 0 and (dy < 0 and "n" or "s") or ""
	local h = ax * 2 > ay and dx ~= 0 and (dx < 0 and "w" or "e") or ""
	return v .. h ~= "" and v .. h or "s"
end

function C.at(pos, key, dir, who)
	local id, dx, dy = C.effect(key, dir)
	if not id or not pos then
		return false
	end
	local p = Position(pos.x + dx, pos.y + dy, pos.z)
	if who then
		p:sendMagicEffect(id, who)
	else
		p:sendMagicEffect(id)
	end
	return true
end

function C.shoot(from, to, key)
	local r = row("missiles", key)
	if not r or not from or not to then
		return false
	end
	if not ChaosWideMissiles and dofile then
		pcall(dofile, "data/lib/chaos_wide_missiles.lua")
	end
	local id = r.id
	if id > 255 then
		id = ChaosWideMissiles and ChaosWideMissiles.id(id)
	end
	if not id then
		return false
	end
	local dx, dy = r.dx, r.dy
	if id ~= r.id then -- the stock fallback is one tile
		dx, dy = 0, 0
	end
	Position(from.x + dx, from.y + dy, from.z):sendDistanceEffect(Position(to.x + dx, to.y + dy, to.z), id)
	return true
end

ChaosForgeFx = C
return C
