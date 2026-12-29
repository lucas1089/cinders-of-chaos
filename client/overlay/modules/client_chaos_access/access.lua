-- Accessibility page and the global ChaosAccess (O876). The page sits in Settings > Accessibility (client_chaos_options,
-- UI revamp batch 13: this module builds AccessPage into settingsPage('access')). Three options,
-- saved in g_settings (they hold before and after a login, for every character of the client):
--   colours        Normal / Deuteranopia / Protanopia / Tritanopia: rarity colours (item tooltip, chat links, ground
--                  labels) and element colours (spellbook, death recap, trainer damage) from accesslogic.lua palettes
--   text size      Small / Normal / Large: the body font role of client_chaos_theme (ChaosTheme.setBodyFont)
--   reduced flash  hit flashes at half length, no screen shake, loot beams stand still, no loot burst flash, plain deaths
-- Other modules read the options at the moment they draw, through ChaosAccess (rawget(_G, 'ChaosAccess') guards a client
-- without this module): ChaosAccess.rarity(id, default), .element(name, default), .reduced(), .flashMs(ms),
-- .shakeAmp(amp), .beamCap(cap), .burstFlashes(plan), .dissolveOn(on), .bodyFont().
-- Pure parts: accesslogic.lua (accesslogic_test.lua).

local L = AccessLogic

local KEYS = { colourMode = 'chaosAccessColour', fontStep = 'chaosAccessFont', reducedFlash = 'chaosAccessFlash' }

ChaosAccess = {}
local A = ChaosAccess
local state = L.clean(nil)
local window

local function load()
  if not g_settings then return end
  state = L.clean({
    colourMode = g_settings.getString(KEYS.colourMode),
    fontStep = g_settings.getNumber(KEYS.fontStep),
    reducedFlash = g_settings.getBoolean(KEYS.reducedFlash),
  })
end

local function save()
  if not g_settings then return end
  g_settings.set(KEYS.colourMode, state.colourMode)
  g_settings.set(KEYS.fontStep, state.fontStep)
  g_settings.set(KEYS.reducedFlash, state.reducedFlash)
end

local function theme()
  return modules.client_chaos_theme and modules.client_chaos_theme.ChaosTheme or rawget(_G, 'ChaosTheme')
end

local function applyFont()
  local t = theme()
  if t and t.setBodyFont then pcall(t.setBodyFont, L.fontFor(state.fontStep)) end
end

-- the readers of the other modules
function A.state() return { colourMode = state.colourMode, fontStep = state.fontStep, reducedFlash = state.reducedFlash } end
function A.mode() return state.colourMode end
function A.reduced() return state.reducedFlash end
function A.rarity(id, default) return L.rarityColor(state.colourMode, id, default) end
function A.element(name, default) return L.elementColor(state.colourMode, name, default) end
function A.flashMs(ms) return L.flashMs(ms, state.reducedFlash) end
function A.shakeAmp(amp) return L.shakeAmp(amp, state.reducedFlash) end
function A.beamCap(cap) return L.beamCap(cap, state.reducedFlash) end
function A.burstFlashes(plan) return L.burstFlashes(plan, state.reducedFlash) end
function A.dissolveOn(on) return L.dissolveOn(on, state.reducedFlash) end
function A.bodyFont()
  local name = L.fontFor(state.fontStep)
  if not name then return nil end
  local t = theme()
  return t and t.font and t.font('body') or nil
end

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local syncing = false

local function child(id)
  return alive(window) and window:recursiveGetChildById(id) or nil
end

-- Combo boxes keep the option labels from when the page was built.
local function refreshOptionLabels()
  if not alive(window) then return end
  syncing = true
  local colour, font = child('colourCombo'), child('fontCombo')
  colour:clearOptions()
  font:clearOptions()
  for _, mode in ipairs(L.MODES) do colour:addOption(tr(L.MODE_NAMES[mode]), mode) end
  for _, step in ipairs(L.FONT_STEPS) do font:addOption(tr(L.FONT_NAMES[step]), step) end
  syncing = false
end

local function refreshWindow()
  if not alive(window) then return end
  syncing = true
  for i, m in ipairs(L.MODES) do
    if m == state.colourMode then child('colourCombo'):setCurrentIndex(i, true) end
  end
  for i, st in ipairs(L.FONT_STEPS) do
    if st == state.fontStep then child('fontCombo'):setCurrentIndex(i, true) end
  end
  child('flashBox'):setChecked(state.reducedFlash)
  syncing = false
  -- the swatches of the chosen palette (rarity row and element row)
  for i, k in ipairs(L.RARITY_ALL) do
    local w = child('rarity' .. i)
    if w then w:setBackgroundColor(L.RARITY[state.colourMode][k]) end
  end
  for i, k in ipairs(L.ELEMENT_KEYS) do
    local w = child('element' .. i)
    if w then w:setBackgroundColor(L.ELEMENT[state.colourMode][k]) end
  end
end

function A.setColourMode(mode)
  state.colourMode = L.validMode(mode)
  save()
  refreshWindow()
end

function A.setFontStep(step)
  state.fontStep = L.validStep(step)
  save()
  applyFont()
  refreshWindow()
end

function A.setReducedFlash(on)
  state.reducedFlash = on == true
  save()
  refreshWindow()
end

function nextColour()
  local idx = 1
  for i, m in ipairs(L.MODES) do
    if m == state.colourMode then idx = i end
  end
  A.setColourMode(L.MODES[idx % #L.MODES + 1])
end

function nextFont()
  A.setFontStep(L.nextStep(state.fontStep))
end

function flashChanged(checked)
  if syncing then return end
  if checked ~= state.reducedFlash then A.setReducedFlash(checked) end
end

local function host() return modules and modules.client_chaos_options end

function show()
  local h = host()
  if h and h.openSettings then h.openSettings('access') end
end

function hide()
  local h = host()
  if h and h.isSettingsOpen and h.isSettingsOpen('access') then h.closeSettings() end
end

-- the hub menu's Accessibility card
function toggle()
  local h = host()
  if h and h.isSettingsOpen and h.isSettingsOpen('access') then hide() else show() end
end
A.toggle = toggle

local hooks

local function buildPage()
  local h = host()
  local slot = h and h.settingsPage and h.settingsPage('access')
  if not slot then
    g_logger.warning('[access] no Settings page')
    return
  end
  pcall(g_ui.importStyle, 'access')
  local ok, ui = pcall(g_ui.createWidget, 'AccessPage', slot)
  if not ok or not ui then
    g_logger.warning('[access] page not loaded: ' .. tostring(ui))
    return
  end
  window = ui
  local colour = child('colourCombo')
  colour.onOptionChange = function(_, _, data)
    if not syncing and data then A.setColourMode(data) end
  end
  local font = child('fontCombo')
  font.onOptionChange = function(_, _, data)
    if not syncing and data then A.setFontStep(data) end
  end
  hooks = { onShow = function() refreshWindow() end }
  h.registerPage('access', hooks)
  refreshOptionLabels()
  refreshWindow()
end

function init()
  load()
  if rawget(_G, 'ChaosAccess') ~= ChaosAccess then _G.ChaosAccess = ChaosAccess end
  buildPage()
  if ChaosLocale and ChaosLocale.watch then
    ChaosLocale.watch('access-options', function()
      refreshOptionLabels()
      refreshWindow()
    end)
  end
end

function terminate()
  if ChaosLocale and ChaosLocale.watch then ChaosLocale.watch('access-options', nil) end
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'access', hooks) end
  hooks = nil
  if alive(window) then window:destroy() end
  window = nil
  _G.ChaosAccess = nil
end
