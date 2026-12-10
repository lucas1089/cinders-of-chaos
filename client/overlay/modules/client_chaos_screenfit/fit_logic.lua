-- client_chaos_screenfit: a window taller than the screen gets lower (the pure rules, fit_logic_test.lua; the engine side
-- in screenfit.lua). On a desktop of 960 x 540 many windows of 560-700 px ran under the screen edge with their bottom
-- buttons. The window is made lower, by what the screen lacks plus a margin, and gives the rows back from what can
-- stretch: first its own anchors (a list anchored to the buttons below it follows the window), then the scroll areas of
-- a fixed height (and the fixed panels round them). Buttons, check boxes, combo boxes and edits keep their size. A fit
-- is only kept when nothing that showed moved under the window's bottom or into a neighbour (verify); else the window
-- keeps its height and the O313 scroll rule. The .otui sizes stay for a screen as tall as the window.
WindowFitLogic = {}
local F = WindowFitLogic

F.MARGIN = 4        -- interface pixels kept free above and below the window
F.MIN_PART = 48     -- a list or panel is never made lower than this (or than it was, when smaller)
F.TOL = 1           -- a pixel of rounding

local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end

-- the heights to try for a window of `height`, best first: between the menu bar and the hotbar (hudTop, its top edge),
-- under the menu bar, then the whole screen. Empty when it fits. The room above the hotbar is only tried while it keeps
-- F.CLEAR_MIN rows (a 1280 x 720 screen): a short screen keeps the bigger window over the hotbar (UI tour 2026-12-10:
-- the Atlas and the Dungeons window reached the bottom edge at 1280 x 720 and covered hotbar slots).
-- clearTop (F.clearTop): the bottom of the character plate when the window cannot stand beside it; the room between the
-- plate and the hotbar is tried first then (UI tour 2026-12-10, second review: Pets, Transmog, Market, the Forge, the
-- Tower, the Item Finder and Professions were made as tall as the room under the menu bar and covered the plate's lower
-- half, its level badge and bars). CLEAR_MIN 460: 1280 x 720 has about 500 rows there, 960 x 540 under 400.
-- The second value: the strict targets, { [height] = true }. The room from under the plate to the screen's bottom is one
-- (UI tour 2026-12-10, fifth review: at 960 x 540 it made the Dungeons rail lower, so its cards showed their art only,
-- and the PvP window's Season ratings cards were cut). A window takes a strict target only as it is: the scroll areas of
-- a fixed height keep it (no phase B) unless the window names its own parts (F.PARTS), and a window of F.PLATE_NO never
-- takes it. Covering the plate beats squashing the content.
F.CLEAR_MIN = 460
F.PLATE_MIN = 400
function F.targets(height, rootHeight, barBottom, hudTop, clearTop)
  local out, strict = {}, {}
  if not (num(height) and num(rootHeight)) or rootHeight <= 0 then return out, strict end
  local full = rootHeight - 2 * F.MARGIN
  local top = (num(barBottom) and barBottom > 0 and barBottom < rootHeight) and barBottom or 0
  if num(hudTop) and num(clearTop) and clearTop > top and hudTop > clearTop and hudTop < rootHeight then
    local under = hudTop - clearTop - 2 * F.MARGIN
    if height > under and under >= F.CLEAR_MIN then out[#out + 1] = under end
  end
  if num(hudTop) and hudTop > top and hudTop < rootHeight then
    local clear = hudTop - top - 2 * F.MARGIN
    if height > clear and clear >= F.CLEAR_MIN then out[#out + 1] = clear end
  end
  -- (UI tour 2026-12-10, third review) a window too wide to stand beside the plate and too tall for the room between
  -- the plate and the hotbar: from under the plate to the screen's bottom (over the hotbar, never the plate's bars),
  -- before the room under the menu bar (the Deck of Cards at 960 x 540 covered the whole plate). F.PLATE_MIN: a short
  -- screen keeps the room under the bar (960 x 540 has 436 rows under the plate).
  if num(clearTop) and clearTop > top and clearTop < rootHeight then
    local plateDown = rootHeight - clearTop - 2 * F.MARGIN
    if height > plateDown and plateDown >= F.PLATE_MIN and out[#out] ~= plateDown then
      out[#out + 1] = plateDown
      strict[plateDown] = true
    end
  end
  if num(barBottom) and barBottom > 0 and barBottom < rootHeight then
    local below = rootHeight - barBottom - 2 * F.MARGIN
    if height > below and below > 0 then out[#out + 1] = below end
  end
  if height > full and full > 0 and out[#out] ~= full then out[#out + 1] = full end
  return out, strict
end

-- windows that never take a strict target (F.targets): what the room under the plate would cut is the content itself.
-- pvpWindow: one scrolled page of text and card rows; at 960 x 540 the Season ratings cards showed their top edge only
-- (UI tour 2026-12-10, fifth review).
F.PLATE_NO = { pvpWindow = true }

-- the top of the room a window of `width` must keep under: the character plate's bottom when the window is wider than
-- the room between the plate and the minimap (or the screen's right edge), else nil (it may stand beside the plate).
-- plate, minimap: rects or nil. GAP: the room kept round a HUD piece (WindowCentreLogic.GAP).
F.GAP = 4
function F.clearTop(width, rootWidth, plate, minimap)
  local function ok(r) return type(r) == 'table' and num(r.x) and num(r.y) and num(r.width) and num(r.height) and r.width > 0 and r.height > 0 end
  if not (num(width) and num(rootWidth) and ok(plate)) then return nil end
  local left = plate.x + plate.width + F.GAP
  local right = rootWidth
  if ok(minimap) and minimap.x > left then right = minimap.x - F.GAP end
  if width > right - left then return plate.y + plate.height end
  return nil
end

local function xOverlap(a, b)
  return math.min(a.x + a.width, b.x + b.width) - math.max(a.x, b.x) > 0
end

local function yOverlap(a, b)
  return math.min(a.y + a.height, b.y + b.height) - math.max(a.y, b.y)
end

-- the rows each stretchable part gives back for a window `d` px lower. parts = list of rects. Parts side by side each
-- give all of d; parts above one another in a column share it by their heights. nil when a part would get lower than
-- F.MIN_PART (the window cannot be made that low by its lists).
function F.shares(parts, d)
  if not num(d) or d <= 0 then return {} end
  local out = {}
  for i, p in ipairs(parts) do
    local sum = 0
    for _, q in ipairs(parts) do
      if q == p or (xOverlap(p, q) and yOverlap(p, q) <= 0) then sum = sum + math.max(0, q.height) end
    end
    local share = sum > 0 and math.ceil(d * math.max(0, p.height) / sum) or d
    local floor = math.min(F.MIN_PART, p.height)
    if p.height - share < floor then return nil end
    out[i] = share
  end
  return out
end

-- the shown items grouped by parent index: { [parent] = { item indexes } }
local function siblings(items)
  local byParent = {}
  for i, a in ipairs(items) do
    if a.shown then
      local list = byParent[a.parent]
      if not list then list = {} byParent[a.parent] = list end
      list[#list + 1] = i
    end
  end
  return byParent
end

-- did the fit keep the window whole? before / after: lists of the same widgets in the same order, each
-- { parent = index or 0, rect = {x, y, width, height}, shown = bool, floor = the lowest height allowed (a part of F.PARTS),
-- else min(F.MIN_PART, its old height) }; winBefore /
-- winAfter: the window's rect. Returns true, or false and the reason.
function F.verify(before, after, winBefore, winAfter)
  if #before ~= #after then return false, 'the widgets changed' end
  local bottomBefore = winBefore.y + winBefore.height
  local bottomAfter = winAfter.y + winAfter.height
  for i, a in ipairs(after) do
    local b = before[i]
    if a.shown then
      local overBefore = b.rect.y + b.rect.height - bottomBefore
      local overAfter = a.rect.y + a.rect.height - bottomAfter
      if overAfter > math.max(0, overBefore) + F.TOL then return false, 'under the bottom: ' .. tostring(a.id or i) end
      if a.rect.height < b.rect.height then
        local floor = a.floor or math.min(F.MIN_PART, b.rect.height)
        if a.rect.height < floor - F.TOL then return false, 'squeezed: ' .. tostring(a.id or i) end
      end
    end
  end
  -- siblings that did not meet before must not meet now (a button anchored to the bottom over a fixed panel)
  for _, list in pairs(siblings(after)) do
    for x = 1, #list do
      for y = x + 1, #list do
        local i, j = list[x], list[y]
        local ai, aj, bi, bj = after[i].rect, after[j].rect, before[i].rect, before[j].rect
        if ai.width > 0 and aj.width > 0 and ai.height > 0 and aj.height > 0 and xOverlap(ai, aj) then
          local now, was = yOverlap(ai, aj), yOverlap(bi, bj)
          if now > math.max(0, was) + F.TOL then
            return false, 'overlap: ' .. tostring(after[i].id or i) .. ' / ' .. tostring(after[j].id or j)
          end
        end
      end
    end
  end
  return true
end

-- the shown siblings that meet now: a list of { i, j } (indexes of items, i < j). client_chaos_screenfit keeps the pairs
-- of a fitted window and fits it again when a page shown later brings a new one (UI tour 2026-12-10, fifth review: the
-- Loot window's Alerts page, hidden when the window was made lower, showed its Volume row under the Reset buttons).
function F.overlapPairs(items)
  local out = {}
  for _, list in pairs(siblings(items)) do
    for x = 1, #list do
      for y = x + 1, #list do
        local i, j = list[x], list[y]
        local a, b = items[i].rect, items[j].rect
        if a.width > 0 and b.width > 0 and a.height > 0 and b.height > 0 and xOverlap(a, b) and yOverlap(a, b) > F.TOL then
          out[#out + 1] = { math.min(i, j), math.max(i, j) }
        end
      end
    end
  end
  table.sort(out, function(p, q) return p[1] < q[1] or (p[1] == q[1] and p[2] < q[2]) end)
  return out
end

-- windows the general rule cannot make low enough: which of their fixed parts go lower, and how low (`height`), and
-- which stretched parts may end lower than F.MIN_PART (`floor`). Heights follow the window's $mobile rule where it has
-- one. The parts inside a listed part may go down to F.ROW.
F.ROW = 16
F.PARTS = {
  -- the trades box gives its rows to the order form under it (formFrame stretches to the bottom)
  orbExchangeWindow = { { id = 'tradesFrame', height = 50 } },
  -- the rune box and the socket panel are fixed; the spell list on the left stretches
  supportsWindow = { { id = 'details', height = 248 }, { id = 'runesFrame', height = 56 } },
  -- the plates, the month line and the shelf as on a phone; the limits table keeps every row, lowered to rows of 16 as on
  -- a phone (seven rows and their spacing; game_pact PactView.limitRowHeight); the build list stretches and keeps most
  -- of one row (it scrolls)
  pactWindow = {
    { id = 'limitsPlate', height = 16 }, { id = 'limits', height = 118 }, { id = 'marksPlate', height = 16 }, { id = 'monthLine', height = 16 },
    { id = 'shelf', height = 52 }, { id = 'shelfScroll', height = 52 }, { id = 'buildsPlate', height = 16 },
    { id = 'builds', floor = 30 }, { id = 'buildsScroll', floor = 30 },
  },
  -- the two cards of the filter page keep their rows (4 px of their padding go); the pouch row then sits under the
  -- preview at a full 960 x 540 screen (seen in a real client, UI tour 2026-12-10: the window ran 20 px under the edge)
  lootFilterWindow = { { id = 'corpseCard', height = 246 }, { id = 'routesCard', height = 246 } },
  -- the node card keeps its buttons (they sit on its bottom); the totals list keeps two rows
  -- the Ember Atlas as the Rift Atlas: its node card at the $mobile height, the totals list keeps two rows (it fits under
  -- the character plate at 1280 x 720 then)
  emberAtlasWindow = {
    { id = 'pointsPlate', height = 30 }, { id = 'nodePanel', height = 168 },
    { id = 'totalsFrame', floor = 40 }, { id = 'totals', floor = 30 }, { id = 'totalsScroll', floor = 34 },
  },
  -- the Deck of Cards under the character plate at 960 x 540 (UI tour 2026-12-10, third review: it covered the whole
  -- plate): the set line keeps its three lines, the reason line one, the card text (it stretches to the reason line)
  -- three
  cardDeckWindow = { { id = 'setLabel', height = 42 }, { id = 'whyLabel', height = 16 }, { id = 'textLabel', floor = 40 } },
  riftAtlasWindow = {
    { id = 'pointsPlate', height = 30 }, { id = 'nodePanel', height = 150 },
    { id = 'totalsFrame', floor = 40 }, { id = 'totals', floor = 30 }, { id = 'totalsScroll', floor = 34 },
  },
}

-- the floor of every item for a window of F.PARTS: items as for F.verify (with `id` and `parent`), spec a row of F.PARTS.
-- Returns a table index -> floor for the listed parts and the items inside them.
function F.floors(items, spec)
  local listed = {}
  for _, e in ipairs(spec or {}) do listed[e.id] = e.floor or e.height end
  local out = {}
  for i, it in ipairs(items) do
    if it.id and listed[it.id] then
      out[i] = listed[it.id]
    else
      local p = it.parent
      while p and p > 0 do
        if items[p].id and listed[items[p].id] then
          out[i] = math.min(F.ROW, it.rect.height)
          break
        end
        p = items[p].parent
      end
    end
  end
  return out
end

return F
