-- Pure part of the movable tower panel of game_infinitytower (towerpanelpos_test.lua): where the panel sits, the
-- saved spot per character (g_settings node chaosTowerPanel, key "world/name" -> { x, y } relative to the parent),
-- the clamp that keeps it fully on screen, and the panel / Automatic box widths from the measured texts.
-- No saved spot: the default place (top centre, margin-top DEFAULT_TOP, as in towerpanel.otui).
TowerPanelPos = {}
local M = TowerPanelPos

M.NODE = 'chaosTowerPanel'
-- margin-top of TowerPanel in towerpanel.otui: below the menu bar of client_chaos_topbar (2 + 36 px, its badges reach
-- about 46; on a phone 2 + 52), where the hub window opens too (margin-top 54). It was 40: the bar covered the Floor
-- line (seen in a client 2026-11-26, V27)
M.DEFAULT_TOP = 54
M.DEFAULT_TOP_MOBILE = 68
M.DRAG_MIN = 3          -- pixels the panel must move before a release saves the spot
M.MIN_WIDTH = 290       -- width of TowerPanel in towerpanel.otui
M.EDGE = 6              -- panel edge and gap between the button and the box
M.BOX_MIN = 84
M.BOX_PAD = 24          -- the box image and its gap before the text, plus a little air
M.BUTTON_PAD = 16
M.LEAVE_MIN = 48        -- the Leave button (bottom left) is never narrower than this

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

-- the saved spot of a character in the settings node, or nil
function M.saved(node, key)
  if type(node) ~= 'table' or not key then return nil end
  return M.parse(node[key])
end

-- the node with this character's spot set (pos nil: forgotten, back to the default place)
function M.store(node, key, pos)
  node = type(node) == 'table' and node or {}
  if not key then return node end
  local p = pos and M.parse(pos)
  node[key] = p and { x = p.x, y = p.y } or nil
  return node
end

-- a position that keeps a panel of w x h fully inside a parent of pw x ph (top left wins when it does not fit)
function M.clamp(x, y, w, h, pw, ph)
  x, y = num(x) or 0, num(y) or 0
  return math.floor(clamp(x, 0, math.max(0, (pw or 0) - (w or 0)))),
    math.floor(clamp(y, 0, math.max(0, (ph or 0) - (h or 0))))
end

-- the margin-top of the default place (a phone has the taller menu bar)
function M.defaultTop(mobile)
  return mobile and M.DEFAULT_TOP_MOBILE or M.DEFAULT_TOP
end

-- the default place, relative to the parent: centred, defaultTop(mobile) down
function M.default(w, h, pw, ph, mobile)
  return M.clamp(math.floor(((pw or 0) - (w or 0)) / 2), M.defaultTop(mobile), w, h, pw, ph)
end

-- where the panel goes: nil when nothing is saved (keep the default anchors), else the clamped saved spot
function M.place(saved, w, h, pw, ph)
  local p = M.parse(saved)
  if not p then return nil end
  local x, y = M.clamp(p.x, p.y, w, h, pw, ph)
  return { x = x, y = y }
end

-- the drag: the mouse in screen pixels, the grab offset inside the panel, the parent's screen origin
function M.dragTo(mx, my, offX, offY, parentX, parentY, w, h, pw, ph)
  return M.clamp(mx - offX - parentX, my - offY - parentY, w, h, pw, ph)
end

-- did a drag move the panel far enough to save it
function M.moved(fromX, fromY, toX, toY)
  return math.abs((toX or 0) - (fromX or 0)) >= M.DRAG_MIN or math.abs((toY or 0) - (fromY or 0)) >= M.DRAG_MIN
end

-- the panel width, the Automatic box width and the Leave button width from the measured texts (Next floor now text,
-- box text, Leave text), so none is cut. Without a Leave text (nil) the row has no Leave button: leave width 0.
function M.widths(buttonTextW, boxTextW, leaveTextW)
  local box = math.max(M.BOX_MIN, math.ceil((num(boxTextW) or 0) + M.BOX_PAD))
  local button = math.ceil((num(buttonTextW) or 0) + M.BUTTON_PAD)
  local leave = 0
  if leaveTextW ~= nil then
    leave = math.max(M.LEAVE_MIN, math.ceil((num(leaveTextW) or 0) + M.BUTTON_PAD))
  end
  local panel = math.max(M.MIN_WIDTH, M.EDGE + (leave > 0 and leave + M.EDGE or 0) + button + M.EDGE + box + M.EDGE)
  return panel, box, leave
end

-- the description box of the window shows whole lines only: the largest height of whole text lines (pitch px each)
-- that fits the room, never under one line. A box cut between lines showed half a line at its foot (UI tour,
-- both views). No pitch: the room as it is.
function M.wholeLines(room, pitch)
  room, pitch = num(room), num(pitch)
  if not room or room <= 0 then return 0 end
  room = math.floor(room)
  if not pitch or pitch < 1 then return room end
  pitch = math.floor(pitch)
  return math.max(pitch, math.floor(room / pitch) * pitch)
end

-- the pitch of the wrapped text: the height of two lines less one (h1 the text height of one line, h2 of two). The
-- height of one line alone is the font's glyph height (16 for verdana-11px-rounded) and leaves out its line spacing
-- (-3): a 16 px pitch on 13 px lines left the box cut in the middle of a line at 960x540 (UI tour 2026-12-10). A bad
-- second measure: one line's height.
function M.linePitch(h1, h2)
  h1, h2 = num(h1), num(h2)
  if h1 and h2 and h2 > h1 then return math.floor(h2 - h1) end
  if h1 and h1 > 0 then return math.floor(h1) end
  return nil
end
