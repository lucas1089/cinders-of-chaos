-- luajit ambiencelogic_test.lua && lua5.3 ambiencelogic_test.lua: the rules of the biome ambience (no client needed)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'ambiencelogic.lua')
local A = ChaosAmbienceLogic

local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- 1. settings
local s = A.normalize(nil)
eq(s.enabled, true, 'default: on')
eq(s.volume, 40, 'default: quiet')
s = A.normalize({ enabled = false, volume = '130' })
eq(s.enabled, false, 'off kept')
eq(s.volume, 100, 'volume clamped high')
eq(A.normalize({ volume = -4 }).volume, 0, 'volume clamped low')
eq(A.normalize({ volume = 0 / 0 }).volume, 40, 'NaN volume is the default')
eq(A.normalize({ volume = 12.5 }).volume, 13, 'volume rounded')

-- 2. gain: a quiet bed, never over LEVEL
eq(A.gain({ enabled = false, volume = 80 }), 0, 'off: no gain')
eq(A.gain({ enabled = true, volume = 0 }), 0, 'volume 0: no gain')
eq(math.abs(A.gain({ enabled = true, volume = 100 }) - A.LEVEL) < 1e-9, true, 'full slider: LEVEL')
eq(A.LEVEL < 1, true, 'the bed stays under the channel')
eq(A.gain({ enabled = true, volume = 60 }) > A.gain({ enabled = true, volume = 30 }), true, 'louder slider, louder bed')

-- 3. biomes and files: the server's kinds, one file each
local server = { 'crypt', 'cave', 'forest', 'swamp', 'desert', 'snow', 'lava', 'sky', 'town', 'shore', 'hell', 'void', 'plains' }
eq(#A.BIOMES, #server, 'thirteen biomes')
for i, b in ipairs(server) do
  eq(A.BIOMES[i], b, 'biome ' .. i)
  eq(A.isBiome(b), true, b .. ' known')
  eq(A.file(b), '/modules/game_chaosambience/ambience/amb_' .. b .. '.ogg', 'file of ' .. b)
end
eq(A.file('mars'), nil, 'no file for an unknown biome')
eq(A.isBiome(nil), false, 'nil is no biome')
-- the server's list (weather_core.lua W.SOUND_KINDS) is the same
local core = io.open(dir .. '../../../../server/data/scripts/chaos/weather_core.lua')
if core then
  local text = core:read('*a')
  core:close()
  local list = text:match('W%.SOUND_KINDS%s*=%s*(%b{})')
  eq(list ~= nil, true, 'weather_core.lua has W.SOUND_KINDS')
  local n = 0
  for k in (list or ''):gmatch('([a-z]+)%s*=%s*true') do
    n = n + 1
    eq(A.isBiome(k), true, 'server kind ' .. k .. ' has a loop')
  end
  eq(n, #A.BIOMES, 'as many server kinds as biomes')
end
-- the committed loops and the generator's csv agree with the table
local csv = io.open(dir .. '../../../tools/ambience_sources.csv')
if csv then
  local rows = {}
  local header = true
  for line in csv:lines() do
    if header then header = false else
      local file, biome, secs = line:match('^([^,]+),([^,]+),([^,]+),')
      rows[biome] = { file = file, secs = tonumber(secs) }
    end
  end
  csv:close()
  for _, b in ipairs(A.BIOMES) do
    local r = rows[b]
    eq(r ~= nil, true, 'csv row of ' .. b)
    if r then
      eq(r.file, 'amb_' .. b, 'csv file name of ' .. b)
      eq(r.secs >= 20 and r.secs <= 40, true, b .. ' is a 20-40 s loop')
      local f = io.open(dir .. 'ambience/amb_' .. b .. '.ogg', 'rb')
      eq(f ~= nil, true, 'loop file of ' .. b)
      if f then f:close() end
    end
  end
end

-- 4. where: the server's biome, the town in a protection zone
eq(A.wanted(nil), nil, 'no snapshot: silence')
eq(A.wanted({ online = false, server = 'cave' }), nil, 'offline: silence')
eq(A.wanted({ online = true }), nil, 'open fields: silence')
eq(A.wanted({ online = true, server = 'cave' }), 'cave', 'the server biome')
eq(A.wanted({ online = true, server = 'moon' }), nil, 'an unknown server word is ignored')
eq(A.wanted({ online = true, pz = true }), 'town', 'a protection zone with no biome: town')
eq(A.wanted({ online = true, pz = true, server = 'forest' }), 'town', 'an open-air biome in a protection zone: town')
eq(A.wanted({ online = true, pz = true, server = 'shore' }), 'town', 'a harbour town: town')
eq(A.wanted({ online = true, pz = true, server = 'crypt' }), 'crypt', 'a crypt keeps its loop in a protection zone')
eq(A.wanted({ online = true, pz = true, server = 'lava' }), 'lava', 'a lava temple keeps its loop')

-- 5. hysteresis: the first place at once, a change holds HOLD_MS, no switch inside MIN_HOLD_MS
local st = A.newState()
local b, changed = A.step(st, 'cave', 0)
eq(b, 'cave', 'first tick plays the place')
eq(changed, true, 'first tick is a change')
b, changed = A.step(st, 'cave', 500)
eq(changed, false, 'same place: no change')
b, changed = A.step(st, 'forest', 5000)
eq(b, 'cave', 'a new place does not switch at once')
eq(changed, false, 'no change yet')
b, changed = A.step(st, 'cave', 5500)
eq(b, 'cave', 'back over the border: still cave')
eq(st.pending, nil, 'the waiting change is dropped')
A.step(st, 'forest', 6000)
b, changed = A.step(st, 'forest', 6000 + A.HOLD_MS - 1)
eq(changed, false, 'just under the hold: no change')
b, changed = A.step(st, 'forest', 6000 + A.HOLD_MS)
eq(b, 'forest', 'held long enough: forest')
eq(changed, true, 'a change')
-- inside the last cross-fade no new switch, even when held
local t0 = 6000 + A.HOLD_MS
A.step(st, 'swamp', t0 + 100)
b, changed = A.step(st, 'swamp', t0 + A.MIN_HOLD_MS - 1)
eq(b, 'forest', 'no switch while the cross-fade runs')
b, changed = A.step(st, 'swamp', t0 + A.MIN_HOLD_MS)
eq(b, 'swamp', 'after the minimum hold: swamp')
-- to silence and back
local t1 = t0 + A.MIN_HOLD_MS
A.step(st, nil, t1 + 10)
b, changed = A.step(st, nil, t1 + A.MIN_HOLD_MS + A.HOLD_MS)
eq(b, nil, 'held silence: nil')
eq(changed, true, 'silence is a change')
eq(st.current, '', 'silence kept as the empty word')
local t2 = t1 + A.MIN_HOLD_MS + A.HOLD_MS
A.step(st, 'town', t2 + 10)
b = A.step(st, 'town', t2 + 10 + A.MIN_HOLD_MS + A.HOLD_MS)
eq(b, 'town', 'out of silence after the hold')
-- a fresh game takes the first place at once, even silence
st = A.newState()
b, changed = A.step(st, nil, 0)
eq(b, nil, 'first tick of silence')
eq(changed, true, 'first tick of silence is a change')
b = A.step(st, 'cave', 100)
eq(b, nil, 'a place after the first tick waits')

-- 6. silence reasons in order
local ok = { enabled = true, gain = 0.3, audio = true, visible = true, biome = 'cave', file = true }
eq(A.silentReason(ok), nil, 'all good: plays')
local function with(k, v) local t = {} for a, x in pairs(ok) do t[a] = x end t[k] = v return t end
eq(A.silentReason(with('enabled', false)), 'off', 'off')
eq(A.silentReason(with('gain', 0)), 'volume', 'volume 0')
eq(A.silentReason(with('audio', false)), 'audio', 'client audio off')
eq(A.silentReason(with('visible', false)), 'hidden', 'window hidden')
eq(A.silentReason(with('biome', nil)), 'nowhere', 'no biome')
eq(A.silentReason(with('file', false)), 'file', 'file missing')

-- 7. timings: a cross-fade is shorter than the hold before the next switch
eq(A.CROSSFADE * 1000 <= A.MIN_HOLD_MS, true, 'the cross-fade ends before a new switch')
eq(A.TICK_MS <= A.HOLD_MS, true, 'ticks are finer than the hold')

print(string.format('ambiencelogic_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
