-- chaos_mega5_fx.lua: five spell effects and three stock projectiles of the fifth volume of a purchased effect set (O1060,
-- client pair 122; the art is in the sprite pair only, client/tools/sprites/gen_mega5_fx.py, docs/CREDITS.md). The ids, send
-- offsets, play times and send rules are the generated data/lib/chaos_mega5_fx_ids.lua. This file is the one door, so nothing
-- of it goes out to a client that does not draw it.
--
-- Gate: config.lua `chaosClientPair` (README "Client pair guard") is 122 or more, read from the file at load (C.ON). Below 122
-- every call answers nil / 0, so the new spells send their older art and the stock bolts and arrow fly as before.
--   C.spell(name)      the row of a new spell's effect name (nsfx: Plague Pit, Eternal Winter, Caltrop Scatter, Smoke
--                      Serpent, Silent Step) or nil; data/lib/chaos_new_spell_fx.lua sends it ahead of every older layer
--   C.register()       the in-place missiles 2, 14 and 3 by name into ChaosVfxMissile at their send offset; data/lib/
--                      chaos_pack29_vfx.lua C.missiles maps CONST_ANI_BOLT / POWERBOLT / ARROW to these names, so the engine
--                      override of src-patch 0045 sends every bolt and arrow centred on the 3 x 3 art (O526 did so for 5 and
--                      37). Returns the names registered
-- Plain Lua, no engine call at load (server/tests/mega5_fx_test.lua).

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

-- from this pair Plague Pit and Caltrop Scatter send their redrawn effects (owner 2026-12-26, gen_ground_fix_fx.py)
C.PAIR_FIX = 126
C.ON_FIX = (C.recordedPair() or 0) >= C.PAIR_FIX

-- the generated table, read once when the gate is on
function C.ids()
	if not C.ON then
		return nil
	end
	if ChaosMega5FxIds == nil and dofile then
		ChaosMega5FxIds = false
		pcall(dofile, "data/lib/chaos_mega5_fx_ids.lua")
	end
	return ChaosMega5FxIds or nil
end

function C.spell(name)
	if C.ON and C.ON_FIX and type(name) == "string" then
		if ChaosGroundFixFxIds == nil and dofile then
			ChaosGroundFixFxIds = false
			pcall(dofile, "data/lib/chaos_ground_fix_fx_ids.lua")
		end
		local row = ChaosGroundFixFxIds and ChaosGroundFixFxIds.effects[name]
		if row then
			return row
		end
	end
	local I = type(name) == "string" and C.ids() or nil
	return I and I.effects[name] or nil
end

-- the engine constant -> the name of its in-place missile (the names C.register gives ChaosVfxMissile)
function C.stockNames()
	local out = {}
	local I = C.ids()
	for name, m in pairs(I and I.missiles or {}) do
		out[m.stock] = name
	end
	return out
end

function C.register()
	local I = C.ids()
	if not I then
		return 0
	end
	ChaosVfxMissile = ChaosVfxMissile or {}
	local n = 0
	for name, m in pairs(I.missiles) do
		ChaosVfxMissile[name] = {id = m.id, dx = m.dx, dy = m.dy}
		n = n + 1
	end
	return n
end

ChaosMega5Fx = C
return C
