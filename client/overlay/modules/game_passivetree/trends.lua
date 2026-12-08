-- Trending builds of the passive tree window (O409, "Builds em alta"): the most played keystone builds of every class
-- from the server's daily snapshot (server/data/scripts/chaos/build_trends.lua). The Trends tab of the Build window.
-- Import pastes the build's code into the Build Code panel and runs its Import: the server's preview, class and respec
-- rules decide what can be applied, as for any pasted code. Texts: trendsview.lua. No character name is ever shown.
--   buildTrends {class?} -> buildTrends {class, className, at, total, classes, rows}
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)
ChaosTreeHandlers = ChaosTreeHandlers or {}
local trendsWindow = nil
local last = nil -- the last buildTrends message
local shown = {}  -- the rows on screen

local function alive()
  if trendsWindow and trendsWindow.isDestroyed and trendsWindow:isDestroyed() then
    trendsWindow = nil -- the tree window was destroyed (logout)
  end
  return trendsWindow
end

local function child(id)
  alive()
  return trendsWindow and trendsWindow:recursiveGetChildById(id)
end

-- the page is shown: the Trends tab of the Build window is open (buildtools.lua; a window of its own without it)
local function isOpen()
  if not alive() then
    return false
  end
  if isBuildToolsOpen then
    return isBuildToolsOpen('trends')
  end
  return trendsWindow:isVisible()
end

local function render()
  if not alive() then
    return
  end
  local data = last or {}
  local label = child('classLabel')
  if label then
    label:setText(type(data.className) == 'string' and data.className or tr('Trending Builds'))
  end
  local info = child('info')
  if info then
    info:setText(last and TrendsView.info(data) or tr('Asking the server...'))
  end
  shown = TrendsView.rows(data)
  for i = 1, TrendsView.ROWS do
    local row = child('row' .. i)
    local text = row and row:getChildById('rowText')
    if row then
      row:setVisible(shown[i] ~= nil)
    end
    if text then
      text:setText(shown[i] and TrendsView.rowText(shown[i]) or '')
    end
  end
  local many = type(data.classes) == 'table' and #data.classes > 1
  for _, id in ipairs({'prevButton', 'nextButton'}) do
    local b = child(id)
    if b then
      b:setEnabled(many)
    end
  end
end

local function ask(classKey)
  sendAction('buildTrends', classKey and {class = classKey} or {})
end

function openTrends()
  local tree = getTreeWindow()
  if not tree then
    return
  end
  if not alive() then
    -- the Trends page of the Build window (buildtools.lua)
    trendsWindow = g_ui.loadUI('trends', (buildPage and buildPage('trends')) or tree)
    for i = 1, TrendsView.ROWS do
      local row = trendsWindow:recursiveGetChildById('row' .. i)
      local button = row and row:getChildById('rowImport')
      if button then
        button.onClick = function() importTrend(i) end
      end
    end
  end
  if showBuildTools then
    showBuildTools('trends')
  else
    trendsWindow:show()
    trendsWindow:raise()
    trendsWindow:focus()
  end
  render()
  ask(last and last.class or nil)
end

-- hides the Build window while its Trends tab is the open one
function closeTrends()
  if isBuildToolsOpen then
    if isBuildToolsOpen('trends') then
      hideBuildTools()
    end
  elseif alive() then
    trendsWindow:hide()
  end
end

function toggleTrends()
  if isOpen() then
    closeTrends()
  else
    openTrends()
  end
end

function stepTrends(dir)
  if not last or type(last.classes) ~= 'table' then
    return
  end
  ask(TrendsView.step(last.classes, last.class, dir))
end

function importTrend(index)
  local row = shown[index]
  local code = TrendsView.importCode(row)
  if not code then
    return
  end
  openBuildShare()
  local share = getTreeWindow() and getTreeWindow():recursiveGetChildById('buildSharePage')
  local edit = share and share:recursiveGetChildById('codeEdit')
  if not edit then
    return
  end
  edit:setText(code)
  importBuild()
end

ChaosTreeHandlers.buildTrends = function(data)
  if type(data) ~= 'table' then
    return
  end
  last = data
  render()
end
