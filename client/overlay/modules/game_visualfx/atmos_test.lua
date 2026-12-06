-- luajit atmos_test.lua && lua5.3 atmos_test.lua (from anywhere; CI runs it from the repo root): the map atmosphere of O895.
-- atmos_logic.lua: the presets, the dark rule and the review's fixes, mood -> biome, option -> level, the value lists against
-- the limits of chaosmapatmos.h / chaoslightatmos.h (cut from base patches 0237 / 0238), the neutral list against the plain
-- grade shader, the fade; then visualfx.lua on a mocked engine: the values reach the engine before the shader goes on, the
-- shader comes off before the values go off, Off is today's look.
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'atmos_logic.lua')
local A = AtmosLogic
local fails, checks = 0, 0
local function eq(a, b, what)
  checks = checks + 1
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end
local function near(a, b, what, eps)
  eq(math.abs(a - b) <= (eps or 1e-9), true, what .. ' (' .. tostring(a) .. ' ~ ' .. tostring(b) .. ')')
end
local function readFile(path)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end
local root = dir .. '../../../../'

-- ---------------------------------------------------------------- presets and the dark rule
eq(#A.BIOMES, 7, 'seven biomes')
for _, b in ipairs(A.BIOMES) do
  eq(type(A.PRESETS[b]), 'table', 'preset ' .. b)
  local D = A.dark(b)
  eq(D.biome, b, 'dark preset of ' .. b)
  eq(D.amb > 0 and D.amb <= 1, true, b .. ' ambient in range')
  eq(D.fogAlpha > 0 and D.fogAlpha <= 0.58, true, b .. ' fog alpha under the dark cap: ' .. D.fogAlpha)
  eq(D.fogLo < D.fogHi, true, b .. ' density ramp lo < hi')
  eq(D.vignette <= 0.85, true, b .. ' vignette capped')
  eq(D.amb < A.PRESETS[b].amb * (A.PRESETS[b].dkAmb or 1) + 1e-9, true, b .. ' darker than the prototype preset')
end
eq(A.dark('desert'), nil, 'no desert preset'); eq(A.dark(nil), nil, 'no biome')
-- the dark rule on a plain biome (jungle), number by number
local J, P = A.dark('jungle'), A.PRESETS.jungle
near(J.amb, P.amb * 0.90, 'jungle ambient x 0.90')
near(J.radius, 0.78, 'jungle light radius x 0.78')
near(J.gain, P.lg * 1.15, 'jungle light gain x 1.15')
near(J.glow, P.glow * 0.65, 'jungle glow x 0.65')
near(J.fogAlpha, math.min(0.58, P.fog.alpha * 1.15), 'jungle fog alpha x 1.15, at most 0.58')
local g = (P.fog.col[1] + P.fog.col[2] + P.fog.col[3]) / 3
near(J.fogCol[1], (P.fog.col[1] * 0.45 + g * 0.9 * 0.55) * 0.85, 'jungle fog red: desaturated 0.55, darkened 0.85')
near(J.satKeep, P.grade.sat * 0.78, 'jungle saturation x 0.78')
near(J.olive, 0.35, 'jungle olive'); near(J.gamma, 1.12, 'gamma'); near(J.floor, 0.028, 'floor'); near(J.grain, 0.018, 'grain')
near(J.shadow[1], P.grade.sh[1] * 0.4 + 0.045, 'jungle shadow tint kept 0.4 plus plum')
near(J.highlight[2], P.grade.hi[2] * 0.5, 'jungle highlight kept 0.5')
eq(J.rays.count, 3, 'three shafts'); near(J.rays.s, P.rays.s * 0.55, 'shaft gain 0.55'); near(J.rays.w, P.rays.w * 0.6, 'shaft width 0.6')
near(J.rays.col[3], 0.92, 'cold shafts in the dark rule')
near(J.vignette, math.min(0.85, P.grade.vig + 0.12), 'vignette + 0.12')
eq(J.maskMix, 0, 'jungle fog follows the dark ground, not the water')
-- review: sky and heaven take their own dark rule: warm gold haze, no fog desaturation, contrast kept
for _, b in ipairs({ 'sky', 'heaven' }) do
  local D, S = A.dark(b), A.PRESETS[b]
  for i = 1, 3 do near(D.fogCol[i], S.fog.col[i] * 0.92, b .. ' fog colour kept, only darkened ' .. i) end
  eq(D.fogCol[1] > D.fogCol[3], true, b .. ' haze stays warm')
  eq(D.rays.col[1] > D.rays.col[3], true, b .. ' shafts stay warm (the preset colour)')
  near(D.satKeep, S.grade.sat * 0.90, b .. ' saturation x 0.90')
  eq(D.olive, 0, b .. ' no olive'); eq(D.contrast, S.grade.con, b .. ' contrast of the preset')
  eq(D.vignette <= 0.60, true, b .. ' lighter vignette'); near(D.gamma, 1.05, b .. ' gamma')
  eq(D.amb > J.amb, true, b .. ' brighter than the jungle')
end
-- review: the swamp's low fog follows the water tiles; low 0.15; ambient a little higher; yellow-green, not brown
local W = A.dark('swamp')
eq(W.maskMix, 1.0, 'swamp fog by the water mask'); near(W.fogLow, 0.15, 'swamp low-ground term 0.15')
near(W.amb, A.PRESETS.swamp.amb * 0.90 * 1.25, 'swamp ambient 1.25 x the dark rule')
eq(W.fogCol[2] > W.fogCol[1] and W.fogCol[2] > W.fogCol[3], true, 'swamp fog green the largest')
eq(W.fogCol[1] > W.fogCol[3], true, 'swamp fog yellow-green (red over blue)')
eq(W.olive < J.olive, true, 'swamp less olive than the dark rule')
-- review: the hell's glow scaled by 0.45 so the lava does not burn the screen out
local H = A.dark('hell')
near(H.glow, A.PRESETS.hell.glow * 0.65 * 0.45, 'hell glow x 0.45')
eq(H.glow < J.glow, true, 'hell glows less than the jungle'); eq(H.shimmer > 0, true, 'hell shimmers')
-- review: the snow has its particles (with a shadow in the art of game_chaosweather)
eq(A.dark('snow').parts, 'snow', 'snow particles')

-- ---------------------------------------------------------------- biome of a place
eq(A.biomeOf({ s = 'forest' }), 'jungle', 'forest sound'); eq(A.biomeOf({ s = 'cave' }), 'crypt', 'cave is the crypt look')
eq(A.biomeOf({ s = 'lava' }), 'hell', 'lava'); eq(A.biomeOf({ s = 'sky' }), 'sky', 'sky'); eq(A.biomeOf({ s = 'snow' }), 'snow', 'snow')
eq(A.biomeOf({ s = 'swamp', m = 'fire' }), 'swamp', 'the sound wins over the mood')
eq(A.biomeOf({ s = 'town', m = 'fire', a = 'embers' }), nil, 'a town has no atmosphere')
eq(A.biomeOf({ s = 'desert' }), nil, 'desert none'); eq(A.biomeOf({ s = 'shore', a = 'dust' }), nil, 'shore none')
eq(A.biomeOf({ m = 'ice' }), 'snow', 'ice mood'); eq(A.biomeOf({ m = 'crypt' }), 'crypt', 'crypt mood')
eq(A.biomeOf({ m = 'desert', a = 'embers' }), 'hell', 'the particles when the mood names none')
eq(A.biomeOf({ a = 'motes' }), 'jungle', 'motes'); eq(A.biomeOf({ a = 'dust' }), 'crypt', 'dust')
eq(A.biomeOf({ b = 'heaven', s = 'forest' }), 'heaven', 'b names a biome first')
eq(A.biomeOf({ b = 'nowhere', s = 'forest' }), 'jungle', 'an unknown b falls through')
eq(A.biomeOf({ s = '__index' }), nil, 'a table key is no biome'); eq(A.biomeOf({ s = 5 }), nil, 'a number')
eq(A.biomeOf({ s = string.rep('x', 40) }), nil, 'a long name'); eq(A.biomeOf(nil), nil, 'nil'); eq(A.biomeOf('x'), nil, 'junk')
eq(A.parseBiome({ action = 'set', data = { s = 'lava' } }), 'hell', 'a set message'); eq(A.parseBiome({ action = 'hello' }), nil, 'other')

-- ---------------------------------------------------------------- option -> level
eq(A.levelOf(0, true), A.LOW, 'by device: a phone starts Low'); eq(A.levelOf(0, false), A.HIGH, 'a computer High')
eq(A.levelOf(nil, false), A.HIGH, 'missing: by device'); eq(A.levelOf('x', true), A.LOW, 'junk: by device')
eq(A.levelOf(1, false), A.OFF, 'Off'); eq(A.levelOf(2, false), A.LOW, 'Low'); eq(A.levelOf(3, true), A.HIGH, 'High on a phone')
eq(A.levelOf('3', true), A.HIGH, 'a string number'); eq(A.levelOf(7, false), A.HIGH, 'out of range: by device')

-- ---------------------------------------------------------------- the value lists against the engine's limits
local function cut(patch, file)
  local s = readFile(root .. 'client/base-patches/' .. patch)
  if not s then return nil end
  local out, on = {}, false
  for line in (s .. '\n'):gmatch('(.-)\n') do
    if line == '+++ b/' .. file then on = true
    elseif on and (line:match('^diff ') or line:match('^%-%-%- ')) then on = false
    elseif on and line:sub(1, 1) == '+' then out[#out + 1] = line:sub(2) end
  end
  return table.concat(out, '\n')
end
local hdr = cut('0237-map-atmosphere.patch', 'src/framework/graphics/chaosmapatmos.h')
eq(hdr ~= nil, true, 'chaosmapatmos.h in base patch 0237')
local LIM = {}
for lo, hi, neutral in (hdr or ''):gmatch('{(%-?[%d%.]+)f, (%-?[%d%.]+)f, (%-?[%d%.]+)f}') do
  LIM[#LIM + 1] = { tonumber(lo), tonumber(hi), tonumber(neutral) }
end
eq(#LIM, A.COUNT, 'the engine has a limit for each of the 40 values')
eq(tonumber((hdr or ''):match('kValues = (%d+)')), A.COUNT, 'kValues is A.COUNT')
local function inLimits(v, what)
  eq(#v, A.COUNT, what .. ': 40 values')
  for i = 1, A.COUNT do
    local l = LIM[i]
    if l then eq(v[i] >= l[1] - 1e-9 and v[i] <= l[2] + 1e-9, true, what .. ' value ' .. i .. ' = ' .. tostring(v[i]) .. ' in ' .. l[1] .. '..' .. l[2]) end
  end
  eq(v[5] < v[6], true, what .. ': lo < hi')
end
for _, b in ipairs(A.BIOMES) do
  local hi, lo = A.mapValues(b, A.HIGH), A.mapValues(b, A.LOW)
  inLimits(hi, b .. ' High'); inLimits(lo, b .. ' Low')
  eq(lo[4] < hi[4], true, b .. ' Low fog lighter'); eq(lo[23], 0, b .. ' Low no grain'); eq(lo[28], 0, b .. ' Low no shafts')
  eq(lo[32], 0, b .. ' Low no shimmer'); eq(hi[24], 1, b .. ' squared shadow curve')
  eq(A.mapValues(b, A.OFF), nil, b .. ' Off: no values')
  eq(hi[33] > 0 and hi[36] > 0 and hi[36] < hi[33], true, b .. ' two fog layers, the second larger')
  local l1, l2 = A.lightValues(b, A.HIGH), A.lightValues(b, A.LOW)
  eq(l1.ambientCap >= 0.2 and l1.ambientCap <= 1 and l1.radius >= 0.5 and l1.radius <= 1.5, true, b .. ' light in the 0238 range')
  eq(l1.gain >= 0.3 and l1.gain <= 2 and l1.glow >= 0 and l1.glow <= 1, true, b .. ' gain and glow in range')
  eq(l2.glow < l1.glow and l2.ambientCap == l1.ambientCap, true, b .. ' Low: less glow, same ambient')
  eq(A.lightValues(b, A.OFF), nil, b .. ' Off: no light change')
end
eq(A.mapValues('jungle', A.HIGH)[31], 3, 'jungle High: three shafts'); eq(A.mapValues('crypt', A.HIGH)[31], 0, 'crypt: no shafts')
eq(A.mapValues('hell', A.HIGH)[32] > 0 and A.mapValues('hell', A.HIGH)[39] ~= 0, true, 'hell High shimmers')
eq(A.mapValues('swamp', A.HIGH)[8], 1.0, 'swamp mask mix in the list'); near(A.mapValues('swamp', A.HIGH)[7], 0.15, 'swamp low term')
eq(A.mapValues(nil, A.HIGH), nil, 'no biome: no list')
local lhdr = cut('0238-light-glow.patch', 'src/client/chaoslightatmos.h')
eq(lhdr ~= nil and lhdr:find('clampf(ambientCap, 0.2f, 1.f)', 1, true) ~= nil, true, 'the light ranges of 0238 as tested here')

-- ---------------------------------------------------------------- neutral equals the plain grade
local gradeFrag = readFile(dir .. '../../data/shaders/chaos_map_grade.frag') or ''
local B = A.BASE_GRADE
eq(gradeFrag:find(string.format('%.2f', B.satKeep), 1, true) ~= nil, true, 'grade shader saturation ' .. B.satKeep)
eq(gradeFrag:find(string.format('%.2f', B.contrast), 1, true) ~= nil, true, 'grade shader contrast ' .. B.contrast)
eq(gradeFrag:find(string.format('%.2f', B.vignette), 1, true) ~= nil, true, 'grade shader vignette ' .. B.vignette)
local n1, n0 = A.neutral(true), A.neutral(false)
inLimits(n1, 'neutral grade'); inLimits(n0, 'neutral none')
eq(n1[4], 0, 'neutral: no fog'); eq(n1[28], 0, 'no shafts'); eq(n1[23], 0, 'no grain'); eq(n1[32], 0, 'no shimmer')
eq(n1[16], B.satKeep, 'neutral grade: saturation of the grade'); eq(n1[18], B.contrast, 'contrast'); eq(n1[12], B.vignette, 'vignette')
eq(n1[20], 1, 'exposure 1'); eq(n1[21], 1, 'gamma 1'); eq(n1[22], 0, 'no floor'); eq(n1[24], 0, 'linear shadow tint as the grade')
eq(n0[16], 1, 'neutral none: the picture'); eq(n0[18], 1, 'contrast 1'); eq(n0[12], 0, 'no vignette')
local atmosFrag = readFile(dir .. '../../data/shaders/chaos_map_atmos.frag') or ''
eq(atmosFrag:find('smoothstep(0.50, 1.28, r)', 1, true) ~= nil and gradeFrag:find('smoothstep(0.50, 1.28, r)', 1, true) ~= nil, true,
   'both shaders draw the same vignette')

-- ---------------------------------------------------------------- particles
eq(table.concat(A.particles('jungle', A.HIGH), ','), 'fireflies_far,fireflies_near,pale_far', 'jungle High particles')
eq(table.concat(A.particles('jungle', A.LOW), ','), 'fireflies_far', 'Low: one layer')
eq(table.concat(A.particles('crypt', A.HIGH), ','), 'pale_far,pale_near', 'crypt: pale motes once')
eq(table.concat(A.particles('heaven', A.HIGH), ','), 'gold_far,gold_near,pale_far', 'heaven: gold')
eq(table.concat(A.particles('hell', A.HIGH), ','), 'embers_far,embers_near,pale_far', 'hell: embers')
eq(table.concat(A.particles('snow', A.HIGH), ','), 'snow_far,snow_near,pale_far', 'snow')
eq(A.particles('jungle', A.OFF), nil, 'Off: the server particles'); eq(A.particles(nil, A.HIGH), nil, 'no biome')

-- ---------------------------------------------------------------- the fade
local st = A.new(true)
local v0 = A.values(st, 0)
eq(v0.biome, nil, 'starts with no biome'); eq(A.differ(v0, { v = n1, light = { ambientCap = 1, radius = 1, gain = 1, glow = 0 } }), false, 'neutral at start')
eq(A.shaderFor(v0, A.HIGH, true), 'chaos_map_grade', 'no biome: the grade'); eq(A.shaderFor(v0, A.HIGH, false), '', 'or none')
eq(A.setTarget(st, 1000, 'jungle', A.HIGH, true), true, 'a biome starts a fade')
eq(A.setTarget(st, 1100, 'jungle', A.HIGH, true), false, 'the same target again does nothing')
local mid = A.values(st, 2000)
eq(mid.biome, 'jungle', 'fading in: the biome shows'); eq(A.shaderFor(mid, A.HIGH, true), 'chaos_map_atmos', 'the atmosphere shader')
local jv = A.mapValues('jungle', A.HIGH)
eq(mid.v[4] > 0 and mid.v[4] < jv[4], true, 'the fog alpha grows from 0'); eq(mid.v[33], jv[33], 'the fog scale is the target from the start')
eq(A.settled(st, 2999), false, 'not settled'); eq(A.settled(st, 3000), true, 'settled after EASE_MS')
local fin = A.values(st, 3000)
for i = 1, 32 do near(fin.v[i], math.floor(jv[i] * A.GRID + 0.5) / A.GRID, 'reaches the target ' .. i) end
-- out again: the biome shows until the very end, then the grade, with the neutral numbers
A.setTarget(st, 4000, nil, A.HIGH, true)
eq(A.values(st, 5999).biome, 'jungle', 'fading out: still the atmosphere shader')
local out = A.values(st, 6000)
eq(out.biome, nil, 'faded out'); eq(A.shaderFor(out, A.HIGH, true), 'chaos_map_grade', 'back to the grade')
for i = 1, 32 do near(out.v[i], n1[i], 'faded out to the neutral ' .. i) end
eq(out.light.ambientCap, 1, 'light back to today'); eq(out.light.glow, 0, 'no glow')
-- shafts: the count stays while their strength fades, the target's at the end
A.snap(st, 7000, 'jungle', A.HIGH, true); A.setTarget(st, 7000, 'crypt', A.HIGH, true)
eq(A.values(st, 8000).v[31], 3, 'shafts kept while they fade'); eq(A.values(st, 9000).v[31], 0, 'none at the end')
-- Off: no biome shows, today's look
A.snap(st, 10000, 'jungle', A.OFF, true)
eq(A.values(st, 10000).biome, nil, 'Off: no biome'); eq(A.shaderFor(A.values(st, 10000), A.OFF, true), 'chaos_map_grade', 'Off: the grade')

-- ---------------------------------------------------------------- visualfx.lua on a mocked engine
dofile(dir .. 'visualfx_logic.lua')
dofile(dir .. 'hitstop_logic.lua')
dofile(dir .. 'scenefade_logic.lua')
dofile(dir .. 'grademood_logic.lua')
local clock, events, nextId, log = 0, {}, 0, {}
local options = { screenGrade = true, atmosphere = 0 }
local mobile = false
local panelShader = ''
local layersSent = 'unset'
g_clock = { millis = function() return clock end }
g_logger = { warning = function() end, info = function() end }
g_app = { isMobile = function() return mobile end }
g_game = setmetatable({}, { __index = function() return function() return nil end end })
function cycleEvent(fn, ms) nextId = nextId + 1; events[nextId] = { fn = fn, ms = ms }; return nextId end
function scheduleEvent(fn, ms) return cycleEvent(fn, ms) end
function removeEvent(id) if id then events[id] = nil end end
local panel = { getShader = function() return panelShader end,
                setShader = function(_, s) panelShader = s; log[#log + 1] = 'shader ' .. s end }
g_shaders = {
  createShader = function() end, addTexture = function(name, file) log[#log + 1] = 'texture ' .. name .. ' ' .. file end,
  setMapGrade = function() end,
  setMapAtmos = function(on, v) log[#log + 1] = 'atmos ' .. tostring(on); g_shaders.last = v end,
}
g_map = { setLightGlow = function(on, cap) log[#log + 1] = 'light ' .. tostring(on) .. ' ' .. string.format('%g', cap) end }
local liquids = 0
Item = { addLiquidId = function() liquids = liquids + 1 end, clearLiquidIds = function() end }
modules = {
  client_settings = { getOption = function(name) return options[name] end },
  game_interface = { getMapPanel = function() return panel end },
  game_chaosweather = { setAtmosLayers = function(list) layersSent = list and table.concat(list, ',') or 'none' end },
}
dofile(dir .. 'visualfx.lua')
onOption('screenGrade', true)   -- as at a game start (reapply -> applyGrade): the state made with no biome
local function run(ms)
  for _ = 1, math.floor(ms / 33) do
    clock = clock + 33
    for id, e in pairs(events) do if events[id] and e.ms == 33 then e.fn() end end
  end
end
local function index(what)   -- the first time it was logged
  for i = 1, #log do if log[i] == what then return i end end
  return 0
end
setAtmosData({ s = 'forest' })
run(100)
eq(panelShader, 'chaos_map_atmos', 'a biome puts the atmosphere shader on the map')
eq(index('atmos true') > 0 and index('atmos true') < index('shader chaos_map_atmos'), true, 'the values reach the engine before the shader')
eq(index('texture chaos_map_atmos /images/chaos_fog_noise') > 0, true, 'the fog noise added to the shader')
eq(layersSent, 'fireflies_far,fireflies_near,pale_far', 'the biome particles named to game_chaosweather')
eq(liquids > 0, true, 'the liquid table sent for the water mask')
eq(atmosState().running, true, 'the fade timer runs')
run(2100)
eq(atmosState().running, false, 'the timer stops once settled')
local sentCount = #log
run(1000)
eq(#log, sentCount, 'settled: nothing sent per frame')
eq(g_shaders.last[1], A.mapValues('jungle', A.HIGH)[1] and math.floor(A.mapValues('jungle', A.HIGH)[1] * 1000 + 0.5) / 1000, 'jungle values sent')
-- a town: back to the grade; the shader off before the values go off
log = {}
setAtmosData({ s = 'town' })
run(2200)
eq(panelShader, 'chaos_map_grade', 'no biome: the plain grade again')
eq(index('shader chaos_map_grade') > 0 and index('shader chaos_map_grade') < index('atmos false'), true, 'the shader off before the values')
eq(layersSent, 'none', 'the server particles back')
-- the option Off: today's look at once, even in a biome
setAtmosData({ s = 'lava' }); run(2200)
eq(panelShader, 'chaos_map_atmos', 'hell shows')
log = {}
onOption('atmosphere', 1)
eq(panelShader, 'chaos_map_grade', 'Off: the grade at once')
eq(index('atmos false') > 0 and index('light false 1') > 0, true, 'Off: the atmosphere and the light off')
eq(layersSent, 'none', 'Off: the server particles')
-- Low on a phone by device
onOption('atmosphere', 0); mobile = true; onOption('atmosphere', 0)
eq(atmosState().level, A.LOW, 'a phone: Low'); eq(layersSent, 'embers_far', 'Low: one particle layer')
mobile = false
-- the grade off and no biome: no shader at all
onOption('screenGrade', false); options.screenGrade = false
setAtmosData({ s = 'town' }); run(2200)
eq(panelShader, '', 'no grade, no biome: no shader')
-- another map shader (the base's heat haze) is left alone
panelShader = 'heat_haze'
setAtmosData({ s = 'forest' }); run(2200)
eq(panelShader, 'heat_haze', 'another map shader kept')
panelShader = ''
-- a client without base patch 0237: never the atmosphere shader (it would draw black without its values)
local saved = g_shaders.setMapAtmos
g_shaders.setMapAtmos = nil
onOption('atmosphere', 3)
setAtmosData({ s = 'snow' }); run(2200)
eq(panelShader ~= 'chaos_map_atmos', true, 'no engine call: no atmosphere shader')
g_shaders.setMapAtmos = saved
-- terminate: the shader off first, then the values
panelShader = ''
onOption('atmosphere', 3); setAtmosData({ s = 'snow' }); run(2200)
eq(panelShader, 'chaos_map_atmos', 'snow shows')
handlers = handlers or {}
log = {}
connect, disconnect = function() end, function() end
terminate()
eq(panelShader, '', 'terminate: the shader off')
eq(index('shader ') > 0 and index('shader ') < index('atmos false'), true, 'terminate: the shader off before the values')
eq(layersSent, 'none', 'terminate: the particles off')

-- ---------------------------------------------------------------- the files
local otmod = readFile(dir .. 'game_visualfx.otmod') or ''
eq(otmod:find('grademood_logic, atmos_logic,', 1, true) ~= nil, true, 'atmos_logic is a script of the module, before visualfx')
local weather = readFile(dir .. '../game_chaosweather/chaosweather.lua') or ''
eq(weather:find('vfx.setAtmosData', 1, true) ~= nil, true, 'game_chaosweather hands the message to setAtmosData')
local vert = readFile(dir .. '../../data/shaders/chaos_map_vertex.frag') or ''
eq(vert:find('u_MapOrigin', 1, true) ~= nil and vert:find('v_Fog1', 1, true) ~= nil, true, 'the vertex stage has the world-anchored fog')
eq(atmosFrag:find('for%s*%(') == nil and atmosFrag:find('dFdx', 1, true) == nil, true, 'GL ES 2: no loops, no derivatives')
local varyings = 0
for _ in atmosFrag:gmatch('\nvarying ') do varyings = varyings + 1 end
eq(varyings <= 8, true, 'GL ES 2: at most 8 varyings (' .. varyings .. ')')
local samplers = 0
for _ in atmosFrag:gmatch('uniform sampler2D') do samplers = samplers + 1 end
eq(samplers, 3, 'three samplers: the map, the noise, the water mask')

if fails > 0 then
  print(string.format('atmos: %d of %d checks failed', fails, checks))
  os.exit(1)
end
print(string.format('atmos: all %d checks passed', checks))
