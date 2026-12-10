-- game_helper: the height of a tab in the content scroll area (pure rules, helper_layout_test.lua; the widgets in
-- helper.lua). A screen of 960 x 540 makes the helper window lower (client_chaos_screenfit): the Healing tab lost its
-- Auto haste row under the status line (UI tour 2026-12-10). The tabs sit in a scroll area now; a tab is as tall as its
-- content, at least as tall as the view, and the scroll bar shows only when the tab is taller than the view.
HelperLayout = {}
local L = HelperLayout

L.PAD = 4   -- the kit panel's padding under the last row

local function num(v) return type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge end

-- the content height of a tab: the lowest bottom edge of its rows (absolute y of each bottom) below the tab's top,
-- plus its padding. 0 when nothing shows.
function L.contentHeight(top, bottoms, pad)
  if not num(top) then return 0 end
  local low = nil
  for _, b in ipairs(bottoms or {}) do
    if num(b) and (low == nil or b > low) then low = b end
  end
  if low == nil or low <= top then return 0 end
  return math.ceil(low - top + (num(pad) and pad or L.PAD))
end

-- the tab's height in a view of `view` pixels and whether the scroll bar shows
function L.tabHeight(content, view)
  content = num(content) and math.max(0, content) or 0
  view = num(view) and math.max(0, view) or 0
  if content > view then return content, true end
  return view, false
end

-- The Healing tab on a short view. A desktop window of 960 x 540 does not take the $mobile rules (those are a phone's,
-- g_app.isMobile), so the scroll fix alone left Auto haste under the fold. helper.lua picks these sizes by the view's
-- height: L.HEAL_COMPACT when the full stack does not fit. The potion hint goes into the Potions heading's tooltip.
-- Each entry: id, height, margin top; a row panel also names its row count and the height of each row. The potion rules
-- are one row of three item squares side by side (`cells`, owner 2026-12-10: a square to drag the potion onto instead
-- of the long list of potions), so their panel is one row high whatever the number of rules.
L.HEAL_FULL = {
  { id = 'healTitle', height = 18, top = 0 },
  { id = 'healRows', top = 0, rows = 3, rowHeight = 36 },
  { id = 'potionTitle', height = 18, top = 6 },
  { id = 'potionRows', top = 0, rows = 1, rowHeight = 40, cells = 3 },
  { id = 'potionHint', height = 16, top = 0 },
  { id = 'trainingTitle', height = 18, top = 6 },
  { id = 'trainingRow', height = 36, top = 0 },
  { id = 'hasteTitle', height = 18, top = 4 },
  { id = 'hasteRow', height = 36, top = 0 },
}
L.HEAL_COMPACT = {
  { id = 'healTitle', height = 16, top = 0 },
  { id = 'healRows', top = 0, rows = 3, rowHeight = 34 },
  { id = 'potionTitle', height = 16, top = 2 },
  { id = 'potionRows', top = 0, rows = 1, rowHeight = 38, cells = 3 },
  { id = 'potionHint', height = 0, top = 0, hidden = true },
  { id = 'trainingTitle', height = 16, top = 2 },
  { id = 'trainingRow', height = 34, top = 0 },
  { id = 'hasteTitle', height = 16, top = 2 },
  { id = 'hasteRow', height = 34, top = 0 },
}

-- the height of one entry (a row panel: its rows; a row of cells: one row, whatever `rows` says)
function L.entryHeight(e, rows)
  if e.hidden then return 0 end
  if e.rowHeight then return ((num(rows) and not e.cells) and rows or e.rows) * e.rowHeight end
  return e.height or 0
end

-- the content height of a stack with its padding above and under it
function L.stackHeight(stack)
  local h = 2 * L.PAD
  for _, e in ipairs(stack or {}) do h = h + (e.hidden and 0 or (e.top or 0)) + L.entryHeight(e) end
  return h
end

-- the sizes for a view of `view` pixels: the full stack when it fits, else the compact one
function L.healStack(view)
  if num(view) and view > 0 and view < L.stackHeight(L.HEAL_FULL) then return L.HEAL_COMPACT, true end
  return L.HEAL_FULL, false
end

-- the potion squares' row on a phone: the item slot is 44 there (its $mobile rule), the combos 32
L.MOBILE_CELL_ROW = 48
function L.cellRowHeight(e, mobile)
  if mobile and e.cells then return math.max(e.rowHeight or 0, L.MOBILE_CELL_ROW) end
  return e.rowHeight
end
