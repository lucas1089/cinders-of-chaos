-- luajit chaosfootsteps_test.lua && lua5.3 chaosfootsteps_test.lua: the engine file against a mocked client (a walk step
-- on a ground of the table, a stock ground by its minimap colour, mounted and flying, other creatures, settings; the
-- signals of the real class tables: my own steps too)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- ---------------------------------------------------------------- the mocked client
local now = 1000
local warnings = {}
g_logger = { warning = function(m) warnings[#warnings + 1] = m end, info = function() end }
g_clock = { millis = function() return now end }
function cycleEvent(fn, ms) return { fn = fn, ms = ms } end
function removeEvent(e) if e then e.dead = true end end
-- connect, disconnect and signalcall as corelib has them: a second handler of a signal turns the field into a list
function connect(obj, t)
  for name, fn in pairs(t) do
    if not obj[name] then
      obj[name] = fn
    else
      if type(obj[name]) == 'function' then obj[name] = { obj[name] } end
      table.insert(obj[name], fn)
    end
  end
end
function disconnect(obj, t)
  for name, fn in pairs(t) do
    if obj[name] == fn then
      obj[name] = nil
    elseif type(obj[name]) == 'table' then
      for i, f in ipairs(obj[name]) do
        if f == fn then table.remove(obj[name], i) break end
      end
      if #obj[name] == 1 then obj[name] = obj[name][1] end
    end
  end
end
local function signalcall(slot, ...)
  if type(slot) == 'function' then return slot(...) end
  for _, fn in ipairs(slot or {}) do
    if fn(...) then return true end
  end
  return false
end
local store = {}
g_settings = { getNode = function(k) return store[k] end, setNode = function(k, v) store[k] = v end }
g_resources = { fileExists = function() return true end }
ThingCategoryItem = 0
-- the class tables of the engine: a field LocalPlayer has of its own hides the one of Creature. The base minimap and the
-- walking module connect the local player's moves before this module loads.
Creature = {}
LocalPlayer = setmetatable({}, { __index = Creature })
local baseMoves = 0
local function baseMove() baseMoves = baseMoves + 1 end
connect(LocalPlayer, { onPositionChange = baseMove })
SoundChannels = { Effect = 2 }

local played = {}
local channelGain = 1
g_sounds = {
  play = function(path, fade, gain)
    local src = { path = path, gain = gain }
    function src.setPitch(s, p) s.pitch = p end
    played[#played + 1] = src
    return src
  end,
  preload = function() end,
  isAudioEnabled = function() return true end,
  getChannel = function() return { getGain = function() return channelGain end, isEnabled = function() return true end } end,
}

-- tiles: position key -> ground id; item types: id -> {colour, speed}
local grounds, types = {}, {}
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
g_map = {
  getTile = function(pos)
    local id = grounds[key(pos)]
    if not id then return nil end
    return { getGround = function() return { getId = function() return id end } end }
  end,
}
g_things = {
  getThingType = function(id)
    local t = types[id]
    if not t then return nil end
    return { getMinimapColor = function() return t.colour end, getGroundSpeed = function() return t.speed end }
  end,
}

local function creature(id, local_, outfit)
  local c = setmetatable({ outfit = outfit or {} }, { __index = local_ and LocalPlayer or Creature })
  function c.getId() return id end
  function c.isLocalPlayer() return local_ end
  function c.getOutfit(self) return self.outfit end
  function c.getPosition(self) return self.pos end
  return c
end
local me = creature(1, true)
me.pos = { x = 100, y = 100, z = 7 }
local online = true
g_game = { isOnline = function() return online end, getLocalPlayer = function() return me end }
local levitate = true
modules = { client_chaos_wingfit = { ChaosWearPieces = { lifts = { [3600] = '0 -2' } },
  isLevitation = function() return levitate end } }

local env = setmetatable({}, { __index = _G })
local function load(file)
  local chunk
  if setfenv then
    chunk = assert(loadfile(dir .. file))
    setfenv(chunk, env)
  else
    chunk = assert(loadfile(dir .. file, 't', env))
  end
  chunk()
end
load('footsteplogic.lua')
load('footstep_grounds.lua')
load('chaosfootsteps.lua')
env.init()
-- a creature moves: the engine asks the creature for its handler
local function walk(c, newPos, oldPos) signalcall(c.onPositionChange, c, newPos, oldPos) end
eq(type(Creature.onPositionChange), 'function', 'connected to Creature.onPositionChange')

-- 1. my step on a ground of our art (33300 thick lush grass)
grounds['101,100,7'] = 33300
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 1, 'my step plays, once')
eq(baseMoves, 1, 'the handler that was there first still runs')
eq(played[1] and played[1].path:match('sounds/(grass)_%d%.ogg$'), 'grass', 'grass of the table')
eq(played[1] and played[1].pitch ~= nil, true, 'the pitch spread is set')
eq(env.debugState().last.class, 'grass', 'debug state: the last step')

-- 2. a stock ground by its minimap colour (sand)
now = now + 500
grounds['102,100,7'] = 1234
types[1234] = { colour = 207, speed = 150 }
walk(me, { x = 102, y = 100, z = 7 }, { x = 101, y = 100, z = 7 })
eq(played[2] and played[2].path:match('sounds/(sand)_%d%.ogg$'), 'sand', 'stock sand by the rule')
eq(env.classOf(1234), 'sand', 'classOf for the terminal')
eq(env.classOf(4321), 'stone', 'an unknown ground is stone')

-- 3. a teleport and a floor change: no step
now = now + 500
walk(me, { x = 110, y = 100, z = 7 }, { x = 102, y = 100, z = 7 })
walk(me, { x = 102, y = 101, z = 6 }, { x = 102, y = 100, z = 7 })
eq(#played, 2, 'no step on a teleport or a floor change')

-- 4. mounted, flying, Float off
now = now + 500
me.outfit = { mount = 12 }
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 2, 'mounted: silent')
now = now + 500
me.outfit = { wings = 3600 }
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 2, 'lifting wings: silent')
now = now + 500
levitate = false
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 3, 'Float off: the feet touch the ground')
me.outfit = {}

-- 5. another creature: quieter, too far is silent
now = now + 500
local wolf = creature(50, false)
walk(wolf, { x = 101, y = 100, z = 7 }, { x = 101, y = 101, z = 7 })
eq(#played, 4, 'a creature nearby steps')
eq(played[4].gain < played[3].gain, true, 'quieter than my own step')
walk(creature(51, false), { x = 120, y = 100, z = 7 }, { x = 119, y = 100, z = 7 })
eq(#played, 4, 'a creature far away is silent')

-- 6. settings, saved; the channel gain
env.setSettings({ enabled = false })
eq(store.chaosFootsteps.enabled, false, 'saved off')
now = now + 500
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 4, 'off: silent')
env.setSettings({ enabled = true, volume = 30 })
eq(env.getSettings().volume, 30, 'volume kept')
channelGain = 0
now = now + 500
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
eq(#played, 4, 'effect channel at 0: silent')
channelGain = 1

-- 7. no sound support: one warning
g_sounds = nil
now = now + 500
walk(me, { x = 101, y = 100, z = 7 }, { x = 100, y = 100, z = 7 })
walk(me, { x = 100, y = 100, z = 7 }, { x = 101, y = 100, z = 7 })
local n = 0
for _, w in ipairs(warnings) do if w:find('no sound support') then n = n + 1 end end
eq(n, 1, 'one warning without g_sounds')

env.terminate()
eq(Creature.onPositionChange, nil, 'disconnected')
eq(LocalPlayer.onPositionChange, baseMove, 'the local player keeps the other handler only')

print(string.format('chaosfootsteps_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
