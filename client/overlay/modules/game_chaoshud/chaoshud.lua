-- Character plate drawn over the top-left corner of the map: portrait of the player in a kit slot,
-- level badge, name, health and mana bars with numbers and a thin experience line.
-- A kit card (UI revamp batch 1, chaoshud.otui): pieces of client/tools/gen_ui_kit.py, fills in token colours. The plate replaces two stock HUD pieces (see tidyHud below):
-- the health/mana bars of the right panel are hidden, and the Helper's shortcut column starts hidden.
local hud
local BAR_W = 166 -- fallback only: the plate's track decides (barWidth)
local SETTINGS_NODE = 'chaosHud'
local asPercent = false
local lastHp, lastMp = { 0, 0 }, { 0, 0 }
-- Eased health and mana bars with a chip trail (O229, option smoothBars; timing in hudbars_logic.lua, the same as the bars
-- over creatures). The experience line is not eased: it wraps to 0 at a level up.
local SMOOTH_STALE = nil -- the plate is observed only when a stat changes, so no stale limit
local bars = { hpFill = { track = HudBars.new(), chip = 'hpChip', last = { 0, 0 } }, mpFill = { track = HudBars.new(), chip = 'mpChip', last = { 0, 0 } } }
local smooth = true
local barEvent

local function child(id)
  return hud and hud:getChildById(id)
end

-- the width a full bar fills: the inside of its kit track (1 px frame each side), so the $mobile plate needs no Lua
local function barWidth()
  local t = child('hpTrack')
  local w = t and t:getWidth() or 0
  if w > 2 then return w - 2 end
  return BAR_W
end

local function paintFill(id, px)
  local w = child(id)
  if not w then return end
  w:setVisible(px > 0)
  if px > 0 then
    w:setWidth(px)
  end
end

local function paintChip(id, px, fillPx)
  local c = child(id)
  if not c then return end
  c:setVisible(px > fillPx)
  if px > fillPx then c:setWidth(px) end
end

local function stopBarEvent()
  if barEvent then removeEvent(barEvent) barEvent = nil end
end

-- draws one eased bar at the current clock; true while it still moves
local function paintBar(id)
  local b = bars[id]
  local fillPx, chipPx, rest = HudBars.widths(b.track, b.last[1], b.last[2], barWidth(), g_clock.millis(), HudMath.fillWidth)
  paintFill(id, fillPx)
  paintChip(b.chip, chipPx, fillPx)
  return not rest
end

local function barTick()
  local moving = false
  for id in pairs(bars) do
    if paintBar(id) then moving = true end
  end
  if not moving then stopBarEvent() end
end

-- the plain bar, as before the option: the fill at its real width and no chip
local function paintPlain(id)
  local b = bars[id]
  paintFill(id, HudMath.fillWidth(b.last[1], b.last[2], barWidth()))
  paintChip(b.chip, 0, 0)
end

local function setFill(id, value, max)
  local b = bars[id]
  if not b then
    -- the experience line (and any bar without a track): instant
    paintFill(id, HudMath.fillWidth(value, max, barWidth()))
    return
  end
  b.last[1], b.last[2] = value, max
  if not smooth then
    stopBarEvent()
    HudBars.reset(b.track)
    paintPlain(id)
    return
  end
  HudBars.observe(b.track, HudBars.percent(value, max), g_clock.millis(), SMOOTH_STALE)
  if paintBar(id) and not barEvent then barEvent = cycleEvent(barTick, 16) end
end

-- the option, from the settings (default on); the apply of the option in client_settings calls onOption
local function readSmooth()
  local cs = modules.client_settings
  if cs and cs.getOption then
    local ok, v = pcall(cs.getOption, 'smoothBars')
    if ok then return v ~= false end
  end
  return true
end

function onOption(name, value)
  if name ~= 'smoothBars' then return end
  smooth = value ~= false
  if not smooth then
    stopBarEvent()
    for id, b in pairs(bars) do
      HudBars.reset(b.track)
      paintPlain(id)
    end
  end
end

local function resetBars()
  stopBarEvent()
  for _, b in pairs(bars) do HudBars.reset(b.track) end
end

local ensureFresh

local function onHealthChange(player, health, maxHealth)
  ensureFresh()
  setFill('hpFill', health, maxHealth)
  local t = child('hpText')
  lastHp = { health, maxHealth }
  if t then t:setText(HudMath.barText(health, maxHealth, asPercent)) end
end

local function onManaChange(player, mana, maxMana)
  setFill('mpFill', mana, maxMana)
  local t = child('mpText')
  lastMp = { mana, maxMana }
  if t then t:setText(HudMath.barText(mana, maxMana, asPercent)) end
end

-- Health and mana as a percentage instead of numbers: a per-character option, right click on the bars.
local function redrawTexts()
  local h, m = child('hpText'), child('mpText')
  if h then h:setText(HudMath.barText(lastHp[1], lastHp[2], asPercent)) end
  if m then m:setText(HudMath.barText(lastMp[1], lastMp[2], asPercent)) end
end

local function loadChoice()
  local player = g_game.getLocalPlayer()
  asPercent = HudMath.isOn(HudMath.normalize(g_settings.getNode(SETTINGS_NODE)), player and player:getName())
  redrawTexts()
end

local function setChoice(on)
  local player = g_game.getLocalPlayer()
  if not player then return end
  g_settings.setNode(SETTINGS_NODE, HudMath.withChoice(g_settings.getNode(SETTINGS_NODE), player:getName(), on))
  g_settings.save()
  asPercent = on
  redrawTexts()
end

local function showBarMenu(widget, pos, button)
  if button ~= MouseRightButton then return false end
  local menu = g_ui.createWidget('PopupMenu')
  menu:setGameMenu(true)
  if asPercent then
    menu:addOption(tr('Show health and mana as numbers'), function() setChoice(false) end)
  else
    menu:addOption(tr('Show health and mana as percent'), function() setChoice(true) end)
  end
  menu:display(pos)
  return true
end

local function onLevelChange(player, level, percent)
  local l = child('level')
  if l then l:setText(tostring(level)) end
  setFill('xpFill', percent or 0, 100)
  local x = child('xpHover')
  if x then x:setTooltip(tr('Experience: %d%% to level %d', percent or 0, (level or 0) + 1)) end
end

local function onOutfitChange(player, outfit)
  if hud and player and player:isLocalPlayer() then
    local p = hud:recursiveGetChildById('portrait')
    if p then p:setOutfit(outfit or player:getOutfit()) end
  end
end

local function refresh()
  local player = g_game.getLocalPlayer()
  if not hud or not player then return end
  loadChoice()
  local p = hud:recursiveGetChildById('portrait')
  if p then p:setOutfit(player:getOutfit()) end
  local n = child('name')
  if n then n:setText(player:getName()) end
  onHealthChange(player, player:getHealth(), player:getMaxHealth())
  onManaChange(player, player:getMana(), player:getMaxMana())
  onLevelChange(player, player:getLevel(), player:getLevelPercent())
end

-- ---------------------------------------------------------------- duplicates of the plate
-- The stock health/mana bars at the top of the right panel (game_healthinfo) show what the plate shows: hidden, and
-- hidden again when the base client lays its panels out anew. The Helper's shortcut column on the left edge is hidden
-- once, on the first login with this client (the Helper window's "Shortcuts" option shows it again; the choice is
-- kept by the Helper).
local HELPER_DEFAULT_KEY = 'chaos_hud_helper_shortcuts_default'

local function stockBars()
  local m = modules.game_healthinfo
  local getter = m and rawget(m, 'getHealthInfoWindow')
  local w = type(getter) == 'function' and getter() or rawget(_G, 'healthInfoWindow')
  if w and not w:isDestroyed() then return w end
  return nil
end

local function hideStockBars()
  local w = stockBars()
  if not w then return end
  if w:isVisible() then w:hide() end
  if not w.chaosHidden then
    w.chaosHidden = true
    connect(w, { onVisibilityChange = function(widget, visible)
      if visible and g_game.isOnline() then scheduleEvent(function() if widget:isVisible() then widget:hide() end end, 1) end
    end })
  end
end

local function helperShortcutsOffOnce()
  if g_settings.getBoolean(HELPER_DEFAULT_KEY) then return end
  local m = modules.game_helper
  local helper = m and rawget(m, '_Helper')
  local shortcut = helper and helper.Shortcut
  if shortcut and type(shortcut.toggle) == 'function' then
    pcall(shortcut.toggle, false)
    -- the Helper reads its saved settings a few seconds after login and may turn the column back on: remember the
    -- default as applied only when it stuck
    if type(shortcut.isVisible) ~= 'function' or not shortcut.isVisible() then
      g_settings.set(HELPER_DEFAULT_KEY, true)
    end
  end
end

local function tidyHud()
  if not g_game.isOnline() then return end
  hideStockBars()
  helperShortcutsOffOnce()
end

-- the base client's connection label ("Low lag (32 ms)") kept off the plate and the HUD (lagspot.lua; UI tour
-- 2026-12-10: on a phone it stood over the portrait). Found by its text among the first levels of the screen (never
-- inside a window), checked every few seconds while online: its text changes, the plate can be moved.
local lagWidget, lagEvent
local LAG_DEPTH = 4

local function findLag(node, depth)
  if depth > LAG_DEPTH then return nil end
  for _, c in ipairs(node:getChildren()) do
    local okC, cls = pcall(function() return c:getClassName() end)
    local isWindow = okC and (cls == 'UIWindow' or cls == 'UIMiniWindow')
    if not isWindow and c:isVisible() then
      local okT, text = pcall(function() return c:getText() end)
      if okT and LagSpot.isLagText(text) then return c end
      local f = findLag(c, depth + 1)
      if f then return f end
    end
  end
  return nil
end

local function moveLag()
  if not hud or not g_game.isOnline() then return end
  local root = g_ui.getRootWidget()
  if not root then return end
  local alive = lagWidget and not lagWidget:isDestroyed() and lagWidget:isVisible()
    and LagSpot.isLagText(lagWidget:getText())
  if not alive then lagWidget = findLag(root, 1) end
  if not lagWidget then return end
  local w = lagWidget
  local parent = w:getParent()
  local rect
  if parent and parent ~= root and parent:getId() == 'game_stats' then
    -- the base client's box lays its lines out itself, so the whole box moves, by what its shown lines need (O1097: the
    -- label alone was moved and the box put it back, half hidden under the plate). Its world name line goes: it came out
    -- from under the plate with it.
    local world = parent:getChildById('worldName')
    if world then world:hide() end
    local fps, icon = parent:getChildById('fps'), parent:getChildById('imagePing')
    rect = LagSpot.union({ w:getRect(), icon and icon:isVisible() and icon:getRect() or nil })
    if rect and fps and fps:isVisible() then rect.height = math.max(rect.height, fps:getRect().y + fps:getHeight() - rect.y) end
    w = parent
  elseif parent and parent ~= root then -- a label inside a small box of its own (an icon beside it) moves with the box
    local pr = parent:getRect()
    if pr.width <= 2 * math.max(1, w:getWidth()) + 40 and pr.height <= 3 * math.max(1, w:getHeight()) then w = parent end
  end
  local sf = modules.client_chaos_screenfit
  local okH, list = pcall(function() return sf and sf.hudRects and sf.hudRects() or {} end)
  rect = rect or w:getRect()
  local p = LagSpot.place(rect, hud:getRect(), okH and list or {}, root:getRect())
  if p then
    local at = w:getPosition()
    w:breakAnchors()
    w:setPosition({ x = at.x + p.x - rect.x, y = at.y + p.y - rect.y })
  end
end

local function lagLoop()
  lagEvent = nil
  if not g_game.isOnline() then return end
  pcall(moveLag)
  lagEvent = scheduleEvent(lagLoop, 3000)
end

-- The plate lives in the game root panel, which the interface hides while offline, so it needs no
-- show/hide of its own. Name and portrait are refreshed on game start and, in case another handler of
-- the game start signal stops the chain, on the first stat update of a session too.
local fresh = false

local function online()
  fresh = true
  smooth = readSmooth()
  resetBars() -- the plate shows the real health at login, it does not slide in from empty
  refresh()
  scheduleEvent(refresh, 500)
  -- after the stock modules (and the Helper's own 1 s start) have built their panels
  scheduleEvent(tidyHud, 1500)
  scheduleEvent(tidyHud, 6000)
  if lagEvent then removeEvent(lagEvent) end
  lagEvent = scheduleEvent(lagLoop, 1000)
end

local function offline()
  fresh = false
  if lagEvent then removeEvent(lagEvent) lagEvent = nil end
  lagWidget = nil
  resetBars()
end

ensureFresh = function()
  if not fresh and g_game.isOnline() then
    fresh = true
    addEvent(refresh)
  end
end

function init()
  smooth = readSmooth()
  -- in the game root panel next to the map (the map panel itself reaches above the visible area)
  hud = g_ui.loadUI('chaoshud', modules.game_interface.getRootPanel())
  local bars = child('barsHover')
  if bars then bars.onMouseRelease = showBarMenu end
  -- movable (the buff bar and the energy shield bar hang on it and follow), spot saved per character (game_hudmove)
  if ChaosHudMove then ChaosHudMove.attach(hud, 'chaosHud', { otui = '/modules/game_chaoshud/chaoshud' }) end
  -- the outfit hook goes on LocalPlayer: another module's LocalPlayer.onOutfitChange hides Creature.onOutfitChange for
  -- the local player, so a Creature hook never fired and the portrait kept the login outfit
  connect(LocalPlayer, { onHealthChange = onHealthChange, onManaChange = onManaChange, onLevelChange = onLevelChange,
    onOutfitChange = onOutfitChange })
  connect(g_game, { onGameStart = online, onGameEnd = offline })
  if g_game.isOnline() then online() end
end

function terminate()
  stopBarEvent()
  if lagEvent then removeEvent(lagEvent) lagEvent = nil end
  lagWidget = nil
  disconnect(LocalPlayer, { onHealthChange = onHealthChange, onManaChange = onManaChange, onLevelChange = onLevelChange,
    onOutfitChange = onOutfitChange })
  disconnect(g_game, { onGameStart = online, onGameEnd = offline })
  if hud and ChaosHudMove then ChaosHudMove.detach(hud) end
  if hud then
    hud:destroy()
    hud = nil
  end
end
