-- Footsteps (O892; client/MANIFEST.md "Footsteps (O892)"): a step sound by the ground under every walker. The rules are
-- in footsteplogic.lua, the class of our own grounds in footstep_grounds.lua (client/tools/gen_footstep_grounds.py);
-- this file reads the client and plays through g_sounds (base patch 0032). No server opcode: the client sees the ground.
--
-- Where a step comes from: Creature.onPositionChange (any creature in view; the local player too) to a tile one step
-- away on the same floor. The class: the ground item of the new tile (Tile:getGround()), its client id in the table, else
-- the item type's dat minimap colour and ground speed (g_things.getThingType). Mounted or flying (wings that lift their
-- wearer, client_chaos_wingfit's Float option on): silent. Volume: the slider x the Effect channel's gain (the client's
-- own sound options) x the distance fade for others; the client's audio switch mutes it. Pitch: a source with setPitch
-- takes the small random spread. Every engine call is guarded; no g_sounds: one warning, silence. Settings (on / off,
-- volume) in System > Sound, the window of game_chaossound.

local F = ChaosFootstepLogic

local settings = F.normalize(nil)
local state = F.newState()
local index = {}
local classCache = {}     -- ground client id -> class (the table, then the rule)
local handlers, events = {}, {}
local reported = {}
local missing = {}
local noSoundLogged = false
local preloaded = false
local lastStep            -- {class, file, gain, pitch, at, mine}: the last step played (terminal check)

local function warnOnce(key, text)
  if reported[key] then return end
  reported[key] = true
  g_logger.warning('[chaosfootsteps] ' .. text)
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
  if g_sounds and g_sounds.play then return true end
  if not noSoundLogged then
    noSoundLogged = true
    g_logger.warning('[chaosfootsteps] this client has no sound support (g_sounds, base patch 0032): no footsteps')
  end
  return false
end

-- 0..1: the Effect channel's gain, 0 when the audio is off or the channel disabled; 1 when unknown
local function clientVolume()
  if g_sounds.isAudioEnabled then
    local ok, on = pcall(g_sounds.isAudioEnabled)
    if ok and on == false then return 0 end
  end
  if not g_sounds.getChannel or type(SoundChannels) ~= 'table' or not SoundChannels.Effect then return 1 end
  local ok, ch = pcall(g_sounds.getChannel, SoundChannels.Effect)
  if not ok or not ch then return 1 end
  if ch.isEnabled then
    local ok2, on = pcall(ch.isEnabled, ch)
    if ok2 and on == false then return 0 end
  end
  if ch.getGain then
    local ok3, gain = pcall(ch.getGain, ch)
    if ok3 and type(gain) == 'number' then return math.max(0, math.min(1, gain)) end
  end
  return 1
end

local function fileThere(path)
  if not (g_resources and g_resources.fileExists) then return true end
  local ok, there = pcall(g_resources.fileExists, path)
  if not ok or there then return true end
  if not missing[path] then
    missing[path] = true
    g_logger.warning('[chaosfootsteps] sound file missing: ' .. path)
  end
  return false
end

local function preload()
  if preloaded or not hasSounds() or not g_sounds.preload then return end
  preloaded = true
  for _, path in ipairs(F.allFiles()) do
    if fileThere(path) then pcall(g_sounds.preload, path) end
  end
end

local function play(path, gain, pitch)
  if not fileThere(path) then return false end
  local ok, src = pcall(g_sounds.play, path, 0, gain)
  if not ok then
    warnOnce(path, path .. ': ' .. tostring(src))
    return false
  end
  if src ~= nil and pitch and pitch ~= 1 and src.setPitch then pcall(src.setPitch, src, pitch) end
  return true
end

-- ---------------------------------------------------------------- the ground
local function number(obj, method)
  local fn = obj and obj[method]
  if type(fn) ~= 'function' then return nil end
  local ok, v = pcall(fn, obj)
  return ok and tonumber(v) or nil
end

local function classOfId(id)
  local cls = classCache[id]
  if cls then return cls end
  local info
  if not index[id] and g_things and g_things.getThingType and ThingCategoryItem ~= nil then
    local ok, t = pcall(g_things.getThingType, id, ThingCategoryItem)
    if ok and t then info = { colour = number(t, 'getMinimapColor'), speed = number(t, 'getGroundSpeed') } end
  end
  cls = F.classOf(index, id, info)
  classCache[id] = cls
  return cls
end

local function classAt(pos)
  if not g_map.getTile then return nil end
  local tile = g_map.getTile(pos)
  if not tile or not tile.getGround then return nil end
  local ground = tile:getGround()
  if not ground then return nil end
  return classOfId(ground:getId())
end

-- ---------------------------------------------------------------- off the ground
local function wingfit()
  local wf = modules.client_chaos_wingfit
  return type(wf) == 'table' and wf or nil
end

local function liftTable()
  local wf = wingfit()
  local pieces = wf and wf.ChaosWearPieces or ChaosWearPieces
  return type(pieces) == 'table' and pieces.lifts or nil
end

local function levitating()
  local wf = wingfit()
  if wf and type(wf.isLevitation) == 'function' then
    local ok, on = pcall(wf.isLevitation)
    if ok then return on ~= false end
  end
  return true
end

local function offGround(creature)
  if not creature.getOutfit then return false end
  local ok, outfit = pcall(creature.getOutfit, creature)
  if not ok then return false end
  return F.offGround(outfit, liftTable(), levitating())
end

-- ---------------------------------------------------------------- steps
local function onPositionChange(creature, newPos, oldPos)
  if not settings.enabled or not creature or not g_game.isOnline() then return end
  if not F.isStep(oldPos, newPos) then return end
  local me = g_game.getLocalPlayer()
  if not me then return end
  local mine = creature:isLocalPlayer()
  local myPos = me:getPosition()
  if not mine and not F.distanceGain(myPos, newPos) then return end
  if not hasSounds() then return end
  local volume = clientVolume()
  if volume <= 0 then return end
  local step = { id = creature:getId(), mine = mine, from = oldPos, to = newPos, me = myPos,
    class = classAt(newPos), offGround = offGround(creature) }
  local path, gain, pitch = F.request(state, step, nowMs(), settings, nil, volume)
  if not path then return end
  if play(path, gain, pitch) then
    lastStep = { class = step.class, file = path, gain = gain, pitch = pitch, at = nowMs(), mine = mine }
  end
end

-- ---------------------------------------------------------------- settings (the System > Sound window of game_chaossound)
local function loadSettings()
  settings = F.normalize(g_settings.getNode('chaosFootsteps'))
end

local function saveSettings()
  g_settings.setNode('chaosFootsteps', settings)
end

function getSettings()
  return { enabled = settings.enabled, volume = settings.volume }
end

-- t: {enabled, volume (0..100)}; missing keys keep their value
function setSettings(t)
  if type(t) ~= 'table' then return end
  local merged = getSettings()
  for k, v in pairs(t) do merged[k] = v end
  settings = F.normalize(merged)
  saveSettings()
end

-- the class of a ground client id (the terminal: modules.game_chaosfootsteps.classOf(4526))
function classOf(id)
  id = tonumber(id)
  return id and classOfId(id) or nil
end

function debugState()
  return { last = lastStep, gain = F.gain(settings), table = ChaosFootstepGrounds and ChaosFootstepGrounds.count or 0 }
end

-- ---------------------------------------------------------------- game start and end
local function onGameStart()
  state = F.newState()
  preload()
end

local function onGameEnd()
  state = F.newState()
end

-- ---------------------------------------------------------------- init
function init()
  loadSettings()
  index = F.buildIndex(ChaosFootstepGrounds)
  classCache = {}
  handlers.creature = { onPositionChange = safe('step', onPositionChange) }
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  -- my own steps need the hook on LocalPlayer: the minimap and the walking module have a LocalPlayer.onPositionChange, and
  -- that field hides Creature.onPositionChange for the local player
  connect(LocalPlayer, handlers.creature)
  connect(Creature, handlers.creature)
  connect(g_game, handlers.game)
  events.prune = cycleEvent(safe('prune', function() F.prune(state, nowMs()) end), 5000)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  for _, e in pairs(events) do removeEvent(e) end
  events = {}
  if handlers.creature then
    disconnect(LocalPlayer, handlers.creature)
    disconnect(Creature, handlers.creature)
  end
  if handlers.game then disconnect(g_game, handlers.game) end
  handlers = {}
end
