-- Biome ambience (O891; client/MANIFEST.md "Biome ambience (O891)"): the rules, no engine calls (ambiencelogic_test.lua).
-- Which loop fits where the player is, when a change of place is real, the volume curve and the saved settings.
-- chaosambience.lua reads the client and plays on two private channels next to game_chaosmusic's.
--
-- Where the biome comes from:
--   the server   weather.lua sends the biome sound of the player's tile in `s` of its message (opcode 114; weather_core.lua
--                W.soundAt: the soundscape areas, else the colour mood, else the ambient particles of the tile);
--                game_chaosweather keeps it (getSoundscape())
--   town         a protection zone with no server biome, or one of an open-air kind (forest, desert, snow, shore, sky):
--                the hum of a town; a crypt, cave, swamp or lava place keeps its own loop
--   nothing      no loop (open fields between places)
ChaosAmbienceLogic = {}
local A = ChaosAmbienceLogic

A.DIR = '/modules/game_chaosambience/ambience/'
-- the biomes (the server's weather_core.lua W.SOUND_KINDS); each has one loop amb_<biome>.ogg (client/tools/gen_ambience.py)
A.BIOMES = { 'crypt', 'cave', 'forest', 'swamp', 'desert', 'snow', 'lava', 'sky', 'town', 'shore', 'hell', 'void', 'plains' }
A.OPEN_AIR = { forest = true, desert = true, snow = true, shore = true, sky = true }

A.CROSSFADE = 3.0     -- seconds: the old loop fades out while the new one fades in
A.FIRST_FADE = 2.0    -- seconds: the first loop after silence
A.MUTE_FADE = 1.0     -- seconds: out when switched off or the window is hidden
A.HOLD_MS = 2500      -- the wanted biome holds this long before the loop follows (a step over a border is no change)
A.MIN_HOLD_MS = 4000  -- no new switch while the last cross-fade runs
A.TICK_MS = 500
A.LEVEL = 0.55        -- the loops are quiet beds: at most this much of the channel at the full slider

local known = {}
for _, b in ipairs(A.BIOMES) do known[b] = true end

function A.isBiome(b)
  return type(b) == 'string' and known[b] == true
end

-- ---------------------------------------------------------------- settings
A.DEFAULTS = { enabled = true, volume = 40 }

function A.normalize(t)
  t = type(t) == 'table' and t or {}
  local v = tonumber(t.volume)
  if not v or v ~= v then v = A.DEFAULTS.volume end
  return { enabled = t.enabled ~= false, volume = math.max(0, math.min(100, math.floor(v + 0.5))) }
end

-- 0..1: the slider on the same even curve as the music, times LEVEL
function A.gain(settings)
  if not settings or not settings.enabled then return 0 end
  local v = (tonumber(settings.volume) or 0) / 100
  if v <= 0 then return 0 end
  return math.min(1, v ^ 1.5) * A.LEVEL
end

function A.file(biome)
  if not A.isBiome(biome) then return nil end
  return A.DIR .. 'amb_' .. biome .. '.ogg'
end

-- ---------------------------------------------------------------- where
-- snap: {online, server = the server's biome or nil, pz = in a protection zone}; returns a biome or nil (silence)
function A.wanted(snap)
  if type(snap) ~= 'table' or not snap.online then return nil end
  local s = A.isBiome(snap.server) and snap.server or nil
  if snap.pz and (s == nil or A.OPEN_AIR[s]) then return 'town' end
  return s
end

-- ---------------------------------------------------------------- hysteresis
-- current / pending hold a biome or '' (silence); nil pending: no change waits
function A.newState()
  return { current = nil, pending = nil, since = 0, switchedAt = -math.huge }
end

-- one tick: returns the biome to play (nil: silence) and true when it changed
function A.step(st, wanted, now)
  local w = wanted or ''
  if st.current == nil then
    -- the first tick of a game takes the place at once
    st.current, st.pending, st.switchedAt = w, nil, now
    return wanted, true
  end
  if w == st.current then
    st.pending = nil
    return wanted, false
  end
  if st.pending ~= w then
    st.pending, st.since = w, now
  end
  local cur = st.current ~= '' and st.current or nil
  if now - st.switchedAt < A.MIN_HOLD_MS then return cur, false end
  if now - st.since >= A.HOLD_MS then
    st.current, st.pending, st.switchedAt = w, nil, now
    return wanted, true
  end
  return cur, false
end

-- ---------------------------------------------------------------- silence
-- why nothing plays now, or nil; env: {enabled, gain, audio (client switch), visible (window), biome, file}
function A.silentReason(env)
  if not env.enabled then return 'off' end
  if (env.gain or 0) <= 0 then return 'volume' end
  if env.audio == false then return 'audio' end
  if env.visible == false then return 'hidden' end
  if env.biome == nil then return 'nowhere' end
  if env.file == false then return 'file' end
  return nil
end
