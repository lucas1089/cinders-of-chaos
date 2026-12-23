-- chaos_wide_missiles.lua: missile ids above 255 (O737; engine src-patch 0094, client base patch 0208; server/README.md "Missile ids
-- above 255 (O737)").
-- The engine sends a 16-bit missile id to a client that asked for it at login (the main client from base patch 0208, the Unity client
-- with its flag) and one byte to any other client: an id up to 255 as it is, an id above 255 as the fallback set here or nothing at all.
-- This file holds the gate and the fallback table:
--   * C.on(): config.lua `chaosClientPair` (README "Client pair guard") is C.PAIR (83, server/tools/client_pair.py PAIR_MISSILE_U16) or
--     more AND the engine has src-patch 0094 (Game.setMissileFallback). Below it no pair has a missile above 255.
--   * C.id(id[, fallback]): the missile a script sends. An id up to 255 as it is; an id above 255 only while C.on(), else the fallback
--     (the argument or C.FALLBACK[id]) or nil (send nothing).
--   * C.FALLBACK: [id above 255] = the one-byte missile a client without 16-bit missiles sees instead. The tool that appends one adds
--     its row here (254 is never a fallback: it is CONST_ANI_WEAPONTYPE): the projectiles 256.. of pair 106 (O896), written by
--     client/tools/sprites/gen_spellcraft3_fx.py ids between its markers, one fallback by element; the projectiles 420.. of pair 122
--     (O1002), written by client/tools/sprites/gen_spellcraft4_fx.py ids between its own markers after them.
--   * C.apply(): every row to the engine (Game.setMissileFallback), at startup (data/scripts/chaos/wide_missiles.lua). 0 without the
--     engine patch.
-- Plain Lua, no engine call at load (server/tests/wide_missiles_test.lua).

local C = {}

C.PAIR = 83
C.MAX_BYTE = 255
C.WEAPON_TYPE = 254
C.FIRST_WIDE = 256
C.MAX_ID = 65535

C.FALLBACK = {
	-- BEGIN gen_spellcraft3_fx.py (O896): the projectiles of pair 106, one-byte fallback by element
	[256] = 36,
	[257] = 36,
	[258] = 36,
	[259] = 36,
	[260] = 11,
	[261] = 11,
	[262] = 11,
	[263] = 11,
	[264] = 36,
	[265] = 36,
	[266] = 36,
	[267] = 36,
	[268] = 36,
	[269] = 36,
	[270] = 36,
	[271] = 36,
	[272] = 36,
	[273] = 36,
	[274] = 36,
	[275] = 36,
	[276] = 4,
	[277] = 4,
	[278] = 4,
	[279] = 4,
	[280] = 4,
	[281] = 4,
	[282] = 29,
	[283] = 29,
	[284] = 29,
	[285] = 29,
	[286] = 29,
	[287] = 29,
	[288] = 36,
	[289] = 36,
	[290] = 36,
	[291] = 36,
	[292] = 36,
	[293] = 36,
	[294] = 36,
	[295] = 36,
	[296] = 36,
	[297] = 11,
	[298] = 36,
	[299] = 36,
	[300] = 36,
	[301] = 31,
	[302] = 31,
	[303] = 31,
	[304] = 31,
	[305] = 31,
	[306] = 36,
	[307] = 36,
	[308] = 36,
	[309] = 36,
	[310] = 36,
	[311] = 11,
	[312] = 11,
	[313] = 11,
	[314] = 11,
	[315] = 11,
	[316] = 11,
	[317] = 36,
	[318] = 36,
	[319] = 36,
	[320] = 36,
	[321] = 36,
	[322] = 36,
	[323] = 36,
	[324] = 36,
	[325] = 36,
	[326] = 36,
	[327] = 36,
	[328] = 36,
	[329] = 36,
	[330] = 36,
	[331] = 36,
	[332] = 36,
	[333] = 36,
	[334] = 36,
	[335] = 30,
	[336] = 30,
	[337] = 30,
	[338] = 36,
	[339] = 5,
	[340] = 5,
	[341] = 5,
	[342] = 5,
	[343] = 5,
	[344] = 5,
	[345] = 29,
	[346] = 29,
	[347] = 29,
	[348] = 29,
	[349] = 30,
	[350] = 30,
	[351] = 30,
	[352] = 30,
	[353] = 30,
	[354] = 30,
	[355] = 30,
	[356] = 30,
	[357] = 30,
	[358] = 11,
	[359] = 11,
	[360] = 11,
	[361] = 11,
	[362] = 11,
	[363] = 36,
	-- END gen_spellcraft3_fx.py
	-- BEGIN gen_spellcraft4_fx.py (O1002): the projectiles of pair 122, one-byte fallback by element
	[420] = 30,
	[421] = 36,
	[422] = 36,
	[423] = 5,
	[424] = 5,
	[425] = 4,
	[426] = 11,
	[427] = 11,
	[428] = 29,
	[429] = 11,
	[430] = 29,
	[431] = 11,
	[432] = 5,
	[433] = 30,
	[434] = 4,
	[435] = 36,
	[436] = 36,
	[437] = 11,
	[438] = 31,
	[439] = 36,
	[440] = 29,
	[441] = 29,
	[442] = 36,
	[443] = 5,
	[444] = 30,
	[445] = 11,
	[446] = 36,
	-- END gen_spellcraft4_fx.py
	-- BEGIN forge_objects.py (O1078): projectiles made in the Forge, one-byte fallback by element
	-- END forge_objects.py
}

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

-- the recorded pair, read once at load; tests set it by hand
C.recorded = C.recordedPair() or 0

function C.engine()
	return type(Game) == "table" and type(Game.setMissileFallback) == "function"
end

function C.on()
	return C.recorded >= C.PAIR and C.engine()
end

local function whole(v)
	return type(v) == "number" and v == math.floor(v)
end

function C.id(id, fallback)
	if not whole(id) or id < 0 or id > C.MAX_ID then
		return nil
	end
	if id <= C.MAX_BYTE then
		return id
	end
	if C.on() then
		return id
	end
	local fb = fallback or C.FALLBACK[id]
	if whole(fb) and fb >= 1 and fb <= C.MAX_BYTE and fb ~= C.WEAPON_TYPE then
		return fb
	end
	return nil
end

-- the problems of a fallback table (the engine's rule, chaoswidemissile.h Fallbacks::set, plus: 254 is never a fallback)
function C.check(tbl)
	local problems = {}
	for id, fb in pairs(tbl or C.FALLBACK) do
		if not whole(id) or id < C.FIRST_WIDE or id > C.MAX_ID then
			problems[#problems + 1] = "id " .. tostring(id) .. " is not 256..65535"
		elseif not whole(fb) or fb < 1 or fb > C.MAX_BYTE or fb == C.WEAPON_TYPE then
			problems[#problems + 1] = "fallback of " .. id .. " is not a one-byte missile (1..255, not 254)"
		end
	end
	table.sort(problems)
	return problems
end

function C.apply(tbl)
	if not C.engine() then
		return 0
	end
	local n = 0
	for id, fb in pairs(tbl or C.FALLBACK) do
		if #C.check({[id] = fb}) == 0 and Game.setMissileFallback(id, fb) then
			n = n + 1
		end
	end
	return n
end

ChaosWideMissiles = C
return C
