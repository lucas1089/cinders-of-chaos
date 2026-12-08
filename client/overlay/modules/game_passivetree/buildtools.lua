-- The Build window of the passive tree (UI revamp batch 8, audit M8; buildtools.otui): the tabs Auto build / Build Code /
-- Trends / Stats over one page each, in place of four windows that each opened over the map in their own frame. This
-- file is the host, the pattern of the Loot, Journal, Store and Crafting windows (batches 4-7):
--   buildPage(key)          the panel a page loads into ('auto', 'code', 'trends', 'stats'), made with the window
--   showBuildTools(key)     shows the window on that tab; the page that was open does its own closing (CLOSE)
--   hideBuildTools()        hides the window, nothing else (a page's close function calls it while its tab is open)
--   closeBuildTools()       the kit X and Escape: hides the window, then the open page does its closing
--   isBuildToolsOpen(key)   the window is shown (on the tab `key` when given)
-- The pages keep their own open / close / toggle functions (openAutoBuild, closeBuildShare, toggleTrends ...), the server
-- messages and the opcode: only where they draw changed.
local PAGES = {'auto', 'code', 'trends', 'stats'}
local host = nil
local pages, tabs = {}, {}
local current = 'auto'

-- the closing of each page: leaves a preview, hides the Stats marks (autobuild.lua, buildshare.lua, trends.lua, statinfo.lua)
local CLOSE = {
  auto = function() if closeAutoBuild then closeAutoBuild() end end,
  code = function() if closeBuildShare then closeBuildShare() end end,
  trends = function() if closeTrends then closeTrends() end end,
  stats = function() if closeStatInfo then closeStatInfo() end end,
}

local function alive()
  if host and host.isDestroyed and host:isDestroyed() then
    host, pages, tabs = nil, {}, {} -- the tree window was destroyed (logout)
  end
  return host
end

local function make()
  if alive() then
    return host
  end
  local tree = getTreeWindow and getTreeWindow()
  if not tree then
    return nil
  end
  host = g_ui.loadUI('buildtools', tree)
  for _, key in ipairs(PAGES) do
    pages[key] = host:recursiveGetChildById(key .. 'Page')
    tabs[key] = host:recursiveGetChildById(key .. 'Tab')
  end
  host:hide()
  return host
end

local function selectTab(key)
  current = key
  for _, k in ipairs(PAGES) do
    if pages[k] then
      pages[k]:setVisible(k == key)
    end
    if tabs[k] then
      tabs[k]:setChecked(k == key)
    end
  end
end

function buildPage(key)
  if not make() then
    return nil
  end
  return pages[key]
end

function isBuildToolsOpen(key)
  if not alive() or not host:isVisible() then
    return false
  end
  return key == nil or current == key
end

function showBuildTools(key)
  if not make() or not pages[key] then
    return
  end
  local prev = host:isVisible() and current ~= key and current or nil
  selectTab(key)
  if prev then
    CLOSE[prev]() -- its tab is no longer the open one, so it closes only itself
  end
  host:show()
  host:raise()
  host:focus()
end

function hideBuildTools()
  if alive() then
    host:hide()
  end
end

function closeBuildTools()
  if not isBuildToolsOpen() then
    return
  end
  host:hide()
  CLOSE[current]()
end

function destroyBuildTools()
  if alive() then
    host:destroy()
  end
  host, pages, tabs = nil, {}, {}
  current = 'auto'
end
