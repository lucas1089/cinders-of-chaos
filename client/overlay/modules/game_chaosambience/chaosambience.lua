-- Biome ambience (O891; client/MANIFEST.md "Biome ambience (O891)"): a quiet loop for the kind of place the player is in,
-- cross-faded on a change, under the region music. The rules are in ambiencelogic.lua; this file reads the client and
-- drives g_sounds (base patch 0032).
--
-- Where the biome comes from: game_chaosweather's getSoundscape() (the server's `s`, opcode 114) and the protection zone
-- of the local player (town). Playback: two private sound channels, 23 and 24, next to game_chaosmusic's 21 and 22. A
-- change starts the new loop on the idle channel with a fade-in and fades the other one out. With base patch 0188 the
-- source loops in the engine (no gap; the loops of gen_ambience.py wrap round with no seam); without it the loop goes
-- through the channel queue. The client's audio switch and a hidden window fade the loop out. Every engine call is
-- guarded; no g_sounds: one warning, silence. Settings (on / off, volume) in System > Sound, the window of game_chaossound.

local A = ChaosAmbienceLogic

local CHANNEL_A, CHANNEL_B = 23, 24

local settings = A.normalize(nil)
local state = A.newState()
local events, handlers = {}, {}
local reported = {}
local noSoundLogged = false
local missing = {}
local playing        -- {biome, channel, source, looping, at}
local idle = 1
local silent
local lastWanted

local function warnOnce(key, text)
  if reported[key] then return end
  reported[key] = true
  g_logger.warning('[chaosambience] ' .. text)
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      warnOnce(name, name .. ': ' .. tostring(res))
      return nil
    end
    return res
  end
end

local function nowMs()
  return g_clock.millis()
end

-- ---------------------------------------------------------------- engine
local function hasSounds()
  if g_sounds and g_sounds.getChannel then return true end
  if not noSoundLogged then
    noSoundLogged = true
    g_logger.warning('[chaosambience] this client has no sound support (g_sounds, base patch 0032): no ambience')
  end
  return false
end

local function channel(i)
  local ok, ch = pcall(g_sounds.getChannel, i == 1 and CHANNEL_A or CHANNEL_B)
  return ok and ch or nil
end

local function audioOn()
  if not g_sounds.isAudioEnabled then return true end
  local ok, on = pcall(g_sounds.isAudioEnabled)
  return not ok or on ~= false
end

local function fileThere(path)
  if not path then return false end
  if not (g_resources and g_resources.fileExists) then return true end
  local ok, there = pcall(g_resources.fileExists, path)
  if not ok or there then return true end
  if not missing[path] then
    missing[path] = true
    g_logger.warning('[chaosambience] ambience file missing: ' .. path)
  end
  return false
end

local function windowVisible()
  if g_window and g_window.isVisible then
    local ok, v = pcall(g_window.isVisible)
    if ok and v == false then return false end
  end
  return true
end

local function stopAll(fade)
  if not g_sounds then return end
  for i = 1, 2 do
    local ch = channel(i)
    if ch then pcall(ch.stop, ch, fade or 0) end
  end
  playing = nil
end

local function startLoop(biome, fade)
  local path = A.file(biome)
  local ch = channel(idle)
  if not ch or not path then return false end
  local old = playing and channel(playing.channel) or nil
  if old then pcall(old.stop, old, A.CROSSFADE) end
  pcall(ch.stop, ch, 0)
  pcall(ch.setGain, ch, A.gain(settings))
  local ok, src = pcall(ch.play, ch, path, fade, 1.0)
  if not ok then
    warnOnce(path, path .. ': ' .. tostring(src))
    playing = nil
    return false
  end
  local looping = false
  if src ~= nil and src.setLooping then
    looping = pcall(src.setLooping, src, true)
  end
  if not looping then pcall(ch.enqueue, ch, path, 0, 1.0) end
  playing = { biome = biome, channel = idle, source = src, looping = looping, at = nowMs() }
  idle = (idle == 1) and 2 or 1
  return true
end

local function sourceGone()
  if not playing or not playing.source then return false end
  local src = playing.source
  if not src.isPlaying then return false end
  local ok, on = pcall(src.isPlaying, src)
  return ok and on == false and nowMs() - playing.at > 1500
end

-- ---------------------------------------------------------------- where the player is
local function inPz(player)
  if player.isInProtectionZone then
    local ok, pz = pcall(player.isInProtectionZone, player)
    if ok then return pz == true end
  end
  if PlayerStates and PlayerStates.Pz and player.hasState then
    local ok, pz = pcall(player.hasState, player, PlayerStates.Pz)
    if ok then return pz == true end
  end
  return false
end

local function snapshot()
  local snap = { online = g_game.isOnline() }
  if not snap.online then return snap end
  local player = g_game.getLocalPlayer()
  if player then snap.pz = inPz(player) end
  local w = modules.game_chaosweather
  if w and type(w.getSoundscape) == 'function' then
    local ok, s = pcall(w.getSoundscape)
    if ok then snap.server = s end
  end
  return snap
end

-- ---------------------------------------------------------------- the loop
local function tick()
  if not hasSounds() then return end
  lastWanted = A.wanted(snapshot())
  local biome, changed = A.step(state, lastWanted, nowMs())
  local why = A.silentReason({ enabled = settings.enabled, gain = A.gain(settings), audio = audioOn(),
    visible = windowVisible(), biome = biome, file = fileThere(A.file(biome)) })
  if why then
    if playing then stopAll(why == 'nowhere' and A.CROSSFADE or A.MUTE_FADE) end
    silent = why
    return
  end
  local wasSilent = silent ~= nil
  silent = nil
  if not playing or wasSilent or sourceGone() then
    startLoop(biome, A.FIRST_FADE)
  elseif changed or playing.biome ~= biome then
    startLoop(biome, A.CROSSFADE)
  end
end

local function onGameStart()
  state = A.newState()
  safe('tick', tick)()
end

local function onGameEnd()
  state = A.newState()
  stopAll(0)
end

-- ---------------------------------------------------------------- settings (the System > Sound window of game_chaossound)
local function loadSettings()
  settings = A.normalize(g_settings.getNode('chaosAmbience'))
end

local function saveSettings()
  g_settings.setNode('chaosAmbience', settings)
end

function getSettings()
  return { enabled = settings.enabled, volume = settings.volume }
end

-- t: {enabled, volume (0..100)}; missing keys keep their value
function setSettings(t)
  if type(t) ~= 'table' then return end
  local merged = getSettings()
  for k, v in pairs(t) do merged[k] = v end
  local before = settings
  settings = A.normalize(merged)
  saveSettings()
  if playing and settings.enabled and before.volume ~= settings.volume then
    local ch = channel(playing.channel)
    if ch then pcall(ch.setGain, ch, A.gain(settings)) end
  end
  safe('tick', tick)()
end

-- for the live check (terminal: modules.game_chaosambience.debugState())
function debugState()
  return { wanted = lastWanted, current = state.current, pending = state.pending, playing = playing and playing.biome or nil,
    looping = playing and playing.looping or nil, channel = playing and playing.channel or nil, silent = silent,
    gain = A.gain(settings) }
end

-- ---------------------------------------------------------------- init
function init()
  loadSettings()
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  events.tick = cycleEvent(safe('tick', tick), A.TICK_MS)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  for _, e in pairs(events) do removeEvent(e) end
  events = {}
  if handlers.game then disconnect(g_game, handlers.game) end
  handlers = {}
  stopAll(0)
end
