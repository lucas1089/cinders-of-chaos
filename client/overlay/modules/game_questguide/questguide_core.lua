-- QuestGuideCore: the pure rules of the quest guide wisp (O890; engine questguide.lua; test questguide_core_test.lua;
-- client/MANIFEST.md "game_questguide"). No engine calls.
--
-- The wisp: a small ember spirit drawn by client/tools/gen_questguide_art.py (8 phases of 100 ms, light from the top left,
-- alpha 0 / 144 / 255). It floats beside the character, one tile ahead on the way to the target:
--   * the target: the server's (main quest step or the first quest goal, opcode 123), or a map marker the player picked
--     (game_mapmarkers: Ctrl+click on the minimap), which wins until it is reached or cleared;
--   * the way: the client's own path search on the map it knows (g_map.findPath); the wisp sits LEAD tiles along it;
--   * no path (the target is off the known map or on another floor): the wisp floats STRAIGHT tiles toward the target;
--   * the target out of view: an arrow beside the character (NEAR tiles from it, not on the edge of the screen: a player asked
--     for it near the character, owner 2026-12-24, O1123) points at it with the distance, plus an up / down mark for another
--     floor.
-- Option (base patches 0232, 0265): `questGuide`, off by default; when on, at every level (owner 2026-12-21).

QuestGuideCore = QuestGuideCore or {}
local C = QuestGuideCore

C.OPCODE = 123
C.LEAD = 1              -- tiles ahead along the path: beside the character (owner 2026-12-28, O1206; 3 before)
C.STRAIGHT = 1          -- tiles toward the target when there is no path (between the character and the arrow, C.NEAR)
C.LIFT = 0.28           -- share of a tile the wisp floats over its tile: under the arrow two tiles north, clear of the body
C.NEAR = 2              -- tiles from the character to the arrow
C.FRAMES = 8            -- phases of the wisp strip
C.FRAME_MS = 100        -- ms per phase (docs/SPRITE_STYLE.md: 100 ms phases)
C.WISP = 24             -- px of a wisp frame
C.ARROW = 16            -- px of an arrow picture
C.EDGE_MARGIN = 18      -- px kept between the arrow or its label and the view's edge
C.PATH_MS = 400         -- a new path search at most this often
C.MAX_COMPLEXITY = 6000 -- g_map.findPath search size
C.REACHED = 1           -- tiles: a picked marker within this is reached and cleared
C.GLIDE = 0.18          -- share of the way to its goal the wisp moves per 16 ms
C.NAME_MAX = 40         -- letters of the target name next to the arrow

-- OTClient directions (Otc::Direction) -> tile steps
C.STEP = {
  [0] = { 0, -1 }, [1] = { 1, 0 }, [2] = { 0, 1 }, [3] = { -1, 0 },
  [4] = { 1, -1 }, [5] = { 1, 1 }, [6] = { -1, 1 }, [7] = { -1, -1 },
}

local function num(v, d)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return d end
  return v
end

-- is the guide shown: only when the option is on (nil, the state without base patch 0232, counts as off); no level rule
function C.active(option)
  return option == true
end

-- a clean target {x, y, z, n, s} or nil (the server's `target` data, or a picked marker)
function C.target(d, src)
  if type(d) ~= 'table' then return nil end
  local x, y, z = num(d.x), num(d.y), num(d.z)
  if not x or not y or not z then return nil end
  x, y, z = math.floor(x), math.floor(y), math.floor(z)
  if x < 0 or x > 65535 or y < 0 or y > 65535 or z < 0 or z > 15 then return nil end
  local n = tostring(d.n or ''):gsub('[%c]', ' ')
  if #n > C.NAME_MAX * 2 then n = n:sub(1, C.NAME_MAX * 2) end
  return { x = x, y = y, z = z, n = n, s = tostring(src or d.s or '') }
end

-- the server message on opcode 123: the target or false (no target); nil when the message is not ours
function C.parse(msg)
  if type(msg) ~= 'table' or msg.action ~= 'target' then return nil end
  return C.target(msg.data) or false
end

-- the target the wisp follows: the picked marker first, else the server's
function C.choose(server, picked)
  return picked or server or nil
end

function C.dist(a, b)
  return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y))
end

-- a picked marker is reached (and forgotten) when the character stands within C.REACHED tiles of it on its floor
function C.reached(me, t)
  return type(me) == 'table' and type(t) == 'table' and me.z == t.z and C.dist(me, t) <= C.REACHED
end

-- the tiles of a path of directions from `from` (the start not included)
function C.walk(from, dirs)
  local out = {}
  local x, y = from.x, from.y
  for _, d in ipairs(type(dirs) == 'table' and dirs or {}) do
    local s = C.STEP[tonumber(d) or -1]
    if not s then break end
    x, y = x + s[1], y + s[2]
    out[#out + 1] = { x = x, y = y, z = from.z }
  end
  return out
end

-- the tile the wisp wants: `lead` tiles along the path (its last tile when it is shorter), else `straight` tiles in a
-- line toward the target (never past it); the character's own tile when the target is here. Returns tile, mode
-- ('path' | 'line' | 'here')
function C.goalTile(me, t, dirs, lead, straight)
  lead, straight = lead or C.LEAD, straight or C.STRAIGHT
  if not me or not t then return nil, nil end
  local tiles = C.walk(me, dirs)
  if #tiles > 0 then
    return tiles[math.min(lead, #tiles)], 'path'
  end
  local dx, dy = t.x - me.x, t.y - me.y
  local d = math.max(math.abs(dx), math.abs(dy))
  if d == 0 then return { x = me.x, y = me.y, z = me.z }, 'here' end
  local k = math.min(straight, d) / d
  return { x = me.x + math.floor(dx * k + 0.5), y = me.y + math.floor(dy * k + 0.5), z = me.z }, 'line'
end

-- the wisp's square on a tile of `tile` px, and its goal point in screen px: the goal tile (dx, dy from the character), lifted;
-- a diagonal step is drawn as far as a straight one (the arrow's ring is round too, C.indicator).
-- Measured from the character as drawn (the middle of the view), so the wisp walks along and never falls a step ahead or behind
function C.wispSize(tile)
  return math.floor(math.max(18, math.min(48, tile * 0.75)) + 0.5)
end

function C.wispPoint(rect, vd, keepAspect, dx, dy)
  if dx ~= 0 and dy ~= 0 then
    local k = math.max(math.abs(dx), math.abs(dy)) / math.sqrt(dx * dx + dy * dy)
    dx, dy = dx * k, dy * k
  end
  local x, y = C.tilePoint(rect, vd, keepAspect, dx, dy)
  local _, th = C.tileSize(rect, vd, keepAspect)
  return x, y - th * C.LIFT
end

-- the eight compass names of a direction (dx, dy): 'n', 'ne', 'e', ... ; nil for (0, 0)
function C.dir8(dx, dy)
  if dx == 0 and dy == 0 then return nil end
  local a = math.atan2 and math.atan2(-dy, dx) or math.atan(-dy, dx)
  local sector = math.floor((a * 180 / math.pi + 360 + 22.5) / 45) % 8
  return ({ 'e', 'ne', 'n', 'nw', 'w', 'sw', 's', 'se' })[sector + 1]
end

-- the map widget's drawn part: with the aspect kept, the visible tiles fill a centred rect of the widget
function C.drawnRect(panel, vd, keepAspect)
  if not keepAspect or not vd or vd.width <= 0 or vd.height <= 0 then return panel end
  local s = math.min(panel.width / vd.width, panel.height / vd.height)
  local w, h = math.floor(vd.width * s), math.floor(vd.height * s)
  return { x = panel.x + math.floor((panel.width - w) / 2), y = panel.y + math.floor((panel.height - h) / 2), width = w, height = h }
end

-- the pixel size of a tile in the game view: rect the map panel, vd its visible tiles {width, height}
function C.tileSize(rect, vd, keepAspect)
  local tw, th = rect.width / math.max(1, vd.width), rect.height / math.max(1, vd.height)
  if keepAspect then
    local t = math.min(tw, th)
    return t, t
  end
  return tw, th
end

-- the centre of tile (dx, dy) from the character, in screen px; off: the walk offset of the camera in tiles {x, y}
function C.tilePoint(rect, vd, keepAspect, dx, dy, off)
  local tw, th = C.tileSize(rect, vd, keepAspect)
  local ox, oy = 0, 0
  if type(off) == 'table' then ox, oy = num(off.x, 0), num(off.y, 0) end
  return rect.x + rect.width / 2 + (dx - ox) * tw, rect.y + rect.height / 2 + (dy - oy) * th
end

-- a tile (dx, dy from the character) inside the visible part of the view
function C.inView(dx, dy, vd)
  local hx, hy = math.floor((vd.width - 1) / 2), math.floor((vd.height - 1) / 2)
  return math.abs(dx) <= hx and math.abs(dy) <= hy
end

-- the arrow toward a target: nil when it is on this floor and in view. Else {x, y (screen px of the arrow centre: C.NEAR
-- tiles from the character on the line to the target, never past the view's edge, or on the target's tile for another floor
-- in view), dir (compass), dist (tiles), floor ('up' | 'down' | nil), delta (+1 one floor up), side ('left' | 'right': where
-- the label goes, away from the character)}
function C.indicator(me, t, rect, vd, keepAspect, margin)
  if not me or not t then return nil end
  margin = margin or C.EDGE_MARGIN
  local dx, dy = t.x - me.x, t.y - me.y
  local delta = me.z - t.z
  local floor = (delta > 0 and 'up') or (delta < 0 and 'down') or nil
  local dist = math.max(math.abs(dx), math.abs(dy))
  if delta == 0 and C.inView(dx, dy, vd) then return nil end
  local px, py = C.tilePoint(rect, vd, keepAspect, dx, dy)
  local cx, cy = rect.x + rect.width / 2, rect.y + rect.height / 2
  if C.inView(dx, dy, vd) then
    return { x = math.floor(px + 0.5), y = math.floor(py + 0.5), dir = C.dir8(dx, dy) or 's', dist = dist, floor = floor,
             delta = delta, side = px > cx and 'left' or 'right', onTile = true }
  end
  -- clamp the line from the centre to the target onto the rectangle shrunk by the margin
  local x0, y0 = rect.x + margin, rect.y + margin
  local x1, y1 = rect.x + rect.width - margin, rect.y + rect.height - margin
  local vx, vy = px - cx, py - cy
  local s = 1
  if vx > 0 then s = math.min(s, (x1 - cx) / vx) elseif vx < 0 then s = math.min(s, (x0 - cx) / vx) end
  if vy > 0 then s = math.min(s, (y1 - cy) / vy) elseif vy < 0 then s = math.min(s, (y0 - cy) / vy) end
  local tw, th = C.tileSize(rect, vd, keepAspect)
  s = math.min(s, C.NEAR / math.max(1e-6, math.sqrt((vx / tw) ^ 2 + (vy / th) ^ 2)))
  local ex, ey = cx + vx * s, cy + vy * s
  return { x = math.floor(ex + 0.5), y = math.floor(ey + 0.5), dir = C.dir8(dx, dy) or 's', dist = dist, floor = floor,
           delta = delta, side = ex < cx - 1 and 'left' or 'right', onTile = false }
end

-- the arrow's size on the screen: twice the picture on tiles of 40 px and more (a whole factor, so the pixels stay square)
function C.arrowSize(tile)
  return (num(tile, 0) >= 40) and C.ARROW * 2 or C.ARROW
end

-- the top left corner of the label of `w` x `h` px beside the arrow `r` (C.indicator) of `size` px, inside the view
function C.labelPoint(r, size, w, h, rect)
  local gap = math.floor(size / 2) + 4
  local x = (r.side == 'left') and (r.x - gap - w) or (r.x + gap)
  local y = r.y - math.floor(h / 2)
  x = math.max(rect.x + 2, math.min(x, rect.x + rect.width - w - 2))
  y = math.max(rect.y + 2, math.min(y, rect.y + rect.height - h - 2))
  return math.floor(x + 0.5), math.floor(y + 0.5)
end

-- the label beside the arrow: name, distance in tiles, the floors (+1 up, -2 down)
function C.text(name, dist, delta)
  name = tostring(name or '')
  local parts = {}
  if name ~= '' then parts[#parts + 1] = name end
  if dist and dist > 0 then parts[#parts + 1] = tostring(dist) end
  if delta and delta ~= 0 then parts[#parts + 1] = string.format('%+d', delta) end
  return table.concat(parts, ' ')
end

-- the wisp's frame `ms` into its loop (0-based) and its hover offset in px (a slow bob of +-2 px, a whole loop in 1.6 s)
function C.frame(ms)
  return math.floor(num(ms, 0) / C.FRAME_MS) % C.FRAMES
end

function C.bob(ms)
  local t = (num(ms, 0) % 1600) / 1600
  return math.floor(math.sin(t * 2 * math.pi) * 2 + 0.5)
end

-- the wisp glides toward its goal point: cur and goal {x, y} in px, dt in ms. A jump further than `snap` px (a teleport, a
-- floor change) is taken at once
function C.glide(cur, goal, dt, snap)
  if not cur then return { x = goal.x, y = goal.y } end
  snap = snap or 320
  local dx, dy = goal.x - cur.x, goal.y - cur.y
  if dx * dx + dy * dy > snap * snap then return { x = goal.x, y = goal.y } end
  local k = 1 - (1 - C.GLIDE) ^ (math.max(0, num(dt, 16)) / 16)
  return { x = cur.x + dx * k, y = cur.y + dy * k }
end

-- the option values as the engine hands them over (true / false / nil) -> what the server is told ({on})
function C.hello(option)
  return { on = C.active(option) }
end

return C
