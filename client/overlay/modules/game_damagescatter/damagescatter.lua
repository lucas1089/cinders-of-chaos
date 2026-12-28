-- game_damagescatter: damage numbers spread out (client/MANIFEST.md "Damage number scatter"). Base patch 0081 gives the
-- animated texts above the map a pixel shift and a speed scale; on every new text (g_map.onAnimatedText) this module
-- rolls both (scatterlogic.lua) so an area hit or a group hunt does not stack the numbers in one column. The two
-- numbers of one hit (physical + element) share a roll, so they stay side by side. No menu entry (owner 2026-11-06: the options are
-- in Settings); on / off and strength (Subtle, Normal, Wide) are the Damage Numbers page of Settings (client_chaos_options,
-- UI revamp batch 13), kept per character in g_settings node chaosDamageScatter. A client
-- without patch 0081 has no setScatter: one warning, nothing changes.
-- Base patch 0100 (client/MANIFEST.md "Typed impact numbers"): the damage, heal, mana and experience numbers come
-- through g_map.onImpactText before they reach the map, with the type the server tagged (normal, critical, damage over
-- time, mana ...), so this module also gives them a drift (direction and speed of the float), a font per type (a big
-- one for critical hits) and turns on GameChaosAttachedImpactText (numbers follow their creature) at every game start
-- when the option Options > Interface "Damage numbers follow the creature" is on. Other animated texts (the server's
-- labels) still come through g_map.onAnimatedText and keep the shift and speed only.
-- O877 (client/MANIFEST.md "Pixel number fonts (O877)"): the numbers take the pixel fonts of data/fonts/numbers (one per
-- number type, white text where the font carries its colour; the O877 switch g_settings chaosPixelNumberFonts
-- counts only without base patch 0235, see O893 below), and every hit pulls a little to the side, the side alternating hit by hit.
-- O893 (client/MANIFEST.md "Number font option (O893)"): Options > Interface "Number font" (option numberFont, base
-- patch 0235) picks the font mode: pixel by type, one pixel font, the large pixel font, or classic. The combo box calls
-- previewNumberFont, so the choice takes effect at once, and the row under it shows a sample of each number in it.
-- Without the patch the O877 switch of g_settings still decides (pixel or classic).
local L = DamageScatterLogic

local window
local handlers = {}
local settings = L.sanitize(nil)
local charKey = nil
local group = {}
local rng = L.newRng(1)
local warned = false
-- O893: the font mode of the numbers (L.FONT_MODES), from the option numberFont (base patch 0235), else the O877 switch
local fontMode = L.FONT_MODE_DEFAULT

local function alive(w)
  return w and not w:isDestroyed()
end

local function fontExists(name)
  return g_fonts and g_fonts.fontExists and g_fonts.fontExists(name) or false
end

local function loadFontMode()
  local option
  local cs = modules.client_settings
  if cs and cs.getOption then
    local ok, value = pcall(cs.getOption, L.FONT_OPTION)
    if ok then option = value end
  end
  local legacy
  if option == nil then
    local ok, v = pcall(g_settings.getBoolean, L.PIXEL_KEY, L.PIXEL_DEFAULT)
    if ok then legacy = v end
  end
  fontMode = L.fontMode(option, legacy)
end

-- the option's apply (client_settings dataset.lua, base patch 0235): the font mode, for the next number on
function setNumberFont(value)
  fontMode = L.fontMode(value)
end

-- the preview row of the option: a label per sample number, in the fonts and colours of the mode
function fillPreview(widget, value)
  if not alive(widget) then return end
  widget:destroyChildren()
  for _, row in ipairs(L.previewRows(value or fontMode, fontExists)) do
    local label = g_ui.createWidget('Label', widget)
    if row.font then label:setFont(row.font) end
    label:setColor(row.colour)
    label:setText(row.text)
    label:setTextAutoResize(true)
  end
end

-- the preview of the Settings window (client_chaos_options, O1204): the sample rows of a mode and the line that says
-- what sets it apart
function numberFontPreview(value)
  local mode = L.fontMode(value)
  return L.previewRows(mode, fontExists), L.FONT_MODE_HINTS[mode]
end

-- the combo box of the option: takes effect at once (no Apply needed, no relog) and redraws the preview
function previewNumberFont(value, widget)
  setNumberFont(value)
  fillPreview(widget, fontMode)
end

-- the O877 entry point: pixel fonts on (by type) or off (classic)
function setPixelFonts(value)
  setNumberFont(value and L.FONT_MODE.PIXEL or L.FONT_MODE.CLASSIC)
end

local function loadSettings()
  local ok, node = pcall(g_settings.getNode, L.SETTINGS_NODE)
  settings = L.settingsFor(ok and node or nil, charKey)
end

local function saveSettings()
  if not charKey then return end
  local ok, node = pcall(g_settings.getNode, L.SETTINGS_NODE)
  pcall(g_settings.setNode, L.SETTINGS_NODE, L.withSettings(ok and node or nil, charKey, settings))
  pcall(g_settings.save)
end

local function levelNames()
  return { tr('Subtle'), tr('Normal'), tr('Wide') }
end

-- ---------------------------------------------------------------- the hooks
-- game_hitimpact (O1093) asks for the colour the server gave a number, which the pixel fonts below may turn white
local lastImpact = {}
function impactColour(thing)
  return thing ~= nil and lastImpact.thing == thing and lastImpact.colour or nil
end

-- base patch 0100: every damage, heal, mana and experience number, before it is put on the map; never cancels
local function onImpactText(thing, text, mode, typeId, value, percent, creatureId, pos)
  if not thing then return false end
  local colour = thing.getColor and thing:getColor() or nil
  lastImpact.thing, lastImpact.colour = thing, colour
  local font, white = L.styleForMode(fontMode, typeId, mode, colour, fontExists)
  if font and thing.setFont then thing:setFont(font) end
  if white and thing.setColor then thing:setColor(white) end
  if settings.enabled and thing.setScatter and thing.setSpeedScale then
    local dx, dy, speed, sx, sy = L.pickImpact(group, settings, pos, g_clock.millis(), rng, typeId, mode)
    if dx then
      thing:setScatter({ x = dx, y = dy })
      thing:setSpeedScale(speed)
      if thing.setAnimationSpeed then thing:setAnimationSpeed({ x = sx, y = sy }) end
    end
  end
  return false
end

local function onAnimatedText(thing)
  if not settings.enabled or not thing then return end
  -- an impact number (base patch 0100) was handled by onImpactText before it reached the map
  if thing.getImpactType and thing:getImpactType() >= 0 then return end
  if not thing.setScatter or not thing.setSpeedScale then
    if not warned then
      warned = true
      g_logger.warning('[damagescatter] the client has no base patch 0081: damage numbers stay as they are')
    end
    return
  end
  local pos = thing.getPosition and thing:getPosition() or nil
  local dx, dy, speed = L.pick(group, settings, pos, g_clock.millis(), rng)
  if not dx then return end
  thing:setScatter({ x = dx, y = dy })
  thing:setSpeedScale(speed)
end

-- ---------------------------------------------------------------- window
local function host() return modules and modules.client_chaos_options end
local pageHooks

local function sync()
  if not alive(window) then return end
  local online = charKey ~= nil
  local box = window:recursiveGetChildById('enabledBox')
  box.syncing = true
  box:setChecked(settings.enabled)
  box.syncing = nil
  box:setEnabled(online)
  local combo = window:recursiveGetChildById('levelCombo')
  combo.syncing = true
  combo:setCurrentIndex(settings.level)
  combo.syncing = nil
  combo:setEnabled(online and settings.enabled)
  window:recursiveGetChildById('levelLabel'):setEnabled(online and settings.enabled)
  window:recursiveGetChildById('offlineLabel'):setVisible(not online)
end

-- the Damage Numbers page of Settings, built once at init
local function build()
  local h = host()
  local slot = h and h.settingsPage and h.settingsPage('numbers')
  if not slot then return end
  pcall(g_ui.importStyle, 'damagescatter') -- the style lives in damagescatter.otui, which nothing else loads
  local ok, ui = pcall(g_ui.createWidget, 'DamageScatterPage', slot)
  if not ok or not ui then
    g_logger.warning('[damagescatter] settings page not loaded: ' .. tostring(ui))
    return
  end
  window = ui
  local combo = window:recursiveGetChildById('levelCombo')
  for i, text in ipairs(levelNames()) do combo:addOption(text, i) end
  combo.onOptionChange = function(self, text, data)
    if self.syncing then return end
    setLevel(data)
  end
  pageHooks = { onShow = sync }
  h.registerPage('numbers', pageHooks)
  sync()
end

function toggle()
  local h = host()
  if not h or not h.openSettings then return end
  if h.isSettingsOpen and h.isSettingsOpen('numbers') then h.closeSettings() else h.openSettings('numbers') end
end

-- the button to the number font options (Interface page of Settings)
function openInterface()
  local h = host()
  if h and h.openSettings then h.openSettings('interface') end
end

function setEnabled(value)
  local box = alive(window) and window:recursiveGetChildById('enabledBox')
  if box and box.syncing then return end
  if not charKey then sync() return end
  value = value and true or false
  if settings.enabled == value then return end
  settings.enabled = value
  saveSettings()
  sync()
end

function setLevel(level)
  settings = L.sanitize({ enabled = settings.enabled, level = level })
  saveSettings()
end

-- ---------------------------------------------------------------- numbers follow their creature (base patch 0100)
local function attachedOption()
  local cs = modules.client_settings
  if cs and cs.getOption then
    local ok, value = pcall(cs.getOption, 'attachedImpactText')
    if ok then return L.attachedWanted(value) end
  end
  return true
end

local function applyAttached(on)
  if not GameChaosAttachedImpactText then return end -- a client without base patch 0100
  if on then
    g_game.enableFeature(GameChaosAttachedImpactText)
  else
    g_game.disableFeature(GameChaosAttachedImpactText)
  end
end

-- from the option's apply (client_settings dataset.lua); the features are reset at every login, so onGameStart sets it
-- again
function setAttached(value)
  applyAttached(L.attachedWanted(value))
end

-- ---------------------------------------------------------------- lifecycle
local function onGameStart()
  applyAttached(attachedOption())
  charKey = L.key(g_game.getWorldName and g_game.getWorldName() or nil, g_game.getCharacterName())
  group = {}
  loadSettings()
  loadFontMode()
  sync()
end

local function onGameEnd()
  charKey = nil
  settings = L.sanitize(nil)
  sync()
end

function init()
  loadFontMode()
  rng =L.newRng((os.time() % 100000) * 1000 + g_clock.millis() % 1000)
  handlers.game = { onGameStart = onGameStart, onGameEnd = onGameEnd }
  connect(g_game, handlers.game)
  handlers.map = { onAnimatedText = onAnimatedText, onImpactText = onImpactText }
  connect(g_map, handlers.map)
  build()
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  if handlers.map then disconnect(g_map, handlers.map) end
  local h = host()
  if pageHooks and h and h.unregisterPage then pcall(h.unregisterPage, 'numbers', pageHooks) end
  pageHooks = nil
  if alive(window) then window:destroy() end
  window, handlers, charKey = nil, {}, nil
end
