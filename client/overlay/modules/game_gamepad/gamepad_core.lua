-- Pure rules of the game controller (O1118; no client API), tested by gamepad_core_test.lua: the stick's direction, which
-- buttons went down and up, what each button does alone and with LT held, the target in the direction of the right stick, the
-- saved settings.
GamepadCore = {}
local C = GamepadCore
C.NODE = 'chaos_gamepad'
C.TICK_MS = 16
C.LOOK_MS = 1000         -- how often a missing controller is asked for
C.ZONE_MIN, C.ZONE_MAX, C.ZONE_DEFAULT = 10, 80, 35 -- the dead zone, percent of the way
C.TRIGGER = 400          -- a trigger counts as pressed from here (of 1000), and is let go under 250
C.TRIGGER_OFF = 250

-- the engine's directions (North 0, East 1, South 2, West 3, NorthEast 4, SouthEast 5, SouthWest 6, NorthWest 7)
local SECTOR = { [0] = 1, 5, 2, 6, 3, 7, 0, 4 } -- eighths clockwise from the east

-- the buttons in the order of the settings page: key, name on the page, bit (RT is a trigger, LT only opens the second layer)
C.BUTTONS = {
  { key = 'a', name = 'A', bit = 0x1000 }, { key = 'x', name = 'X', bit = 0x4000 }, { key = 'y', name = 'Y', bit = 0x8000 },
  { key = 'b', name = 'B', bit = 0x2000 }, { key = 'rb', name = 'RB', bit = 0x0200 }, { key = 'rt', name = 'RT' },
  { key = 'lb', name = 'LB', bit = 0x0100 }, { key = 'up', name = 'D-pad up', bit = 0x0001 }, { key = 'down', name = 'D-pad down', bit = 0x0002 },
  { key = 'left', name = 'D-pad left', bit = 0x0004 }, { key = 'right', name = 'D-pad right', bit = 0x0008 },
  { key = 'l3', name = 'Left stick press', bit = 0x0040 }, { key = 'r3', name = 'Right stick press', bit = 0x0080 },
  { key = 'start', name = 'Start button', bit = 0x0010 }, { key = 'back', name = 'Back button', bit = 0x0020 },
}
-- what a button can do: key, name on the page
C.ACTIONS = { { key = 'none', name = 'Nothing' } }
for n = 1, 12 do C.ACTIONS[#C.ACTIONS + 1] = { key = 'slot' .. n, name = 'Hotbar slot %d', n = n } end
for _, a in ipairs({ { 'potion', 'Left hotbar socket' }, { 'utility', 'Right hotbar socket' }, { 'next', 'Next target' }, { 'prev', 'Previous target' },
  { 'stop', 'Stop attacking' }, { 'use', 'Use or talk' }, { 'go', 'Mark: go here' }, { 'danger', 'Mark: danger' }, { 'help', 'Mark: help' },
  { 'close', 'Close window or menu' }, { 'map', 'Map' }, { 'bag', 'Inventory' } }) do
  C.ACTIONS[#C.ACTIONS + 1] = { key = a[1], name = a[2] }
end
C.KNOWN = {}
for i, a in ipairs(C.ACTIONS) do C.KNOWN[a.key] = i end
-- the defaults: alone, and while LT is held
C.DEFAULTS = {
  base = { a = 'slot1', x = 'slot2', y = 'slot3', b = 'slot4', rb = 'slot5', rt = 'slot6', lb = 'next', up = 'use', down = 'go',
    left = 'prev', right = 'next', l3 = 'potion', r3 = 'stop', start = 'close', back = 'map' },
  lt = { a = 'slot7', x = 'slot8', y = 'slot9', b = 'slot10', rb = 'slot11', rt = 'slot12', lb = 'prev', up = 'help', down = 'danger',
    left = 'none', right = 'none', l3 = 'utility', r3 = 'stop', start = 'close', back = 'bag' },
}

-- settings from storage (any shape) -> a complete, valid table
function C.sanitize(t)
  t = type(t) == 'table' and t or {}
  local zone = tonumber(t.zone) or C.ZONE_DEFAULT
  local s = { on = not (t.on == false or t.on == 'false'), zone = math.max(C.ZONE_MIN, math.min(C.ZONE_MAX, math.floor(zone))) }
  for layer, defaults in pairs(C.DEFAULTS) do
    local from = type(t[layer]) == 'table' and t[layer] or {}
    s[layer] = {}
    for _, b in ipairs(C.BUTTONS) do s[layer][b.key] = C.KNOWN[from[b.key]] and from[b.key] or defaults[b.key] end
  end
  return s
end

-- a stick -> 0..7 or nil inside the dead zone; `last` keeps a direction until the stick is clearly in the next eighth
function C.direction(x, y, zone, last)
  local reach = zone * 10
  if last then reach = reach * 0.8 end
  if x * x + y * y < reach * reach then return nil end
  local turn = math.deg(math.atan2 and math.atan2(y, x) or math.atan(y, x)) / 45 -- eighths, clockwise (down is positive)
  local dir = SECTOR[math.floor(turn + 0.5) % 8]
  if last and last ~= dir then
    for n = 0, 7 do
      if SECTOR[n] == last then
        local off = math.abs((turn - n + 4) % 8 - 4)
        if off < 0.62 then return last end
      end
    end
  end
  return dir
end

-- raw = {buttons, lx, ly, rx, ry, lt, rt} -> the set of keys held, and is LT held; `was` the last answer
function C.held(raw, was)
  local out = {}
  for _, b in ipairs(C.BUTTONS) do
    if b.bit and math.floor(raw[1] / b.bit) % 2 == 1 then out[b.key] = true end
  end
  was = was or {}
  if raw[7] >= (was.rt and C.TRIGGER_OFF or C.TRIGGER) then out.rt = true end
  out.lt = raw[6] >= (was.lt and C.TRIGGER_OFF or C.TRIGGER) or nil
  return out
end

-- held now against the running presses {key -> action}: what starts and what ends. A button keeps the action it went down
-- with, so letting LT go first does not leave a slot pressed.
function C.edges(running, held, settings)
  local down, up = {}, {}
  for key, action in pairs(running) do
    if not held[key] then
      up[#up + 1] = action
      running[key] = nil
    end
  end
  for _, b in ipairs(C.BUTTONS) do
    if held[b.key] and running[b.key] == nil then
      running[b.key] = settings[held.lt and 'lt' or 'base'][b.key]
      down[#down + 1] = running[b.key]
    end
  end
  return down, up
end

-- the creature the right stick points at: list = {{dx, dy, ...}} tiles from the character; near the line first, then near.
-- nil when none is within 50 degrees of it
function C.pick(list, x, y)
  local len, best, bestScore = math.sqrt(x * x + y * y), nil, nil
  if len == 0 then return nil end
  for _, e in ipairs(list) do
    local d = math.sqrt(e.dx * e.dx + e.dy * e.dy)
    if d > 0 then
      local off = math.deg(math.acos(math.max(-1, math.min(1, (e.dx * x + e.dy * y) / (d * len)))))
      local score = off + d * 4
      if off <= 50 and (not bestScore or score < bestScore) then best, bestScore = e, score end
    end
  end
  return best
end
