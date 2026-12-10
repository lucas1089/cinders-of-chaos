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
