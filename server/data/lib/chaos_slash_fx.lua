-- chaos_slash_fx.lua: the melee slash effects of a purchased slash pack (O878, client pair 101; the art is in the sprite
-- pair only, client/tools/sprites/gen_slash_fx.py, docs/CREDITS.md). The ids, send offsets, play times and element tags are
-- the generated data/lib/chaos_slash_fx_ids.lua (ids 8317..). The melee auto attack sends them through
-- data/scripts/chaos/melee_slash.lua; this file is the one door, so nothing goes out to a client that does not draw them.
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 101 or more, read from the file at load (C.ON). Below
-- 101 every call returns false and sends nothing.
--
--   ChaosSlashFx.at(pos, "sl_steel_crater")            one effect by its full name
--   ChaosSlashFx.headed(pos, "sl_steel_cleave", "e")   a slash or a thrust by its heading (n e s w); a name without
--                                                      headings is sent as it is
-- at / headed return true when the effect went out. C.entry(name) gives {id, dx, dy, ms, el} or nil. Plain Lua, no engine
-- call at load (server/tests/melee_slash_test.lua).

local C = {}

C.PAIR = 101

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
	if not ChaosSlashFxIds and dofile then
		pcall(dofile, "data/lib/chaos_slash_fx_ids.lua")
	end
	return ChaosSlashFxIds
end

-- the entry of an effect name, or nil (gate off, no such name)
function C.entry(name)
	local I = type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

C.DIRS = {n = true, e = true, s = true, w = true}

-- the name to send for a base name and a heading: base_<dir> when the effect has headings, else the base itself; nil when
-- neither is known (or the gate is off)
function C.nameFor(base, dir)
	if type(base) ~= "string" then
		return nil
	end
	if C.DIRS[dir] and C.entry(base .. "_" .. dir) then
		return base .. "_" .. dir
	end
	if C.entry(base) then
		return base
	end
	if C.entry(base .. "_e") then
		return base .. "_e"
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

ChaosSlashFx = C
return C
