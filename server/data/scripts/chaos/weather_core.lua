-- Weather, the pure part (weather.lua is the engine glue; tests/weather_test.lua; numbers in weather_config.lua;
-- server/README.md "Weather on the client (O208)", "Ambient particles (O226)"). The server only decides: whether it rains,
-- how strong, where, and which ambient mood the player's region has.
-- State: {raining, intensity, nextRollAt}. Each player has a "last sent" signature, so a message goes out only when
-- what that player should see changes. The message (JSON on ChaosOpcodes.weather, action "set"):
--     {k = "rain", i = 1..3, f = fadeMs}      or      {k = "none", f = fadeMs}
-- plus, only in a region with a mood (cfg.ambient.areas), a = "embers" | "dust" | "motes" (O226). A message of a player
-- outside every mood region is byte for byte the old one, so an older client sees no change. m = "ice" | "swamp" | "desert" |
-- "fire" | "crypt" (O234) is the same for the colour grade of the map: only in a region with a colour mood.
-- Lua 5.1 / LuaJIT and Lua 5.3 compatible. Time is in ms, supplied by the caller; luck is a function rng(n) -> 1..n.
ChaosWeather = ChaosWeather or {}
local W = ChaosWeather

function W.newState()
	return {raining = false, intensity = 0, nextRollAt = nil}
end

-- the strength of a new rain by the weights of cfg.intensities; falls back to 2
function W.pickIntensity(cfg, rng)
	local total = 0
	for _, e in ipairs(cfg.intensities or {}) do
		total = total + math.max(0, e.weight or 0)
	end
	if total <= 0 then
		return 2
	end
	local roll = rng(total)
	for _, e in ipairs(cfg.intensities) do
		local w = math.max(0, e.weight or 0)
		if roll <= w then
			return e.level
		end
		roll = roll - w
	end
	return 2
end

local function setRain(state, cfg, on, rng, level)
	if on then
		state.raining = true
		state.intensity = level and math.max(1, math.min(3, math.floor(level))) or W.pickIntensity(cfg, rng)
	else
		state.raining = false
		state.intensity = 0
	end
end

-- at server start (the base: 15% rain)
function W.startup(state, cfg, rng, now)
	setRain(state, cfg, rng(100) <= cfg.startChance, rng)
	state.nextRollAt = now + cfg.rollMs
end

-- the base's five-minute dice; true when the weather changed. A tick that comes late rolls once, not once per missed turn.
function W.roll(state, cfg, rng, now)
	if state.nextRollAt == nil then
		state.nextRollAt = now + cfg.rollMs
		return false
	end
	if now < state.nextRollAt then
		return false
	end
	state.nextRollAt = now + cfg.rollMs
	if state.raining then
		if rng(100) <= cfg.stopChance then
			setRain(state, cfg, false)
			return true
		end
	elseif rng(100) <= cfg.startChance then
		setRain(state, cfg, true, rng)
		return true
	end
	return false
end

-- staff: set it by hand (level nil = a fresh roll of the strength); the dice go on from now
function W.set(state, cfg, on, rng, level, now)
	setRain(state, cfg, on, rng, level)
	if now then
		state.nextRollAt = now + cfg.rollMs
	end
end

-- the area that holds a tile {x, y, z}, or nil
function W.areaAt(cfg, pos)
	if type(pos) ~= "table" or not pos.z then
		return nil
	end
	for _, a in ipairs(cfg.areas or {}) do
		if pos.z >= (a.minZ or 0) and pos.z <= (a.maxZ or 15) then
			local b = a.box
			if not b or (pos.x >= b[1] and pos.x <= b[3] and pos.y >= b[2] and pos.y <= b[4]) then
				return a
			end
		end
	end
	return nil
end

-- The ambient moods (O226): the kinds the client can draw. Anything else in a config is ignored here, so a typo never
-- reaches a client.
W.AMBIENT_KINDS = {embers = true, dust = true, motes = true}

-- The first area of a list ({name, kind, minZ, maxZ, box}, the box {x1, y1, x2, y2} inclusive and optional) that holds
-- the tile, or nil. One lookup for the ambient moods and the colour moods.
local function areaIn(areas, pos)
	for _, a in ipairs(areas or {}) do
		if pos.z >= (a.minZ or 0) and pos.z <= (a.maxZ or 15) then
			local b = a.box
			if not b or (pos.x >= b[1] and pos.x <= b[3] and pos.y >= b[2] and pos.y <= b[4]) then
				return a
			end
		end
	end
	return nil
end

-- The ambient kind of a tile: the first area of cfg.ambient.areas that holds it ({name, kind, minZ, maxZ, box}, the same
-- shape as the rain areas), or nil. Independent of the rain: it is a standing mood of the place, not the weather.
function W.ambientAt(cfg, pos)
	local amb = cfg.ambient
	if type(amb) ~= "table" or amb.enabled == false or type(pos) ~= "table" or not pos.z then
		return nil
	end
	local a = areaIn(amb.areas, pos)
	return a and W.AMBIENT_KINDS[a.kind] and a.kind or nil
end

-- The colour moods (O234): the kinds the client has a grade for (client game_visualfx grademood_logic.lua). Anything else
-- in a config is ignored here, so a typo never reaches a client.
W.MOOD_KINDS = {ice = true, swamp = true, desert = true, fire = true, crypt = true}

-- The colour mood of a tile: the first area of cfg.mood.areas that holds it (same shape and lookup as ambientAt), or nil
-- (no grade change). The client eases to it over about 2 s, so a border needs no care here.
function W.moodAt(cfg, pos)
	local md = cfg.mood
	if type(md) ~= "table" or md.enabled == false or type(pos) ~= "table" or not pos.z then
		return nil
	end
	local a = areaIn(md.areas, pos)
	return a and W.MOOD_KINDS[a.kind] and a.kind or nil
end

-- The biome sounds (O891; client game_chaosambience): the loops the client has. A tile's sound comes from, in order,
--   1. cfg.soundscape.areas (same shape and lookup as ambient.areas): places no mood names (forests, a jungle cave)
--   2. `biome` "sky": the steady reading of the tiles round the player (biome_sound_core.lua, the sky ground art)
--   3. the colour mood of the tile through cfg.soundscape.fromMood (crypt -> crypt, ice -> snow, fire -> lava, ...)
--   4. `biome` "shore": water near on a surface floor (biome_sound_core.lua)
--   5. the ambient particles of the tile through cfg.soundscape.fromAmbient (dust -> cave, motes -> forest, ...)
-- or nil (the client plays town in a protection zone, else nothing). Anything not in SOUND_KINDS is ignored. `biome` is
-- optional (nil: steps 2 and 4 are skipped).
W.SOUND_KINDS = {crypt = true, cave = true, forest = true, swamp = true, desert = true, snow = true, lava = true,
	sky = true, town = true, shore = true, hell = true, void = true, plains = true}

function W.soundAt(cfg, pos, biome)
	local sc = cfg.soundscape
	if type(sc) ~= "table" or sc.enabled == false or type(pos) ~= "table" or not pos.z then
		return nil
	end
	local a = areaIn(sc.areas, pos)
	if a and W.SOUND_KINDS[a.kind] then
		return a.kind
	end
	if biome == "sky" or biome == "hell" then
		return biome
	end
	local mood = W.moodAt(cfg, pos)
	local s = mood and type(sc.fromMood) == "table" and sc.fromMood[mood]
	if s and W.SOUND_KINDS[s] then
		return s
	end
	if biome == "shore" then
		return "shore"
	end
	local amb = W.ambientAt(cfg, pos)
	s = amb and type(sc.fromAmbient) == "table" and sc.fromAmbient[amb]
	if s and W.SOUND_KINDS[s] then
		return s
	end
	return nil
end

-- what the player at pos should see now (biome: the steady sky / shore reading of biome_sound_core.lua, or nil)
function W.message(state, cfg, pos, biome)
	local a = W.areaAt(cfg, pos)
	local msg
	if a and state.raining and a.kind == "rain" then
		msg = {k = "rain", i = state.intensity, f = cfg.fadeMs}
	else
		msg = {k = "none", f = cfg.fadeMs}
	end
	msg.a = W.ambientAt(cfg, pos)
	msg.m = W.moodAt(cfg, pos)
	msg.s = W.soundAt(cfg, pos, biome)
	return msg
end

local function signature(msg)
	return msg.k .. ":" .. tostring(msg.i or 0) .. ":" .. tostring(msg.a or "") .. ":" .. tostring(msg.m or "") ..
		(msg.s and (":" .. msg.s) or "")
end

-- The message to send to a player now, or nil when it is what he already has. `sent` is a table id -> signature (a
-- player is taken to see "none" until a first message went out, so a dry world sends nothing to nobody, except with
-- `force`: the client asked, or just logged in).
function W.decide(sent, id, state, cfg, pos, force, biome)
	local msg = W.message(state, cfg, pos, biome)
	local sig = signature(msg)
	if not force and (sent[id] or "none:0::") == sig then
		return nil
	end
	sent[id] = sig
	return msg
end

function W.forget(sent, id)
	sent[id] = nil
end
