-- game_visualfx map atmosphere (O895; client/MANIFEST.md "Map atmosphere (O895)", base patches 0237 and 0238): world-anchored
-- fog, light shafts, a darker colour grade, softer and fewer lights with a glow, and biome particles, by the biome of the
-- player's place. The owner approved the DARK look (2026-12-06 "pode manter essa atmosfera sombria"); this file holds the
-- numbers of the seven biome presets, the dark rule applied on top of them, the mood -> biome table, the option -> level rule
-- and the flat value lists the engine takes. No engine calls, so atmos_test.lua can run it. Every function that eases takes
-- the time (ms).
--
-- Where the numbers come from: the offline prototype of O895 (biomes.py, not in git) composited the layers over a pair 105
-- picture; its seven presets are PRESETS below, word for word, and its dark rule is DARK. The review of the prototype asked
-- four changes, kept here: sky and heaven take their own dark rule (DARK_SKY: the haze stays warm gold, no fog
-- desaturation, the ground keeps its contrast); the swamp's low fog follows the water tiles (maskMix 1, low 0.15), its ambient
-- is a little higher and its fog stays yellow-green; the hell's light glow is scaled by 0.45 (glowk) so the lava does not
-- burn the screen out; the falling snow has a shadow (the art of game_chaosweather, snow_far / snow_near).
--
-- What the engine does with the values (client/BASE.md "0237", "0238"):
--   * g_shaders.setMapAtmos(on, values): the 40 numbers of mapValues below, uploaded with the map shader chaos_map_atmos
--     (one pass over the map picture, before the light map multiplies it). The engine adds what moves each frame: the fog
--     origins from the world tile under the picture and the time (so the fog does not swim when the camera moves), the
--     sway of the shafts, the shimmer phase and the grain seed.
--   * g_map.setLightGlow(on, ambientCap, radius, gain, glow): the light map. The global light is capped at ambientCap, every
--     light's radius times radius, its colour times gain (clamped), and a glow of what is brighter than the global light is
--     screen-blended over the map after the light.
AtmosLogic = {}
local A = AtmosLogic

A.EASE_MS = 2000     -- a change of biome takes as long as the colour mood (grademood_logic.lua)
A.STEP_MS = 33       -- the timer runs at about 30 Hz and only while the values move
A.GRID = 1000        -- the values are rounded to 1/1000; the engine is called only when one moved
A.COUNT = 40         -- the length of the list g_shaders.setMapAtmos takes (chaosmapatmos.h kValues)

-- the levels of the option `atmosphere` (Options > Graphics "Atmosfera", base patch 0239): 0 = by device
A.OFF, A.LOW, A.HIGH = 1, 2, 3

-- the base grade of chaos_map_grade.frag (0126): the atmosphere shader with no biome draws exactly this, so the swap of the
-- two shaders at the end of a fade is not seen
A.BASE_GRADE = {
  satKeep = 0.88, contrast = 1.06, vignette = 0.44,
  shadow = { -0.010, 0.004, 0.020 }, highlight = { 0.024, 0.010, -0.014 },
}

local function rgb(r, g, b) return { r, g, b } end

-- the seven presets of the prototype (biomes.py PRESETS). amb: the ambient light; lrad: light radius of the prototype's
-- own falloff (only the dark factor of it reaches the engine); lg: light gain; glow; glowk: a factor on the glow; fog: colour,
-- lo / hi of the density ramp, alpha, scale (noise texels per prototype pixel; the period is 16 / scale tiles), drift dx / dy
-- (noise texels a second); rays: colour, strength, width factor; parts: particle kind; grade: shadow tint, highlight tint,
-- saturation kept, contrast, lift, vignette; shimmer: pixels of heat wobble; dkAmb / dkFogLow: the prototype's swamp fixes.
A.PRESETS = {
  crypt = { amb = 0.42, lrad = 0.70, lg = 1.15, glow = 0.30,
    fog = { col = rgb(0.42, 0.48, 0.58), lo = 0.45, hi = 0.95, alpha = 0.42, scale = 0.75, dx = 2.0, dy = 0.8 },
    parts = 'pale',
    grade = { sh = rgb(0.00, 0.01, 0.05), hi = rgb(-0.01, 0.0, 0.02), sat = 0.62, con = 1.12, lift = 0.0, vig = 0.70 },
    shimmer = 0 },
  sky = { amb = 0.92, lrad = 0.70, lg = 0.6, glow = 0.25,
    fog = { col = rgb(0.98, 0.92, 0.78), lo = 0.38, hi = 0.95, alpha = 0.40, scale = 0.40, dx = 6.0, dy = 1.5 },
    rays = { col = rgb(1.0, 0.92, 0.70), s = 0.20, w = 2.2 }, parts = 'pale',
    grade = { sh = rgb(0.05, 0.04, 0.02), hi = rgb(0.03, 0.02, -0.01), sat = 0.85, con = 0.90, lift = 0.06, vig = 0.35 },
    shimmer = 0 },
  heaven = { amb = 0.82, lrad = 0.70, lg = 0.6, glow = 0.25,
    fog = { col = rgb(0.90, 0.80, 0.58), lo = 0.40, hi = 0.95, alpha = 0.34, scale = 0.40, dx = 6.0, dy = 1.5 },
    rays = { col = rgb(1.0, 0.90, 0.65), s = 0.16, w = 2.2 }, parts = 'gold',
    grade = { sh = rgb(0.04, 0.03, 0.00), hi = rgb(0.02, 0.01, -0.03), sat = 0.90, con = 1.00, lift = 0.0, vig = 0.45 },
    shimmer = 0 },
  hell = { amb = 0.55, lrad = 0.70, lg = 0.55, glow = 0.40, glowk = 0.45,
    fog = { col = rgb(0.35, 0.10, 0.06), lo = 0.50, hi = 0.95, alpha = 0.30, scale = 0.55, dx = 1.5, dy = -3.0 },
    parts = 'embers',
    grade = { sh = rgb(0.05, -0.01, -0.02), hi = rgb(0.05, 0.01, -0.04), sat = 0.92, con = 1.14, lift = 0.0, vig = 0.55 },
    shimmer = 1.6 },
  swamp = { amb = 0.50, lrad = 0.70, lg = 1.1, glow = 0.32,
    fog = { col = rgb(0.40, 0.44, 0.18), lo = 0.36, hi = 0.90, alpha = 0.52, scale = 0.60, dx = 2.5, dy = 1.0 },
    rays = { col = rgb(0.85, 0.90, 0.55), s = 0.08, w = 1.4 }, parts = 'fireflies',
    grade = { sh = rgb(0.03, 0.02, -0.03), hi = rgb(0.01, 0.03, -0.04), sat = 0.72, con = 1.06, lift = 0.0, vig = 0.60 },
    shimmer = 0, dkAmb = 1.25, dkFogLow = 0.15 },
  snow = { amb = 0.95, lrad = 0.70, lg = 0.5, glow = 0.20,
    fog = { col = rgb(0.70, 0.80, 0.95), lo = 0.42, hi = 0.95, alpha = 0.38, scale = 0.45, dx = 8.0, dy = 2.5 },
    parts = 'snow',
    grade = { sh = rgb(0.00, 0.02, 0.06), hi = rgb(-0.01, 0.01, 0.04), sat = 0.80, con = 1.04, lift = 0.03, vig = 0.40 },
    shimmer = 0 },
  jungle = { amb = 0.52, lrad = 0.70, lg = 1.1, glow = 0.30,
    fog = { col = rgb(0.20, 0.42, 0.16), lo = 0.40, hi = 0.95, alpha = 0.50, scale = 0.55, dx = 5.0, dy = 2.2 },
    rays = { col = rgb(1.0, 0.96, 0.70), s = 0.15, w = 1.0 }, parts = 'fireflies',
    grade = { sh = rgb(0.07, -0.03, 0.08), hi = rgb(-0.03, 0.05, -0.03), sat = 1.0, con = 1.18, lift = -0.03, vig = 0.55 },
    shimmer = 0 },
}
A.BIOMES = { 'jungle', 'swamp', 'crypt', 'hell', 'sky', 'heaven', 'snow' }

-- the dark rule (owner 2026-12-06): the same factors for every biome but sky and heaven
A.DARK = {
  amb = 0.90, lrad = 0.78, lg = 1.15, glow = 0.65,
  fogAlpha = 1.15, fogAlphaMax = 0.58, fogDesat = 0.55, fogDark = 0.85, fogLow = 0.50,
  rayCount = 3, rayWidth = 0.6, rayGain = 0.55, rayCol = rgb(0.72, 0.82, 0.92),
  shadowKeep = 0.4, plum = rgb(0.045, -0.015, 0.040), highlightKeep = 0.5,
  sat = 0.78, olive = 0.35, vignetteAdd = 0.12, vignetteMax = 0.85,
  exposure = 0.97, gamma = 1.12, floor = 0.028, grain = 0.018, partsKeep = 0.40,
}
-- sky and heaven (review 2026-12-06): dark, but the haze stays warm gold and the ground keeps its contrast
A.DARK_SKY = {
  amb = 0.95, lrad = 0.85, lg = 1.10, glow = 0.80,
  fogAlpha = 1.05, fogAlphaMax = 0.50, fogDesat = 0.0, fogDark = 0.92, fogLow = 0.25,
  rayCount = 3, rayWidth = 0.7, rayGain = 0.70, rayCol = nil,   -- nil: the preset's own warm colour
  shadowKeep = 0.6, plum = rgb(0.015, 0.0, 0.012), highlightKeep = 0.8,
  sat = 0.90, olive = 0.0, vignetteAdd = 0.06, vignetteMax = 0.60,
  exposure = 0.98, gamma = 1.05, floor = 0.02, grain = 0.012, partsKeep = 0.60,
}
-- per biome changes of the dark rule (review 2026-12-06)
A.DARK_BIOME = {
  sky = { rule = 'DARK_SKY' },
  heaven = { rule = 'DARK_SKY' },
  -- the low fog follows the water tiles, not the dark ground (mud and dark grass read as water); yellow-green, not brown
  swamp = { fogDesat = 0.30, fogDark = 0.92, olive = 0.12, maskMix = 1.0 },
}

-- the levels: what Low keeps of High (phones start on Low). Low keeps the light, the grade and one fog that is lighter; no
-- shafts, no shimmer, no grain, fewer particles.
A.LOW_KEEP = { fogAlpha = 0.70, glow = 0.60 }

local function copy3(t) return { t[1], t[2], t[3] } end
local function clamp(v, lo, hi) if v < lo then return lo elseif v > hi then return hi end return v end

-- the dark preset of a biome: the prototype's numbers moved by the dark rule (biomes.py dark_of) and the review's fixes
function A.dark(biome)
  local S = A.PRESETS[biome]
  if not S then return nil end
  local over = A.DARK_BIOME[biome] or {}
  local R = A[over.rule or 'DARK']
  local function rule(key) if over[key] ~= nil then return over[key] end return R[key] end
  local D = { biome = biome }
  D.amb = clamp(S.amb * rule('amb') * (S.dkAmb or 1), 0, 1)
  D.radius = rule('lrad')                       -- the engine's own radius times this
  D.gain = S.lg * rule('lg')
  D.glow = S.glow * rule('glow') * (S.glowk or 1)
  local f = S.fog
  local g = (f.col[1] + f.col[2] + f.col[3]) / 3
  local grey = { g * 0.9, g * 1.0, g * 1.05 }   -- the grey of the fog with a slight teal
  local ds, dk = rule('fogDesat'), rule('fogDark')
  D.fogCol = {}
  for i = 1, 3 do D.fogCol[i] = (f.col[i] * (1 - ds) + grey[i] * ds) * dk end
  D.fogAlpha = math.min(rule('fogAlphaMax'), f.alpha * rule('fogAlpha'))
  D.fogLo, D.fogHi = f.lo, f.hi
  D.fogLow = S.dkFogLow or rule('fogLow')
  D.maskMix = over.maskMix or 0
  D.fogScale, D.fogDx, D.fogDy = f.scale, f.dx, f.dy
  if S.rays then
    D.rays = { col = copy3(rule('rayCol') or S.rays.col), s = S.rays.s * rule('rayGain'), w = S.rays.w * rule('rayWidth'),
               count = rule('rayCount') }
  end
  local gr = S.grade
  local plum, shk = rule('plum'), rule('shadowKeep')
  D.shadow = { gr.sh[1] * shk + plum[1], gr.sh[2] * shk + plum[2], gr.sh[3] * shk + plum[3] }
  local hk = rule('highlightKeep')
  D.highlight = { gr.hi[1] * hk, gr.hi[2] * hk, gr.hi[3] * hk }
  D.satKeep = gr.sat * rule('sat')
  D.olive = rule('olive')
  D.contrast, D.lift = gr.con, gr.lift
  D.vignette = math.min(rule('vignetteMax'), gr.vig + rule('vignetteAdd'))
  D.exposure, D.gamma, D.floor, D.grain = rule('exposure'), rule('gamma'), rule('floor'), rule('grain')
  D.shimmer = S.shimmer or 0
  D.parts = S.parts
  D.partsKeep = rule('partsKeep')
  return D
end

-- ---------------------------------------------------------------- biome of a place
-- The server names a place in its weather message (opcode 114, weather_core.lua): `s` the biome sound (O891), `m` the colour
-- mood (O234), `a` the ambient particles (O226). The first of b, s, m, a that names a biome wins. `b` is a biome name the
-- server does not send yet (heaven has no other key today); a later server can name any of the seven with it.
A.FROM_SOUND = { crypt = 'crypt', cave = 'crypt', forest = 'jungle', swamp = 'swamp', snow = 'snow', lava = 'hell', sky = 'sky' }
A.FROM_MOOD = { crypt = 'crypt', swamp = 'swamp', ice = 'snow', fire = 'hell' }
A.FROM_AMBIENT = { embers = 'hell', motes = 'jungle', dust = 'crypt' }
-- desert, town and shore (sound), desert (mood) and a place the server names not at all have no atmosphere: today's look

local function name(v) if type(v) == 'string' and #v <= 16 then return v end return nil end

function A.biomeOf(data)
  if type(data) ~= 'table' then return nil end
  local b = name(data.b)
  if b and rawget(A.PRESETS, b) then return b end
  local s = name(data.s)
  if s and rawget(A.FROM_SOUND, s) then return A.FROM_SOUND[s] end
  if s == 'desert' or s == 'town' or s == 'shore' then return nil end
  local m = name(data.m)
  if m and rawget(A.FROM_MOOD, m) then return A.FROM_MOOD[m] end
  local a = name(data.a)
  if a and rawget(A.FROM_AMBIENT, a) then return A.FROM_AMBIENT[a] end
  return nil
end

-- the biome of a set message of the server ({action = 'set', data = {...}}), or nil
function A.parseBiome(msg)
  if type(msg) ~= 'table' or msg.action ~= 'set' then return nil end
  return A.biomeOf(msg.data)
end

-- ---------------------------------------------------------------- the option
-- `atmosphere` of the settings (0 or nothing = by device): Low on a phone, High on a computer; Off is today's look
function A.levelOf(value, isMobile)
  local v = tonumber(value)
  if v == A.OFF or v == A.LOW or v == A.HIGH then return v end
  return isMobile == true and A.LOW or A.HIGH
end

-- ---------------------------------------------------------------- the values the engine takes
-- the neutral list: the atmosphere shader draws the plain grade of 0126 (gradeOn) or the picture as it is (not gradeOn)
function A.neutral(gradeOn)
  local v = {}
  for i = 1, A.COUNT do v[i] = 0 end
  local B = A.BASE_GRADE
  if gradeOn then
    v[9], v[10], v[11], v[12] = B.shadow[1], B.shadow[2], B.shadow[3], B.vignette
    v[13], v[14], v[15], v[16] = B.highlight[1], B.highlight[2], B.highlight[3], B.satKeep
    v[18] = B.contrast
  else
    v[16], v[18] = 1, 1
  end
  v[6] = 1               -- the density ramp's top (lo < hi, the shader's smoothstep needs it)
  v[20], v[21] = 1, 1     -- exposure, gamma
  return v
end

-- the 40 values of a biome at a level (High or Low), in the order of chaosmapatmos.h (0-based there):
--   1-4 fog colour, alpha | 5-8 density lo, hi, low-ground term, water mask mix | 9-12 shadow tint, vignette
--   13-16 highlight tint, saturation kept | 17-20 olive, contrast, lift, exposure | 21-24 gamma, black floor, grain, shadow
--   curve (0 linear as 0126, 1 squared) | 25-28 shaft colour, strength | 29-32 shaft width, sway, shafts (0, 3, 5), shimmer px
--   33-36 fog 1 scale (uv per tile), drift u, drift v (uv a second), fog 2 scale | 37-40 fog 2 drift u, v, shimmer speed, 0
function A.mapValues(biome, level)
  local D = A.dark(biome)
  if not D or level == A.OFF then return nil end
  local low = level == A.LOW
  local v = {}
  for i = 1, A.COUNT do v[i] = 0 end
  v[1], v[2], v[3] = D.fogCol[1], D.fogCol[2], D.fogCol[3]
  v[4] = D.fogAlpha * (low and A.LOW_KEEP.fogAlpha or 1)
  v[5], v[6], v[7], v[8] = D.fogLo, D.fogHi, D.fogLow, D.maskMix
  v[9], v[10], v[11], v[12] = D.shadow[1], D.shadow[2], D.shadow[3], D.vignette
  v[13], v[14], v[15], v[16] = D.highlight[1], D.highlight[2], D.highlight[3], D.satKeep
  v[17], v[18], v[19], v[20] = D.olive, D.contrast, D.lift, D.exposure
  v[21], v[22], v[23], v[24] = D.gamma, D.floor, low and 0 or D.grain, 1
  if D.rays and not low then
    v[25], v[26], v[27], v[28] = D.rays.col[1], D.rays.col[2], D.rays.col[3], D.rays.s
    v[29], v[30], v[31] = D.rays.w, 0.012, D.rays.count
  end
  v[32] = low and 0 or D.shimmer
  -- the fog layers in world tiles: the prototype's noise period of 512 texels at `scale` texels per pixel of a 32 px tile
  local k1 = D.fogScale / 16
  v[33], v[34], v[35] = k1, D.fogDx / 512, D.fogDy / 512
  v[36] = k1 * 0.42
  v[37], v[38] = -0.6 * D.fogDx / 512, 0.6 * D.fogDy / 512
  v[39] = (D.shimmer > 0 and not low) and (-40 / 512) or 0
  return v
end

-- the light map of a biome at a level: {ambientCap, radius, gain, glow} for g_map.setLightGlow, or nil (today's light)
function A.lightValues(biome, level)
  local D = A.dark(biome)
  if not D or level == A.OFF then return nil end
  local low = level == A.LOW
  return { ambientCap = D.amb, radius = D.radius, gain = D.gain, glow = D.glow * (low and A.LOW_KEEP.glow or 1) }
end

-- the layers of game_chaosweather's ambient particles for a biome at a level, or nil (the server's own particles stay).
-- High: the two layers of the kind and the pale motes of the dark rule; Low: the far layer of the kind only.
A.PARTICLE_KINDS = { pale = true, gold = true, embers = true, fireflies = true, snow = true }
function A.particles(biome, level)
  local D = A.dark(biome)
  if not D or level == A.OFF or not A.PARTICLE_KINDS[D.parts or ''] then return nil end
  if level == A.LOW then return { D.parts .. '_far' } end
  local out = { D.parts .. '_far', D.parts .. '_near' }
  if D.parts ~= 'pale' then out[#out + 1] = 'pale_far' end
  return out
end

-- ---------------------------------------------------------------- the fade between two places
local function round(x)
  return math.floor(x * A.GRID + 0.5) / A.GRID
end

local function smooth(t)
  if t <= 0 then return 0 end
  if t >= 1 then return 1 end
  return t * t * (3 - 2 * t)
end

-- what a biome looks like with the option at `level` and the grade option `gradeOn`: the shader values and the light values
-- (a place with no biome is the neutral list and the light of today)
function A.target(biome, level, gradeOn)
  local v = A.mapValues(biome, level)
  local light = A.lightValues(biome, level)
  if not v then v = A.neutral(gradeOn) end
  if not light then light = { ambientCap = 1, radius = 1, gain = 1, glow = 0 } end
  -- the scales and drifts do not fade: the fog of the place being entered moves the way it will move
  return { v = v, light = light, biome = (A.mapValues(biome, level) and biome) or nil }
end

function A.new(gradeOn)
  local t = A.target(nil, A.OFF, gradeOn)
  return { from = t, to = t, t0 = 0, ms = A.EASE_MS }
end

local LIGHT_KEYS = { 'ambientCap', 'radius', 'gain', 'glow' }

-- the values at this moment along a smoothstep from what was shown to the target. The fog of the target moves from the
-- start (indexes 33-40 are the target's), and a fog alpha that fades in grows from 0 so nothing jumps.
function A.values(state, now)
  local k = smooth((now - state.t0) / state.ms)
  local a, b = state.from, state.to
  local v = {}
  for i = 1, A.COUNT do
    if i >= 33 then
      v[i] = b.v[i] ~= 0 and b.v[i] or a.v[i]
    elseif i == 31 then   -- the number of shafts: the larger while their strength fades, the target's at the end
      v[i] = k >= 1 and b.v[i] or math.max(a.v[i], b.v[i])
    else
      v[i] = round(a.v[i] + (b.v[i] - a.v[i]) * k)
    end
  end
  local light = {}
  for _, key in ipairs(LIGHT_KEYS) do light[key] = round(a.light[key] + (b.light[key] - a.light[key]) * k) end
  local biome = b.biome
  if k < 1 and not biome then biome = a.biome end   -- fading out: the atmosphere shader stays to the very end
  return { v = v, light = light, biome = biome }
end

function A.settled(state, now)
  return now - state.t0 >= state.ms
end

-- the place changes (a new biome, level or grade option): the fade starts from what is on the screen now. Returns true when
-- something started; the same target again does nothing.
function A.setTarget(state, now, biome, level, gradeOn)
  local to = A.target(biome, level, gradeOn)
  if not A.differ(to, state.to) then return false end
  state.from = A.values(state, now)
  state.to = to
  state.t0, state.ms = now, A.EASE_MS
  return true
end

-- no fade (the game starts, the option changes): the target at once
function A.snap(state, now, biome, level, gradeOn)
  local to = A.target(biome, level, gradeOn)
  state.from, state.to = to, to
  state.t0, state.ms = now - A.EASE_MS, A.EASE_MS
end

-- whether two value sets differ at the engine's resolution
function A.differ(a, b)
  if not a or not b then return true end
  for i = 1, A.COUNT do
    if a.v[i] ~= b.v[i] then return true end
  end
  for _, key in ipairs(LIGHT_KEYS) do
    if a.light[key] ~= b.light[key] then return true end
  end
  return false
end

-- the shader the game map should carry: the atmosphere while a biome shows or fades, else the plain grade (option
-- screenGrade) or none. `shown` is a result of A.values.
function A.shaderFor(shown, level, gradeOn)
  if level ~= A.OFF and shown and shown.biome then return 'chaos_map_atmos' end
  return gradeOn and 'chaos_map_grade' or ''
end
