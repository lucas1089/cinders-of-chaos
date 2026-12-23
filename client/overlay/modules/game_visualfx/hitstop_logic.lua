-- Hit stop of game_visualfx (O872, client/MANIFEST.md "Visual effects", "Hit stop"): the timing and the size of the tiny freeze
-- on the local player's critical hits and killing blows. Pure: no engine call (hitstop_test.lua runs it with plain Lua).
--   * the hold: the struck creature is held (a white flash held for the hold, a small scale pop; on a kill the dying sprite of
--     game_killdissolve keeps its first frame) for 30-90 ms, longer for a kill than a crit and longest for an overkill;
--   * the nudge: the map picture moves a few pixels toward the target for the hold and eases back in EASE_MS;
--   * a gap between two stops, so an area spell that crits or kills twenty monsters is one stop, not twenty;
--   * the intensity slider (Options > Graphics > Effects "Hit stop strength", 0-100 in steps of 5, default 60).
-- Visual only: the game, the server and the creature's real position never wait for it.
HitStopLogic = {}
local H = HitStopLogic

H.MIN_MS = 30              -- the shortest hold
H.MAX_MS = 90              -- the longest hold
H.EASE_MS = 80             -- the nudge eases back over this many ms after the hold
H.MAX_NUDGE = 7            -- pixels of the nudge at full intensity on an overkill
H.MAX_POP = 0.12           -- the scale pop at full intensity on an overkill (12 % bigger)
H.GAP_MS = 140             -- no second stop inside this many ms
H.DEFAULT_INTENSITY = 60
H.WEIGHT = { crit = 0.6, kill = 0.85, overkill = 1.0 }

local function num(v, d)
  v = tonumber(v)
  if v == nil or v ~= v or v == math.huge or v == -math.huge then return d end
  return v
end

local function clamp(v, lo, hi)
  if v < lo then return lo end
  if v > hi then return hi end
  return v
end

-- the slider value: 0 .. 100 in steps of 5; junk is the default
function H.intensity(v)
  v = num(v, nil)
  if v == nil then return H.DEFAULT_INTENSITY end
  return clamp(math.floor(v / 5 + 0.5) * 5, 0, 100)
end

function H.weight(kind)
  return H.WEIGHT[kind] or 0
end

-- how long the creature is held (ms): MIN_MS .. MAX_MS by kind and intensity; 0 for an unknown kind
function H.holdMs(kind, intensity)
  local w = H.weight(kind)
  if w <= 0 then return 0 end
  local i = H.intensity(intensity) / 100
  return clamp(math.floor(H.MIN_MS + (H.MAX_MS - H.MIN_MS) * w * i + 0.5), H.MIN_MS, H.MAX_MS)
end

-- the nudge in pixels (0 .. MAX_NUDGE)
function H.nudgePx(kind, intensity)
  return math.floor(H.MAX_NUDGE * H.weight(kind) * H.intensity(intensity) / 100 + 0.5)
end

-- the scale pop factor (1 .. 1 + MAX_POP)
function H.popScale(kind, intensity)
  return 1 + H.MAX_POP * H.weight(kind) * H.intensity(intensity) / 100
end

-- the direction from the player to the target, each axis -1, 0 or 1 ({0, 0} when either is unknown or they share a tile)
function H.direction(from, to)
  if type(from) ~= 'table' or type(to) ~= 'table' then return 0, 0 end
  local dx, dy = num(to.x, 0) - num(from.x, 0), num(to.y, 0) - num(from.y, 0)
  local sx = dx > 0 and 1 or (dx < 0 and -1 or 0)
  local sy = dy > 0 and 1 or (dy < 0 and -1 or 0)
  return sx, sy
end

-- ---------------------------------------------------------------- the stops
function H.newState()
  return { last = -1e9, stop = nil }
end

-- start a stop of `kind` now: the plan {kind, hold, px, dx, dy, pop, at} or nil (option off, inside the gap, unknown kind).
-- A bigger moment cuts into the gap of a smaller one (the kill message comes after the critical number of the same blow).
function H.start(state, now, kind, opts)
  opts = opts or {}
  if opts.enabled == false then return nil end
  if H.weight(kind) <= 0 then return nil end
  now = num(now, 0)
  if now - state.last < H.GAP_MS and not (state.stop and H.weight(kind) > H.weight(state.stop.kind)) then
    return nil
  end
  local dx, dy = H.direction(opts.from, opts.to)
  local plan = { kind = kind, hold = H.holdMs(kind, opts.intensity), px = H.nudgePx(kind, opts.intensity), dx = dx, dy = dy,
    pop = H.popScale(kind, opts.intensity), at = now }
  state.last = now
  state.stop = plan
  return plan
end

-- the nudge `now`: x, y in pixels and done (true once eased back)
function H.offset(plan, now)
  if type(plan) ~= 'table' then return 0, 0, true end
  local t = num(now, 0) - plan.at
  if t < 0 then t = 0 end
  local f
  if t < plan.hold then
    f = 1
  elseif t < plan.hold + H.EASE_MS then
    f = 1 - (t - plan.hold) / H.EASE_MS
  else
    return 0, 0, true
  end
  local function round(v) return v >= 0 and math.floor(v + 0.5) or -math.floor(-v + 0.5) end
  return round(plan.dx * plan.px * f), round(plan.dy * plan.px * f), false
end

-- the engine's hold of one creature's picture (client base patch 0231: g_client.holdCreatureAnimation, the walk frame and
-- the idle animation stand still for ms). client = g_client or a fake. -> true when the engine holds it; false without the
-- patch (an older client): the caller keeps the Lua-only stop (held flash, scale pop)
function H.engineHold(client, creatureId, ms)
  if type(client) ~= 'table' and type(client) ~= 'userdata' then return false end
  local ok, fn = pcall(function() return client.holdCreatureAnimation end)
  if not ok or type(fn) ~= 'function' then return false end
  local id = tonumber(creatureId)
  ms = tonumber(ms)
  if not id or id <= 0 or not ms or ms <= 0 then return false end
  local okCall, held = pcall(fn, math.floor(id), math.floor(ms))
  return okCall and held == true
end

return H
