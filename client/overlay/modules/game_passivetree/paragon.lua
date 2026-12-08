-- Paragon panel of the passive tree window. The server (server/data/scripts/chaos/paragon.lua) owns the rules and
-- validates everything; this panel shows its paragonState and sends the allocation:
--   paragonRequest -> paragonState, paragonApply {alloc = {statKey = points}} -> paragonState, paragonReset
-- Maths in paragonmath.lua. The window, its +/- rows and the locked state are in paragon.otui (ChaosKit, UI revamp batch
-- 8): one window with the tabs Paragon and Mastery; the Mastery page is paragonmastery.lua's.
--   openParagon(tab)        shows the window on 'paragon' (default: the tab that was open) or 'mastery'
--   paragonPageFor(key)     the panel a page draws in, made with the window
--   isParagonOpen(key)      the window is shown (on the tab `key` when given)
local paragonWindow = nil
local view = nil -- the Paragon page (paragon.otui paragonPage)
local paragonTab = 'paragon'
local paragonState = nil
local paragonPending = {}
local resetBox = nil

function getParagonState()
  return paragonState
end

local function statRows()
  local list = {}
  if not paragonWindow then
    return list
  end
  for _, category in ipairs((paragonState and paragonState.categories) or {}) do
    for _, stat in ipairs(category.stats or {}) do
      local row = paragonWindow:recursiveGetChildById('stat_' .. stat.key)
      if row then
        table.insert(list, {row = row, stat = stat})
      end
    end
  end
  return list
end

local function refreshParagon()
  if not paragonWindow or not paragonState then
    return
  end
  local s = paragonState
  local locked = not s.unlocked
  view.categories:setVisible(not locked)
  view.lockedPanel:setVisible(locked)
  view.applyButton:setEnabled(not locked and ParagonMath.pendingSum(paragonPending) > 0)
  view.resetButton:setEnabled(not locked and (s.spent or 0) > 0)
  view.resetButton:setTooltip(tr('Refund every Paragon point for %d gold (level x 250).', s.resetCost or 0))
  if locked then
    view.summary:setText(tr('Level %d', s.level or 0))
    view.lockedPanel.lockedTitle:setText(tr('Unlocks at level %d', s.startLevel or 1000))
    view.lockedPanel.lockedText:setText(tr(
      'Every level above %d gives one Paragon point for small, capped bonuses: damage, health, speed, gold and item find.',
      s.startLevel or 1000))
    return
  end
  local pending = ParagonMath.pendingSum(paragonPending)
  view.summary:setColoredText({
    'Available: ', '#b5a68e', tostring(ParagonMath.free(s, paragonPending)), '#e3c04f',
    '     Spent: ', '#b5a68e', tostring((s.spent or 0) + pending) .. (pending > 0 and (' (+' .. pending .. ')') or ''), '#e3c04f',
    '     Total: ', '#b5a68e', tostring(s.total or 0), '#e3c04f'
  })
  for _, entry in ipairs(statRows()) do
    local row, stat = entry.row, entry.stat
    local points = ParagonMath.points(stat, paragonPending)
    local isPending = ParagonMath.canRemove(paragonPending, stat)
    row.statPoints:setText(points .. '/' .. stat.maxPoints)
    row.statPoints:setColor(isPending and '#e3c04f' or '#b5a68e')
    row.statValue:setText(ParagonMath.valueText(stat, points))
    row.statValue:setColor(points >= stat.maxPoints and '#ec8233' or (isPending and '#e3c04f' or '#b5a68e'))
    row.plusButton:setEnabled(ParagonMath.canAdd(s, paragonPending, stat))
    row.minusButton:setEnabled(isPending)
  end
end

local function buildRows()
  local container = view.categories
  container:destroyChildren()
  for _, category in ipairs((paragonState and paragonState.categories) or {}) do
    local panel = g_ui.createWidget('ParagonCategory', container)
    panel:setId('cat_' .. category.key)
    panel.catTitle:setText(category.name)
    for _, stat in ipairs(category.stats or {}) do
      local row = g_ui.createWidget('ParagonStatRow', panel.catRows)
      row:setId('stat_' .. stat.key)
      row.statKey = stat.key
      row.statName:setText(stat.name)
      local tip = tr('%s\n+%s%% per point, up to +%s%% (%d points).', stat.desc or stat.name,
        ParagonMath.fmt(stat.perPoint), ParagonMath.fmt(stat.perPoint * stat.maxPoints), stat.maxPoints)
      row:setTooltip(tip)
      row.statName:setTooltip(tip)
      row.plusButton.onClick = function()
        local cur = findStat(row.statKey)
        if cur then
          ParagonMath.add(paragonState, paragonPending, cur, g_keyboard.isShiftPressed() and 5 or 1)
          refreshParagon()
        end
      end
      row.minusButton.onClick = function()
        local cur = findStat(row.statKey)
        if cur then
          ParagonMath.remove(paragonPending, cur, g_keyboard.isShiftPressed() and 5 or 1)
          refreshParagon()
        end
      end
    end
  end
  paragonWindow.builtFor = paragonState and #(paragonState.categories or {}) or 0
end

function findStat(key)
  for _, category in ipairs((paragonState and paragonState.categories) or {}) do
    for _, stat in ipairs(category.stats or {}) do
      if stat.key == key then
        return stat
      end
    end
  end
  return nil
end

-- server -> client paragonState
function onParagonState(data)
  if type(data) ~= 'table' then
    return
  end
  paragonState = data
  paragonPending = {}
  if paragonWindow then
    if not paragonWindow.builtFor or paragonWindow.builtFor == 0 then
      buildRows()
    end
    refreshParagon()
  end
  if refreshParagonMastery then
    refreshParagonMastery() -- paragonmastery.lua
  end
  if requestTreeTotals then
    requestTreeTotals(400) -- totals.lua: Paragon bonuses feed the crit damage total
  end
  local tree = getTreeWindow()
  if tree and tree:isVisible() then
    calculateStats()
  end
end

local function makeParagon()
  if paragonWindow and paragonWindow.isDestroyed and paragonWindow:isDestroyed() then
    paragonWindow, view = nil, nil -- the tree window was destroyed (logout)
  end
  if paragonWindow then
    return paragonWindow
  end
  local tree = getTreeWindow()
  if not tree then
    return nil
  end
  paragonWindow = g_ui.loadUI('paragon', tree)
  view = paragonWindow:recursiveGetChildById('paragonPage')
  return paragonWindow
end

local function selectParagonTab(key)
  paragonTab = key
  for _, k in ipairs({'paragon', 'mastery'}) do
    local page = paragonWindow:recursiveGetChildById(k .. 'Page')
    local tab = paragonWindow:recursiveGetChildById(k .. 'Tab')
    if page then
      page:setVisible(k == key)
    end
    if tab then
      tab:setChecked(k == key)
    end
  end
end

function paragonPageFor(key)
  if not makeParagon() then
    return nil
  end
  return paragonWindow:recursiveGetChildById(key .. 'Page')
end

function isParagonOpen(key)
  if not paragonWindow or (paragonWindow.isDestroyed and paragonWindow:isDestroyed()) or not paragonWindow:isVisible() then
    return false
  end
  return key == nil or paragonTab == key
end

function openParagon(tab)
  if not makeParagon() then
    return
  end
  tab = (tab == 'mastery' or tab == 'paragon') and tab or paragonTab
  if paragonState and (not paragonWindow.builtFor or paragonWindow.builtFor == 0) then
    buildRows()
  end
  selectParagonTab(tab)
  paragonWindow:show()
  paragonWindow:raise()
  paragonWindow:focus()
  refreshParagon()
  if tab == 'mastery' and showParagonMasteryPage then
    showParagonMasteryPage() -- paragonmastery.lua
  end
  sendAction('paragonRequest')
end

function closeParagon()
  if paragonWindow then
    paragonWindow:hide()
  end
  paragonPending = {}
  if closeParagonMastery then
    closeParagonMastery() -- paragonmastery.lua
  end
  if resetBox then
    resetBox:destroy()
    resetBox = nil
  end
end

function toggleParagon()
  if isParagonOpen() then
    closeParagon()
  else
    openParagon()
  end
end

function applyParagon()
  if not paragonState or ParagonMath.pendingSum(paragonPending) <= 0 then
    return
  end
  sendAction('paragonApply', {alloc = ParagonMath.alloc(paragonState, paragonPending)})
end

function resetParagon()
  if not paragonState or (paragonState.spent or 0) <= 0 then
    return
  end
  if resetBox then
    resetBox:destroy()
    resetBox = nil
  end
  local function close()
    if resetBox then
      resetBox:destroy()
      resetBox = nil
    end
  end
  local function ok()
    sendAction('paragonReset')
    close()
  end
  local cost = paragonState.resetCost or 0 -- the server's price (respec.lua)
  resetBox = displayGeneralBox(tr('Reset Paragon'), tr('Refund all %d Paragon points for %s? Proceed?',
    paragonState.spent or 0, cost > 0 and (tr('%s gold coins', formatGold(cost))) or tr('free')), {
      {text = tr('Ok'), callback = ok},
      {text = tr('Cancel'), callback = close},
      anchor = AnchorHorizontalCenter
    }, ok, close)
end

function destroyParagon()
  closeParagon()
  if destroyParagonMastery then
    destroyParagonMastery() -- paragonmastery.lua
  end
  if paragonWindow then
    paragonWindow:destroy()
    paragonWindow, view = nil, nil
  end
  paragonState = nil
  paragonPending = {}
end
