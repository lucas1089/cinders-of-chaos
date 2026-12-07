-- chaos_smoke_fx.lua: eleven grey smoke effects of a purchased 16 px smoke pack (O911, client pair 111; the art is in the
-- sprite pair only, client/tools/sprites/gen_smoke_fx.py, docs/CREDITS.md). The ids, send offsets, play times and loop marks
-- are the generated data/lib/chaos_smoke_fx_ids.lua (effects 9281..9291). This file is the one door, so nothing goes out to a
-- client that does not draw them. No spell sends them yet.
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 111 or more, read from the file at load (C.ON). Below
-- 111 every call returns false and sends nothing.
--
--   ChaosSmokeFx.at(pos, "sm_skull")          one effect by its name on the target tile
--   ChaosSmokeFx.to(player, pos, "sm_ghost")  the same, to one player's client only
--   ChaosSmokeFx.loops()                       the names of the looping effects (sent again to keep them), sorted
-- O917 (owner 2026-12-07: "eles tem que funcionar no pé do jogador"): from pair 115 (C.FEET_PAIR) the effects that stand
-- on the floor have their art at the body's feet and every send offset (dx, dy of the ids file) is a row of
-- data/lib/chaos_fx_send_offsets.lua gated at 115, added by Position:sendMagicEffect (chaos_constants.lua) or the engine
-- (src-patch 0060) to every send of the id, so the lib sends at the target tile; below 115 it adds the old offset dx0, dy0
-- itself (C.FEET, read from config.lua at load).
-- at / to return true when something went out. C.entry(name) gives the generated row or nil. Plain Lua, no engine call at
-- load (server/tests/smoke_fx_test.lua).

local C = {}

C.PAIR = 111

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
C.FEET_PAIR = 115
C.FEET = (C.recordedPair() or 0) >= C.FEET_PAIR

-- the generated table, read once when the gate is on
function C.ids()
	if not C.ON then
		return nil
	end
	if not ChaosSmokeFxIds and dofile then
		pcall(dofile, "data/lib/chaos_smoke_fx_ids.lua")
	end
	return ChaosSmokeFxIds
end

function C.entry(name)
	local I = type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

function C.loops()
	local I = C.ids()
	local out = {}
	if I then
		for name, e in pairs(I.effects) do
			if e.loop then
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
	local p = C.FEET and Position(x, y, z) or Position(x + (e.dx0 or e.dx), y + (e.dy0 or e.dy), z)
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

ChaosSmokeFx = C
return C
