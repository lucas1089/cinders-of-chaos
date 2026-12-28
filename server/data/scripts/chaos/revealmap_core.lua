-- The whole map explored in the beta (O1219): pure logic. Engine file: revealmap.lua; switch: beta_config.lua `revealMap`
-- (only while `enabled`); the file: tools/gen_revealed_map.py; tests: tests/revealmap_test.lua; overview: server/README.md
-- "Map revealed in the beta (O1219)". Lua 5.1 / LuaJIT and Lua 5.3 compatible.

ChaosRevealMapCore = ChaosRevealMapCore or {}
local K = ChaosRevealMapCore

K.POINTER = "data/chaos_revealmap.json" -- written by chaos-ctl.sh revealmap-build
K.REREAD_MS = 60000 -- the pointer is read again at most this often, so a new world's map needs no restart
K.MAX_BYTES = 64 * 1024 * 1024 -- the campaign world is 11 MB

function K.enabled(beta)
	return type(beta) == "table" and beta.enabled == true and beta.revealMap == true
end

-- the pointer file's table as {name, sha256, size}, nil when any of it is not what the tool writes
function K.pointer(t)
	if type(t) ~= "table" or t.v ~= 1 then
		return nil
	end
	local name, sha, size = t.name, t.sha256, t.size
	if type(name) ~= "string" or type(sha) ~= "string" or type(size) ~= "number" then
		return nil
	end
	if #sha ~= 64 or sha:find("[^0-9a-f]") or name ~= sha:sub(1, 32) .. ".otmm" then
		return nil
	end
	if size < 1 or size > K.MAX_BYTES or size ~= math.floor(size) then
		return nil
	end
	return {name = name, sha256 = sha, size = size}
end

-- the data of `state`: on with the file, or off (no switch, or no file made yet)
function K.payload(beta, pointer)
	if not (K.enabled(beta) and pointer) then
		return {on = false}
	end
	return {on = true, name = pointer.name, sha256 = pointer.sha256, size = pointer.size}
end

-- is the pointer read at `at` (ms, nil: never) old at `now`?
function K.due(at, now)
	return at == nil or now < at or now - at >= K.REREAD_MS
end
