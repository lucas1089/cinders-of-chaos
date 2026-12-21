-- Cutscenes, the pure part of game_cutscenes (cutscene.lua plays it; cutscenelogic_test.lua). The server (data/scripts/
-- chaos/cutscene.lua, extended opcode 133) sends `play {id, len, skip, steps}`: a timeline of steps round the tile the
-- player stands on (dx, dy in tiles). This file reads it safely, says which steps are due, and works out the camera
-- glide, a figure's walk, the fade and the shake at a moment. No engine calls. Lua 5.1 / LuaJIT and Lua 5.3.
-- Kinds: 'bars' 'fade' 'text' 'camera' 'follow' 'actor' 'move' 'face' 'say' 'effect' 'clear' 'shake'.
CutsceneLogic = {}
local L = CutsceneLogic

L.OPCODE = 133
L.MAX_LEN = 60000
L.MAX_STEPS = 80
L.MAX_DX, L.MAX_DY = 7, 5
L.TICK_MS = 30
L.KINDS = { bars = true, fade = true, text = true, camera = true, follow = true, actor = true, move = true,
  face = true, say = true, effect = true, clear = true, shake = true }

local function int(v)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return nil end
  return math.floor(v)
end

local function clamp(v, lo, hi)
  if v < lo then return lo end
  if v > hi then return hi end
  return v
end

local function str(v, max)
  if type(v) ~= 'string' or v == '' then return nil end
  if #v > (max or 200) then v = v:sub(1, max or 200) end
  return v
end

-- the server's play message -> {id, len, skip, steps} or nil; bad steps are dropped, offsets kept in reach
function L.parse(data)
  if type(data) ~= 'table' or type(data.steps) ~= 'table' then return nil end
  local steps = {}
  for _, st in ipairs(data.steps) do
    if #steps >= L.MAX_STEPS then break end
    if type(st) == 'table' and L.KINDS[st.k] then
      local s = { k = st.k, t = clamp(int(st.t) or 0, 0, L.MAX_LEN), ms = clamp(int(st.ms) or 0, 0, L.MAX_LEN) }
      s.dx = clamp(int(st.dx) or 0, -L.MAX_DX, L.MAX_DX)
      s.dy = clamp(int(st.dy) or 0, -L.MAX_DY, L.MAX_DY)
      s.id = str(st.id, 32)
      s.text = str(st.text, 240)
      s.on = st.on == 1 or st.on == true
      s.to = (tonumber(st.to) or 0) >= 0.5 and 1 or 0
      s.dir = clamp(int(st.dir) or 2, 0, 3)
      s.fx = int(st.fx)
      s.px = clamp(int(st.px) or 3, 0, 12)
      if type(st.look) == 'table' then
        local look = {}
        for _, f in ipairs({ 'type', 'head', 'body', 'legs', 'feet', 'addons' }) do
          look[f] = clamp(int(st.look[f]) or 0, 0, 65535)
        end
        s.look = look
      end
      local good = true
      if (s.k == 'text' or s.k == 'say') and not s.text then good = false end
      if s.k == 'actor' and (not s.id or not s.look or s.look.type < 1) then good = false end
      if (s.k == 'move' or s.k == 'face' or s.k == 'say') and not s.id then good = false end
      if s.k == 'effect' and (not s.fx or s.fx < 1) then good = false end
      if good then steps[#steps + 1] = s end
    end
  end
  -- stable sort by time: the server sends them in order; a step out of place keeps its order among equals
  for i = 2, #steps do
    local s, j = steps[i], i - 1
    while j >= 1 and steps[j].t > s.t do
      steps[j + 1] = steps[j]
      j = j - 1
    end
    steps[j + 1] = s
  end
  local len = 0
  for _, s in ipairs(steps) do
    if s.t + s.ms > len then len = s.t + s.ms end
  end
  len = math.min(L.MAX_LEN, math.max(len, int(data.len) or 0))
  return { id = str(data.id, 40) or '?', len = len, skip = data.skip == 1 or data.skip == true, steps = steps }
end

-- the steps due at `now` (ms from the start) from index `cursor`; returns the list and the next cursor
function L.due(steps, cursor, now)
  local out = {}
  local i = cursor or 1
  while steps[i] and steps[i].t <= now do
    out[#out + 1] = steps[i]
    i = i + 1
  end
  return out, i
end

function L.ease(f)
  f = clamp(f, 0, 1)
  return f * f * (3 - 2 * f)
end

function L.lerp(a, b, f)
  return a + (b - a) * f
end

-- a glide {fx, fy, tx, ty, t0, ms} at `now`: the offset in tiles (whole tiles: the map camera sits on a tile)
function L.glideAt(g, now)
  if not g then return 0, 0, true end
  local f = g.ms > 0 and (now - g.t0) / g.ms or 1
  local e = L.ease(f)
  local x = L.lerp(g.fx, g.tx, e)
  local y = L.lerp(g.fy, g.ty, e)
  local function round(v) return math.floor(v + 0.5) end
  return round(x), round(y), f >= 1
end

-- the fade {from, to, t0, ms} at `now`: 0 clear .. 1 black
function L.fadeAt(fd, now)
  if not fd then return 0 end
  local f = fd.ms > 0 and clamp((now - fd.t0) / fd.ms, 0, 1) or 1
  return L.lerp(fd.from, fd.to, f)
end

-- the shake {t0, ms, px} at `now`: a pixel offset that dies down, the same for the same moment
function L.shakeAt(sh, now)
  if not sh or sh.ms <= 0 then return 0, 0 end
  local f = (now - sh.t0) / sh.ms
  if f < 0 or f >= 1 then return 0, 0 end
  local amp = sh.px * (1 - f)
  local k = math.floor((now - sh.t0) / 40)
  local sx = (k % 2 == 0) and 1 or -1
  local sy = (math.floor(k / 2) % 2 == 0) and 1 or -1
  return math.floor(amp * sx + 0.5), math.floor(amp * sy * 0.6 + 0.5)
end

-- the direction a figure faces walking from (ax, ay) to (bx, by): 0 north 1 east 2 south 3 west
function L.facing(ax, ay, bx, by, keep)
  local dx, dy = bx - ax, by - ay
  if dx == 0 and dy == 0 then return keep or 2 end
  if math.abs(dx) >= math.abs(dy) then return dx > 0 and 1 or 3 end
  return dy > 0 and 2 or 0
end

-- the tile of `origin` at the offset
function L.posAt(origin, dx, dy)
  return { x = origin.x + (dx or 0), y = origin.y + (dy or 0), z = origin.z }
end

-- the scene is over at `now`
function L.over(scene, now)
  return now >= scene.len
end

-- the client's messages
function L.skipMsg() return { action = 'skip', data = {} } end
function L.doneMsg() return { action = 'done', data = {} } end
