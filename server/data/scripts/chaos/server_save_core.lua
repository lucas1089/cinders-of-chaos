-- Server save countdown with walk lock (O889), the pure part: server_save.lua is the engine side, server_save_config.lua
-- the numbers; tests/server_save_test.lua. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
--
-- Protocol (opcode 175, JSON {action, data}; server -> client only):
--   save   {in = seconds to the save, lock = seconds of the walk lock, kind = "save" | "stop"}   at every warning and at
--          login while a countdown runs
--   locked {s = seconds left}   the walk lock began (the character stands still until the save)
--   clear  {}                   the countdown is over without a shutdown: the overlay closes, walking is back
ChaosServerSaveCore = ChaosServerSaveCore or {}
local K = ChaosServerSaveCore

function K.validate(cfg)
	local out = {}
	if type(cfg) ~= "table" then
		return {"config is not a table"}
	end
	if type(cfg.patterns) ~= "table" or #cfg.patterns == 0 then
		out[#out + 1] = "patterns: at least one"
	end
	for i, p in ipairs(cfg.patterns or {}) do
		if type(p) ~= "string" or not p:find("%(%%d%+%)") then
			out[#out + 1] = "patterns " .. i .. ": needs a (%d+) capture"
		end
	end
	if cfg.keepPlayingPatterns ~= nil and type(cfg.keepPlayingPatterns) ~= "table" then
		out[#out + 1] = "keepPlayingPatterns: a list"
	end
	if type(cfg.lockSeconds) ~= "number" or cfg.lockSeconds < 0 or cfg.lockSeconds > 60 then
		out[#out + 1] = "lockSeconds: 0-60"
	end
	if type(cfg.releaseSeconds) ~= "number" or cfg.releaseSeconds < 5 then
		out[#out + 1] = "releaseSeconds: 5 or more"
	end
	return out
end

-- the minutes a broadcast names, or nil when it is no save warning
function K.minutesOf(cfg, text)
	if type(text) ~= "string" then
		return nil
	end
	for _, p in ipairs(cfg.patterns or {}) do
		local m = text:match(p)
		m = tonumber(m)
		if m and m >= 0 and m <= 240 then
			return m
		end
	end
	return nil
end

-- true when a save warning keeps the server open (the hourly autosave, or a daily save with `closes` false): such a
-- save gets no countdown and never holds a character. `closes` nil = unknown, taken as closing (the old behaviour).
function K.keepsPlaying(cfg, text, closes)
	if closes == false then
		return true
	end
	if type(text) ~= "string" then
		return false
	end
	for _, p in ipairs(cfg.keepPlayingPatterns or {}) do
		if text:find(p) then
			return true
		end
	end
	return false
end

-- the countdown after a warning of `seconds` at `now`: {saveAt, lockAt, releaseAt, kind}
function K.countdown(cfg, now, seconds, kind)
	seconds = math.max(0, math.floor(tonumber(seconds) or 0))
	local saveAt = now + seconds
	local lock = math.min(cfg.lockSeconds or 10, seconds)
	return {saveAt = saveAt, lockAt = saveAt - lock, releaseAt = saveAt + (cfg.releaseSeconds or 30),
		kind = kind == "stop" and "stop" or "save"}
end

-- what the client gets at `now` for a countdown (nil when it is over)
function K.message(cfg, cd, now)
	if not cd or now >= cd.releaseAt then
		return nil
	end
	return {["in"] = math.max(0, cd.saveAt - now), lock = math.max(0, cd.saveAt - cd.lockAt), kind = cd.kind}
end

-- the phase at `now`: "count" (before the lock), "lock" (from lockAt to releaseAt), "over"
function K.phase(cd, now)
	if not cd or now >= cd.releaseAt then
		return "over"
	end
	if now >= cd.lockAt then
		return "lock"
	end
	return "count"
end

-- true while a character the lock holds takes no damage (owner 2026-12-18: held still in a hunt it was hit for 25 s and
-- could die): `locked` is its entry in the lock table, `cd` the countdown. Read at every hit from the live state, so it
-- ends with the release, the logout or the countdown's own end (phase "over" at releaseAt), never later.
function K.immune(locked, cd, now)
	return locked ~= nil and K.phase(cd, now) == "lock"
end

-- the condition sub id of the lock's pacify (server_save.lua), so only that one is ever taken off
K.PACIFY_SUBID = 889

-- how long the pacify of a character locked at `now` lasts (ms): to the release time, never past it, 0 outside the lock
function K.pacifyMs(cd, now)
	if K.phase(cd, now) ~= "lock" then
		return 0
	end
	return math.max(0, (cd.releaseAt - now) * 1000)
end

-- a hit's values (onHealthChange / onManaChange): every part but healing is 0 while `immune`, unchanged otherwise.
-- `immune` is true for a held target and for a hit from a held attacker (or its summon): nobody deals free damage
-- while the lock makes them immune
function K.shield(immune, primary, primaryType, secondary, secondaryType, healingType)
	if immune then
		if primaryType ~= healingType then
			primary = 0
		end
		if secondaryType ~= healingType then
			secondary = 0
		end
	end
	return primary, primaryType, secondary, secondaryType
end

-- the speed change that holds a character of `speed` still, and the one that gives it back
function K.lockDelta(speed)
	speed = math.floor(tonumber(speed) or 0)
	if speed <= 0 then
		return 0
	end
	return -speed
end

return K
