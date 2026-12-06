-- luajit footsteplogic_test.lua && lua5.3 footsteplogic_test.lua: the rules of the footsteps (no client needed)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'footsteplogic.lua')
dofile(dir .. 'footstep_grounds.lua')
local F = ChaosFootstepLogic

local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- 1. settings and gain
local s = F.normalize(nil)
eq(s.enabled, true, 'default: on')
eq(s.volume, 60, 'default volume')
eq(F.normalize({ volume = 140 }).volume, 100, 'volume clamped high')
eq(F.normalize({ volume = -3 }).volume, 0, 'volume clamped low')
eq(F.normalize({ volume = 0 / 0 }).volume, 60, 'NaN volume is the default')
eq(F.normalize({ enabled = false }).enabled, false, 'off kept')
eq(F.gain({ enabled = false, volume = 80 }), 0, 'off: no gain')
eq(F.gain({ enabled = true, volume = 0 }), 0, 'volume 0: no gain')
eq(math.abs(F.gain({ enabled = true, volume = 100 }) - F.LEVEL) < 1e-9, true, 'full slider: LEVEL')
eq(F.gain({ enabled = true, volume = 70 }) > F.gain({ enabled = true, volume = 30 }), true, 'louder slider, louder steps')

-- 2. classes and files: every class has 2-3 files, the paths are under the module
eq(#F.CLASSES, 12, 'twelve classes')
for _, c in ipairs(F.CLASSES) do
  eq(F.isClass(c), true, c .. ' known')
  local n = #F.FILES[c]
  eq(n >= 2 and n <= 3, true, c .. ' has 2-3 variants')
  eq(F.CLASS_GAIN[c] ~= nil, true, c .. ' has a gain')
end
eq(F.isClass('lava'), false, 'lava is lavarock')
eq(#F.allFiles(), 36, 'every file listed')
eq(F.allFiles()[1], '/modules/game_chaosfootsteps/sounds/stone_1.ogg', 'path of the first file')
-- the committed sounds and the csv agree with the table
local csv = io.open(dir .. '../../../tools/footstep_sfx_sources.csv')
if csv then
  local names, header = {}, true
  for line in csv:lines() do
    if header then header = false else names[line:match('^([^,]+)')] = true end
  end
  csv:close()
  for _, c in ipairs(F.CLASSES) do
    for _, f in ipairs(F.FILES[c]) do eq(names[f], true, f .. ' has a csv row') end
  end
end

-- 3. the generated table
local index = F.buildIndex(ChaosFootstepGrounds)
local n = 0
for _ in pairs(index) do n = n + 1 end
eq(n, ChaosFootstepGrounds.count, 'the index holds every id of the table')
eq(n > 500, true, 'hundreds of our grounds')
for _, c in ipairs(F.CLASSES) do
  local list = ChaosFootstepGrounds.classes[c]
  eq(type(list), 'table', c .. ' has a list')
end
-- known grounds of our art (server/data/items/art_items.csv, ruined_heaven.csv, library_realms.csv)
eq(index[33300], 'grass', 'thick lush grass')
eq(index[33378], 'stone', 'flagstone floor')
eq(index[33391], 'marble', 'jade tile floor')
eq(index[45264], 'marble', 'ruined heaven cracked sky marble')
eq(index[45394], 'cloud', 'heaven realm cloud stone')
eq(index[45441], 'metal', 'hell realm forge grate')
eq(index[45421], 'lavarock', 'hell realm lava')
eq(F.buildIndex(nil)[33300], nil, 'no table: empty index')
eq(F.buildIndex({ classes = { grass = { { 10, 12 }, 20 } } })[11], 'grass', 'a range')
eq(F.buildIndex({ classes = { grass = { { 12, 10 } } } })[11], nil, 'a reversed range is skipped')
eq(F.buildIndex({ classes = { lava = { 5 } } })[5], nil, 'an unknown class is skipped')

-- 4. the rule fallback by minimap colour and speed
eq(F.cube(215) ~= nil, true, 'white is a cube colour')
eq(F.cube(216), nil, 'out of the cube')
eq(F.ruleClass(51, 100), 'water', 'stock water colour')
eq(F.ruleClass(192, 100), 'lavarock', 'stock lava colour')
eq(F.ruleClass(215, 150), 'snow', 'white: snow')
eq(F.ruleClass(179, 150), 'snow', 'pale ice blue: snow')
eq(F.ruleClass(24, 150), 'grass', 'green: grass')
eq(F.ruleClass(12, 250), 'mud', 'slow green: swamp')
eq(F.ruleClass(207, 150), 'sand', 'sand yellow')
eq(F.ruleClass(121, 100), 'wood', 'quick brown: wood')
eq(F.ruleClass(121, 150), 'dirt', 'brown: dirt')
eq(F.ruleClass(121, 260), 'mud', 'slow brown: mud')
eq(F.ruleClass(86, 100), 'stone', 'grey: stone')
eq(F.ruleClass(172, 100), 'marble', 'light grey: marble')
eq(F.ruleClass(0, 100), nil, 'unset colour says nothing')
eq(F.classOf(index, 33300, { colour = 215 }), 'grass', 'the table wins over the rule')
eq(F.classOf(index, 101, { colour = 24, speed = 150 }), 'grass', 'stock: the rule')
eq(F.classOf(index, 101, nil), 'stone', 'nothing known: stone')
eq(F.classOf(index, nil), nil, 'no id: no class')

-- 5. steps, distance and off the ground
eq(F.isStep({ x = 1, y = 1, z = 7 }, { x = 2, y = 2, z = 7 }), true, 'a diagonal step')
eq(F.isStep({ x = 1, y = 1, z = 7 }, { x = 3, y = 1, z = 7 }), false, 'two tiles: a push or teleport')
eq(F.isStep({ x = 1, y = 1, z = 7 }, { x = 1, y = 2, z = 6 }), false, 'a floor change')
eq(F.isStep({ x = 1, y = 1, z = 7 }, { x = 1, y = 1, z = 7 }), false, 'no move')
eq(F.distanceGain({ x = 0, y = 0, z = 7 }, { x = 1, y = 0, z = 7 }), 1, 'adjacent: full')
eq(math.abs(F.distanceGain({ x = 0, y = 0, z = 7 }, { x = 7, y = 0, z = 7 }) - F.MIN_FADE) < 1e-9, true, 'edge: MIN_FADE')
eq(F.distanceGain({ x = 0, y = 0, z = 7 }, { x = 8, y = 0, z = 7 }), nil, 'too far')
eq(F.distanceGain({ x = 0, y = 0, z = 7 }, { x = 1, y = 0, z = 6 }), nil, 'another floor')
local lifts = { [3600] = '0 -2' }
eq(F.offGround({ mount = 5 }, lifts, true), true, 'mounted')
eq(F.offGround({ wings = 3600 }, lifts, true), true, 'lifting wings: flying')
eq(F.offGround({ wings = 3600 }, lifts, false), false, 'Float off: on the ground')
eq(F.offGround({ wings = 1200 }, lifts, true), false, 'wings that do not lift')
eq(F.offGround({}, lifts, true), false, 'plain outfit')

-- 6. the request
local rolls = {}
local function rand(a, b)
  local v = table.remove(rolls, 1)
  if v == nil then return a end
  return math.max(a, math.min(b, v))
end
local st = F.newState()
local me = { x = 100, y = 100, z = 7 }
local function step(t)
  t.from = t.from or { x = 100, y = 100, z = 7 }
  t.to = t.to or { x = 101, y = 100, z = 7 }
  t.me = t.me or me
  t.class = t.class or 'grass'
  return t
end
rolls = { 2, 6 }
local path, gain, pitch = F.request(st, step({ id = 1, mine = true }), 1000, s, rand, 1)
eq(path, '/modules/game_chaosfootsteps/sounds/grass_2.ogg', 'my step: the picked variant')
eq(math.abs(pitch - 1.06) < 1e-9, true, 'pitch at the top of the spread')
eq(math.abs(gain - F.CLASS_GAIN.grass * F.gain(s)) < 1e-9, true, 'my step at the class gain x the slider')
local p2, why = F.request(st, step({ id = 1, mine = true }), 1050, s, rand, 1)
eq(p2, nil, 'a second step inside the gap')
eq(why, 'gap', 'gap reason')
rolls = { 2, 0 }
path = F.request(st, step({ id = 1, mine = true }), 1300, s, rand, 1)
eq(path, '/modules/game_chaosfootsteps/sounds/grass_3.ogg', 'never the variant before')
eq(select(2, F.request(st, step({ id = 1, mine = true, offGround = true }), 2000, s, rand, 1)), 'air', 'mounted or flying: silent')
eq(select(2, F.request(st, step({ id = 1, mine = true, to = { x = 103, y = 100, z = 7 } }), 2000, s, rand, 1)), 'nostep', 'a teleport is no step')
eq(select(2, F.request(st, step({ id = 1, mine = true, class = 'void' }), 2000, s, rand, 1)), 'ground', 'unknown class')
eq(select(2, F.request(st, step({ id = 1, mine = true }), 2000, { enabled = false, volume = 60 }, rand, 1)), 'off', 'switched off')
eq(select(2, F.request(st, step({ id = 1, mine = true }), 2000, s, rand, 0)), 'mute', 'client channel muted')
-- others: quieter, faded, capped
local g0
path, g0 = F.request(st, step({ id = 10, from = { x = 104, y = 100, z = 7 }, to = { x = 105, y = 100, z = 7 } }), 3000, s, rand, 1)
eq(path ~= nil, true, 'another creature 5 tiles away sounds')
eq(g0 < F.CLASS_GAIN.grass * F.gain(s) * F.OTHER_GAIN, true, 'quieter and faded')
F.request(st, step({ id = 11 }), 3000, s, rand, 1)
F.request(st, step({ id = 12 }), 3000, s, rand, 1)
eq(select(2, F.request(st, step({ id = 13 }), 3000, s, rand, 1)), 'voices', 'the fourth other is capped')
eq(F.request(st, step({ id = 1, mine = true }), 3000, s, rand, 1) ~= nil, true, 'my own step is never capped')
eq(F.request(st, step({ id = 13 }), 3000 + F.STEP_MS + 1, s, rand, 1) ~= nil, true, 'a voice frees when its step ends')
eq(select(2, F.request(st, step({ id = 14, from = { x = 108, y = 100, z = 7 }, to = { x = 109, y = 100, z = 7 } }), 5000, s, rand, 1)), 'far', 'too far away')
-- prune
F.prune(st, 100000)
eq(next(st.last), nil, 'old creatures forgotten')

print(string.format('footsteplogic_test: %d checks, %d failed', checks, fails))
if fails > 0 then os.exit(1) end
