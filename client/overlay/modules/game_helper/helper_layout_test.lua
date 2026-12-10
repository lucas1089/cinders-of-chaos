-- luajit helper_layout_test.lua && lua5.3 helper_layout_test.lua (from the repository root or this folder)
local dir = (arg and arg[0] or ''):match('^(.*[/\\])') or './'
dofile(dir .. 'helper_layout.lua')
local L = HelperLayout
local fails = 0
local function eq(a, b, what)
  if a ~= b then print('FAIL ' .. what .. ': ' .. tostring(a) .. ' ~= ' .. tostring(b)); fails = fails + 1 end
end

-- content height: the lowest bottom below the top, plus the padding
eq(L.contentHeight(100, { 150, 300, 220 }, 4), 204, 'lowest bottom')
eq(L.contentHeight(100, {}, 4), 0, 'nothing shows')
eq(L.contentHeight(100, { 90 }, 4), 0, 'above the top')
eq(L.contentHeight(nil, { 200 }, 4), 0, 'no top')
eq(L.contentHeight(0, { 10, 0 / 0, math.huge }, nil), 10 + L.PAD, 'bad numbers skipped, default padding')

-- the tab fills the view when it fits, else it is its content and the bar shows
local h, bar = L.tabHeight(300, 448)
eq(h, 448, 'fits: view') eq(bar, false, 'fits: no bar')
h, bar = L.tabHeight(372, 328)
eq(h, 372, 'taller: content') eq(bar, true, 'taller: bar')
h, bar = L.tabHeight(nil, nil)
eq(h, 0, 'no numbers') eq(bar, false, 'no numbers: no bar')

-- the Healing tab of helper.otui at 960 x 540 (UI tour 2026-12-10): the window made 480 high leaves a view of about 328;
-- the rows stacked as the style stacks them must all be inside the tab, and the tab scrolls
local stack = {
  { 'healTitle', 18, 0 }, { 'healRows', 108, 0 }, { 'potionTitle', 18, 6 }, { 'potionRows', 40, 0 },
  { 'potionHint', 16, 0 }, { 'trainingTitle', 18, 6 }, { 'trainingRow', 36, 0 }, { 'hasteTitle', 18, 4 },
  { 'hasteRow', 36, 0 },
}
local top, y, bottoms = 50, 50 + 4, {}
for _, r in ipairs(stack) do
  y = y + r[3]
  bottoms[#bottoms + 1] = y + r[2]
  y = y + r[2]
end
local content = L.contentHeight(top, bottoms, 4)
h, bar = L.tabHeight(content, 328)
eq(bar, true, 'healing at 960 x 540 scrolls')
eq(top + h >= bottoms[#bottoms], true, 'Auto haste row inside the tab')

-- the style: every tab panel lives in the content scroll area and is not anchored to fill it (a filled tab cannot be
-- taller than its view, so its last rows were cut)
local f = io.open(dir .. 'styles/helper.otui', 'r')
local src = f and f:read('*a') or ''
if f then f:close() end
local scrollAt = src:find('id: contentScroll\n', 1, true)
eq(scrollAt ~= nil, true, 'contentScroll in helper.otui')
for _, id in ipairs({ 'healingPanel', 'magicShooterPanel', 'runesPanel', 'alliesPanel', 'supportHost',
    'toolsPanelContainer' }) do
  local at = src:find('id: ' .. id .. '\n', 1, true)
  eq(at ~= nil and scrollAt ~= nil and at > scrollAt, true, id .. ' inside contentScroll')
  local after = at and src:sub(at, at + 200) or ''
  local block = after:match('^[^\n]*\n(.-)\n\n') or after
  eq(block:find('anchors.fill', 1, true), nil, id .. ' not anchored to fill')
end

-- the compact Healing stack (UI tour 2026-12-10: a desktop of 960 x 540 does not take $mobile, the view is about 330)
eq(L.stackHeight(L.HEAL_FULL), 332, 'full Healing stack (one row of potion squares: 44 lower than the three lists)')
eq(L.stackHeight(L.HEAL_COMPACT) <= 330, true, 'compact Healing stack fits a view of 330')
local s, c = L.healStack(330)
eq(c and s == L.HEAL_COMPACT, true, 'view 330 takes the compact stack')
s, c = L.healStack(332)
eq((not c) and s == L.HEAL_FULL, true, 'view 332 keeps the full stack')
s, c = L.healStack(nil)
eq((not c) and s == L.HEAL_FULL, true, 'no view keeps the full stack')
local ids = {}
for i, e in ipairs(L.HEAL_FULL) do ids[i] = e.id end
for i, e in ipairs(L.HEAL_COMPACT) do eq(e.id, ids[i], 'compact entry ' .. i .. ' names the same widget') end
for _, e in ipairs(L.HEAL_COMPACT) do
  if e.id == 'hasteRow' or e.id == 'trainingRow' or e.id == 'healRows' then
    eq((e.rowHeight or e.height) >= 34, true, e.id .. ' still holds a 32 px icon')
  end
end
-- the full sizes are the style's (helper.otui): heading 18, hint 16, rows 36 / 28
for _, e in ipairs(L.HEAL_FULL) do
  local at = src:find('id: ' .. e.id .. '\n', 1, true)
  eq(at ~= nil, true, e.id .. ' in helper.otui')
end
eq(src:find('ChaosHelperHeading < ChaosKitLabelSecondary\n  height: 18', 1, true) ~= nil, true, 'heading 18 in the style')
eq(src:find('ChaosHelperHealRow < UIWidget\n  height: 36', 1, true) ~= nil, true, 'heal row 36 in the style')
eq(src:find('ChaosHelperPotionRow < UIWidget\n  height: 28', 1, true) ~= nil, true, 'rune heal row 28 in the style')
eq(src:find('ChaosHelperPotionCell < UIWidget\n  width: 196\n  height: 40', 1, true) ~= nil, true, 'potion square cell 40 in the style')

-- the potion squares: one row of three cells, never three rows; the kit slot (36, 44 on a phone) fits
local pe = nil
for _, e in ipairs(L.HEAL_FULL) do if e.id == 'potionRows' then pe = e end end
eq(L.entryHeight(pe, 3), 40, 'three potion rules are one row')
eq(L.entryHeight(pe, nil), 40, 'one row without a count')
eq(L.cellRowHeight(pe, false), 40, 'desktop cell row')
eq(L.cellRowHeight(pe, true) >= 44, true, 'phone cell row holds the 44 slot')
for _, e in ipairs(L.HEAL_COMPACT) do
  if e.id == 'potionRows' then eq(e.rowHeight >= 36, true, 'compact cell row holds the 36 slot') end
end
eq(L.stackHeight(L.HEAL_COMPACT) < 330 - 40, true, 'compact stack shorter than before')
eq(L.entryHeight({ rows = 3, rowHeight = 36 }, 2), 72, 'a row panel still counts its rows')

if fails > 0 then print('helper_layout_test: ' .. fails .. ' failure(s)') os.exit(1) end
print('helper_layout_test: ok')
