-- chaos_new_spell_fx.lua: the door of the effects and missiles of the new spells of every class (O982, docs/NOVAS_MAGIAS.md 9, lot 0).
-- The art is drawn by code (client/tools/sprites/gen_new_spell_fx.py) into client pair 121 (server/tools/client_pair.py
-- PAIR_NEW_SPELLS): effects 9309-9756 and missiles 364-419, a block a line. The ids and send offsets are the generated
-- data/lib/chaos_new_spell_fx_ids.lua.
--
-- Gate: config.lua `chaosClientPair` is C.PAIR or more, read from the file at load (C.ON). Below it nothing here answers: C.at and
-- C.shoot return false and the spell draws its fallback (its `fx` / `shot` of the attack kit), so a server on pair 120 sends no
-- id a client cannot draw.
--   C.at(pos, name[, who])          a named effect at its send offset (who: only that player sees it)
--   C.shoot(from, to, name)         a named missile; an id above 255 goes through ChaosWideMissiles.id (O737): a client without
--                                   16-bit missiles sees the row's one-byte fallback `fb`
--   C.fallbacks()                   {[missile id] = fb} of every row: C.register merges them into ChaosWideMissiles.FALLBACK and
--                                   the engine (Game.setMissileFallback) once at startup
-- Plain Lua, no engine call at load (server/tests/new_spell_fx_test.lua).

local C = {}

C.PAIR = 121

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

-- the gate, read once at load; tests set it by hand
C.ON = (C.recordedPair() or 0) >= C.PAIR

function C.ids()
	if not ChaosNewSpellFxIds and dofile then
		pcall(dofile, "data/lib/chaos_new_spell_fx_ids.lua")
	end
	return ChaosNewSpellFxIds
end

function C.effect(name)
	local I = C.ON and type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

function C.missile(name)
	local I = C.ON and type(name) == "string" and C.ids() or nil
	return I and I.missiles[name] or nil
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

function C.at(pos, name, who)
	local e = C.effect(name)
	if not e or not Position then
		return false
	end
	local x, y, z = xyz(pos)
	if not x then
		return false
	end
	local p = Position(x + (e.dx or 0), y + (e.dy or 0), z)
	if who then
		p:sendMagicEffect(e.id, who)
	else
		p:sendMagicEffect(e.id)
	end
	return true
end

function C.shoot(from, to, name)
	local m = C.missile(name)
	if not m or not from or not from.sendDistanceEffect then
		return false
	end
	local id = m.id
	local W = ChaosWideMissiles
	if W and W.id then
		id = W.id(m.id, m.fb)
	elseif id > 255 then
		id = m.fb
	end
	if not id then
		return false
	end
	from:sendDistanceEffect(to, id)
	return true
end

function C.fallbacks()
	local out = {}
	local I = C.ids()
	for _, m in pairs(I and I.missiles or {}) do
		out[m.id] = m.fb
	end
	return out
end

-- merge the fallbacks into ChaosWideMissiles.FALLBACK (a row already there wins) and tell the engine; the count merged
function C.register()
	local W = ChaosWideMissiles
	local n = 0
	for id, fb in pairs(C.fallbacks()) do
		if W and W.FALLBACK and W.FALLBACK[id] == nil then
			W.FALLBACK[id] = fb
		end
		if Game and Game.setMissileFallback then
			Game.setMissileFallback(id, fb)
		end
		n = n + 1
	end
	return n
end

ChaosNewSpellFx = C
return C
