-- Pure part of game_hudmove (hudmove_test.lua): the movable HUD panels. Where a panel sits, the saved spot per panel and
-- character (g_settings node chaosHudPos: { [panel id] = { ["world/name"] = { x, y } } }, relative to the panel's
-- parent), the clamp that keeps a panel fully on screen, which press may start a drag (not one on a button or a
-- checkbox), and the default anchors read from an .otui block (for the double-click back to the default place).
-- Generalised from game_infinitytower/towerpanelpos.lua and the drag of game_dpsmeter.
HudMoveCore = {}
local M = HudMoveCore

M.NODE = 'chaosHudPos'
M.DRAG_MIN = 3          -- pixels the mouse must move before a press becomes a drag (less is a click)

-- widgets a press on must not start a drag: the press is theirs
M.INTERACTIVE = {
  UIButton = true, UICheckBox = true, UIRadioButton = true, UITextEdit = true, UIScrollBar = true,
  UIComboBox = true, UISpinBox = true, UIItem = true, UIHorizontalScrollBar = true, UIVerticalScrollBar = true,
  UIResizeBorder = true, UISplitter = true, UIProgressBarButton = true,
}

M.EDGES = { top = true, bottom = true, left = true, right = true, horizontalCenter = true, verticalCenter = true }

local function num(v)
  v = tonumber(v)
  if v and v == v and v ~= math.huge and v ~= -math.huge then return v end
  return nil
end

local function clamp(v, lo, hi)
  if v > hi then v = hi end
  if v < lo then v = lo end
  return v
end

-- the settings key of a character (nil without a name)
function M.key(world, name)
  if type(name) ~= 'string' or name == '' then return nil end
  return (type(world) == 'string' and world ~= '' and world or '-') .. '/' .. name
end

-- a saved entry -> { x, y } whole numbers, or nil. Read back from g_settings the numbers may be strings.
function M.parse(entry)
  if type(entry) ~= 'table' then return nil end
  local x, y = num(entry.x), num(entry.y)
  if not x or not y then return nil end
  return { x = math.floor(x), y = math.floor(y) }
end

-- the saved spot of a panel for a character, or nil
function M.saved(node, id, key)
  if type(node) ~= 'table' or not id or not key then return nil end
  local panel = node[id]
  if type(panel) ~= 'table' then return nil end
  return M.parse(panel[key])
end

-- the node with this panel's spot for this character set (pos nil: forgotten, back to the default place)
function M.store(node, id, key, pos)
  node = type(node) == 'table' and node or {}
  if not id or not key then return node end
  local panel = type(node[id]) == 'table' and node[id] or {}
  local p = pos and M.parse(pos)
  panel[key] = p and { x = p.x, y = p.y } or nil
  node[id] = next(panel) ~= nil and panel or nil
  return node
end

-- the room a panel may use, relative to its parent: the part of the parent that is on screen.
-- rects are { x, y, width, height } in screen pixels; no screen: the whole parent.
function M.bounds(parent, screen)
  local px, py = num(parent and parent.x) or 0, num(parent and parent.y) or 0
  local pw, ph = num(parent and parent.width) or 0, num(parent and parent.height) or 0
  local x0, y0, x1, y1 = 0, 0, pw, ph
  if type(screen) == 'table' and num(screen.width) and num(screen.height) then
    local sx, sy = num(screen.x) or 0, num(screen.y) or 0
    x0 = math.max(x0, sx - px)
    y0 = math.max(y0, sy - py)
    x1 = math.min(x1, sx + screen.width - px)
    y1 = math.min(y1, sy + screen.height - py)
  end
  if x1 < x0 then x1 = x0 end
  if y1 < y0 then y1 = y0 end
  return { x0 = x0, y0 = y0, x1 = x1, y1 = y1 }
end

-- a position that keeps a panel of w x h fully inside the bounds (top left wins when it does not fit)
function M.clamp(x, y, w, h, b)
  x, y = num(x) or 0, num(y) or 0
  w, h = num(w) or 0, num(h) or 0
  b = b or { x0 = 0, y0 = 0, x1 = 0, y1 = 0 }
  return math.floor(clamp(x, b.x0, math.max(b.x0, b.x1 - w))), math.floor(clamp(y, b.y0, math.max(b.y0, b.y1 - h)))
end

-- where the panel goes: nil when nothing is saved (keep the default anchors), else the clamped saved spot
function M.place(saved, w, h, b)
  local p = M.parse(saved)
  if not p then return nil end
  local x, y = M.clamp(p.x, p.y, w, h, b)
  return { x = x, y = y }
end

-- the drag: the mouse in screen pixels, the grab offset inside the panel, the parent's screen origin
function M.dragTo(mx, my, offX, offY, parentX, parentY, w, h, b)
  return M.clamp(mx - offX - parentX, my - offY - parentY, w, h, b)
end

-- did the mouse (or the panel) move far enough to be a drag
function M.moved(fromX, fromY, toX, toY)
  return math.abs((toX or 0) - (fromX or 0)) >= M.DRAG_MIN or math.abs((toY or 0) - (fromY or 0)) >= M.DRAG_MIN
end

-- one widget between the pressed spot and the drag source: { class, click, draggable, handle }
function M.interactive(w)
  if type(w) ~= 'table' then return false end
  return (M.INTERACTIVE[w.class] or w.click or w.draggable) and true or false
end

-- may a press start a drag: chain lists the widgets from the one under the mouse up to (not with) the drag source.
-- A button, checkbox, edit, item or anything with its own click below a handle keeps the press.
function M.canStartDrag(chain)
  if type(chain) ~= 'table' then return true end
  for _, w in ipairs(chain) do
    if type(w) == 'table' and w.handle then return true end
    if M.interactive(w) then return false end
  end
  return true
end

-- the default anchors of a widget from .otui text: the block of style `style` ("Style < Base"), or without a style the
-- loaded root (the first top-level line that is not a style definition). Only the block's own lines (two spaces in);
-- $states and children are left out. Returns a list of { edge, target, targetEdge } / { 'fill', target } /
-- { 'centerIn', target }, or nil when the block has none.
function M.parseAnchors(text, style)
  if type(text) ~= 'string' then return nil end
  local out, inBlock = {}, false
  for raw in (text .. '\n'):gmatch('([^\n]*)\n') do
    local line = raw:gsub('\r$', ''):gsub('%s*//.*$', '')
    if line:match('^%S') then
      if inBlock then break end
      local name = line:match('^([%w_]+)%s*<')
      if style then
        inBlock = name == style
      else
        inBlock = name == nil and line:match('^[%w_]+%s*$') ~= nil
      end
    elseif inBlock and line:match('^  [^%s]') then
      local key, val = line:match('^  anchors%.(%a+):%s*([%w_%.]+)%s*$')
      if key == 'fill' or key == 'centerIn' then
        if val ~= 'none' then out[#out + 1] = { key, val } end
      elseif key and M.EDGES[key] and val ~= 'none' then
        local target, edge = val:match('^(.-)%.(%a+)$')
        if target and target ~= '' and M.EDGES[edge] then out[#out + 1] = { key, target, edge } end
      end
    end
  end
  return #out > 0 and out or nil
end

-- ---------------------------------------------------------------- overlap and snap (UI revamp batch 1, audit H8)
-- HUD panels must not stack. Rects are { x, y, width, height } in one coordinate space (the moving panel's parent).
-- A dragged panel snaps to the screen edges and to the edges of the other HUD panels within M.SNAP px, else to the 4 px
-- grid; a spot that would cover another panel moves to the nearest free spot (M.GAP px clear of every other panel).
M.GRID = 4   -- the design system's spacing grid (docs/UI_DESIGN_SYSTEM.md section 3)
M.SNAP = 8   -- pull distance of an edge
M.GAP = 4    -- clear space kept between two panels
M.SEARCH = 64 -- grid rings tried round the wanted spot before the side candidates alone decide

local function rectOk(r)
  return type(r) == 'table' and num(r.x) and num(r.y) and num(r.width) and num(r.height)
    and r.width > 0 and r.height > 0
end

-- do the two rects come closer than gap (0: touching edges do not overlap)
function M.overlaps(a, b, gap)
  if not rectOk(a) or not rectOk(b) then return false end
  gap = num(gap) or 0
  return a.x < b.x + b.width + gap and b.x < a.x + a.width + gap
    and a.y < b.y + b.height + gap and b.y < a.y + a.height + gap
end

-- the others a rect of w x h at x, y would come within M.GAP of
function M.hits(x, y, w, h, others)
  local me, list = { x = x, y = y, width = w, height = h }, {}
  for _, o in ipairs(type(others) == 'table' and others or {}) do
    if M.overlaps(me, o, M.GAP) then list[#list + 1] = o end
  end
  return list
end

local function nearestEdge(v, targets)
  local best, dist = nil, M.SNAP + 1
  for _, t in ipairs(targets) do
    local d = math.abs(t - v)
    if d < dist then best, dist = t, d end
  end
  return best
end

-- x, y snapped: to the bounds and to the other panels' edges (side by side with M.GAP between, or aligned) when one
-- is within M.SNAP, else to the grid. The result stays inside the bounds.
function M.snap(x, y, w, h, b, others)
  x, y, w, h = num(x) or 0, num(y) or 0, num(w) or 0, num(h) or 0
  b = b or { x0 = 0, y0 = 0, x1 = w, y1 = h }
  local xs = { b.x0, b.x1 - w }
  local ys = { b.y0, b.y1 - h }
  for _, o in ipairs(type(others) == 'table' and others or {}) do
    if rectOk(o) then
      -- beside it (gap) or aligned with one of its edges, on the axis where the two face each other
      xs[#xs + 1] = o.x - M.GAP - w
      xs[#xs + 1] = o.x + o.width + M.GAP
      xs[#xs + 1] = o.x
      xs[#xs + 1] = o.x + o.width - w
      ys[#ys + 1] = o.y - M.GAP - h
      ys[#ys + 1] = o.y + o.height + M.GAP
      ys[#ys + 1] = o.y
      ys[#ys + 1] = o.y + o.height - h
    end
  end
  local sx = nearestEdge(x, xs) or (math.floor(x / M.GRID + 0.5) * M.GRID)
  local sy = nearestEdge(y, ys) or (math.floor(y / M.GRID + 0.5) * M.GRID)
  return M.clamp(sx, sy, w, h, b)
end

-- the nearest spot to x, y (bounds kept) that is M.GAP clear of every other rect; moved = false when x, y was free.
-- Candidates: the grid rings round the spot, then the four sides of every rect it hits. Nothing free: x, y unchanged.
function M.freeSpot(x, y, w, h, b, others)
  x, y = M.clamp(x, y, w, h, b)
  if #M.hits(x, y, w, h, others) == 0 then return x, y, false end
  local bestX, bestY, bestD
  local function try(cx, cy)
    cx, cy = M.clamp(cx, cy, w, h, b)
    if #M.hits(cx, cy, w, h, others) > 0 then return end
    local d = (cx - x) * (cx - x) + (cy - y) * (cy - y)
    if not bestD or d < bestD then bestX, bestY, bestD = cx, cy, d end
  end
  for _, o in ipairs(type(others) == 'table' and others or {}) do
    if rectOk(o) then
      try(o.x - M.GAP - w, y)
      try(o.x + o.width + M.GAP, y)
      try(x, o.y - M.GAP - h)
      try(x, o.y + o.height + M.GAP)
    end
  end
  for r = 1, M.SEARCH do
    local step = r * M.GRID
    if bestD and step * step > bestD then break end
    for i = -r, r do
      try(x + i * M.GRID, y - step)
      try(x + i * M.GRID, y + step)
      try(x - step, y + i * M.GRID)
      try(x + step, y + i * M.GRID)
    end
  end
  if not bestD then return x, y, false end
  return bestX, bestY, true
end

-- where a dropped (or restored) panel goes: snapped, then clear of the others
function M.settle(x, y, w, h, b, others)
  local sx, sy = M.snap(x, y, w, h, b, others)
  local fx, fy = M.freeSpot(sx, sy, w, h, b, others)
  return fx, fy
end

-- a rect given in screen pixels, moved into the coordinates of a parent at px, py
function M.toParent(r, px, py)
  if not rectOk(r) then return nil end
  return { x = r.x - (num(px) or 0), y = r.y - (num(py) or 0), width = r.width, height = r.height }
end

-- the margin-top (from a parent whose top is at screen pixel parentY) of a panel that stands gap pixels under the lowest
-- of the rects given in screen pixels; no rect: under the top of the window. The map panel starts above the window in
-- the extended view (y -80 at 1280x720, -120 at 1920x1080), so a fixed margin-top hides a HUD behind the menu bar
function M.underTop(parentY, rects, gap)
  local bottom = 0
  for _, r in pairs(type(rects) == 'table' and rects or {}) do
    if rectOk(r) then bottom = math.max(bottom, r.y + r.height) end
  end
  return math.floor(bottom + (num(gap) or 8) - (num(parentY) or 0))
end
