-- chaos_spellcraft4_fx.lua: the picked spell effects and projectiles of the fourth volume of a purchased 32 px spell effect set
-- (O1002, client pair 122; the art is in the sprite pair only, client/tools/sprites/gen_spellcraft4_fx.py, docs/CREDITS.md). The
-- ids, send offsets, play times, element tags and missile fallbacks are the generated data/lib/chaos_spellcraft4_fx_ids.lua
-- (effects 9757.., missiles 420..). This file is the one door, so nothing goes out to a client that does not draw them.
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 122 or more, read from the file at load (C.ON). Below
-- 122 every call returns false and sends nothing, and the callers keep the art they send today. A missile id is above 255:
-- it goes through ChaosWideMissiles.id (data/lib/chaos_wide_missiles.lua, O737), so a client without 16-bit missiles sees
-- the one-byte fallback of its element.
--
--   ChaosSpellcraft4Fx.at(pos, "sc4_ignis_mantilla")            one effect by its full name
--   ChaosSpellcraft4Fx.headed(pos, "sc4_sunblade_cleave", "ne") a melee hit, a wave or a cone by its heading (n ne e se s sw
--                                                              w nw); a name without headings is sent as it is
--   ChaosSpellcraft4Fx.shoot(from, to, "sc4_blazing_comet_orb") a projectile from one position to another
-- They return true when something went out. C.entry(name) / C.missile(name) give the generated row or nil. Plain Lua, no
-- engine call at load (server/tests/spellcraft4_fx_test.lua).

local C = {}

C.PAIR = 122

function C.parsePair(text)
	if type(text) ~= "string" then
		return nil
	end
	local v = text:match("^%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*$") or text:match("\n%s*chaosClientPair%s*=%s*(%d+)%s*%-?%-?[^\n]*")
	return v and tonumber(v) or nil
end

function C.recordedPair(path)
	local f = io.open(path or "config.lua", "r")
	if not f then
		return nil
	end
	local text = f:read("*a")
	f:close()
	return C.parsePair(text)
end

C.ON = (C.recordedPair() or 0) >= C.PAIR

-- the generated table, read once when the gate is on
function C.ids()
	if not C.ON then
		return nil
	end
	if not ChaosSpellcraft4FxIds and dofile then
		pcall(dofile, "data/lib/chaos_spellcraft4_fx_ids.lua")
	end
	return ChaosSpellcraft4FxIds
end

function C.entry(name)
	local I = type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

function C.missile(name)
	local I = type(name) == "string" and C.ids() or nil
	return I and I.missiles[name] or nil
end

C.DIRS = {"n", "ne", "e", "se", "s", "sw", "w", "nw"}
local isDir = {}
for _, d in ipairs(C.DIRS) do
	isDir[d] = true
end

-- the name to send for a base name and a heading: base_<dir> when the effect has headings, else the base itself
function C.nameFor(base, dir)
	if type(base) ~= "string" then
		return nil
	end
	if isDir[dir] and C.entry(base .. "_" .. dir) then
		return base .. "_" .. dir
	end
	if C.entry(base) then
		return base
	end
	if C.entry(base .. "_s") then
		return base .. "_s"
	end
	return nil
end

local function xyz(pos)
	if type(pos) ~= "table" and type(pos) ~= "userdata" then
		return nil
	end
	local ok, x, y, z = pcall(function()
		return pos.x, pos.y, pos.z
	end)
	if not ok or type(x) ~= "number" or type(y) ~= "number" or type(z) ~= "number" then
		return nil
	end
	return x, y, z
end

-- the effect `name` at a position; who = one player (only that client) or nil (everybody near)
function C.to(who, pos, name)
	local e = C.entry(name)
	if not e or not Position then
		return false
	end
	local x, y, z = xyz(pos)
	if not x then
		return false
	end
	local p = Position(x + e.dx, y + e.dy, z)
	if who then
		p:sendMagicEffect(e.id, who)
	else
		p:sendMagicEffect(e.id)
	end
	return true
end

function C.at(pos, name)
	return C.to(nil, pos, name)
end

function C.headed(pos, base, dir)
	local name = C.nameFor(base, dir)
	return name ~= nil and C.at(pos, name)
end

local function wide()
	if not ChaosWideMissiles and dofile then
		pcall(dofile, "data/lib/chaos_wide_missiles.lua")
	end
	return ChaosWideMissiles
end

-- the projectile `name` from one position to another: the 16-bit id at its send offset where the engine and the client
-- take it, else the one-byte fallback between the plain positions
function C.shoot(from, to, name)
	local m = C.missile(name)
	local W = m and wide() or nil
	if not m or not W or not Position then
		return false
	end
	local fx, fy, fz = xyz(from)
	local tx, ty, tz = xyz(to)
	if not fx or not tx then
		return false
	end
	local id = W.id(m.id, m.fb)
	if not id then
		return false
	end
	if id == m.id then
		Position(fx + m.dx, fy + m.dy, fz):sendDistanceEffect(Position(tx + m.dx, ty + m.dy, tz), id)
	else
		Position(fx, fy, fz):sendDistanceEffect(Position(tx, ty, tz), id)
	end
	return true
end

ChaosSpellcraft4Fx = C
return C
