-- chaos_fire_fx.lua: seventeen fire, blast and lightning effects of two purchased effect packs (O914, client pair 113; the
-- art is in the sprite pair only, client/tools/sprites/gen_fire_fx.py, docs/CREDITS.md). The ids, send offsets, play times
-- and element tags are the generated data/lib/chaos_fire_fx_ids.lua (effects 9292..9308). This file is the one door, so
-- nothing goes out to a client that does not draw them.
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 113 or more, read from the file at load (C.ON). Below
-- 113 every call returns false and sends nothing.
--
--   ChaosFireFx.at(pos, "fb_explosion")       one effect by its name on the target tile
--   ChaosFireFx.to(player, pos, "fb_phoenix")         the same, to one player's client only
--   ChaosFireFx.byElement("fire")             the names of the effects of one element tag, sorted
-- The send offset (dx, dy of the ids file) is not added here: it is a row of data/lib/chaos_fx_send_offsets.lua (gated at
-- pair 113), which Position:sendMagicEffect (chaos_constants.lua) or the engine (src-patch 0060) adds to every send of the
-- id, so a plain send at the target tile lands on it too (owner fix 2026-12-07: the art at the player's feet).
-- at / to return true when something went out. C.entry(name) gives the generated row or nil. Plain Lua, no engine call at
-- load (server/tests/fire_fx_test.lua).

local C = {}

C.PAIR = 113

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
	if not ChaosFireFxIds and dofile then
		pcall(dofile, "data/lib/chaos_fire_fx_ids.lua")
	end
	return ChaosFireFxIds
end

function C.entry(name)
	local I = type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

function C.byElement(el)
	local I = C.ids()
	local out = {}
	if I then
		for name, e in pairs(I.effects) do
			if e.el == el then
				out[#out + 1] = name
			end
		end
	end
	table.sort(out)
	return out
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
	local p = Position(x, y, z)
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

ChaosFireFx = C
return C
