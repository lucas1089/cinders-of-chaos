-- client_chaos_screenfit (O572): where a window opens. The pure rules (centre_logic_test.lua, screenfit_centre_test.lua).
-- A window with no anchors, or with a saved position of (0,0), opened at the top left of the screen under the hub bar.
-- Now a window with no valid position (none, the origin, or off the screen) opens centred in the game screen: the map
-- panel's area inside the root widget, below the menu bar. A position the player gave it (a drag, or a layout the
-- game_chaoslayout module restored) is valid and kept. A window larger than the area keeps the screenfit rule: its
-- start edge, so the title is in view.
WindowCentreLogic = {}
local C = WindowCentreLogic

C.EDGE = 2              -- interface pixels: a window this close to an origin counts as not placed
C.VISIBLE_MIN = 48      -- a position keeps at least this much of the window on the screen on each axis

local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end

local function rectOk(r)
  return type(r) == 'table' and num(r.x) and num(r.y) and num(r.width) and num(r.height) and r.width > 0 and r.height > 0
end
C.rectOk = rectOk

-- the start of a window of `size` centred in [start, start + extent); a window that does not fit starts at the edge
function C.centreAxis(size, start, extent)
  if size >= extent then return start end
  return start + math.floor((extent - size) / 2)
end

-- the position that centres a window of size { width, height } in the rect `area`
function C.centre(size, area)
  return { x = C.centreAxis(size.width, area.x, area.width), y = C.centreAxis(size.height, area.y, area.height) }
end

-- a position that has not been given: nothing, or the top left of the screen (0,0) or of the usable area
function C.atOrigin(pos, bounds)
  if not (pos and num(pos.x) and num(pos.y)) then return true end
  local e = C.EDGE
  if math.abs(pos.x) <= e and math.abs(pos.y) <= e then return true end
  if rectOk(bounds) and math.abs(pos.x - bounds.x) <= e and math.abs(pos.y - bounds.y) <= e then return true end
  return false
end

local function overlap(start, size, bStart, bSize)
  return math.min(start + size, bStart + bSize) - math.max(start, bStart)
end

-- a position the window may keep: given (not the origin) and with enough of the window on the screen
function C.validPosition(pos, size, bounds)
  if not (pos and num(pos.x) and num(pos.y) and size and num(size.width) and num(size.height)) then return false end
  if not rectOk(bounds) then return true end    -- no screen to judge by: leave the window alone
  if C.atOrigin(pos, bounds) then return false end
  local need = function(s) return math.min(s, C.VISIBLE_MIN) end
  if overlap(pos.x, size.width, bounds.x, bounds.width) < need(size.width) then return false end
  if overlap(pos.y, size.height, bounds.y, bounds.height) < need(size.height) then return false end
  return true
end

-- the saved position of a window (game_chaoslayout) to restore: not the (0,0) a window got from the old bug, not off screen
function C.keepSaved(rect, size, bounds)
  if type(rect) ~= 'table' or not (num(rect.x) and num(rect.y)) then return false end
  if num(rect.x) and num(rect.y) and math.abs(rect.x) <= C.EDGE and math.abs(rect.y) <= C.EDGE then return false end
  return C.validPosition({ x = rect.x, y = rect.y }, size, bounds)
end

-- the area to centre in: the map panel inside the usable area when there is one, else the usable area
function C.centreArea(bounds, map)
  if not rectOk(bounds) then return nil end
  if not rectOk(map) then return bounds end
  local x1, y1 = math.max(bounds.x, map.x), math.max(bounds.y, map.y)
  local x2 = math.min(bounds.x + bounds.width, map.x + map.width)
  local y2 = math.min(bounds.y + bounds.height, map.y + map.height)
  if x2 - x1 <= 0 or y2 - y1 <= 0 then return bounds end
  return { x = x1, y = y1, width = x2 - x1, height = y2 - y1 }
end

-- the usable area: the root rect without the menu bar at the top
function C.usableArea(root, barBottom)
  if not rectOk(root) then return nil end
  local top = root.y
  if num(barBottom) and barBottom > top and barBottom < root.y + root.height then top = barBottom end
  return { x = root.x, y = top, width = root.width, height = root.y + root.height - top }
end

-- the HUD the window should not cover where room allows (the menu bar, the portrait with the health and mana bars, the
-- hotbar with its globes): obstacles = list of rects. GAP: the room kept between a window and a HUD piece.
C.GAP = 4

local function overlapArea(x, y, w, h, o)
  local ox = math.min(x + w, o.x + o.width) - math.max(x, o.x)
  local oy = math.min(y + h, o.y + o.height) - math.max(y, o.y)
  if ox <= 0 or oy <= 0 then return 0 end
  return ox * oy
end

local function clampAxis(p, size, start, extent)
  if size >= extent then return start end
  return math.max(start, math.min(start + extent - size, p))
end

-- the place of a window of `size` in `bounds`: centred in `area` (or in bounds on an axis where it does not fit the
-- area), then moved the least to cover no obstacle; when every place covers one, the place that covers the least.
-- A window that does not fit bounds on an axis starts at its edge there (the title in view).
function C.freePosition(size, area, bounds, obstacles)
  local w, h = size.width, size.height
  local cx = w <= area.width and C.centreAxis(w, area.x, area.width) or C.centreAxis(w, bounds.x, bounds.width)
  local cy = h <= area.height and C.centreAxis(h, area.y, area.height) or C.centreAxis(h, bounds.y, bounds.height)
  cx, cy = clampAxis(cx, w, bounds.x, bounds.width), clampAxis(cy, h, bounds.y, bounds.height)
  local list = {}
  for _, o in ipairs(obstacles or {}) do
    if rectOk(o) then list[#list + 1] = o end
  end
  if #list == 0 then return { x = cx, y = cy } end
  local xs, ys = { cx }, { cy }
  for _, o in ipairs(list) do
    xs[#xs + 1] = clampAxis(o.x - w - C.GAP, w, bounds.x, bounds.width)
    xs[#xs + 1] = clampAxis(o.x + o.width + C.GAP, w, bounds.x, bounds.width)
    ys[#ys + 1] = clampAxis(o.y - h - C.GAP, h, bounds.y, bounds.height)
    ys[#ys + 1] = clampAxis(o.y + o.height + C.GAP, h, bounds.y, bounds.height)
  end
  local best, bestCover, bestDist
  for _, x in ipairs(xs) do
    for _, y in ipairs(ys) do
      local cover = 0
      for _, o in ipairs(list) do cover = cover + overlapArea(x, y, w, h, o) end
      local dist = (x - cx) * (x - cx) + (y - cy) * (y - cy)
      if not best or cover < bestCover or (cover == bestCover and dist < bestDist) then
        best, bestCover, bestDist = { x = x, y = y }, cover, dist
      end
    end
  end
  return best
end

-- the place `anchors.centerIn: parent` gives a window on the root: the style's default, nobody chose it
function C.atRootCentre(pos, size, root)
  if not (pos and num(pos.x) and num(pos.y) and rectOk(root) and size and num(size.width) and num(size.height)) then
    return false
  end
  local x = root.x + math.floor((root.width - size.width) / 2)
  local y = root.y + math.floor((root.height - size.height) / 2)
  return math.abs(pos.x - x) <= 1 and math.abs(pos.y - y) <= 1
end

-- one window as it opens. info = { pos = {x, y}, size = {width, height}, moved = true when the player dragged it,
-- root = rect, barBottom = number or nil, map = rect or nil, obstacles = list of rects or nil, replace = true when the
-- screenfit rule made the window lower (its place is ours to choose again) }. Returns the position to move it to, or nil
-- to leave it. A window with no valid position, at the root's centre (the style's centerIn) or made lower by the fit is
-- placed: centred in the game screen below the menu bar, clear of the HUD where room allows.
function C.openPosition(info)
  if not info or info.moved then return nil end
  local size = info.size
  if not (size and num(size.width) and num(size.height) and size.width > 0 and size.height > 0) then return nil end
  local bounds = C.usableArea(info.root, info.barBottom)
  if not bounds then return nil end
  -- a window that fills the screen (anchors.fill, a phone's full screen window) has nothing to centre
  if math.abs(size.width - info.root.width) <= C.EDGE and math.abs(size.height - info.root.height) <= C.EDGE then return nil end
  local valid = C.validPosition(info.pos, size, bounds)
  if valid and not info.replace and not C.atRootCentre(info.pos, size, info.root) then return nil end
  -- taller than the room under the bar but not than the screen: the whole frame on the screen beats the bar
  if size.height > bounds.height and size.height <= info.root.height then
    bounds = { x = bounds.x, y = info.root.y, width = bounds.width, height = info.root.height }
  end
  local p = C.freePosition(size, C.centreArea(bounds, info.map), bounds, info.obstacles)
  if valid and info.pos.x == p.x and info.pos.y == p.y then return nil end
  return p
end

return C
