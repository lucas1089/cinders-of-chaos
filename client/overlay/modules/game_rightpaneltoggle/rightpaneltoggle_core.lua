-- game_rightpaneltoggle logic (owner 2026-12-08: "coloque um botão no lado direito pra mostrar a barra quando ela estiver
-- escondida", "faça a barra ocupar 2 barras por padrão", "e respeitar o mapa"). Pure: no engine call, tested by
-- rightpaneltoggle_test.lua in luajit and lua5.3.
--  * The right panel (gameRightPanels: the side panel columns of the right, the minimap and the dock of game_chaosdock on
--    them) is hidden by the edge button: its columns hide, the map, anchored left of them, takes the width back. The
--    same button, on the map's right edge, shows them again.
--  * The minimap stays visible while hidden: it floats over the map's top right corner at its own size (C.floatPlace)
--    and goes back to its column, at its place, when the columns show again.
--  * Two columns by default: a character that had one gets the second once (C.migrate); a column the player takes away
--    after that with the base arrows stays away. A phone keeps one (two do not leave the map room there), and so does a
--    screen too narrow for two (C.wantColumns).
-- Global ChaosRightPanelCore.
ChaosRightPanelCore = ChaosRightPanelCore or {}
local C = ChaosRightPanelCore

C.NODE = 'chaos_rightpanel' -- settings node: { hidden = bool, dock = bool, migrated = { [character] = true } }
C.WANT = 2                  -- right panel columns by default
C.MAX = 4                   -- the base client's limit (game_interface addRightPanel)
C.COLUMN = 178              -- a side panel column (GameSidePanel width)
C.MIN_MAP = 600             -- the map keeps at least this many pixels of width with the columns at its right
C.SHOW_TEXT = 'Show panel'
C.HIDE_TEXT = 'Hide panel'
C.CELL_SHOW = 0             -- chevron_side cell: pointing left (the panel comes in from the right)
C.CELL_HIDE = 1             -- pointing right (the panel goes out)

C.FLOAT_MIN = { width = 178, height = 160 }
C.FLOAT_DEFAULT = { width = 264, height = 224 }
C.FLOAT_MAX_SHARE = { width = 0.45, height = 0.55 }
C.FLOAT_PRESETS = {
  { width = 200, height = 176 },
  { width = 264, height = 224 },
  { width = 340, height = 280 },
  { width = 420, height = 340 },
}

local function cleanSize(s)
  if type(s) ~= 'table' then return nil end
  local w, h = tonumber(s.width), tonumber(s.height)
  if not w or not h or w <= 0 or h <= 0 then return nil end
  return { width = math.floor(w), height = math.floor(h) }
end

-- the settings node as the module uses it (anything else in it is dropped)
function C.normalize(node)
  local out = { hidden = false, dock = false, migrated = {}, floatSize = nil }
  if type(node) ~= 'table' then return out end
  out.hidden = node.hidden == true or node.hidden == 'true'
  -- the dock was open when the panel hid: it opens again with the panel
  out.dock = out.hidden and (node.dock == true or node.dock == 'true')
  out.floatSize = cleanSize(node.floatSize)
  if type(node.migrated) == 'table' then
    for name, v in pairs(node.migrated) do
      if type(name) == 'string' and name ~= '' and (v == true or v == 'true') then out.migrated[name] = true end
    end
  end
  return out
end

function C.clampFloatSize(size, map)
  local s = cleanSize(size) or C.FLOAT_DEFAULT
  local maxW = (map and tonumber(map.width) and map.width > 0) and math.max(C.FLOAT_MIN.width, math.floor(map.width * C.FLOAT_MAX_SHARE.width)) or 520
  local maxH = (map and tonumber(map.height) and map.height > 0) and math.max(C.FLOAT_MIN.height, math.floor(map.height * C.FLOAT_MAX_SHARE.height)) or 460
  return {
    width = math.max(C.FLOAT_MIN.width, math.min(maxW, s.width)),
    height = math.max(C.FLOAT_MIN.height, math.min(maxH, s.height)),
  }
end

-- cycles up through comfortable floating minimap sizes (or wraps to the smallest preset when already at the largest)
function C.nextFloatSize(size, map)
  local cur = C.clampFloatSize(size, map)
  for _, p in ipairs(C.FLOAT_PRESETS) do
    local c = C.clampFloatSize(p, map)
    if c.width > cur.width + 8 or c.height > cur.height + 8 then
      return c
    end
  end
  return C.clampFloatSize(C.FLOAT_PRESETS[1], map)
end

-- how many right panel columns a character should have: two, one on a phone or when two leave the map under C.MIN_MAP.
-- rootW: the game screen's width; leftW: the width the left panels take (0 without)
function C.wantColumns(phone, rootW, leftW, column)
  if phone then return 1 end
  rootW = tonumber(rootW) or 0
  column = tonumber(column) or C.COLUMN
  if rootW > 0 and rootW - (tonumber(leftW) or 0) - C.WANT * column < C.MIN_MAP then return 1 end
  return C.WANT
end

-- the one-time move to two columns of a character (state: C.normalize's table). have: its right columns now.
-- -> the columns to add (0 or more) and whether the character is marked done. A character already marked is left
-- alone, so a column taken away after the move stays away. No name: nothing (the login has not given one yet).
function C.migrate(state, name, have, want)
  if type(state) ~= 'table' or type(name) ~= 'string' or name == '' then return 0, false end
  state.migrated = state.migrated or {}
  if state.migrated[name] then return 0, false end
  state.migrated[name] = true
  have = math.max(0, math.floor(tonumber(have) or 0))
  want = math.min(C.MAX, math.max(1, math.floor(tonumber(want) or C.WANT)))
  return math.max(0, want - have), true
end

-- the edge button: shown in the game unless cinema mode is on (Ctrl+Shift+H hides everything); its chevron cell and
-- tooltip follow the panel's state
-- cinema: something covers the game (cinema mode, the phone dock sheet, the full map): no button
function C.button(hidden, online, cinema)
  local visible = online == true and cinema ~= true
  if hidden then return { visible = visible, cell = C.CELL_SHOW, tip = C.SHOW_TEXT } end
  return { visible = visible, cell = C.CELL_HIDE, tip = C.HIDE_TEXT }
end

-- the image clip of a chevron_side cell (16 px cells stacked)
function C.clip(cell)
  return string.format('0 %d 16 16', (cell == C.CELL_HIDE and 1 or 0) * 16)
end

-- the minimap while the columns are hidden (owner 2026-12-08: it stays visible): its own size over the map's top right
-- corner, gap px in; when it would reach the edge button (a tall minimap, a short map) it stands left of the button.
-- map: the map panel's rect; size: { width, height } of the minimap window; btn: the button's rect or nil -> { x, y }
-- avoid: rects it keeps under (the menu bar); it never ends under the map's bottom when it fits, and its title row, with
-- the size button, stays on the map.
C.FLOAT_GAP = 6
function C.floatPlace(map, size, btn, gap, avoid)
  gap = gap or C.FLOAT_GAP
  local w, h = size.width or 0, size.height or 0
  local x = map.x + map.width - w - gap
  local y = map.y + gap
  if btn and btn.width and btn.width > 0 then
    local overlapX = x < btn.x + btn.width and x + w > btn.x
    local overlapY = y < btn.y + btn.height and y + h > btn.y
    if overlapX and overlapY then x = btn.x - gap - w end
  end
  for _, r in ipairs(avoid or {}) do
    if r.width and r.width > 0 and r.height and r.height > 0 and x < r.x + r.width and x + w > r.x
        and y < r.y + r.height and y + h > r.y then
      y = r.y + r.height + gap
    end
  end
  if map.height and y + h > map.y + map.height - gap then y = map.y + map.height - gap - h end
  return { x = math.max(map.x, x), y = math.max(map.y, y) }
end

-- the part of the map panel inside the screen (bounds: the root's rect). At 1490 x 714 and 800 x 600 the map panel
-- reached above the screen's top edge: the floating minimap stood with its title row, the size button in it, off the
-- screen (owner 2026-12-18). map, bounds: rects -> a rect (map when bounds is not a rect or nothing of map shows)
function C.visibleMap(map, bounds)
  if type(map) ~= 'table' then return nil end
  local b = bounds
  if type(b) ~= 'table' or not (tonumber(b.width) and tonumber(b.height)) or b.width <= 0 or b.height <= 0 then
    return map
  end
  local x1, y1 = math.max(map.x, b.x or 0), math.max(map.y, b.y or 0)
  local x2 = math.min(map.x + map.width, (b.x or 0) + b.width)
  local y2 = math.min(map.y + map.height, (b.y or 0) + b.height)
  if x2 <= x1 or y2 <= y1 then return map end
  return { x = x1, y = y1, width = x2 - x1, height = y2 - y1 }
end

-- the width the floating minimap takes when its left edge is dragged by dx px (left: dx < 0, it grows); the height
-- keeps its proportion. Its right edge stands at the map's right edge, so the base border on its right could only shrink
-- it (owner 2026-12-18: "arrastar a borda não redimensionou"). -> a size inside C.clampFloatSize
function C.dragFloatSize(size, dx, map)
  local s = C.clampFloatSize(size, map)
  local w = math.max(C.FLOAT_MIN.width, s.width - math.floor(tonumber(dx) or 0))
  local h = math.floor(s.height * w / s.width + 0.5)
  return C.clampFloatSize({ width = w, height = h }, map)
end

-- a window that opened in a hidden right panel (a corpse, a chest, a bag): the panel comes back so the player sees it.
-- before: the ids of the windows open when the panel hid; now: the ids open now -> true when one is new
-- where the minimap window stands: 'float' over the map while the columns are hidden, 'span' across every shown
-- column when there are two or more and the others hold no window (a phone keeps its one column), else nil: in its
-- column as the base client lays it.
function C.minimapMode(hidden, phone, columns, othersEmpty)
  if hidden then return 'float' end
  if not phone and (tonumber(columns) or 0) >= 2 and othersEmpty then return 'span' end
  return nil
end

-- the spanning minimap: left edge of the leftmost column to the right edge of the rightmost, its own height
-- (the view widens; the height stays, so the dock under it does not move down). top: the y of its place in the column.
function C.spanPlace(rects, top, height)
  if type(rects) ~= 'table' or #rects == 0 then return nil end
  local left, right, y
  for _, r in ipairs(rects) do
    local x, w = r.x or 0, r.width or 0
    left = left and math.min(left, x) or x
    right = right and math.max(right, x + w) or x + w
    y = y and math.min(y, r.y or 0) or (r.y or 0)
  end
  return { x = left, y = top or y, width = right - left, height = height }
end

-- a full-screen window covers the game (owner bug 2026-12-10, the UI tour: the passive tree): the floating minimap
-- and the edge button stand on the game root and are raised on every tick, so they drew over it. covers: { [key] =
-- true } of the windows open now -> true when one covers the game (no float, no span drawn, no button)
function C.covered(covers)
  if type(covers) ~= 'table' then return false end
  for _, on in pairs(covers) do
    if on == true then return true end
  end
  return false
end

-- what the minimap window does under a cover: 'hide' (covered, shown), 'show' (no cover, hidden by the cover), nil
-- covered: C.covered; shown: the window is shown now; hidByCover: the cover hid it (one the player closed stays closed)
function C.coverStep(covered, shown, hidByCover)
  if covered then
    if shown then return 'hide' end
    return nil
  end
  if hidByCover and not shown then return 'show' end
  return nil
end

function C.newWindow(before, now)
  local seen = {}
  for _, id in ipairs(before or {}) do seen[tostring(id)] = true end
  for _, id in ipairs(now or {}) do
    if not seen[tostring(id)] then return true end
  end
  return false
end

return C
