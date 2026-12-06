-- game_chaosweather, ambient particles (O226; client/MANIFEST.md "Ambient particles (O226)"): the mood of the place, which
-- layers show, the fades and the slow drift of the specks, with no engine calls so chaosambient_test.lua can run it. Time in ms.
--
-- The server (weather.lua) adds a = 'embers' | 'motes' | 'dust' to its set message in a region with a mood. The picture is
-- the same trick as the rain: seamless tiles (tools/gen_ambient_art.py) of sparse specks, one repeated-image widget per layer
-- over the game map, whose image rectangle moves by whole pixels every TICK_MS. A kind uses two layers (far, near), so the
-- cost is two widgets and two setImageRect calls per tick, and only while a mood is visible. The number of specks is the art:
-- L.ART counts them per tile.
ChaosAmbientLogic = {}
local A = ChaosAmbientLogic

A.TILE = 512                      -- the size of every tile (gen_ambient_art.py SIZE)
A.TICK_MS = 50                    -- the drift step while a mood is visible (slow specks: under 1.5 pixels a step)
A.HIDDEN_POLL_MS = 1000           -- while the window is hidden nothing is drawn; this is how often it is looked at again
A.DEFAULT_FADE_MS = 2500
A.MAX_FADE_MS = 10000
A.MIN_OPACITY = 0.01              -- below this a layer is hidden
A.IMAGES = '/modules/game_chaosweather/images/'
A.KINDS = { embers = true, motes = true, dust = true }

-- the layers, back to front. Drift: vx, vy in pixels per second; sway and swayY in pixels, period in ms (a sine on top, so the
-- specks wander instead of sliding in a line); pulse = how deep the twinkle goes (0 none), pulseMs its period; max = opacity.
A.LAYERS = {
  { name = 'embers_far',  kind = 'embers', image = 'ember_far',  vx = 5,  vy = -13, sway = 10, swayY = 3, period = 5200, phase = 0,   pulse = 0.15, pulseMs = 1700, max = 0.9 },
  { name = 'embers_near', kind = 'embers', image = 'ember_near', vx = 9,  vy = -24, sway = 16, swayY = 4, period = 3800, phase = 97,  pulse = 0.20, pulseMs = 1300, max = 1 },
  { name = 'motes_far',   kind = 'motes',  image = 'mote_far',   vx = 3,  vy = -3,  sway = 14, swayY = 9, period = 7000, phase = 41,  pulse = 0.60, pulseMs = 4700, max = 0.9 },
  { name = 'motes_near',  kind = 'motes',  image = 'mote_near',  vx = -4, vy = 2,   sway = 22, swayY = 12, period = 5600, phase = 211, pulse = 0.70, pulseMs = 3300, max = 1 },
  { name = 'dust_far',    kind = 'dust',   image = 'dust_far',   vx = 3,  vy = 2,   sway = 8,  swayY = 5, period = 9000, phase = 133, pulse = 0,    pulseMs = 1000, max = 0.8 },
  { name = 'dust_near',   kind = 'dust',   image = 'dust_near',  vx = 6,  vy = 4,   sway = 12, swayY = 7, period = 7400, phase = 301, pulse = 0,    pulseMs = 1000, max = 0.9 },
}
-- the specks in one tile of each layer (gen_ambient_art.py COUNTS; the test compares them): the cap of the effect
-- (owner 2026-11-26: 2.5x the specks of before, 12 / 5 / 9 / 4 / 16 / 6, and 1.6x their size; same tiles, same rectangles)
A.ART = { embers_far = 30, embers_near = 12, motes_far = 22, motes_near = 10, dust_far = 40, dust_near = 15 }
A.MAX_SPECKS_PER_TILE = 55        -- the most any one kind shows in a tile (its two layers together)

-- the map atmosphere's own layers (O895; game_visualfx atmos_logic.lua particles): fireflies (jungle, swamp), falling snow with
-- a dark shadow under each flake so it reads over white ground (snow), pale motes (crypt, sky, and a few in every dark biome)
-- and gold motes (heaven). The server never names these kinds (KINDS stays its three); game_visualfx hands the layer names
-- to ChaosAmbient.setAtmosLayers. Their widgets are made only when one is to be shown. The counts are the prototype's per
-- view times the dark rule's partsKeep (0.40, sky and heaven 0.60), over the about 3.7 tiles of 512 x 512 px a game window
-- covers: fireflies 70 x 0.4 = 28 (5 + 3 a tile), snow 260 x 0.4 = 104 (18 + 10), pale motes 40 (7 + 4), gold 70 x 0.6 =
-- 42 (7 + 4). gen_ambient_art.py draws them; the test compares the numbers.
A.ATMOS_LAYERS = {
  { name = 'fireflies_far',  kind = 'fireflies', image = 'firefly_far',  vx = 2,  vy = -2,  sway = 18, swayY = 12, period = 6400, phase = 57,  pulse = 0.85, pulseMs = 2300, max = 0.95 },
  { name = 'fireflies_near', kind = 'fireflies', image = 'firefly_near', vx = -3, vy = 1,   sway = 26, swayY = 16, period = 5200, phase = 173, pulse = 0.90, pulseMs = 1900, max = 1 },
  { name = 'snow_far',       kind = 'snow',      image = 'snow_far',     vx = 6,  vy = 22,  sway = 10, swayY = 2,  period = 4600, phase = 29,  pulse = 0,    pulseMs = 1000, max = 0.9 },
  { name = 'snow_near',      kind = 'snow',      image = 'snow_near',    vx = 10, vy = 38,  sway = 16, swayY = 3,  period = 3400, phase = 251, pulse = 0,    pulseMs = 1000, max = 1 },
  { name = 'pale_far',       kind = 'pale',      image = 'pale_far',     vx = 2,  vy = -4,  sway = 12, swayY = 8,  period = 8200, phase = 83,  pulse = 0.45, pulseMs = 5300, max = 0.8 },
  { name = 'pale_near',      kind = 'pale',      image = 'pale_near',    vx = -2, vy = -6,  sway = 18, swayY = 10, period = 6600, phase = 197, pulse = 0.50, pulseMs = 4100, max = 0.9 },
  { name = 'gold_far',       kind = 'gold',      image = 'gold_far',     vx = 3,  vy = -5,  sway = 12, swayY = 8,  period = 7600, phase = 113, pulse = 0.55, pulseMs = 3700, max = 0.85 },
  { name = 'gold_near',      kind = 'gold',      image = 'gold_near',    vx = -3, vy = -8,  sway = 18, swayY = 10, period = 6000, phase = 239, pulse = 0.60, pulseMs = 2900, max = 0.95 },
}
A.ATMOS_ART = { fireflies_far = 5, fireflies_near = 3, snow_far = 18, snow_near = 10, pale_far = 7, pale_near = 4,
                gold_far = 7, gold_near = 4 }
A.MAX_ATMOS_LAYERS = 3            -- atmos_logic.lua particles names at most three layers (High: kind far, near, pale far)

-- every layer, the server's first: what the fades and the drawing walk
A.ALL_LAYERS = {}
A.BY_NAME = {}
for _, layer in ipairs(A.LAYERS) do A.ALL_LAYERS[#A.ALL_LAYERS + 1] = layer end
for _, layer in ipairs(A.ATMOS_LAYERS) do A.ALL_LAYERS[#A.ALL_LAYERS + 1] = layer end
for _, layer in ipairs(A.ALL_LAYERS) do A.BY_NAME[layer.name] = layer end

-- the layer names of the atmosphere, kept to known names and at most MAX_ATMOS_LAYERS; nil for none
function A.atmosList(names)
  if type(names) ~= 'table' then return nil end
  local out, seen = {}, {}
  for _, n in ipairs(names) do
    if type(n) == 'string' and A.BY_NAME[n] and not seen[n] and #out < A.MAX_ATMOS_LAYERS then
      out[#out + 1] = n
      seen[n] = true
    end
  end
  return #out > 0 and out or nil
end

-- the option (Options > Graphics "Ambient particles", dataset.lua `ambientParticles`): on unless it is the boolean false
function A.optionOn(value)
  return value ~= false
end

-- the kind of a set message of the server ({action = 'set', data = {a = ...}}): 'embers' | 'motes' | 'dust', or nil for no mood.
-- An unknown name (a later server) and a message of another action show nothing.
function A.parseKind(msg)
  if type(msg) ~= 'table' or msg.action ~= 'set' or type(msg.data) ~= 'table' then return nil end
  local a = msg.data.a
  if type(a) == 'string' and A.KINDS[a] then return a end
  return nil
end

-- the fade of the message in ms, like the rain's
function A.parseFade(msg)
  local d = type(msg) == 'table' and type(msg.data) == 'table' and msg.data or {}
  local fade = tonumber(d.f)
  if not fade or fade ~= fade then fade = A.DEFAULT_FADE_MS end
  return math.max(0, math.min(A.MAX_FADE_MS, math.floor(fade)))
end

function A.newOpacities()
  local c = {}
  for _, layer in ipairs(A.ALL_LAYERS) do c[layer.name] = 0 end
  return c
end

-- the opacity every layer should reach: the layers of the current kind at their max, all others 0; all 0 when the option is
-- off or the window is hidden. While the map atmosphere names its layers (`atmos`, a list of A.atmosList) they show in place
-- of the server's kind, so a place never has both.
function A.targets(kind, optionOn, windowVisible, atmos)
  local t = A.newOpacities()
  if not optionOn or not windowVisible then return t end
  atmos = A.atmosList(atmos)
  if atmos then
    for _, n in ipairs(atmos) do t[n] = A.BY_NAME[n].max end
    return t
  end
  if not A.KINDS[kind or ''] then return t end
  for _, layer in ipairs(A.LAYERS) do
    if layer.kind == kind then t[layer.name] = layer.max end
  end
  return t
end

-- one step of a fade: `cur` moves toward `tgt` by dtMs / fadeMs of the full range; fadeMs 0 jumps
function A.step(cur, tgt, dtMs, fadeMs)
  if fadeMs <= 0 or dtMs >= fadeMs then return tgt end
  local delta = dtMs / fadeMs
  if cur < tgt then return math.min(tgt, cur + delta) end
  return math.max(tgt, cur - delta)
end

-- steps every layer; returns whether any is still visible
function A.stepAll(cur, tgt, dtMs, fadeMs)
  local any = false
  for _, layer in ipairs(A.ALL_LAYERS) do
    local v = A.step(cur[layer.name] or 0, tgt[layer.name] or 0, dtMs, fadeMs)
    cur[layer.name] = v
    if v > A.MIN_OPACITY then any = true end
  end
  return any
end

-- true when something is visible now or still has to fade to a target (the timer runs while it is)
function A.busy(cur, tgt)
  for _, layer in ipairs(A.ALL_LAYERS) do
    local c, t = cur[layer.name] or 0, tgt[layer.name] or 0
    if c > A.MIN_OPACITY or t > A.MIN_OPACITY then return true end
  end
  return false
end

-- where the tile starts for a layer at a time (ms since the widgets were made): whole pixels, 0 .. TILE - 1 each way. The
-- picture repeats every TILE both ways, so the wrap of each coordinate shows no jump.
function A.offset(layer, tMs)
  local s = tMs / 1000
  local w = 2 * math.pi * tMs / layer.period + layer.phase
  local x = layer.vx * s + layer.sway * math.sin(w)
  local y = layer.vy * s + layer.swayY * math.cos(w * 0.77)
  return math.floor(x + layer.phase) % A.TILE, math.floor(y + layer.phase) % A.TILE
end

-- the twinkle: 1 - pulse * (a slow wave 0..1), so a layer with pulse 0.6 dims to 0.4 of its opacity and back
function A.pulse(layer, tMs)
  if layer.pulse <= 0 then return 1 end
  local wave = 0.5 + 0.5 * math.sin(2 * math.pi * tMs / layer.pulseMs + layer.phase)
  return 1 - layer.pulse * wave
end

-- the image rectangle that fills a w x h widget for an offset (it starts a tile before the offset; the engine clips)
function A.imageRect(ox, oy, w, h)
  return { x = ox - A.TILE, y = oy - A.TILE, width = w + A.TILE, height = h + A.TILE }
end

-- the most textured rectangles one kind draws on a w x h game window (its two layers): the cap of the drawing
function A.maxQuads(w, h)
  local per = (math.ceil((w + A.TILE) / A.TILE) + 1) * (math.ceil((h + A.TILE) / A.TILE) + 1)
  return per * 2
end

-- the most specks one kind puts on a w x h window: the tiles it covers times the specks of a tile (an upper bound, the
-- specks outside the window are clipped)
function A.maxSpecks(w, h)
  local tiles = math.ceil(w / A.TILE + 1) * math.ceil(h / A.TILE + 1)
  return tiles * A.MAX_SPECKS_PER_TILE
end

-- how often the module wakes up: the drift step while it draws, the slow poll while the window is hidden
function A.paceMs(windowVisible)
  return windowVisible and A.TICK_MS or A.HIDDEN_POLL_MS
end
