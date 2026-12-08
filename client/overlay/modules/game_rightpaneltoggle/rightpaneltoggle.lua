-- game_rightpaneltoggle (owner 2026-12-08: "coloque um botão no lado direito pra mostrar a barra quando ela estiver
-- escondida", "faça a barra ocupar 2 barras por padrão", "e respeitar o mapa"; client/MANIFEST.md "Right panel edge
-- button (2026-12-08)"). Logic: rightpaneltoggle_core.lua.
--  * An edge button (the ChaosKit secondary button plate with a chevron) on the left edge of the right panel
--    (gameRightPanels: its side panel columns with the minimap and game_chaosdock's dock), vertically centred on the map. A click hides the
--    columns: the map, anchored left of them in the classic view, takes the width back and the button stays on the map's
--    right edge; a click there shows them again. The dock closes with them and opens again with them when it was open;
--    opening the dock (Alt+D, a tab key, a hub menu card) brings them back too.
--  * Saved for the client in the settings node chaos_rightpanel (hidden, and whether the dock was open); hidden at the
--    logout, hidden at the next entry.
--  * A window that opens in the hidden columns (a corpse, a chest, the depot) brings them back.
--  * Two columns by default: each character with fewer gets one more once (game_interface.addRightPanel, kept by the base
--    layout save); a column taken away after that with the base arrows stays away. A phone keeps one.
--  * Cinema mode (Ctrl+Shift+H, client_chaos_streamer) hides the button with everything else.
-- Global ChaosRightPanel: init, terminate, toggle, hide, show(quiet), isHidden.
ChaosRightPanel = ChaosRightPanel or {}
local M = ChaosRightPanel
local C = ChaosRightPanelCore

local MIGRATE_MS = 3500 -- after the base login restore and game_chaoslayout's (the panels and windows are back)
local TICK_MS = 700

local button
local state
local hiddenPanels = {} -- the side panels this module hid
local openBefore = {}   -- the ids of the windows open in the columns when they hid
local tickEvent, migrateEvent
local watched

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function isPhone()
  return g_app.isMobile and g_app.isMobile() or false
end

local function iface()
  return modules and modules.game_interface
end

local function gameRoot()
  local gi = iface()
  return gi and gi.getRootPanel and gi.getRootPanel() or nil
end

local function rightPanels()
  local r = gameRoot()
  local rp = r and r:getChildById('gameRightPanels')
  return alive(rp) and rp or nil
end

local function dock()
  local m = modules and modules.game_chaosdock
  return m and rawget(m, 'ChaosDock') or nil
end

local function cinemaOn()
  local c = rawget(_G, 'ChaosCinema')
  return c and c.isOn and c.isOn() or false
end

local function charName()
  local ok, name = pcall(function() return g_game.getCharacterName() end)
  return ok and name and name ~= '' and name or nil
end

local function load()
  local ok, node = pcall(g_settings.getNode, C.NODE)
  state = C.normalize(ok and node or nil)
end

local function save()
  pcall(g_settings.setNode, C.NODE, { hidden = state.hidden, dock = state.dock, migrated = state.migrated })
end

-- the ids of the windows open in the right side panels (shown on their own: a window the dock hid is not)
local function openWindows()
  local out = {}
  local rp = rightPanels()
  for _, p in ipairs(rp and rp:getChildren() or {}) do
    for _, w in ipairs(p:getChildren()) do
      local class = w.getClassName and w:getClassName() or ''
      local shown = w.isExplicitlyVisible and w:isExplicitlyVisible()
      if (class == 'UIMiniWindow' or class == 'UIWindow') and shown then out[#out + 1] = tostring(w:getId()) end
    end
  end
  return out
end

-- ---------------------------------------------------------------- the button
local function drawButton()
  if not alive(button) then return end
  local d = dock()
  local phoneSheet = isPhone() and d and d.isOpen and d.isOpen()
  local b = C.button(state.hidden, g_game.isOnline(), cinemaOn() or phoneSheet)
  button:setVisible(b.visible)
  button:setTooltip(b.tip == C.SHOW_TEXT and tr('Show panel') or tr('Hide panel'))
  local glyph = button:getChildById('glyph')
  if glyph then glyph:setImageClip(C.clip(b.cell)) end
  if b.visible then button:raise() end
end

-- ---------------------------------------------------------------- hiding and showing the columns
-- every shown side panel of the right hides (new ones too, while hidden: the base adds panels at a view refresh)
local function collapse()
  local rp = rightPanels()
  if not rp then return end
  for _, p in ipairs(rp:getChildren()) do
    if p.isExplicitlyVisible and p:isExplicitlyVisible() then
      hiddenPanels[#hiddenPanels + 1] = p
      p:hide()
    end
  end
end

local function expand()
  local list = hiddenPanels
  hiddenPanels = {}
  for _, p in ipairs(list) do
    if alive(p) then p:show() end
  end
end

function M.isHidden() return state ~= nil and state.hidden == true end

function M.hide()
  if not state or state.hidden or not g_game.isOnline() then return false end
  local d = dock()
  state.dock = d and d.isOpen and d.isOpen() or false
  -- the dock's own toggle: its saved open state turns false, so it does not open (and bring the panel back) at the
  -- next entry
  if state.dock and d.toggle then pcall(d.toggle) end
  openBefore = openWindows()
  state.hidden = true
  save()
  collapse()
  drawButton()
  return true
end

-- quiet: the dock itself asked (it is opening), so it is not opened again here
function M.show(quiet)
  if not state or not state.hidden then return false end
  local reopen = state.dock and not quiet
  state.hidden, state.dock = false, false
  save()
  expand()
  drawButton()
  local d = dock()
  if reopen and d and d.toggle and d.isOpen and not d.isOpen() then pcall(d.toggle) end
  return true
end

function M.toggle()
  if M.isHidden() then return M.show(false) end
  return M.hide()
end

-- ---------------------------------------------------------------- two columns by default
local function migrate()
  migrateEvent = nil
  local gi = iface()
  local rp = rightPanels()
  local root = gameRoot()
  if not (gi and gi.addRightPanel and rp and root) or not g_game.isOnline() then return end
  local have = 0
  for _, p in ipairs(rp:getChildren()) do
    if not p.minimapExpansionReservation then have = have + 1 end
  end
  local lp = root:getChildById('gameLeftPanels')
  local leftW = lp and lp:isVisible() and lp:getWidth() or 0
  local add, marked = C.migrate(state, charName(), have, C.wantColumns(isPhone(), root:getWidth(), leftW))
  for _ = 1, add do pcall(gi.addRightPanel) end
  if marked then save() end
  if state.hidden then collapse() end
end

-- ---------------------------------------------------------------- watching
local function tick()
  tickEvent = nil
  if not g_game.isOnline() then return end
  if state.hidden then
    local d = dock()
    if d and d.isOpen and d.isOpen() then
      M.show(true)
    elseif C.newWindow(openBefore, openWindows()) then
      M.show(true)
    else
      collapse()
    end
  end
  drawButton()
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onGeometry()
  if state and state.hidden then collapse() end
end

local function build()
  if alive(button) then return end
  local root = gameRoot()
  if not root then return end
  button = g_ui.createWidget('RightPanelToggle', root)
  button.chaosNoMirror = true
  button.onClick = function() M.toggle() end
  drawButton()
end

local function onGameStart()
  build()
  local rp = rightPanels()
  if rp and rp ~= watched then
    connect(rp, { onGeometryChange = onGeometry })
    watched = rp
  end
  if state.hidden then
    -- hidden at the logout: hidden again once the login has put the panels and windows back
    hiddenPanels = {}
    collapse()
    openBefore = openWindows()
  end
  if migrateEvent then removeEvent(migrateEvent) end
  migrateEvent = scheduleEvent(function()
    migrate()
    if state.hidden then openBefore = openWindows() end
  end, MIGRATE_MS)
  if tickEvent then removeEvent(tickEvent) end
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onGameEnd()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if migrateEvent then removeEvent(migrateEvent) migrateEvent = nil end
  -- the panels show again for the base layout save and the next login (the saved flag hides them then)
  expand()
  if watched then pcall(disconnect, watched, { onGeometryChange = onGeometry }) watched = nil end
  if alive(button) then button:destroy() end
  button = nil
end

function M.init()
  g_ui.importStyle('rightpaneltoggle')
  load()
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function M.terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  onGameEnd()
end
