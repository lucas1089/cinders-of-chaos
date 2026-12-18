-- Footsteps (O892; client/MANIFEST.md "Footsteps (O892)"): the rules, no engine calls (footsteplogic_test.lua).
-- Which class of ground a tile is, whether a step sounds, which file, how loud and at which pitch, and the settings.
-- chaosfootsteps.lua reads the client (the walking creatures, the ground item of their tile) and plays the file.
--
-- The class of a ground item (its client id):
--   1. the generated table footstep_grounds.lua (client/tools/gen_footstep_grounds.py): every ground of our own art by
--      its name, family and kit (art_items.csv, the packs, the sky, crypt, nature and realm kits, the ruined heaven)
--   2. the rule fallback for the stock grounds: the item's dat minimap colour (a 6 x 6 x 6 colour cube) and its ground
--      speed (F.ruleClass): water blue, lava orange, snow white, sand yellow, grass green, brown wood or dirt or mud by
--      speed, light grey marble, the rest stone
--   3. stone when nothing is known
--
-- A step: a creature moved one tile on its floor (a teleport, a floor change or a push of more tiles is no step). The
-- local player's steps play at the slider's level; other players' and creatures' quieter (OTHER_GAIN), with a distance
-- fade and at most MAX_OTHERS sounding at once. Nobody sounds while mounted or flying (wings that lift their wearer).
ChaosFootstepLogic = {}
local F = ChaosFootstepLogic

F.DIR = '/modules/game_chaosfootsteps/sounds/'
F.CLASSES = { 'stone', 'wood', 'grass', 'dirt', 'sand', 'snow', 'water', 'mud', 'metal', 'marble', 'cloud', 'lavarock' }

-- the files of each class (sounds/<name>.ogg, client/tools/gen_footstep_sfx.py, footstep_sfx_sources.csv)
F.FILES = {
  stone = { 'stone_1', 'stone_2', 'stone_3' },
  wood = { 'wood_1', 'wood_2', 'wood_3' },
  grass = { 'grass_1', 'grass_2', 'grass_3' },
  dirt = { 'dirt_1', 'dirt_2', 'dirt_3' },
  sand = { 'sand_1', 'sand_2', 'sand_3' },
  snow = { 'snow_1', 'snow_2', 'snow_3' },
  water = { 'water_1', 'water_2', 'water_3' },
  mud = { 'mud_1', 'mud_2', 'mud_3' },
  metal = { 'metal_1', 'metal_2', 'metal_3' },
  marble = { 'marble_1', 'marble_2', 'marble_3' },
  cloud = { 'cloud_1', 'cloud_2', 'cloud_3' },
  lavarock = { 'lavarock_1', 'lavarock_2', 'lavarock_3' },
}
-- the longest file of each class sounds about this long (the voice cap counts it)
F.STEP_MS = 520
-- per class a gain before the volume (O1036): the files of a class end at one level (the loudest 50 ms, column level_made of
-- footstep_sfx_sources.csv), the classes not; this evens them, so your own step sounds at about -26.5 dB at the default
-- slider (60) and the normal Effect channel: under the hits (-21) and the monster voices (-18) of game_chaossound. Water and
-- mud are the quietest recordings and stay about 1 dB under at gain 1.
F.CLASS_GAIN = { stone = 0.98, wood = 0.63, grass = 0.57, dirt = 0.70, sand = 0.97, snow = 0.55, water = 1.00, mud = 1.00,
  metal = 0.59, marble = 0.81, cloud = 0.72, lavarock = 0.97 }

F.PITCH_SPREAD = 0.06   -- a step plays at 1 +- this (a random pick each step)
F.OTHER_GAIN = 0.45     -- other players and creatures, before the distance fade
F.OTHER_DIST = 7        -- tiles: farther steps are silent
F.NEAR = 1              -- no fade up to here
F.MIN_FADE = 0.25       -- share left at OTHER_DIST
F.MAX_OTHERS = 3        -- steps of others sounding at once
F.MIN_GAP_MS = 120      -- one creature: no second step inside this (a step of a fast runner, a stutter of positions)
F.LEVEL = 1.0           -- the full slider: the whole effect channel (the class gains hold the level, O1036)

local known = {}
for _, c in ipairs(F.CLASSES) do known[c] = true end
function F.isClass(c)
  return type(c) == 'string' and known[c] == true
end

-- ---------------------------------------------------------------- settings
F.DEFAULTS = { enabled = true, volume = 60 }

function F.normalize(t)
  t = type(t) == 'table' and t or {}
  local v = tonumber(t.volume)
  if not v or v ~= v then v = F.DEFAULTS.volume end
  return { enabled = t.enabled ~= false, volume = math.max(0, math.min(100, math.floor(v + 0.5))) }
end

-- 0..1 of the slider (the same even curve as the music and the ambience), times LEVEL
function F.gain(settings)
  if not settings or not settings.enabled then return 0 end
  local v = (tonumber(settings.volume) or 0) / 100
  if v <= 0 then return 0 end
  return math.min(1, v ^ 1.5) * F.LEVEL
end

-- ---------------------------------------------------------------- the ground table
-- data: the generated table { version, classes = { stone = { id, {first, last}, ... }, ... } }; returns id -> class
function F.buildIndex(data)
  local index = {}
  if type(data) ~= 'table' or type(data.classes) ~= 'table' then return index end
  for _, cls in ipairs(F.CLASSES) do
    local list = data.classes[cls]
    if type(list) == 'table' then
      for _, e in ipairs(list) do
        if type(e) == 'number' then
          index[e] = cls
        elseif type(e) == 'table' and tonumber(e[1]) and tonumber(e[2]) and e[2] >= e[1] and e[2] - e[1] < 4096 then
          for id = e[1], e[2] do index[id] = cls end
        end
      end
    end
  end
  return index
end

-- the dat minimap colour (0..215, the 6 x 6 x 6 cube: 36 r + 6 g + b) -> r, g, b in 0..5, or nil
function F.cube(colour)
  colour = tonumber(colour)
  if not colour or colour < 0 or colour > 215 or colour ~= math.floor(colour) then return nil end
  return math.floor(colour / 36), math.floor(colour / 6) % 6, colour % 6
end

F.WATER_COLOUR = 51   -- the minimap colour of stock water
F.LAVA_COLOUR = 192   -- of stock lava
F.MUD_SPEED = 200     -- a ground this slow (dat ground speed) is a bog
F.WOOD_SPEED = 120    -- a brown ground this fast or faster is a floor of planks

-- the class of a stock ground by its dat minimap colour and ground speed; nil when the colour says nothing (0: unset)
function F.ruleClass(colour, speed)
  local r, g, b = F.cube(colour)
  if not r or colour == 0 then return nil end
  speed = tonumber(speed) or 0
  if colour == F.WATER_COLOUR then return 'water' end
  if colour == F.LAVA_COLOUR then return 'lavarock' end
  -- white and the pale ice blue: snow (a light grey 4 4 4 is a polished floor, below)
  if r == 5 and g == 5 and b == 5 then return 'snow' end
  if b >= 4 and g >= 4 and r >= 3 and b > r then return 'snow' end
  -- blue: shallow water
  if b > r and b > g and b >= 2 then return 'water' end
  -- orange and red: lava rock
  if r >= 4 and g <= 2 and b <= 1 then return 'lavarock' end
  -- yellow: sand
  if r >= 4 and g >= 3 and b <= 3 and r > b then return 'sand' end
  -- green: grass, a slow green a swamp
  if g > r and g > b then
    if speed >= F.MUD_SPEED then return 'mud' end
    return 'grass'
  end
  -- brown (red over green over blue): wood when quick underfoot, mud when slow, else dirt
  if r > g and g >= b and r - b >= 1 then
    if speed >= F.MUD_SPEED then return 'mud' end
    if speed > 0 and speed <= F.WOOD_SPEED then return 'wood' end
    return 'dirt'
  end
  -- grey: light grey a polished floor, the rest stone
  if r == g and g == b then
    if r >= 4 then return 'marble' end
    return 'stone'
  end
  return 'stone'
end

-- the class of a ground: the table first, then the rule by colour and speed, else stone. info: {colour, speed} or nil
function F.classOf(index, groundId, info)
  local id = tonumber(groundId)
  if not id then return nil end
  local c = index and index[id]
  if c then return c end
  if type(info) == 'table' then
    c = F.ruleClass(info.colour, info.speed)
    if c then return c end
  end
  return 'stone'
end

-- ---------------------------------------------------------------- steps
-- a step: one tile on the same floor
function F.isStep(from, to)
  if type(from) ~= 'table' or type(to) ~= 'table' then return false end
  if from.x == nil or to.x == nil or from.z ~= to.z then return false end
  local dx, dy = math.abs(to.x - from.x), math.abs(to.y - from.y)
  return math.max(dx, dy) == 1
end

-- the distance gain of another creature's step (0..1), or nil when too far or on another floor
function F.distanceGain(me, pos)
  if type(me) ~= 'table' or type(pos) ~= 'table' then return nil end
  if me.z ~= pos.z then return nil end
  local d = math.max(math.abs(me.x - pos.x), math.abs(me.y - pos.y))
  if d > F.OTHER_DIST then return nil end
  if d <= F.NEAR then return 1 end
  return 1 - (1 - F.MIN_FADE) * (d - F.NEAR) / (F.OTHER_DIST - F.NEAR)
end

-- outfit: { mount, wings }; lifts: the wings looks that lift their wearer (ChaosWearPieces.lifts), levitate: the Float
-- option of client_chaos_wingfit. true when the feet do not touch the ground.
function F.offGround(outfit, lifts, levitate)
  if type(outfit) ~= 'table' then return false end
  if (tonumber(outfit.mount) or 0) > 0 then return true end
  local wings = tonumber(outfit.wings) or 0
  if wings > 0 and levitate ~= false and type(lifts) == 'table' and lifts[wings] ~= nil then return true end
  return false
end

function F.newState()
  return { last = {}, active = {}, variant = {} }
end

local function pruneActive(st, now)
  local keep = {}
  for _, at in ipairs(st.active) do
    if at > now then keep[#keep + 1] = at end
  end
  st.active = keep
end

-- One walk step. step: { id, mine (the local player), from, to, me (the local player's position), class, offGround }.
-- now: ms; settings: F.normalize; rand(a, b) -> a..b (integers); volume: the client's channel gain 0..1 (default 1).
-- Returns path, gain, pitch; or nil, reason.
function F.request(st, step, now, settings, rand, volume)
  settings = settings or F.normalize(nil)
  if not settings.enabled then return nil, 'off' end
  local level = F.gain(settings) * (tonumber(volume) or 1)
  if level <= 0 then return nil, 'mute' end
  if type(step) ~= 'table' or not F.isStep(step.from, step.to) then return nil, 'nostep' end
  if step.offGround then return nil, 'air' end
  local cls = F.isClass(step.class) and step.class or nil
  if not cls then return nil, 'ground' end
  local id = tonumber(step.id) or 0
  local last = st.last[id]
  if last and now - last < F.MIN_GAP_MS then return nil, 'gap' end
  local fade = 1
  if not step.mine then
    fade = F.distanceGain(step.me, step.to)
    if not fade then return nil, 'far' end
    pruneActive(st, now)
    if #st.active >= F.MAX_OTHERS then return nil, 'voices' end
  end
  rand = rand or function(a, b) return math.random(a, b) end
  -- the variant: never the one before for this class
  local files = F.FILES[cls]
  local n = #files
  local pick = 1
  if n > 1 then
    pick = rand(1, n - 1)
    if st.variant[cls] and pick >= st.variant[cls] then pick = pick + 1 end
    if pick > n then pick = n end
  end
  st.variant[cls] = pick
  st.last[id] = now
  if not step.mine then st.active[#st.active + 1] = now + F.STEP_MS end
  -- the pitch: 1 +- PITCH_SPREAD in 1 % steps
  local spread = math.floor(F.PITCH_SPREAD * 100 + 0.5)
  local pitch = 1 + rand(-spread, spread) / 100
  local gain = (F.CLASS_GAIN[cls] or 0.8) * level * fade * (step.mine and 1 or F.OTHER_GAIN)
  return F.DIR .. files[pick] .. '.ogg', math.max(0, math.min(1, gain)), pitch
end

-- forget creatures not seen for a while (the last-step table stays small)
function F.prune(st, now)
  for id, at in pairs(st.last) do
    if now - at > 10000 then st.last[id] = nil end
  end
  pruneActive(st, now)
end

-- every file of the classes (the preload and the tests)
function F.allFiles()
  local out = {}
  for _, cls in ipairs(F.CLASSES) do
    for _, f in ipairs(F.FILES[cls]) do out[#out + 1] = F.DIR .. f .. '.ogg' end
  end
  return out
end
