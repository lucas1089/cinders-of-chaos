-- Fixed side panel (O1199): the layout and when it shows. Pure functions (luajit sidepanel_core_test.lua).
FixedSidePanelCore = FixedSidePanelCore or {}
local S = FixedSidePanelCore

S.WIDTH = 222     -- 6 backpack cells of 34 px and the panel's edge
S.PAD = 9
S.CELL = 34       -- a cell and its gap
S.COLS = 6
S.DOLL_ROWS = 4
S.HEAD = 22       -- the row with the bag's name
S.SKILL = 17      -- one line of the skills
S.SKILLS = 8      -- magic level and the seven skills
S.GAP = 6
S.MIN_ROWS, S.MAX_ROWS = 2, 5
S.MIN_SCREEN = { width = 1080, height = 600 } -- game_cinderspanels needs the same for two panels side by side
S.EDGE = 6        -- to the screen's right edge, as the floating minimap
S.HANDLE = 20     -- the tab at the panel's left edge: the arrow and, with the panel out, the pin (O1219)
S.LEAVE_MS = 1500 -- a panel that is not pinned goes back this long after the mouse left it
S.SLIDE_STEPS = 6
S.TUCKED_KEY = 'chaosSidePanelTucked' -- the setting: a pinned panel the player put away with the arrow

-- when the panel shows. s: { phone, online, width, height (the screen), inventory (the inventory or the dock is
-- open: the same bag, bigger), covered (a window over the whole game, cinema mode, a trade on the right side) }
function S.shows(s)
  return not s.phone and s.online == true and not s.inventory and not s.covered
    and (s.width or 0) >= S.MIN_SCREEN.width and (s.height or 0) >= S.MIN_SCREEN.height
end

-- the y of every part for the room the panel has: the equipment always, the backpack from 2 to 5 rows, the skills when
-- they fit beside 2 rows. -> nil when not even the equipment and 2 rows fit
function S.layout(room)
  room = math.floor(tonumber(room) or 0)
  local doll = S.DOLL_ROWS * S.CELL
  local fixed = S.PAD * 2 + doll + S.GAP + S.HEAD
  if room < fixed + S.MIN_ROWS * S.CELL then return nil end
  local skillH = S.GAP + S.SKILLS * S.SKILL
  local skills = room >= fixed + S.MIN_ROWS * S.CELL + skillH
  local free = room - fixed - (skills and skillH or 0)
  local rows = math.max(S.MIN_ROWS, math.min(S.MAX_ROWS, math.floor(free / S.CELL)))
  local bagY = doll + S.GAP + S.HEAD
  local bottom = bagY + rows * S.CELL
  return { doll = 0, head = doll + S.GAP, bag = bagY, rows = rows, skills = skills and bottom + S.GAP or nil,
    height = S.PAD * 2 + bottom + (skills and skillH or 0) }
end

-- where the panel stands: right edge of the screen, under the minimap (or the menu bar), above the hotbar when the hotbar
-- reaches under it. root, mini, menu, bar: rects { x, y, width, height } or nil -> { x, y, room }
function S.place(root, mini, menu, bar)
  local x = root.x + root.width - S.WIDTH - S.EDGE
  local y = root.y + S.EDGE
  for _, r in ipairs({ mini or false, menu or false }) do
    if r and r.width > 0 and r.x + r.width > x then y = math.max(y, r.y + r.height + S.EDGE) end
  end
  local bottom = root.y + root.height - S.EDGE
  if bar and bar.width > 0 and bar.x + bar.width > x then bottom = math.min(bottom, bar.y - S.EDGE) end
  return { x = x, y = y, room = math.max(0, bottom - y) }
end

-- the pages of a bag: capacity, cells a page, the page wanted -> page (from 0), pages
function S.page(capacity, cells, want)
  local pages = math.max(1, math.ceil((tonumber(capacity) or 0) / math.max(1, cells)))
  return math.max(0, math.min(pages - 1, want or 0)), pages
end

-- The arrow and the pin (O1219). st: { pinned, out, away }. pinned is the option fixedPanel: a pinned panel stays out, also
-- at the next login. One that is not pinned starts at the edge, comes out by the arrow and goes back by itself.
function S.start(pinned, tucked) return { pinned = pinned, out = pinned and not tucked, away = 0 } end

function S.pull(st) st.out, st.away = not st.out, 0 end

-- the option changed (the pin or Options > Interface): on brings the panel out. fromPin: it stays under the mouse
function S.setPinned(st, pinned, fromPin)
  st.pinned, st.away = pinned, 0
  if pinned then st.out = true elseif not fromPin then st.out = false end
end

-- what the setting keeps: only a pinned panel remembers that it was put away
function S.tucked(st) return st.pinned and not st.out end

-- the mouse over ms: true when the panel goes back now. busy: the mouse is on it or a button is held (an item on its way)
function S.leave(st, busy, ms)
  if not st.out or st.pinned or busy then st.away = 0 return false end
  st.away = st.away + ms
  if st.away < S.LEAVE_MS then return false end
  st.out, st.away = false, 0
  return true
end

-- the panel's right margins on the way in (the last is its place) or out (the last is off the screen)
function S.slide(out)
  local m = {}
  for i = 1, S.SLIDE_STEPS do
    local rest = (1 - i / S.SLIDE_STEPS) ^ 2
    local shown = out and 1 - rest or rest
    m[i] = math.floor(-S.WIDTH + (S.WIDTH + S.EDGE) * shown + 0.5)
  end
  return m
end

-- the tab's right margin for the panel's: at its left edge, at the screen's edge once the panel is away
function S.handleMargin(margin) return math.max(0, margin + S.WIDTH) end

-- what the panel and its tab take of the screen, at rest: x, y of S.place
function S.covers(root, y, out, height)
  local width = S.HANDLE + (out and S.WIDTH + S.EDGE or 0)
  return { x = root.x + root.width - width, y = y, width = width, height = height }
end

-- the tracker of the quests and the entry windows (Party, VIP List) stand under the minimap: with the panel there they
-- stand left of it. mini: the minimap's rect, panel: the panel's rect or nil -> the rect they dock to
function S.dockRect(mini, panel)
  if not mini or not panel then return mini end
  return { x = panel.x - S.EDGE - mini.width, y = mini.y, width = mini.width, height = mini.height }
end

return S
