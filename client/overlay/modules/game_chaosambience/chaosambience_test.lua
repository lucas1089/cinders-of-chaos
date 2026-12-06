-- luajit chaosambience_test.lua && lua5.3 chaosambience_test.lua: the engine file against a mocked client (channels 23 and
-- 24, cross-fade, loops, settings, window, game start and end)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- ---------------------------------------------------------------- the mocked client
local now = 0
local warnings = {}
g_logger = { warning = function(m) warnings[#warnings + 1] = m end, info = function() end }
g_clock = { millis = function() return now end }
local cycles = {}
function cycleEvent(fn, ms) local e = { fn = fn, ms = ms } cycles[#cycles + 1] = e return e end
function removeEvent(e) if e then e.dead = true end end
function connect(obj, t) obj.__handlers = t end
function disconnect(obj) obj.__handlers = nil end
local store = {}
g_settings = { getNode = function(k) return store[k] end, setNode = function(k, v) store[k] = v end }
local visible = true
g_window = { isVisible = function() return visible end }
local files = {}
g_resources = { fileExists = function(p) return files[p] ~= false end }

local online, pz = false, false
local player = { isInProtectionZone = function() return pz end }
g_game = {
  isOnline = function() return online end,
  getLocalPlayer = function() return online and player or nil end,
}
local soundscape
modules = { game_chaosweather = { getSoundscape = function() return soundscape end } }

local looping = true
local audio = true
local log = {}
local function newChannel(id)
  local ch = { id = id, gain = 1 }
  function ch.play(self, file, fade, gain)
    local src = { file = file, playing = true }
    if looping then
      function src.setLooping(s, on) s.loop = on end
      function src.isPlaying(s) return s.playing end
    end
    self.src = src
    log[#log + 1] = { 'play', self.id, file, fade, self.gain }
    return src
  end
  function ch.stop(self, fade) log[#log + 1] = { 'stop', self.id, fade } end
  function ch.enqueue(self, file, fade) log[#log + 1] = { 'enqueue', self.id, file, fade } end
  function ch.setGain(self, g) self.gain = g; log[#log + 1] = { 'gain', self.id, g } end
  return ch
end
local channels = {}
local function installSounds()
  g_sounds = {
    getChannel = function(id) channels[id] = channels[id] or newChannel(id) return channels[id] end,
    isAudioEnabled = function() return audio end,
  }
end

local function tick(ms)
  now = now + (ms or 500)
  for _, c in ipairs(cycles) do if not c.dead then c.fn() end end
end
local function ticks(n) for _ = 1, n do tick(500) end end
local function last(kind)
  for i = #log, 1, -1 do if log[i][1] == kind then return log[i] end end
  return nil
end
local function count(kind)
  local n = 0
  for _, e in ipairs(log) do if e[1] == kind then n = n + 1 end end
  return n
end

dofile(dir .. 'ambiencelogic.lua')
local A = ChaosAmbienceLogic

-- 1. no g_sounds: one warning, nothing breaks
g_sounds = nil
dofile(dir .. 'chaosambience.lua')
init()
tick() tick()
eq(#warnings, 1, 'no g_sounds: one warning')
eq(warnings[1] and warnings[1]:find('g_sounds', 1, true) ~= nil, true, 'the warning names g_sounds')
terminate()

-- 2. offline: nothing plays (the login screen has the music alone)
installSounds()
warnings = {}
cycles = {}
dofile(dir .. 'chaosambience.lua')
init()
tick() tick()
eq(count('play'), 0, 'offline: no ambience')
eq(debugState().silent, 'nowhere', 'offline: silent, nowhere')

-- 3. into a cave: the cave loop on channel 23, looped by the engine, at the quiet gain
online, soundscape = true, 'cave'
g_game.__handlers.onGameStart()
local p = last('play')
eq(p and p[3], A.file('cave'), 'in a cave: the cave loop')
eq(p and p[2], 23, 'on channel 23, next to the music channels 21 and 22')
eq(p and p[4], A.FIRST_FADE, 'the first loop fades in')
eq(channels[23].src.loop, true, 'the source loops in the engine')
eq(count('enqueue'), 0, 'no queue when the source loops')
eq(math.abs(channels[23].gain - A.gain(A.normalize(nil))) < 1e-9, true, 'gain from the default volume')
ticks(4)
eq(count('play'), 1, 'no restart while the biome holds')

-- 4. a step over a border is no change; held, the forest loop cross-fades on channel 24
soundscape = 'forest'
ticks(2)
soundscape = 'cave'
ticks(2)
eq(count('play'), 1, 'a short step out: still the cave')
soundscape = 'forest'
ticks(math.ceil(A.HOLD_MS / 500) + 1)
p = last('play')
eq(p and p[3], A.file('forest'), 'held: the forest loop')
eq(p and p[2], 24, 'on the other channel')
eq(p and p[4], A.CROSSFADE, 'it fades in over the cross-fade')
local faded = false
for _, e in ipairs(log) do if e[1] == 'stop' and e[2] == 23 and e[3] == A.CROSSFADE then faded = true end end
eq(faded, true, 'the cave loop fades out over the cross-fade')

-- 5. a protection zone in the forest: town
pz = true
ticks(math.ceil((A.MIN_HOLD_MS + A.HOLD_MS) / 500) + 1)
eq(last('play')[3], A.file('town'), 'protection zone in an open-air biome: town')
eq(last('play')[2], 23, 'channels take turns')
eq(debugState().current, 'town', 'debug: current town')

-- 6. open fields: the loop fades out, no file plays
pz, soundscape = false, nil
local plays = count('play')
ticks(math.ceil((A.MIN_HOLD_MS + A.HOLD_MS) / 500) + 1)
eq(count('play'), plays, 'open fields: nothing new')
eq(debugState().silent, 'nowhere', 'open fields: silent')
eq(last('stop')[3], A.CROSSFADE, 'into silence over the cross-fade')
-- back into a place: the first fade
soundscape = 'lava'
ticks(math.ceil((A.MIN_HOLD_MS + A.HOLD_MS) / 500) + 1)
eq(last('play')[3], A.file('lava'), 'lava after the open fields')
eq(last('play')[4], A.FIRST_FADE, 'from silence: the first fade')

-- 7. the volume slider moves the playing channel live; saved
setSettings({ volume = 80 })
local g = last('gain')
eq(g and math.abs(g[3] - A.gain({ enabled = true, volume = 80 })) < 1e-9, true, 'volume: the playing channel follows')
eq(store.chaosAmbience and store.chaosAmbience.volume, 80, 'volume saved')
eq(getSettings().volume, 80, 'getSettings reads it back')

-- 8. off: both channels fade out; on again: the loop starts again
plays = count('play')
local stops = count('stop')
setSettings({ enabled = false })
eq(count('stop') - stops, 2, 'off: both channels stop')
eq(last('stop')[3], A.MUTE_FADE, 'with the mute fade')
tick() tick()
eq(count('play'), plays, 'off: nothing starts')
eq(debugState().silent, 'off', 'debug: silent because off')
setSettings({ enabled = true })
eq(count('play'), plays + 1, 'on again: the loop starts')

-- 9. minimized and the client audio switch
plays = count('play')
visible = false
tick()
eq(debugState().silent, 'hidden', 'minimized: silent')
visible = true
tick()
eq(count('play'), plays + 1, 'shown again: the loop comes back')
audio = false
tick()
eq(debugState().silent, 'audio', 'client audio off: silent')
audio = true
tick()

-- 10. a source stopped behind our back starts again
plays = count('play')
local cur = debugState().channel == 1 and channels[23] or channels[24]
cur.src.playing = false
tick(2000)
eq(count('play'), plays + 1, 'a source that ended is started again')

-- 11. an old client with no source bindings: the queue repeats the loop
looping = false
g_game.__handlers.onGameEnd()
eq(debugState().playing, nil, 'game end: nothing plays')
g_game.__handlers.onGameStart()
local q = last('enqueue')
eq(q and q[3], A.file('lava'), 'no setLooping: the loop is queued on its channel')
eq(q and q[4], 0, 'the repeat has no fade')
looping = true

-- 12. a missing file: one warning, silence
files[A.file('swamp')] = false
soundscape = 'swamp'
warnings = {}
ticks(math.ceil((A.MIN_HOLD_MS + A.HOLD_MS) / 500) + 2)
eq(debugState().silent, 'file', 'a missing file: silent')
eq(#warnings, 1, 'a missing file: one warning')
tick() tick()
eq(#warnings, 1, 'still one warning')

terminate()
eq(#cycles > 0 and cycles[#cycles].dead, true, 'terminate removes the tick')

print(string.format('chaosambience_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
